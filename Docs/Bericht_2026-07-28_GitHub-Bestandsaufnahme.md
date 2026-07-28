# Bericht: GitHub-Migration — Bestandsaufnahme Link-/Kompatibilitätsanpassungen (Ticket #135)

**Erstellt:** 2026-07-28, im Rahmen von Ticket #135 (EPIC #127, Meilenstein
M11). **Reine Analyse — kein Push, keine Remote-Erstellung, keine
Veröffentlichung.** Zielrepository (von Jörg mitgeteilt, 2026-07-27):
`https://github.com/Josbrig/FritzBoxAnalyse`.

---

## 1. URL-Schema-Unterschiede

### 1.1 Merge Requests → Pull Requests

Real recherchiert (offizielle GitHub-Doku, GitLab-Doku):

| GitLab | GitHub |
|---|---|
| `https://gitserver.example.invalid/tools/fritzboxanalyse/-/merge_requests/<N>` | `https://github.com/Josbrig/FritzBoxAnalyse/pull/<N>` |

**Konsequenz:** In `scripts/wiki/generiere_mr_uebersicht.ps1` müsste die
GitLab-API (`GET /projects/:id/merge_requests`) durch die GitHub-API
(`GET /repos/:owner/:repo/pulls?state=all`) ersetzt werden — anderes
Antwortformat, andere Feldnamen (z. B. `iid` → `number`,
`source_branch`/`target_branch` → `head`/`base`).

### 1.2 Branches

Beide Plattformen nutzen strukturell ähnliche Formate:
- GitLab: `https://gitserver.example.invalid/tools/fritzboxanalyse/-/tree/<branch>`
- GitHub: `https://github.com/Josbrig/FritzBoxAnalyse/tree/<branch>`

**Konsequenz:** In `scripts/wiki/generiere_branch_uebersicht.ps1` nur der
Basis-URL-Aufbau anzupassen (kein `/-/`-Infix bei GitHub), die
API selbst (`GET /repos/:owner/:repo/branches`) ist strukturell
vergleichbar zur GitLab-API.

### 1.3 Wiki-Seiten

Real recherchiert: GitHub-Wikis sind selbst ein eigenständiges
Git-Repository (`https://github.com/{user}/{repo}.wiki.git`, per
`git clone` erreichbar), keine reine REST-API-Ressource wie bei GitLab.

| | GitLab | GitHub |
|---|---|---|
| Web-URL | `.../−/wikis/<slug>` | `https://github.com/{user}/{repo}/wiki/<slug>` |
| Schreibzugriff | REST-API (`PUT`/`POST /wikis`) | **kein** offizieller REST-Schreibzugriff für Wiki-Content — nur via Git-Push auf das `.wiki.git`-Repo |
| Rohtext lesen | REST-API | `https://raw.githubusercontent.com/wiki/{user}/{repo}/<slug>.md` |

**Wichtige Konsequenz für die Generatorskripte:** `Write-GitLabWikiSeite`
(genutzt in allen vier `scripts/wiki/generiere_*.ps1`-Skripten) nutzt
`PUT`/`POST /projects/:id/wikis` — das hat auf GitHub **kein
Äquivalent**. Ein GitHub-Pendant müsste stattdessen das
`.wiki.git`-Repository klonen, Dateien lokal schreiben, committen und
pushen. Das ist ein grundsätzlich anderer Mechanismus, kein reiner
Parameter-Austausch (URL/Header) wie bei Branches/MRs.

---

## 2. Mermaid-Unterstützung in GitHub-Wiki (Akzeptanzkriterium b)

**Real geprüft** (offizielle GitHub-Dokumentation, nicht nur
angenommen): "Diagram rendering is available in GitHub Issues, GitHub
Discussions, pull requests, wikis, and Markdown files." — Mermaid wird
in GitHub-Wikis **ausdrücklich unterstützt**, genau wie in normalen
Markdown-Dateien, Issues und PRs. Keine dokumentierten
Wiki-spezifischen Einschränkungen gefunden.

**Ergebnis:** Der in Ticket #130 erzeugte Mermaid-`graph`-Abhängigkeitsgraph
sollte ohne Anpassung auf GitHub funktionieren — ` ```mermaid `-Codeblöcke
sind auf beiden Plattformen identisch.

---

## 3. Wiki-interne Verlinkung: `[[...]]`-Syntax (wichtiger Fund)

**Real recherchiert, mehrfach über verschiedene Suchanfragen
gegengeprüft** (Ergebnis zunächst widersprüchlich, dann an der
offiziellen GitHub-Doku "Editing wiki content" verifiziert):

Die `[[Seitenname|Anzeigetext]]`-Kurzsyntax, die alle vier bestehenden
Generatorskripte durchgehend verwenden (z. B.
`[[Ticket-116|#116]]`), funktioniert bei GitHub **nur im
MediaWiki-Format**, nicht bei Markdown-Wikis. Zitat der offiziellen
Doku: *"If your pages are rendered with Markdown, the link syntax is
`[Link Text](full-URL-of-wiki-page)`. With MediaWiki syntax, the link
syntax is `[[Nameofwikipage|Link Text]]`."*

Da alle generierten Seiten dieses Projekts als Markdown angelegt sind
(`format: markdown` in jedem `Write-GitLabWikiSeite`-Aufruf), **würde
die `[[...]]`-Syntax auf GitHub NICHT als Link gerendert, sondern als
Klartext angezeigt.**

**Konsequenz:** Jeder `[[Ticket-<nr>|#<nr>]]`-artige Link in allen vier
Generatorskripten müsste beim GitHub-Export auf normale Markdown-Links
umgeschrieben werden, z. B. `[#116](Ticket-116)` (relativer Pfad
innerhalb desselben Wikis funktioniert bei GitHub-Wikis, da sie
letztlich normale Dateien im selben Git-Repo sind) oder mit voller URL
`[#116](https://github.com/Josbrig/FritzBoxAnalyse/wiki/Ticket-116)`.
Betrifft direkt: `generiere_wiki.ps1` (Ticket-Beziehungen,
Zurück-zur-Übersicht-Link), `generiere_branch_uebersicht.ps1`,
`generiere_mr_uebersicht.ps1`, `generiere_abhaengigkeitsdiagramm.ps1`
(EPIC-Überschriften-Link), sowie `FritzBoxAnalyse_Home_Inhalt.md`
(Navigationstabelle).

---

## 4. Interne gitserver-URLs (Umfangsabschätzung)

Bereits in Ticket #138 für **Code/Kommentare** behoben (konfigurierbare
Basis-URL). Für die **generierten Wiki-Inhalte selbst** verbleibt
zusätzlicher Anpassungsbedarf:

- Branch-/MR-Web-URLs in den generierten Tabellen zeigen aktuell fest
  auf `https://gitserver.example.invalid/tools/fritzboxanalyse/...` (aus der
  GitLab-API-Antwort `web_url` übernommen) — bei einem GitHub-Export
  kämen die entsprechenden GitHub-URLs direkt aus der GitHub-API
  (`html_url`-Feld), kein manuelles Umschreiben nötig, wenn die
  Datenquelle selbst gewechselt wird.
- Die `[[...]]`-Wikilinks (siehe Abschnitt 3) sind der einzige Ort mit
  echtem manuellem Anpassungsbedarf.
- Freitext in Ticket-Beschreibungen/Journalen (aus Redmine übernommen)
  kann weiterhin `gitserver`-Erwähnungen enthalten (bereits in Ticket
  #134/#137 als bewusst belassene, dokumentierte historische Referenz
  eingeordnet) — betrifft die Lesbarkeit, nicht die Link-Funktionalität.

**Umfang insgesamt:** überschaubar — vier Skripte, jeweils eine
begrenzte Anzahl von `[[...]]`-Konstruktionsstellen (siehe Abschnitt 3),
keine tiefgreifende Neustrukturierung nötig.

---

## 5. GitHub Issues vs. reine Wiki-Nachbildung (Akzeptanzkriterium c)

**Diese Entscheidung wird hier NICHT getroffen**, sondern als
Rückfrage vorgelegt (siehe Ticket-Notiz) — sie hat direkten Einfluss
auf den Umfang der Migration und ist eine Grundsatzfrage, keine
technische Detailfrage.

### Option A: reine Wiki-Nachbildung (wie bisher, nur GitHub statt GitLab)

- Aufwand: gering — bestehende Generatorskripte werden auf die
  GitHub-Wiki-Git-Mechanik umgestellt (siehe Abschnitt 1.3), sonst
  strukturell unverändert.
- Nachteil: 138 Redmine-Tickets bleiben reine Wiki-Textseiten, keine
  durchsuchbaren/filterbaren echten GitHub Issues, kein Label-/
  Milestone-System auf GitHub-Seite nutzbar.

### Option B: Tickets als echte GitHub Issues übertragen

- Aufwand: deutlich höher — GitHub-Issues-API (`POST /repos/:owner/:repo/issues`)
  nutzen, Redmine-Status/Tracker/Priorität auf GitHub-Labels abbilden,
  Redmine-Beziehungen (`precedes`/`blocks`) haben **kein natives
  GitHub-Issue-Äquivalent** (GitHub kennt nur "Linked PRs" und seit
  kurzem Sub-Issues, aber keine precedes/blocks-Relation) — müsste als
  Freitext-Verweis im Issue-Body simuliert werden, Informationsverlust
  gegenüber der Redmine-Struktur.
- Zusätzliches Risiko: 138 neue, öffentlich sichtbare GitHub-Issues
  erzeugen viel Aktivität im GitHub-Repo (Notifications, falls
  Watcher vorhanden) — bei der ersten Migration nicht rückstandsfrei
  löschbar (GitHub Issues können geschlossen, aber nicht spurlos
  entfernt werden, anders als eine Wiki-Seite).

**Empfehlung dieses Berichts (Begründung, keine Entscheidung):** Option A
(reine Wiki-Nachbildung) — geringeres Risiko, bereits funktionierender
Mechanismus lässt sich mit überschaubarem Aufwand anpassen (siehe
Abschnitt 4, "überschaubar"), keine Informationsverluste bei den
Ticket-Beziehungen (die für den Abhängigkeitsgraphen aus Ticket #130
zentral sind), und keine schwer rückgängig zu machende Nebenwirkung
(138 öffentliche Issues). Die vorherige Empfehlung aus
`Docs/KONZEPT_Wiki-Autonomie-Demonstration.md` ging in dieselbe Richtung
(Wiki als primärer Darstellungsort), das bestätigt sich hier erneut.

---

## 6. GitHub-Remote (bereits geklärt)

CLAUDE.md markierte dies bisher als offene Entscheidung. Jörg hat am
2026-07-27 das Zielrepository mitgeteilt:
`https://github.com/Josbrig/FritzBoxAnalyse` — als Referenz in EPIC #127
vermerkt. Kein Remote in diesem Ticket eingerichtet (Akzeptanzkriterium d).

---

## 7. Zusammenfassung: vollständige Liste der nötigen Anpassungen (Akzeptanzkriterium a)

| # | Anpassung | Betroffene Datei(en) | Aufwand |
|---|---|---|---|
| 1 | GitLab-API → GitHub-API für Branches | `generiere_branch_uebersicht.ps1` | gering (Endpunkt-/Feldnamen-Austausch) |
| 2 | GitLab-API → GitHub-API für MRs/PRs | `generiere_mr_uebersicht.ps1` | mittel (anderes Antwortformat: `iid`→`number`, `source_branch`→`head.ref`) |
| 3 | Wiki-Schreibmechanik: REST-API → Git-Push auf `.wiki.git` | `Write-GitLabWikiSeite`-Funktion in allen vier `generiere_*.ps1` + `aktualisiere_home.ps1` | mittel-hoch (grundsätzlich anderer Mechanismus) |
| 4 | `[[Seite\|Text]]`-Links → normale Markdown-Links | alle vier Generatorskripte + `FritzBoxAnalyse_Home_Inhalt.md` | gering-mittel (überschaubare, bekannte Stellen) |
| 5 | Mermaid | keine Änderung nötig | keiner (real bestätigt kompatibel) |
| 6 | Tickets als Issues vs. Wiki-Nachbildung | ggf. neues Skript bei Option B | **Rückfrage an Jörg nötig, siehe Abschnitt 5** |
| 7 | GitHub-Remote-URL | — | bereits geklärt (Abschnitt 6) |

**Kein automatischer Push, keine Remote-Erstellung in diesem Ticket** —
alle obigen Punkte sind Planungsgrundlage für Ticket #136, das
zusätzlich die explizite Freigabe-Formel von Jörg voraussetzt (G3,
unverändert).
