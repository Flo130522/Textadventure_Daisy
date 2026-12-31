# Abschlussbericht zur Stabilisierung

**Empfehlung** · Die Fassung ist bereit für einen betreuten externen
Blindtest. Alle drei Enden sind über die Menüs erreichbar. Eine öffentliche
Freigabe sollte erst nach Rückmeldungen unabhängiger Testpersonen erfolgen.

## 1. Ausgangslage

Ausgangspunkt ist `origin/main` bei `1346595`, identisch mit der
Bestandsaufnahme vom 27. Dezember 2026. Dieser Stand umfasst 39 Dateien in
37 Commits und Paketversion 0.1.0. Die 29 ursprünglichen Konzeptfolien und die
Systemskizze dokumentieren die Vorgeschichte. Maßgeblich für die heutige
Kampagne sind die Python-Module und die beiden JSON-Dateien. Die fünf
Illustrationen, 19 Orte, neun Dungeons, 28 Szenen, 41 Antworten, vier Quests
und drei Enden sind erhalten geblieben.

Lokal gab es zusätzlich nicht eingecheckte Vorarbeiten auf `faac214`.
Die unabhängigen Korrekturen für Quests, Menüs, Schaden und Validierung
wurden auf dem Feature-Branch mit ihren Regressionstests integriert.
Eine separate Storyerweiterung rund um Kaltklinge, Präsentationen und
unabhängige Entwürfe blieben in der ursprünglichen Arbeitskopie.
Der Basisvergleich unten bezieht sich auf den gemeinsam verfügbaren
Git-Stand.

## 2. Bestätigte Befunde der Bestandsaufnahme

| Beobachtung | Ursache und Auswirkung |
| --- | --- |
| Früher Sieg im Finsterwald | Nur aktive Quests verarbeiteten den Sieg. Brunos einmaliges Ziel blieb auf 0/1. |
| Altstand ohne Handlung | Der frühere Ersatz für eine fehlende Story übersprang den Prolog ohne Leika und Marktquest. |
| Falsche Vorschau und beschädigte Sicherung | Vorschau, Laden und Kopieren verwendeten verschiedene Prüfungen. Sogar negative LP konnten in der Sicherung landen. |
| Desktop-Menü | Nach „Zurück“ oder Speichern erschienen Weltaktionen trotz Dialog, Kampf oder Niederlage. Ein geladenes Ende ließ Reisen zu. |
| Zwei unterschiedliche Abläufe | Jack benötigte im Terminal einen zusätzlichen Schritt. Bei Willy und Hubertus startete der Kampf erst nach erneutem Erkunden. |
| Viele überlebende Gegner | Jeder handelte nach Daisy. Bei Sprung ohne Flucht entfielen 22 von 25 Niederlagen unterwegs auf Gruppen mit vier oder fünf Gegnern. |

## 3. Zusätzlich entdeckte Probleme

Weitere Befunde waren verdeckte Navigationsknöpfe bei vollem Inventar,
ein möglicher erneuter Kampfertrag für einen friedlich befreiten Willy bei
direktem Funktionsaufruf und eine unerreichbare spielbare Sicherung hinter
einer alten Niederlage. Eine Lieferaktion konnte mehrere Quests mit
demselben Gegenstand bedienen. Zu hohe Schadensmeldungen, numerische
Sondereingaben, nicht lesbare Saves und fehlgeschlagene Schreibvorgänge
verlangten eigene Prüfungen. Bei der Fensterabnahme fiel außerdem ein
sporadischer Tcl-Ladefehler bei mehreren Tk-Hauptinstanzen in einem
Prozess auf. Die Tests verwenden heute einen Interpreter mit getrennten
Spielständen und einem zusätzlichen Unterfenster für die Kampfanzeige.

## 4. Behobene Fehler

- Ein bestätigter Sieg und ein erkundeter Ort werden bei Annahme und Laden
  für eindeutige einmalige Ziele berücksichtigt. Bei Bruno werden nur die
  fehlenden 60 Quest-EP und das Halsband vergeben. Ein volles Inventar
  verlagert die Belohnung an den aktuellen Ort. Das Laden schreibt keine
  reparierten Daten in die Quelldatei.
- Alle 14 Ortsauslöser wurden mit ihren Bedingungen abgeglichen. Der
  Dorfmarkt verlangt weiterhin „Erkunden“. Ziele beschreiben den nächsten
  Schritt. Nach der Kräuterlieferung und den beiden Herausforderungen
  beginnt die Folgesituation sofort. Die friedliche Lösung bleibt erhalten.

## 5. Architektur und Oberfläche

- `Game.phase`, gemeinsame Aktionen und `ActionResult` reduzieren die
  Unterschiede zwischen Terminal und Desktop. Niederlage und Abschluss haben
  Vorrang vor offenen Menüs. Für Kämpfe gibt es keine Teilspeicherung.
  Nach einem fehlgeschlagenen Autosave beim Verlassen bleibt das Fenster
  zunächst offen. Bei erneutem Fehler kann der Spieler ausdrücklich auf das
  Speichern verzichten.
- Die neue Tk-Ansicht nutzt ein großes Titelbild, vier neu generierte
  Panoramen in einer Datei, eine scrollbare Seitenleiste, Tastatursteuerung
  und ein Protokoll der laufenden Sitzung. Gegnerleisten zeigen LP und
  Effekte. Die Vorschau berücksichtigt Team und Ausrüstung.
- Gegenüber dem Ausgangsstand wurden alle Texte, Entscheidungen und Effekte
  der Szenen maschinell verglichen. An zwei Kampfentscheidungen kam nur das
  Merkmal `starts_battle` hinzu. Die fünf Originalbilder sind bytegleich.
  Weitere Details stehen in der [Architektur](ARCHITECTURE.md).

## 6. Dateien gegenüber dem Ausgangsstand

| Bereich | Geändert | Neu |
| --- | --- | --- |
| Kern unter `daisy/` | `game.py`, `models.py`, `story.py`, `data/story.json`, `world.py`, `persistence.py` | `validation.py` |
| Darstellung unter `daisy/` | `ui.py` | `visuals.py`, `battle_view.py`, `assets/regions.png` |
| Tests unter `tests/` | `test_game.py`, `test_models.py`, `test_story.py`, `test_persistence.py` | `test_battle_view.py`, `test_campaign.py`, `test_cli_stability.py`, `test_data_stability.py`, `test_save_migrations.py`, `test_save_stability.py`, `test_stability.py`, `test_transitions.py`, `test_ui_stability.py`, `test_ui_window.py` |
| Teststände unter `tests/fixtures/saves/` | – | `v1-pre-story.json`, `v1-prologue.json`, `v1-forest.json`, `v2-blocked.json` |
| Entwicklung | `.github/workflows/python-app.yml`, `.gitignore`, `pyproject.toml` | `tools/simulate_balance.py` |
| Dokumentation | `README.md`, `docs/PLAYTEST.md` | `CHANGELOG.md` und unter `docs/` die Dateien `ARCHITECTURE.md`, `SAVEGAME.md`, `TESTING.md`, `BALANCING.md`, `ROADMAP.md`, `STABILISIERUNG.md` |

## 7. Prüfungen im Vergleich

Die lokalen Vergleichsläufe nutzten Windows, Python 3.12.4, Ruff 0.17.8 und
Coverage.py 7.18.1. Die Ermittlung zählt Anweisungen im Paket `daisy`.

| Prüfung | Basis | Feature-Branch |
| --- | ---: | ---: |
| pytest | 76 bestanden | 224 bestanden |
| Ruff, Format und compileall | bestanden | bestanden |

## 8. Testabdeckung

| Bereich | Basis | Feature-Branch |
| --- | ---: | ---: |
| Anweisungen ausgeführt | 1.000 / 1.862 | 2.279 / 2.598 |
| Gesamt | 54 % | 88 % |
| `game.py` | 58 % | 84 % |
| `ui.py` | 0 % | 84 % |
| `persistence.py` | 83 % | 89 % |
| `story.py` | 86 % | 89 % |
| `combat.py` | 93 % | 100 % |

Zusätzlich bestanden die unveränderten 76 Tests von `1346595` gegen den
neuen Code. Die neuen Tests spielen zwölf Kombinationen durch die CLI von
Anfang bis Ende. Das sichtbare Tk-Fenster durchlief mit echten Schaltflächen
die frühe Königin, alle Beitritte, das Waldbaumhaus, drei manuelle Slots,
Willy und Hubertus. Von einem gespeicherten Entscheidungspunkt aus wurden
alle drei Enden und die abgeschlossenen Autosaves geprüft. Weitere
Fenstertests prüfen Inventar, Steuerung, Wiederherstellung und Kampf.
Bei einer Zusatzprüfung ließen sich 1.236 Menü- und Dialogzustände aus 24
CLI-Partien ohne Änderung serialisieren und wieder laden.

Das installierte Wheel enthält zwei JSON-Dateien und sechs Bilder. Es erzeugt
alle 19 Orte. Die lokal gebaute Windows-Fassung wurde aus dem entpackten
ZIP mit leerem Profil bis zum Titelbild geöffnet und regulär beendet.
Die kompletten automatisierten Spieltests liefen aus dem Quellcode.
[Befehle und Testgrenzen](TESTING.md)

## 9. Simulationen

Je Fassung wurden neun Strategien und neun Dungeonrouten mit jeweils 100
Seeds durchgespielt. Ohne Flucht stiegen die Erfolge mit Sprung von 73 auf
88, mit Biss von 46 auf 79 und mit Kampfbellen von 53 auf 76.
Bei konsequenter Flucht blieben es mit allen drei Attacken je 100.
Die Zahl der Dungeonsiege stieg von 733 auf 861 bei 900 Versuchen.
Im Säuresumpf waren es 43 gegenüber 97, im Feuerreich 38 gegenüber 64.
Mit Sprung ohne Flucht sank die Zahl der Niederlagen unterwegs von 25 auf
fünf, während die Zahl an festen Gegnern von zwei auf sieben stieg.
[Formel, Einzelwerte und Grenzen](BALANCING.md)

## 10. Kompatibilität der Spielstände

Die vier mit früheren Speicherroutinen erzeugten Dateien wurden nach
Migration, erneutem Speichern und Laden bis zu Bruno weitergespielt.
Ohne Story beginnt Kapitel I mit Leika. Bei der alten Sechs-Orte-Karte führt
ein laufendes Spiel im früheren Endgebiet nach Hundewacht zurück. Das
Spinnen-Monster bleibt von der Königin getrennt. Es gibt keine Garantie für
unbekannte Vorabformate oder eigenhändig veränderte Karten. Schreibformat 2
bleibt bestehen. [Details und Wiederherstellung](SAVEGAME.md)

## 11. Technische Schulden

Die CLI liegt weiterhin in `Game`. Figuren sind noch Party-Einträge,
Anzeigenamen dienen teilweise als Schlüssel. Der Kampfzustand temporärer
Gruppen und der Zufallsgenerator werden nicht gespeichert. Zwei atomare
Dateiersetzungen sind keine Transaktion über beide Dateien. Es gibt keinen
Schutz gegen zwei gleichzeitig schreibende Spielinstanzen.

## 12. Offene Fehler und Testgrenzen

In den getesteten Abläufen ist keine kritische Blockade offen. Ob die
Spielziele für Außenstehende klar sind, der Sprung zu den Glutminen passt
und alle Schriftgrößen auf anderen Systemen gut lesbar sind, ist offen.
Eine unabhängige Testperson, macOS und ein vollständiger Durchlauf der
gepackten Windows-App waren nicht Teil der Prüfung.

## 13. Bearbeitete GitHub-Issues

Geprüft wurden 23 offene und 85 geschlossene Issues. #113 und #114 sind
durch Migrationen und Testdateien bearbeitet. Für #115 gibt es erste
gemeinsame Aktionen, für #112 und #116 bis #124 einen abgegrenzten
[Ausblick](ROADMAP.md). Die Arbeiten am Finale berühren #58. Neue
Wachen, eine Nebenquest und aktive Partyfiguren gehören nicht zu diesem
Stand. Es wurden keine Issues geschlossen.

## 14. Nächste Schritte

Nächster Schritt ist der [externe Blindtest](PLAYTEST.md), besonders die
Rückkehr nach einer Pause und die LP vor den letzten Kämpfen. Die Rückmeldungen sollen die
nächste Balancing-Runde bestimmen. Ein separater Unreal-Versuch in Grauholz
kann parallel dazu die Erkundung am Markt erproben, ohne die Python-Version
zu verändern.

## 15. Release-Reife

Der Branch ist ein Kandidat für den Blindtest. Ein Merge und eine allgemeine
Veröffentlichung sind nicht erfolgt.
