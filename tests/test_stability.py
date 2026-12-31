"""Regressionen für ungewöhnliche Reihenfolgen und sichere Zustandswechsel."""

import json

import pytest

from daisy.persistence import _game_to_dict, load_game, save_game
from daisy.story import QuestState, StoryEngine
from daisy.world import create_game


def spider_quest(**changes):
    fields = dict(
        title="Pfad",
        description="Spinne besiegen",
        objective_type="defeat_enemy",
        objective_target="Spinnenkönigin",
        reward_experience=60,
        reward_items=["Spinnenfänger-Halsband"],
    )
    fields.update(changes)
    return QuestState(**fields)


@pytest.mark.parametrize("evidence", ["flag", "statistics", "processed"])
def test_load_repairs_early_boss_quest_without_writing_source(tmp_path, evidence):
    game = create_game()
    game.story.complete = True
    game.current_location = "Finsterwald"
    enemy = game.location.enemy
    enemy.health = 0
    if evidence == "flag":
        game.story.flags.add("defeated:Spinnenkönigin")
    elif evidence == "statistics":
        game.player.record_victory(enemy.name)
    else:
        enemy.victory_processed = True
    game.story.quests["clear_spider_nest"] = spider_quest()
    path = tmp_path / "stuck.json"
    path.write_text(json.dumps(_game_to_dict(game)), encoding="utf-8")
    original = path.read_bytes()
    loaded = load_game(path)
    assert loaded.story.quests["clear_spider_nest"].completed
    assert loaded.activate_story_for_location()
    assert loaded.story.current_node == "bruno_recruit"
    assert path.read_bytes() == original
    save_game(loaded, tmp_path / "fixed.json")
    again = load_game(tmp_path / "fixed.json")
    assert _game_to_dict(again) == _game_to_dict(loaded)
    assert loaded.player.inventory.count("Spinnenfänger-Halsband") == 1


def test_dead_pacified_enemy_is_not_a_victory():
    game = create_game()
    game.locations["Finsterwald"].enemy.health = 0
    game.story.quests["clear_spider_nest"] = spider_quest()
    game.reconcile_completed_objectives()
    assert not game.story.quests["clear_spider_nest"].completed


def test_repeatable_hunt_does_not_count_old_victories():
    game = create_game()
    game.player.defeated_enemies["Spinnenkönigin"] = 4
    game.story.quests["hunt"] = spider_quest(target=3)
    game.reconcile_completed_objectives()
    assert game.story.quests["hunt"].progress == 0


def test_early_victory_reward_overflow_and_reconciliation_are_idempotent():
    game = create_game()
    game.story.flags.add("defeated:Spinnenkönigin")
    game.player.inventory = ["Ballast"] * game.player.inventory_capacity
    game.story.quests["clear_spider_nest"] = spider_quest()
    game.reconcile_completed_objectives()
    snapshot = _game_to_dict(game)
    assert game.reconcile_completed_objectives() == []
    assert _game_to_dict(game) == snapshot
    assert game.location.items.count("Spinnenfänger-Halsband") == 1


def test_completed_story_choice_cannot_be_replayed():
    game = create_game()
    game.story.current_node = "bruno_recruit"
    StoryEngine(game).choose("protect")
    before = _game_to_dict(game)
    with pytest.raises(ValueError):
        StoryEngine(game).choose("protect")
    assert _game_to_dict(game) == before


def test_pacified_willy_can_never_pay_combat_rewards(tmp_path):
    game = create_game()
    game.current_location = "Schlosstor"
    game.story.current_node = "willy_choice"
    game.choose_story("free")
    path = tmp_path / "peace.json"
    save_game(game, path)
    for candidate in (game, load_game(path)):
        before = _game_to_dict(candidate)
        assert candidate.complete_victory(candidate.location.enemy) == []
        assert candidate.reconcile_completed_objectives() == []
        assert _game_to_dict(candidate) == before
        assert "defeated:Willy" not in candidate.story.flags
