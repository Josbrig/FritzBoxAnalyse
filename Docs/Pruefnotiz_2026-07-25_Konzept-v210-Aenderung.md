# Prüfnotiz: Konzeptänderung v2.10 (§5.4/§5.5) — Stand vor Umsetzung

**Datum:** 2026-07-25
**Prüfgegenstand:** Die in `Docs/Bericht_2026-07-25_Ticket94-Architekturklaerung.md`
beschriebene und in `Docs/KONZEPT.md` (v2.10) niedergeschriebene Änderung.
**Prüfauftrag (Jörg):** Vollständige Prüfung der Änderungen bezüglich
Ticketstatus, Quellcode, Funktionsweise und fachlichem Sinn.
**Wichtige Randbedingung:** Die Änderung ist **niedergeschrieben, aber noch
nicht implementiert**. Abweichungen zwischen Konzepttext und Quellcode sind
daher erwartetes Umsetzungs-Delta, kein Mangel des Konzepts.

---

## 0. Methodischer Fehler im ersten Prüfdurchgang (revidiert)

Der erste Prüfdurchgang hielt die Soll-Vorgabe gegen den Ist-Code und
wertete die Abweichung als sachlichen Fehler des Berichts („Kernaussage
falsch"). Das war methodisch unzulässig: Bei einer noch nicht umgesetzten
Änderung ist genau diese Abweichung das zu implementierende Delta. Der
Vorwurf ist zurückgezogen. Die korrekte Prüffrage lautet: *Ist die Vorgabe
fachlich richtig, und beschreibt sie den Ist-Zustand zutreffend?*

Festgehalten als Lehre, weil derselbe Fehlertyp bei jeder künftigen Prüfung
eines Konzeptentwurfs wieder auftreten kann.

---

## 1. Ticketstatus (Ist)

| Ticket | Status | Bewertung |
|---|---|---|
| #94 (Verdikt-Text überzeichnet) | In Bearbeitung | **Inkonsistent** — Branch `fix/94-verdikt-text-ping-verlust` enthält ausschließlich Doku-Änderungen, keinen Code; nichts committet |
| #95 (Windows-Event-Duplikate) | Erledigt | Korrekt (MR !88, Merge-Commit `90c077b`) |
| #37 (Feldtest-Bericht auswerten) | Neu | Unverändert; Ursprung der Befunde #94/#95 |

**Offen:** Für den Architektur-Umbau existiert **kein Ticket**. Der Befund
lebt derzeit nur in den beiden Doku-Dateien und ist damit nicht im
Ticketsystem nachvollziehbar (Verstoß gegen die Traceability-Regeln G12/G13
des Projektorganisations-Konzepts).

---

## 2. Quellcode-Ist-Zustand (verifiziert)

### 2.1 Autonomie besteht bereits — über einen Zwischenschritt

`monitor.py:822-825` erzeugt bei jedem auslösenden Leitungs-Ereignis
automatisch ein `STOERUNG_VERMUTET`, ausdrücklich unabhängig von
menschlichem Zutun (Code-Kommentar: „entsteht durchgehend, unabhängig von
einem markierten Nutzungszeitraum — die Leitungsüberwachung ist die
Primärfunktion").

**Folge für die Bewertung:** Die vom Bericht beschriebene Formulierung,
`korrelieren()` sei „komplett markerzentriert aufgebaut", ist ungenau. Die
Iteration läuft zwar über `_STOERUNGS_TYPEN`, aber `stoerung_vermutet` ist
technisch bereits ein automatischer Analyse-Trigger, kein menschlicher
Hinweis. Der Umbau ist deshalb **kleiner als der Bericht suggeriert**: Die
geforderte Autonomie besteht funktional schon, sie ist lediglich über ein
Proxy-Ereignis verdrahtet statt direkt über die Leitungs-Ereignisse.
Relevant für die Aufwandsschätzung des Folgetickets.

### 2.2 Echte Lücke: RESYNC und FEHLERBURST lösen keinen Vorfall aus

`ereignisse.py:58-64`:

```python
STOERUNGSVERDACHT_TYPEN = frozenset({
    EreignisTyp.RECONNECT,
    EreignisTyp.PING_VERLUST_WAN,
    EreignisTyp.PING_VERLUST_LAN,
})
```

`RESYNC` und `FEHLERBURST` fehlen — obwohl beide in §5.5 eigene
Verdikt-Zeilen besitzen. **Konsequenz im Ist-Zustand:** Ein Resync ohne
begleitenden Reconnect erzeugt keinen Vorfall und erscheint nie in der
Verdikt-Tabelle; dasselbe gilt für einen Fehler-Burst. Das ist die
tatsächliche, belegbare Autonomie-Lücke.

Die neue Vorgabe („jedes Leitungs-Ereignis erzeugt für sich einen bewerteten
Vorfall-Abschnitt") schließt diese Lücke — das ist ein konkreter,
nachweisbarer Nutzen des Umbaus und sollte im Bericht als Ist-Mangel
benannt werden, weil er die Änderung sachlich begründet.

### 2.3 Bericht-Modul erwartet die alte Struktur

`bericht.py:955-961` dokumentiert ausdrücklich, dass Vorfall-Marker **nicht**
in die Leitungs-Ereignis-Reihe des Zeitstrahls gehören, „da sie bereits über
`verdikt.einzelverdikte` abgedeckt sind". Nach dem Umbau kehrt sich diese
Beziehung um: Marker werden zur eigenständigen visuellen Annotation,
Einzelverdikte entstehen aus den Leitungs-Ereignissen. `bericht.py` ist
damit **mitbetroffen** — im Bericht bislang nicht erwähnt.

---

## 3. Inkonsistenzen innerhalb von KONZEPT.md

Die Änderung wurde nur in §5.4/§5.5 vorgenommen. Folgende Stellen
widersprechen dem neuen Text im selben Dokument:

| Stelle | Inhalt | Problem |
|---|---|---|
| §3.1, Zeile 50 | „Korrelation Vorfall-Marker ↔ Leitungs-Ereignis (±2-Minuten-Fenster) mit klarem Verdikt." | Beschreibt exakt die abgelöste markerzentrierte Logik |
| §6.3, Zeile 157 | Zeitstrahl mit „Vorfall-Marker als Marker, Leitungs-Ereignisse als Marker darüber" | Trennung entspricht nicht mehr der neuen Rollenverteilung |
| §6.2, Zeile 151 | „Statusfenster mit Störungs-Marker" | Unkritisch, aber die geänderte Bedeutung des Markers sollte durchschlagen |

Da KONZEPT.md laut eigenem Anspruch die **verbindliche Vorgabe** ist
(„Alle Entscheidungen, die der Implementierer nicht selbst treffen soll,
stehen hier"), führen widersprüchliche Stellen dazu, dass ein späterer
Implementierer die alte Regel umsetzt.

---

## 4. Offene Punkte in der Vorgabe selbst

### 4.1 „Zeitlich unmittelbar" ohne Schwellwert

Die Kausalitätsregel nennt keine Zahl. Das war bewusst offengelassen (die
Schwelle sollte real verifiziert werden, vgl. Regel G16). Vertretbar — aber
dann muss im Konzept **ausdrücklich stehen**, dass dies eine
Umsetzungsentscheidung mit Pflicht zur Realverifikation ist. Sonst
widerspricht die Lücke dem Anspruch des Dokuments.

### 4.2 Abschnittsbildung ist undefiniert (wesentlich)

Die Verdikt-Zeile „Kein Ereignis in einem Abschnitt → 🟢 Leitung war stabil"
setzt eine Einteilung des Auswertungszeitraums in Abschnitte voraus, die das
Konzept **nirgends definiert**. Feste Intervalle? Lücken zwischen
Ereignissen? Ein ganzer ereignisfreier Zeitraum als ein Abschnitt?

**Warum das wesentlich ist:** Die Anzahl grüner Abschnitte geht direkt in
`_mehrheitsbild()` und in die Drei-Treffer-Schwelle
(`HANDLUNGSEMPFEHLUNG_SCHWELLE`) ein. Eine feinere Abschnittsbildung würde an
einem ruhigen Tag beliebig viele grüne Verdikte erzeugen und jedes rote
Einzelverdikt im Mehrheitsbild überstimmen — die Handlungsempfehlung würde
faktisch nie mehr auf ein Leitungsproblem hinweisen. Diese Definition muss
vor der Implementierung geklärt werden.

---

## 5. Fachliche Bewertung der Vorgabe

Die niedergeschriebene Regel ist **fachlich schlüssig**:

- Ein Marker, den ein verzögert reagierender Mensch setzt, taugt
  nachweislich nicht als Zeitanker — die Begründung (Nutzer wird bei anderer
  Tätigkeit gestört, versucht erst selbst zu beheben, markiert mit
  unbestimmtem Abstand) ist stichhaltig.
- Ein autonomes Überwachungstool darf seine Kernaussage nicht von
  menschlicher Aufmerksamkeit abhängig machen. Andernfalls entfällt der
  Existenzgrund des Tools (§2, §5.4).
- Die Kausalitätsregel adressiert den ursprünglichen #94-Befund korrekt,
  ohne die berechtigte harte Aussage bei TR-064-bestätigten Reconnects zu
  schwächen — Akzeptanzkriterium (b) aus #94 bleibt erfüllbar.

**Kein fachlicher Einwand gegen die Vorgabe.** Die Einwände betreffen
ausschließlich Vollständigkeit (Abschnitt 3), Präzision (Abschnitt 4) und
die Genauigkeit der Ist-Beschreibung im Bericht (Abschnitt 2.1/2.2).

---

## 6. Empfohlene nächste Schritte

1. Bericht um die präzisere Ist-Beschreibung ergänzen: Autonomie besteht
   bereits über `stoerung_vermutet` (2.1); `RESYNC`/`FEHLERBURST` als
   belegter Ist-Mangel (2.2); `bericht.py` als mitbetroffenes Modul (2.3).
2. KONZEPT.md §3.1/§6.2/§6.3 an die neue Rollenverteilung angleichen (3).
3. Abschnittsdefinition klären und im Konzept festschreiben (4.2) — **vor**
   jeder Implementierung, da sie Mehrheitsbild und Handlungsempfehlung
   bestimmt.
4. Schwellwert-Frage als ausdrückliche Umsetzungsentscheidung mit
   Verifikationspflicht kennzeichnen (4.1).
5. Redmine: Epic für den Umbau anlegen, `#94` per Relation daran hängen,
   Status von `#94` klären (derzeit „In Bearbeitung" ohne Code).

---

## 7. Nachtrag: Umbenennung der Konzeptdatei geprüft und verworfen

Im Zuge der Umsetzung von Abschnitt 6 wurde die Umbenennung von
`Docs/KONZEPT.md` nach `Docs/KONZEPT_FritzBoxAnalyse_Leitungsueberwachung.md`
begonnen (Auftrag Jörg) und nach Aufwand-/Risikoabwägung **wieder
zurückgenommen**.

**Befund:** Der neue Dateiname ist 30 Zeichen länger. Von 75 Verweisen in
`src/` und `tests/` ließen sich nur 9 ersetzen, ohne das 88-Zeichen-Limit
(ruff `E501`) zu sprengen; 66 Docstring-Zeilen hätten eine manuelle
Neuformatierung in produktivem Code erfordert (`tray.py` 24×, `bericht.py`
10×, `speicher.py`/`ereignisse.py` je 4×, u. a.).

**Zwischenfall:** Ein Skript-gestützter automatischer Zeilenumbruch zerriss
dabei mehrzeilige String-Literale (`bericht.py:392` „Unterminated string
literal"); mypy und die Testsammlung schlugen fehl. Sofort per
`git checkout -- src tests` zurückgesetzt, Stand danach wieder sauber
(ruff clean, 459 Tests grün). Kein beschädigter Code wurde committet.

**Abwägung:**

| | Umbenennung durchziehen | Zurückrollen |
|---|---|---|
| Eingriffe in produktiven Code | 66 Docstrings | 0 |
| Risiko | hoch (nachweislich eingetreten) | sehr gering |
| Bleibender Nutzen | sprechenderer Dateiname | — |

**Entscheidung (Jörg, 2026-07-25):** Zurückrollen. Der Nutzen ist rein
kosmetisch, der Preis wären 66 Eingriffe in produktiven Code ohne Bezug zur
eigentlichen Aufgabe — das verletzt zudem die Commit-Granularitätsregel
(„ein Commit pro logisch abgeschlossener Aufgabe"). Falls der sprechende
Name später gewünscht ist, gehört er in ein **eigenes Ticket** mit
vollständiger, ruhig verifizierter Nachziehung aller Verweise.

---

*Erstellt im Rahmen des Prüfauftrags vom 2026-07-25. Abschnitt 7 nachgetragen
nach der zurückgenommenen Umbenennung. Keine bleibende Code-Änderung.*
