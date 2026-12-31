"""GUI-Handler ohne Display; keine Zugriffe auf persönliche Spielstände."""

from unittest.mock import Mock

import pytest

from daisy.models import Enemy
from daisy.persistence import _game_to_dict
from daisy.ui import DaisyApp
from daisy.world import create_game


@pytest.fixture
def app(monkeypatch):
    instance = object.__new__(DaisyApp)
    instance.game = create_game()
    instance.enemies = []
    instance.active_slot = None
    for method in (
        "log",
        "refresh",
        "set_actions",
        "show_story_image",
        "refresh_battle_status",
        "set_persistent_navigation_enabled",
        "show_title",
        "destroy",
        "show_game",
    ):
        setattr(instance, method, Mock())
    monkeypatch.setattr("daisy.ui.available_saves", lambda: [])
    monkeypatch.setattr("daisy.ui.save_slot", Mock())
    monkeypatch.setattr("daisy.ui.autosave", Mock())
    monkeypatch.setattr("daisy.ui.messagebox.showerror", Mock())
    monkeypatch.setattr("daisy.ui.messagebox.askyesno", Mock(return_value=False))
    return instance


@pytest.mark.parametrize("save", [False, True])
def test_save_menu_returns_to_story(app, save):
    app.show_save_actions()
    if save:
        app.save_to_slot("slot-1")
    else:
        actions = app.set_actions.call_args.args[0]
        actions[-1][1]()
    labels = [action[0] for action in app.set_actions.call_args.args[0]]
    assert "Mit Papa sprechen" in labels
    assert "Reisen" not in labels


def test_direct_world_handlers_cannot_escape_story(app):
    app.game.player.inventory.append("Heilkraut")
    app.game.player.health = 50
    before = _game_to_dict(app.game)
    app.travel("Grauholz")
    app.explore()
    app.use_consumable("Heilkraut")
    assert _game_to_dict(app.game) == before


def test_direct_save_is_blocked_in_battle(app, monkeypatch):
    save = Mock()
    monkeypatch.setattr("daisy.ui.save_slot", save)
    app.game.story.complete = True
    app.enemies = [Enemy("Test", 20, 1)]
    app.save_to_slot("slot-1")
    save.assert_not_called()


@pytest.mark.parametrize("exit_method", ["close_game", "return_to_title"])
def test_cancel_exit_keeps_battle(app, exit_method):
    app.game.story.complete = True
    enemy = Enemy("Test", 20, 1)
    app.enemies = [enemy]
    getattr(app, exit_method)()
    assert app.enemies == [enemy]
    app.destroy.assert_not_called()
    app.show_title.assert_not_called()


def test_confirmed_exit_retreats_then_saves(app, monkeypatch):
    app.game.story.complete = True
    enemy = app.game.locations["Finsterwald"].enemy
    enemy.health = 23
    app.enemies = [enemy]
    monkeypatch.setattr("daisy.ui.messagebox.askyesno", lambda *a: True)
    saved = []
    monkeypatch.setattr("daisy.ui.autosave", lambda game: saved.append(_game_to_dict(game)))
    app.close_game()
    assert not app.enemies
    assert saved[0]["locations"]["Finsterwald"]["enemy"]["health"] == 23
    app.destroy.assert_called_once()


def test_exit_save_failure_keeps_window_open_after_retreat(app, monkeypatch):
    app.game.story.complete = True
    app.enemies = [Enemy("Test", 20, 1)]
    monkeypatch.setattr("daisy.ui.messagebox.askyesno", lambda *a: True)
    monkeypatch.setattr("daisy.ui.autosave", Mock(side_effect=OSError("disk full")))
    app.close_game()
    assert not app.enemies
    app.destroy.assert_not_called()


@pytest.mark.parametrize("state", ["dead", "finished"])
def test_terminal_states_do_not_offer_world_actions_or_save_dead_player(app, state, monkeypatch):
    app.game.story.complete = True
    if state == "dead":
        app.game.player.health = 0
    else:
        app.game.finished = True
    app.show_main_actions()
    labels = [action[0] for action in app.set_actions.call_args.args[0]]
    assert "Reisen" not in labels
    if state == "dead":
        save = Mock()
        monkeypatch.setattr("daisy.ui.save_slot", save)
        app.save_to_slot("slot-1")
        save.assert_not_called()


def test_bad_load_keeps_existing_game(app, monkeypatch):
    old = app.game
    monkeypatch.setattr("daisy.ui.load_slot", Mock(side_effect=ValueError("bad save")))
    app.load_saved_game(slot="slot-1")
    assert app.game is old
    app.show_game.assert_not_called()
