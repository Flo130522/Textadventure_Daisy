# Roadmap für Daisy

Die aktuelle Etappe endet mit einem überprüfbaren Singleplayer-Durchlauf.
Die Nummern verweisen auf die [GitHub-Issues](https://github.com/Flo130522/Textadventure_Daisy/issues).
Sie kennzeichnen Arbeitsgebiete. Eine Zuordnung schließt kein Issue.

## 1. Blindtest vor weiterer Ausweitung

1. Eine neue Testperson spielt ohne Erklärung bis Jack, sichert im Baumhaus
   und setzt nach dem Neustart fort. Den [Beobachtungsbogen](PLAYTEST.md)
   getrennt vom Lösungsweg verwenden.
2. Ankunfts-LP und Verbrauch von Heilmitteln vor Kaltklinge und der
   Höllenwache festhalten. Ebenso prüfen, ob die späten Dungeons und der
   Einstieg ins Finale verständlich bleiben (#58).
3. Einen zweiten Windows-Rechner sowie macOS und Linux mit verschiedenen
   Schriftgrößen prüfen. Echte Altstände nur mit Erlaubnis, getrennt von
   produktiven Saves, untersuchen. Für Regressionstests anonymisierte Kopien
   mit dokumentierter Herkunft verwenden.
4. Bei reproduzierbaren Blockaden zuerst den kürzesten Ablauf als Test
   ergänzen. Auch für eine neue Ansicht bleiben die drei Enden, Jacks
   freiwillige Rucksack-Erinnerung und Leikas Entscheidungen Abnahmekriterien.

## 2. Grundlagen für neue Spielsysteme

| Issues | Stand und nächster sinnvoller Schritt |
| --- | --- |
| #112 | Die [Architektur](ARCHITECTURE.md) skizziert Namensräume. Vor einer Umstellung alle bisherigen Namen eindeutig den IDs zuordnen. |
| #113, #114 | Die Kette von Version 1 auf 2 und vier feste Teststände sind vorhanden. Vor der nächsten Version einen unveränderten Referenzstand der jetzigen Version ergänzen. |
| #115, #116 | Gemeinsame Übergänge für Reise, Erkunden, Abgabe und Story bestehen. Die Terminalmenüs aus `Game` herauslösen, danach Ausrüsten und Gegenstandsnutzung mit strukturierten Ergebnissen vereinheitlichen. |
| #120 | Sieg und Questabschluss als kleine typisierte Ereignisse ausgeben. Wiederholte Auswertung darf keine Belohnung verdoppeln. |
| #117, #118, #119 | Zunächst Figuren und gruppenweiten Besitz modellieren. Danach lokale Steuerung und einen Wechsel außerhalb des Kampfes erproben. |
| #121 | Wissen der Runde, der Gruppe und einzelner Figuren unterscheiden. |
| #122 | Kampfreihenfolge und Zielwahl mit Daisy und einem einzelnen aktiven Gefährten simulieren, bevor die jetzigen passiven Boni ersetzt werden. |
| #123 | Vor Netzwerkcode festlegen, wer Entscheidungen trifft und welche Informationen andere Spieler sehen dürfen. |
| #124 | Dauerhafte Freischaltungen getrennt vom Durchlauf speichern. Neue Spiele starten ohne alte Siege, Quests oder Gruppenmitglieder. |

## 3. Kleiner 3D-Versuch mit Grauholz

Ein eigener Prototyp kann zeigen, wie sich Daisy in einer begehbaren Szene
anfühlt. Ausgangspunkt ist ein einzelner Weg vom Dorf zum Markt mit Kamera,
Licht und einer Interaktion für „Erkunden“. Zuerst einfache Geometrie und
vorberechnete Beleuchtung testen. Bildrate, Ladezeit und Speicherverbrauch
auf dem Zielrechner messen. Die Abnahme braucht noch keine animierten
Nachbildungen der Hunde.

Für Unreal sind zwei Zuständigkeiten zu trennen. Die Ansicht kann in
Blueprints oder C++ laufen. Der Python-Kern bleibt für den Versuch eine
separate lokale Anwendung, die Aktionen verarbeitet und Ansichten zurückgibt.
Das [Python-Plugin von Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/scripting-the-unreal-editor-using-python)
dient der Editor-Automatisierung. Es stellt keinen Python-Spielbetrieb im
fertigen Paket bereit. Eine solche Anbindung, ein Unreal-Projekt und eine
Umstellung des Hauptspiels sind noch offen. Am Ende des Versuchs sollten
dieselben Aktionen am Markt denselben Queststand wie CLI und Tk liefern.

## 4. Inhalt und Taktik

#67 bietet Platz für eine erste freiwillige Nebenquest. #64 und #66 betreffen
Dialoge und freundliche Begegnungen. Änderungen an Jacks persönlicher
Geschichte (#51) werden vorab abgestimmt. Eine weitere Illustration, eigene
Waffen (#55), Rüstung (#49), neue Tränke (#48), Brauen (#72) und Schleichwege
(#96) jeweils nur mit einem klaren Nutzen für einen konkreten Spielabschnitt
einführen. Für Biss und Kampfbellen zuerst beobachten, wann Menschen diese
Attacken dem Sprung vorziehen.
