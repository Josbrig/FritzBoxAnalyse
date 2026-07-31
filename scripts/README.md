# Redmine/GitLab-Agentenworkflow-Skripte

PowerShell-Skripte fuer den Redmine/GitLab-Workflow dieses Projekts
(siehe `projekt_redmine_gitlab_setup.md`-Memory und CLAUDE.md). Werden
vom Agenten beim Abarbeiten von Redmine-Tickets verwendet: Branch
anlegen -> `redmine/start_ticket.ps1` -> implementieren -> testen ->
committen -> pushen -> `gitlab/mr_and_merge.ps1` -> `redmine/close_ticket.ps1`.

**Dieses Verzeichnis dokumentiert den Agenten-Arbeitsprozess, es ist kein
allgemein nutzbares Werkzeug.** Wer dieses Repository per `git clone`
oeffnet (z. B. nach einer GitHub-Veroeffentlichung), kann diese Skripte
NICHT ohne Weiteres ausfuehren -- sie setzen eine eigene, erreichbare
Redmine-/GitLab-Instanz mit gueltigen API-Zugangsdaten voraus (siehe
"Voraussetzungen" unten). Die von diesen Skripten erzeugte bzw.
dokumentierte Information (Tickets, Beziehungen, Branches, Merge
Requests) ist stattdessen direkt im Wiki dieses Projekts nachlesbar --
das Wiki bildet den urspruenglichen Redmine-/GitLab-Bestand vollstaendig
ab (siehe Ticket #129-#133 sowie die Wiki-Startseite).

## Voraussetzungen

Beide Token als **User-Umgebungsvariablen** (nie im Klartext im
Skripttext oder in Aufrufparametern):

- `REDMINE_TOKEN` -- Redmine-API-Key
- `GITLAB_TOKEN` -- GitLab Personal Access Token, Scope `api` +
  `write_repository`

Optional die Basis-URLs der eigenen Instanzen (Code-Default ist ein
generischer Platzhalter, da die Original-Arbeitsumgebung dieses Projekts
-- raspiforge -- privat/nicht oeffentlich erreichbar ist):

- `REDMINE_BASE_URL` -- z. B. `https://meine-redmine-instanz:3443`
- `GITLAB_BASE_URL` -- z. B. `https://meine-gitlab-instanz/api/v4`

## `scripts/redmine/`

| Skript | Zweck |
|---|---|
| `get_ticket.ps1 -id <N>` | Vollstaendige Ticket-Details als JSON |
| `get_ticket.ps1 -id <N> -mitBeziehungen` | Wie oben, zusaetzlich Redmine-Beziehungen (precedes/blocks/relates/...) als Klartextliste |
| `list_open_tickets.ps1` | Alle offenen Tickets auflisten |
| `list_all_tickets.ps1` | Alle Tickets auflisten (auch geschlossene) |
| `create_ticket.ps1` | Neues Ticket anlegen |
| `start_ticket.ps1 -id <N> -branch <name>` | Status auf "In Bearbeitung", Notiz mit Branch-Namen |
| `close_ticket.ps1 -id <N> -note <text>` | Status auf "Erledigt", Abschlussnotiz |
| `add_note.ps1 -id <N> -note <text>` | Notiz hinzufuegen, OHNE Statuswechsel |
| `add_relation.ps1 -id <N> -toId <M> [-relationType <typ>]` | Ticket-Beziehung anlegen (Default `precedes`) |
| `list_versions.ps1` | Meilensteine mit Ticket-Belegung (gesamt/offen) auflisten |
| `create_version.ps1 -name <n> [-description <d>]` | Neuen Meilenstein anlegen |
| `set_version.ps1 -ids "<N,N,...>" -versionId <V>` | Tickets einem Meilenstein zuordnen (mit GET-Nachpruefung) |
| `list_kinder.ps1 -parentId <N>` | Alle Kind-Tickets eines Elterntickets (EPIC) auflisten |
| `get_wiki_index.ps1` | Alle Seiten des Redmine-Wiki-Moduls (separat von Tickets) auflisten |
| `get_wiki_page.ps1 -titel <T>` | Inhalt einer einzelnen Redmine-Wiki-Seite lesen |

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

## `scripts/wiki/`

Generatorskripte fuer die Wiki-Abbildung dieses Projekts (EPIC #127) --
uebertragen den historischen Redmine-/GitLab-Bestand in generierte Wiki-
Seiten. Wiederholt ausfuehrbar (idempotent), keine manuelle
Nachbearbeitung der generierten Seiten vorgesehen.

### GitLab-Fassung (historisch, Phase 1 -- raspiforge-intern)

| Skript | Erzeugt |
|---|---|
| `generiere_wiki.ps1` | `Tickets-Uebersicht` + eine Seite je Ticket |
| `generiere_abhaengigkeitsdiagramm.ps1` | `Abhaengigkeiten` (Mermaid-Graph je EPIC) |
| `generiere_mr_uebersicht.ps1` | `Merge-Requests` |
| `generiere_branch_uebersicht.ps1` | `Branches` |
| `aktualisiere_home.ps1` | Startseite `FritzBoxAnalyse_Home` aus `FritzBoxAnalyse_Home_Inhalt.md` (NICHT automatisch generiert, redaktionell gepflegt) |

### GitHub-Fassung (Ticket #171, seit der Veroeffentlichung aktiv)

Analoge Skripte fuer das GitHub-Wiki (`<owner>/<repo>.wiki.git`), erzeugt
NACH der Code-Veroeffentlichung (kein Umweg ueber einen aktualisierten
GitLab-Wiki-Stand, siehe `Docs/UEBERGABE_Interne-zu-GitHub.md`).
Unterschiede zur GitLab-Fassung: Wiki-Schreibzugriff per Git-Push auf das
`.wiki.git`-Repo statt REST-API (GitHub-Wikis haben keine Schreib-API),
`[[Seite|Text]]`-Wikilinks durch normale Markdown-Links ersetzt,
GitHub-Branches-/Pulls-API statt GitLab-API. Ticket-Titel/Beschreibungen/
Journal-Notizen (Datenquelle bleibt Redmine, siehe unten) werden vor dem
Schreiben zusaetzlich anonymisiert, da Redmine selbst nie durch den
Mirror-Filterlauf bereinigt wurde.

| Skript | Erzeugt | Ziel |
|---|---|---|
| `generiere_wiki-GitHub.ps1` | `Tickets-Uebersicht` + eine Seite je Ticket | reine historische Nachbildung, KEIN aktiver Ticket-Import (Entscheidung Ticket #142); schliesst reine Veroeffentlichungs-Meta-Tickets aus (Ticket #224) |
| `generiere_abhaengigkeitsdiagramm-GitHub.ps1` | `Abhaengigkeiten` | |
| `generiere_mr_uebersicht-GitHub.ps1` | `Merge-Requests` | zeigt sowohl GitHub-native Pull Requests als auch (in eigenem Abschnitt) die historischen GitLab-MRs (Ticket #223) |
| `generiere_branch_uebersicht-GitHub.ps1` | `Branches` | |
| `generiere_redmine_wiki-GitHub.ps1` | `Redmine-Wiki` | bildet die 3 Seiten des separaten Redmine-Wiki-Moduls nach (Rechetest, Wiki, Restplanung) -- eigene, bisher unbeachtete vierte Datenquelle (Ticket #224) |
| `aktualisiere_home-GitHub.ps1` | Startseite `Home` aus `FritzBoxAnalyse_Home_Inhalt.md` | redaktionell gepflegt, fuer GitHub-Kontext ueberarbeitet |

**Neue Aenderungswuensche** ab jetzt laufen ueber GitHub Issues + Pull
Requests (siehe `CONTRIBUTING.md` im Repo-Root), nicht mehr ueber diese
Generatorskripte -- sie dienen nur noch der Pflege der oben genannten
historischen/uebersichtsartigen Seiten.
