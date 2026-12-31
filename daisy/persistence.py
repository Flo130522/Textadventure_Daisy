"""JSON-basierte Speicherung von Spielständen."""

from __future__ import annotations

import json
import os
import sys
from copy import deepcopy
from dataclasses import asdict, dataclass, fields
from datetime import datetime
from functools import cache
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import TYPE_CHECKING, Any

from .models import (
    Attack,
    Character,
    EncounterTemplate,
    Enemy,
    Location,
    daisy_attacks,
    item_definition,
)
from .story import QuestState, StoryEngine, StoryState, campaign_nodes
from .validation import validate_json

if TYPE_CHECKING:
    from .game import Game

DEFAULT_SAVE_FILE = Path("saved_game.json")
SAVE_VERSION = 2
# Schutz vor Überläufen in Skalierung und Anzeige sowie praktisch endlosen Levelaufstiegen.
MAX_SAVE_VALUE = 2**31 - 1
MANUAL_SLOTS = ("slot-1", "slot-2", "slot-3")


class FutureSaveVersion(ValueError):
    """Diese Version von Daisy darf einen neueren Stand nicht überschreiben."""


@dataclass(frozen=True)
class SaveMetadata:
    """Vorschau des tatsächlich ladbaren Stands (gegebenenfalls aus der Sicherung)."""

    slot: str
    path: Path
    location: str
    level: int
    chapter: str
    modified: datetime
    from_backup: bool = False
    finished: bool = False


def user_save_directory(app_name: str = "Daisy") -> Path:
    """Liefert einen plattformgerechten Ordner für optionale Save-Slots."""

    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData" / "Local"))
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local" / "share"))
    return base / app_name


def slot_path(slot: str, directory: Path | None = None) -> Path:
    if not slot or not all(character.isalnum() or character in "-_" for character in slot):
        raise ValueError("Ein Save-Slot darf nur Buchstaben, Zahlen, '-' und '_' enthalten.")
    return (directory or user_save_directory()) / f"{slot}.json"


def save_slot(game: Game, slot: str, directory: Path | None = None) -> Path:
    path = slot_path(slot, directory)
    save_game(game, path)
    return path


def load_slot(slot: str, directory: Path | None = None) -> Game:
    return load_with_backup(slot_path(slot, directory))[0]


def save_exists(path: Path = DEFAULT_SAVE_FILE) -> bool:
    """Auch eine allein verbliebene Sicherung darf im Lademenü erscheinen."""
    return path.exists() or _backup_path(path).exists()


def load_with_backup(path: Path = DEFAULT_SAVE_FILE) -> tuple[Game, bool]:
    """Lädt ohne Schreibzugriff und meldet, ob die Sicherung benötigt wurde."""
    backup = _backup_path(path)
    try:
        primary = load_game(path)
    except (OSError, TypeError, ValueError, KeyError):
        if not backup.exists():
            raise
        return load_game(backup), True

    # Alte Autosaves können die Niederlage anstelle des letzten Spielzugs enthalten.
    if primary.phase() == "defeat":
        try:
            previous = load_game(backup)
        except (OSError, TypeError, ValueError, KeyError):
            return primary, False
        if not previous.over:
            return previous, True
    return primary, False


def autosave(game: Game, directory: Path | None = None) -> Path:
    return save_slot(game, "autosave", directory)


def available_saves(directory: Path | None = None) -> list[SaveMetadata]:
    """Nur tatsächlich ladbare Saves oder deren gültige Rettungskopie anzeigen."""
    result = []
    for slot in ("autosave", *MANUAL_SLOTS):
        path = slot_path(slot, directory)
        try:
            game, from_backup = load_with_backup(path)
            candidate = _backup_path(path) if from_backup else path
            result.append(
                SaveMetadata(
                    slot=slot,
                    path=path,
                    location=game.current_location,
                    level=game.player.level,
                    chapter=game.story.chapter,
                    modified=datetime.fromtimestamp(candidate.stat().st_mtime),
                    from_backup=from_backup,
                    finished=game.finished,
                )
            )
        except (OSError, TypeError, ValueError, KeyError, OverflowError):
            continue
    return result


def save_game(game: Game, path: Path = DEFAULT_SAVE_FILE) -> None:
    """Ersetzt Primärdatei und gültige Rettungskopie jeweils atomar."""
    data = _game_to_dict(game)
    _validate_save_structure(data)
    _validate_loaded_game(game)
    payload = json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False)
    path.parent.mkdir(parents=True, exist_ok=True)
    # Eindeutige temporäre Pfade auf demselben Laufwerk wie die Zieldatei.
    with TemporaryDirectory(dir=path.parent) as staging:
        temporary = Path(staging) / "new.tmp"
        temporary.write_text(payload, encoding="utf-8")
        if path.exists():
            stamp = path.stat()
            previous = path.read_bytes()
            try:
                # Exakt die geprüften Bytes sichern, auch bei paralleler Synchronisation.
                old_game = _decode_save(previous)
            except FutureSaveVersion:
                raise
            except (TypeError, ValueError, KeyError):
                pass
            else:
                if old_game.player.is_alive:
                    backup_temporary = Path(staging) / "previous.tmp"
                    backup_temporary.write_bytes(previous)
                    os.utime(backup_temporary, ns=(stamp.st_atime_ns, stamp.st_mtime_ns))
                    backup_temporary.replace(_backup_path(path))
        temporary.replace(path)


def _backup_path(path: Path) -> Path:
    return path.with_suffix(path.suffix + ".bak")


def load_game(path: Path = DEFAULT_SAVE_FILE) -> Game:
    """Lädt einen zuvor gespeicherten Spielzustand."""

    return _decode_save(path.read_bytes())


def _unique_fields(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Der Spielstand enthält doppelte JSON-Felder.")
    return result


def _decode_save(payload: bytes) -> Game:
    from .game import Game

    try:
        raw_data = json.loads(payload.decode("utf-8"), object_pairs_hook=_unique_fields)
    except UnicodeDecodeError as exc:
        raise ValueError("Der Spielstand enthält ungültige UTF-8-Daten.") from exc
    except json.JSONDecodeError as exc:
        raise ValueError(f"Ungültiges JSON in Zeile {exc.lineno}, Spalte {exc.colno}.") from exc
    except RecursionError as exc:
        raise ValueError("Der Spielstand ist zu tief verschachtelt.") from exc
    data = _migrate_save(raw_data)
    player_data = dict(data["player"])
    player_data["attacks"] = [Attack(**attack) for attack in player_data["attacks"]]
    player = Character(**player_data)
    player.equipment = {
        slot: item
        for slot, item in player.equipment.items()
        if item in player.inventory and item_definition(item).slot == slot
    }

    locations: dict[str, Location] = {}
    for name, location_data in data["locations"].items():
        location_data = dict(location_data)
        enemy_data = location_data.pop("enemy", None)
        location_data["enemy"] = Enemy(**enemy_data) if enemy_data else None
        location_data["encounters"] = [
            EncounterTemplate(**encounter) for encounter in location_data.get("encounters", [])
        ]
        locations[name] = Location(**location_data)
    game = Game(
        player=player,
        locations=locations,
        current_location=data["current_location"],
        finished=data.get("finished", False),
        story=_story_from_dict(data["story"]),
    )
    _validate_loaded_game(game)
    game.story.party = list(dict.fromkeys(game.story.party))
    game.reconcile_completed_objectives()
    return game


def _game_to_dict(game: Game) -> dict[str, Any]:
    # Das Modell enthält ausschließlich den persistierbaren Zustand dieser Runde.
    data = asdict(game)
    data["save_version"] = SAVE_VERSION
    data["story"]["flags"] = sorted(game.story.flags)
    return data


def _story_from_dict(data: dict[str, Any]) -> StoryState:
    story = dict(data)
    story["flags"] = set(story["flags"])
    story["quests"] = {quest_id: QuestState(**quest) for quest_id, quest in story["quests"].items()}
    return StoryState(**story)


def _upgrade_old_map(data: dict[str, Any]) -> None:
    """Erweitert die beiden historischen Karten auf die spielbare Kampagne."""
    old = data["locations"]
    old_finale = "Chihuahua-Höllenreich"
    six = {"Zuhause", "Grauholz", "Dorfmarkt", "Finsterwald", "Hundewacht", old_finale}
    later = {
        "Dorfbaumhaus",
        "Waldbaumhaus",
        "Wolkenbaumhaus",
        "Kristallhöhle",
        "Heilkräuterhöhle",
        "Feuerreich",
    }
    world = _campaign_map()
    if old.keys() != six and old.keys() != world.keys() - later:
        raise ValueError("Unbekannte alte Karte. Bitte eine Sicherung laden.")
    for name, location in old.items():
        if location["name"] != name or set(location.get("connections", [])) - old.keys():
            raise ValueError(f"Ungültiger alter Ort: {name}")
    current = {name: asdict(location) for name, location in world.items()}
    for name, location in old.items():
        updated = current["Thronsaal" if name == old_finale else name]
        updated["visited"] = location.get("visited", False)
        updated["items"] = location.get("items", [])
        # Das frühere Spinnen-Monster ist nicht die Spinnenkönigin.
        enemy = location.get("enemy")
        if enemy and updated["enemy"] and enemy["name"] == updated["enemy"]["name"]:
            updated["enemy"].update(enemy)
    if data["current_location"] == old_finale:
        data["current_location"] = "Thronsaal" if data.get("finished") else "Hundewacht"
    data["locations"] = current


@cache
def _quest_definitions() -> dict[str, dict[str, Any]]:
    return {
        quest["id"]: {key: value for key, value in quest.items() if key != "id"}
        for node in campaign_nodes().values()
        for choice in node.choices
        if (quest := choice.effects.get("start_quest"))
    }


def _upgrade_old_quests(data: dict[str, Any]) -> None:
    """Ergänzt Kapitel I oder die fehlenden Ziel- und Belohnungsdaten früher Quests."""
    definitions = _quest_definitions()
    if not data.get("story") or _is_empty_chapter(data["story"]):
        # Beide Prologwege führen mit Leika zum Markt. Keine Antwort erfinden.
        start = StoryState(
            current_node="ashes_of_grauholz",
            chapter=campaign_nodes()["ashes_of_grauholz"].title,
            complete=True,
            party=["Leika"],
            quests={"trace_collectors": QuestState(**definitions["trace_collectors"])},
        )
        data["story"] = {**asdict(start), "flags": data.get("story", {}).get("flags", [])}
        return

    story = data["story"]
    for key, quest in story["quests"].items():
        if key not in definitions or quest.get("kind", "side") != "side":
            continue
        if (
            quest.get("objective_type")
            or quest.get("objective_target")
            or quest.get("objective_location")
            or quest.get("reward_items")
            or quest.get("reward_experience")
            or quest.get("rewards_claimed")
        ):
            continue
        # Vor dem Belohnungssystem abgeschlossene Quests bleiben abgeschlossen.
        defaults = asdict(QuestState(**definitions[key]))
        for field in ("title", "description", "progress", "target", "status"):
            if field in quest:
                defaults[field] = quest[field]
        if defaults["status"] == "completed":
            defaults["rewards_claimed"] = True
        elif key == "collect_way_signs":
            signs = {"water_sign", "earth_sign", "sky_sign"}.intersection(story["flags"])
            defaults["progress"] = max(defaults["progress"], len(signs))
        story["quests"][key] = defaults


def _is_empty_chapter(story: dict[str, Any]) -> bool:
    # Die alte Ladefunktion speicherte das Fehlen des Prologs so als Version 2.
    return (
        story.get("complete")
        and story.get("current_node") == "prologue_morning"
        and story.get("chapter") == "Kapitel I – Asche über Grauholz"
        and not any(story.get(key) for key in ("party", "choices", "friendship", "quests"))
    )


def _migrate_v1_to_v2(data: dict[str, Any]) -> None:
    player = data["player"]
    if not player.get("attacks"):
        player["attacks"] = [asdict(attack) for attack in daisy_attacks()]
    player.setdefault("equipment", {})
    player.setdefault("statuses", {})
    if data.get("story"):
        data["story"] = {**asdict(StoryState()), "flags": [], **data["story"]}
    data.setdefault("finished", False)
    data["save_version"] = 2


_MIGRATIONS = {1: _migrate_v1_to_v2}


def _migrate_save(data: dict[str, Any]) -> dict[str, Any]:
    """Führt jeden Versionsschritt nur auf einer Kopie der geprüften Rohdaten aus."""
    _validate_save_structure(data)
    if data["current_location"] not in data["locations"]:
        raise ValueError("Der aktuelle Ort existiert nicht im Spielstand.")
    version = data.get("save_version", 1)
    migrated = deepcopy(data)
    for step in range(version, SAVE_VERSION):
        _MIGRATIONS[step](migrated)

    # Erfasst auch vom alten Loader bereits als v2 zurückgeschriebene Altstände.
    if len(migrated["locations"]) in {6, 13}:
        _upgrade_old_map(migrated)
    _upgrade_old_quests(migrated)
    return migrated


def _validate_save_structure(data: dict[str, Any]) -> None:
    from .game import Game

    if not isinstance(data, dict):
        raise TypeError("Der Spielstand muss ein JSON-Objekt sein.")
    version = data.get("save_version", 1)
    if type(version) is int and version > SAVE_VERSION:
        raise FutureSaveVersion(
            f"Savegame-Version {version} ist neuer als die unterstützte Version {SAVE_VERSION}."
        )
    if type(version) is not int or version < 1:
        raise ValueError(f"Nicht unterstützte Savegame-Version: {version}")
    payload = {key: value for key, value in data.items() if key != "save_version"}
    validate_json(payload, Game, "Spielstand")
    if version >= 2:
        # Dataclass-Defaults dürfen einen abgeschnittenen v2-Stand nicht verdecken.
        if "story" not in data or "finished" not in data:
            raise ValueError("Story oder Abschlussstatus fehlt im Spielstand.")
        if any(f.name not in data["story"] for f in fields(StoryState)):
            raise ValueError("Die Storydaten sind unvollständig.")
        if any(f.name not in data["player"] for f in fields(Character)):
            raise ValueError("Die Spielerdaten sind unvollständig.")
        if not data["player"].get("attacks"):
            raise ValueError("Daisy hat keine Attacken.")


@cache
def _campaign_map() -> dict[str, Location]:
    """Nur als Referenz lesen. Veränderungen bleiben im einzelnen Spielstand."""
    from .world import create_world

    return create_world()


def _validate_loaded_game(game: Game) -> None:
    player = game.player
    if game.current_location not in game.locations:
        raise ValueError("Der aktuelle Ort existiert nicht im Spielstand.")
    if (
        not 0 <= player.attack_power <= MAX_SAVE_VALUE
        or not 0 <= player.experience < player.experience_for_next_level
    ):
        raise ValueError("Der Spielstand enthält ungültige Spielerwerte.")
    for values in (player.statuses, player.defeated_enemies, game.story.friendship):
        if any(not name or amount < 0 for name, amount in values.items()):
            raise ValueError("Der Spielstand enthält ungültige Status- oder Fortschrittswerte.")
    if (
        not 1 <= player.level <= MAX_SAVE_VALUE
        or not 1 <= player.max_health <= MAX_SAVE_VALUE
        or not 0 <= player.health <= player.max_health
    ):
        raise ValueError("Der Spielstand enthält ungültige Spielerwerte.")
    if not all(isinstance(item, str) and item for item in player.inventory):
        raise ValueError("Der Spielstand enthält ungültige Inventareinträge.")
    if any(name != location.name for name, location in game.locations.items()):
        raise ValueError("Ortsschlüssel und Ortsnamen im Spielstand stimmen nicht überein.")
    for name, reference in _campaign_map().items():
        place = game.locations.get(name)
        if not place or not set(reference.connections).issubset(place.connections):
            raise ValueError(f"Unvollständige Kampagnenkarte bei {name}.")
        if place.required_level != reference.required_level or set(place.required_flags) != set(
            reference.required_flags
        ):
            raise ValueError(f"Ungültige Zugangsvoraussetzungen bei {name}.")
        if reference.enemy and (not place.enemy or place.enemy.name != reference.enemy.name):
            raise ValueError(f"Der feste Gegner bei {name} fehlt oder ist falsch.")
    for location in game.locations.values():
        if location.required_level < 1:
            raise ValueError(f"Ungültiges Mindestlevel: {location.name}")
        unknown = set(location.connections) - game.locations.keys()
        if unknown:
            raise ValueError(f"Unbekannte Verbindung im Spielstand: {sorted(unknown)}")
        if location.enemy and (
            location.enemy.max_health is None
            or not 1 <= location.enemy.max_health <= MAX_SAVE_VALUE
            or not 0 <= location.enemy.health <= location.enemy.max_health
            or not 0 <= location.enemy.attack_power <= MAX_SAVE_VALUE
        ):
            raise ValueError(f"Ungültige Gegnerwerte im Spielstand: {location.name}")
        if location.enemy:
            enemy = location.enemy
            pacified = game.pacified(enemy)
            if pacified and (enemy.is_alive or game.victory_recorded(enemy)):
                raise ValueError("Willy kann nicht zugleich befreit und im Kampf sein.")
            if not enemy.is_alive and not pacified and not game.victory_recorded(enemy):
                raise ValueError(f"Gegner ohne Lebenspunkte und Siegnachweis: {enemy.name}")
            if (
                not 0 <= enemy.experience_reward <= MAX_SAVE_VALUE
                or (enemy.is_alive and enemy.victory_processed)
                or enemy.heal_power < 0
                or enemy.behavior not in {"aggressive", "tactical", "boss"}
                or not 0 <= enemy.effect_chance <= 1
                or enemy.effect_duration < 0
                or (enemy.phase_threshold is not None and not 0 < enemy.phase_threshold <= 1)
                or any(value < 0 for value in enemy.statuses.values())
            ):
                raise ValueError(f"Ungültige Gegnerregeln im Spielstand: {location.name}")
        if any(
            not 1 <= encounter.base_health <= MAX_SAVE_VALUE
            or not 0 <= encounter.base_attack <= MAX_SAVE_VALUE
            or not 0 <= encounter.base_experience <= MAX_SAVE_VALUE
            or not 0 <= encounter.effect_chance <= 1
            or encounter.effect_duration < 0
            for encounter in location.encounters
        ):
            raise ValueError(f"Ungültige Begegnung im Spielstand: {location.name}")
    if any(
        not 0 <= attack.effect_chance <= 1 or attack.effect_duration < 0
        for attack in player.attacks
    ):
        raise ValueError("Ungültige Attackenregeln im Spielstand.")
    known_nodes = campaign_nodes()
    if game.story.current_node not in known_nodes:
        raise ValueError(f"Unbekannter Storyknoten im Spielstand: {game.story.current_node}")
    if not game.story.complete and not StoryEngine(game, nodes=known_nodes).available_choices:
        raise ValueError("Der Spielstand befindet sich in einem Storyknoten ohne gültige Auswahl.")
    for key, quest in game.story.quests.items():
        definition = _quest_definitions().get(key)
        if (
            definition
            and not quest.completed
            and (
                quest.target != definition.get("target", 1)
                or quest.objective_type != definition.get("objective_type")
                or quest.objective_target != definition.get("objective_target")
                or quest.objective_location != definition.get("objective_location")
            )
        ):
            raise ValueError(f"Abweichendes Ziel der aktiven Quest: {key}")
        if not 0 <= quest.reward_experience <= MAX_SAVE_VALUE or quest.kind not in {
            "main",
            "side",
            "personal",
        }:
            raise ValueError("Ungültige Questbelohnung oder ungültiger Questtyp.")
        if quest.objective_type not in {None, "visit_location", "deliver_item", "defeat_enemy"}:
            raise ValueError("Unbekanntes Questziel im Spielstand.")
        if bool(quest.objective_type) != bool(quest.objective_target):
            raise ValueError("Unvollständiges Questziel im Spielstand.")
        if quest.objective_location and quest.objective_location not in game.locations:
            raise ValueError("Unbekannter Questort im Spielstand.")
        if (
            quest.objective_type == "visit_location"
            and quest.objective_target not in game.locations
        ):
            raise ValueError("Unbekanntes Besuchsziel im Spielstand.")
        if quest.rewards_claimed and not quest.completed:
            raise ValueError("Aktive Quest mit bereits abgeholter Belohnung.")
        if quest.target < 1 or not 0 <= quest.progress <= quest.target:
            raise ValueError("Der Spielstand enthält ungültigen Questfortschritt.")
        if quest.status not in {"active", "completed"}:
            raise ValueError(f"Unbekannter Queststatus: {quest.status}")
        if quest.completed != (quest.progress == quest.target):
            raise ValueError("Queststatus und Questfortschritt stimmen nicht überein.")
