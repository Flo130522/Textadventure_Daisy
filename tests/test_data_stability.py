"""Autorenfehler werden vor Zustandsänderungen verständlich abgewiesen."""

import json

import pytest

from daisy.story import STORY_FILE, QuestState, load_story, load_story_guidance
from daisy.world import create_game


@pytest.mark.parametrize(
    "effects",
    [
        {"flags": "typo"},
        {"friendship": {"character": "Jack", "points": "3"}},
        {"start_quest": []},
        {"add_items": [None]},
        {"heal_full": "yes"},
        {"start_quest": {"id": "x", "title": "x", "description": "x", "reward_items": "x"}},
    ],
)
def test_bad_effect_payload_is_rejected(tmp_path, effects):
    data = json.loads(STORY_FILE.read_text(encoding="utf-8"))
    data["nodes"][0]["choices"][0]["effects"] = effects
    path = tmp_path / "story.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises((ValueError, TypeError)):
        load_story(path)


def test_guidance_rejects_unknown_quest(tmp_path):
    data = json.loads(STORY_FILE.read_text(encoding="utf-8"))
    data["guidance"][0]["conditions"] = {"quest_completed": "typo"}
    path = tmp_path / "story.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(ValueError, match="Quest"):
        load_story_guidance(path)


def test_turn_in_only_consumes_items_for_selected_quest():
    game = create_game()
    for name in ("first", "selected"):
        game.story.quests[name] = QuestState(
            name, name, objective_type="deliver_item", objective_target="Heilkraut"
        )
    game.player.inventory = ["Heilkraut"]
    game.turn_in_quest("selected")
    assert game.story.quests["selected"].completed
    assert not game.story.quests["first"].completed
