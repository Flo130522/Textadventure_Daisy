"""CLI-Fehlerpfade mit isolierten Dateien und echten Menüaufrufen."""

from unittest.mock import Mock

import pytest

from daisy.game import main
from daisy.persistence import load_game, save_game
from daisy.story import QuestState
from daisy.world import create_game


def test_cli_repaired_save_recruits_bruno_and_survives_save_and_retreat(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    game = create_game()
    game.story.complete = True
    game.current_location = "Finsterwald"
    game.location.enemy.health = 0
    game.location.enemy.victory_processed = True
    game.story.quests["clear_spider_nest"] = QuestState(
        title="Spinnennest",
        description="Besiege die Spinnenkönigin",
        objective_type="defeat_enemy",
        objective_target="Spinnenkönigin",
        reward_experience=60,
    )
    save_game(game)
    repaired = load_game()
    answers = iter(["1", "1", "5", "6"])
    messages = []
    repaired.run(lambda _: next(answers), messages.append)
    restored = load_game()
    assert "Bruno" in restored.story.party
    assert restored.story.quests["clear_spider_nest"].completed
    assert "Spielstand gespeichert." in messages
    enemy = restored.locations["Water-City"].enemy
    before = (enemy.health, restored.player.health)
    restored._battle(enemy, lambda _: "3", messages.append)
    assert (enemy.health, restored.player.health) == before


def test_cli_failed_save_does_not_end_session(monkeypatch):
    game = create_game()
    game.story.complete = True
    monkeypatch.setattr("daisy.persistence.save_game", Mock(side_effect=OSError("full")))
    inputs = iter(["5", "6"])
    messages = []
    game.run(lambda _: next(inputs), messages.append)
    assert any("fehlgeschlagen" in message for message in messages)
    assert not any(message == "Spielstand gespeichert." for message in messages)


def test_cli_rest_save_failure_does_not_claim_success(monkeypatch):
    game = create_game()
    game.current_location = "Dorfbaumhaus"
    monkeypatch.setattr("daisy.persistence.save_game", Mock(side_effect=OSError("full")))
    messages = []
    game._rest(messages.append)
    assert any("fehlgeschlagen" in message for message in messages)


def test_cli_bad_load_can_return_to_new_game(tmp_path, monkeypatch):
    path = tmp_path / "bad.json"
    path.write_text("broken", encoding="utf-8")
    monkeypatch.setattr("daisy.persistence.DEFAULT_SAVE_FILE", path)
    monkeypatch.setattr("daisy.persistence.load_with_backup", Mock(side_effect=ValueError("bad")))
    game = create_game()
    game.story.complete = True
    monkeypatch.setattr("daisy.world.create_game", lambda: game)
    inputs = iter(["2", "1", "6"])
    messages = []
    main(lambda _: next(inputs), messages.append)
    assert any("nicht geladen" in message for message in messages)


@pytest.mark.parametrize("primary", [None, "kaputt"])
def test_cli_announces_and_loads_backup_without_rewriting_it(tmp_path, monkeypatch, primary):
    monkeypatch.chdir(tmp_path)
    game = create_game()
    game.story.complete = True
    path = tmp_path / "saved_game.json"
    backup = tmp_path / "saved_game.json.bak"
    save_game(game, backup)
    before = backup.read_bytes()
    if primary:
        path.write_text(primary, encoding="utf-8")
    inputs = iter(["0", "2", "6"])
    messages = []
    main(lambda _: next(inputs), messages.append)
    assert any(".bak" in message for message in messages)
    assert any("Zuhause" in message for message in messages)
    assert backup.read_bytes() == before
    assert path.exists() == bool(primary)
