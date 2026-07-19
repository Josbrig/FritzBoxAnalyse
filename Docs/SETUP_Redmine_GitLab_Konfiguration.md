# Setup-Anleitung: Redmine + GitLab für das Organisationskonzept

**Zweck:** Alle Konfigurationsschritte in GitLab und Redmine, die nötig
sind, damit ein Projekt nach
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)
funktioniert. Geschrieben für einen **Admin-Claude** (oder einen
menschlichen Admin) auf gitserver, der diese Schritte ausführt — nicht
für den Projekt-Agenten selbst, der die meisten dieser Rechte gerade
*nicht* hat (das ist Absicht, siehe Konzept Abschnitt 1.2/6).

Alle Angaben sind am Projekt `fritzboxanalyse` (Redmine-Projekt-ID 2,
GitLab-Projekt `tools/fritzboxanalyse`, ID 123) real verifiziert (Stand
2026-07-19), nicht aus der Redmine-/GitLab-Dokumentation übernommen ohne
Prüfung.

---

## 1. GitLab-Konfiguration

### 1.1 Projekt und Gruppen-Mitgliedschaft

- Projekt in einer passenden Gruppe anlegen (hier: `tools/`), Sichtbarkeit
  `private`.
- Agenten-Account (`<username>-agent`, hier `nutzer-agent`) braucht
  **Maintainer** (`access_level: 40`) auf dem Projekt — entweder direkt
  oder über Gruppen-Mitgliedschaft. Verifiziert über
  `GET /api/v4/projects/:id/members/all`.

  **Warum Maintainer und nicht Developer:** Der Agent muss selbst mergen
  können (Konzept-Leitprinzip: kein menschliches Merge-Gate). Developer
  reicht dafür nicht — GitLab verlangt für „Merge" mindestens Maintainer,
  sofern nicht separat als Merge-Recht an Developer vergeben (nicht
  Bestandteil dieses Konzepts, würde die Rechtetrennung verkomplizieren).

  **Rechte, die der Admin dafür braucht:** Owner der Gruppe oder Admin der
  GitLab-Instanz, um Mitglieder mit Maintainer-Rolle hinzuzufügen.

### 1.2 Issues deaktivieren

Damit Redmine alleinige Ticket-Quelle ist (keine Fragmentierung):

```
PUT /api/v4/projects/:id
Body: {"issues_access_level": "disabled"}
```

Erfordert Maintainer-Recht auf dem Projekt (reicht dem Admin-Account, der
das Projekt anlegt, ohnehin).

**Verifikation:** `GET /api/v4/projects/:id` → `issues_access_level` muss
`"disabled"` zeigen.

### 1.3 Redmine-Integration aktivieren

```
PUT /api/v4/projects/:id/integrations/redmine
Body: {
  "project_url": "https://gitserver.example.invalid:3443/projects/<redmine-identifier>",
  "issues_url": "https://gitserver.example.invalid:3443/issues/:id",
  "new_issue_url": "https://gitserver.example.invalid:3443/projects/<redmine-identifier>/issues/new"
}
```

Bewirkt: Sidebar-Link zu Redmine im GitLab-Projekt, und — **wichtig, siehe
Abschnitt 3** — dieser Webhook allein reicht **nicht** aus, damit Commits
automatisch als Changesets im Redmine-Ticket erscheinen.

**Verifikation:** `GET /api/v4/projects/:id/integrations/redmine` →
`active: true`, `properties` wie gesetzt.

### 1.4 Branch-Schutz auf `main`

Entsteht bei GitLab 18.x **automatisch** beim ersten Push auf einen neuen
Default-Branch (Instanz-Standardregel): `push: Maintainers`,
`merge: Maintainers`. Keine explizite Admin-Aktion nötig — nur prüfen,
dass sie nicht nachträglich gelockert wurde
(`GET /api/v4/projects/:id/protected_branches`).

**Bewusste Konzept-Entscheidung (nicht ändern ohne Rücksprache mit
Jörg):** Diese Standardregel wird *nicht* verschärft (z. B. „push:
niemand, merge: nur Mensch"), obwohl das technisch möglich wäre — der
Agent soll selbst mergen können. Das `main`-Push-Verbot ist bewusst reine
Konvention (Regel G3 im Organisationskonzept), keine technische Schranke.

### 1.5 GitLab-Token für den Agenten

Personal Access Token für `<username>-agent`, Scope **nur `api`** (kein
`write_repository` nötig — `api`-Scope deckt auch Git-Push über HTTPS mit
Token-Auth ab, verifiziert in dieser Session). Kein Admin-Scope, kein
`sudo`.

**Ablage:** Windows-User-Umgebungsvariable `GITLAB_TOKEN` auf dem
Dev-Rechner des Agenten (nicht in einer Datei, nicht im Repo).

**Rechte, die der Admin dafür braucht:** Zugriff auf den
`<username>-agent`-Account selbst (oder Impersonation-Recht als
Instanz-Admin), um dort unter „Access Tokens" einen neuen Token zu
erzeugen.

---

## 2. Redmine-Konfiguration

### 2.1 Projekt anlegen

- Identifier = GitLab-Projektname (hier `fritzboxanalyse`), damit die
  Namenskonvention aus dem Organisationskonzept (Abschnitt 5) eingehalten
  wird.
- **„Öffentlich"-Häkchen bei Anlage entfernen** — Redmines Default ist
  öffentlich, das wird in der Praxis leicht übersehen (in dieser Session
  passiert, nachträglich korrigiert).
- Aktivierte Module: mindestens `issue_tracking`, `wiki`, `repository`,
  `gantt` (für die Abhängigkeitsvisualisierung aus Konzept 4.1).

**Rechte, die der Admin dafür braucht:** Redmine-Systemadministrator
(Projekte anlegen ist ein Admin-only-Vorgang, kein Projektrecht).

### 2.2 Mitgliedschaften

- Mensch (hier: Jörg) → Rolle **Manager**.
- Agenten-Account (hier: `Nutzer (Agent)`, Redmine-Username `nutzer-agent`) →
  eigene Rolle **„KI-Agent"**.

**Falle (real aufgetreten):** Ohne Mitgliedschaft kann der Agent in einem
öffentlichen Projekt zwar Tickets *anlegen*, aber nicht *bearbeiten*
(403 bei Statusänderung). Mitgliedschaft ist also Pflicht, nicht optional,
selbst wenn das Projekt aus Versehen öffentlich bliebe.

### 2.3 Rollenrechte „KI-Agent" (instanzweit, wirkt auf alle Projekte)

Diese Rolle ist **einmalig pro Redmine-Instanz** einzurichten, nicht pro
Projekt. Verwaltung → Rollen und Berechtigungen → Rolle „KI-Agent"
(anlegen, falls noch nicht vorhanden):

| Recht | Setzen? | Begründung |
|---|---|---|
| Tickets anzeigen/hinzufügen/bearbeiten | Ja | Kernarbeit |
| Status ändern | Ja | Kernarbeit |
| **Tickets löschen** | **Nein** | Bewusst nicht — Journal-Historie ist die Kontrollgrundlage der Aufsicht (Konzept Abschnitt 1.2). „Abgewiesen" ersetzt Löschen. |
| Versionen verwalten | Ja | Agent legt Meilensteine selbst als Versionen an (Konzept 5, Schritt 4) |
| Beziehungen verwalten (Relations) | Ja | Für den Gantt-Abhängigkeitsgraphen (Konzept 4.1/G7) zwingend nötig |
| Unteraufgaben verwalten | Ja | Ergänzend zu Beziehungen |
| Wiki anzeigen/bearbeiten | Ja | Entscheidungs-Log (G8) |
| **Wiki-Seiten löschen** | **Nein** | Analog zu Tickets — keine Löschrechte für den Agenten |
| Projekt-Einstellungen/Mitglieder verwalten | Nein | Bleibt strukturell menschlich (Konzept Abschnitt 6) |
| Zeiterfassung, Foren | Nein | Für den Agentenbetrieb nicht vorgesehen |

**Workflow-Matrix (separat von den Rechten oben!):** Verwaltung → Workflow
→ Rolle „KI-Agent" für **alle** im Projekt genutzten Tracker (hier:
Fehler, Feature, Unterstützung) — **alle** Statusübergänge erlauben,
insbesondere die nach „Gelöst", „Erledigt" und „Abgewiesen". Schnellster
Weg: „Kopieren" von einer bereits vollständigen Rolle (z. B. „Manager")
auf „KI-Agent", für jeden Tracker einzeln.

**Bekannte, tolerierte Restlücke:** Aus Status „Rückfrage" fehlt teils der
direkte Übergang nach „Erledigt"/„Abgewiesen" — ein Umweg über „Gelöst"
oder „Feedback" funktioniert. Kosmetisch, kein Blocker.

**Wichtig — real beobachtete Falle:** Redmine **verwirft nicht erlaubte
Statusänderungen und Beziehungs-Anlagen still** (`PUT`/`POST` liefert
HTTP 204, aber die Änderung wirkt nicht). Kein Fehlercode. Nach jeder
Rechteänderung hier: mit dem Agenten-Account tatsächlich testen (nicht nur
annehmen), z. B. `POST /issues/:id/relations.json` und mit `GET`
nachprüfen, ob sie wirklich existiert.

**Rechte, die der Admin dafür braucht:** Redmine-Systemadministrator
(Rollen/Workflow sind instanzweite Admin-Einstellungen, per Web-UI oder
`RAILS_ENV=production bin/rails runner` in `/opt/redmine`).

### 2.4 Repository-Verknüpfung für automatische Changesets

**Aktuell für `fritzboxanalyse` noch nicht eingerichtet** (Stand
2026-07-19) — wird in Abschnitt 3 separat behandelt, da es eine eigene,
nicht-triviale Konfiguration ist.

### 2.5 API-Key für den Agenten

Jeder Redmine-Benutzer (auch `nutzer-agent`) kann seinen eigenen API-Key
selbst unter „Mein Konto" abrufen (`GET /users/current.json` mit
gültigem Login liefert ihn) — dafür ist **kein Admin-Eingriff** nötig,
sobald der Account existiert.

**Ablage:** Windows-User-Umgebungsvariable `REDMINE_TOKEN`.

---

## 3. Git-Commit-Traceability: Redmine-Changesets (separates Thema)

**Ausgangslage (real geprüft 2026-07-19):** Trotz aktiver
GitLab→Redmine-Integration (Abschnitt 1.3) und `refs #<nr>` in jeder
Commit-Message zeigt `GET /issues/:id.json?include=changesets` ein leeres
Ergebnis. Ursache: Die GitLab-Integration ist ein **Webhook, der Redmine
benachrichtigt** — sie ersetzt nicht Redmines eigenes
**Repository-Feature**, das ein Git-Repository selbst kennen und scannen
muss, um Commits Tickets zuzuordnen.

`GET /projects/fritzboxanalyse/repository.json` → 404: kein Repository
im Redmine-Projekt eingetragen.

### Was zu tun ist (Admin-Schritt, kein REST-API-Endpunkt verfügbar)

1. **Bare-Repo-Pfad auf gitserver ermitteln.** GitLab Omnibus legt Repos
   typischerweise unter einem Pfad wie
   `/var/opt/gitlab/git-data/repositories/<namespace>/<projekt>.git` ab —
   auf gitserver konkret verifizieren (z. B. `gitlab-rails runner` oder
   `find / -name "fritzboxanalyse.git" -type d 2>/dev/null`).
2. **In Redmine registrieren:** Projekt `fritzboxanalyse` → Einstellungen
   → Repositories → Neu → SCM `Git`, Pfad zum Bare-Repo aus Schritt 1.
   Falls die Web-UI das nicht anbietet oder scheitert: per Rails-Runner
   `Repository::Git.create!(project: Project.find_by(identifier:
   "fritzboxanalyse"), url: "<pfad>", is_default: true)`.
3. **Leserecht für den Redmine-Prozess-User** (`redmine`) auf das
   Bare-Repo sicherstellen — **rein additiv**, keine Änderung an
   GitLabs eigenen Dateiberechtigungen (Redmine-Konzept-Leitplanke:
   „bestehendes System in keiner Weise verändern").
4. **Ersten Sync anstoßen** (Redmine scannt neue Commits sonst erst beim
   nächsten automatischen Intervall/Cronjob).

**Rechte, die der Admin dafür braucht:** Redmine-Systemadministrator
(Repository-Registrierung ist Projekteinstellung, aber nur für
Projekt-Admins/Manager sichtbar — „KI-Agent" hat das bewusst nicht, siehe
2.3) **und** Betriebssystemzugriff (`agent@gitserver.example.invalid`, passwordless sudo)
für Pfad-Ermittlung und ggf. Leserechte-Anpassung.

**Nach erfolgreicher Einrichtung:** `GET /issues/:id.json?include=changesets`
sollte die Commits zeigen, deren Message `refs #<nr>` enthält.

### Bis dahin: das aktuell praktizierte Ersatzmuster

Ohne automatische Changesets bleibt die Nachverfolgbarkeit **manuell,
aber vollständig** und hat sich in 18 Tickets/14 MRs bewährt:

- Jeder Commit trägt `refs #<nr>` in der Message (durchsuchbar in
  GitLab).
- Jede Ticket-Abschlussnotiz nennt MR-Nummer, MR-URL und (bei Fixes) den
  Merge-Commit-Hash im Klartext.
- Jeder MR verlinkt in seiner Beschreibung zurück auf das Redmine-Ticket
  (`https://gitserver.example.invalid:3443/issues/<nr>`).

Das ist über die GitLab-/Redmine-Oberfläche manuell nachvollziehbar
(Ticket → Notiz → MR-Link → Commits im MR), erfordert aber einen Klick
mehr als eine native Changeset-Anzeige.

---

## 4. Kurz-Checkliste (Reihenfolge)

1. GitLab: Projekt anlegen, Agenten-Account als Maintainer (1.1)
2. GitLab: Issues deaktivieren (1.2)
3. GitLab: Redmine-Integration aktivieren (1.3)
4. GitLab: Branch-Schutz nach erstem Push prüfen, nicht verschärfen (1.4)
5. GitLab: Token für den Agenten erzeugen, `GITLAB_TOKEN` setzen (1.5)
6. Redmine: Projekt anlegen, „Öffentlich" **entfernen** (2.1)
7. Redmine: Mitglieder setzen (2.2)
8. Redmine: Rolle „KI-Agent" instanzweit prüfen/einrichten — **nur einmal
   pro Instanz nötig**, danach für jedes neue Projekt wiederverwendbar
   (2.3)
9. Redmine: `REDMINE_TOKEN` des Agenten setzen (2.5)
10. Optional, aber empfohlen: Repository-Verknüpfung für Changesets (3)
