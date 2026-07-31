# Übergabe: internes Arbeits-Repo → GitHub als aktives Repo

**Erstellt:** 2026-07-31, im Rahmen von Ticket #222 (EPIC #127), unmittelbar
nach der GitHub-Veröffentlichung (Ticket #136). Dokumentiert die von Jörg
getroffene Entscheidung, wie mit beiden Repositories künftig umgegangen
wird.

## Ausgangslage

Mit der Veröffentlichung ([github.com/Josbrig/FritzBoxAnalyse](https://github.com/Josbrig/FritzBoxAnalyse))
existieren jetzt zwei Repositories mit gemeinsamer Historie bis zum
Veröffentlichungszeitpunkt (Commit `284d587` im gefilterten Stand):

| Repository | Rolle ab jetzt |
|---|---|
| `tools/fritzboxanalyse` (raspiforge, intern) | **Abgeschlossen.** Vollständiges Archiv der Redmine/GitLab-Projektorganisation. Keine neue fachliche Arbeit. |
| `github.com/Josbrig/FritzBoxAnalyse` (öffentlich) | **Aktiv.** Ort für allen künftigen Code, alle künftigen Änderungswünsche. |
| `mirrors/fritzboxanalyse_github` (raspiforge, intern) | Wird künftig **von GitHub aus** nachgezogen (Rückfluss, siehe unten) — nicht mehr umgekehrt. |

## 1. Was mit dem internen Repo passiert

`tools/fritzboxanalyse` bleibt unverändert bestehen, wird aber nicht mehr
für neue Aufgaben verwendet. Es dokumentiert vollständig, wie das Projekt
mit einem KI-Agenten nach dem Redmine/GitLab-Organisationsmodell entwickelt
wurde (222 Tickets, alle Branches, alle Merge Requests) — das bleibt als
Nachweis der Prozessarbeit stehen und wird nicht gelöscht oder umgeschrieben.

Ein Hinweis dazu steht oben in der README dieses Repos.

## 2. Was auf GitHub anders läuft als bisher

### Ticket-Organisation: GitHub Issues + Pull Requests statt Redmine/GitLab

Die 222 bestehenden Redmine-Tickets werden **nicht** als echte GitHub
Issues importiert (Entscheidung aus Ticket #142, Option A, bestätigt
2026-07-31) — ein Import hätte Informationsverluste bei den
Redmine-Ticket-Beziehungen (`precedes`/`blocks`) zur Folge, da GitHub dafür
kein natives Äquivalent kennt. Stattdessen bleiben sie wie geplant über die
Generatorskripte aus Ticket #171/#173 als **Wiki-Textseiten** im
GitHub-Wiki sichtbar — reine historische Nachbildung, keine aktiven Issues.

**Für jede neue Aufgabe ab jetzt** gilt eine neue, eigene Zählung auf
GitHub:

1. GitHub Issue anlegen (beschreibt die Aufgabe, entspricht dem bisherigen
   Redmine-Ticket).
2. Feature-Branch anlegen, Änderung umsetzen.
3. Pull Request erstellen, der auf das Issue verweist (`Fixes #<N>` o. ä.).
4. Nach Merge: Issue schließt sich automatisch (GitHub-Standardverhalten
   bei `Fixes #N` in der PR-Beschreibung).

Das ist das native GitHub-Äquivalent zur bisherigen
Redmine-Ticket-→Branch-→MR-Kette — derselbe Nachvollziehbarkeits-Anspruch,
nur mit GitHub-Bordmitteln statt Redmine/GitLab.

### Schreibdisziplin: von Anfang an veröffentlichungsreif

Der aufwendige, mehrfache Anonymisierungs-Filterlauf vor dieser
Veröffentlichung war nötig, weil die interne Entwicklung nicht von Anfang
an dafür geschrieben wurde. Das wiederholt sich auf GitHub nicht, wenn ab
sofort konsequent nach der Regel **"veröffentlichungsreif schreiben"**
gearbeitet wird (siehe interne Wissensbasis,
`develop:ki:agent_rules:devopment_using_redmine_gitlab:veroeffentlichungsreif_schreiben`
— extern nicht erreichbar, hier zusammengefasst):

- **Keine internen Hostnamen, IPs, Benutzernamen oder Credential-Pfade** in
  Commits, Issues, PRs oder Code — auch nicht als Beispiel.
- **Skripte:** Werte aus Umgebungsvariablen, neutraler Platzhalter
  (`*.example.invalid` o. ä.) als Rückfallwert im Code.
- **Git-Identität von Anfang an neutral setzen** (`git config user.name` /
  `user.email` lokal für dieses Repo) — Autor-/Committer-Metadaten lassen
  sich nachträglich nur durch komplette Historien-Umschreibung ändern.
- **Anonymisierung heißt Sinn erfassen und neu formulieren, nicht nur
  Wörter ersetzen** — bei jeder Erwähnung eines internen Namens prüfen,
  wozu er im Satz steht: funktionaler Verweis (Platzhalter reicht) oder
  beiläufiges Beispiel (gehört ganz weg, nicht ersetzt).
- **Urheberschaft bleibt im Klartext** (Copyright-Vermerk `Jörg Simbrig`
  in `LICENSE`/`NOTICE`/KI-Kennzeichnung) — das ist keine interne
  Systemangabe, sondern die gesetzlich vorgesehene Urheberangabe.

## 3. Rückfluss: GitHub → interner Mirror

`mirrors/fritzboxanalyse_github` auf raspiforge bleibt bestehen, ändert
aber seine Funktion: Es war die *Quelle* für den GitHub-Push, wird ab jetzt
zum *Abbild* von GitHub.

Nach jeder künftigen Änderung auf GitHub:

```powershell
git clone --mirror https://github.com/Josbrig/FritzBoxAnalyse.git tmp_sync
cd tmp_sync
git push --mirror https://raspiforge/mirrors/fritzboxanalyse_github.git
```

**Kein erneutes Filtern nötig**, da GitHub-Commits von Anfang an nach der
Schreibdisziplin aus Abschnitt 2 entstehen — anders als beim ursprünglichen
Aufbau dieses Mirrors, der eine bereits "verunreinigte" interne Historie
nachträglich bereinigen musste.

## 4. Was unverändert bleibt

- Das interne Arbeits-Repo `tools/fritzboxanalyse` wird nicht gelöscht,
  nicht umgeschrieben, bleibt als Archiv erreichbar.
- Freigabe-Formel-Pflicht vor jeder Veröffentlichung ins Öffentliche gilt
  unverändert auch für künftige GitHub-Änderungen.
- Secret-Scan vor jedem Push bleibt Praxis, auch wenn die Schreibdisziplin
  aus Abschnitt 2 das Risiko strukturell senkt.
