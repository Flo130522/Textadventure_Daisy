"""Statusmeldungen ohne grafische Umgebung prüfen."""

from daisy.battle_view import status_text
from daisy.models import Enemy


def test_enemy_effect_labels_only_report_active_statuses():
    enemy = Enemy("Riesenspinne", 24, 5, status_effect="Vergiftung")
    assert status_text(enemy) == ""
    enemy.statuses.update({"Vorbereitung": 1, "Geschwächt": 2, "Lähmung": 0})
    assert status_text(enemy) == "Holt aus · Geschwächt ×2"
    enemy.statuses = {"Lähmung": 1, "Verteidigung": 1}
    assert status_text(enemy) == "Blockt · Gelähmt"
