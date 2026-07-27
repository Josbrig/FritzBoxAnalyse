# DokuWiki-Lese- und Sync-Pflicht

> **Herkunft:** DokuWiki-Seite `claude:regeln:dokuwiki_lese_und_sync_pflicht`
> auf `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Momentaufnahme — bei Widerspruch ist das Wiki maßgeblich.
>
> **Meta-Hinweis:** Diese Regel beschreibt selbst den Mechanismus, nach
> dem die übrigen Dateien in diesem Ordner entstanden sind — sie ist der
> Grund, warum bei einer Anfrage zu "allen beteiligten Regeln" die
> DokuWiki-Seiten real abgerufen statt aus dem Gedächtnis rekonstruiert
> wurden.

## Regel 1 — VOR der Ausführung lesen

Bevor eine Operation durchgeführt wird, für die es eine DokuWiki-Seite
gibt, diese Seite **zuerst lesen**.

| Auslöser | Zu lesende Seite(n) |
|---|---|
| DokuWiki-Zugriff / XML-RPC | `claude:skills:agent:dokuwiki` + `claude:wiki_zugriff` |
| Git-Operationen | `develop:ki:agent_rules:devel:git_rules` + `claude:regeln:git_github_ruleset` |
| GitHub-Push / Veröffentlichung | `claude:regeln:github_publication_policy` + `develop:git:github_publication_policy` |
| Publishing von Docs | `develop:ki:agent_rules:dokumente:publishing_rules` |
| Gitserver / Server | `claude:systeme:gitserver` |
| wiki.example.invalid / Dienste | `claude:skills:agent:start` |

## Regel 2 — NACH der Ausführung aktualisieren

Nach jedem Erstellen oder Ändern einer Regel-/Planungsdatei im Repo
sofort DokuWiki aktualisieren. Namespace `develop:<projekt>:` für
Projektdocs, `claude:memory:` für Claude-Gedächtnis.

## Warum

DokuWiki ist das zentrale, systemübergreifende Gedächtnis. Lokale
Memories sind Kurzreferenzen — das vollständige Wissen liegt im Wiki.
Nur lesen, wenn gefragt, reicht nicht: proaktiv lesen verhindert Fehler
durch veraltetes oder unvollständiges Wissen.

## Anwendung

Bei jedem Task-Beginn prüfen: Gibt es einen der obigen Auslöser?
**Ja → zuerst lesen, dann handeln.** Nie raten, nie aus dem
Gesprächskontext ableiten, wenn eine Seite existiert.
