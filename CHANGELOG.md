# Änderungen

## Noch nicht veröffentlicht · Stabilisierung der Kampagne

### Fortschritt und Bedienung

- Die Königin kann vor dem Auftrag besiegt werden. Belegte einmalige
  Kampf- und Besuchsziele zählen beim Queststart und beim Laden. Kämpfe,
  Quest-EP und Ausrüstung werden dabei nur einmal belohnt.
- Nach dem zweiten Heilkraut beginnt Jacks Szene direkt. Kampfauswahlen
  bei Willy und Hubertus führen sofort in den Kampf. Ein befreiter Willy
  gewährt keine Kampf-EP.
- Neue Zielhinweise erklären den Dorfmarkt, den Weg zu Bruno, die Lieferung
  und die Wiederaufnahme eines Kampfes. Ungültige numerische Eingaben werden
  im Terminal abgefangen.
- Die Desktop-Version zeigt ein bildschirmfüllendes Titelmotiv im Fenster,
  vier neue Umgebungsmotive, vergrößerbare Originalillustrationen, LP und EP,
  Statuseffekte, Schadensvorschau, Tastenwahl und einen Sitzungsverlauf.
  Das Inventar ist scrollbar, das Ablegen langer Listen auf Seiten verteilt.
- Das Speichermenü kehrt in die aktuelle Szene zurück. Kampf, Niederlage
  und Abschluss erlauben keine regulären Weltaktionen. Ein Fehlschlag beim
  Speichern verhindert ein unbemerktes Verlassen.

### Spielstände

- Der [Ladeweg](docs/SAVEGAME.md) unterstützt unversionierte Spielstände,
  Version 1 und Version 2. Alte Karten und fehlende Kampagnenstarts werden
  für die dokumentierten Formate migriert. Das Schreibformat bleibt 2.
- Vorschau und Wiederherstellung verwenden dieselbe geprüfte Datei.
  Fehlerhafte Hauptstände verdrängen keine gültige Sicherung. Ein neueres
  unbekanntes Speicherformat wird vor dem Überschreiben geschützt.

### Kampf und Qualitätssicherung

- Gruppen ab drei Gegnern erhalten weniger LP und Angriff. Im
  [Vergleich](docs/BALANCING.md) steigt die Zahl erreichter Enden mit
  Sprung ohne Flucht von 73 auf 88 je 100 Läufe.
- Schaden wird höchstens in Höhe der verbleibenden LP angezeigt. Beide
  Oberflächen nutzen dieselbe Vorschau vor gegnerischer Verteidigung.
- Feste historische Saves, vollständige Terminaldurchläufe sowie echte
  Tk-Fenstertests ergänzen die Regressionstests. GitHub Actions prüft
  Python 3.10 und 3.12 mit virtuellem Bildschirm.
- Die Desktop-Version verwendet Pillow. Die Terminal-Version bleibt aus
  dem Projektordner mit der Python-Standardbibliothek spielbar.
