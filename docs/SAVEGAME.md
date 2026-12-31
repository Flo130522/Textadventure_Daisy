# Spielstände retten und weiterentwickeln

## Einen Spielstand laden

Im Terminal liegt `saved_game.json` im aktuellen Arbeitsverzeichnis. Menüpunkt 5
und die Rast im Baumhaus speichern. Das normale Beenden im Terminal speichert
nicht automatisch. Die Desktop-App kann diese Datei ebenfalls laden.

Auf dem Desktop gibt es `slot-1.json` bis `slot-3.json` und `autosave.json`.

| System | Ordner der Desktop-App |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Daisy` |
| macOS | `~/Library/Application Support/Daisy` |
| Linux | `$XDG_DATA_HOME/Daisy`, sonst `~/.local/share/Daisy` |

Jede Datei kann eine Sicherung mit dem Zusatz `.bak` haben, beispielsweise
`slot-1.json.bak`. **Bei einer fehlenden oder beschädigten Hauptdatei zuerst
ganz normal laden.** Die Vorschau und beide Oberflächen prüfen die Sicherung
automatisch. Sie bevorzugen auch bei einer alten Niederlage mit 0 LP eine
noch spielbare Sicherung. Eine Meldung weist auf den Rückgriff hin. Die Vorschau zeigt den
Ort, das Level, das Kapitel und den Zeitpunkt des tatsächlich nutzbaren Stands.
Eine Wiederherstellung kann daher auf einen früheren Zeitpunkt zurückführen.

Das Laden ändert keine Datei. Nach einer Rettung kann man im Desktop-Spiel
einen anderen Slot verwenden und beide Originaldateien aufbewahren. Beim
Speichern im bisherigen Slot bleibt eine intakte Sicherung neben einer
defekten Hauptdatei erhalten. Sind beide Dateien unbrauchbar, beide vor
einem Neustart separat kopieren und die genaue Fehlermeldung festhalten.

## Welche Daten bleiben erhalten?

Format **2** ist weiterhin das Schreibformat. Das JSON in UTF-8 enthält
Daisys Werte, Inventar, Ausrüstung, Attacken, Statuseffekte, Siegstatistik,
Orte mit Funden und festen Gegnern, aktuellen Aufenthaltsort, Storyknoten,
Entscheidungen, Ereignisse, Freundschaft, Team, Quests und Abschlussstatus.
`story.complete` beendet eine Dialogfolge. Erst `finished` markiert das Ende
des Abenteuers.

Die Oberflächen speichern keinen laufenden Kampf. Die Desktop-App speichert
unter anderem beim Erkunden, nach einer Entscheidung, vor einem dadurch
ausgelösten festen Kampf, nach einem Sieg und bei einer Rast. Der Rückzug vor
dem Verlassen eines Kampfs erfordert eine Bestätigung. Bei einem festen Gegner
bleiben die erreichten LP erhalten. Temporäre Gruppen und die Folge künftiger
Zufallszahlen gehören nicht zum Spielstand. Eine Niederlage ersetzt keinen
spielbaren Autosave. Ohne fortsetzbare Sicherung zeigen Stände mit 0 LP die Niederlage,
abgeschlossene Stände den Abschluss.

## Ladeweg und Sicherung

1. `load_game(path)` prüft genau eine Datei. `load_with_backup(path)` versucht
   zunächst die Hauptdatei, dann bei Bedarf die zugehörige Sicherung. Es liefert
   Spiel und einen Wahrheitswert für die Wiederherstellung. Slotvorschau,
   `load_slot`, Terminal und Desktop benutzen dieselbe Auswahl.
2. `validation.validate_json` prüft die Struktur vor der Konstruktion der
   Python-Objekte. Doppelte JSON-Felder, falsche Typen und fehlende
   Spieler- oder Storydaten in Version 2 führen zu Fehlern. Die Migration
   bearbeitet eine Kopie. Ungültig angelegte Ausrüstung wird abgelegt,
   unbekannte alte Gegenstände bleiben im Inventar.
3. Die fachliche Prüfung kontrolliert unter anderem Lebenspunkte, Wege,
   Zugangsbedingungen, feste Gegner, Storyknoten und Questfortschritt.
   Bei bekannten aktiven Aufträgen müssen Zielart, Ziel, Ort und Anzahl
   nach der Migration mit der Kampagne übereinstimmen.
   Rest-EP liegen unter `100 × Level`. Level, maximale LP, Angriffswerte,
   Grundwerte der Begegnungen und EP-Belohnungen sind auf `2**31 - 1`
   begrenzt. Das schützt die Anzeige und die Skalierung vor Überläufen und
   die Schleife für Levelaufstiege vor extrem hohen Laufzeiten.
4. `Game.victory_recorded` prüft den Siegnachweis für einen festen Gegner.
   Ein passendes Ereignis, die genaue Siegstatistik oder ein besiegter und
   bereits abgerechneter Gegner reichen aus. Bei 0 LP ohne Nachweis wird der
   Stand abgewiesen. Der friedlich befreite Willy ist die Ausnahme. Der
   Abgleich ergänzt belegte einmalige Ziele einschließlich bereits erkundeter
   Orte. Für eine blockierte aktive Bruno-Quest gibt es einmalig 60 Quest-EP
   und ein Halsband. Die Kampfbeute und die 110 Kampf-EP kommen kein zweites
   Mal hinzu. Ist das Inventar voll, liegt das Halsband am aktuellen Ort.
5. `save_game` prüft den neuen Zustand und schreibt zunächst in ein eigenes
   temporäres Verzeichnis neben der Zieldatei. Für die Sicherung werden die
   bisherigen Bytes einmal gelesen, vollständig wie beim Laden geprüft und
   unverändert mit ihrem bisherigen Änderungszeitpunkt übernommen. Eine
   ungültige Hauptdatei oder eine Niederlage wird nie zur Sicherung.
   Zuerst wird gegebenenfalls die Sicherung ersetzt, dann die Hauptdatei.
   Jeder Dateiersatz ist einzeln atomar. Bei einem Schreibfehler bleibt die
   vorherige Hauptdatei erhalten. Die zwei Schritte sind keine gemeinsame
   Transaktion. Parallele Spielinstanzen, externe Synchronisation und
   Hardwareausfälle können weiterhin Konflikte oder Datenverluste verursachen.

## Migrationen und historische Karten

Eine fehlende Versionsnummer gilt als Version 1. `_MIGRATIONS` ordnet einer
Quellversion genau einen Schritt zur nächsten Version zu. Version 1 erhält
fehlende Angriffsdaten, Ausrüstung, Statuseffekte und Story-Grunddaten.
Eine Hauptdatei mit einer neueren Formatversion wird weder interpretiert noch
überschrieben. Bei einer kaputten Versionsangabe wird die Sicherung geprüft.

Ältere Programmstände konnten unvollständig umgestellte Daten bereits mit
der Versionsnummer 2 zurückschreiben. Darum wird anschließend bei beiden
Formaten auf erkennbare historische Karten und Quests geprüft.

- **Ohne Story** startet ein alter Durchlauf in Kapitel I mit Leika und dem
  Auftrag „Die Spur der Eintreiber“. Beide Prologwege führen dorthin.
  Es werden keine Dialogantworten oder Freundschaftspunkte erfunden.
  Am Dorfmarkt geht es über „Erkunden“ weiter. Derselbe Einstieg repariert
  den leeren Kapitel-I-Platzhalter des früheren Ladewegs.
- **Sechs Orte** werden auf die Kampagnenkarte übertragen. Ein laufender
  Spielstand im entfallenen Chihuahua-Höllenreich kehrt zum letzten
  erreichbaren Ort Hundewacht zurück. Bei einem bereits abgeschlossenen
  Spiel wird der Thronsaal zugeordnet. Hubertus behält seine gespeicherten
  Gegnerwerte. Das frühere Spinnen-Monster bleibt in der Statistik.
  Sein Kampfzustand wird nicht auf die Spinnenkönigin übertragen.
- **13 Orte** erhalten die später hinzugekommenen Wege, Baumhäuser, Höhlen
  und das Feuerreich. Erkundung, liegen gebliebene Gegenstände und
  gespeicherte Werte gleichnamiger fester Gegner bleiben erhalten.
- **Frühe Quests** ohne Zieldaten beziehen ihre Definition über die Quest-ID
  aus `story.json`. Erledigte Aufträge bleiben abgerechnet. Bei den drei
  Wegzeichen zählen die bereits dokumentierten Befreiungen.

## Feste Teststände

Die Dateien in [tests/fixtures/saves](../tests/fixtures/saves/) wurden für
diese Tests mit den unveränderten Speicherroutinen der genannten Git-Stände
erzeugt. Sie enthalten keine persönlichen Spielerdaten. Tests lesen die
Originale und schreiben ausschließlich in temporäre Verzeichnisse.

| Datei | Git-Stand | Belegter Fortschritt vor der Umstellung |
| --- | --- | --- |
| `v1-pre-story.json` | `3ccb48f` | Zuhause erkundet, Heilkraut in Grauholz, sechs Orte |
| `v1-prologue.json` | `9040e59` | Mit Papa gesprochen, 13 Orte |
| `v1-forest.json` | `2cfae3c` | Markt abgeschlossen, Bruno-Auftrag aktiv, 19 Orte |
| `v2-blocked.json` | `1346595` | Königin vor der Quest besiegt, anschließend Auftrag mit 0/1 |

[Die Migrationstests](../tests/test_save_migrations.py) prüfen alle vier
Dateien nach erneutem Speichern und Laden bis zu Brunos Beitritt. Zusätzlich
prüfen synthetische Varianten die frühere Endposition und die Finalentscheidung
auf beiden größeren Karten. [Die Fehlertests](../tests/test_save_stability.py)
simulieren unter anderem defekte Dateien, fehlende Hauptstände und unterbrochene
Schreibvorgänge.

Vor einer weiteren Formatänderung eine unveränderte Referenzdatei aus
der aktuellen Version aufnehmen. Dann einen neuen Schritt ergänzen, die
Eingangsprüfung für die alte Struktur erhalten und die gesamte Kette mit
einer spielbaren Folgeaktion prüfen. Unbekannte Vorabformate, individuell
veränderte Karten und verlorene Entscheidungen lassen sich aus diesen
Beispielen nicht zuverlässig rekonstruieren.
