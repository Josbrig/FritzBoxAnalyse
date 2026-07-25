# Bericht: Live-Log-Bug — Befund, Root Cause, Fix (2026-07-25)

**Datum:** 2026-07-25
**Anlass:** Direkt im Anschluss an den Funktionstest aus
[`Bericht_2026-07-25_Funktionstest-DSL-Resync.md`](Bericht_2026-07-25_Funktionstest-DSL-Resync.md)
meldete Jörg: *„im live-log des tools steht nichts über das ereignis. für
mich ist das ein totalversagen. nur der live-graph lässt durch die hübschen
bunten markierungen erkennen, dass da was war — aber nicht was."*
**Ergebnis:** Root Cause identifiziert, isoliert reproduziert, behoben und
verifiziert. Ticket #105, MR !99, Merge-Commit `f6735a9` auf `main`.

---

## 1. Der gemeldete Befund

Während des realen DSL-Resync-Vorfalls (16:45–16:49 UTC, siehe
Funktionstest-Bericht) zeigte der Mini-Zeitstrahl im Hauptfenster farbige
Marker — aber das darunterliegende Live-Ereignisprotokoll blieb leer. Der
Nutzer konnte also sehen, *dass* etwas passiert war, aber nicht *was*.

Das ist keine kosmetische Kleinigkeit: Das Live-Log ist laut Konzept die
Stelle, an der ein Nutzer in Echtzeit nachvollziehen soll, welches
Ereignis gerade erkannt wurde. Ein während eines echten Vorfalls
schweigendes Log verfehlt genau diesen Zweck.

---

## 2. Root-Cause-Analyse

### 2.1 Ausgangspunkt: Datenweg geprüft, nicht die erste Vermutung bestätigt

Vor jeder Codeänderung wurde zunächst der komplette Datenweg vom
TR-064-Poll bis zur GUI nachvollzogen:

```
Monitor._fritzbox_schleife()
  → FritzboxEreignisPruefer.pruefe()
  → Monitor._ereignis_speichern()
      → speicher.ereignis_schreiben()   (Datenbank)
      → Monitor._hook_aufrufen(self._bei_ereignis, typ)
          → TrayZustand.ereignis_gemeldet()
              → self._ereignisse.appendleft(EreignisEintrag(...))
```

Dieser Weg selbst erwies sich als vollständig korrekt verdrahtet — jede
relevante Ereigniserzeugung (`RECONNECT`, `RESYNC`, `SNR_EINBRUCH` etc.)
läuft über `_ereignis_speichern()` und löst den GUI-Hook zuverlässig aus.
Die naheliegende erste Vermutung (fehlende Verdrahtung) war damit
widerlegt, bevor am Code etwas geändert wurde.

### 2.2 Gefundene Ursache: Werte-Vergleich statt eindeutiger Identität

Die GUI aktualisiert das Live-Log inkrementell — bei jedem periodischen
Tick (`_aktualisieren_periodisch`) ruft `_ereignisliste_aktualisieren()`
die Funktion `_neue_ereignisse_seit(aktuelle, letzter_bekannter)` auf, um
nur die seit dem letzten Tick hinzugekommenen Einträge einzufügen.

Diese Funktion suchte den zuletzt angezeigten Eintrag per
`list.index(letzter_bekannter)`. `EreignisEintrag` war eine reine
`(zeitpunkt, typ)`-Dataclass **ohne eindeutigen Identifier** — zwei
Einträge mit identischem Zeitpunkt und Typ waren für Python nicht
unterscheidbar (`==` liefert `True`).

Genau das trat beim realen Vorfall ein: Um 16:46:32 UTC entstanden binnen
derselben Sekunde mehrere `stoerung_vermutet`-Einträge, ausgelöst durch
einen RECONNECT und zwei aufeinanderfolgende RESYNC-Befunde. Sobald zwei
davon zufällig auf denselben Zeitpunkt fielen, fand `list.index()` **den
falschen** — nämlich den ersten von vorn gefundenen, während die Liste
neueste-zuerst sortiert ist — identisch aussehenden Eintrag.
`aktuelle[:position]` schnitt dadurch an der falschen Stelle ab und
verwarf alle dazwischenliegenden, tatsächlich neuen Ereignisse komplett.

### 2.3 Warum der Mini-Zeitstrahl davon nicht betroffen war

`_mini_zeitstrahl_marker()` filtert die anzuzeigenden Einträge rein über
den Zeitpunkt (innerhalb der letzten `MINI_ZEITSTRAHL_FENSTER_MINUTEN`)
und zeichnet bei jedem Tick vollständig neu — er vergleicht nie
inkrementell gegen einen „zuletzt bekannten" Eintrag. Der fehlerhafte
Mechanismus aus 2.2 kommt dort gar nicht zum Einsatz. Das erklärt exakt
die gemeldete Beobachtung: bunte Marker sichtbar, Log-Text nicht.

### 2.4 Isolierte Reproduktion vor dem Fix

Der Mechanismus wurde vor jeder Änderung gezielt isoliert nachgestellt:

```python
letzter_bekannter = EreignisEintrag(t, EreignisTyp.STOERUNG_VERMUTET)
neu1 = EreignisEintrag(t, EreignisTyp.RESYNC)
neu2 = EreignisEintrag(t, EreignisTyp.STOERUNG_VERMUTET)  # identisch!
aktuelle = [neu2, neu1, letzter_bekannter]

_neue_ereignisse_seit(aktuelle, letzter_bekannter)
# Erwartet: 2 neue Eintraege. Tatsaechlich (vor dem Fix): 0.
```

Das bestätigte den Fehler unabhängig von GUI oder Datenbank, bevor die
eigentliche Reparatur begann.

---

## 3. Der Fix

`EreignisEintrag` bekam ein neues, drittes Feld `sequenz: int` — eine
monoton steigende Nummer, vergeben von `TrayZustand.ereignis_gemeldet()`
bei jeder Meldung. `_neue_ereignisse_seit()` vergleicht seither über
`sequenz > letzter_bekannter.sequenz` statt über Objektgleichheit; damit
sind beliebig viele zeitgleiche, typgleiche Ereignisse eindeutig
unterscheidbar.

Der zweite, unabhängige Erzeugungspfad (initiale Befüllung des Live-Logs
aus der Datenbank beim Programmstart) bekam ebenfalls eine fortlaufende
`sequenz` — dort ist sie unkritisch, weil dieser Pfad nie gegen den
`TrayZustand`-Zähler verglichen wird, wurde aber aus Konsistenzgründen
mitgezogen.

---

## 4. Verifikation

| Prüfschritt | Ergebnis |
|---|---|
| Isolierte Reproduktion des Fehlers vor dem Fix | Bestätigt (0 statt 2 erkannte neue Einträge) |
| Neuer Regressionstest (`test_neue_ereignisse_seit_identischer_letzter_bekannter_mehrfach`) | Bildet exakt den realen Fall nach, grün nach dem Fix |
| Bestehende Tests zu `_neue_ereignisse_seit` | Testhelfer auf echte, aufsteigende `sequenz`-Werte umgestellt, alle grün |
| Aktive Suche nach weiteren `EreignisEintrag`-Verwendungsstellen (G10) | Mini-Zeitstrahl-Pfad gezielt geprüft und als unbetroffen bestätigt |
| Vollständige Testsuite | 475 Tests grün, `ruff`/`mypy` sauber |

---

## 5. Einordnung

Dieser Fehler wäre mit rein synthetischen Unit-Test-Daten
höchstwahrscheinlich nicht aufgefallen — künstlich erzeugte Testereignisse
haben selten exakt identische Zeitstempel. Erst der reale
DSL-Resync-Funktionstest (#104), bei dem mehrere TR-064-Befunde
(RECONNECT, zwei RESYNC-Gründe) im selben Poll-Zyklus auftraten, erzeugte
die für den Fehler nötigen zeitgleichen, typgleichen Ereignisse. Das
bestätigt den Wert des in Ticket #104 bewusst als „Realtest" eingestuften
Schritts (Testkonzept-Stufe 3): reale Vorfälle finden Fehlerklassen, die
konstruierte Testdaten strukturell nicht erzeugen.

---

*Erstellt 2026-07-25. Root Cause isoliert reproduziert vor der Reparatur,
Fix durch neuen Regressionstest sowie die vollständige Testsuite belegt.*
