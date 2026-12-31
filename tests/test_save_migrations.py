"""Feste Saves aus früheren Programmständen. Tests schreiben nur in tmp_path."""

import json
import random
from copy import deepcopy
from pathlib import Path

import pytest

from daisy.persistence import (
    SAVE_VERSION,
    _game_to_dict,
    _migrate_save,
    load_game,
    load_with_backup,
    save_game,
)
from daisy.world import create_game

FIXTURES = Path(__file__).parent / "fixtures" / "saves"


@pytest.mark.parametrize("name", ["v1-pre-story", "v1-prologue", "v1-forest", "v2-blocked"])
def test_historical_save_can_continue_after_round_trip(name, tmp_path):
    source = FIXTURES / f"{name}.json"
    original = source.read_bytes()
    game = load_game(source)
    assert source.read_bytes() == original
    assert len(game.locations) == 19

    # Vor dem Weiterspielen bereits die Migration bzw. Reparatur erneut laden.
    path = tmp_path / "converted.json"
    save_game(game, path)
    assert json.loads(path.read_bytes())["save_version"] == SAVE_VERSION
    loaded = load_game(path)
    assert _game_to_dict(loaded) == _game_to_dict(game)

    if name == "v1-prologue":
        assert loaded.story.choices == {"prologue_morning": "father"}
        assert "Feuerreich" in loaded.locations["Säuresumpf"].connections
        for choice in ("continue", "hide", "leave_house", "meet_leika", "accept", "begin"):
            loaded.choose_story(choice)
        assert loaded.travel("Grauholz")
    if name == "v1-pre-story":
        assert loaded.player.inventory == ["Heilkraut"]
        assert loaded.locations["Zuhause"].visited
        assert loaded.locations["Zuhause"].items == []
        assert not loaded.story.choices
    assert loaded.story.party == ["Leika"]
    if loaded.current_location == "Grauholz":
        assert loaded.travel("Dorfmarkt")
        loaded.explore()
        assert loaded.story.current_node == "market_aftermath"
        loaded.choose_story("help")
        loaded.choose_story("accept")
    if name == "v1-forest":
        # Der alte Auftrag am Dorfmarkt war bereits erledigt.
        assert loaded.player.experience == 0
        assert loaded.story.quests["trace_collectors"].rewards_claimed
        assert loaded.story.friendship["Leika"] == 4

    assert loaded.travel("Finsterwald")
    encounter = loaded.explore()
    rng = random.Random(74)
    if name == "v2-blocked":
        assert encounter.enemy is None
        assert loaded.player.level == 2
        assert loaded.player.experience == 100  # 110 Sieg + 30 Markt + 60 Quest − 100 Aufstieg
    else:
        enemy = encounter.enemy
        assert enemy.name == "Spinnenkönigin"
        while enemy.is_alive and loaded.player.is_alive:
            loaded.attack(enemy, rng, loaded.player.attacks[1])
            if enemy.is_alive:
                loaded.enemy_turn(enemy, rng)
        assert loaded.player.is_alive
        loaded.complete_victory(enemy)
        assert loaded.activate_story_for_location()

    assert loaded.story.current_node == "bruno_recruit"
    loaded.choose_story("protect")
    save_game(loaded, path)
    again = load_game(path)
    assert again.story.party == ["Leika", "Bruno"]
    assert again.story.quests["clear_spider_nest"].rewards_claimed
    assert again.player.inventory.count("Spinnenfänger-Halsband") == 1
    assert again.player.experience == loaded.player.experience
    assert not again.activate_story_for_location()
    assert source.read_bytes() == original


def test_explicit_v1_upgrade_is_repeatable_and_keeps_raw_data():
    raw = json.loads((FIXTURES / "v1-pre-story.json").read_bytes())
    raw["save_version"] = 1
    original = deepcopy(raw)
    migrated = _migrate_save(raw)
    assert migrated["save_version"] == 2
    assert _migrate_save(migrated) == migrated
    assert raw == original


def test_legacy_fallback_already_resaved_as_v2_recovers_market_quest(tmp_path):
    game = create_game()
    game.story.complete = True
    game.story.chapter = "Kapitel I – Asche über Grauholz"
    game.current_location = "Dorfmarkt"
    game.player.inventory.append("Silberner Schlüssel")
    path = tmp_path / "old.json"
    path.write_text(json.dumps(_game_to_dict(game)), encoding="utf-8")
    loaded = load_game(path)
    assert loaded.player.inventory == ["Silberner Schlüssel"]
    assert loaded.story.party == ["Leika"]
    loaded.explore()
    assert loaded.story.current_node == "market_aftermath"


def test_old_final_location_returns_to_reachable_last_town(tmp_path):
    raw = json.loads((FIXTURES / "v1-pre-story.json").read_bytes())
    raw["current_location"] = "Chihuahua-Höllenreich"
    raw["locations"]["Chihuahua-Höllenreich"]["enemy"]["health"] = 23
    raw["player"]["defeated_enemies"]["Spinnen-Monster"] = 1
    path = tmp_path / "old.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    loaded = load_game(path)
    assert loaded.current_location == "Hundewacht"
    assert loaded.locations["Thronsaal"].enemy.health == 23
    assert loaded.travel("Finsterwald")
    assert loaded.location.enemy.is_alive
    assert loaded.travel("Dorfmarkt")


@pytest.mark.parametrize("name", ["v1-prologue", "v1-forest"])
def test_legacy_final_choice_after_hubertus_is_not_replayed(name, tmp_path):
    # Synthetische Finalszene auf den beiden alten Karten mit 13 und 19 Orten.
    raw = json.loads((FIXTURES / f"{name}.json").read_bytes())
    raw["current_location"] = "Thronsaal"
    raw["locations"]["Thronsaal"]["enemy"]["health"] = 0
    raw["locations"]["Schlosstor"]["enemy"]["health"] = 0
    raw["story"].update(
        current_node="final_choice",
        complete=False,
        party=["Leika", "Bruno", "Jack", "Leo"],
        flags=[
            "freed_willy",
            "willy_resolved",
            "defeated:Hubertus Snickers",
            "final_battle_started",
            "triggered:hubertus_ending",
        ],
    )
    path = tmp_path / "legacy.json"
    path.write_text(json.dumps(raw), encoding="utf-8")
    game = load_game(path)
    assert game.location.enemy.victory_processed
    assert not game.locations["Schlosstor"].enemy.victory_processed
    assert "defeated:Willy" not in game.story.flags
    assert game.complete_victory(game.location.enemy) == []
    game.choose_story("mercy")
    game.choose_story("end")
    assert game.finished
    save_game(game, path)
    restored = load_game(path)
    assert restored.finished
    assert restored.player.experience == raw["player"]["experience"]
    assert restored.story.choices["final_choice"] == "mercy"


@pytest.mark.parametrize(
    "field, value",
    [
        ("target", 2),
        ("objective_target", "Spinne"),
        ("objective_type", "deliver_item"),
        ("objective_location", "Grauholz"),
    ],
)
def test_incompatible_active_quest_recovers_from_known_good_backup(tmp_path, field, value):
    original = (FIXTURES / "v2-blocked.json").read_bytes()
    path = tmp_path / "slot-1.json"
    backup = tmp_path / "slot-1.json.bak"
    backup.write_bytes(original)
    raw = json.loads(original)
    raw["story"]["quests"]["clear_spider_nest"][field] = value
    path.write_text(json.dumps(raw), encoding="utf-8")
    with pytest.raises(ValueError, match="clear_spider_nest"):
        load_game(path)
    restored, from_backup = load_with_backup(path)
    assert from_backup
    assert restored.story.quests["clear_spider_nest"].completed
    save_game(restored, path)
    assert backup.read_bytes() == original
