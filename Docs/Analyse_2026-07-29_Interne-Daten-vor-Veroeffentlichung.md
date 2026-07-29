# Analyse: Interne Daten im Repository vor einer GitHub-Veröffentlichung

**Erstellt:** 2026-07-29, im Rahmen der Vorbereitung eines
Veröffentlichungs-Branches. Anlass: Jörgs Hinweis — *„prüfe z.B. claude.md,
das scheint mir alles andere als anonymisiert zu sein. da fehlt eine
Entscheidung, die nach Deiner Analyse kommt."*

**Der Hinweis war berechtigt.** `CLAUDE.md` ist versioniert und enthält
keine Secrets, aber eine zusammenhängende Beschreibung von Jörgs privater
Infrastruktur. Diese Analyse legt den Befund offen und bereitet die
Entscheidung vor — sie trifft sie nicht.

**Diese Analyse ist keine Veröffentlichung und löst keine aus.** Der
Veröffentlichungs-Branch wird lokal erstellt, nicht gepusht.

---

## 1. Warum das bisher nicht aufgefallen ist

Der juristische Prüfbericht vom 2026-07-27 (Ticket #134) kam zu dem
Ergebnis, `wiki.example.invalid` und `10.0.0.1` seien im Repo **nicht**
vorhanden — sie lägen „nur in der lokalen `CLAUDE.md`-Instruktion außerhalb
des Repos, die nicht mitveröffentlicht wird".

**Das war falsch.** `CLAUDE.md` liegt im Repository-Root und ist seit dem
allerersten Commit (`7fc98d9`) versioniert. Real geprüft:

```
git ls-files CLAUDE.md   →  CLAUDE.md
```

Damit ist die zentrale Annahme jenes Berichts widerlegt, und mit ihr sein
Ergebnis zu Abschnitt 2 („keine internen Hostnamen außer gitserver").
Das ist zugleich ein Beleg für die in der fünften Retrospektive festgehaltene
Lehre: **ein Prüfbericht ist eine Momentaufnahme mit Verfallsdatum.**

## 2. Befund: Was tatsächlich im Repository steht

Alle Zahlen per `git grep` über den committeten Stand (HEAD) erhoben,
nicht über den Arbeitsbaum.

| Kategorie | Treffer | Dateien | Bewertung |
|---|---|---|---|
| `wiki.example.invalid` (private Domain) | 27 | 16 | **hoch** |
| `ENTWICKLUNGSRECHNER` (Rechnername) | 24 | 11 | mittel |
| `10.0.0.1` (gitserver-IP) | 3 | 2 | mittel |
| `secrets.conf` (Credential-Fundort) | 3 | 1 | **hoch** |
| `agent@…` (SSH-Benutzer@IP) | 2 | 2 | **hoch** |
| `ZUSATZSYSTEM` (weiteres System) | 1 | 1 | niedrig |
| `C:\Users\nutzer\…` (Nutzerpfad) | 6 | 4 | niedrig |

**Kein einziger Secret-Wert.** Der Secret-Scan bleibt sauber: Alle Skripte
lesen Tokens ausschließlich über Umgebungsvariablen. Was hier steht, sind
**Fundorte und Topologie**, keine Zugangsdaten.

### 2.1 Der kritischste Einzelfall: `CLAUDE.md`

Diese eine Datei enthält in kompakter Form:

- die private Domain `wiki.example.invalid` samt DokuWiki-Pfad und der Information,
  dass dort ein persistenter Wissensspeicher liegt,
- den **exakten Dateipfad der Credential-Datei** auf zwei
  Betriebssystemen (`~/.config/wiki-example-invalid/secrets.conf` bzw. `…wiki.example.invalid/…`),
  inklusive lauffähigem Zugriffscode,
- den Rechnernamen `ENTWICKLUNGSRECHNER`, den GitLab-Host `gitserver` mit IP
  `10.0.0.1`, den **SSH-Zugang `agent@10.0.0.1`**,
- die Namen weiterer Systeme (`ZUSATZSYSTEM`),
- welche Tokens wo liegen (`~/.claude/gitserver_token`, Envvars
  `GITLAB_ADMIN_TOKEN`, `GITLAB_TOKEN`, `REDMINE_TOKEN`, `GITHUB_TOKEN`).

**Einordnung:** Für sich genommen ist nichts davon ein Geheimnis im engeren
Sinn — private IPs sind von außen nicht erreichbar, Pfade ohne Dateizugriff
wertlos. Zusammengenommen ergibt es jedoch eine **Aufklärungsvorlage**: Wer
später auf irgendeinem Weg Zugriff auf einen dieser Rechner erlangt, weiß
sofort, wo er nach Zugangsdaten suchen muss und welche Systeme es gibt. Das
ist genau die Art von Information, die man nicht ohne Not öffentlich macht.

Hinzu kommt: `CLAUDE.md` ist **Arbeitsanweisung, nicht Projektinhalt**. Sie
beschreibt, wie der Agent für Jörg arbeitet — projektübergreifend, inklusive
Verhaltensregeln zu anderen Projekten. Für einen Außenstehenden hat sie als
*Werkzeug* keinen Nutzen; interessant ist allenfalls die Methodik, und die
steht ohnehin ausführlich und anonymisierbar im Regelwerk.

### 2.2 Die übrigen 16 Dateien

Betroffen sind vor allem `Docs/Regelwerk/uebergreifend-aus-dokuwiki/*`
(Kopien der DokuWiki-Regelseiten, die ihre Herkunft `wiki.example.invalid` im
Quellenvermerk nennen), die beiden Organisationskonzepte und einzelne
Berichte. Dort ist der Bezug meist ein **Quellennachweis** („real per
XML-RPC abgerufen von `wiki.example.invalid/dokuwiki`"), kein Zugriffsweg.

## 3. Der Regelkonflikt, der die Entscheidung nötig macht

Hier stehen sich zwei geltende Vorgaben unvereinbar gegenüber:

**Regel A — `github_publication_policy.md`, Pflicht 3:**
> „Kein Entwicklungsmüll — keine `*.eml`, `todo-*.md`, **interne Hostnamen,
> Credentials, gitserver-URLs**, `.claude/`-Verzeichnis (Skills, Settings,
> Memory — rein intern)."

Dieselbe Regel verlangt zusätzlich: History squashen, **alles auf Englisch**,
Commit-Messages ohne interne Prozesse.

**Regel B — `KONZEPT_Projektorganisation_Wiki-Nutzung.md` Abschnitt 7a,
projektspezifische Ausnahme (Vorgabe Jörg, 2026-07-27):**
> Bei der Veröffentlichung soll **nicht nur die Programmfunktion** gezeigt
> werden, sondern die **komplette Redmine/GitLab-Projektorganisation als
> Nachweis der Prozessentwicklung**: alle Tickets, alle Merge Requests, das
> Abhängigkeitsdiagramm, **alle Branches** (auch bereits gemergte).

Dazu Jörgs wörtliche Einschränkung: *„dies gilt NUR für dieses Projekt! keine
regel darf verändert oder angepasst werden."*

**Der Konflikt:** Regel A verlangt eine bereinigte, englische,
squash-gemergte Fassung ohne interne Spuren. Regel B verlangt genau die
ungeschönte, vollständige, deutschsprachige Prozesshistorie — das ist der
Demonstrationsgegenstand. Beides zugleich ist nicht möglich.

Die Ausnahme in 7a betrifft ausdrücklich nur, **welche Inhalte** als „zu
veröffentlichen" gelten — nicht die Publikationsregeln selbst (Freigabe,
Secret-Scan, Lizenz). Ob sie auch den Punkt „interne Hostnamen" aus Regel A
aushebelt, ist **nicht geregelt**. Das ist die Lücke, die eine Entscheidung
braucht.

## 4. Handlungsoptionen

Bewusst ohne Vorwegnahme; Bewertung je Option ehrlich mit Vor- **und**
Nachteil.

### Option 1 — `CLAUDE.md` entfernen, Rest transparent einordnen

`CLAUDE.md` aus dem Veröffentlichungsstand entfernen (sie ist
Arbeitsanweisung, nicht Projektinhalt, und trägt den mit Abstand dichtesten
Informationsgehalt). `gitserver`/`ENTWICKLUNGSRECHNER` in den übrigen Dateien
bleiben, weil sie Teil der Prozessdemonstration sind und ohne Zugriffsweg
wenig wert — begleitet von einem Hinweis auf der Wiki-Startseite, dass es
sich um eine reale, private Arbeitsumgebung handelt.

*Dafür:* Entfernt den kritischsten Punkt (Credential-Pfade, SSH-Zugang) mit
minimalem Eingriff; die Demonstration bleibt vollständig lesbar.
*Dagegen:* `wiki.example.invalid` bleibt in 15 weiteren Dateien sichtbar; die
Abweichung von Regel A wird nicht aufgelöst, nur begrenzt.

### Option 2 — Vollständige Anonymisierung im Veröffentlichungsstand

Alle sechs Kategorien im HEAD durch Platzhalter ersetzen
(`gitserver` → `<gitlab-host>`, `wiki.example.invalid` → `<wiki-host>`, `ENTWICKLUNGSRECHNER` →
`<entwicklungsrechner>`, IP/SSH/Pfade entfernen), `CLAUDE.md` entfernen.

*Dafür:* Erfüllt Regel A weitgehend; keine private Infrastruktur mehr
sichtbar.
*Dagegen:* Betrifft ~60 Fundstellen in 17 Dateien; die Skripte in
`scripts/` würden ohne echte Werte nicht mehr lauffähig dokumentiert sein
(sie nutzen bereits Envvars mit Platzhalter-Defaults — hier wäre zu prüfen,
ob das reicht). Deutlich höherer Aufwand, mehr Risiko, etwas zu übersehen
oder zu zerstören.

### Option 3 — Unverändert veröffentlichen

Alles bleibt, begründet mit der 7a-Ausnahme und der Einschätzung, dass
private IPs und Rechnernamen ohne Zugangsdaten kein reales Risiko
darstellen.

*Dafür:* Kein Aufwand, maximale Authentizität der Demonstration.
*Dagegen:* Widerspricht Regel A ausdrücklich. Die Kombination aus
Credential-Pfaden, SSH-Zugang und Systemlandkarte in `CLAUDE.md` halte ich
für den einen Punkt, den man nicht mit „ist ja nicht erreichbar" abtun
sollte — private Netze werden kompromittiert, und dann liegt die Karte
bereit. **Diese Option kann ich nicht empfehlen.**

## 5. Was in jedem Fall gilt

Unabhängig von der Entscheidung:

1. **Die Historie bleibt.** `CLAUDE.md` ist seit dem ersten von 338 Commits
   dabei, verteilt über 162 Branches. Eine Entfernung im HEAD ändert
   nichts daran, dass die Datei über `git log -p` in älteren Commits
   lesbar bleibt. Eine echte Tilgung bräuchte `git filter-repo` über alle
   Branches — was sämtliche Commit-Hashes ändert und damit **alle
   Ticket→Branch→MR-Verweise invalidiert**, also genau die lückenlose
   Nachvollziehbarkeit zerstört, die den Demonstrationswert ausmacht.
   Dieser Zielkonflikt ist unauflösbar; er muss bewusst entschieden werden.
2. **Der Secret-Scan ist unmittelbar vor einem Push zu wiederholen** —
   seit dem letzten Scan (2026-07-27) sind viele Commits hinzugekommen.
3. **Die Freigabe-Formel bleibt Voraussetzung** (G3, Ticket #136). Weder
   diese Analyse noch der Veröffentlichungs-Branch ersetzen sie.

## 6. Nachtrag: der Zielkonflikt aus Punkt 5.1 ist inzwischen bewusst aufgelöst

Ticket #169 hat den in Punkt 5.1 beschriebenen Zielkonflikt real umgesetzt,
nicht nur diskutiert: Ein per `git filter-repo` bereinigter Klon aller 167
Branches liegt inzwischen im internen Mirror `mirrors/fritzboxanalyse_github`
sowie lokal unter `C:\Users\nutzer\Projects\fritzboxanalyse_github.git`. Wie
erwartet hat das **alle Commit-Hashes geändert** — das Arbeits-Repo selbst
blieb dabei nachweislich unangetastet (Hash-Abgleich, siehe Ticket #169).

Zwei daraus folgende Entscheidungen hat Jörg am 2026-07-29 getroffen
(Ticket #171, #172):

- **Kein GitLab-Wiki-Umweg.** Das GitLab-Wiki wird **nicht** vorab auf den
  neuesten Stand gebracht und anschließend auf GitHub-Mechanik konvertiert.
  Stattdessen wird das GitHub-Wiki **nach** der Code-Veröffentlichung
  einmalig direkt im GitHub-kompatiblen Format erzeugt (Ticket #171) — das
  spart den doppelten Aufwand einer Zwischenstufe, die ohnehin verworfen
  würde.
- **Force-Push ist die akzeptierte Methode für den Mirror/GitHub-Zweig.**
  Da inkrementelles Nachfiltern technisch nicht möglich ist (siehe Ticket
  #170: `git filter-repo` erzeugt bei jedem Lauf zwangsläufig eine neue
  Hash-Historie, kein Vorfahre-Verhältnis zum vorherigen Stand), ist
  `git push --mirror --force` ausdrücklich freigegeben für jede künftige
  Aktualisierung von `mirrors/fritzboxanalyse_github` und — nach der ersten
  Veröffentlichung — von GitHub selbst (Ticket #172). Diese Freigabe gilt
  **ausschließlich** für den abgeleiteten, gefilterten Zweig. Das
  Arbeits-Repo `tools/fritzboxanalyse` wird davon ausdrücklich **nicht**
  erfasst und bleibt force-push-frei wie bisher.

Beide Entscheidungen ersetzen nicht die explizite Freigabe-Formel vor dem
eigentlichen GitHub-Push (G3/Ticket #136) — sie legen nur Weg und Methode
fest, nicht das Ob oder Wann.

## 6. Empfehlung

**Option 1**, mit der Bereitschaft zu Option 2, falls Jörg die
Regel-A-Konformität höher gewichtet als den Aufwand.

Begründung: `CLAUDE.md` ist der einzige Ort, an dem Credential-Fundorte,
SSH-Zugang und Systemlandkarte **gebündelt und handlungsanleitend**
zusammenstehen — und sie ist zugleich der Teil mit dem geringsten Nutzen für
Außenstehende, weil sie Arbeitsanweisung und nicht Projektergebnis ist. Ihre
Entfernung kostet also fast nichts und nimmt das meiste Risiko. Die übrigen
Vorkommen sind überwiegend Quellenvermerke ohne Zugriffsweg; sie zu
belassen ist vertretbar, wenn es bewusst geschieht und transparent
eingeordnet wird.

Die verbleibende Historie (Punkt 5.1) bleibt in beiden Fällen ein bewusst
in Kauf genommenes Restrisiko — dokumentiert, nicht wegerklärt.
