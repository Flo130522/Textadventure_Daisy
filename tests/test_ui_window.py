"""Echte Tk-Buttons und lokale Saves. Unter Linux mit xvfb-run ausführbar."""

import os
import random
import sys
import tkinter as tk
from tkinter import ttk

import pytest

from daisy import persistence
from daisy.battle_view import BattleView
from daisy.models import Enemy
from daisy.ui import DaisyApp

pytestmark = pytest.mark.skipif(
    sys.platform.startswith("linux") and not os.environ.get("DISPLAY"),
    reason="Kein X-Display für das Tk-Fenster",
)


@pytest.fixture(scope="module")
def desktop(tmp_path_factory):
    # Eine Tk-Instanz pro Anwendung. Ein erneuter Tcl-Start im selben Windows-Prozess
    # kann an init.tcl scheitern, obwohl die erste Sitzung problemlos lief.
    with pytest.MonkeyPatch.context() as environment:
        folder = tmp_path_factory.mktemp("desktop")
        environment.chdir(folder)
        environment.setattr(persistence, "user_save_directory", lambda: folder)
        app = DaisyApp()
        try:
            yield app
        finally:
            app.destroy()


@pytest.fixture
def window(tmp_path, monkeypatch, desktop):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(persistence, "user_save_directory", lambda: tmp_path)
    errors = []
    monkeypatch.setattr("daisy.ui.messagebox.showerror", lambda *args: errors.append(args))
    monkeypatch.setattr("daisy.ui.messagebox.askyesno", lambda *args, **kwargs: False)
    app = desktop
    app.show_title()
    monkeypatch.setattr("daisy.ui.messagebox.showwarning", lambda *args: errors.append(args))
    app.report_callback_exception = lambda typ, value, tb: errors.append(value)
    state = random.getstate()
    random.seed(0)
    try:
        app.geometry("980x680")
        app.update()
        assert app.winfo_viewable()
        yield app
        assert not errors
    finally:
        random.setstate(state)
        app.show_title()


def buttons(parent):
    for child in parent.winfo_children():
        if isinstance(child, ttk.Button):
            yield child
        else:
            yield from buttons(child)


def click(window, *labels):
    for label in labels:
        visible = [button for button in buttons(window) if button.winfo_viewable()]
        match = next((button for button in visible if button["text"].startswith(label)), None)
        assert match is not None, (label, [button["text"] for button in visible])
        assert not match.instate(["disabled"])
        match.invoke()
        window.update_idletasks()


def travel(window, *destinations):
    for destination in destinations:
        click(window, "Reisen", destination)
        assert window.game.current_location == destination
        if window.interaction_mode == "battle":
            click(window, "Fliehen")


def win(window, name):
    assert window.interaction_mode == "battle"
    assert window.enemies[0].name == name
    assert window.save_button.instate(["disabled"])
    assert "Erkunden" not in window.status.get("1.0", "end")
    for _ in range(25):
        click(window, "Sprung")
        if window.interaction_mode != "battle":
            break
    assert window.game.player.defeated_enemies[name] == 1
    assert not window.save_button.instate(["disabled"])


def test_play_through_window_and_reload_all_endings(window):
    click(window, "Neues Abenteuer", "Gemeinsam frühstücken", "Im Versteck bleiben")
    click(window, "Das Haus verlassen", "Zu Leika gehen", "„Dann gehen wir")
    assert window.scene_label.winfo_viewable()
    before = window.story.get("1.0", "end")
    click(window, "Speichern", "Zurück")
    assert window.story.get("1.0", "end") == before
    click(window, "Speichern", "Slot 1", "Zum Titel", "Spielstand laden", "Slot 1")
    click(window, "Die Spur aufnehmen")
    travel(window, "Grauholz")
    click(window, "Dungeon")
    assert window.save_button.instate(["disabled"])
    click(window, "Fliehen")
    # Erst die Königin, dann die Quest auf dem Markt.
    travel(window, "Dorfmarkt", "Finsterwald")
    click(window, "Erkunden")
    win(window, "Spinnenkönigin")
    travel(window, "Dorfmarkt")
    click(window, "Erkunden", "Dem Händler zuerst helfen", "Zum Finsterwald aufbrechen")
    travel(window, "Finsterwald")
    assert window.scene_label.winfo_viewable()
    click(window, "„Dann beschützen", "Ausrüstung", "Spinnenfänger-Halsband", "Zurück")
    travel(window, "Hundewacht", "Rettungs-Hundehütte")
    click(window, "Heilkräuter für Jack", "Quest abgeben", "Heilkraut übergeben")
    assert window.scene_label.winfo_viewable()
    assert persistence.load_slot("autosave").story.current_node == "jack_recruit"
    click(window, "Jack im Team")
    travel(window, "Hundewacht", "Finsterwald", "Waldbaumhaus")
    assert window.scene_label.winfo_viewable()
    click(window, "Neben ihm warten", "Rasten & speichern", "Speichern", "Slot 2")
    click(window, "Zum Titel", "Spielstand laden", "Slot 2")
    assert "jack_memory_shared" in window.game.story.flags
    travel(window, "Finsterwald", "Magierturm")
    click(window, "Leo als Lehrer")
    assert window.game.story.party == ["Leika", "Bruno", "Jack", "Leo"]
    travel(window, "Finsterwald", "Hundewacht")
    for destination, enemy, decision in [
        ("Water-City", "Wächter des Heilsees", "Das Wegzeichen"),
        ("Bootswacht", "Oger-Aufseher", "Das Wegzeichen"),
        ("Wolkenstadt", "Dämonenhund", "Den Weg zum Säuresumpf"),
        ("Säuresumpf", "Kaltklinge", "Kaltklinge den Befreiten"),
        ("Feuerreich", "Höllenwache", None),
    ]:
        travel(window, destination)
        click(window, "Erkunden")
        win(window, enemy)
        if decision:
            click(window, decision)
    travel(window, "Schlosstor")
    click(window, "Den Drachen im Kampf")
    win(window, "Willy")
    click(window, "Das Tor zum Thronsaal")
    travel(window, "Thronsaal")
    click(window, "Den letzten Kampf")
    win(window, "Hubertus Snickers")
    click(window, "Speichern", "Slot 3")
    for label, ending in [
        ("Hubertus selbst", "revenge"),
        ("Hubertus den befreiten", "justice"),
        ("Seine Macht", "mercy"),
    ]:
        click(window, label, "Das Abenteuer beenden")
        assert window.interaction_mode == "finished"
        assert window.game.story.choices["final_choice"] == ending
        assert window.save_button.instate(["disabled"])
        click(window, "Zum Titel", "Spielstand laden", "Autosave")
        assert window.interaction_mode == "finished"
        click(window, "Zum Titel", "Spielstand laden", "Slot 3")


def test_full_inventory_does_not_hide_navigation(window):
    click(window, "Neues Abenteuer")
    game = window.game
    game.story.complete = True
    game.current_location = "Dorfbaumhaus"
    game.player.level = 6
    game.player.inventory = [f"Beute {i}" for i in range(game.player.inventory_capacity)]
    window.show_game()
    window.update()
    assert "Beute 19" in window.status.get("1.0", "end")
    assert window.status.yview()[1] < 1
    click(window, "Inventar ausmisten", "Nächste Seite", "Nächste Seite", "Nächste Seite")
    click(window, "Beute 19", "Zurück", "Speichern", "Slot 1", "Zum Titel")
    assert "Beute 19" not in persistence.load_slot("slot-1").player.inventory


def test_recovery_preview_and_report_after_primaries_are_lost(window):
    click(window, "Neues Abenteuer", "Speichern", "Slot 1")
    game = window.game
    persistence.save_slot(game, "slot-1")
    persistence.slot_path("slot-1").write_text("{}", encoding="utf-8")
    click(window, "Zum Titel", "Spielstand laden", "Slot 1 (Sicherung)")
    assert "Sicherung" in window.story.get("1.0", "end")


def test_shortcuts_history_and_group_target_selection(window):
    click(window, "Neues Abenteuer", "Speichern")
    window.focus_force()
    window.update()
    window.event_generate("<Escape>")
    window.update()
    assert window.interaction_mode == "story"
    window.event_generate("<KeyPress-1>")
    window.update()
    assert window.game.story.current_node == "morning_father"
    click(window, "Verlauf")
    assert any(
        "Verlauf" in child.title()
        for child in window.winfo_children()
        if child.winfo_class() == "Toplevel"
    )
    window.game.story.complete = True
    window.game.current_location = "Feuerreich"
    window.game.story.party = ["Bruno", "Leo", "Leika", "Jack"]
    window.show_game()
    window.update()
    group = window.game.create_encounter_group(random.Random(5))
    window.start_battle(group)
    window.update()
    click(window, "Biss", "Ziel 5")
    assert group[-1].health < group[-1].max_health
    assert group[0].health == group[0].max_health
    click(window, "Fliehen")
    assert window.interaction_mode == "world"


def test_five_visible_rows_resize_and_update_without_overlapping(desktop):
    window = tk.Toplevel(desktop)
    try:
        view = BattleView(window)
        view.pack(fill="x")
        enemies = [Enemy("Dämonenhund-Späher (Level 5)", 50, 5, max_health=100) for _ in range(5)]
        enemies[0].statuses = {"Vorbereitung": 1, "Lähmung": 1, "Verteidigung": 1, "Geschwächt": 2}
        view.show(enemies)
        for width in (528, 760):
            window.geometry(f"{width}x180")
            window.update()
            assert view.winfo_viewable()
            assert view.winfo_height() <= 175
            labels = []
            lines = []
            for item in view.find_all():
                if view.type(item) == "text":
                    x1, y1, x2, y2 = view.bbox(item)
                    assert 0 <= x1 < x2 <= width
                    assert 0 <= y1 < y2 <= view.winfo_height()
                    for left, top, right, bottom in labels:
                        assert x2 <= left or x1 >= right or y2 <= top or y1 >= bottom
                    labels.append((x1, y1, x2, y2))
                elif view.type(item) == "line":
                    x1, _, x2, _ = view.coords(item)
                    lines.append(x2 - x1)
            assert len(lines) == 10
            assert lines[0] > width - 60
            assert lines[1] == pytest.approx(lines[0] / 2)

        enemies[0].take_damage(50)
        view.show(enemies[:1])
        window.update()
        assert sum(view.type(item) == "line" for item in view.find_all()) == 1
        assert "0/100 LP" in [
            view.itemcget(item, "text") for item in view.find_all() if view.type(item) == "text"
        ]
        view.show([])
        assert not view.find_all()
    finally:
        window.destroy()
