# Teilkonzept: Nutzung der beiden projekteigenen Wikis (Redmine + GitLab)

**Status:** ENTWURF v1 — Teilkonzept zu
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)
(dort Abschnitt 2 „Arbeitsteilung: Was liegt wo"), erstellt 2026-07-23.
Erprobungsumgebung wie im Hauptkonzept: Redmine-Projekt `fritzboxanalyse`
(ID 2), GitLab-Projekt `tools/fritzboxanalyse` (ID 123) auf gitserver.

**Anlass:** Redmine und GitLab bieten in diesem Projekt **beide** ein
eigenes Wiki-Modul. Ohne klare Aufteilung entsteht entweder doppelte
Pflege derselben Information (Inkonsistenzrisiko: welche Fassung stimmt?)
oder ein Wiki verwaist, weil unklar ist, wofür es zuständig ist — genau das
ist real bereits eingetreten (siehe Abschnitt 1).

---

## 1. Verifizierte Bestandsaufnahme (Stand 2026-07-23)

Beide Systeme wurden live per API abgefragt, keine Annahme übernommen.

### 1.1 Redmine-Wiki

- Modul `wiki` ist im Projekt aktiviert (`enabled_modules`, per
  `GET /projects/2.json?include=enabled_modules` bestätigt).
- **Drei Seiten vorhanden**, alle aus der frühen Projektphase:

  | Seite | Angelegt | Zuletzt geändert | Inhalt |
  |---|---|---|---|
  | `Rechtetest` | 2026-07-18 | 2026-07-18 | Einmaliger Test, ob `nutzer-agent` Wiki-Seiten anlegen darf |
  | `Wiki` | 2026-07-18 | 2026-07-18 (v2) | Statuslog „Session 2: Vollautonomie aktiv" — Meilenstein-/Entscheidungslog gemäß G8 |
  | `Restplanung` | 2026-07-19 | 2026-07-19 | Vollständige Ticket-/Zeitschätzungsplanung bis Projektabschluss, Stand nach M1+M2 |

- **Befund:** Das Redmine-Wiki wurde in den ersten zwei Projekttagen
  aktiv als Entscheidungs-/Statuslog genutzt (genau wie in Abschnitt 2 des
  Hauptkonzepts vorgesehen, G8). Seit 2026-07-19 wurde **keine einzige
  Seite mehr ergänzt oder aktualisiert** — obwohl seither die Meilensteine
  M3 bis M9, sechs weitere Konzept-Retrospektiven-Versionen (v2.2–v2.7) und
  über 70 weitere Tickets folgten. Die Seite `Restplanung` ist inzwischen
  faktisch überholt (nennt u. a. Tickets #25–#28 als noch unklar terminiert,
  die längst existieren und teils abgeschlossen sind).
- Schreibrechte der Agentenrolle: laut Hauptkonzept Abschnitt 1.2 „Wiki
  lesen/schreiben ✓", Löschen ✗ 403 — technisch also durchgehend nutzbar
  gewesen, die Lücke ist ein Pflege-, kein Rechteproblem.

### 1.2 GitLab-Wiki

- Feature `wiki_enabled: true` im Projekt (`GET /projects?search=...`
  bestätigt).
- **Genau eine Seite vorhanden**, Slug `FritzBoxAnalyse_Home`, Format
  Markdown. Ihr gesamter Inhalt:

  ```
  <Fritzbox_Analyse_Home, hier starten>
  ```

- **Befund:** reiner Platzhabertitel ohne echten Inhalt — das GitLab-Wiki
  wurde technisch angelegt, aber nie wirklich bespielt. Das deckt sich mit
  dem bereits im Hauptkonzept (Abschnitt 2 „Lücke, die diese Retrospektive
  aufdeckt", und Abschnitt 8, zweimal als offener Punkt) dokumentierten
  Befund, dass das dort vorgesehene „Agenten-Handbuch" bislang nicht
  entstanden ist.

### 1.3 Kernproblem

Beide Wikis sind technisch gleichwertig nutzbar (lesbar, beschreibbar,
API-ansprechbar). Es gibt **keinen technischen Grund**, eines zu bevorzugen
— die Entscheidung muss also allein über den **Zweck** und die
**erreichbare Zielgruppe** fallen, sonst pflegt der Agent künftig entweder
beide parallel (Redundanz, Divergenzrisiko) oder keines zuverlässig
(wie aktuell das Redmine-Wiki seit 07-19).

---

## 2. Der entscheidende Unterschied zwischen beiden: Zugriffsvoraussetzung

Redmine-Wiki und GitLab-Wiki unterscheiden sich in genau einem Punkt, der
für die Aufteilung ausschlaggebend ist:

| | Redmine-Wiki | GitLab-Wiki |
|---|---|---|
| **Erreichbar ohne** | Redmine-Zugriff nicht nötig für's *Lesen* der fertigen Seite über die URL, aber **jede Information, die dort steht, ist an Redmine-Kontext gebunden** (Tickets, Versionen, Journal-Einträge, die die Seite referenziert) | **Kein Redmine-Zugriff nötig.** Wer nur `git clone` auf das Repo macht (z. B. ein neuer Agent, der zuerst das Repo statt Redmine öffnet), sieht das GitLab-Projekt und damit auch dessen Wiki |
| **Lebensdauer der Information** | An den Ticket-/Versions-Lebenszyklus gekoppelt — Entscheidungen, die sich auf konkrete Tickets beziehen, verlieren an Aussagekraft, sobald der Ticketbestand sich stark weiterentwickelt (siehe `Restplanung`, jetzt überholt) | Unabhängig vom Ticketstand — technisches Wissen über das Repo selbst (wie baut man, wie testet man, welche Eigenheiten hat dieses System) veraltet nur, wenn sich die Technik selbst ändert |
| **Typischer Leser** | Jörg (Aufsicht/Kontrolle) und Agenten, die bereits *im* Redmine-Ticketfluss arbeiten | Jeder Agent, der dieses Repo öffnet — auch ganz ohne Redmine-Session, rein über Git |

Daraus folgt die Aufteilung nach **Zweck**, nicht nach Belieben:

- Das Redmine-Wiki ist der richtige Ort für alles, was **an den
  Projektverlauf selbst** gebunden ist: Entscheidungen, Meilenstein-
  Zusammenfassungen, „was wurde wann und warum entschieden" — Inhalte, die
  ohnehin nur im Zusammenhang mit Tickets/Versionen einen Sinn ergeben.
- Das GitLab-Wiki ist der richtige Ort für alles, was **unabhängig vom
  Ticketstand** gilt: wie man in diesem Repo technisch arbeitet — Branch-
  Namenskonvention, Testbefehle, bekannte Eigenheiten (`--ssl-no-revoke`,
  Zertifikatsimport, Envvar-Neueinlesung), kurz: das „Agenten-Handbuch für
  dieses Repo", das schon in Abschnitt 2 des Hauptkonzepts vorgesehen war,
  aber nie entstanden ist.

Diese Trennung ist keine neue Erfindung dieses Teilkonzepts, sondern die
**Präzisierung und Umsetzung** der bereits im Hauptkonzept angelegten,
aber bisher nicht befüllten Vorgabe.

---

## 3. Konkrete Regel: Wer schreibt was, wann

### 3.1 Redmine-Wiki — Entscheidungs-/Meilenstein-Log dieses Projekts

**Zuständig für:**
- Zusammenfassung je abgeschlossenem Meilenstein (M1, M2, M3, ... — analog
  zur bisherigen Praxis auf der Seite `Wiki`).
- Entscheidungen mit Tragweite über ein Einzelticket hinaus (z. B. „Link-
  Down wird als `resync` mit Zusatzgrund gespeichert, weil das Schema
  keinen eigenen Ausfalltyp kennt").
- Grobe Restplanung/Zeitschätzung, **mit Datum im Seitentitel oder direkt
  im Text**, damit erkennbar bleibt, dass es eine Momentaufnahme ist, keine
  dauerhaft gültige Aussage (siehe Lehre aus der jetzt überholten
  `Restplanung`-Seite).

**Nicht zuständig für:** technisches „Wie baue/teste ich dieses Repo"-Wissen
— das gehört ins GitLab-Wiki (3.2), sonst entsteht doppelte Pflege.

**Aktualisierungsanlass:** nach jedem abgeschlossenen Meilenstein (bereits
als G8 im Hauptkonzept verankert). Diese Regel bestand bereits — neu ist
hier nur die Klarstellung, dass „nach jedem Meilenstein" auch bedeutet:
**die alten Planungsseiten aktiv als überholt kennzeichnen oder aktualisieren**,
statt sie stillschweigend veralten zu lassen. Konkrete Konsequenz aus Punkt
1.1: Die Seite `Restplanung` wird beim nächsten Redmine-Wiki-Update mit
einem Hinweis „überholt, Stand 2026-07-19" versehen oder durch eine
aktuelle Fassung ersetzt.

### 3.2 GitLab-Wiki — Technisches Agenten-Handbuch für dieses Repo

**Zuständig für:**
- Wie man dieses Repo lokal aufsetzt (venv, Abhängigkeiten).
- Testbefehle (`pytest`, `ruff`, `mypy` — die konkreten Aufrufe, nicht die
  Testphilosophie, die bleibt im Hauptkonzept Abschnitt 4.4).
- Bekannte technische Eigenheiten dieses konkreten Systems/Repos
  (TLS-/Zertifikatsbesonderheiten von gitserver, `--ssl-no-revoke`,
  Windows-spezifische PowerShell-Fallstricke).
- Kurzverweis auf die Workflow-Skripte (`scripts/redmine/`,
  `scripts/gitlab/`, `scripts/README.md`) — **nicht** deren Inhalt
  duplizieren, sondern auf die versionierten Skripte im Repo verweisen
  (die sind laut G18 bereits die maßgebliche, ausführbare Dokumentation).
- Ein-Satz-Verweis auf `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
  als übergeordnetes Regelwerk, für den Fall, dass ein Agent das Repo ohne
  jeden Redmine-Kontext öffnet und zuerst wissen muss, wo er weiterlesen
  soll.

**Nicht zuständig für:** Projektentscheidungen, Ticketverlauf, Meilenstein-
Historie — das gehört ins Redmine-Wiki (3.1) bzw. bleibt ohnehin im
Ticket-Journal selbst nachvollziehbar.

**Aktualisierungsanlass:** wenn sich etwas an der technischen Arbeitsweise
selbst ändert (neuer Testbefehl, neu entdeckte Eigenheit) — nicht an einen
Meilenstein gekoppelt, sondern ereignisgetrieben.

**Erstbefüllung (dieses Teilkonzept schließt die Lücke):** Da die Seite
aktuell nur einen Platzhalter enthält, wird sie im Rahmen dieses
Teilkonzepts mit einem minimalen, aber echten Einstieg ersetzt: Kurz-
Setup, Verweis auf `scripts/README.md` für die Workflow-Skripte, Verweis
auf das Hauptkonzept für die Regeln, Verweis auf `Docs/KONZEPT.md` für die
fachliche Spezifikation. Kein Duplikat von Abschnitt 7 des Hauptkonzepts
(„Technische Referenz") — stattdessen ein Verweis dorthin, damit es nur
eine maßgebliche Fassung gibt (siehe Abschnitt 4).

### 3.3 Was in keines der beiden Wikis gehört

Zur Abgrenzung, weil beide Wikis sonst leicht zu Auffangbecken für alles
werden:

- **Fachliche/technische Spezifikation** (was das Programm tun soll, wie
  es aufgebaut ist) bleibt in `Docs/KONZEPT.md` und den weiteren
  `Docs/KONZEPT_*.md`-Dateien im Repo — versioniert mit dem Code, nicht im
  Wiki. Wikis sind für Prozess-/Entscheidungs-/Handbuchwissen zuständig,
  nicht für die Spezifikation selbst (Rangfolge, siehe Hauptkonzept
  Abschnitt 2: „Repo `Docs/` > Redmine-Wiki > GitLab-Wiki > DokuWiki").
- **Session-Berichte einzelner Vorfälle** (wie `Bericht_2026-07-19_Redmine-
  Workflow-Regression.md`) bleiben als eigene Dateien in `Docs/` — sie sind
  bereits versioniert, verlinkbar per Commit und Teil der Code-Traceability
  (G12/G13). Eine Kopie oder Zusammenfassung im Wiki wäre reine Redundanz.
- **Projektübergreifendes Wissen** (Credentials-Fundorte, Systeminfos,
  Git/GitHub-Regelwerk) bleibt im DokuWiki `wiki.example.invalid` — siehe Hauptkonzept
  Abschnitt 2, unverändert.

---

## 4. Warum keine Spiegelung/Verlinkung zwischen beiden Wikis

Denkbare Alternative wäre gewesen, in jedem Wiki einen Verweis auf das
jeweils andere zu pflegen oder Inhalte zu spiegeln. Bewusst **nicht**
gewählt:

- **Kein Redundanz-Zwang:** Da die Zuständigkeiten in Abschnitt 3
  überschneidungsfrei getrennt sind (Entscheidungslog vs. technisches
  Handbuch), gibt es keinen Inhalt, der an beiden Orten stehen müsste. Ein
  Agent, der eine Projektentscheidung sucht, ist im Redmine-Kontext
  (Ticket → ggf. Wiki); ein Agent, der technisches Repo-Wissen sucht, ist
  im GitLab-Kontext (Repo → ggf. Wiki). Beide Kontexte treffen sich ohnehin
  im Hauptkonzept-Dokument im Repo, das aus beiden Richtungen erreichbar
  ist (Redmine-Wiki-Seiten können darauf verweisen, GitLab-Wiki liegt
  bereits im selben Repo).
- **Ein einziger Verweispunkt statt wechselseitiger Links:** Statt dass
  beide Wikis aufeinander verweisen (Pflegeaufwand bei jeder Änderung,
  Broken-Link-Risiko), verweisen beide stattdessen auf dieselbe
  maßgebliche Quelle: `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
  im Repo. Das ist der einzige Ort, der die Gesamtaufteilung erklärt — ein
  Agent, der in einem der beiden Wikis landet und den Gesamtzusammenhang
  sucht, findet ihn über genau einen Link, nicht über zwei möglicherweise
  divergierende.

---

## 5. Umsetzung (Ergebnis dieser Session)

1. **GitLab-Wiki-Seite `FritzBoxAnalyse_Home` neu befüllt** (ersetzt den
   bisherigen Platzhalter) mit Kurz-Setup, Verweis auf
   `scripts/README.md`, Verweis auf dieses Teilkonzept und das
   Hauptkonzept, Verweis auf `Docs/KONZEPT.md`.
2. **Redmine-Wiki-Seite `Restplanung` als überholt gekennzeichnet**
   (Hinweiszeile am Seitenanfang, Inhalt selbst bleibt als historisches
   Dokument stehen statt gelöscht zu werden — passend zur generellen
   Traceability-Haltung dieses Projekts, G12/G13).
3. **Dieses Teilkonzept** als eigenständige, verlinkte Datei angelegt
   (statt Abschnitt 2 des Hauptkonzepts aufzublähen) und dort verlinkt.

---

## 6. Offene Punkte

- Die Redmine-Wiki-Seite `Wiki` (Statuslog) wurde seit 2026-07-18 nicht
  fortgeschrieben, obwohl G8 „nach jedem Meilenstein" verlangt. Ob das
  bewusst zugunsten der ausführlicheren Retrospektiven im Hauptkonzept
  (Abschnitt 0a) unterblieben ist, oder ob hier tatsächlich eine Lücke
  besteht, sollte in der nächsten Retrospektive geklärt werden — die
  Retrospektiven im Hauptkonzept decken den Meilenstein-Rückblick
  inhaltlich bereits weitgehend ab, was die Frage aufwirft, ob das
  Redmine-Wiki-Statuslog in seiner ursprünglich vorgesehenen Form (G8)
  noch einen eigenständigen Zweck neben den Hauptkonzept-Retrospektiven
  hat oder ob G8 entsprechend nachgeschärft werden sollte.
- Sollte künftig ein zweites Projekt nach diesem Muster aufgesetzt werden
  (weitere „Piloten" analog `luft-analyse`/`fritzboxanalyse`), ist zu
  prüfen, ob die hier getroffene Aufteilung unverändert übertragbar ist
  oder projektspezifisch angepasst werden muss.
