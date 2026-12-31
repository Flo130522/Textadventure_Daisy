# Architektur der spielbaren Kampagne

## Vom Klick zum Spielzustand

`world.create_game()` baut für jede Runde eine eigene Karte mit Daisy, festen
Gegnern und Fundstücken. `Game` hält nur den speicherbaren Zustand der Runde.
Das Terminal ruft seine Menüs über `Game.run()` auf. Die Desktop-App
`ui.DaisyApp` verwendet dieselben Spielaktionen. Das folgende Beispiel zeigt,
warum die Reihenfolge wichtig ist.

1. `start_journey("Dorfmarkt")` prüft den Weg, wechselt den Ort und prüft
   dortige Storyauslöser. Nur ohne Szene wird auf eine Reisebegegnung gewürfelt.
2. `explore()` markiert den Ort als erkundet, sammelt Funde ein und verarbeitet
   Besuchsziele. Die fertige Marktquest öffnet jetzt das Gespräch.
3. `choose_story("accept")` im Knoten `forest_mission` startet Brunos Auftrag.
   Liegt schon ein eindeutiger Sieg über die Königin vor, wird der Auftrag
   sofort abgeschlossen. Sonst löst Erkunden im Wald den Kampf aus.
4. `complete_victory()` verbucht den Sieg einmal. Die Oberfläche prüft nach
   dem letzten Gegner die nächste Szene. Bei einem früheren Sieg kann bereits
   die Anreise in den Wald Brunos Beitritt auslösen.
5. `submit_quest()` bedient nur die gewählte Lieferung. Sobald das zweite Kraut
   abgegeben ist, wechselt Jack in beiden Oberflächen direkt zur Beitrittsszene.

`explore()` und `choose_story()` liefern ein `ActionResult` mit Meldungen
und optional einem festen Gegner. Bei den entsprechenden Entscheidungen für
Willy und Hubertus setzt `starts_battle` in den Storydaten den unmittelbaren
Kampfbeginn fest. Ein Rückzug lässt einen späteren Versuch über „Erkunden“ zu.
Die Methoden `travel()`, `turn_in_quest()` und `StoryEngine.choose()` sind
darunterliegende Einzeloperationen. Sie steuern kein Menü.

## Wer darf wann handeln?

`Game.phase(in_battle=...)` entscheidet in der Reihenfolge der Tabelle.
Ein offenes Untermenü ändert diese Phase nicht.

| Phase | Bedingung | Rückkehr aus dem Menü |
| --- | --- | --- |
| defeat | Daisy hat 0 LP | Laden, Neustart oder Titel. Terminal endet. |
| finished | Abschlussentscheidung bestätigt | Abschluss, keine Weltaktionen. Terminal endet. |
| battle | Die Oberfläche hält eine Kampfgruppe | Kampfauswahl, kein Speichern |
| story | `story.complete` ist falsch | Ausstehende Entscheidungen |
| world | Sonst | Ortsaktionen |

Die GUI sperrt unpassende Schaltflächen und prüft die Phase erneut im Handler.
Der Terminalkampf hat seine eigene Eingabeschleife. Laufende Gegnergruppen
liegen nur während der Begegnung vor. Die gespeicherten Zustände fester Gegner
gehören jeweils zum Ort. Einzelheiten stehen im [Savegame-Leitfaden](SAVEGAME.md).

## Module und Daten

| Datei | Aufgabe und Grenze |
| --- | --- |
| `daisy/data/world.json`, `world.py` | Orte, Wege, Zugänge, Gegner, Beute und Querverweise prüfen |
| `daisy/data/story.json`, `story.py` | Knoten, Entscheidungen, Effekte, Questdefinitionen, Trigger und Zielhinweise |
| `models.py` | Veränderliche Figuren und Orte, unveränderliche Angriffsdaten und Gegenstandswerte |
| `game.py` | Aktionen, Belohnungen, Teamwerte, Daisys Angriff, Begegnungen und Terminalmenüs |
| `combat.py` | Genau ein Gegnerzug mit Taktik, Heilung, Vorbereitung und Statuseffekten |
| `validation.py`, `persistence.py` | JSON-Typen, Versionen, fachliche Prüfungen, Wiederherstellung und Speicherung |
| `ui.py`, `visuals.py`, `battle_view.py` | Tk-Steuerung, Bilddarstellung und Kampfzeilen. Keine eigene Schadensberechnung |
| `tools/simulate_balance.py` | Bedient die CLI wie eine Testperson über Ein- und Ausgabe |

Die mitgelieferten Storydefinitionen werden im laufenden Prozess gemeinsam
gelesen und als unveränderlich behandelt. Zum Prüfen bearbeiteter Dateien
`load_story(path)` verwenden oder das Spiel neu starten. Persönliche
Fortschrittsdaten gehören in `StoryState`, niemals in die Definitionen.
Einer Szene muss mindestens eine voraussetzungsfreie Wahl bleiben. Beim
Ergänzen neuer Inhalte auf eindeutige IDs und Bedingungen achten.

Für eine einmalige Erkundung zählt `visited`. Für ein Kampfziel zählen nur
eindeutige feste Gegner ohne gleichnamige wiederholbare Vorlage. Jedes
Questziel mit Sollwert größer eins braucht seinen eigenen Fortschrittszähler.
Inventarbesitz ersetzt keine Abgabe. `victory_processed` schützt den
Kampfertrag, `rewards_claimed` den Questertrag und `triggered:<id>` die
einmalige Szene. Entscheidungen und Freundschaft werden bei der Reparatur
eines Sieges nicht erneut ausgeführt.

## Grenzen und nächste Schnittstellen

- Für Zufallstests können einzelne Aktionen ein `random.Random` bekommen.
  Der Simulator setzt und restauriert zusätzlich den globalen Generator für
  die heutigen Terminalpfade. Der Generator wird nicht gespeichert.
- Knoten und Quests haben IDs. Orte, Gegner, Figuren und Inventar verwenden
  noch Anzeigenamen. Für #112 sind Namen wie `location:finsterwald`,
  `character:jack`, `enemy:spider_queen` und `item:heilkraut` ein Vorschlag.
  Zwei verschiedene Sumpfschnecken brauchen dabei getrennte Vorlagen-IDs.
  Vor Umbenennungen zuerst Altzuordnung, Duplikatprüfung und Migration testen.
- #115 und #116 bleiben teilweise offen. Ein nächster Schritt wäre ein eigener
  Terminalcontroller mit denselben Aktionen. `ActionResult` enthält heute
  bereits formatierten Text. Für #120 werden zusätzlich typisierte Ereignisse
  benötigt, wenn weitere Systeme auf einen Sieg reagieren sollen.
- Die Darstellung kennt vier Umgebungsbilder in `assets/regions.png`.
  Sie sind atmosphärische Motive, keine Karte und keine Zugangsvoraussetzung.
  Die fünf ursprünglichen Illustrationen bleiben eigenständige Dateien.
  `Verlauf` gehört zur aktuellen Ansicht und wird beim Laden zurückgesetzt.
