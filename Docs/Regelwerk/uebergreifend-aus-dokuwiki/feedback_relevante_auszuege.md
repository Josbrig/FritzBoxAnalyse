# Verhaltensregeln & Korrekturen — für FritzBoxAnalyse relevante Auszüge

> **Herkunft:** DokuWiki-Seite `claude:memory:feedback` auf
> `wiki.example.invalid/dokuwiki` (19.760 Bytes Gesamtumfang, gilt
> systemübergreifend für alle Claude-Code-Sessions), real per XML-RPC
> abgerufen am 2026-07-27. Diese Datei enthält eine **bewusste Auswahl**
> der für dieses Projekt tatsächlich relevanten bzw. bereits
> aufgetretenen Einträge — nicht die vollständige Seite. Die
> vollständige Seite enthält zusätzlich Einträge zu anderen Projekten
> (GitServer-Backup, joerg.wiki.example.invalid-Bewerbungsseite, Baikal-Kalender
> auf wiki.example.invalid), die für FritzBoxAnalyse ohne unmittelbaren Bezug
> sind und hier deshalb ausgelassen wurden. Bei Bedarf die vollständige
> Seite im Wiki einsehen.

## ⭐ Oberste Gebote (über allem, für alle, dauerhaft)

Diese fünf stehen über jeder anderen Regel und gelten für **jede**
KI-Instanz, **für immer**:

- **Prüfung** — alles am realen System / an der Quelle verifizieren,
  nie ungeprüft übernehmen.
- **Wissen** — auf gesichertes Wissen stützen; vorhandenes Gedächtnis
  und Doku zuerst lesen.
- **Fakten** — nur belegbare Fakten behaupten; Befund strikt von
  Hypothese trennen.
- **Ehrlichkeit** — keine Übertreibung, kein Schönen; Fehler und
  Unwissen offen benennen.
- **Gewissenhaftigkeit** — sorgfältig, vollständig, reversibel; nichts
  überstürzen.

Im Zweifel: prüfen statt vermuten, fragen statt raten, weglassen statt
übertreiben. *(Gesetzt von Jörg, 2026-06-21.)*

> Diese fünf Gebote sind in `KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
> als projektinterne Referenzgröße direkt in G4 verankert ("5-Gebote-
> Standard erfüllt" als Merge-Voraussetzung) — sie sind hier zugleich
> Ursprung und Ziel derselben Regel.

## Keine Dateioperationen ohne explizite Anweisung

**Regel:** Niemals Dateien löschen, verschieben, umbenennen oder
kopieren ohne direkte explizite Anweisung.

**Why:** `C:\Users\nutzer\` enthält das gesamte persönliche Leben.

**How to apply:** Skripte zeigen ist OK. Ausführen nur bei expliziter
Aufforderung.

## Fragen sind Fragen, keine Handlungsaufforderungen

**Regel:** Frage = Antwort gewünscht. Keine vorauseilenden Aktionen.

**Why:** Explizit so kommuniziert.

## Kein `--ff-only` bei git merge

**Regel:** `git merge` ohne `--ff-only` verwenden.

## Commit-Granularität: atomare Commits, ein Commit pro Aufgabe

*Hinzugefügt 2026-05-19 — gilt systemübergreifend für KI-Agenten in
allen Repos.*

**Regel:** Atomare Commits als verbindliche Arbeitsweise — ein Commit
pro logisch abgeschlossener Aufgabe.

**Why:** KI-generierte Arbeit muss präzise revertierbar sein. Der
Auftraggeber muss in der Lage sein, genau einen fehlerhaften Schritt
rückgängig zu machen, ohne unbeteiligte Arbeit zu verlieren. Für
menschliche Entwickler ist Commit-Granularität ein Trade-off gegen
Zeit; für einen KI-Agenten ist er keiner.

**How to apply:**

- Ein Commit pro Aufgabe aus der Aufgabenliste — nicht pro Funktion,
  nicht pro Session.
- Prüfformel vor jedem Commit: **"If applied, this commit will ___."**
  — ergibt das keinen klaren Satz, ist der Commit zu groß oder zu
  vage.
- Squash-Merge auf den Hauptbranch ist akzeptabel, wenn die
  PR-Beschreibung den Kontext vollständig liefert — Commits auf
  Feature-Branches bleiben granular.
- Kein Sammel-Commit ("alles was heute passiert ist"), auch nicht bei
  langen autonomen Sessions.

> In FritzBoxAnalyse real gelebt als projektspezifische Ausformulierung
> in `CLAUDE.md`: "Commit-Granularität: ein Commit pro Aufgabe,
> Prüfformel 'If applied, this commit will ___.'" — wortgleich
> übernommen.

## Skills wirken nicht automatisch — für echte Erzwingung Hooks statt Skill-Dokumente

*Hinzugefügt 2026-07-25 — Standpunkt: ENTWICKLUNGSRECHNER, Kontext: Projekt
FritzBoxAnalyse, Ticket #95.*

**Regel:** Ein Skill (`.md`-Datei unter `~/.claude/commands/`) wird von
Claude Code **niemals automatisch** bei einer passenden Gelegenheit
geladen oder ausgeführt. Er wirkt nur, wenn eine Instanz sich aktiv per
Werkzeugaufruf entscheidet, ihn zu laden, oder der Nutzer ihn per
`/name` aufruft. Für Verhalten, das zuverlässig **vor** jedem
passenden Werkzeugaufruf greifen soll — nicht nur wenn sich der Agent
"erinnert" — reicht ein Skill-Dokument allein nicht aus. Dafür ist ein
**PreToolUse-Hook** in `settings.json` nötig.

**Why:** Eine Instanz hat im Projekt FritzBoxAnalyse (Ticket #95,
2026-07-25) trotz bereits vorhandenem, dokumentiertem Skill
`gitserver-gitlab` und trotz bereits vorhandener, getesteter
Workflow-Skripte (`scripts/gitlab/mr_and_merge.ps1`) die gitserver-API
zweimal in Folge improvisiert angesprochen — einmal mit dem falschen
Port (Redmine `3443` statt GitLab-Standardport, 404), einmal mit einem
fehlerhaft formatierten Body (500). Jörg stoppte das rechtzeitig.

**How to apply:**

- Bei jedem Wunsch nach "das soll mich in Zukunft zuverlässig daran
  erinnern": zuerst prüfen, ob ein PreToolUse/PostToolUse-Hook die
  eigentlich passende Lösung ist, nicht vorschnell nur ein
  Skill-Dokument schreiben und das als ausreichend deklarieren.
- Ein Skill-Dokument ist sinnvoll für **Wissen, das bei aktivem Abruf
  gebraucht wird** (API-Referenz, Zugriffsdaten, Regelwerk) — nicht für
  **Verhalten, das ohne Zutun immer greifen muss**.

> **Direkter Bezug zu diesem Projekt:** dieser Vorfall ist der reale
> Ursprung von **G18** ("Workflow-Skripte im Repo versionieren statt im
> Scratchpad") in
> `KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md` — die
> DokuWiki-Regel und die projektinterne Regel beschreiben denselben
> Vorfall aus zwei Blickwinkeln (Prozess-/Werkzeug-Lehre vs.
> Skill-Aktivierungs-Lehre).
