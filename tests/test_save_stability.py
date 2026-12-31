"""Fehlerhafte Dateien und unterbrochene Schreibvorgänge in isolierten Verzeichnissen."""

import json
import os
from datetime import datetime
from pathlib import Path
from unittest.mock import Mock

import pytest

from daisy.persistence import (
    SAVE_VERSION,
    FutureSaveVersion,
    _game_to_dict,
    available_saves,
    load_game,
    load_slot,
    load_with_backup,
    save_exists,
    save_game,
    save_slot,
)
from daisy.world import create_game


@pytest.mark.parametrize(
    "field,value",
    [
        ("story", []),
        ("player", []),
        ("locations", []),
        ("current_location", []),
        ("story", {"friendship": {"Jack": "five"}}),
        ("story", {"flags": [None]}),
        ("story", {"party": [None]}),
        ("story", {"quests": {"bad": []}}),
        ("finished", "no"),
    ],
)
def test_malformed_save_has_controlled_error_and_does_not_break_menu(tmp_path, field, value):
    data = _game_to_dict(create_game())
    data[field] = value
    path = tmp_path / "slot-1.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises((ValueError, TypeError)):
        load_game(path)
    assert available_saves(tmp_path) == []


def test_semantically_bad_primary_never_replaces_good_backup(tmp_path):
    game = create_game()
    save_slot(game, "slot-1", tmp_path)
    game.current_location = "Grauholz"
    save_slot(game, "slot-1", tmp_path)
    backup = tmp_path / "slot-1.json.bak"
    original = backup.read_bytes()
    (tmp_path / "slot-1.json").write_text('{"player": []}', encoding="utf-8")
    save_slot(game, "slot-1", tmp_path)
    assert backup.read_bytes() == original
    (tmp_path / "slot-1.json").write_text("broken", encoding="utf-8")
    assert load_slot("slot-1", tmp_path).current_location == "Zuhause"


def test_oversized_probability_uses_backup_and_can_be_overwritten(tmp_path):
    game = create_game()
    save_slot(game, "slot-1", tmp_path)
    save_slot(game, "slot-1", tmp_path)
    backup = tmp_path / "slot-1.json.bak"
    original = backup.read_bytes()
    data = _game_to_dict(game)
    data["player"]["attacks"][0]["effect_chance"] = 10**400
    (tmp_path / "slot-1.json").write_text(json.dumps(data), encoding="utf-8")

    assert len(available_saves(tmp_path)) == 1
    assert load_slot("slot-1", tmp_path).current_location == "Zuhause"
    save_slot(game, "slot-1", tmp_path)
    assert backup.read_bytes() == original
    assert load_slot("slot-1", tmp_path).current_location == "Zuhause"


@pytest.mark.parametrize("destination", ["slot-1.json", "slot-1.json.bak"])
def test_replace_failure_preserves_loadable_previous_state(tmp_path, monkeypatch, destination):
    game = create_game()
    save_slot(game, "slot-1", tmp_path)
    previous = (tmp_path / "slot-1.json").read_bytes()
    game.current_location = "Grauholz"
    replace = Path.replace

    def fail(path, target):
        if Path(target).name == destination:
            raise OSError("simulated disk failure")
        return replace(path, target)

    monkeypatch.setattr(Path, "replace", fail)
    with pytest.raises(OSError):
        save_slot(game, "slot-1", tmp_path)
    assert (tmp_path / "slot-1.json").read_bytes() == previous
    assert load_slot("slot-1", tmp_path).current_location == "Zuhause"
    assert not list(tmp_path.glob("*.tmp"))


def test_write_failure_leaves_primary_and_backup_unchanged(tmp_path, monkeypatch):
    game = create_game()
    save_slot(game, "slot-1", tmp_path)
    save_slot(game, "slot-1", tmp_path)
    before = {path.name: path.read_bytes() for path in tmp_path.iterdir()}
    monkeypatch.setattr(Path, "write_text", Mock(side_effect=OSError("full")))
    with pytest.raises(OSError):
        save_slot(game, "slot-1", tmp_path)
    assert {path.name: path.read_bytes() for path in tmp_path.iterdir()} == before


@pytest.mark.parametrize(
    "damage",
    [
        "negative_hp",
        "missing",
        "no_story",
        "missing_field",
        "no_path",
        "no_enemy",
        "wrong_gate",
        "dead_boss",
        "invalid_utf8",
        "deep_json",
        "invalid_xp",
        "invalid_reward",
        "duplicate",
    ],
)
def test_preview_load_and_next_save_use_same_valid_fallback(damage, tmp_path):
    path = tmp_path / "slot-1.json"
    backup = tmp_path / "slot-1.json.bak"
    assert not save_exists(path)
    game = create_game()
    save_game(game, path)
    assert not load_with_backup(path)[1]
    assert not available_saves(tmp_path)[0].from_backup
    stamp = datetime(2026, 8, 2, 14, 30)
    os.utime(path, times=(stamp.timestamp(), stamp.timestamp()))
    previous = path.read_bytes()
    game.current_location = "Grauholz"
    save_game(game, path)
    raw = json.loads(path.read_bytes())
    if damage == "negative_hp":
        raw["player"]["health"] = -1
    elif damage == "no_story":
        raw.pop("story")
    elif damage == "missing_field":
        raw["player"].pop("inventory")
    elif damage == "no_path":
        raw["locations"]["Grauholz"]["connections"] = []
    elif damage == "wrong_gate":
        raw["locations"]["Finsterwald"]["required_flags"] = ["never_unlocked"]
    elif damage == "no_enemy":
        raw["locations"]["Finsterwald"]["enemy"] = None
    elif damage == "dead_boss":
        raw["locations"]["Finsterwald"]["enemy"]["health"] = 0
    elif damage == "invalid_xp":
        raw["player"]["experience"] = 100
    elif damage == "invalid_reward":
        raw["locations"]["Finsterwald"]["enemy"]["experience_reward"] = 10**400
    path.write_text(json.dumps(raw), encoding="utf-8")
    if damage == "missing":
        path.unlink()
    elif damage == "invalid_utf8":
        path.write_bytes(b"\xff")
    elif damage == "deep_json":
        path.write_bytes(b"[" * 5000 + b"]" * 5000)
    elif damage == "duplicate":
        path.write_text('{"finished": true, ' + json.dumps(raw)[1:], encoding="utf-8")

    assert save_exists(path)
    (preview,) = available_saves(tmp_path)
    assert preview.path == path
    assert preview.modified == stamp
    assert preview.from_backup
    recovered, from_backup = load_with_backup(path)
    assert from_backup
    assert preview.location == recovered.current_location == "Zuhause"
    assert load_slot("slot-1", tmp_path).current_location == preview.location
    save_game(recovered, path)
    assert backup.read_bytes() == previous
    assert not load_with_backup(path)[1]


def test_unknown_future_version_never_replaced_by_autosave(tmp_path):
    path = tmp_path / "autosave.json"
    raw = _game_to_dict(create_game())
    raw["save_version"] = SAVE_VERSION + 1
    path.write_text(json.dumps(raw), encoding="utf-8")
    before = path.read_bytes()
    with pytest.raises(FutureSaveVersion, match="neuer"):
        load_game(path)
    with pytest.raises(FutureSaveVersion, match="neuer"):
        save_game(create_game(), path)
    assert path.read_bytes() == before
    assert not (tmp_path / "autosave.json.bak").exists()


def test_completed_run_is_identifiable_in_preview(tmp_path):
    game = create_game()
    game.finished = True
    save_slot(game, "slot-1", tmp_path)
    assert available_saves(tmp_path)[0].finished
    assert load_slot("slot-1", tmp_path).finished


def test_defeat_is_loadable_but_never_replaces_playable_backup(tmp_path):
    path = tmp_path / "slot-2.json"
    game = create_game()
    save_game(game, path)
    previous = path.read_bytes()
    game.current_location = "Grauholz"
    game.player.health = 0
    save_game(game, path)
    assert load_game(path).phase() == "defeat"
    restored, from_backup = load_with_backup(path)
    assert from_backup
    assert restored.player.is_alive
    (preview,) = available_saves(tmp_path)
    assert preview.from_backup
    assert preview.location == restored.current_location == "Zuhause"
    assert load_slot("slot-2", tmp_path).player.is_alive
    save_game(restored, path)
    assert (tmp_path / "slot-2.json.bak").read_bytes() == previous


@pytest.mark.parametrize("backup_state", ["missing", "corrupt", "defeat", "finished"])
def test_defeat_remains_visible_without_playable_backup(tmp_path, backup_state):
    game = create_game()
    game.player.health = 0
    path = save_slot(game, "slot-2", tmp_path)
    backup = tmp_path / "slot-2.json.bak"
    if backup_state == "corrupt":
        backup.write_bytes(b"broken")
    elif backup_state == "defeat":
        backup.write_bytes(path.read_bytes())
    elif backup_state == "finished":
        finished = create_game()
        finished.finished = True
        save_game(finished, backup)
    loaded, from_backup = load_with_backup(path)
    assert not from_backup
    assert loaded.phase() == "defeat"
    assert not available_saves(tmp_path)[0].from_backup


def test_save_checks_exact_bytes_copied_to_backup(tmp_path, monkeypatch):
    path = tmp_path / "slot-2.json"
    game = create_game()
    save_game(game, path)
    previous = path.read_bytes()
    original_read = Path.read_bytes

    def change_file_after_first_read(file):
        content = original_read(file)
        if file == path:
            file.write_bytes(b"broken")
        return content

    monkeypatch.setattr(Path, "read_bytes", change_file_after_first_read)
    save_game(game, path)
    assert (tmp_path / "slot-2.json.bak").read_bytes() == previous


@pytest.mark.parametrize(
    "section, field",
    [
        ("player", "level"),
        ("player", "max_health"),
        ("player", "attack_power"),
        ("enemy", "max_health"),
        ("enemy", "attack_power"),
        ("encounter", "base_health"),
        ("encounter", "base_attack"),
    ],
)
def test_overflowing_combat_stats_are_not_previewed(tmp_path, section, field):
    raw = _game_to_dict(create_game())
    forest = raw["locations"]["Finsterwald"]
    values = {
        "player": raw["player"],
        "enemy": forest["enemy"],
        "encounter": forest["encounters"][0],
    }
    values[section][field] = 10**400
    path = tmp_path / "slot-1.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError):
        load_game(path)
    assert not available_saves(tmp_path)
