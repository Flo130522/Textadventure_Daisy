# Kampf und Balancing

## Warum Gruppen angepasst wurden

Daisy bekommt eine Aktion pro Runde. Anschließend handelt jeder überlebende Gegner.
Leika, Bruno, Jack und Leo geben passive Boni. Mit allen vier Gefährten können daher
bis zu fünf Gegner auf eine einzige Aktion antworten. Größere Gruppen haben zugleich
mehr Lebenspunkte (LP) und bleiben länger gefährlich.

Auf `1346595` endeten von 100 Partien mit Sprung ohne Flucht 25 auf Reisen, davon 22
gegen Vierer- oder Fünfergruppen. Nur zwei endeten an einem festen Gegner. Das
reproduziert die Beobachtung aus der Bestandsaufnahme.

## Änderung in `Game.create_encounter_group`

Bis einschließlich zwei Gegner bleiben die Werte gleich. Ab drei Gegnern multipliziert
das Spiel die LP und den Angriff jedes Gegners einmal beim Erzeugen der Gruppe mit
`Gewicht / (Gewicht + Gruppengröße − 2)` und rundet auf ganze Zahlen. Die LP bleiben
mindestens 1. Das Gewicht beträgt auf Reisen 4 und in den freiwilligen Dungeons 5.
Die Werte bleiben bei einem Sieg über ein Gruppenmitglied für den Rest der Gruppe
konstant.

| Gegner | Bisher | Reise jetzt | Dungeon jetzt |
| ---: | ---: | ---: | ---: |
| 1–2 | 100 % | 100 % | 100 % |
| 3 | 100 % | 80 % | 83,3 % |
| 4 | 100 % | 66,7 % | 71,4 % |
| 5 | 100 % | 57,1 % | 62,5 % |

Ein Lavamolch auf Level 5 hat vor der Gruppenanpassung 130 LP und 22 Angriff. Im
Fünferpack sind es unterwegs 74 LP und 13 Angriff, in den Glutminen 81 LP und
14 Angriff. Vorlagen, Gegnerlevel (Daisys Level ±1, mindestens 1), Anzahl der Gegner,
EP, Vergiftungschancen und Beute bleiben erhalten. Alleinstehende Bosse verwenden
diese Rechnung nie. Bestehende Spielstände erzeugen neue Gruppen nach derselben Regel.

Die Abstufung hält die gewählten Dungeons riskanter als zufällige Überfälle. Bei
Gewicht 4 auch im Dungeon gewann die Teststrategie 100 von 100 Versuchen im
Säuresumpf und 86 im Feuerreich. Bei Gewicht 6 waren es 87 und 51. Mit 5 bleibt
vor allem das Feuerreich anspruchsvoll. Wie sich diese Sprünge für Menschen anfühlen,
muss der Blindtest zeigen.

## Kampagne über die Terminalmenüs

Je Zeile wurden 100 neue Spiele mit den Seeds 0 bis 99 simuliert. Die beiden
Siegspalten zählen erreichte Enden. Die Angriffe sind der Median der gewählten
Angriffsaktionen **nur in erfolgreichen Partien**.

| Strategie | Siege vorher | Siege jetzt | Angriffe vorher | Angriffe jetzt |
| --- | ---: | ---: | ---: | ---: |
| Sprung, auf Reisen immer fliehen | 100 | 100 | 32 | 32 |
| Sprung, ab drei Gegnern fliehen | 99 | 99 | 36 | 36 |
| Sprung, alle Kämpfe | 73 | 88 | 43 | 42,5 |
| Biss, auf Reisen immer fliehen | 100 | 100 | 38 | 38 |
| Kampfbellen, auf Reisen immer fliehen | 100 | 100 | 41,5 | 41,5 |
| Sprung, alle Kämpfe, ohne Rucksack-Szene | 57 | 79 | 41 | 41 |
| Sprung, alle Kämpfe, ohne Halsbänder | 62 | 83 | 41,5 | 44 |
| Biss, alle Kämpfe | 46 | 79 | 48,5 | 50 |
| Kampfbellen, alle Kämpfe | 53 | 76 | 50 | 52 |

Mit Sprung ohne Flucht gab es noch fünf Niederlagen auf Reisen und sieben gegen
feste Gegner (fünf bei Kaltklinge, zwei bei der Höllenwache). Mehr Gruppen zu überleben
kann dazu führen, dass Daisy den nächsten Kampf bereits angeschlagen beginnt. Die
höhere Zahl verlorener Bosskämpfe ist deshalb ein Beobachtungspunkt. Der Median des
Endlevels bei dieser Spielweise blieb 7. Wer alle Reisekämpfe meidet, erreicht mit
290 Quest-EP und 1.615 Pflichtkampf-EP Level 6 mit 405 übrigen EP. Der zusätzliche
Sieg über Willy bringt 300 EP und damit Level 7 mit 105 übrigen EP.

## Einzelne Dungeonbesuche

Pro Ort und Seed wurde ein neues Spiel bis dorthin gespielt. Auf Reisen floh Daisy,
im Dungeon nutzte sie Sprung. Der Besuch lag vor dem örtlichen Boss, im Finsterwald
nach Brunos Beitritt und in der Heilkräuterhöhle nach dem ersten Treffen mit Jack.
Gezählt wird der Sieg über die gesamte Gruppe. Auch bei einer Niederlage kann zuvor
ein Gegner mit Beute gefallen sein.

| Ort | Level bei Eintritt | Siege vorher | Siege jetzt |
| --- | ---: | ---: | ---: |
| Grauholz | 1 | 100 | 100 |
| Finsterwald | 2 | 100 | 100 |
| Kristallhöhle | 2 | 100 | 100 |
| Heilkräuterhöhle | 2 | 98 | 100 |
| Water-City | 2 | 100 | 100 |
| Bootswacht | 3 | 78 | 100 |
| Wolkenstadt | 3 | 76 | 100 |
| Säuresumpf | 4 | 43 | 97 |
| Feuerreich | 5 | 38 | 64 |
| **Gesamt** | | **733/900** | **861/900** |

## Einordnung der unveränderten Regeln

- **Attacken.** Zum Angriff einschließlich Team und Ausrüstung kommen beim
  Biss ±3, beim Sprung +5 ±5, beim Kampfbellen −3 ±3. Sprung lähmt mit 25 %
  für eine Gegneraktion. Kampfbellen schwächt mit 40 % die nächsten zwei
  Treffer um je 4. Sprung bleibt die schnellste Strategie. Alle drei schaffen
  die Pflichtstrecke allein. Ein eigener taktischer Vorteil für Biss wäre
  ein späteres Designthema.
- **Schaden und Heilung.** Gegner würfeln ±2. Nach Verteidigungsboni und
  Schwächung bleibt mindestens 1 Schaden. Gift kostet zu Beginn von Daisys
  Angriff 5 LP, eine erneute Vergiftung setzt die Dauer zurück. Ein wirksames
  Heilitem kostet im Kampf eine Runde. Aufstiege heilen vollständig. Die
  Simulation setzt keine Heilitems ein.
- **Freundschaft und Ausrüstung.** Bruno und Jack erhöhen die Verteidigung,
  Leika und Leo den Angriff. Jacks Erinnerung bringt drei Punkte, heilt
  vollständig und erhöht auf dieser Route seine Stufe von 1 auf 2. Sein
  Beistand heilt dann nach jedem Sieg 20 statt 15 LP. Nach Wasserzeichen
  und Willys Befreiung sind mit der Erinnerung 25 LP möglich. Ohne den
  Abstecher ändert sich auch die Zahl der Reisegelegenheiten. Die Messung
  isoliert deshalb keinen reinen Freundschaftseffekt. Das Spinnenfänger-Halsband
  gibt +2 Verteidigung, das Runenhalsband +3 Angriff. Die Effekte gelten
  abwechselnd.
- **Bosse.** Spinnenkönigin und Hubertus können bei höchstens 35 % LP mit 60 %
  Wahrscheinlichkeit heilen. Ab 40 bzw. 50 % LP verteidigen sie sich öfter oder
  bereiten einen stärkeren Treffer vor. Verteidigung halbiert einen Treffer,
  Vorbereitung gibt +6 Angriff. Die Pflichtstrecke zeigt keinen Bedarf für
  eine pauschale Abschwächung dieser Gegner.

## Reproduktion

Getestet unter Windows mit Python 3.12.4. Der Aufruf im Projektverzeichnis
durchläuft 900 Kampagnen und 900 Dungeonbesuche. Für einen Kurzlauf kann
`--seeds 5` angehängt werden.

```console
python -m tools.simulate_balance
```

Der Simulator bedient `Game.run` über die regulären Eingabeaufforderungen.
Er nimmt die erste Dialogoption bis zur Schlusswahl Gerechtigkeit, greift
das erste Ziel an, besucht Jacks Waldbaumhaus und legt zuerst das
Spinnenfänger-Halsband, dann das Runenhalsband an. Abweichungen stehen in der
Tabelle. Er verzichtet auf Rast und zusätzliche Trainingskämpfe und setzt
den Zufallszustand nach jedem Lauf zurück. Die Kampagnentests variieren
darüber hinaus Entscheidungen, Reihenfolge und Ende.

Für den Vergleich mit dem ursprünglichen Stand kopiert der folgende
PowerShell-Aufruf nur dessen Paket und den heutigen Simulator in einen neuen
temporären Ordner. `--legacy` ergänzt das damals nötige Erkunden nach der
Kräuterabgabe und vor den letzten Kämpfen.

```powershell
$vergleich = New-Item -ItemType Directory -Path (Join-Path $env:TEMP ([guid]::NewGuid()))
git archive --format=zip -o "$vergleich/basis.zip" 1346595 daisy
Expand-Archive "$vergleich/basis.zip" -DestinationPath $vergleich
Copy-Item tools -Destination $vergleich -Recurse
Push-Location $vergleich
try { python -m tools.simulate_balance --legacy } finally { Pop-Location }
```

Identische Seeds machen jede Fassung reproduzierbar. Sobald die Zahl der
Kampfrunden abweicht, ändern sich auch nachfolgende Zufallsereignisse.
Die Werte beschreiben die festen Teststrategien und erlauben keine Aussage
über die Erfolgsquote neuer Spieler.
