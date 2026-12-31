"""Kampfstatus und responsive Gegnerleisten ohne Spielstandszugriff."""

import os
import sys
import tkinter as tk

import pytest

from daisy.battle_view import BattleView, status_text
from daisy.models import Enemy


def test_enemy_effect_labels_only_report_active_statuses():
    enemy = Enemy("Riesenspinne", 24, 5, status_effect="Vergiftung")
    assert status_text(enemy) == ""
    enemy.statuses.update({"Vorbereitung": 1, "Geschwächt": 2, "Lähmung": 0})
    assert status_text(enemy) == "Holt aus · Geschwächt ×2"
    enemy.statuses = {"Lähmung": 1, "Verteidigung": 1}
    assert status_text(enemy) == "Blockt · Gelähmt"


@pytest.mark.skipif(
    sys.platform.startswith("linux") and not os.environ.get("DISPLAY"),
    reason="Kein X-Display für das Tk-Fenster",
)
def test_five_visible_rows_resize_and_update_without_overlapping():
    window = tk.Tk()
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
