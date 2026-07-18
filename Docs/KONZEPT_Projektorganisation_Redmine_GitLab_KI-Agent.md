# Konzept: Autonome Projektbearbeitung mit Redmine + GitLab durch einen KI-Agenten

**Status:** ENTWURF v2.1 — wird am Projekt FritzBoxAnalyse erprobt; nach
Bewährung Übernahme ins DokuWiki.
**Datum:** 2026-07-18 (v2: Autonomie-Leitprinzip; v2.1: Vollrechte für die
Agentenrolle umgesetzt, Rollenwechsel-Selbstreview ergänzt — gleicher Tag)
**Erprobungsumgebung:** Redmine-Projekt `fritzboxanalyse` (ID 2) +
GitLab-Projekt `tools/fritzboxanalyse` (ID 123) auf gitserver.
**Zielgruppe:** KI-Agenten ab Claude Sonnet 5 (bzw. jeweilige
Default-Modellversion von Claude Code) sowie Jörg als Auftraggeber und
Aufsicht.

---

## 0. Leitprinzip (Vorgabe Jörg, 2026-07-18)

> Die Regeln und Konzepte zur Projektbearbeitung sind so zu gestalten, dass
> der Agent das gesamte Projekt letztendlich **auch alleine, ohne
> menschliches Zutun, erledigen kann.**

Konsequenz: Der Mensch ist **Auftraggeber und Aufsicht, nicht Prozess-Gate.**
Kontrolle entsteht durch Nachvollziehbarkeit (jede Aktion im Ticket-Journal /
GitLab-Audit einem Agenten zuordenbar) und Eingriffsrecht (Notausschalter:
Konto sperren, Token widerrufen, Ticket entziehen) — nicht durch
Freigabe-Wartepunkte im Arbeitsfluss.

Dabei werden zwei Arten von „menschlichem Zutun" strikt unterschieden:

| Art | Beispiel | Behandlung |
|---|---|---|
| **Prozess-Gate** (Freigabe, Review-Pflicht, Merge durch Menschen) | „Jörg merged den MR" | **Wird eliminiert** — der Agent verifiziert selbst und merged selbst (Abschnitt 4) |
| **Physischer Arbeitsschritt** (reale Welt, Hardware, Standortwechsel) | Feldtest in Eckernförde, Test auf fremder Hardware, Screenshots einer echten FritzBox-Oberfläche | **Bleibt Mensch-Ticket** — wird als eigenes Ticket an Jörg zugewiesen; der Agent arbeitet parallel an allem anderen weiter und blockiert nicht |

Einmalige **Struktur-Schritte beim Projekt-Setup** (Konten, Tokens,
Projektanlage) sind derzeit ebenfalls menschlich (Rechte der Agentenrolle,
siehe 1.2); Abschnitt 6 benennt, welche Rechteänderungen ein
Null-Zutun-Setup ermöglichen würden. Für die *Bearbeitung* eines einmal
aufgesetzten Projekts gilt: **kein einziger Wartepunkt auf einen Menschen**,
außer es handelt sich um physische Arbeitsschritte oder um Entscheidungen,
die per Definition dem Auftraggeber gehören (Ziel-/Scope-Änderungen, Geld,
externe Systeme Dritter, Sicherheits-Grundsatzfragen).

---

## 1. Verifizierte Bestandsaufnahme (Stand 2026-07-18)

Alle Angaben getestet am realen System. Testidentität: `nutzer-agent`
(Redmine-User 6, Rolle „KI-Agent"; GitLab-User 9, Maintainer via Gruppen
`tools` und `bare-metal`).

### 1.1 Redmine — verfügbare Bausteine

**Aktivierte Module:** issue_tracking, time_tracking, news, documents,
files, wiki, repository, boards, calendar, gantt.
**Tracker:** Fehler (1), Feature (2), Unterstützung (3).
**Status:** Neu (1), In Bearbeitung (2), Gelöst (3), Feedback (4),
Erledigt (5, geschlossen), Abgewiesen (6, geschlossen), Rückfrage (7).
**Prioritäten:** Niedrig, Normal (Default), Hoch, Dringend, Sofort.

### 1.2 Redmine — Rechtematrix der Rolle „KI-Agent" (getestet)

| Aktion | Ergebnis | Autonomie-Bewertung |
|---|---|---|
| Tickets lesen/anlegen/bearbeiten/Status | ✓ | voller Ticketfluss; **seit v2.1 inkl. aller Statusübergänge** (Vollmatrix; Restlücke: Rückfrage→Erledigt/Abgewiesen fehlt — Umweg über Gelöst/Feedback existiert) |
| Ticket löschen | ✗ 403 | **bewusst so belassen** (Entscheidung 2026-07-18) — Journal-Historie ist die Kontrollgrundlage; „Abgewiesen" ersetzt Löschen |
| Unteraufgaben | ✓ seit 2026-07-18 | Vollautonomie-Erweiterung (Admin-Claude auf Jörgs Anweisung) |
| Ticket-Beziehungen (precedes/blocks) | ✓ seit 2026-07-18 | Gantt-Abhängigkeitsgraph aktiv gepflegt (4.1/G7) |
| Wiki lesen/schreiben | ✓ | Entscheidungs-Doku autonom pflegbar |
| Wiki löschen | ✗ 403 | unkritisch |
| Versionen (Meilensteine) anlegen/pflegen | ✓ seit 2026-07-18 | Agent legt Meilensteine selbst an (M1–M5 vorhanden) |
| Foren, Zeitbuchung | ✗ 403 | für Agentenbetrieb nicht vorgesehen, unkritisch |
| Projekt anlegen/konfigurieren/Mitglieder | ✗ 403 | Setup bleibt strukturell menschlich (oder Admin-Agent) |

**Falle:** Ohne Projektmitgliedschaft kann der Agent in einem öffentlichen
Projekt Tickets anlegen, aber nicht bearbeiten. Mitgliedschaft „KI-Agent"
ist Pflichtbestandteil des Setups.

### 1.3 GitLab — verfügbare Bausteine

| Feature | Zustand | Nutzung |
|---|---|---|
| Issues | disabled (bewusst) | Redmine ist alleinige Ticket-Quelle |
| Merge Requests | enabled | Arbeits- und Dokumentationsartefakt |
| Redmine-Integration | aktiv | `refs #id` in Commits wird verlinkt |
| Wiki | enabled | Agenten-Handbuch, technische Doku |
| CI/Builds | enabled, **keine Runner** | Pipelines nicht nutzbar — **Selbstverifikation lokal ist Pflicht** (G6) |
| Releases/Packages | enabled | für EXE-Releases (Meilenstein 4) |

**Branch-Schutz `main` (seit Bootstrap-Push automatisch):** push:
Maintainers, merge: Maintainers. Da `nutzer-agent` Maintainer ist, kann der
Agent technisch auf `main` pushen und MRs mergen. **Für das Autonomie-Ziel
ist genau dieser Zustand richtig** — er wird beibehalten (bewusste
Abkehr von der Pilot-Konfiguration `luft-analyse`, wo der Agent technisch
vom Merge ausgeschlossen war). Direkte `main`-Pushes bleiben trotzdem per
Regel verboten (G3) — nicht als menschliches Gate, sondern wegen
Nachvollziehbarkeit: jede Änderung läuft über einen MR.

---

## 2. Arbeitsteilung: Was liegt wo

| Artefakt | System |
|---|---|
| Aufgaben, Planung, Status, Entscheidungen | Redmine-Tickets |
| Entscheidungs-/Meilenstein-Zusammenfassungen | Redmine-Wiki |
| Code, Branches, MRs, Releases | GitLab |
| Technische Doku, Konzepte, Berichte | Repo `Docs/` (lokale Doku geht vor — Jörgs Regel 2026-07-18) |
| Agenten-Handbuch | GitLab-Wiki |
| Meilenstein-Festschreibung systemübergreifend | DokuWiki wiki.example.invalid — **nur bei Abschluss großer Meilensteine** |

Rangfolge bei Widersprüchen zu Projektinhalten: Repo-`Docs/` > Redmine >
DokuWiki. (Für Infrastruktur-/Verhaltensregeln bleibt das DokuWiki
autoritativ.)

---

## 3. Betriebsmodell: Der Agent führt sich selbst über Redmine

Redmine ist der **Auftragsspeicher und das Gedächtnis über Sessions hinweg**.
Der Dauerauftrag an den Agenten lautet sinngemäß „arbeite am Projekt weiter" —
alles Weitere holt sich der Agent selbst:

1. **Session-Start:** Offene Tickets abfragen
   (`GET /issues.json?project_id=<id>&status_id=open&sort=priority:desc`).
2. **Priorisierung:** (a) „Feedback" (Antwort des Auftraggebers liegt vor) →
   (b) „In Bearbeitung" (eigene angefangene Arbeit) → (c) „Neu" nach
   Priorität → (d) wenn nichts offen: nächsten Meilenstein in Tickets
   herunterbrechen (Selbstplanung, siehe 4.1).
3. **Lokalen Zustand prüfen:** `git status`, aktueller Branch, ggf.
   liegengebliebene Arbeit aus voriger Session erkennen und im zugehörigen
   Ticket nachdokumentieren, bevor Neues begonnen wird.
4. **Arbeiten** nach dem Workflow in Abschnitt 4.
5. **Session-Ende:** Kein Ticket in undokumentiertem Zwischenzustand
   hinterlassen — Stand als Notiz ins Ticket (was fertig, was offen, was
   der nächste Schritt ist). Die nächste Session (auch eine andere
   Agenteninstanz) muss allein aus Redmine + Repo weiterarbeiten können.

„Rückfrage"-Tickets blockieren nur sich selbst, nie das Projekt: der Agent
stellt die Frage präzise ins Ticket, weist es Jörg zu und arbeitet am
nächsten Ticket weiter.

---

## 4. Arbeits-Workflow

### 4.1 Selbstplanung

Der Agent zerlegt Meilensteine (aus dem Projektkonzept, hier
`Docs/KONZEPT.md` §8) eigenständig in atomare Tickets. Jedes Ticket enthält:

- **Ziel** (ein Satz, Prüfformel wie bei Commits: „Wenn erledigt, dann ___")
- **Akzeptanzkriterien** (prüfbar formuliert — der Agent testet später
  exakt dagegen)
- **Tracker** passend (Fehler/Feature/Unterstützung), **Version**
  (Meilenstein) sofern vorhanden, Priorität.
- **Abhängigkeiten als Redmine-Beziehungen** (Vorgabe Jörg 2026-07-18):
  Jedes Ticket erhält seine Abhängigkeiten explizit als Beziehung —
  `folgt auf`/`geht voraus` (precedes) für Reihenfolgen, `blockiert`
  (blocks) für harte Voraussetzungen (z. B. `[MENSCH]`-Zuarbeit). Dadurch
  zeigt das **Gantt-Diagramm** den Abhängigkeitsgraphen, und es ist auf
  einen Blick erkennbar, welche Tickets **parallel oder alternativ**
  bearbeitet werden können. Der Agent plant Meilensteine als Graph, nicht
  als Liste. *(Rollenrecht seit 2026-07-18 aktiv; der frühere Text-Behelf
  „Abhaengig von: #nr" ist nur noch Fallback für fremde Instanzen ohne
  dieses Recht.)*
- Bei physischen Arbeitsschritten: Zuweisung an Jörg + Kennzeichnung
  `[MENSCH]` im Titel; benötigte Vorleistungen des Agenten (z. B. „Tool als
  EXE bereitstellen") als eigene Agent-Tickets davor.

### 4.2 Statusmodell

```
Neu ─> In Bearbeitung ─> Gelöst ─────────> Erledigt
 │           │           (MR erstellt,      (nach Merge + bestandener
 │           │            Selbstprüfung      Endverifikation — durch
 │           │            läuft)             den Agenten selbst)
 │           └─> Rückfrage (nur echte Auftraggeber-Entscheidungen;
 │                blockiert nur dieses Ticket)
 └─> Abgewiesen (verworfen, mit Begründung — ersetzt Löschen)
```

„Feedback" ist der Rückkanal des Auftraggebers: Jörg kann jederzeit ein
Ticket auf „Feedback" setzen und kommentieren (Kurskorrektur, Einspruch,
neue Info) — solche Tickets haben in der nächsten Session Vorrang.

### 4.3 Verbindliche Grundregeln (G)

- **G1 — Ticket zuerst:** Keine Implementierung ohne Ticket. Plan als erste
  Notiz ins Ticket, Status „In Bearbeitung".
- **G2 — Branch pro Ticket:** `feature/<nr>-<kurzname>` bzw.
  `fix/<nr>-<kurzname>`. Atomare Commits, Message mit `refs #<nr>`.
- **G3 — Kein direkter `main`-Push.** Jede Änderung läuft über einen MR —
  wegen Nachvollziehbarkeit und Audit, nicht als Freigabe-Gate. (Einzige
  historische Ausnahme: der Bootstrap-Commit, explizit von Jörg angewiesen.)
- **G4 — Selbst-Merge nur nach bestandener Selbstverifikation:** Der Agent
  merged seinen MR selbst, **nachdem** (a) alle Akzeptanzkriterien des
  Tickets gegen das reale System geprüft wurden, (b) die Testnachweise in
  der MR-Beschreibung dokumentiert sind (Befehle + tatsächliche Ausgaben,
  nicht Behauptungen), (c) der Stand der 5 obersten Gebote genügt
  (insbesondere: Befund von Hypothese getrennt, nichts geschönt). Nach dem
  Merge: MR-URL + Ergebnis als Abschlussnotiz ins Ticket, Status „Erledigt".
- **G5 — Rückfrage nur für Auftraggeber-Entscheidungen:** Scope-/Ziel-
  Änderungen, Geld, Zugriffe auf externe Systeme Dritter,
  Sicherheits-Grundsatzfragen, physische Schritte. Alles andere entscheidet
  der Agent selbst und dokumentiert die Entscheidung (im Ticket; bei
  Tragweite über das Einzelticket hinaus zusätzlich im Redmine-Wiki).
- **G6 — Verifikation ist nicht delegierbar:** Es gibt keine CI — jeder
  Testlauf ist lokal auszuführen und mit echter Ausgabe zu belegen. Ohne
  ausgeführten Nachweis kein Merge, kein „Erledigt". Bei Software mit
  Systemkontakt (hier: TR-064 gegen echte FritzBox) zählt nur der Test gegen
  das reale System als Endverifikation; reine Unit-Tests genügen für
  Zwischenschritte.
- **G7 — Abhängigkeiten pflegen:** Ticket-Abhängigkeiten sind Pflichtangabe
  und werden als Redmine-Beziehungen gesetzt (Gantt-sichtbar, siehe 4.1).
  Zusätzliche fachliche Querverweise über `#<nr>` im Text.
- **G8 — Wiki-Pflege:** Ticketübergreifende Entscheidungen fasst der Agent
  im Redmine-Wiki zusammen (Textile-Syntax); je Meilenstein ein
  Abschluss-Eintrag („Meilenstein-Log").
- **G9 — Ehrliches Scheitern:** Kommt der Agent nicht weiter (Kriterien
  unerfüllbar, Widerspruch im Konzept), wird das Ticket **nicht** leise
  umgedeutet — Befund dokumentieren, Ticket auf „Rückfrage" (wenn
  Auftraggeber-Entscheidung nötig) oder Konzept-Korrektur als eigenes
  Ticket vorschlagen.
- **G10 — Rollenwechsel-Selbstreview (Vorgabe Jörg 2026-07-18):** Da der
  Agent selbst merged, ersetzt er den fehlenden menschlichen Reviewer durch
  einen **bewussten Perspektivwechsel**: Vor jedem Selbst-Merge begutachtet
  er den fertigen MR-Diff noch einmal ausdrücklich **aus Reviewer-Sicht** —
  nicht als Autor („was wollte ich bauen"), sondern als kritischer Prüfer
  („was ist hier falsch, unvollständig, gegen die Akzeptanzkriterien oder
  das Regelwerk?"). Das Ergebnis (Befunde oder ausdrücklich „keine
  Befunde") wird in der MR-Beschreibung bzw. als MR-Kommentar festgehalten;
  Mängel werden vor dem Merge behoben. Bei besonders kritischen Änderungen
  (Messlogik, Sicherheit, Datenbank-Schema) darf der Agent zusätzlich eine
  getrennte Agenteninstanz/zweite Rollenidentität für das Review
  heranziehen, sobald eine solche eingerichtet ist.

### 4.4 Aufsicht und Eingriff (ersetzt die Freigabe-Gates)

- **Volle Sicht:** Jörg sieht jederzeit unter `https://gitserver.example.invalid:3443`
  Dashboard/Aktivität/Journale; jeder Merge ist im GitLab-Audit `nutzer-agent`
  zuordenbar.
- **Kurskorrektur:** Ticket auf „Feedback" setzen + Kommentar → hat in der
  nächsten Agent-Session Vorrang. Nachträglicher Einspruch gegen einen
  Merge → Revert-Ticket, Agent führt den Revert als normalen MR aus.
- **Notausschalter:** Redmine-Konto deaktivieren und/oder GitLab-Token
  widerrufen beendet jede Agentenaktivität sofort und vollständig.

---

## 5. Setup-Checkliste für ein neues Projekt

**M** = einmalig menschlich (strukturell), **A** = Agent per API.

1. **M:** GitLab-Projekt anlegen (Gruppe, privat).
2. **M:** Redmine-Projekt anlegen — Identifier = GitLab-Projektname;
   „Öffentlich"-Häkchen entfernen (Default ist öffentlich!).
3. **M:** Mitglieder: Jörg → Manager, `Nutzer (Agent)` → „KI-Agent".
4. **A:** Meilensteine als Redmine-Versionen anlegen (Rollenrecht seit
   2026-07-18) — Vorlage: Meilensteinliste des Projektkonzepts.
5. **A:** Zugänge verifizieren (beide Systeme, echte API-Antworten, je 200).
6. **A:** Redmine-Integration in GitLab aktivieren + GitLab-Issues
   deaktivieren; per GET nachverifizieren.
7. **M oder A (nach expliziter Freigabe):** Bootstrap-Commit auf `main`
   (Repo-Grundgerüst gemäß Projektkonzept). Der automatische
   Standard-Branch-Schutz (Maintainers) wird beibehalten.
8. **A:** Meilenstein 1 in Tickets herunterbrechen (4.1) und mit der Arbeit
   beginnen. Ab hier: kein menschliches Zutun mehr erforderlich, außer
   `[MENSCH]`-Tickets und „Rückfrage"-Fällen.

---

## 6. Verbleibende Autonomie-Lücken (Entscheidungen für Jörg/Admin-Claude)

**Gelöst am 2026-07-18** (Jörgs Entscheidung „Agent darf und soll alles",
umgesetzt durch Admin-Claude auf gitserver, von hier verifiziert):
Versionen verwalten ✓, Beziehungen verwalten ✓, Unteraufgaben ✓, volle
Workflow-Matrix ✓ (Restlücke: Rückfrage→Erledigt/Abgewiesen fehlt, Umweg
über Gelöst/Feedback vorhanden — kosmetisch). Lösch-Rechte bewusst
weiterhin ausgeschlossen (Journal-Historie = Kontrollgrundlage).

| # | Lücke | Wirkung | Lösungsoption |
|---|---|---|---|
| 2 | Projekt-/Mitglieder-Anlage 403 | Neues Projekt braucht menschliches Setup (Schritte 1–3) | akzeptieren (Struktur-Schritt) oder separater Admin-Agent auf gitserver übernimmt Projektanlage auf Zuruf |
| 3 | Keine CI-Runner | keine automatische Testpflicht als technisches Netz — Selbstverifikation ist reine Agentendisziplin (G6) | mittelfristig GitLab-Runner (z. B. auf einem Dev-Rechner) — separates Infrastruktur-Thema, nicht Teil dieses Konzepts |
| 4 | E-Mail-Benachrichtigungen ohne Wirkung (Postfix ohne Relayhost, bekanntes offenes Thema) | Jörg sieht Ticketänderungen nur aktiv im Dashboard, nicht passiv per Mail | Relay-Entscheidung (bestehender offener Punkt aus dem Backup-Projekt) |

**Bewusst NICHT als Lücke gewertet:** der Maintainer-Status des Agenten
inkl. Merge-Recht — der ist für dieses Konzept Voraussetzung und bleibt.

---

## 7. Technische Referenz (Kurzform für Agenten)

```
Redmine:  https://gitserver.example.invalid:3443   Header: X-Redmine-API-Key
          Key: Windows-User-Envvar REDMINE_TOKEN (nutzer-agent)
GitLab:   https://gitserver.example.invalid        Header: PRIVATE-TOKEN
          Token: Windows-User-Envvar GITLAB_TOKEN (nutzer-agent, Scope api)
```

- Envvars frisch von Windows lesen (laufende Shells erben Änderungen nicht):
  `powershell.exe -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('REDMINE_TOKEN','User')"`
- Windows-curl (Schannel): `--ssl-no-revoke` nötig (interne CA ohne CRL).
  `git push` funktioniert dagegen ohne Zusatzoption (Root-CA im
  Windows-Speicher; verifiziert 2026-07-18).
- Nie `curl -sf` für Statusprüfungen (verschluckt 401/403) — immer
  `-w "%{http_code}"` plus inhaltliche Prüfung der Antwort.
- Jede Schreiboperation per anschließendem GET verifizieren.
- Token-Werte niemals ausgeben, loggen oder in Dateien übernehmen — auch
  nicht gekürzt. Alte Quellen (`~/.claude/gitserver_token`,
  wiki.example.invalid-Bot-Token) sind obsolet und werden nicht verwendet.

---

*v1 erstellt 2026-07-18 (mit menschlichem Merge-Gate analog Pilot
`luft-analyse`); v2 am selben Tag nach Jörgs Leitprinzip-Vorgabe
umgearbeitet: Prozess-Gates eliminiert, Selbst-Merge nach Selbstverifikation,
Mensch-Tickets für physische Schritte, Aufsicht statt Freigabe. Grundlage:
am 2026-07-18 durchgeführte Rechte- und Funktionstests an Redmine 6.x und
GitLab 18.8.4-EE auf gitserver.*
