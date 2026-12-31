"""Zustandsübergänge zwischen Welt, Story und Kampf in ungewöhnlichen Reihenfolgen."""

import random

import pytest

from daisy.persistence import load_game, save_game
from daisy.story import QuestState, StoryEngine
from daisy.world import create_game


def answer(game, *ids):
    for choice_id in ids:
        assert game.phase() == "story"
        game.choose_story(choice_id)


def test_pass_through_market_visit_hut_and_forest_before_starting_hunt(tmp_path):
    game = create_game()
    answer(game, "mother", "continue", "resist", "leave_house", "meet_leika", "accept", "begin")
    assert "Erkunden" in game.primary_objective()
    rng = random.Random(5)

    def travel(*destinations):
        for destination in destinations:
            assert game.start_journey(destination, rng) == []
            assert game.current_location == destination

    hut = "Rettungs-Hundehütte"
    travel("Grauholz", "Dorfmarkt", "Finsterwald", "Hundewacht", hut)
    game.explore()
    assert "met_jack" not in game.story.flags
    assert not game.locations["Dorfmarkt"].visited
    travel("Hundewacht", "Finsterwald")
    enemy = game.explore().enemy
    while enemy.is_alive:
        game.attack(enemy, random.Random(7), game.player.attacks[1])
        if enemy.is_alive:
            game.enemy_attack(enemy, random.Random(2))
    game.complete_victory(enemy)
    assert not game.activate_story_for_location()

    path = tmp_path / "forest.json"
    save_game(game, path)
    game = load_game(path)
    travel("Dorfmarkt")
    game.explore()
    answer(game, "trust_leika", "accept")
    assert "Bruno" in game.primary_objective()
    assert game.player.experience == 110 + 30 + 60 - 100
    travel("Finsterwald")
    answer(game, "need_strength")
    travel("Dorfmarkt", "Finsterwald")
    game.explore()
    save_game(game, path)
    game = load_game(path)
    assert game.story.party == ["Leika", "Bruno"]
    assert game.player.inventory.count("Spinnenfänger-Halsband") == 1
    assert game.player.experience == 100
    assert game.complete_victory(game.location.enemy) == []
    travel("Hundewacht", hut)
    assert game.story.current_node == "jack_meeting"


def test_reconcile_requires_matching_location_and_single_visit():
    game = create_game()
    game.locations["Dorfmarkt"].visited = True
    for name, count, place in [("once", 1, None), ("twice", 2, None), ("elsewhere", 1, "Zuhause")]:
        game.story.quests[name] = QuestState(
            name,
            "Test",
            target=count,
            objective_type="visit_location",
            objective_target="Dorfmarkt",
            objective_location=place,
            reward_experience=10,
        )
    game.reconcile_completed_objectives()
    assert game.story.quests["once"].completed
    assert game.story.quests["twice"].progress == game.story.quests["elsewhere"].progress == 0
    assert game.reconcile_completed_objectives() == []
    assert game.player.experience == 10


def test_partial_delivery_and_cli_join_immediately_after_last_herb(tmp_path):
    game = create_game()
    game.current_location = "Rettungs-Hundehütte"
    game.story.current_node = "jack_meeting"
    game.story.flags.add("bruno_joined")
    game.player.inventory = ["Heilkraut"]
    answer(game, "promise")
    assert "Quest abgeben" in game.primary_objective()
    game.submit_quest("gather_herbs_for_jack")
    assert game.phase() == "world"
    assert "Heilkräuterhöhle" in game.primary_objective()
    game.start_journey("Hundewacht")
    game.start_journey("Heilkräuterhöhle", random.Random(5))
    game.explore()
    game.start_journey("Rettungs-Hundehütte")
    save_game(game, tmp_path / "jack.json")
    game = load_game(tmp_path / "jack.json")
    answers = iter(["12", "1", "1", "6"])
    game.run(lambda _: next(answers), lambda _: None)
    assert game.story.party == ["Jack"]
    assert game.story.quests["gather_herbs_for_jack"].rewards_claimed
    assert game.player.experience == 50
    assert game.player.inventory.count("Heilkraut") == 2


@pytest.mark.parametrize(
    "start, destination, choice, flag",
    [
        ("Feuerreich", "Schlosstor", "2", "defeated:Höllenwache"),
        ("Schlosstor", "Thronsaal", "1", "willy_resolved"),
    ],
)
def test_fight_choice_starts_battle_and_flee_allows_retry_after_reload(
    tmp_path, start, destination, choice, flag
):
    game = create_game()
    game.story.complete = True
    game.current_location = start
    game.story.flags.add(flag)
    game.start_journey(destination)
    assert game.phase() == "story"
    answers = iter([choice, "1", "2", "3", "6"])
    messages = []
    game.run(lambda _: next(answers), messages.append)
    enemy = game.location.enemy
    assert 0 < enemy.health < enemy.max_health
    assert "Daisy zieht sich zurück." in messages
    assert "Erkunden" in game.primary_objective()
    path = tmp_path / "retry.json"
    save_game(game, path)
    loaded = load_game(path)
    assert loaded.explore().enemy == enemy
    assert loaded.phase() == "world"


@pytest.mark.parametrize("phase", ["finished", "defeat"])
def test_terminal_state_never_enters_dialog_or_world(phase):
    game = create_game()
    game.current_location = "Dorfbaumhaus"
    game.player.health = 0 if phase == "defeat" else 10
    game.finished = phase == "finished"
    game.player.inventory = ["Stein"]
    assert game.phase(in_battle=True) == phase
    messages = []
    game.run(lambda _: pytest.fail("Unerwartete Aktion"), messages.append)
    assert "abgeschlossen" in messages[-1] or "besiegt" in messages[-1]
    assert not game.travel("Grauholz")
    assert not game.start_journey("Grauholz")
    assert not game.explore().messages
    assert not game.location.visited
    assert game.rest() is None
    assert game.discard_inventory_stack("Stein") == 0
    assert not game.activate_story_for_location()
    with pytest.raises(ValueError):
        StoryEngine(game).choose("father")


def test_cli_rejects_non_decimal_digits_and_extreme_input():
    game = create_game()
    game.story.complete = True
    inputs = iter(["2", "²", "2", "1" * 5000, "6"])
    messages = []
    game.run(lambda _: next(inputs), messages.append)
    assert messages.count("Dieses Reiseziel gibt es nicht.") == 2
