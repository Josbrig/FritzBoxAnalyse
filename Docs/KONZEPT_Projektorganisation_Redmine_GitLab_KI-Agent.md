# Konzept: Projektorganisation mit Redmine + GitLab durch einen KI-Agenten

**Status:** ENTWURF — wird am Projekt FritzBoxAnalyse erprobt; nach Bewährung
Übernahme ins DokuWiki (`claude:` bzw. `admin:gitserver:redmine:`).
**Datum:** 2026-07-18
**Erprobungsumgebung:** Redmine-Projekt `fritzboxanalyse` (ID 2) +
GitLab-Projekt `tools/fritzboxanalyse` (ID 123) auf gitserver.
**Zielgruppe:** KI-Agenten ab Claude Sonnet 5 (bzw. jeweilige
Default-Modellversion von Claude Code) sowie Jörg als menschliche
Kontrollinstanz.

Dieses Konzept baut auf dem GitServer-Redmine-Konzept
(`admin:gitserver:redmine:konzept`, Abschnitte 5–6a) auf und konkretisiert
es aus der **Perspektive des arbeitenden Agenten auf dem Entwicklungsrechner**:
Was steht real zur Verfügung, was darf der Agent, wie organisiert er damit
ein Projekt.

---

## 1. Verifizierte Bestandsaufnahme (Stand 2026-07-18)

Alle Angaben in diesem Abschnitt sind **am realen System getestet** (nicht
aus Doku übernommen). Testidentität: `nutzer-agent` (Redmine-User 6, Rolle
„KI-Agent"; GitLab-User 9, Maintainer via Gruppen `tools` und `bare-metal`).

### 1.1 Redmine — verfügbare Bausteine

**Aktivierte Module im Projekt:** issue_tracking, time_tracking, news,
documents, files, wiki, repository, boards, calendar, gantt.

**Tracker (instanzweit):** Fehler (1), Feature (2), Unterstützung (3).

**Status:** Neu (1), In Bearbeitung (2), Gelöst (3), Feedback (4),
Erledigt (5, geschlossen), Abgewiesen (6, geschlossen), Rückfrage (7).

**Prioritäten:** Niedrig, Normal (Default), Hoch, Dringend, Sofort.

**Zeiterfassungs-Aktivitäten:** Design, Entwicklung.

### 1.2 Redmine — Rechtematrix der Rolle „KI-Agent" (getestet)

| Aktion | Ergebnis | Bedeutung für den Workflow |
|---|---|---|
| Projekt/Tickets lesen | ✓ 200 | Agent sieht alles Nötige |
| Ticket anlegen | ✓ 201 | Agent kann Aufgaben/Funde erfassen |
| Ticket bearbeiten (Status, Notizen, Felder) | ✓ 204 | Agent führt Tickets durch den Workflow |
| Ticket löschen | ✗ 403 | bewusst gesperrt — Fehler bleiben nachvollziehbar |
| Unteraufgabe verknüpfen (`parent_issue_id`) | ✗ (wird stillschweigend ignoriert!) | **Achtung:** kein Fehler, Feld wird verworfen — Hierarchie muss Jörg setzen oder per Ticket-Text abgebildet werden |
| Ticket-Beziehungen (relates etc.) | ✗ 403 | Verweise stattdessen als Text/Links in Notizen |
| Wiki lesen | ✓ 200 | |
| Wiki-Seite anlegen/ändern | ✓ 201 | Agent kann Planungs-/Entscheidungsdoku pflegen |
| Wiki-Seite löschen | ✗ 403 | konsistent: Agent löscht nie |
| Versionen (Meilensteine) lesen | ✓ 200 | |
| Version anlegen | ✗ 403 | **Meilensteine legt Jörg an** (Manager-Aktion) |
| Foren (boards) lesen | ✗ 403 | für Agentenbetrieb nicht verfügbar |
| Zeitbuchungen lesen/schreiben | ✗ 403 | Zeiterfassung ist menschliches Terrain |
| Projekt anlegen / Einstellungen / Mitglieder | ✗ 403 | Projekt-Setup ist Jörgs Handlung |

**Wichtige Eigenheit:** Ohne explizite Projektmitgliedschaft kann der Agent
in einem öffentlichen Projekt zwar Tickets *anlegen*, aber nicht *bearbeiten*
(403). Die Mitgliedschaft mit Rolle „KI-Agent" ist also Pflichtbestandteil
des Setups, nicht optional.

### 1.3 GitLab — verfügbare Bausteine

| Feature | Zustand `tools/fritzboxanalyse` | Nutzung |
|---|---|---|
| Issues | **disabled** (bewusst) | Redmine ist alleinige Ticket-Quelle |
| Merge Requests | enabled | zentrales Arbeitsartefakt des Agenten |
| Redmine-Integration | **aktiv**, verlinkt auf Redmine-Projekt | Sidebar-Link, `refs #id` |
| Wiki | enabled | technisches/Agenten-Handbuch (git-basiert) |
| CI/Builds | enabled, **aber keine Runner registriert** | Pipelines derzeit nicht nutzbar — Tests laufen lokal beim Agenten |
| Releases/Packages/Registry | enabled | für spätere Meilensteine (z. B. EXE-Releases) |
| Snippets | enabled | untergeordnet |

**Rechte des Agenten:** `nutzer-agent` ist **Maintainer auf Gruppenebene**
(`tools`, `bare-metal`). Getestet/belegt: Projekt-Einstellungen ändern
(`issues_access_level`), Integrationen konfigurieren — beides funktionierte.

### 1.4 Abweichung gegenüber dem Pilotprojekt — offener Punkt Branch-Schutz

Beim Pilot `bare-metal/luft-analyse` war der menschliche Kontrollpunkt
**technisch erzwungen**: `main` ist geschützt (push/merge nur Maintainers),
und der Agent war dort *kein* Maintainer.

Aktueller Stand bei `tools/fritzboxanalyse`:

- Das Repo ist **leer** (kein Commit), es existiert **noch kein Branch-Schutz**.
- `nutzer-agent` ist jetzt **Maintainer** — eine „Maintainers only"-Regel würde
  ihn daher **nicht mehr** vom direkten Push auf `main` oder vom
  Selbst-Merge abhalten. Der Kontrollpunkt wäre nur noch Konvention.

**Empfehlung (Entscheidung liegt bei Jörg / Admin-Claude):** Nach dem
Bootstrap-Commit auf `main` einen Branch-Schutz einrichten, der auch
Maintainer bindet — GitLab EE erlaubt nutzerbezogene Regeln:
`allowed_to_push: niemand`, `allowed_to_merge: nur User nutzer`. Damit bleibt
die Maintainer-Rolle des Agenten (nötig für Integrations-Setup) erhalten,
ohne den Kontrollpunkt aufzuweichen. Bis dahin gilt der Kontrollpunkt als
**Konvention** (Abschnitt 4, Regel G3) und der Agent hält sich strikt daran.

---

## 2. Arbeitsteilung: Was liegt wo

| Artefakt | System | Begründung |
|---|---|---|
| Aufgaben, Planung, Status, Entscheidungen | **Redmine-Tickets** | einzige Ticket-Quelle (GitLab-Issues deaktiviert) |
| Planungs-/Entscheidungs-Zusammenfassungen | **Redmine-Wiki** | Agent kann schreiben; überlebt Ticket-Flut |
| Code, Branches, MRs, Reviews, Releases | **GitLab** | führendes Artefakt: Merge Request |
| Technische Doku, Konzepte, Berichte | **Repo `Docs/`** | *lokale Doku geht vor* (Jörgs Regel 2026-07-18) — versioniert, offline lesbar |
| Agenten-Handbuch (Endpunkte, Konventionen) | **GitLab-Wiki** | git-basiert, von jedem Agenten clonbar |
| Systemübergreifendes/Meilenstein-Festschreibung | **DokuWiki wiki.example.invalid** | **nur bei Abschluss großer Meilensteine**, nie laufend |

Rangfolge bei Widersprüchen: Repo-`Docs/` > Redmine > DokuWiki (für
Projektinhalte; für Infrastruktur-/Verhaltensregeln bleibt das DokuWiki
autoritativ).

---

## 3. Setup-Checkliste für ein neues Projekt

Reihenfolge ist verbindlich; **M** = macht Jörg (Mensch), **A** = macht der
Agent per API, nachdem M-Schritte bestätigt sind.

1. **M:** GitLab-Projekt anlegen (Gruppe wählen, privat).
2. **M:** Redmine-Projekt anlegen — Identifier = GitLab-Projektname
   (Konvention, z. B. `fritzboxanalyse` ↔ `tools/fritzboxanalyse`).
   Direkt dabei: **öffentlich-Häkchen entfernen** (Default ist öffentlich!).
3. **M:** Redmine-Mitglieder eintragen: Jörg → Manager (+Entwickler/Reporter),
   `Nutzer (Agent)` → Rolle „KI-Agent". (Ohne diesen Schritt kann der Agent
   Tickets anlegen, aber nicht bearbeiten — halbfertiger Zustand, vermeiden.)
4. **A:** Zugriff verifizieren — beide Systeme, echte API-Antworten prüfen
   (`GET /users/current.json`, `GET /api/v4/user`, Projektzugriff je 200).
5. **A:** GitLab-Redmine-Integration aktivieren
   (`PUT /projects/:id/integrations/redmine` mit `project_url`,
   `issues_url: …/issues/:id`, `new_issue_url`) und GitLab-Issues
   deaktivieren (`issues_access_level: disabled`). Beides per GET
   nachverifizieren.
6. **M:** Bootstrap-Commit auf `main` pushen (Repo-Grundgerüst; Präzedenzfall
   Luftanalyse: erster Commit ist Jörgs Handlung bzw. ausdrücklich
   freigegebene Ausnahme).
7. **M (empfohlen):** Branch-Schutz auf `main` gemäß Abschnitt 1.4.
8. **M:** Meilensteine als Redmine-Versionen anlegen (Agent darf das nicht);
   Vorlage: die Meilenstein-Liste aus dem Projektkonzept (hier:
   `Docs/KONZEPT.md` §8, M1–M5).
9. **A:** Startbestand an Tickets anlegen: pro Meilenstein-1-Arbeitspaket ein
   Ticket (atomar, mit Akzeptanzkriterien), zugeordnet zur Version.

---

## 4. Arbeits-Workflow des Agenten

### Statusmodell (Abbildung auf vorhandene Redmine-Status)

```
Neu ──> In Bearbeitung ──> Gelöst ──> Erledigt
 │            │            (=„Review":         (nur nach Merge
 │            │             MR erstellt,        durch Jörg)
 │            └─> Rückfrage  wartet auf Jörg)
 │                (Blocker/Entscheidung nötig — Agent wartet)
 └─> Abgewiesen (verworfen, mit Begründung)
```

### Regeln (G = verbindliche Grundregel)

- **G1 — Ticket zuerst:** Keine Implementierungsarbeit ohne Ticket. Plan als
  erste Notiz ins Ticket, dann Status „In Bearbeitung".
- **G2 — Branch pro Ticket:** `feature/<ticket-nr>-<kurzname>` bzw.
  `fix/<ticket-nr>-<kurzname>`. Commits atomar, Messages enthalten
  `refs #<ticket-nr>` (die Redmine-Integration macht daraus Links).
  Branch-Wechsel im lokalen Repo nur nach Jörgs Zustimmung (bestehende Regel).
- **G3 — Kein Merge, kein `main`-Push durch den Agenten.** MR erstellen,
  MR-URL als Ticket-Notiz eintragen, Status „Gelöst" setzen, warten.
  Merge ist Jörgs Handlung. (Solange der Branch-Schutz aus 1.4 fehlt, ist
  das Konvention — umso strikter einhalten.)
- **G4 — Erledigt nur nach Merge:** Erst wenn der MR gemerged ist, setzt der
  Agent „Erledigt" und dokumentiert das Ergebnis (was, wie verifiziert) als
  Abschlussnotiz im Ticket.
- **G5 — Rückfrage statt Raten:** Unklare Anforderung, Konflikt, Blocker →
  Status „Rückfrage" + präzise Frage als Notiz. Keine vorauseilende Aktion.
- **G6 — Verifikation vor Meldung:** Jede Statusmeldung im Ticket beruht auf
  geprüfter Systemrealität (Tests lokal ausgeführt, API-Antworten gelesen),
  nie auf Annahmen. Keine CI vorhanden — Testnachweis ist Agentenpflicht und
  gehört in die MR-Beschreibung.
- **G7 — Hierarchie-Ersatz:** Da der Agent weder Unteraufgaben noch
  Ticket-Beziehungen setzen kann (1.2), werden Zusammenhänge so abgebildet:
  Verweis `#<nr>` im Beschreibungstext/Notizen; größere Struktur (Epics,
  Abhängigkeiten) legt Jörg an oder sie entfällt bewusst.
- **G8 — Wiki-Pflege:** Getroffene Entscheidungen, die über ein Einzelticket
  hinausreichen, fasst der Agent auf einer Redmine-Wiki-Seite zusammen
  (z. B. „Entscheidungen", „Meilenstein-Log") — Textile-Syntax, nicht
  Markdown.

### Sitzungsbeginn (jede neue Agent-Session)

1. Offene Tickets abfragen: `GET /issues.json?project_id=<id>&status_id=open&sort=priority:desc`
2. Tickets mit Status „Feedback" zuerst (Jörg hat geantwortet),
   dann „In Bearbeitung" (eigene angefangene Arbeit), dann „Neu" nach Priorität.
3. Vor Arbeitsbeginn lokalen Repo-Zustand prüfen (`git status`, Branch).

---

## 5. Technische Referenz (Kurzform für Agenten)

```
Redmine:  https://gitserver.example.invalid:3443   Auth: Header X-Redmine-API-Key
          Key: Windows-User-Envvar REDMINE_TOKEN (gehört nutzer-agent)
GitLab:   https://gitserver.example.invalid        Auth: Header PRIVATE-TOKEN
          Token: Windows-User-Envvar GITLAB_TOKEN (gehört nutzer-agent, Scope api)
```

- Envvars von Windows frisch lesen (laufende Shells erben Änderungen nicht):
  `powershell.exe -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('REDMINE_TOKEN','User')"`
- Windows-curl (Schannel): `--ssl-no-revoke` nötig (interne CA ohne
  CRL-Endpunkt, Fehler `CRYPT_E_NO_REVOCATION_CHECK`).
- Nie `-sf` für Statuschecks (verschluckt 401/403) — immer
  `-w "%{http_code}"` und Antwort inhaltlich prüfen.
- Schreiboperationen immer per anschließendem GET verifizieren, nicht nur
  am HTTP-Code der Schreibantwort festmachen.
- Token-Werte niemals ausgeben, loggen oder in Dateien/Berichte übernehmen —
  auch nicht gekürzt.

---

## 6. Offene Punkte der Erprobung

| # | Punkt | Wer entscheidet |
|---|---|---|
| 1 | Branch-Schutz `main` mit nutzerbezogener Merge-Regel (1.4) | Jörg / Admin-Claude |
| 2 | Bootstrap-Commit für dieses Repo (Repo ist leer) | Jörg (bzw. freigegebene Ausnahme) |
| 3 | Meilensteine M1–M5 aus `KONZEPT.md` §8 als Redmine-Versionen anlegen | Jörg (Agent darf nicht) |
| 4 | Braucht der Agent dauerhaft Maintainer, oder reicht Developer + einmaliges Setup durch Admin? | Jörg / Admin-Claude |
| 5 | GitLab-Wiki-Agentenhandbuch: hier pflegen oder zentral einmal für alle Projekte? | Jörg |
| 6 | Nach Bewährung: Konzept ins DokuWiki übertragen (welcher Namespace) | Jörg |

---

*Erstellt 2026-07-18 durch Claude Code (ENTWICKLUNGSRECHNER) auf Basis am selben Tag
durchgeführter Rechte- und Funktionstests an Redmine 6.x und GitLab 18.8.4-EE
auf gitserver. Vorlage: Pilotprojekt `luft-analyse` /
`admin:gitserver:redmine:konzept`.*
