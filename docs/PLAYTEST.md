# Daisy – Blindtest für die spielbare T0-Fassung

## Ziel

Der Test soll zeigen, ob eine Person Daisy ohne Erklärung spielen, nach einer
Pause fortsetzen und den nächsten sinnvollen Schritt selbst erkennen kann.
Neue Featureideen sind willkommen, werden aber getrennt von Blockern notiert.

## Vorbereitung

1. Bereite die [Installation](../README.md) und ein eigenes Testprofil ohne
   persönliche Spielstände vor. Die Testperson startet `python run_gui.py` oder
   die lokal bereitgestellte Windows-Testfassung selbst.
2. Erkläre weder Steuerung noch Lösungsweg.
3. Bitte sie, Erwartungen und Irritationen laut auszusprechen.
4. Hilf nur, wenn sie ausdrücklich nicht mehr weiterkommt. Notiere dann den Ort,
   die sichtbaren Aktionen und die benötigte Hilfe.

## Testauftrag

> Beginne ein neues Abenteuer. Spiele, bis Jack sich dem Team angeschlossen hat
> und du anschließend an einem sicheren Ort gespeichert hast. Beende das Spiel,
> starte es erneut und setze das Abenteuer über den Autosave oder einen manuellen
> Slot fort.

Wenn genug Zeit vorhanden ist, soll die Testperson danach bis zu einem Ende
weiterspielen.

## Beobachtungsliste

- War innerhalb von 30 Sekunden erkennbar, was als Nächstes zu tun ist?
- Wurden Hauptziel und Questbuch verstanden?
- Waren gesperrte Reiseziele nachvollziehbar erklärt?
- Wurden Kampf, Zielauswahl, Heilung und Flucht verstanden?
- War erkennbar, was Friendship und Partyboni bewirken?
- Waren Itemtyp, Ausrüstung und angelegte Boni verständlich?
- Funktionierten manueller Slot, Autosave, Beenden und Fortsetzen?
- Trat ein Absturz, Softlock, doppelter Lohn oder verlorener Fortschritt auf?
- Welche Passage fühlte sich zu langsam, zu leicht oder unfair an?
- Welcher Storymoment blieb besonders positiv oder negativ hängen?

## Zusatzrunde für die Testleitung

Erst nach dem freien Durchlauf gezielt prüfen und protokollieren.

- In einer Szene das Speichermenü öffnen, zurückgehen, speichern und neu laden.
  Stehen wieder dieselben Antworten zur Wahl?
- Den Markt einmal nur durchqueren und die Königin vor dem Auftrag besiegen.
  Lässt sich Bruno anschließend gewinnen? Wie verständlich ist das neue Ziel?
- Bei vollem Inventar und im kleinen Fenster die Navigation und längere Texte
  prüfen. Im Kampf einen Rückzug erst abbrechen, dann bestätigen und neu laden.
- Bei einer großen Reisegruppe, im Säuresumpf, im Feuerreich und vor Kaltklinge
  jeweils LP, Ausrüstung, Gruppengröße, Heilung und Ausgang festhalten.
- Wenn möglich ein Ende erreichen und den fertigen Autosave erneut öffnen.
  Auf unerwartete Weltaktionen und doppelte Belohnungen achten.

## Einstufung

- **T0 Blocker:** Absturz, Saveverlust, Softlock oder Kampagne nicht fortsetzbar.
- **T0 Verständlichkeit:** Testperson benötigt Hilfe, obwohl die nötige Aktion
  verfügbar ist.
- **T1 Politur:** Spielbar, aber Rückmeldung, Text oder Bedienung ist unnötig
  umständlich.
- **Backlog:** Neuer Inhalt oder Komfortwunsch ohne Einfluss auf den Durchlauf.

## Ergebnisnotiz

```text
Testperson / Datum:
Erreichte Spielstelle:
Benötigte Zeit:
Verwendeter Save-Slot:

T0 Blocker:
-

T0 Verständlichkeit:
-

T1 Politur:
-

Backlog-Ideen:
-
```
