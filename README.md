# Das Abenteuer des Rache-Dackels

Ein storygetriebenes Text-RPG über Daisy, ihre Gefährten und den Weg zu
Hubertus Snickers. Spielbar im Terminal oder in einer illustrierten
Desktop-Oberfläche.

## Schnellstart

Für die Desktop-Version brauchst du Python ab 3.10 mit Tkinter und ein
grafisches Fenster. Die Installation im Projektordner bringt Pillow für die
Bilddarstellung mit. Eine virtuelle Umgebung ist empfehlenswert.

```bash
python -m pip install .
python run_gui.py
```

Alternativ startet nach der Installation `daisy-gui` die Desktop-App.
Mit `python -m tkinter` lässt sich prüfen, ob Tk verfügbar ist. Unter Linux
gehört es je nach Distribution zum separaten Systempaket `python3-tk`.

Im Terminal reicht zum Spielen aus dem Quellordner die Python-Standardbibliothek.

```bash
python run_game.py
# oder
python -m daisy
```

## Unterwegs mit Daisy

- **Geschichte.** Eine Kampagne mit 19 Orten, vier Quests und drei Enden.
  Leika, Bruno, Jack und Leo können Daisy begleiten. Ein persönlicher Moment
  mit Jack ist optional. Der Questtyp Nebenquest ist vorbereitet.
- **Orientierung.** Das aktuelle Ziel steht in der Seitenleiste oder über dem
  Terminalmenü. Reisen wechselt den Ort. Mit „Erkunden“ sucht Daisy dort nach
  Dingen, Spuren und festen Gegnern. Im Terminal zeigt „Status“ das Questbuch.
- **Kampf.** Daisy handelt einmal pro Runde. Ihre Gefährten geben passive
  Boni. Die Vorschau zeigt möglichen Schaden vor Verteidigung. Der
  tatsächliche Schaden ist auf die verbleibenden LP des Ziels begrenzt.
  Es gibt drei Attacken, Heilmittel, zwei Halsbänder, Reisegruppen von einem
  bis fünf Gegnern und neun wiederholbare Dungeons.
- **Inventar.** Auf Level 1 hat Daisy zehn Plätze, pro Aufstieg kommen zwei
  dazu. Überzählige Gegenstände bleiben am Ort. In Baumhäusern kann Daisy
  rasten und Stapel ablegen. Questgegenstände und angelegte Ausrüstung bleiben
  geschützt.
- **Desktop.** Bilder lassen sich anklicken und vergrößern. Die Tasten 1 bis 9
  wählen Aktionen in der angezeigten Reihenfolge, Esc betätigt „Zurück“,
  sofern angeboten. „Verlauf“ zeigt Meldungen seit dem Start oder Laden der
  aktuellen Runde. Längere Texte und die Seitenleiste sind scrollbar.

## Speichern und Fortsetzen

Die Desktop-App hat drei manuelle Slots und einen Autosave. Manuell speichern
kannst du in der Welt und während einer Storyauswahl. Im Kampf musst du vorher
fliehen oder den Kampf beenden. Nach einer Niederlage kannst du laden, neu
anfangen oder zum Titel zurückkehren. Ein abgeschlossenes Abenteuer bleibt
beim Laden abgeschlossen.

Im Terminal sichern Menüpunkt 5 und die Rast in einem Baumhaus in
`saved_game.json` im Arbeitsordner. Vor dem Beenden selbst speichern.
Die Desktop-App kann auch diese Datei laden. Beide Oberflächen prüfen die
passende `.bak`, wenn die Hauptdatei fehlt oder beschädigt ist.
[Speicherorte, Migration und Rettung](docs/SAVEGAME.md)

## Entwicklung und Blindtest

```bash
python -m pip install ".[dev]"
python -m pytest
ruff check daisy tests tools run_game.py run_gui.py
ruff format --check daisy tests tools run_game.py run_gui.py
python -m compileall -q daisy run_game.py run_gui.py
```

- [Abschlussbericht zur Stabilisierung mit Story-Spoilern](docs/STABILISIERUNG.md)
- [Blindtest ohne Lösungsweg](docs/PLAYTEST.md)
- [Architektur und Zustandsübergänge](docs/ARCHITECTURE.md)
- [Tests, Testdaten und Abdeckung](docs/TESTING.md)
- [Balancing und reproduzierbare Simulationen](docs/BALANCING.md)
- [Roadmap](docs/ROADMAP.md) und [Änderungen](CHANGELOG.md)

## Lizenz und Nutzung

Dieses Repository ist öffentlich einsehbar, steht derzeit jedoch nicht unter
einer Open-Source-Lizenz. Der Quellcode sowie Spielwelt, Story, Figuren,
Dialoge, Illustrationen und weitere Inhalte dürfen ohne vorherige schriftliche
Genehmigung nicht kopiert, verändert, weitergegeben oder für abgeleitete Spiele
verwendet werden. Weitere Informationen stehen in [LICENSE.md](LICENSE.md).

Hinweise zu Beiträgen, Verhalten und Sicherheitsmeldungen stehen in
[CONTRIBUTING.md](CONTRIBUTING.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)
und [.github/SECURITY.md](.github/SECURITY.md).
