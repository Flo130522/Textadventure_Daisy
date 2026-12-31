"""Platzsparende Gegneranzeige für die Desktop-Oberfläche."""

from __future__ import annotations

import tkinter as tk
from tkinter import font

from .models import Enemy

PANEL = "#101e28"
TRACK = "#243542"
INSET = "#0b151e"
GOLD = "#f0bf74"
TEXT = "#f5ebd7"
MUTED = "#a9bdc6"
DANGER = "#e7806f"
ROW_HEIGHT = 33


def status_text(enemy: Enemy) -> str:
    """Aktive Effekte statt der Fähigkeiten anzeigen, die ein Gegner austeilt."""

    labels = []
    effects = enemy.statuses
    if effects.get("Vorbereitung", 0) > 0:
        labels.append("Holt aus")
    if effects.get("Verteidigung", 0) > 0:
        labels.append("Blockt")
    if effects.get("Lähmung", 0) > 0:
        labels.append("Gelähmt")
    if (hits := effects.get("Geschwächt", 0)) > 0:
        labels.append(f"Geschwächt ×{hits}")
    return " · ".join(labels)


class BattleView(tk.Canvas):
    """Pro Gegner eine Zeile mit Zielnummer, Zustand und skalierter LP-Leiste."""

    def __init__(self, parent: tk.Misc) -> None:
        super().__init__(parent, bg=PANEL, highlightthickness=0, borderwidth=0, height=1)
        self._enemies: list[Enemy] = []
        self._name_font = font.Font(root=self, family="Segoe UI", size=-14, weight="bold")
        self._detail_font = font.Font(root=self, family="Segoe UI", size=-12)
        self.bind("<Configure>", lambda event: self._draw(event.width))

    def show(self, enemies: list[Enemy]) -> None:
        self._enemies = list(enemies)
        self.configure(height=ROW_HEIGHT * len(enemies) + 6)
        self._draw(self.winfo_width())

    def _draw(self, width: int) -> None:
        self.delete("all")
        if width <= 1:
            return  # Tk meldet die verfügbare Breite erst nach dem Einblenden.
        left, right = 34, width - 10
        for index, enemy in enumerate(self._enemies):
            y = ROW_HEIGHT * index + 14
            self.create_oval(3, y - 9, 25, y + 13, fill=INSET, outline=TRACK)
            self.create_text(14, y + 2, text=str(index + 1), font=self._detail_font, fill=GOLD)
            maximum = max(1, enemy.max_health or enemy.health)
            health = f"{enemy.health}/{maximum} LP"
            ratio = min(1.0, max(0.0, enemy.health / maximum))
            tint = DANGER if ratio <= 0.3 else GOLD
            self.create_text(right, y, text=health, font=self._detail_font, fill=tint, anchor="e")

            edge = right - self._detail_font.measure(health) - 16
            status = status_text(enemy)
            if status:
                self.create_text(
                    edge,
                    y,
                    text=status,
                    font=self._detail_font,
                    anchor="e",
                    fill=DANGER if enemy.statuses.get("Vorbereitung") else MUTED,
                )
                edge -= self._detail_font.measure(status) + 12

            name = enemy.name
            if self._name_font.measure(name) > edge - left:
                while name and self._name_font.measure(name + "…") > edge - left:
                    name = name[:-1]
                name += "…"
            self.create_text(left, y, text=name, font=self._name_font, anchor="w", fill=TEXT)

            bar = y + 13
            self.create_line(left, bar, right, bar, fill=TRACK, width=4, capstyle="round")
            if ratio:
                self.create_line(
                    left,
                    bar,
                    left + (right - left) * ratio,
                    bar,
                    fill=tint,
                    width=4,
                    capstyle="round",
                )
