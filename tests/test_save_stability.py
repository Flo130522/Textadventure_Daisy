"""Fehlerhafte Dateien und unterbrochene Schreibvorgänge in isolierten Verzeichnissen."""

import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from daisy.persistence import _game_to_dict, available_saves, load_game, load_slot, save_slot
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
