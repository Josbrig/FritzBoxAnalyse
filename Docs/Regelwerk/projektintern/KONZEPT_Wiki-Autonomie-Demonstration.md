# Konzept: Redmine-Projektorganisation als Wiki-Demonstration

**Status:** ENTWURF v1 — erstellt 2026-07-27 im Rahmen von Ticket #128
(EPIC #127, Meilenstein M11). Setzt die in
[`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md)
Abschnitt 7a beschriebene projektspezifische Ausnahme technisch um: die
vollständige Redmine/GitLab-Projektorganisation dieses Projekts wird als
Demonstration autonomer KI-Agent-Prozessführung ins GitLab-Wiki (später
GitHub-Wiki) übertragen.

**Bestandsaufnahme (real per API geprüft, 2026-07-27):**
- 132 Redmine-Tickets (offen + geschlossen, alle Meilensteine M1–M11).
- 122 GitLab-Merge-Requests.
- 123 Git-Branches (siehe `git branch -r`).
- GitLab-Version dieser Instanz: **18.8.4-ee** (aktuell, unterstützt
  Mermaid-Rendering in Wiki-Seiten nativ seit deutlich früheren Versionen,
  siehe Abschnitt 4).
- Bisheriger Wiki-Bestand: eine einzige Platzhalter-Seite
  (`FritzBoxAnalyse_Home`, siehe
  [`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md)
  Abschnitt 1.2) — es gibt noch keinen produktiven Wiki-Inhalt, der durch
  dieses Konzept überschrieben würde.

---

## 1. Grundsatzentscheidung: automatisiert generieren, nicht manuell pflegen

Bei 132 Tickets und 122 MRs ist manuelle Pflege ausgeschlossen — sowohl
initial als auch laufend (das Projekt läuft weiter, neue Tickets/MRs
entstehen). Die einzige tragfähige Lösung ist ein **wiederholt
ausführbares Generatorskript**, das den aktuellen Redmine-/GitLab-Stand
per API abruft und daraus Wiki-Seiten baut.

**Konsequenz für den Umgang mit manueller Nachbearbeitung:** Da das
Skript wiederholt ausgeführt wird, um neue Tickets/MRs zu erfassen, würde
eine erneute Ausführung jede manuelle Nachbearbeitung an einer
generierten Seite überschreiben. Die generierten Seiten werden deshalb
als **reine Ableitung** behandelt (kein Ort für redaktionelle
Handarbeit) — inhaltliche Ergänzungen (z. B. die erklärende Startseite
aus Ticket #133) leben auf **separaten, nicht generierten** Seiten, die
auf die generierten Seiten verlinken, aber selbst nie überschrieben
werden. Diese Trennung ist die zentrale Architekturentscheidung dieses
Konzepts.

---

## 2. Seitenstruktur des GitLab-Wikis

```
Home                          ← NICHT generiert, manuell/Ticket #133 (Zweck-Erklärung, Navigation)
Tickets/
  Uebersicht                  ← generiert (Ticket #129): Tabelle aller Tickets, sortiert nach ID,
                                 mit Status/Meilenstein/Tracker, verlinkt auf Einzelseiten
  Ticket-<nr>                 ← generiert (Ticket #129): eine Seite je Ticket (Titel, Status,
                                 Meilenstein, Beschreibung, Journal/Notizen inkl. MR-/Branch-
                                 Verweisen, Beziehungen)
Abhaengigkeiten                ← generiert (Ticket #130): Mermaid-Graph aus precedes/blocks
Merge-Requests                ← generiert (Ticket #131): Tabelle aller MRs mit Ticket-/Branch-Verweis
Branches                      ← generiert (Ticket #132): vollständige Branch-Liste mit Ticket-Zuordnung
```

**Begründung für "eine Seite je Ticket" statt einer einzigen Sammelseite:**
Eine einzige 132-Ticket-Seite wäre unübersichtlich und bei jeder
Neugenerierung ein einziger riesiger Diff. Einzelseiten sind zudem direkt
verlinkbar (`[[Ticket-116]]`) — genau das, was Ticket #131 (MR→Ticket)
und #132 (Branch→Ticket) technisch brauchen.

**Namenskonvention:** `Ticket-<nr>` (GitLab-Wiki-Slugs erlauben Bindestriche,
keine Sonderzeichen nötig) — durchgehend, damit das Generatorskript aus
einer Ticketnummer den Slug ohne Sonderfälle ableiten kann.

---

## 3. Technischer Mechanismus: Generatorskript

**Sprache/Ort:** PowerShell, `scripts/wiki/` (neues Unterverzeichnis,
analog zu `scripts/redmine/` und `scripts/gitlab/` — G18-Prinzip:
versioniertes Skript statt Einmal-Aufruf).

**Datenquellen (alle bereits per API erreichbar, wie in dieser Session
verifiziert):**
- Redmine: `GET /issues.json?project_id=2&status_id=*&limit=100&offset=N`
  (Paginierung nötig ab 100 Tickets), `GET /issues/<id>.json?include=journals,relations`
  für Details je Ticket.
- GitLab: `GET /projects/123/merge_requests?state=all&per_page=100`
  (Paginierung ab 100 MRs — bei 122 MRs zwei Seiten nötig),
  `GET /projects/123/repository/branches?per_page=100` (bei 123 Branches
  ebenfalls zwei Seiten).
- GitLab-Wiki-Schreibzugriff: `POST`/`PUT /projects/123/wikis` (Felder
  `title`, `content`, `format=markdown`) — real in dieser Session
  getestet (Seite `Test_Mermaid_Rendering` erfolgreich angelegt).

**Ausführungsmodell:** Ein Hauptskript `scripts/wiki/generiere_wiki.ps1`,
das die vier generierten Bereiche (Tickets, Abhängigkeiten, MRs,
Branches) nacheinander aufbaut — aufgeteilt in vier Funktionsblöcke, die
den vier Kind-Tickets #129–#132 entsprechen, aber in EINEM Skript
zusammengeführt werden (nicht vier getrennte Skripte), da sie dieselbe
Grundinfrastruktur (Redmine-/GitLab-API-Zugriff, Wiki-Schreibfunktion)
teilen — Vermeidung von Code-Duplikation.

**Wiederholte Ausführung:** Jeder Lauf überschreibt die generierten
Seiten vollständig neu aus dem aktuellen API-Stand (idempotent) — kein
inkrementelles Diffing nötig, da GitLab selbst die Versionshistorie einer
Wiki-Seite führt (jede Content-Änderung wird dort als eigene Wiki-Page-
Revision sichtbar, das ersetzt ein eigenes Änderungsprotokoll).

---

## 4. Mermaid-Eignung für das Abhängigkeitsdiagramm (Ticket #130)

**Befund:** GitLab unterstützt Mermaid-Diagramme in Markdown-Inhalten
(Wiki, Issues, MRs) seit GitLab 13.6 (2020) nativ über
` ```mermaid `-Codeblöcke, ohne zusätzliche Konfiguration. Diese Instanz
läuft auf **18.8.4-ee**, also weit innerhalb des unterstützten Bereichs.
Eine Testseite (`Test_Mermaid_Rendering`, angelegt 2026-07-27 im Rahmen
dieses Tickets) mit einem einfachen `graph LR`-Diagramm wurde erfolgreich
per API erstellt; das tatsächliche visuelle Rendering ist im Browser zu
bestätigen (kein Browser-Zugriff in dieser Session) — das ist eine
niedrige Restunsicherheit, aber laut GitLab-Dokumentation und -Version
nicht zu erwarten.

**Diagrammtyp:** Mermaid `gantt` erfordert Start-/Enddaten für jede
Aufgabe. Ein Blick in die bestehenden Ticket-Daten zeigt: `start_date`/
`due_date` sind bei den meisten Tickets gesetzt (oft identisch, siehe z. B.
Ticket #113: `start_date`/`due_date` beide `2026-07-27`) — das ergäbe in
einem echten Gantt-Diagramm nur Ein-Tage-Balken ohne aussagekräftige
Dauer, nicht die eigentlich interessante **Reihenfolge/Abhängigkeit**.

**Entscheidung:** Mermaid `graph`/`flowchart` (gerichteter Graph) statt
`gantt` — bildet die `precedes`/`blocks`-Beziehungen als Pfeile zwischen
Ticket-Knoten ab, unabhängig von Datumswerten. Das entspricht dem
eigentlichen Zweck (Reihenfolge/Parallelisierbarkeit erkennen, siehe
Hauptkonzept G7) besser als ein zeitachsenbasiertes Gantt. Bei sehr
vielen Tickets (132) wird ein einziger Graph unübersichtlich — daher: ein
Graph **je Meilenstein/EPIC** (mehrere kleinere Mermaid-Blöcke auf der
Abhängigkeiten-Seite) statt eines einzigen Mammut-Graphen.

---

## 5. Ticket→Branch→MR-Verknüpfung

**Ticket→Branch:** Branch-Namen folgen durchgehend dem Muster
`<praefix>/<ticketnummer>-<kurzbeschreibung>` (z. B.
`feature/116-anwendungs-marker-auto-zusammenfuehrung`) — die Ticketnummer
ist per Regex `^\w+/(\d+)-` aus dem Branch-Namen ableitbar. Zusätzlich
enthält jede `start_ticket.ps1`-Notiz im Redmine-Journal den exakten
Branch-Namen ("Branch: `<name>`") — das ist die **verlässlichere** Quelle,
da nicht jeder Branch zwingend dem Namensschema folgt (z. B. reine
Doku-Branches wie `doku/wiki-konzept-autonomie-demonstration-ausnahme`
ohne Ticketnummer im Namen). Das Generatorskript nutzt beide Quellen:
zuerst Journal-Text-Suche nach "Branch: ", Fallback auf Regex-Extraktion
aus dem Branch-Namen selbst.

**Branch→MR:** GitLab-MRs referenzieren den Quell-Branch direkt
(`source_branch`-Feld der API) — eindeutige 1:1-Zuordnung ohne
Textanalyse nötig.

**MR→Ticket:** Alle bisherigen MR-Titel/Beschreibungen dieses Projekts
enthalten durchgehend "Ticket #<nr>" (verifiziert an den in dieser
Session erstellten MRs, z. B. "!122 (Ticket #127)") — Regex
`Ticket #(\d+)` auf Titel+Beschreibung liefert die Zuordnung.

---

## 6. Format: kein Konvertierungsbedarf

**Befund:** Alle geprüften Redmine-Ticket-Beschreibungen (Stichprobe:
Ticket #1, #108) sind bereits in reinem Klartext mit einfachen
Zeilenumbrüchen verfasst, ohne Textile-Auszeichnungen (`h1.`, `*fett*`,
`"Link":URL`). Das bedeutet: **keine Textile→Markdown-Konvertierung
nötig** — der Ticket-Text kann nahezu unverändert in GitLab-Markdown-
Wiki-Seiten übernommen werden, lediglich einfache Ersetzungen sind
sinnvoll (z. B. `#<nr>`-Verweise auf `[[Ticket-<nr>]]`-Wiki-Links
umschreiben, wo Redmine-intern Ticketnummern referenziert werden, damit
die Verlinkung auch im Wiki funktioniert).

---

## 7. Offene Punkte für die Umsetzung (#129–#133)

- Paginierung ist bei Redmine (>100 Tickets) und GitLab (>100 MRs/Branches)
  zwingend zu implementieren, sonst werden nur die ersten 100 Einträge
  erfasst.
- Rate-Limiting/Performance: bei 132 Ticket-Detailabfragen (je mit
  `include=journals,relations`) plus 122 MR- und 123 Branch-Abfragen ist
  mit mehreren hundert API-Aufrufen zu rechnen — das Skript sollte das
  nicht parallelisieren (Gefahr von Rate-Limit-Fehlern), sondern seriell
  mit kurzer Pause zwischen Aufrufen laufen, ähnlich dem bereits
  etablierten Retry-Muster in `mr_and_merge.ps1`.
- Die Testseite `Test_Mermaid_Rendering` sollte nach der Verifikation
  durch Jörg (visuelle Bestätigung im Browser) wieder entfernt werden, da
  sie kein dauerhafter Bestandteil der Wiki-Struktur ist.
