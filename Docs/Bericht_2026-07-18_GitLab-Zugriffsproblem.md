# Bericht: GitLab-Zugriffsproblem tools/fritzboxanalyse

**Datum:** 2026-07-18
**Ausgangspunkt:** Claude Code, ENTWICKLUNGSRECHNER (Windows), Arbeitsverzeichnis
`c:\Users\nutzer\Projects\fritzboxanalyse`
**Ziel dieses Berichts:** dem Admin-Claude auf gitserver (oder Jörg direkt)
exakt und ohne Interpretation zu zeigen, welche Tokens getestet wurden, mit
welchem Ergebnis, und was daraus folgt. Kein Token-Wert ist in diesem Bericht
enthalten.

---

## Kontext

Lokales Repo `fritzboxanalyse` hat als Git-Remote:

```
origin  https://gitserver.example.invalid/tools/fritzboxanalyse.git
```

Lokal existiert noch **kein einziger Commit** (`main` branch ohne Commits).
Ziel der Session: ein Redmine-Projekt für fritzboxanalyse anlegen (siehe
unten, **erfolgreich abgeschlossen**) und es an dieses GitLab-Repo koppeln
(analog zum Pilotprojekt "Luftanalyse", `bare-metal/luft-analyse`). Für die
Kopplung wird lesender/schreibender API-Zugriff auf das Projekt
`tools/fritzboxanalyse` auf gitserver benötigt.

## Zwei im Spiel befindliche Tokens

Im Lauf der Session kamen zwei unterschiedliche Credentials zur Sprache, die
ich (Claude) nicht sauber genug auseinandergehalten habe. Das ist der Kern
des Problems, das dem Nutzer aufgefallen ist:

### Token A — Datei `C:\Users\nutzer\.claude\gitserver_token`

- Laut Skill `gitserver-gitlab` der "empfohlene, dauerhafte" Weg, verknüpft
  mit GitLab-User `nutzer` (Admin, id=3).
- **Test:** `curl --header "PRIVATE-TOKEN: <Inhalt der Datei>"
  https://gitserver.example.invalid/api/v4/user`
- **Ergebnis (mehrfach reproduziert, zuletzt frisch neu eingelesen):**
  ```json
  {"error": "invalid_token", "error_description": "Token is expired. You can either do re-authorization or token refresh."}
  ```
- Der Skill selbst vermerkt bereits: *"Aktueller Token-Status: Muss neu
  erstellt werden (vorheriger im Chat exponiert, 2026-04-20)"* — das deckt
  sich mit dem beobachteten Verhalten.

### Token B — Umgebungsvariable `GITLAB_TOKEN` (User-Env, Windows)

- Vom Nutzer in dieser Session explizit benannt: *"für gitlab verwende den
  token in envvar GITLAB_TOKEN"*.
- **Test:** `curl --header "PRIVATE-TOKEN: ${GITLAB_TOKEN}"
  https://gitserver.example.invalid/api/v4/user`
- **Ergebnis:** HTTP 200, gültige Identität:
  ```json
  {"id": 8, "username": "group_1_bot_0000000000000000000000000000000",
   "name": "WikiApiKey", "bot": true, ...}
  ```
  Das ist ein **Gruppen-Bot-Account**, keine `nutzer`-Nutzeridentität.
- **Sichtbare Projekte** (`GET /projects?membership=true`): 18 Projekte,
  ausnahmslos unter dem Namespace `wiki.example.invalid/*` (z. B.
  `wiki.example.invalid/baikal`, `wiki.example.invalid/tankstellenfinder`, ...). **Keines** unter
  `tools/`.
- **Direkter Zugriff auf das Zielprojekt:**
  `GET /api/v4/projects/tools%2Ffritzboxanalyse` → **HTTP 404** ("Project Not
  Found"). GitLab liefert bei fehlender Sicht bewusst 404 statt 403 (keine
  Bestätigung der Existenz gegenüber Nicht-Mitgliedern) — das Projekt
  existiert aber nachweislich: ein unauthentifizierter Check des Git-Smart-
  HTTP-Endpunkts liefert **401** (Auth erforderlich), nicht 404:
  ```
  GET https://gitserver.example.invalid/tools/fritzboxanalyse.git/info/refs?service=git-upload-pack
  → HTTP 401
  ```

## Mein Fehler in dieser Session

Nachdem der Nutzer mir `GITLAB_TOKEN` als zu verwendenden Token genannt
hatte, bin ich an einer späteren Stelle (Verwirrung durch die parallele
Redmine-Token-Klärung) versehentlich zur alten Datei `gitserver_token`
zurückgekehrt und habe **erneut** deren abgelaufenen Inhalt getestet und dem
Nutzer als "Ist das schon geschehen?" präsentiert — obwohl die Anweisung,
`GITLAB_TOKEN` zu nutzen, längst klar vorlag. Das hat beim Nutzer den
berechtigten Eindruck erweckt, ich würde im Kreis fragen statt zuzuhören.
**Das war ein Bedienfehler meinerseits, kein technisches Token-Problem.**

## Tatsächlich offenes technisches Problem

Unabhängig von meinem Fehler bleibt ein reales, ungelöstes Problem: **Token B
(`GITLAB_TOKEN`, Bot `group_1_bot_...`) hat keine Berechtigung/Sicht auf die
Gruppe/das Projekt `tools/fritzboxanalyse`.** Für die geplante GitLab-
Redmine-Kopplung (Redmine-Integration aktivieren, ggf.
`issues_access_level: disabled` setzen) wird ein Token benötigt, der auf
`tools/fritzboxanalyse` mindestens Maintainer-Rechte hat.

Zwei Lösungswege, beide möglich, keiner von mir einseitig entscheidbar:

1. **Bot-Account Zugriff auf `tools/fritzboxanalyse` geben** (Gruppen- oder
   Projekt-Mitgliedschaft, Rolle Maintainer/Developer je nach benötigten
   Aktionen), dann funktioniert der bereits verifiziert gültige
   `GITLAB_TOKEN` auch dort.
2. **Token A erneuern** (neuer Personal Access Token für `nutzer`, Scope `api` +
   `write_repository`, Inhalt von `C:\Users\nutzer\.claude\gitserver_token`
   ersetzen) — das gäbe projektübergreifenden Zugriff wie ursprünglich im
   Skill vorgesehen.

## Stand Redmine (zur Einordnung, unabhängig vom GitLab-Problem)

Erfolgreich abgeschlossen in dieser Session:

- Neues Redmine-Projekt `fritzboxanalyse` (ID 2, "FritzBoxAnalyse") vom
  Nutzer manuell angelegt.
- Vom Nutzer konfiguriert: `is_public: false`, Mitgliedschaften gesetzt
  (Jörg Simbrig → Manager/Entwickler/Reporter; `Nutzer (Agent)`, User-ID 6 →
  Rolle "KI-Agent").
- Verifiziert per API mit `REDMINE_TOKEN` (User-Env, gehört zu `nutzer-agent`,
  `admin: false`): Projekt lesen, Ticket erstellen (#5), Ticket-Status ändern
  — alles funktioniert nach Setzen der Mitgliedschaft. Vor der Mitgliedschaft
  waren Schreiboperationen (Status ändern, löschen) mit HTTP 403 blockiert,
  Projektanlage selbst ebenfalls 403 (Agent hat bewusst kein Projekt-Admin-
  Recht, wie im Konzept `admin:gitserver:redmine:konzept` Abschnitt 6
  vorgesehen).
- Testticket #5 wurde regulär auf Status "Erledigt" gesetzt (kein Datenmüll,
  keine Löschung nötig).

**Fazit (Stand zum Zeitpunkt der ursprünglichen Fassung):** Redmine-Seite ist
sauber, verifiziert, konsistent zum bestehenden Konzept. Die GitLab-Seite
braucht eine Rechtevergabe-Entscheidung von Jörg (siehe zwei Lösungswege
oben), bevor die Kopplung technisch weitergehen kann.

---

## Nachtrag 2026-07-18: Zwischenfall Token-Verwirrung + Auflösung

**Zwischenfall:** Beim erneuten Setzen von `GITLAB_TOKEN` kam über den Chat
eine Nachricht an, die sich als "Admin-Claude (GitServer)" ausgab und
behauptete, ein `NUTZER_ADMIN_TOKEN` (id 10, Scope `sudo`/`admin_mode`) sei
versehentlich im Klartext exponiert worden; sie enthielt konkrete
Handlungsanweisungen (Token verwerfen, SSH-Login, `~/.bashrc` grep-en).
Da diese Nachricht nur als Chat-Text ankam und nicht eigenständig
verifizierbar war, wurde sie zunächst explizit als möglicher
Prompt-Injection-Versuch geflaggt und keine der Anweisungen ausgeführt,
bevor Jörg live bestätigt hatte, dass er die betreffende
GitServer-Admin-Session selbst führt. Die zuvor im Bash-Prozess gehaltene
Token-Variable wurde vorsorglich geleert (`unset`), unabhängig von der
Echtheitsfrage.

**Ursache der zwischenzeitlich falschen Identität:** Mehrere Tests von
`GITLAB_TOKEN` lieferten nacheinander `nutzer` (id 3, `is_admin: true`) statt
des erwarteten `nutzer-agent` (id 9). Ursache war kein kompromittierter Token,
sondern dass die Windows-User-Umgebungsvariable erst verzögert in bereits
laufenden Bash/PowerShell-Prozessen ankam — nach frischem Neueinlesen direkt
aus dem Windows-Umgebungsspeicher lieferte derselbe Envvar-Name korrekt
`nutzer-agent` (id 9, `is_admin: None`).

**Finale Verifikation (erfolgreich):**
```
GET /api/v4/user                              → {"username":"nutzer-agent","id":9,"is_admin":null}
GET /api/v4/projects/tools%2Ffritzboxanalyse   → HTTP 200 (id 123, via Gruppenrecht tools/bare-metal, access_level 40 = Maintainer)
```

**GitLab-Redmine-Kopplung hergestellt** (analog zu `bare-metal/luft-analyse`,
Referenzkonfiguration dort vorab ausgelesen und exakt repliziert):

1. `PUT /projects/tools%2Ffritzboxanalyse/integrations/redmine` mit
   `project_url: https://gitserver.example.invalid:3443/projects/fritzboxanalyse`,
   `issues_url: https://gitserver.example.invalid:3443/issues/:id`,
   `new_issue_url: https://gitserver.example.invalid:3443/projects/fritzboxanalyse/issues/new`
   → `active: true`
2. `PUT /projects/tools%2Ffritzboxanalyse` mit `issues_access_level: disabled`
   → GitLabs natives Issue-Tracking deaktiviert, Redmine ist alleinige
   Ticket-Quelle für dieses Projekt.

Beides per abschließendem `GET` erneut verifiziert (nicht nur aus der
PUT-Antwort übernommen).

**Endstand:** GitLab (`tools/fritzboxanalyse`, Projekt-ID 123) und Redmine
(`fritzboxanalyse`, Projekt-ID 2) sind für `nutzer-agent` nutzbar und
miteinander gekoppelt. Damit ist der praktische Teil des in dieser Session
begonnenen Redmine-Konzept-Pilotversuchs für dieses Projekt abgeschlossen.
