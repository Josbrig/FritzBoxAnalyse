# Bericht: Zwei von drei bekannten gitserver-Tokens abgelaufen

**Datum:** 2026-07-22
**Ausgangspunkt:** Claude Code, ENTWICKLUNGSRECHNER (Windows), Arbeitsverzeichnis
`c:\Users\nutzer\Projects\fritzboxanalyse`
**Ziel dieses Berichts:** dem Admin-Claude auf gitserver (oder Jörg direkt)
exakt zu zeigen, welche der bekannten Token-Quellen aktuell funktionieren und
welche nicht, damit die abgelaufenen bei Gelegenheit erneuert werden können.
**Kein Token-Wert ist in diesem Bericht enthalten.**

---

## Anlass

Beim Versuch, für Ticket #63 (Zeitstrahl-Aussagekraft) einen Merge Request
über die GitLab-API anzulegen, schlug der Zugriff mit der laut Skill
`gitserver-gitlab` "empfohlenen, dauerhaften" Quelle fehl. Da zwei
verschiedene Fallback-Quellen existieren, wurden alle drei bekannten
Token-Quellen einzeln gegen `GET /api/v4/user` getestet, um den tatsächlichen
Stand festzustellen statt zu raten.

## Testergebnis (2026-07-22, alle drei nacheinander frisch eingelesen)

| Quelle | Ergebnis |
|---|---|
| Datei `C:\Users\nutzer\.claude\gitserver_token` | **abgelaufen** — `{"error": "invalid_token", "error_description": "Token is expired. You can either do re-authorization or token refresh."}` |
| Envvar `GITLAB_ADMIN_TOKEN` (Windows User-Env) | **abgelaufen** — identische Fehlermeldung wie oben |
| Envvar `GITLAB_TOKEN` (Windows User-Env) | **gültig** — `username: nutzer-agent`, `id: 9`, `is_admin: null` |

`GITLAB_TOKEN` hatte auch Zugriff auf das Zielprojekt
(`GET /projects/tools%2Ffritzboxanalyse` → HTTP 200, id 123) und konnte den
benötigten MR erfolgreich anlegen (`!45`). Der Bericht dient also nicht der
Blockade-Meldung — die eigentliche Aufgabe konnte mit dem dritten Token
fortgesetzt werden —, sondern der reinen Dokumentation, dass zwei von drei
Quellen inzwischen tot sind, bevor das bei einer zukünftigen Aufgabe (die
z. B. nur `GITLAB_ADMIN_TOKEN` kennt) unnötig erneut Zeit kostet.

## Einordnung

Der Skill `gitserver-gitlab` vermerkt bereits seit 2026-04-20 zur Datei
`gitserver_token`: *"Aktueller Token-Status: Muss neu erstellt werden
(vorheriger im Chat exponiert, 2026-04-20)"* — dieser Zustand besteht laut
heutigem Test unverändert fort. Der frühere Bericht
[`Bericht_2026-07-18_GitLab-Zugriffsproblem.md`](Bericht_2026-07-18_GitLab-Zugriffsproblem.md)
zu einem anderen Projekt kam ebenfalls zu diesem Schluss und empfahl damals
bereits, entweder Token A (Datei) zu erneuern oder durchgehend auf
`GITLAB_TOKEN` (`nutzer-agent`) zu setzen. `GITLAB_ADMIN_TOKEN` ist eine weitere,
davon unabhängige dritte ENTWICKLUNGSRECHNER-lokale Quelle (siehe Testergebnis oben),
die ebenfalls abgelaufen ist.

## Vorschlag (keine eigene Entscheidung, nur zur Auswahl)

1. **Minimal:** Skill `gitserver-gitlab` so anpassen, dass `GITLAB_TOKEN`
   (verifiziert `nutzer-agent`, funktioniert projektübergreifend inkl.
   `tools/fritzboxanalyse`) als primäre Quelle für API-Zugriffe genannt wird,
   die Datei `gitserver_token` und `GITLAB_ADMIN_TOKEN` nur noch als
   historische/optionale Fallbacks.
2. **Vollständig:** Beide abgelaufenen Tokens (Datei + `GITLAB_ADMIN_TOKEN`)
   regulär in GitLab erneuern (Scope `api` + `write_repository`), falls sie
   für einen Zweck gebraucht werden, den `GITLAB_TOKEN`/`nutzer-agent` nicht
   abdeckt (z. B. Zugriffe als `nutzer`, id 3, mit vollen Admin-Rechten statt
   Agent-Rechten).

## Bezug zu dieser Session

Der eigentliche Arbeitsauftrag (MR für Ticket #63) ist durch `GITLAB_TOKEN`
nicht blockiert — MR `!45` wurde erfolgreich angelegt. Dieser Bericht ist
rein vorsorglich, damit der Token-Verfall nicht erst bei der nächsten
dringenden Aufgabe auffällt.

---

## Nachtrag 2026-07-22: Gegenprüfung durch Admin-Claude auf gitserver

Auf Nachfrage hat der Admin-Claude auf gitserver selbst die beiden dort
serverseitig hinterlegten Token-Quellen (`$GITLAB_TOKEN`, `$REDMINE_TOKEN`)
gegen die jeweiligen APIs getestet:

| Dienst | Token-Quelle | Status |
|---|---|---|
| GitLab | `$GITLAB_TOKEN` | gültig — `nutzer-agent`, id 9 |
| Redmine | `$REDMINE_TOKEN` | gültig — `nutzer-agent`, id 6, kein Admin |

**Klarstellung:** Es handelt sich um zwei getrennte Systeme von Token-Ablagen,
die in diesem Bericht ursprünglich nicht sauber genug auseinandergehalten
wurden:

- **Serverseitig auf gitserver** (Envvars `GITLAB_TOKEN`/`REDMINE_TOKEN` im
  Kontext des Admin-Claude) — **beide gültig**, von diesem Bericht nicht
  betroffen.
- **Lokal auf ENTWICKLUNGSRECHNER** (Windows) — hier sind es **drei** Quellen, von
  denen zwei abgelaufen sind: Datei `C:\Users\nutzer\.claude\gitserver_token`
  und Windows-User-Envvar `GITLAB_ADMIN_TOKEN`. Die dritte, ebenfalls lokal auf
  ENTWICKLUNGSRECHNER als Windows-User-Envvar gesetzte `GITLAB_TOKEN`, ist weiterhin
  gültig und wurde für MR `!45`/`!46` in dieser Session erfolgreich
  verwendet. **Ungeprüfte Hypothese, nicht Befund:** ob diese ENTWICKLUNGSRECHNER-
  lokale `GITLAB_TOKEN`-Envvar denselben Token-Wert enthält wie der
  serverseitige `$GITLAB_TOKEN`, mit dem der Admin-Claude getestet hat, wurde
  nicht verifiziert (kein Tokenwert-Vergleich möglich/zulässig) — beide
  wurden lediglich unabhängig voneinander erfolgreich gegen die GitLab-API
  getestet und identifizierten sich dabei jeweils als `nutzer-agent`.

**Damit bleibt als tatsächlich offener Punkt nur:** die ENTWICKLUNGSRECHNER-lokale
Datei `gitserver_token` und die ENTWICKLUNGSRECHNER-lokale Envvar `GITLAB_ADMIN_TOKEN`
sind abgelaufen und sollten bei Gelegenheit erneuert werden, falls sie für
einen Zweck gebraucht werden, den die (weiterhin gültige) ENTWICKLUNGSRECHNER-lokale
`GITLAB_TOKEN`-Envvar nicht abdeckt. Kein serverseitiges gitserver-Problem.
