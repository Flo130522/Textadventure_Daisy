# Daisy prüfen

## Reproduzierbare Umgebung

Aus dem Repository mit Python ab 3.10, Tkinter und einem verfügbaren Bildschirm.
Unter Windows kann eine isolierte Umgebung mit `python -m venv .venv` und
`.\.venv\Scripts\Activate.ps1` eingerichtet werden. Auf Linux und macOS
lautet der zweite Befehl `source .venv/bin/activate`.

```bash
python -m pip install ".[dev]"
python -m pytest
ruff check daisy tests run_game.py run_gui.py
ruff format --check daisy tests run_game.py run_gui.py
python -m compileall -q daisy run_game.py run_gui.py
ruff check tools
ruff format --check tools
python -m coverage run --source=daisy -m pytest
python -m coverage report -m
git diff --check
```

Die Messung erfasst ausgeführte Python-Anweisungen im Paket `daisy`.
Einstiegsskripte, Tests und Simulator zählen nicht zum Nenner. Für einen
Versionsvergleich dieselbe Python-Version und dieselbe Messmethode verwenden.
Die normale Testsuite und der Coverage-Lauf starten jeweils echte Tk-Fenster.
Bitte währenddessen keine Eingaben in den Fenstern machen.

Ohne `DISPLAY` auf Linux werden die fünf Fenstertests übersprungen.
Für einen vollständigen Lauf mit installiertem Xvfb und xauth reicht
`xvfb-run -a python -m pytest`. Die GitHub Actions verwenden diesen virtuellen
Bildschirm unter Ubuntu mit Python 3.10 und 3.12 auch für die Abdeckungsmessung.
Der Branchschutz für `main` erwartet einen Status namens `test`. Dafür fasst
ein eigener Job beide Ergebnisse zusammen. Er meldet nur dann Erfolg, wenn
die gesamte Python-Matrix erfolgreich war. Ein fehlendes Tkinter muss vor
dem lokalen Lauf installiert werden.

## Was wird womit geprüft?

| Prüffall | Einstieg |
| --- | --- |
| Komplette CLI-Kampagnen, zwölf Kombinationen aus Ende, früher Königin und Willys Schicksal | [test_campaign.py](../tests/test_campaign.py) |
| Kräuter in Teilmengen, frühe Reise zur Hütte, Flucht und Wiederaufnahme von Bosskämpfen, Abschluss und Niederlage | [test_transitions.py](../tests/test_transitions.py) |
| GUI ohne Bildschirm, Schreibfehler, Bestätigungen, Rückkehr aus Untermenüs und Heilung im Kampf | [test_ui_stability.py](../tests/test_ui_stability.py) |
| Sichtbares Tk-Fenster, echte Schaltflächen, drei Slots, Rucksack, alle Enden, Tastatur, Inventar und fünf Gegner | [test_ui_window.py](../tests/test_ui_window.py) |
| Wiederherstellung und Schreibabbrüche | [test_save_stability.py](../tests/test_save_stability.py), [test_cli_stability.py](../tests/test_cli_stability.py) |
| Frühere Speicherformate, fortsetzbare Kampagne und Reparatur der blockierten Quest | [test_save_migrations.py](../tests/test_save_migrations.py), [Teststände](SAVEGAME.md#feste-teststände) |
| Eindeutigkeit von Siegen und Belohnungen, Überlauf, ungültige Effekte | [test_stability.py](../tests/test_stability.py), [test_data_stability.py](../tests/test_data_stability.py) |
| Kampfregeln, Modelle, Questbedingungen, Kartendaten und reguläre Rundreisen durch Save/Load | `test_game.py`, `test_models.py`, `test_story.py`, `test_world.py`, `test_persistence.py` |
| Aktive Statuseffekte in den Gegnerzeilen | [test_battle_view.py](../tests/test_battle_view.py) |

Die Fensterprüfungen teilen sich einen Tcl-Interpreter, wie bei einem
Programmstart. Mehrere nacheinander erzeugte Tk-Hauptfenster im selben Prozess
konnten unter Windows beim Einlesen der Tcl-Dateien scheitern.
Jeder Test startet am Titel mit eigenem temporärem Speicherort.
Kein Test benötigt persönliche Spielstände. Die Hauptprüfung spielt
bis nach dem Sieg über Hubertus, sichert die offene Entscheidung in Slot 3
und lädt sie für die Varianten erneut. Die Terminaltests starten jeweils neu.
Der Tastaturtest erzeugt Ereignisse, die meisten anderen Aktionen lösen
sichtbare Buttons über `invoke()` aus.

Die längere [Balancing-Messung](BALANCING.md) läuft getrennt über
`python -m tools.simulate_balance`. Die Tests prüfen feste Seeds und
Regeln unabhängig vom statistischen Bericht.

## Paket und Blindtest

```bash
python -m pip wheel --no-deps . --wheel-dir dist
```

Das Wheel in einer getrennten Umgebung installieren und von außerhalb des
Projektordners aus starten. Zwei JSON-Dateien sowie sechs PNG-Dateien müssen
enthalten sein. Die sechste Datei enthält vier Panorama-Streifen.

Für einen lokalen Windows-Testordner in einer frischen Build-Umgebung mit
installierten Spielabhängigkeiten kann zusätzlich PyInstaller verwendet werden.

```powershell
python -m pip install pyinstaller
python -m PyInstaller --windowed --onedir --name Daisy --collect-data daisy --icon "$PWD/daisy/assets/daisy-title.png" --specpath build run_gui.py
```

Den ganzen Ordner `dist/Daisy` mit `_internal` zusammenhalten und die
Lizenzhinweise beilegen. Ein Start aus dem entpackten Testordner prüft unter
anderem die gebündelte Tk-Laufzeit. Der Titelbildschirm allein belegt noch
keinen vollständigen Durchlauf der EXE. Für die Spielerfahrung zählt der
[Blindtest mit einer bislang unbeteiligten Person](PLAYTEST.md).
