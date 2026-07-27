# Teilkonzept: Wiki- und Informationslandschaft dieses Projekts

**Status:** ENTWURF v3 — Teilkonzept zu
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)
(dort Abschnitt 2 „Arbeitsteilung: Was liegt wo"), erstellt 2026-07-23,
erweitert 2026-07-23, erweitert 2026-07-27 (Abschnitt 7a: projektspezifische
Ausnahme — vollständige Redmine-Organisation wird als Autonomie-
Demonstration mitveröffentlicht, ersetzt Abschnitt 7 für dieses Projekt).
Erprobungsumgebung wie im Hauptkonzept: Redmine-Projekt `fritzboxanalyse`
(ID 2), GitLab-Projekt `tools/fritzboxanalyse` (ID 123) auf gitserver.

**Anlass v1:** Redmine und GitLab bieten in diesem Projekt **beide** ein
eigenes Wiki-Modul. Ohne klare Aufteilung entsteht entweder doppelte
Pflege derselben Information (Inkonsistenzrisiko: welche Fassung stimmt?)
oder ein Wiki verwaist, weil unklar ist, wofür es zuständig ist — genau das
ist real bereits eingetreten (siehe Abschnitt 1).

**Anlass v2 (Erweiterung, Jörgs Rückfrage 2026-07-23):** Zwei Lücken in v1
aufgedeckt, die beide dieselbe Grundfrage betreffen wie Abschnitt 1–3
(wer soll wo was finden), aber eine bisher unberücksichtigte Zielgruppe
bzw. einen dritten möglichen Wiki-Ort einbeziehen:

1. Alle bisher betrachteten Orte (Repo-`Docs/`, Redmine-Wiki, GitLab-Wiki)
   richten sich an Entwickler oder Agenten. Es fehlte eine explizite
   Antwort auf die Frage, wo sich ein **Mensch ohne Entwicklerhintergrund**
   — der eigentliche Zielnutzer laut `KONZEPT.md` §2 — über das Projekt
   informieren kann.
2. Bei einer möglichen künftigen Veröffentlichung auf **GitHub** gibt es
   dort nur **ein** Wiki fürs Projekt — nicht zwei wie bei Redmine+GitLab.
   Die bisherige Zwei-Wikis-Aufteilung (Abschnitt 3) funktioniert dort
   nicht unverändert; es braucht eine eigene Überlegung, was in dieses
   eine GitHub-Wiki gehört.

Beide Punkte werden unten in eigenen Abschnitten (6 und 7) behandelt, ohne
Abschnitt 1–5 (Redmine-Wiki vs. GitLab-Wiki auf gitserver) zu verändern —
die dortige Aufteilung bleibt gültig und unabhängig von den neuen Punkten.

---

## 1. Verifizierte Bestandsaufnahme (Stand 2026-07-23)

Beide Systeme wurden live per API abgefragt, keine Annahme übernommen.

### 1.1 Redmine-Wiki

- Modul `wiki` ist im Projekt aktiviert (`enabled_modules`, per
  `GET /projects/2.json?include=enabled_modules` bestätigt).
- **Drei Seiten vorhanden**, alle aus der frühen Projektphase:

  | Seite | Angelegt | Zuletzt geändert | Inhalt |
  |---|---|---|---|
  | `Rechtetest` | 2026-07-18 | 2026-07-18 | Einmaliger Test, ob `nutzer-agent` Wiki-Seiten anlegen darf |
  | `Wiki` | 2026-07-18 | 2026-07-18 (v2) | Statuslog „Session 2: Vollautonomie aktiv" — Meilenstein-/Entscheidungslog gemäß G8 |
  | `Restplanung` | 2026-07-19 | 2026-07-19 | Vollständige Ticket-/Zeitschätzungsplanung bis Projektabschluss, Stand nach M1+M2 |

- **Befund:** Das Redmine-Wiki wurde in den ersten zwei Projekttagen
  aktiv als Entscheidungs-/Statuslog genutzt (genau wie in Abschnitt 2 des
  Hauptkonzepts vorgesehen, G8). Seit 2026-07-19 wurde **keine einzige
  Seite mehr ergänzt oder aktualisiert** — obwohl seither die Meilensteine
  M3 bis M9, sechs weitere Konzept-Retrospektiven-Versionen (v2.2–v2.7) und
  über 70 weitere Tickets folgten. Die Seite `Restplanung` ist inzwischen
  faktisch überholt (nennt u. a. Tickets #25–#28 als noch unklar terminiert,
  die längst existieren und teils abgeschlossen sind).
- Schreibrechte der Agentenrolle: laut Hauptkonzept Abschnitt 1.2 „Wiki
  lesen/schreiben ✓", Löschen ✗ 403 — technisch also durchgehend nutzbar
  gewesen, die Lücke ist ein Pflege-, kein Rechteproblem.

### 1.2 GitLab-Wiki

- Feature `wiki_enabled: true` im Projekt (`GET /projects?search=...`
  bestätigt).
- **Genau eine Seite vorhanden**, Slug `FritzBoxAnalyse_Home`, Format
  Markdown. Ihr gesamter Inhalt:

  ```
  <Fritzbox_Analyse_Home, hier starten>
  ```

- **Befund:** reiner Platzhabertitel ohne echten Inhalt — das GitLab-Wiki
  wurde technisch angelegt, aber nie wirklich bespielt. Das deckt sich mit
  dem bereits im Hauptkonzept (Abschnitt 2 „Lücke, die diese Retrospektive
  aufdeckt", und Abschnitt 8, zweimal als offener Punkt) dokumentierten
  Befund, dass das dort vorgesehene „Agenten-Handbuch" bislang nicht
  entstanden ist.

### 1.3 Kernproblem

Beide Wikis sind technisch gleichwertig nutzbar (lesbar, beschreibbar,
API-ansprechbar). Es gibt **keinen technischen Grund**, eines zu bevorzugen
— die Entscheidung muss also allein über den **Zweck** und die
**erreichbare Zielgruppe** fallen, sonst pflegt der Agent künftig entweder
beide parallel (Redundanz, Divergenzrisiko) oder keines zuverlässig
(wie aktuell das Redmine-Wiki seit 07-19).

---

## 2. Der entscheidende Unterschied zwischen beiden: Zugriffsvoraussetzung

Redmine-Wiki und GitLab-Wiki unterscheiden sich in genau einem Punkt, der
für die Aufteilung ausschlaggebend ist:

| | Redmine-Wiki | GitLab-Wiki |
|---|---|---|
| **Erreichbar ohne** | Redmine-Zugriff nicht nötig für's *Lesen* der fertigen Seite über die URL, aber **jede Information, die dort steht, ist an Redmine-Kontext gebunden** (Tickets, Versionen, Journal-Einträge, die die Seite referenziert) | **Kein Redmine-Zugriff nötig.** Wer nur `git clone` auf das Repo macht (z. B. ein neuer Agent, der zuerst das Repo statt Redmine öffnet), sieht das GitLab-Projekt und damit auch dessen Wiki |
| **Lebensdauer der Information** | An den Ticket-/Versions-Lebenszyklus gekoppelt — Entscheidungen, die sich auf konkrete Tickets beziehen, verlieren an Aussagekraft, sobald der Ticketbestand sich stark weiterentwickelt (siehe `Restplanung`, jetzt überholt) | Unabhängig vom Ticketstand — technisches Wissen über das Repo selbst (wie baut man, wie testet man, welche Eigenheiten hat dieses System) veraltet nur, wenn sich die Technik selbst ändert |
| **Typischer Leser** | Jörg (Aufsicht/Kontrolle) und Agenten, die bereits *im* Redmine-Ticketfluss arbeiten | Jeder Agent, der dieses Repo öffnet — auch ganz ohne Redmine-Session, rein über Git |

Daraus folgt die Aufteilung nach **Zweck**, nicht nach Belieben:

- Das Redmine-Wiki ist der richtige Ort für alles, was **an den
  Projektverlauf selbst** gebunden ist: Entscheidungen, Meilenstein-
  Zusammenfassungen, „was wurde wann und warum entschieden" — Inhalte, die
  ohnehin nur im Zusammenhang mit Tickets/Versionen einen Sinn ergeben.
- Das GitLab-Wiki ist der richtige Ort für alles, was **unabhängig vom
  Ticketstand** gilt: wie man in diesem Repo technisch arbeitet — Branch-
  Namenskonvention, Testbefehle, bekannte Eigenheiten (`--ssl-no-revoke`,
  Zertifikatsimport, Envvar-Neueinlesung), kurz: das „Agenten-Handbuch für
  dieses Repo", das schon in Abschnitt 2 des Hauptkonzepts vorgesehen war,
  aber nie entstanden ist.

Diese Trennung ist keine neue Erfindung dieses Teilkonzepts, sondern die
**Präzisierung und Umsetzung** der bereits im Hauptkonzept angelegten,
aber bisher nicht befüllten Vorgabe.

---

## 3. Konkrete Regel: Wer schreibt was, wann

### 3.1 Redmine-Wiki — Entscheidungs-/Meilenstein-Log dieses Projekts

**Zuständig für:**
- Zusammenfassung je abgeschlossenem Meilenstein (M1, M2, M3, ... — analog
  zur bisherigen Praxis auf der Seite `Wiki`).
- Entscheidungen mit Tragweite über ein Einzelticket hinaus (z. B. „Link-
  Down wird als `resync` mit Zusatzgrund gespeichert, weil das Schema
  keinen eigenen Ausfalltyp kennt").
- Grobe Restplanung/Zeitschätzung, **mit Datum im Seitentitel oder direkt
  im Text**, damit erkennbar bleibt, dass es eine Momentaufnahme ist, keine
  dauerhaft gültige Aussage (siehe Lehre aus der jetzt überholten
  `Restplanung`-Seite).

**Nicht zuständig für:** technisches „Wie baue/teste ich dieses Repo"-Wissen
— das gehört ins GitLab-Wiki (3.2), sonst entsteht doppelte Pflege.

**Aktualisierungsanlass:** nach jedem abgeschlossenen Meilenstein (bereits
als G8 im Hauptkonzept verankert). Diese Regel bestand bereits — neu ist
hier nur die Klarstellung, dass „nach jedem Meilenstein" auch bedeutet:
**die alten Planungsseiten aktiv als überholt kennzeichnen oder aktualisieren**,
statt sie stillschweigend veralten zu lassen. Konkrete Konsequenz aus Punkt
1.1: Die Seite `Restplanung` wird beim nächsten Redmine-Wiki-Update mit
einem Hinweis „überholt, Stand 2026-07-19" versehen oder durch eine
aktuelle Fassung ersetzt.

### 3.2 GitLab-Wiki — Technisches Agenten-Handbuch für dieses Repo

**Zuständig für:**
- Wie man dieses Repo lokal aufsetzt (venv, Abhängigkeiten).
- Testbefehle (`pytest`, `ruff`, `mypy` — die konkreten Aufrufe, nicht die
  Testphilosophie, die bleibt im Hauptkonzept Abschnitt 4.4).
- Bekannte technische Eigenheiten dieses konkreten Systems/Repos
  (TLS-/Zertifikatsbesonderheiten von gitserver, `--ssl-no-revoke`,
  Windows-spezifische PowerShell-Fallstricke).
- Kurzverweis auf die Workflow-Skripte (`scripts/redmine/`,
  `scripts/gitlab/`, `scripts/README.md`) — **nicht** deren Inhalt
  duplizieren, sondern auf die versionierten Skripte im Repo verweisen
  (die sind laut G18 bereits die maßgebliche, ausführbare Dokumentation).
- Ein-Satz-Verweis auf `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
  als übergeordnetes Regelwerk, für den Fall, dass ein Agent das Repo ohne
  jeden Redmine-Kontext öffnet und zuerst wissen muss, wo er weiterlesen
  soll.

**Nicht zuständig für:** Projektentscheidungen, Ticketverlauf, Meilenstein-
Historie — das gehört ins Redmine-Wiki (3.1) bzw. bleibt ohnehin im
Ticket-Journal selbst nachvollziehbar.

**Aktualisierungsanlass:** wenn sich etwas an der technischen Arbeitsweise
selbst ändert (neuer Testbefehl, neu entdeckte Eigenheit) — nicht an einen
Meilenstein gekoppelt, sondern ereignisgetrieben.

**Erstbefüllung (dieses Teilkonzept schließt die Lücke):** Da die Seite
aktuell nur einen Platzhalter enthält, wird sie im Rahmen dieses
Teilkonzepts mit einem minimalen, aber echten Einstieg ersetzt: Kurz-
Setup, Verweis auf `scripts/README.md` für die Workflow-Skripte, Verweis
auf das Hauptkonzept für die Regeln, Verweis auf `Docs/KONZEPT.md` für die
fachliche Spezifikation. Kein Duplikat von Abschnitt 7 des Hauptkonzepts
(„Technische Referenz") — stattdessen ein Verweis dorthin, damit es nur
eine maßgebliche Fassung gibt (siehe Abschnitt 4).

### 3.3 Was in keines der beiden Wikis gehört

Zur Abgrenzung, weil beide Wikis sonst leicht zu Auffangbecken für alles
werden:

- **Fachliche/technische Spezifikation** (was das Programm tun soll, wie
  es aufgebaut ist) bleibt in `Docs/KONZEPT.md` und den weiteren
  `Docs/KONZEPT_*.md`-Dateien im Repo — versioniert mit dem Code, nicht im
  Wiki. Wikis sind für Prozess-/Entscheidungs-/Handbuchwissen zuständig,
  nicht für die Spezifikation selbst (Rangfolge, siehe Hauptkonzept
  Abschnitt 2: „Repo `Docs/` > Redmine-Wiki > GitLab-Wiki > DokuWiki").
- **Session-Berichte einzelner Vorfälle** (wie `Bericht_2026-07-19_Redmine-
  Workflow-Regression.md`) bleiben als eigene Dateien in `Docs/` — sie sind
  bereits versioniert, verlinkbar per Commit und Teil der Code-Traceability
  (G12/G13). Eine Kopie oder Zusammenfassung im Wiki wäre reine Redundanz.
- **Projektübergreifendes Wissen** (Credentials-Fundorte, Systeminfos,
  Git/GitHub-Regelwerk) bleibt im DokuWiki `wiki.example.invalid` — siehe Hauptkonzept
  Abschnitt 2, unverändert.

---

## 4. Warum keine Spiegelung/Verlinkung zwischen beiden Wikis

Denkbare Alternative wäre gewesen, in jedem Wiki einen Verweis auf das
jeweils andere zu pflegen oder Inhalte zu spiegeln. Bewusst **nicht**
gewählt:

- **Kein Redundanz-Zwang:** Da die Zuständigkeiten in Abschnitt 3
  überschneidungsfrei getrennt sind (Entscheidungslog vs. technisches
  Handbuch), gibt es keinen Inhalt, der an beiden Orten stehen müsste. Ein
  Agent, der eine Projektentscheidung sucht, ist im Redmine-Kontext
  (Ticket → ggf. Wiki); ein Agent, der technisches Repo-Wissen sucht, ist
  im GitLab-Kontext (Repo → ggf. Wiki). Beide Kontexte treffen sich ohnehin
  im Hauptkonzept-Dokument im Repo, das aus beiden Richtungen erreichbar
  ist (Redmine-Wiki-Seiten können darauf verweisen, GitLab-Wiki liegt
  bereits im selben Repo).
- **Ein einziger Verweispunkt statt wechselseitiger Links:** Statt dass
  beide Wikis aufeinander verweisen (Pflegeaufwand bei jeder Änderung,
  Broken-Link-Risiko), verweisen beide stattdessen auf dieselbe
  maßgebliche Quelle: `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
  im Repo. Das ist der einzige Ort, der die Gesamtaufteilung erklärt — ein
  Agent, der in einem der beiden Wikis landet und den Gesamtzusammenhang
  sucht, findet ihn über genau einen Link, nicht über zwei möglicherweise
  divergierende.

---

## 5. Umsetzung (Ergebnis dieser Session)

1. **GitLab-Wiki-Seite `FritzBoxAnalyse_Home` neu befüllt** (ersetzt den
   bisherigen Platzhalter) mit Kurz-Setup, Verweis auf
   `scripts/README.md`, Verweis auf dieses Teilkonzept und das
   Hauptkonzept, Verweis auf `Docs/KONZEPT.md`.
2. **Redmine-Wiki-Seite `Restplanung` als überholt gekennzeichnet**
   (Hinweiszeile am Seitenanfang, Inhalt selbst bleibt als historisches
   Dokument stehen statt gelöscht zu werden — passend zur generellen
   Traceability-Haltung dieses Projekts, G12/G13).
3. **Dieses Teilkonzept** als eigenständige, verlinkte Datei angelegt
   (statt Abschnitt 2 des Hauptkonzepts aufzublähen) und dort verlinkt.

---

## 6. Der fehlende Ort: wo informiert sich ein Mensch ohne Entwicklerhintergrund?

### 6.1 Die Lücke

Alle bisher betrachteten Orte — Repo-`Docs/`, Redmine-Wiki, GitLab-Wiki —
haben eine gemeinsame Eigenschaft: Ihre Zielgruppe ist immer jemand, der
bereits im Entwickler- oder Agenten-Kontext steckt (Git-Zugriff, Redmine-
Zugang, oder zumindest die Bereitschaft, technische Markdown-Dateien zu
lesen). Das steht im Spannungsverhältnis zu `KONZEPT.md` §2, das den
eigentlichen **Zielnutzer des fertigen Programms** ausdrücklich als
„technischen Laien ohne Interesse an Netzwerktechnik" beschreibt.

Real geprüft: Das bisherige [`README.md`](../README.md) im Repo-Root — der
Ort, den sowohl GitLab als auch (im Falle einer Veröffentlichung) GitHub
automatisch als Projekt-Landingpage anzeigen — enthielt bis 2026-07-23
ausschließlich Entwickler-Inhalte (venv-Setup, `pytest`/`ruff`/`mypy`-
Befehle). Ein Mensch, der nur wissen will „was ist das für ein Programm,
brauche ich das, was macht es", fand dort nichts Passendes — er hätte sich
durch `Docs/KONZEPT.md` (eine vollständige technische Spezifikation mit
FritzBox-Fachbegriffen, TR-064-Tabellen etc.) durcharbeiten müssen.

### 6.2 Warum README.md der richtige Ort ist (und kein neues Wiki)

Geprüfte Alternativen:

- **Eigene neue Datei** (z. B. `Docs/UEBER_DAS_PROJEKT.md`): technisch
  möglich, aber schlechter auffindbar — GitLab/GitHub zeigen automatisch
  nur die `README.md` im Root prominent an, keine beliebige `Docs/`-Datei.
  Ein Laie, der das Repo zum ersten Mal öffnet, sieht ohnehin zuerst genau
  diese Seite.
- **Redmine-Wiki oder GitLab-Wiki:** ungeeignet, da beide laut Abschnitt 3
  bewusst an einen Arbeitskontext (Ticketverlauf bzw. Repo-Technik)
  gebunden sind und außerdem — bei privaten Redmine-/GitLab-Projekten wie
  hier — für einen unbeteiligten Menschen ohne Zugang gar nicht erreichbar
  wären. `README.md` ist dagegen der einzige Ort, der garantiert sichtbar
  ist, sobald jemand das Repository überhaupt öffnen kann.

Entscheidung: **`README.md` bekommt einen kurzen, laienverständlichen
Abschnitt „Worum es geht" ganz am Anfang**, vor dem bisherigen
Entwickler-Teil (der als „Für Entwickler / Agenten" abgegrenzt bleibt).
Kein neuer Ort, keine neue Pflege-Verantwortung — nur eine Erweiterung des
bereits vorhandenen, ohnehin am besten sichtbaren Dokuments um die bisher
fehlende Zielgruppe.

### 6.3 Inhalt und Abgrenzung

Der Laien-Abschnitt in `README.md`:

- beantwortet „was macht das Programm und für wen", in Alltagssprache,
  ohne TR-064/DSL-Fachbegriffe (analog zur Ampellogik-Vorgabe aus
  `KONZEPT.md` §2 für die Programmoberfläche selbst — dieselbe Haltung
  gilt konsequent auch für die Projektbeschreibung),
- verweist am Ende auf `Docs/KONZEPT.md` für alle, die tiefer einsteigen
  wollen, dupliziert dessen Inhalt aber nicht,
- enthält **keine** Installations-/Entwickleranleitung — das bleibt im
  Abschnitt „Für Entwickler / Agenten" darunter. Ein Laie bekommt ohnehin
  die fertige `.exe` (siehe
  [`Bericht_2026-07-23_EXE-Build-Erklaerung.md`](Bericht_2026-07-23_EXE-Build-Erklaerung.md)),
  nicht das Repository.

Umgesetzt in dieser Session (siehe Abschnitt 8, Umsetzung v2).

---

## 7. Vorsorge: das eine GitHub-Wiki bei einer möglichen Veröffentlichung

> **⚠️ Für DIESES Projekt durch Abschnitt 7a ÜBERHOLT (Vorgabe Jörg,
> 2026-07-27):** Der folgende Abschnitt 7 ging von einer *allgemeinen*
> öffentlichen Projektbeschreibung aus, die den Governance-/Autonomie-
> Apparat bewusst ausschließt. Jörg hat das für FritzBoxAnalyse
> **ausdrücklich umgekehrt**: Da dieses Projekt selbst das
> Demonstrationsobjekt für autonome KI-Agent-Prozessführung mit
> Redmine+GitLab ist, soll **genau dieser Prozess** (nicht nur das
> Programm) öffentlich nachvollziehbar gemacht werden — siehe Abschnitt
> 7a für die aktuell gültige Regelung. Abschnitt 7 bleibt als
> Diskussionsgrundlage/Alternative stehen (G12/G13: nichts löschen), ist
> aber für dieses Projekt **nicht** die anzuwendende Regel. **Diese
> Ausnahme gilt nur für FritzBoxAnalyse** — sie verändert weder das
> projektübergreifende DokuWiki-Regelwerk noch die generelle
> Publikationspolitik für andere Projekte.

### 7.1 Ausgangslage — nichts hiervon ist bereits entschieden

Für dieses Projekt existiert **kein GitHub-Remote**, und ob und wohin
eines zeigen soll, ist laut `CLAUDE.md` ausdrücklich noch nicht
entschieden. Dieser Abschnitt trifft **keine** Veröffentlichungsentscheidung
und löst **keinen** technischen Schritt aus (kein `git remote add`, kein
Push) — er beschreibt ausschließlich, *falls* es einmal zu einer
GitHub-Veröffentlichung kommt, was dann mit dem dortigen Wiki geschehen
sollte, damit diese Frage nicht erst im Moment der Veröffentlichung unter
Zeitdruck beantwortet werden muss. Für die Veröffentlichung selbst gilt
unverändert das projektübergreifende Regelwerk im DokuWiki
(`claude:regeln:git_github_ruleset`, `claude:regeln:github_publication_policy`,
siehe Hauptkonzept Abschnitt 2 „Rangfolge bei Widersprüchen" — für
Infrastruktur-/Publikationsregeln bleibt das DokuWiki autoritativ).

### 7.2 Der strukturelle Unterschied zu Redmine+GitLab

Der Grund, warum Abschnitt 3 hier nicht einfach übertragbar ist: Redmine
und GitLab sind zwei **getrennte Systeme** mit je einem eigenen Wiki —
die Aufteilung in Abschnitt 3 funktioniert, weil es zwei Behälter für zwei
Zwecke gibt. **Auf GitHub gibt es nur ein einziges Wiki pro Repository.**
Es kann also nicht dieselbe Zweiteilung (Entscheidungslog hier, technisches
Handbuch dort) auf zwei GitHub-Wiki-Bereiche verteilt werden — es gibt nur
einen.

### 7.3 Was demnach ins GitHub-Wiki gehört — und was nicht

Weil GitHub nur einen Behälter bietet, muss dieser eine Behälter nach
**Zielgruppe der Veröffentlichung** befüllt werden, nicht nach der bisherigen
Redmine/GitLab-Logik. Bei einer Veröffentlichung ist die Zielgruppe des
GitHub-Wikis **nicht** Jörg selbst (der hat Redmine/gitserver) und **nicht**
ein Agent mit Zugriff auf dieses gitserver-Repo (der hat das Hauptkonzept
und `scripts/`) — sondern ein außenstehender Mensch (Entwickler oder
interessierter Nutzer), der das Projekt ausschließlich über GitHub kennt.

Daraus folgt:

- **Ins GitHub-Wiki gehört:** eine öffentliche, für Außenstehende
  verständliche Kurzfassung — im Kern eine englischsprachige Variante
  dessen, was Abschnitt 6 für `README.md` beschreibt (was macht das
  Programm, für wen), ergänzt um das, was ein externer Mitwirkender
  braucht: wie man beiträgt (Contribution-Hinweise), wie man das Projekt
  lokal baut (die öffentlich verwertbare Teilmenge von
  [`Bericht_2026-07-23_EXE-Build-Erklaerung.md`](Bericht_2026-07-23_EXE-Build-Erklaerung.md)
  — Nuitka/C-Compiler-Erklärung ist bewusst nicht geheim), Lizenzhinweis.
  Die inhaltliche Bereinigungspflicht (Englisch, keine internen
  Hostnamen/Pfade/Credentials, kein `.claude/`-Verzeichnis) folgt
  unverändert dem DokuWiki-Regelwerk, nicht diesem Teilkonzept.
- **Nicht ins GitHub-Wiki gehört:** alles, was diesem Teilkonzept zufolge
  ins Redmine-Wiki gehört (interner Entscheidungsverlauf, Ticketbezüge —
  Redmine selbst bleibt gitserver-intern, wird nicht mitveröffentlicht)
  oder was als reines Agenten-Arbeitswissen gilt (die G1–G18-Regeln, der
  gesamte Autonomie-/Selbstorganisations-Apparat dieses Teilkonzepts und
  des Hauptkonzepts). Dieser gesamte Governance-Rahmen ist **Bauplan der
  Projekt-*Entstehung*, nicht Teil des veröffentlichten *Produkts*** —
  ein Leser des GitHub-Wikis will wissen, wie das Programm funktioniert,
  nicht, wie der KI-Agent, der es gebaut hat, sich selbst organisiert. Für
  Interessierte an genau diesem Organisationsexperiment (das durchaus
  öffentlich vorzeigbar wäre) wäre allenfalls ein expliziter Verweis auf
  eine spätere, bereinigte Fassung denkbar — keine automatische
  Mitveröffentlichung als Nebeneffekt.
- **Struktureller Grundsatz, unverändert aus Abschnitt 3–4 übertragen:**
  auch das GitHub-Wiki dupliziert nicht, was bereits versioniert im Repo
  steht (z. B. `Docs/KONZEPT.md`, sofern mitveröffentlicht) — es verweist
  darauf. Genau wie bei Redmine-Wiki/GitLab-Wiki gilt: ein Behälter, eine
  klar benannte Zuständigkeit, kein Spiegeln.

### 7.4 Zusammenfassend: die Drei-Wiki-Landkarte, falls es je zu allen dreien kommt

| Wiki | Zielgruppe | Inhalt-Kern |
|---|---|---|
| Redmine-Wiki (gitserver, intern) | Jörg + Agent-Sessions mit Redmine-Kontext | Entscheidungs-/Meilensteinlog dieses Projekts |
| GitLab-Wiki (gitserver, intern) | Jeder Agent mit `git clone`-Zugriff aufs interne Repo | Technisches Agenten-Handbuch für dieses Repo |
| GitHub-Wiki (**falls** veröffentlicht, öffentlich) | Externe Entwickler/Nutzer ohne jeden internen Zugang | Öffentliche Projektbeschreibung + Beitrags-/Bau-Anleitung, bereinigt nach DokuWiki-Publikationsregeln |

Diese drei sind bewusst getrennt nach **Zugriffsebene** (gitserver-intern
vs. öffentlich) — nicht nach Redmine/GitLab/GitHub als Selbstzweck. Sollte
irgendwann auch gitserver-GitLab ein Redmine-Äquivalent verlieren oder
gewinnen, bliebe die Logik (Entscheidungslog / technisches Handbuch /
öffentliche Kurzfassung) unverändert — nur die Zuordnung zu konkreten
Systemen würde sich anpassen.

---

## 7a. Projektspezifische Ausnahme: FritzBoxAnalyse veröffentlicht seinen
eigenen Entstehungsprozess (gültig ab 2026-07-27, ersetzt Abschnitt 7 für
dieses Projekt)

### 7a.1 Warum eine Ausnahme, und warum nur hier

**Vorgabe Jörg, 2026-07-27, wörtlich:** „dies gilt NUR für dieses Projekt!
keine regel darf verändert oder angepasst werden. im dokuwiki oder
anderen regeln darf nicht verändert oder angepasst werden. dieses ist
eine projektbezogene ausnahme, weil dieses projekt das ziel hat genau die
autonome redmine/gitlab entwicklung durch einen KI-Agenten zu entwickeln
und zu erproben. es soll also auch dargestellt werden wie es sich
entwickelt hat. die darstellung betrifft nicht die programmentwicklung
sondern die entwicklung des prozesses dorthin."

Der Grund, warum Abschnitt 7 hier NICHT gilt: FritzBoxAnalyse ist kein
gewöhnliches Software-Projekt, dessen Governance-Apparat nur Mittel zum
Zweck ist. Es ist explizit ein **Testprojekt dafür, ob und wie ein
KI-Agent ein Projekt mit Redmine (bzw. Jira) und GitLab/GitHub
vollautonom selbstorganisiert und selbstkritisch prüfend bis zum Ende
durchzieht** (siehe Hauptkonzept sowie die wiederholten
Autonomie-Retrospektiven). Bei einer Veröffentlichung ist deshalb nicht
nur „was tut das Programm" von Interesse, sondern **wie der Prozess
dahin entstanden ist** — das ist hier das eigentliche Ergebnis, nicht nur
ein Nebenprodukt.

**Ausdrücklich klargestellt:** Diese Ausnahme ändert **keine**
projektübergreifende Regel. Das DokuWiki-Regelwerk
(`claude:memory:git_github_ruleset`,
`claude:memory:github_publication_policy` u. a.) bleibt für alle anderen
Projekte und für die Publikationsentscheidung selbst (Freigabe-Formel,
Secret-Scan, Lizenzprüfung) unverändert gültig — diese Ausnahme betrifft
ausschließlich, **welche Inhalte** innerhalb der ohnehin nötigen
Veröffentlichungsprüfung als „zu veröffentlichen" gelten.

### 7a.2 Was demnach — abweichend von Abschnitt 7.3 — mitveröffentlicht wird

- **Alle Redmine-Tickets** dieses Projekts (Titel, Beschreibung,
  Akzeptanzkriterien, Journal-Verlauf/Notizen, Status, Beziehungen) —
  als Wiki-Seiten oder strukturierte Nachbildung im GitLab-Wiki.
- **Alle Merge Requests** mit Beschreibung und Verweis auf den
  zugehörigen Branch.
- **Das Gantt-/Abhängigkeitsdiagramm** (bzw. eine gleichwertige
  Darstellung der `precedes`/`blocks`-Beziehungen zwischen Tickets).
- **Alle Git-Branches**, einschließlich bereits gemergter Feature-
  Branches — abweichend vom sonst geltenden Grundsatz „nur Standard-
  Branches/Tags veröffentlichen, Arbeits-Branches bleiben intern": hier
  ist die **lückenlose Nachvollziehbarkeit selbst der Nachweis**, den das
  Projekt erbringen soll (G12 „Branch-Traceability" wird dadurch nicht
  verändert, sondern konsequent auch nach außen sichtbar gemacht statt
  nur intern gepflegt).
- Der Governance-Apparat selbst (G1–G18-Regelwerk,
  `KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md` und dessen
  Retrospektiven) — bei Abschnitt 7 noch explizit ausgeschlossen, hier
  jetzt bewusst **eingeschlossen**, da er der eigentliche Untersuchungs-
  gegenstand ist.

### 7a.3 Eine erklärende Einordnung im veröffentlichten Wiki

Das veröffentlichte Wiki bekommt eine gut sichtbare Einstiegsseite, die
erklärt, **wozu** diese ungewöhnlich vollständige Offenlegung dient:
FritzBoxAnalyse ist in erster Linie ein Experiment/eine Demonstration zur
autonomen KI-Agent-Projektführung; das Netzwerk-Diagnose-Tool selbst ist
der (funktionsfähige) Träger dieses Experiments. Ohne diese Einordnung
könnte ein Betrachter die Menge an internen Prozessdetails missverstehen.

### 7a.4 Umsetzung in zwei Phasen

1. **Phase 1 — GitLab (gitserver-intern zunächst, dann ggf. auf einem
   für Jörg erreichbaren GitLab veröffentlicht):** Konzept erarbeiten,
   Redmine-Struktur ins GitLab-Wiki übertragen, Links (Ticket→Branch,
   Branch→MR, MR→Ticket) funktionsfähig machen.
2. **Phase 2 — GitHub:** nach Bewährung in Phase 1 Übertragung nach
   GitHub, inkl. der dafür nötigen Link-/Kompatibilitätsanpassungen
   (andere URL-Schemata, ggf. kein natives Gantt-Äquivalent, GitHub
   Issues statt Redmine-Tickets oder reine Wiki-Nachbildung).

Details, Unterteilung in Arbeitspakete und juristische Prüfung: siehe
EPIC-Ticket „Veröffentlichung als Redmine/GitLab-Autonomie-Demonstration"
(Redmine #127, Meilenstein M11) und dessen Kind-Tickets. Technisches
Umsetzungskonzept (Seitenstruktur, Generatorskript, Mermaid-Eignung):
[`KONZEPT_Wiki-Autonomie-Demonstration.md`](KONZEPT_Wiki-Autonomie-Demonstration.md).

---

## 8. Umsetzung

**v1 (2026-07-23):**

1. **GitLab-Wiki-Seite `FritzBoxAnalyse_Home` neu befüllt** (ersetzt den
   bisherigen Platzhalter) mit Kurz-Setup, Verweis auf
   `scripts/README.md`, Verweis auf dieses Teilkonzept und das
   Hauptkonzept, Verweis auf `Docs/KONZEPT.md`.
2. **Redmine-Wiki-Seite `Restplanung` als überholt gekennzeichnet**
   (Hinweiszeile am Seitenanfang, Inhalt selbst bleibt als historisches
   Dokument stehen statt gelöscht zu werden — passend zur generellen
   Traceability-Haltung dieses Projekts, G12/G13).
3. **Dieses Teilkonzept** als eigenständige, verlinkte Datei angelegt
   (statt Abschnitt 2 des Hauptkonzepts aufzublähen) und dort verlinkt.

**v2 (2026-07-23, Erweiterung):**

4. **`README.md` um einen laienverständlichen Abschnitt „Worum es geht"**
   ergänzt (Abschnitt 6), vor dem bestehenden, weiterhin unveränderten
   Entwickler-Teil.
5. **Abschnitt 7 (GitHub-Wiki-Vorsorge)** als reine Konzeptüberlegung
   ergänzt — keine technische Umsetzung, da keine GitHub-Veröffentlichung
   ansteht oder entschieden ist.

---

## 9. Offene Punkte

- Die Redmine-Wiki-Seite `Wiki` (Statuslog) wurde seit 2026-07-18 nicht
  fortgeschrieben, obwohl G8 „nach jedem Meilenstein" verlangt. Ob das
  bewusst zugunsten der ausführlicheren Retrospektiven im Hauptkonzept
  (Abschnitt 0a) unterblieben ist, oder ob hier tatsächlich eine Lücke
  besteht, sollte in der nächsten Retrospektive geklärt werden — die
  Retrospektiven im Hauptkonzept decken den Meilenstein-Rückblick
  inhaltlich bereits weitgehend ab, was die Frage aufwirft, ob das
  Redmine-Wiki-Statuslog in seiner ursprünglich vorgesehenen Form (G8)
  noch einen eigenständigen Zweck neben den Hauptkonzept-Retrospektiven
  hat oder ob G8 entsprechend nachgeschärft werden sollte.
- Sollte künftig ein zweites Projekt nach diesem Muster aufgesetzt werden
  (weitere „Piloten" analog `luft-analyse`/`fritzboxanalyse`), ist zu
  prüfen, ob die hier getroffene Aufteilung unverändert übertragbar ist
  oder projektspezifisch angepasst werden muss.
- Abschnitt 7 ist ungetestete Vorsorge — sobald tatsächlich eine GitHub-
  Veröffentlichung ansteht, sollte dieser Abschnitt anhand des dann
  gültigen DokuWiki-Publikationsregelwerks (das sich bis dahin geändert
  haben könnte) noch einmal gegengeprüft werden, statt blind übernommen
  zu werden.
