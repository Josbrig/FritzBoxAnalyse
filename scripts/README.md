# Redmine/GitLab-Agentenworkflow-Skripte

PowerShell-Skripte fuer den Redmine/GitLab-Workflow dieses Projekts
(siehe `projekt_redmine_gitlab_setup.md`-Memory und CLAUDE.md). Werden
vom Agenten beim Abarbeiten von Redmine-Tickets verwendet: Branch
anlegen -> `redmine/start_ticket.ps1` -> implementieren -> testen ->
committen -> pushen -> `gitlab/mr_and_merge.ps1` -> `redmine/close_ticket.ps1`.

## Voraussetzungen

Beide Token als **User-Umgebungsvariablen** (nie im Klartext im
Skripttext oder in Aufrufparametern):

- `REDMINE_TOKEN` -- Redmine-API-Key (`https://gitserver.example.invalid:3443`)
- `GITLAB_TOKEN` -- GitLab Personal Access Token, Scope `api` +
  `write_repository` (`https://gitserver.example.invalid`)

## `scripts/redmine/`

| Skript | Zweck |
|---|---|
| `get_ticket.ps1 -id <N>` | Vollstaendige Ticket-Details als JSON |
| `list_open_tickets.ps1` | Alle offenen Tickets auflisten |
| `list_all_tickets.ps1` | Alle Tickets auflisten (auch geschlossene) |
| `create_ticket.ps1` | Neues Ticket anlegen |
| `start_ticket.ps1 -id <N> -branch <name>` | Status auf "In Bearbeitung", Notiz mit Branch-Namen |
| `close_ticket.ps1 -id <N> -note <text>` | Status auf "Erledigt", Abschlussnotiz |
| `list_versions.ps1` | Meilensteine mit Ticket-Belegung (gesamt/offen) auflisten |
| `create_version.ps1 -name <n> [-description <d>]` | Neuen Meilenstein anlegen |
| `set_version.ps1 -ids "<N,N,...>" -versionId <V>` | Tickets einem Meilenstein zuordnen (mit GET-Nachpruefung) |

**Verifikationspflicht:** Redmine verwirft unzulaessige Feldaenderungen
still mit HTTP 204 ohne Fehlermeldung. `set_version.ps1` prueft deshalb
nach jedem Schreibzugriff per GET nach und meldet stille Verwerfungen als
Fehler -- dasselbe Muster gilt fuer jede eigene Redmine-Automatisierung.

**Aufrufhinweis:** Beim Start ueber `pwsh -File` kommen alle Argumente als
Zeichenketten an; Listenparameter deshalb quoten
(`-ids "96,97,98"`).

## `scripts/gitlab/`

| Skript | Zweck |
|---|---|
| `mr_and_merge.ps1 -branch <name> -title <t> -desc <d> -ticketId <N>` | MR erstellen und mergen (mit Retry) |

Die GitLab-Projekt-ID wird dynamisch per Projektpfad aufgeloest
(Standard: `tools/fritzboxanalyse`, ueberschreibbar via `-projectPath`)
-- keine hartcodierte ID, die bei einem Projekt-Umzug brechen wuerde.
