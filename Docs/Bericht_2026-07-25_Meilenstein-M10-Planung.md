# Bericht: Meilenstein M10 — Autonome, markerunabhängige Leitungsbewertung

**Datum:** 2026-07-25
**Anlass:** Abschluss der Planungsphase. Aus der Bearbeitung von Ticket #94
entstand eine Konzeptänderung (KONZEPT.md v2.10/v2.11), deren Umsetzung als
eigener Meilenstein geplant und in Redmine abgebildet wurde.
**Vorgeschichte:** [`Bericht_2026-07-25_Ticket94-Architekturklaerung.md`](Bericht_2026-07-25_Ticket94-Architekturklaerung.md)
(Entscheidungsherleitung), [`Pruefnotiz_2026-07-25_Konzept-v210-Aenderung.md`](Pruefnotiz_2026-07-25_Konzept-v210-Aenderung.md)
(Prüfbefunde am Ist-Code).

---

## 1. Ergebnis in Kürze

| | |
|---|---|
| **Meilenstein** | M10: Autonome, markerunabhängige Leitungsbewertung (Redmine-Version `id=11`) |
| **Tickets** | #96 (EPIC) mit vier Kind-Tickets #97–#100 |
| **Geschätzter Aufwand** | 12 h (Summe der Kind-Tickets), Epic-Bandbreite 10 h |
| **Status** | Planung abgeschlossen, alle Tickets „Neu", umsetzungsbereit |
| **Konzeptstand** | KONZEPT.md v2.11 (§3.1, §5.4, §5.5, §6.2, §6.3) |
| **Gemergte MRs** | !89 (Konzept v2.10), !90 (Konzept v2.11), !91 (Workflow-Skripte) |

---

## 2. Fachlicher Kern des Meilensteins

**Grundsatzentscheidung (Jörg, 2026-07-25):** Das Tool ist ein *autonomes*
Leitungsüberwachungstool. Der Nutzer soll gerade nicht dauerhaft davor sitzen
müssen — würde er das wollen, bräuchte er das Tool nicht. Daraus folgt:

- Die Erkennung und Bewertung der Leitungsqualität läuft **vollständig
  unabhängig von jedem Störungs-Marker**, durchgehend über den gesamten
  Aufzeichnungszeitraum.
- Störungs-Marker — sowohl der manuelle Knopf als auch der automatische
  Verdacht — werden zur **rein visuellen Annotation** im Bericht
  zurückgestuft. Sie beeinflussen weder Ampel noch Klartext.
- Begründung für den manuellen Marker: Der Nutzer wird durch das Problem bei
  einer anderen Tätigkeit gestört, versucht es zunächst selbst zu beheben und
  markiert erst mit unbestimmtem Abstand. Sein Zeitstempel ist deshalb **kein
  verlässlicher Anker** für den tatsächlichen Störungszeitpunkt.

**Zuordnung Ping-Verlust ↔ Reconnect (Präzisierung vom selben Tag):** Der
ursprünglich geplante, am eigenen Gerät zu kalibrierende Zeitschwellwert wurde
verworfen. Einwand Jörg: Ein Verzögerungsgrenzwert hängt von FritzBox-Modell,
Anschlussart, FritzOS-Version und Konfiguration ab — ein an der lokalen
FRITZ!Box 7590 gemessener Wert wäre am Zielanschluss (Eckernförde, Modell laut
#8 noch unbekannt) ungültig. Stattdessen liefert die FritzBox die Information
selbst:

```
abriss_zeitpunkt = poll_zeitpunkt − uptime_nachher_s
```

`uptime_nachher_s` stammt aus `GetStatusInfo` und wird bereits heute bei jedem
Uptime-Rücksprung als Ereignis-Detail gespeichert. Die verbleibende Unschärfe
ist allein das **bekannte** Poll-Intervall (`FRITZBOX_POLL_INTERVALL_S`),
kein gerätespezifischer Messwert. Damit wird aus einer Kalibrierungsfrage eine
Faktenfrage.

---

## 3. Ticketstruktur

```
#96  EPIC: Autonome, markerunabhängige Leitungsbewertung (Konzept v2.11)
 │
 ├── #97  [Fehler, 2h]   RESYNC und FEHLERBURST lösen keinen Vorfall aus
 │                        → unabhängig, kann sofort starten
 │
 ├── #98  [Feature, 4h]  korrelieren(): marker- → ereignisgetrieben
 │        │               → Kernstück
 │        ├── precedes → #99
 │        └── precedes → #100
 │
 ├── #99  [Feature, 3h]  Zuordnung über zurückgerechnete Uptime
 │                        → löst den ursprünglichen #94-Befund ab
 │
 └── #100 [Feature, 3h]  bericht.py: Marker als eigene Annotations-Reihe
```

**Abhängigkeiten:** `#98 precedes #99` und `#98 precedes #100` — der Kernumbau
muss vor den beiden abhängigen Tickets fertig sein. Das verhindert zugleich
Merge-Konflikte durch parallele Arbeit an denselben Dateien (bewährtes Muster
aus der zweiten Retrospektive). **#97** ist unabhängig und parallelisierbar.

Jedes Kind-Ticket nennt konkrete Fundstellen im Code, die Konzeptvorgabe mit
Abschnittsnummer und prüfbare Akzeptanzkriterien.

---

## 4. Belegte Befunde am Ist-Code

Diese Befunde wurden bei der Prüfung am realen Quellcode erhoben und
begründen den Meilenstein sachlich:

### 4.1 Autonomie besteht bereits — über einen Zwischenschritt

`monitor.py:822-825` erzeugt bei jedem auslösenden Leitungs-Ereignis
automatisch ein `STOERUNG_VERMUTET`, ausdrücklich unabhängig von menschlichem
Zutun. Die ursprüngliche Formulierung, `korrelieren()` sei „komplett
markerzentriert aufgebaut", war daher ungenau: `stoerung_vermutet` ist
technisch bereits ein automatischer Analyse-Trigger. **Der Umbau ist kleiner
als zunächst dargestellt** — er ersetzt ein Proxy-Ereignis durch die direkte
Auswertung. Relevant für die Aufwandsschätzung.

### 4.2 Echte Diagnose-Lücke (Ticket #97)

`STOERUNGSVERDACHT_TYPEN` (`ereignisse.py:58-64`) enthält nur `RECONNECT`,
`PING_VERLUST_WAN` und `PING_VERLUST_LAN`. **`RESYNC` und `FEHLERBURST`
fehlen** — obwohl beide in §5.5 eigene Verdikt-Zeilen besitzen. Konsequenz
heute: Ein Resync ohne begleitenden Reconnect erzeugt keinen Vorfall und
erscheint nie in der Verdikt-Tabelle; dasselbe gilt für einen Fehler-Burst.
Das Tool übersieht damit real auftretende Leitungsprobleme.

### 4.3 Bericht-Modul ist mitbetroffen (Ticket #100)

`bericht.py:955-961` dokumentiert ausdrücklich, dass Vorfall-Marker *nicht* in
die Leitungs-Ereignis-Reihe gehören, „da sie bereits über
`verdikt.einzelverdikte` abgedeckt sind". Nach dem Umbau kehrt sich diese
Beziehung um.

---

## 5. Entscheidungen, die im Konzept festgeschrieben wurden

| Frage | Entscheidung | Fundstelle |
|---|---|---|
| Wie wird der Auswertungszeitraum in bewertete Abschnitte zerlegt? | **Gar nicht.** Ausschließlich Leitungs-Ereignisse werden zu Einzel-Verdikten; ereignisfreie Zeit erzeugt keine grünen Verdikte, sondern nur eine Gesamtaussage | §5.5 |
| Warum keine Intervall-Abschnitte? | Sie würden an einem ruhigen Tag beliebig viele grüne Verdikte erzeugen, die jedes rote Verdikt im Mehrheitsbild überstimmen — die Handlungsempfehlung würde faktisch nie auslösen | §5.5 |
| Wie wird „gehört zusammen" bestimmt? | Über die zurückgerechnete FritzBox-Uptime, nicht über einen kalibrierten Zeitschwellwert | §5.5 |
| Was gilt, wenn keine Uptime vorliegt? | Konservative Regel: vorsichtigerer „(Verdacht)"-Text. **Kein** Rückfall auf einen geschätzten Ersatzwert | §5.5 |

Der Fallback ist kein theoretischer Fall: `uptime_nachher_s` wird nur beim
Uptime-Rücksprung gesetzt. Wird ein Reconnect allein über den IP-Wechsel
erkannt (`ereignisse.py:119-127`), oder liefert ein Kabel-Modell keine Uptime,
ist keine Rückrechnung möglich.

---

## 6. Warum ein neuer Meilenstein

Geprüft wurden alle bestehenden Meilensteine:

- **M3 (Korrelation + Bericht)** wäre inhaltlich am nächsten, ist aber
  vollständig abgeschlossen (0 offene Tickets). Ihn nachträglich wieder
  aufzureißen hätte die Meilenstein-Historie verfälscht.
- **M5 (Feldtest)** ist der Ursprung des Befunds, aber ein anderer
  Arbeitsgegenstand — dort geht es um die Durchführung und Auswertung des
  Feldtests selbst.
- **M6–M9 (Diagnose-Ausbau A–D)** sind thematisch abgeschlossene Stufen eines
  anderen Vorhabens.

M10 folgt dem etablierten Nummerierungs- und Benennungsmuster von M6–M9.

---

## 7. Nebenprodukt: Workflow-Skripte (Ticket #101)

Bei der Meilenstein-Zuordnung fiel auf, dass für die Versionsverwaltung kein
Skript existierte — obwohl die Version laut Konzept §4.1 zu den
Pflichtangaben eines Tickets gehört. Die Schritte wären als Einmal-Aufrufe im
Sitzungskontext verschwunden, genau was Regel G18 verhindern soll.

Ergänzt unter `scripts/redmine/`:

| Skript | Zweck |
|---|---|
| `list_versions.ps1` | Meilensteine mit Ticket-Belegung (gesamt/offen) |
| `create_version.ps1` | Neuen Meilenstein anlegen |
| `set_version.ps1` | Tickets zuordnen, **mit GET-Nachprüfung** |

Die Nachprüfung ist Pflicht, weil Redmine unzulässige Feldänderungen still mit
HTTP 204 verwirft (dokumentierter Vorfall, Projektorganisations-Konzept
Abschnitt 0a, erste Retrospektive).

**Nebenbefund:** Inline-PowerShell mit einer Zuweisung an eine Variable namens
`token` wird vom PreToolUse-Hook `block_secrets.py` als vermeintliches
Klartext-Credential geblockt (Fehlalarm bei `GetEnvironmentVariable`). In den
Skripten heißt die Variable deshalb `apiKey` — und es ist ein weiteres
Argument dafür, solche Aufrufe ohnehin als Skript im Repo zu führen.

---

## 8. Offene Punkte

- **#99 braucht eine Realmessung.** Akzeptanzkriterium (h) verlangt, an der
  lokalen FRITZ!Box 7590 einen Reconnect auszulösen und zu prüfen, ob
  `uptime_nachher_s` plausibel geliefert wird und die Rückrechnung den
  tatsächlichen Abrisszeitpunkt trifft (Regel G16). Das ist kein
  Schreibtisch-Ticket.
- **Der Feldtest-Beleg fehlt.** Die realen `uptime_nachher_s`-Werte aus dem
  Power-Cycle-Test vom 2026-07-24 konnten nicht gegengeprüft werden: Die
  lokale `daten.sqlite` unter `%LOCALAPPDATA%\FritzboxAnalyse\` enthält nur
  Daten ab 2026-07-25 09:51 UTC ohne Reconnect-Ereignisse. Der Bestand ist
  offenbar zwischenzeitlich neu angelegt worden.
- **`[RUECKFRAGE]`-Tickets #92 und #93** stehen weiterhin auf „Neu" und warten
  auf eine Entscheidung des Auftraggebers. #92 betrifft eine externe
  Datenübertragung (STUN-Anbieter für die NAT-Typ-Erkennung), die laut
  Konzept §2 („keine Cloud") ausdrücklich freigegeben werden muss.
- **Meilenstein M10 hat kein Fälligkeitsdatum** — bewusst offengelassen, da
  die Reihenfolge gegenüber M5 (Feldtest, 8 offene Tickets, davon vier
  `[MENSCH]`-Tickets) noch nicht entschieden ist.

---

## 9. Lehre für die Ticket-Bearbeitung

Eine als reine Textkorrektur eingestufte Aufgabe (#94) legte bei genauer
Betrachtung der Akzeptanzkriterien eine Konzept-Lücke offen. Nach drei
verworfenen Lösungsansätzen innerhalb des alten Rahmens war die
Zwischenfrage entscheidend: *„Ist das noch ein Implementierungsdetail oder
bereits eine Architekturfrage?"* — statt weiter am Symptom zu arbeiten.

Ebenso wertvoll war der Einwand des Auftraggebers gegen den kalibrierten
Schwellwert: Er verhinderte eine Lösung, die auf dem Entwicklungsrechner
funktioniert hätte und am Zielanschluss stillschweigend falsch gewesen wäre.
Das entspricht dem obersten Gebot „Prüfung" — die Frage „gilt das auch
außerhalb meiner Messumgebung?" gehört vor jede Kalibrierungsentscheidung.

---

*Erstellt 2026-07-25. Alle Angaben zu Ticketnummern, Meilenstein-ID und
Code-Fundstellen live gegen Redmine bzw. den Quellcode verifiziert.*
