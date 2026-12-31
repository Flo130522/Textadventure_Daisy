"""Menüdurchläufe ohne künstliche Siege, freigeschaltete Reisen oder Storyflags."""

import random

import pytest

from daisy.models import EncounterTemplate
from daisy.world import create_game
from tools.simulate_balance import DUNGEONS, Strategy, simulate


@pytest.mark.parametrize("ending", ["revenge", "justice", "mercy"])
@pytest.mark.parametrize("fight_willy", [True, False])
@pytest.mark.parametrize("early_queen", [True, False])
def test_play_through_cli(ending, fight_willy, early_queen):
    strategy = Strategy(ending=ending, early_queen=early_queen, fight_willy=fight_willy)
    game = simulate(0, strategy).game
    assert game.finished and game.player.is_alive
    assert game.story.party == ["Leika", "Bruno", "Jack", "Leo"]
    assert game.story.choices["final_choice"] == ending
    assert {f for f in game.story.flags if f.startswith("ending_")} == {f"ending_{ending}"}
    assert ("defeated:Willy" in game.story.flags) == fight_willy
    assert ("freed_willy" in game.story.flags) != fight_willy
    assert ("killed_kaltklinge" in game.story.flags) == fight_willy
    assert game.story.choices["jack_backpack_memory"] == (
        "wait_for_jack" if early_queen else "make_room"
    )
    assert ("pushed_leika_away" in game.story.flags) == early_queen
    assert len(game.story.quests) == 4
    assert all(q.completed and q.rewards_claimed for q in game.story.quests.values())
    assert game.player.inventory.count("Spinnenfänger-Halsband") == 1
    assert game.player.inventory.count("Runenhalsband") == 1
    assert game.player.defeated_enemies["Spinnenkönigin"] == 1
    # 290 Quest-EP, 1615 Pflichtkampf-EP und optional 300 für Willy.
    assert (game.player.level, game.player.experience) == ((7, 105) if fight_willy else (6, 405))


def test_optional_memory_can_be_skipped():
    game = simulate(1, Strategy(memory=False, equip=False)).game
    assert game.finished
    assert "jack_memory_shared" not in game.story.flags
    assert game.story.friendship["Jack"] == 6
    assert not game.player.equipment


def test_bite_can_survive_the_formerly_lethal_travel_group():
    game = simulate(0, Strategy(attack="Biss", flee_from=None)).game
    assert game.finished
    assert any("(Level " in enemy for enemy in game.player.defeated_enemies)


def test_dungeon_defeat_stops_the_cli():
    result = simulate(0, Strategy(), "Feuerreich")
    assert result.entry_level == 5
    assert not result.dungeon_won
    assert result.game.phase() == "defeat"


@pytest.mark.parametrize("place", DUNGEONS)
def test_dungeon_on_campaign_route(place):
    result = simulate(3, Strategy(), place)
    assert result.dungeon_won
    assert not result.game.finished
    assert result.game.player.inventory[-1] in result.game.location.dungeon_loot


@pytest.mark.parametrize("dungeon", [False, True])
@pytest.mark.parametrize(("seed", "size"), [(2, 1), (1, 2), (7, 3), (0, 4), (5, 5)])
def test_groups_scale_health_and_damage_but_keep_rewards(seed, size, dungeon):
    game = create_game()
    game.current_location = "Feuerreich"
    game.story.party = ["Leika", "Bruno", "Jack", "Leo"]
    game.player.level = 5
    template = EncounterTemplate("Lavamolch", 70, 12, 55)
    game.location.encounters = [template]

    group = game.create_encounter_group(random.Random(seed), dungeon=dungeon)

    assert len(group) == size
    assert sum(enemy.reward is not None for enemy in group) == int(dungeon)
    scales = [1, 1, 5 / 6, 5 / 7, 5 / 8] if dungeon else [1, 1, 4 / 5, 4 / 6, 4 / 7]
    factor = scales[size - 1]
    for enemy in group:
        level = int(enemy.name.split()[-1].removesuffix(")"))
        assert level in {4, 5, 6}
        assert enemy.health == enemy.max_health == round((70 + 12 * level) * factor)
        assert enemy.attack_power == round((12 + 2 * level) * factor)
        assert enemy.experience_reward == 55 + 8 * level
