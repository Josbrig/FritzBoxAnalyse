# Konzept: Autonome Projektbearbeitung mit Redmine + GitLab durch einen KI-Agenten

**Status:** ENTWURF v2.6 — wird am Projekt FritzBoxAnalyse erprobt; nach
Bewährung Übernahme ins DokuWiki.
**Datum:** 2026-07-18 (v2: Autonomie-Leitprinzip; v2.1: Vollrechte für die
Agentenrolle umgesetzt, Rollenwechsel-Selbstreview ergänzt) / 2026-07-19
(v2.2: erste Retrospektive nach abgeschlossenen Meilensteinen 1+2 —
18 Tickets, 14 Merge Requests, 104 Tests als Datengrundlage; neuer
Abschnitt „Lessons Learned" (0a), neuer Abschnitt „Testkonzept" (4.4),
G3 präzisiert, neue Regel G11, Abschnitt 2 auf vierstufige
Wiki-/Doku-Arbeitsteilung erweitert — Repo/Redmine-Wiki/GitLab-Wiki/
DokuWiki mit je eigenem Zweck, Zielgruppe und Aktualisierungsanlass;
v2.3, selber Tag: Epic-Muster für Vorausplanung über mehrere Meilensteine
ergänzt (4.1) — grobe Sammeltickets, die per `parent_issue_id` bei Bedarf
in Kind-Tickets zerlegt werden, sobald der Umfang bekannt ist; real am
Beispiel des Projektabschluss-Epics #40 erprobt; v2.4, selber Tag: neue
Regel G12 — lückenlose, dauerhafte Code-Traceability (FDA-/Luftfahrt-/
MIL-Norm-Vorbild, Vorgabe Jörg): Feature-Branches werden nach dem Merge
nicht mehr gelöscht, jede Abschlussnotiz verlinkt den Branch direkt; alle
18 bis dahin gelöschten historischen Branches aus den MR-Commit-SHAs
wiederhergestellt und nachträglich verlinkt; v2.5, 2026-07-20: neue
Regeln G13 (Traceability in beide Richtungen — auch von GitLab-Branch/MR/
Commit zurück zum Redmine-Ticket, nicht nur umgekehrt wie bisher bei G12)
und G14 (Zeitschätzung `estimated_hours` beim Anlegen jedes Tickets,
realer Aufwand als Textvermerk in der Abschlussnotiz statt über die für
die KI-Agent-Rolle gesperrte native Zeitbuchung); v2.6, selber Tag: zweite
Retrospektive nach M3/M4 (Tickets #29–#48) — neue Regel G15
(fokus-neutrale GUI-Realtests, nach einem realen `SetForegroundWindow`-
Vorfall), Testkonzept (4.4) um eine vierte Stufe „GUI-Realtest,
fokus-neutral" samt konkreter tkinter-Testmethode erweitert, neuer
Lessons-Learned-Unterabschnitt mit fünf bewährten und vier zu
korrigierenden Mustern, darunter ein durch Nutzerfeedback ausgelöster
Architekturwechsel (Ticket #47: immer ein Hauptfenster statt reiner
Tray-Abhängigkeit) und die Unterscheidung Testartefakt vs. echter Bug)
**Erprobungsumgebung:** Redmine-Projekt `fritzboxanalyse` (ID 2) +
GitLab-Projekt `tools/fritzboxanalyse` (ID 123) auf gitserver.
**Zielgruppe:** KI-Agenten ab Claude Sonnet 5 (bzw. jeweilige
Default-Modellversion von Claude Code) sowie Jörg als Auftraggeber und
Aufsicht.

---

## 0. Leitprinzip (Vorgabe Jörg, 2026-07-18)

> Die Regeln und Konzepte zur Projektbearbeitung sind so zu gestalten, dass
> der Agent das gesamte Projekt letztendlich **auch alleine, ohne
> menschliches Zutun, erledigen kann.**

Konsequenz: Der Mensch ist **Auftraggeber und Aufsicht, nicht Prozess-Gate.**
Kontrolle entsteht durch Nachvollziehbarkeit (jede Aktion im Ticket-Journal /
GitLab-Audit einem Agenten zuordenbar) und Eingriffsrecht (Notausschalter:
Konto sperren, Token widerrufen, Ticket entziehen) — nicht durch
Freigabe-Wartepunkte im Arbeitsfluss.

Dabei werden zwei Arten von „menschlichem Zutun" strikt unterschieden:

| Art | Beispiel | Behandlung |
|---|---|---|
| **Prozess-Gate** (Freigabe, Review-Pflicht, Merge durch Menschen) | „Jörg merged den MR" | **Wird eliminiert** — der Agent verifiziert selbst und merged selbst (Abschnitt 4) |
| **Physischer Arbeitsschritt** (reale Welt, Hardware, Standortwechsel) | Feldtest an einem realen Zielanschluss, Test auf fremder Hardware, Screenshots einer echten FritzBox-Oberfläche | **Bleibt Mensch-Ticket** — wird als eigenes Ticket an Jörg zugewiesen; der Agent arbeitet parallel an allem anderen weiter und blockiert nicht |

Einmalige **Struktur-Schritte beim Projekt-Setup** (Konten, Tokens,
Projektanlage) sind derzeit ebenfalls menschlich (Rechte der Agentenrolle,
siehe 1.2); Abschnitt 6 benennt, welche Rechteänderungen ein
Null-Zutun-Setup ermöglichen würden. Für die *Bearbeitung* eines einmal
aufgesetzten Projekts gilt: **kein einziger Wartepunkt auf einen Menschen**,
außer es handelt sich um physische Arbeitsschritte oder um Entscheidungen,
die per Definition dem Auftraggeber gehören (Ziel-/Scope-Änderungen, Geld,
externe Systeme Dritter, Sicherheits-Grundsatzfragen).

---

## 0a. Lessons Learned (Retrospektive nach M1+M2, 2026-07-19)

Datengrundlage: 18 Tickets (#5–#22), 14 gemergte Merge Requests, 30 Commits
auf `main`, 104 Tests — die ersten beiden vollständig durchlaufenen
Meilensteine unter diesem Konzept.

### Hat sich bewährt (unverändert weiterführen)

- **Ticket→Branch→Selbstverifikation→G10-Selbstreview→Merge→Notiz** lief in
  allen 14 MRs identisch durch, ohne Improvisation. Die Formalisierung
  trägt.
- **Fake-Verbindungen für die Zwischenverifikation** (z. B.
  `FakeVerbindung` in `test_fritzbox.py`) plus **ein realer Testlauf am
  Ende** (Ticket #15, #16, #18) hat sich als zweistufiges Muster bewährt —
  schnelle Iteration ohne Hardware-Abhängigkeit, aber kein blindes
  Vertrauen in Mocks. Wird in 4.4 als Regel festgeschrieben.
- **`[MENSCH]`-Tickets blockieren gezielt nur das Abhängige, nicht das
  Projekt** — während #9 offen war, liefen #10–#14 ungehindert weiter
  (Gantt zeigte das korrekt als parallelisierbar).
- **Scope-Disziplin:** Ticket #17 (Tray) hat bewusst *nicht* die
  GUI-Gesamtverdrahtung mit `__main__.py` übernommen, obwohl technisch
  naheliegend — das blieb #16/#18 vorbehalten. Verhinderte, dass ein
  Ticket zum Sammelbecken wird und die Akzeptanzkriterien verwässert.
- **Kernfunktions-Wiederverwendung statt Duplikation:** Bei #16 wurde
  `verbinden_mit_fallback` aus `__main__.py` nach `fritzbox.py`
  verschoben, damit Assistent und Konsolen-Anmeldefluss dieselbe Logik
  nutzen. Erkannt, weil vor dem Schreiben neuen Codes aktiv nach
  bestehender, passender Logik gesucht wurde.
- **Reale Testläufe fanden echte Bugs, die reine Unit-Tests nicht
  gefunden hätten:** #21 (SQLite-Lock beim parallelen Thread-Start,
  OEM-Encoding-Absturz) und #22 (fehlende Rechteprüfung beim Verbindungs­
  aufbau) entstanden beide aus dem ersten Reallauf gegen die echte
  FRITZ!Box 7590. Ohne diesen Schritt wären beide Fehler erst beim
  Feldtest (M5) aufgefallen.

### Muss angepasst werden (Vorfälle in dieser Session, konkret)

- **G3 wurde real gebrochen:** Ein Doku-Commit landete direkt auf `main`
  statt über Branch+MR (`git push … main`, 2026-07-19,
  `Bericht_2026-07-19_Redmine-Workflow-Regression.md`). Ursache: „ist ja
  nur ein Bericht" wurde fälschlich als Ausnahme behandelt. Der
  Branch-Schutz (push: Maintainers) hat das nicht verhindert, weil
  `nutzer-agent` Maintainer ist — die Regel ist **Konvention, keine
  technische Schranke**, und wurde entsprechend einmal nicht befolgt.
  → G3 unten präzisiert: gilt ausdrücklich für *jede* Datei, nicht nur
  Code.
- **Redmine verwirft unzulässige Statusänderungen und Beziehungs-Setups
  still** (HTTP 204, aber keine Wirkung — kein Fehlercode). Ohne
  `include=allowed_statuses` und ein abschließendes `GET` wäre das nie
  aufgefallen. Betraf u. a. Ticket #15 direkt.
- **`blocks`-Relationen wurden bei einer Fehlerdiagnose übersehen:**
  Ticket #15 ließ sich nicht schließen; die naheliegende, aber falsche
  Hypothese war eine „Workflow-Regression" der Rollenmatrix (dazu wurde
  sogar ein eigener Bericht geschrieben,
  `Docs/Bericht_2026-07-19_Redmine-Workflow-Regression.md`). Tatsächliche
  Ursache: die selbst gesetzte Relation `#9 blocks #15` verhinderte das
  Schließen, solange #9 offen war — Redmines eigene Closable-Logik, keine
  Rechteänderung. → Neue Regel G11 unten: erst eigene Daten prüfen (offene
  Blocker), bevor eine externe Ursache/Regression vermutet wird.
- **G6 sagte nur „verifizieren", nicht *wie* und *mit welcher Tiefe*.**
  In der Praxis entstand ein klares Muster (Unit → Fake-Verbindung →
  Realtest), das aber nirgends stand und deshalb bei jedem Ticket neu
  erfunden wurde. → Abschnitt 4.4 „Testkonzept" ergänzt.
- **Kein Umgang mit im Reallauf gefundenen Bugs beschrieben.** #21/#22
  entstanden spontan aus Ticket #15 heraus; das lief gut (eigenes Ticket,
  eigener Branch, eigener MR), aber das Muster „Realtest deckt Bug auf →
  sofort eigenes Fehler-Ticket, nicht im laufenden Ticket mit erledigen"
  stand nirgends explizit. → in 4.4 festgehalten.

### Zweite Retrospektive (nach M3/M4, 2026-07-20)

Datengrundlage: Tickets #29–#48 (M3 Korrelation+Bericht, M4 EXE-Build),
darunter drei rein aus Realtests entstandene Zusatztickets (#44, #45,
#46/#47/#48 als zusammenhängende Kette) und ein Ticket, das durch direktes
Nutzerfeedback auf ein bereits gemergtes Ticket entstand.

#### Hat sich bewährt (unverändert weiterführen)

- **Parallele Hintergrund-Agenten mit knapper, vollständiger Auftragskapselung
  funktionieren zuverlässig über mehrere Tickets hinweg** (#30–#48 liefen
  überwiegend als eigenständige Agent-Läufe). Voraussetzung: der Auftrag
  enthält Ticket-Text, Datei-Fundstellen, Regelverweise (G-Nummern) und
  eine explizite Randbedingung „bei echter Rückfrage: Ticket auf
  Rückfrage, sonst eigenständig entscheiden" — dann kommt kaum
  Rückkopplungsbedarf zum koordinierenden Agenten auf.
- **Ein durch Realtest entdecktes Architektur-Loch wird wie ein
  Realtest-Bug behandelt (4.4), nicht heimlich mitgeflickt:** Ticket #32
  (Nuitka-Build) deckte auf, dass Assistent und Tray nie zu einem
  laufenden GUI-Programm verdrahtet waren (nur die Konsolenversion
  startete). Statt das im laufenden Build-Ticket zu reparieren, entstand
  sofort Ticket #44 mit `blocks`-Relation zum abhängigen Ticket #33 (der
  Smoke-Test brauchte genau diese Verdrahtung) — dieselbe Disziplin wie
  bei reinen Bugs, jetzt auch für fehlende Funktionalität bestätigt.
- **Root-Cause-Eingrenzung durch systematisches Ausschlussverfahren
  verhindert sinnlose Fixes gegen ein Nicht-Problem:** Beim „Tray-Icon
  erscheint nicht"-Befund (→ Ticket #34/Bericht) wurde in klaren Schritten
  eingegrenzt: Direktstart ohne Nuitka zeigt denselben Fehler (nicht
  build-spezifisch) → ein Projekt-unabhängiges pystray-Minimalbeispiel
  zeigt denselben Fehler (nicht code-spezifisch) → `explorer.exe`-Neustart
  ändert nichts (naheliegende Hypothese widerlegt, nicht nur angenommen)
  → direkter Win32-API-Test (`Shell_NotifyIcon` liefert `FALSE`) bestätigt
  einen echten Systemzustand außerhalb des Codes. Ergebnis: **kein**
  Fehler-Ticket gegen den eigenen Code angelegt, weil keins nötig war —
  stattdessen ein Befund-Bericht. Die Reihenfolge „unwahrscheinlichste
  eigene Ursache zuletzt ausschließen, externe Systemursache erst danach
  behaupten" ist derselbe Grundgedanke wie G11, hier erstmals bei einem
  Darstellungs- statt einem Redmine/GitLab-Verhalten angewendet.
- **Nutzerfeedback auf ein Symptom kann zu Recht eine Architekturregel
  statt nur einen Bugfix auslösen:** Aus der Beobachtung „Tray-Icon ist
  auf diesem System nicht sichtbar" entstand nicht nur ein Befund-Bericht,
  sondern (Ticket #47, direkte Vorgabe Jörg) die Grundsatzentscheidung
  „es muss immer ein Fenster geben, das Tray-Icon wird optional" — weil
  die Tragweite über das Einzelsymptom hinausging (mögliches Risiko auch
  auf dem realen Zielsystem, Laien-Nutzer ohne Fernwartung). Die
  Unterscheidung „ist das nur mein Symptom oder ein grundsätzliches
  Robustheitsproblem" lohnt sich als bewusste Zwischenfrage, bevor ein
  Ticket geschrieben wird.
- **Folgeticket mit `precedes`-Beziehung statt gleichzeitiger Bearbeitung
  verhindert Merge-Konflikte durch parallele Agenten auf denselben
  Dateien:** Ticket #47 (Architekturänderung an `gui.py`/`tray.py`) wurde
  bewusst erst gestartet, nachdem #46 (kleinerer Fix an denselben Dateien)
  bereits gemergt war — mit `precedes`-Relation von vornherein gesetzt,
  statt beide Agent-Läufe gleichzeitig laufen zu lassen und hinterher zu
  koordinieren.

#### Muss angepasst werden (Vorfälle in dieser Session, konkret)

- **Ein Subagent kann durch ein Session-/Nutzungslimit mitten in der
  Arbeit abbrechen — der Zwischenstand blieb aber vollständig
  rekonstruierbar.** Bei Ticket #48 endete der bearbeitende Agent mit
  `status: failed` (API-Nutzungslimit) exakt während des abschließenden
  Realtests. Branch war angelegt, Code lag vollständig, aber uncommitted,
  im Arbeitsverzeichnis; Tests liefen bereits grün. Der koordinierende
  Agent konnte den Stand vollständig übernehmen (Diff gegenlesen, G10-
  Review nachholen, Realtest fortsetzen, committen/mergen/Ticket
  abschließen), **weil nichts nur im Kontext des abgebrochenen Agenten
  existierte** — alles war entweder im Dateisystem oder in der Git-
  Historie sichtbar. → Lehre: Zwischenstände dürfen sich nie auf
  „der Agent hat es sich schon gemerkt" verlassen; solange Branch +
  Working-Tree-Diff + (ggf.) eine Zwischennotiz im Ticket den Stand
  vollständig tragen, ist ein Abbruch verkraftbar und kein Datenverlust.
- **Automatisierte GUI-Realtests dürfen den Fokus/die Eingabe des
  arbeitenden Menschen nicht stören.** Beim Realtest von Ticket #48 wurde
  zunächst `SetForegroundWindow` genutzt, um ein Testfenster für die
  Win32-Verifikation in den Vordergrund zu holen — das riss dem Nutzer
  sein gerade sichtbares Arbeitsfenster weg. Sofort korrigiert auf eine
  fokus-neutrale Methode (Tk-Widget-`.invoke()` direkt im GUI-Thread des
  zu testenden Programms aufgerufen, kein Cursor-/Fokuswechsel). → Neue
  Ergänzung zu G6/4.4 unten: reale GUI-Tests dürfen die aktive
  Nutzer-Sitzung nicht sichtbar stören; wo ein Fenster testbedingt kurz
  entstehen muss, ohne Fokusraub arbeiten.
- **`SendMessage`/`PostMessage` mit `BM_CLICK` bzw. `WM_LBUTTONDOWN/UP`
  gegen Fensterkoordinaten funktioniert bei tkinter-Widgets unter Windows
  nicht zuverlässig** (getestet an `tk.Button` in Ticket #48) — Tcl/Tk
  verarbeitet Eingaben über eine eigene Ereignisschleife, native
  Win32-Button-Notifications kommen dort nicht an. Funktionierender Ersatz
  für tkinter-GUI-Realtests: das Ziel-Widget-Objekt direkt ansprechen
  (`widget.invoke()` für Buttons, `widget.insert()`/`.delete()` für
  Entry-Felder), im GUI-Thread über `fenster.after(0, fn)` ausgeführt und
  per `threading.Event` synchron abgewartet, da tkinter nicht thread-sicher
  von außen aufgerufen werden darf.
- **Testartefakte können wie echte Bugs aussehen, wenn mehrere eigene
  Testläufe unkoordiniert parallel laufen.** Bei der Verifikation von
  Ticket #48 erzeugten zwei nacheinander gestartete, nicht sauber beendete
  eigene Testskript-Läufe (einer davon nach dem Fokus-Vorfall abrupt per
  `Stop-Process -Force` beendet) zeitweise doppelte Messwerte in der
  lokalen Entwicklungsdatenbank — auf den ersten Blick ein Verdacht gegen
  die neu geschriebene Umschalt-Logik selbst. Erst eine genaue
  Zeitstempel-/`rowid`-Analyse (Reihenfolge der Einträge, Deckung mit den
  bekannten Startzeiten der eigenen Testläufe) klärte, dass es sich um ein
  Test-Artefakt handelte, nicht um einen Fehler im geprüften Code. → Lehre:
  vor einem Bug-Ticket aus einem Realtest-Befund prüfen, ob der Testaufbau
  selbst (parallele/nicht sauber beendete eigene Prozesse) die Ursache sein
  könnte — dieselbe Grundregel wie G11, hier auf die eigene Testumgebung
  statt auf Redmine/GitLab-Zustand angewendet.

---

## 1. Verifizierte Bestandsaufnahme (Stand 2026-07-18)

Alle Angaben getestet am realen System. Testidentität: `nutzer-agent`
(Redmine-User 6, Rolle „KI-Agent"; GitLab-User 9, Maintainer via Gruppen
`tools` und `bare-metal`).

### 1.1 Redmine — verfügbare Bausteine

**Aktivierte Module:** issue_tracking, time_tracking, news, documents,
files, wiki, repository, boards, calendar, gantt.
**Tracker:** Fehler (1), Feature (2), Unterstützung (3).
**Status:** Neu (1), In Bearbeitung (2), Gelöst (3), Feedback (4),
Erledigt (5, geschlossen), Abgewiesen (6, geschlossen), Rückfrage (7).
**Prioritäten:** Niedrig, Normal (Default), Hoch, Dringend, Sofort.

### 1.2 Redmine — Rechtematrix der Rolle „KI-Agent" (getestet)

| Aktion | Ergebnis | Autonomie-Bewertung |
|---|---|---|
| Tickets lesen/anlegen/bearbeiten/Status | ✓ | voller Ticketfluss; **seit v2.1 inkl. aller Statusübergänge** (Vollmatrix; Restlücke: Rückfrage→Erledigt/Abgewiesen fehlt — Umweg über Gelöst/Feedback existiert) |
| Ticket löschen | ✗ 403 | **bewusst so belassen** (Entscheidung 2026-07-18) — Journal-Historie ist die Kontrollgrundlage; „Abgewiesen" ersetzt Löschen |
| Unteraufgaben (`parent_issue_id`) | ✓ seit 2026-07-18, **real getestet 2026-07-19** | Vollautonomie-Erweiterung (Admin-Claude auf Jörgs Anweisung); Epic-Muster (4.1) nutzt das aktiv |
| Ticket-Beziehungen (precedes/blocks) | ✓ seit 2026-07-18 | Gantt-Abhängigkeitsgraph aktiv gepflegt (4.1/G7) |
| Wiki lesen/schreiben | ✓ | Entscheidungs-Doku autonom pflegbar |
| Wiki löschen | ✗ 403 | unkritisch |
| Versionen (Meilensteine) anlegen/pflegen | ✓ seit 2026-07-18 | Agent legt Meilensteine selbst an (M1–M5 vorhanden) |
| Foren, Zeitbuchung (`time_entries`) | ✗ 403 (real getestet 2026-07-20) | formale Zeiterfassung für Agentenbetrieb nicht vorgesehen; **Ersatz:** realer Aufwand wird als Text in der Abschlussnotiz nachgetragen (G14), nicht über das native `spent_hours`-Feld |
| Zeitschätzung (`estimated_hours` am Issue) | ✓ real getestet 2026-07-20 | Pflichtfeld beim Ticketanlegen (4.1/G14) — anderes Feld als Zeitbuchung, nicht von der 403-Sperre betroffen |
| Projekt anlegen/konfigurieren/Mitglieder | ✗ 403 | Setup bleibt strukturell menschlich (oder Admin-Agent) |

**Falle:** Ohne Projektmitgliedschaft kann der Agent in einem öffentlichen
Projekt Tickets anlegen, aber nicht bearbeiten. Mitgliedschaft „KI-Agent"
ist Pflichtbestandteil des Setups.

### 1.3 GitLab — verfügbare Bausteine

| Feature | Zustand | Nutzung |
|---|---|---|
| Issues | disabled (bewusst) | Redmine ist alleinige Ticket-Quelle |
| Merge Requests | enabled | Arbeits- und Dokumentationsartefakt |
| Redmine-Integration | aktiv | `refs #id` in Commits wird verlinkt |
| Wiki | enabled | Agenten-Handbuch, technische Doku |
| CI/Builds | enabled, **keine Runner** | Pipelines nicht nutzbar — **Selbstverifikation lokal ist Pflicht** (G6) |
| Releases/Packages | enabled | für EXE-Releases (Meilenstein 4) |

**Branch-Schutz `main` (seit Bootstrap-Push automatisch):** push:
Maintainers, merge: Maintainers. Da `nutzer-agent` Maintainer ist, kann der
Agent technisch auf `main` pushen und MRs mergen. **Für das Autonomie-Ziel
ist genau dieser Zustand richtig** — er wird beibehalten (bewusste
Abkehr von der Pilot-Konfiguration `luft-analyse`, wo der Agent technisch
vom Merge ausgeschlossen war). Direkte `main`-Pushes bleiben trotzdem per
Regel verboten (G3) — nicht als menschliches Gate, sondern wegen
Nachvollziehbarkeit: jede Änderung läuft über einen MR.

**Feature-Branches bleiben nach dem Merge dauerhaft erhalten (G12,
2026-07-19):** Kein automatisches Löschen des Source-Branch beim Mergen
(`remove_source_branch: false`), damit jedes „Erledigt"-Ticket auf einen
real existierenden, auscheckbaren Branch verweist — nicht nur auf einen
MR-Datensatz. Grund: FDA-/Luftfahrt-/MIL-Norm-artige Nachvollziehbarkeit
(Vorgabe Jörg), die auch Monate später noch funktionieren muss, nicht nur
solange der MR-Datensatz zufällig unverändert bleibt.

---

## 2. Arbeitsteilung: Was liegt wo — vier Ebenen, vier Zwecke

Vier Ablageorte, bewusst nach **Zweck und Zielgruppe** getrennt, nicht nach
Bequemlichkeit. Jeder Ort hat eine andere Lebensdauer und einen anderen
Leser im Blick — Verwechslung führt zu Redundanz oder zu totem Wissen an
der falschen Stelle.

| Ebene | Zweck | Zielgruppe | Aktualisierungsanlass |
|---|---|---|---|
| **Repo `Docs/`** | Verbindliche fachliche/technische Spezifikation und Session-Berichte | Entwickler (Mensch + Agent), versioniert mit dem Code | Bei jeder inhaltlichen Änderung der Spezifikation; Berichte bei besonderen Vorfällen (siehe Regressionsbericht 2026-07-19) |
| **Redmine-Wiki** | Planungs-/Entscheidungs-Log dieses Projekts: was wurde wann entschieden und warum | Jörg (Kontrolle/Nachvollzug) + künftige Agent-Sessions | Nach jedem abgeschlossenen Meilenstein (G8); bei jeder Entscheidung mit Tragweite über ein Einzelticket hinaus |
| **GitLab-Wiki** | Technisches Agenten-Handbuch: wie arbeitet man *in diesem Repo* (Branch-Namen, Testbefehle, Eigenheiten) | Jeder Agent, der dieses Repo per `git clone` frisch aufmacht — auch ohne Redmine-Zugriff | Wenn sich etwas an der technischen Arbeitsweise selbst ändert (neue Testbefehle, neue Eigenheiten wie `--ssl-no-revoke`) — **bisher in diesem Projekt noch nicht angelegt, siehe Lücke unten** |
| **DokuWiki wiki.example.invalid** | Projektübergreifendes, quasi-öffentliches Gedächtnis über Sessions/Rechner/Zeit hinweg | Jörg + jeder künftige Agent auf jedem System, nicht nur diesem Repo | **Nur an zwei Zeitpunkten** (siehe unten) — nie laufend |

### DokuWiki: nur an zwei Zeitpunkten (Vorgabe Jörg 2026-07-19)

1. **Vor Projektbeginn** — zum Vordenken, bevor das Projekt ins Leben
   gerufen wird (Konzeptideen, Architekturentscheidungen, die über dieses
   eine Repo hinaus relevant sind, z. B. „soll das ein eigener Redmine-
   Pilot werden?"). Für `fritzboxanalyse` bereits geschehen
   (`admin:gitserver:redmine:konzept` als Vorlage, hier als Pilot 2
   erprobt).
2. **Nach nennenswertem Baustand** — um das Projekt „quasi-öffentlich" in
   seiner Existenz zu beschreiben (kurzer Eintrag in
   `claude:memory:projekte`, optional eigene Detailseite
   `claude:projekte:fritzboxanalyse:start`), **nicht** um laufenden
   Fortschritt zu spiegeln. Vorgabe seit v2 unverändert: „nur bei Abschluss
   großer Meilensteine" — nach dieser Retrospektive konkretisiert auf
   „Projektstart (Vordenken)" und „danach je abgeschlossenem Meilenstein,
   nicht öfter".
   **Nicht** für: einzelne Tickets, Zwischenstände, technische
   Details, die nur für Agenten in diesem Repo relevant sind (die gehören
   ins GitLab-Wiki).

### Rangfolge bei Widersprüchen

Repo-`Docs/` > Redmine-Wiki > GitLab-Wiki > DokuWiki, **für
Projektinhalte**. Für Infrastruktur-/Verhaltensregeln (Git-Workflow,
Credentials, Systeminfos, projektübergreifende Vorgaben) bleibt das
DokuWiki autoritativ — diese Rangfolge gilt nur für den Inhalt *dieses*
Projekts.

### Lücke, die diese Retrospektive aufdeckt

Das GitLab-Wiki für `tools/fritzboxanalyse` wurde bisher **nicht
angelegt**, obwohl Abschnitt 1.3 es als vorgesehenen Ort für das
„Agenten-Handbuch" nennt — technisches Wissen (`--ssl-no-revoke` nötig,
Envvar-Neueinlesung, Testbefehle) liegt bislang nur in Abschnitt 7 dieses
Dokuments. Für ein Repo, das *nur* über `git clone` ohne Redmine-Zugriff
geöffnet wird, fehlt dieses Wissen dort komplett. → als Punkt 9 unten
aufgenommen.

---

## 3. Betriebsmodell: Der Agent führt sich selbst über Redmine

Redmine ist der **Auftragsspeicher und das Gedächtnis über Sessions hinweg**.
Der Dauerauftrag an den Agenten lautet sinngemäß „arbeite am Projekt weiter" —
alles Weitere holt sich der Agent selbst:

1. **Session-Start:** Offene Tickets abfragen
   (`GET /issues.json?project_id=<id>&status_id=open&sort=priority:desc`).
2. **Priorisierung:** (a) „Feedback" (Antwort des Auftraggebers liegt vor) →
   (b) „In Bearbeitung" (eigene angefangene Arbeit) → (c) „Neu" nach
   Priorität → (d) wenn nichts offen: nächsten Meilenstein in Tickets
   herunterbrechen (Selbstplanung, siehe 4.1).
3. **Lokalen Zustand prüfen:** `git status`, aktueller Branch, ggf.
   liegengebliebene Arbeit aus voriger Session erkennen und im zugehörigen
   Ticket nachdokumentieren, bevor Neues begonnen wird.
4. **Arbeiten** nach dem Workflow in Abschnitt 4.
5. **Session-Ende:** Kein Ticket in undokumentiertem Zwischenzustand
   hinterlassen — Stand als Notiz ins Ticket (was fertig, was offen, was
   der nächste Schritt ist). Die nächste Session (auch eine andere
   Agenteninstanz) muss allein aus Redmine + Repo weiterarbeiten können.

„Rückfrage"-Tickets blockieren nur sich selbst, nie das Projekt: der Agent
stellt die Frage präzise ins Ticket, weist es Jörg zu und arbeitet am
nächsten Ticket weiter.

---

## 4. Arbeits-Workflow

### 4.1 Selbstplanung

Der Agent zerlegt Meilensteine (aus dem Projektkonzept, hier
`Docs/KONZEPT.md` §8) eigenständig in atomare Tickets. Jedes Ticket enthält:

- **Ziel** (ein Satz, Prüfformel wie bei Commits: „Wenn erledigt, dann ___")
- **Akzeptanzkriterien** (prüfbar formuliert — der Agent testet später
  exakt dagegen)
- **Tracker** passend (Fehler/Feature/Unterstützung), **Version**
  (Meilenstein) sofern vorhanden, Priorität.
- **Abhängigkeiten als Redmine-Beziehungen** (Vorgabe Jörg 2026-07-18):
  Jedes Ticket erhält seine Abhängigkeiten explizit als Beziehung —
  `folgt auf`/`geht voraus` (precedes) für Reihenfolgen, `blockiert`
  (blocks) für harte Voraussetzungen (z. B. `[MENSCH]`-Zuarbeit). Dadurch
  zeigt das **Gantt-Diagramm** den Abhängigkeitsgraphen, und es ist auf
  einen Blick erkennbar, welche Tickets **parallel oder alternativ**
  bearbeitet werden können. Der Agent plant Meilensteine als Graph, nicht
  als Liste. *(Rollenrecht seit 2026-07-18 aktiv; der frühere Text-Behelf
  „Abhaengig von: #nr" ist nur noch Fallback für fremde Instanzen ohne
  dieses Recht.)*
- **Zeitschätzung als Pflichtfeld beim Anlegen** (G14, Vorgabe Jörg
  2026-07-20): Jedes Ticket bekommt eine Schätzung im Redmine-Feld
  `estimated_hours` (API-seitig für die KI-Agent-Rolle beschreibbar,
  verifiziert 2026-07-20 — zu unterscheiden von `time_entries`/
  Zeitbuchung, die weiterhin 403 liefert, siehe 1.2 und G14). Bei Epics
  (siehe unten) bleibt das eine Bandbreite als Text, kein erzwungener
  Punktwert.
- Bei physischen Arbeitsschritten: Zuweisung an Jörg + Kennzeichnung
  `[MENSCH]` im Titel; benötigte Vorleistungen des Agenten (z. B. „Tool als
  EXE bereitstellen") als eigene Agent-Tickets davor.

**Epic-Muster für Vorausplanung über mehrere Meilensteine (Vorgabe Jörg
2026-07-19):** Plant der Agent nicht nur den nächsten Schritt, sondern so
weit wie zum aktuellen Zeitpunkt möglich bis zum Projektziel voraus,
entstehen zwangsläufig Punkte, deren Umfang erst nach einem noch
ausstehenden Ereignis feststeht (Beispiel: Schwellwert-Nachjustierung
nach einem Feldtest, dessen Befund noch nicht vorliegt). Für solche Punkte
gilt:

- Ein **grobes Sammelticket** anlegen (Tracker „Unterstützung", `parent`
  frei), das die Aufgabe so präzise wie zu diesem Zeitpunkt möglich
  beschreibt, aber **explizit als grob kennzeichnet** — nicht so tun, als
  wäre der Umfang schon bekannt (Verstoß gegen G9 „ehrliches Scheitern"
  wäre eine vorgetäuschte Präzision).
- **Unterrichtsprinzip statt Verstecken:** Sobald die Details bekannt sind
  (hier: nach dem auslösenden Ereignis), wird das Sammelticket per
  `parent_issue_id` zum Elternticket („Epic"), und die konkreten
  Arbeitsschritte entstehen als eigene Kind-Tickets darunter — dieselbe
  Selbstplanung wie in 4.1, nur zeitlich verzögert, wenn genug bekannt
  ist. Redmine zeigt die Kind-Tickets im Elternticket automatisch als
  Unteraufgabenliste.
- **Verwandte, thematisch zusammengehörige Einzeltickets** (z. B. mehrere
  bereits konkret geplante Abschlussdokumentations-Tickets) können
  ebenfalls unter ein gemeinsames Epic gehängt werden, auch wenn sie
  selbst schon fein genug sind — das Epic dient dann der Übersicht, nicht
  der Verzögerung.
- **Zeitschätzungen für Epics sind Bandbreiten, keine Punktwerte** (z. B.
  „6–12h, Umfang hängt vom Feldtest-Befund ab") — eine erzwungene
  Einzelzahl wäre unehrlich genauer, als der Kenntnisstand hergibt.

### 4.2 Statusmodell

```
Neu ─> In Bearbeitung ─> Gelöst ─────────> Erledigt
 │           │           (MR erstellt,      (nach Merge + bestandener
 │           │            Selbstprüfung      Endverifikation — durch
 │           │            läuft)             den Agenten selbst)
 │           └─> Rückfrage (nur echte Auftraggeber-Entscheidungen;
 │                blockiert nur dieses Ticket)
 └─> Abgewiesen (verworfen, mit Begründung — ersetzt Löschen)
```

„Feedback" ist der Rückkanal des Auftraggebers: Jörg kann jederzeit ein
Ticket auf „Feedback" setzen und kommentieren (Kurskorrektur, Einspruch,
neue Info) — solche Tickets haben in der nächsten Session Vorrang.

### 4.3 Verbindliche Grundregeln (G)

- **G1 — Ticket zuerst:** Keine Implementierung ohne Ticket. Plan als erste
  Notiz ins Ticket, Status „In Bearbeitung".
- **G2 — Branch pro Ticket:** `feature/<nr>-<kurzname>` bzw.
  `fix/<nr>-<kurzname>` (Doku-Änderungen: `doku/<kurzname>`). Atomare
  Commits, Message mit `refs #<nr>`. **Der Branch wird nach dem Merge
  nicht gelöscht** (siehe G12) — beim Anlegen des MR deshalb
  `remove_source_branch: false` setzen, nicht den GitLab-Default
  übernehmen.
- **G3 — Kein direkter `main`-Push, ausnahmslos.** Jede Änderung läuft über
  einen MR — wegen Nachvollziehbarkeit und Audit, nicht als Freigabe-Gate.
  Gilt **für jede Datei ohne Ausnahme**, auch für Berichte, Konzepte,
  einzelne Zeilen — „ist ja nur Doku" ist **keine** Ausnahme (Verstoß
  real passiert am 2026-07-19, siehe 0a). Der Branch-Schutz verhindert das
  technisch nicht (Maintainer dürfen pushen) — es ist reine
  Selbstdisziplin, deshalb vor jedem `git push` aktiv `git branch
  --show-current` prüfen. (Einzige historische Ausnahme: der
  Bootstrap-Commit, explizit von Jörg angewiesen.)
- **G4 — Selbst-Merge nur nach bestandener Selbstverifikation:** Der Agent
  merged seinen MR selbst, **nachdem** (a) alle Akzeptanzkriterien des
  Tickets gegen das reale System geprüft wurden, (b) die Testnachweise in
  der MR-Beschreibung dokumentiert sind (Befehle + tatsächliche Ausgaben,
  nicht Behauptungen), (c) der Stand der 5 obersten Gebote genügt
  (insbesondere: Befund von Hypothese getrennt, nichts geschönt). Nach dem
  Merge: MR-URL + Ergebnis als Abschlussnotiz ins Ticket, Status „Erledigt".
- **G5 — Rückfrage nur für Auftraggeber-Entscheidungen:** Scope-/Ziel-
  Änderungen, Geld, Zugriffe auf externe Systeme Dritter,
  Sicherheits-Grundsatzfragen, physische Schritte. Alles andere entscheidet
  der Agent selbst und dokumentiert die Entscheidung (im Ticket; bei
  Tragweite über das Einzelticket hinaus zusätzlich im Redmine-Wiki).
- **G6 — Verifikation ist nicht delegierbar:** Es gibt keine CI — jeder
  Testlauf ist lokal auszuführen und mit echter Ausgabe zu belegen. Ohne
  ausgeführten Nachweis kein Merge, kein „Erledigt". Bei Software mit
  Systemkontakt (hier: TR-064 gegen echte FritzBox) zählt nur der Test gegen
  das reale System als Endverifikation; reine Unit-Tests genügen für
  Zwischenschritte.
- **G7 — Abhängigkeiten pflegen:** Ticket-Abhängigkeiten sind Pflichtangabe
  und werden als Redmine-Beziehungen gesetzt (Gantt-sichtbar, siehe 4.1).
  Zusätzliche fachliche Querverweise über `#<nr>` im Text.
- **G8 — Wiki-Pflege:** Ticketübergreifende Entscheidungen fasst der Agent
  im Redmine-Wiki zusammen (Textile-Syntax); je Meilenstein ein
  Abschluss-Eintrag („Meilenstein-Log").
- **G9 — Ehrliches Scheitern:** Kommt der Agent nicht weiter (Kriterien
  unerfüllbar, Widerspruch im Konzept), wird das Ticket **nicht** leise
  umgedeutet — Befund dokumentieren, Ticket auf „Rückfrage" (wenn
  Auftraggeber-Entscheidung nötig) oder Konzept-Korrektur als eigenes
  Ticket vorschlagen.
- **G10 — Rollenwechsel-Selbstreview (Vorgabe Jörg 2026-07-18):** Da der
  Agent selbst merged, ersetzt er den fehlenden menschlichen Reviewer durch
  einen **bewussten Perspektivwechsel**: Vor jedem Selbst-Merge begutachtet
  er den fertigen MR-Diff noch einmal ausdrücklich **aus Reviewer-Sicht** —
  nicht als Autor („was wollte ich bauen"), sondern als kritischer Prüfer
  („was ist hier falsch, unvollständig, gegen die Akzeptanzkriterien oder
  das Regelwerk?"). Das Ergebnis (Befunde oder ausdrücklich „keine
  Befunde") wird in der MR-Beschreibung bzw. als MR-Kommentar festgehalten;
  Mängel werden vor dem Merge behoben. Bei besonders kritischen Änderungen
  (Messlogik, Sicherheit, Datenbank-Schema) darf der Agent zusätzlich eine
  getrennte Agenteninstanz/zweite Rollenidentität für das Review
  heranziehen, sobald eine solche eingerichtet ist.
- **G11 — Eigene Daten vor externer Ursache (Vorgabe aus Vorfall
  2026-07-19):** Verhält sich Redmine/GitLab unerwartet (Statuswechsel
  wirkungslos, Aktion blockiert, Recht scheint zu fehlen), wird **zuerst**
  geprüft, ob die Ursache in den eigenen, kürzlich gesetzten Daten liegt
  (offene `blocks`-Relationen, eigene Statuswechsel, eigene
  Rechteanfragen) — erst wenn das ausgeschlossen ist, wird eine externe
  Ursache (Systemänderung, Regression, fremder Eingriff) vermutet und ggf.
  gemeldet. Konkret bei blockierten Statuswechseln: `GET
  /issues/:id/relations.json` auf offene `blocks`-Relationen prüfen, bevor
  ein Bericht über eine vermutete Regression geschrieben wird.
- **G12 — Lückenlose Code-Traceability, dauerhaft (Vorgabe Jörg
  2026-07-19, Vorbild FDA/Luftfahrt/MIL-Norm-Entwicklungsprozesse):** Jedes
  „Erledigt"-Ticket muss dauerhaft und ohne manuellen Zwischenschritt auf
  den Code zurückverfolgbar sein, der es umgesetzt hat — nicht nur zum
  Merge-Zeitpunkt, sondern **auch Monate später noch**. Konkret:
  - **Feature-Branches werden nach dem Merge nie gelöscht.** Beim Anlegen
    jedes MR `remove_source_branch: false` setzen (siehe G2). Das
    GitLab-Standardverhalten (`remove_source_branch: true`) ist hierfür
    **falsch** und wurde bis 2026-07-19 fälschlich verwendet — die
    dadurch gelöschten 18 historischen Branches wurden nachträglich aus
    den in den MR-Datensätzen erhaltenen Commit-SHAs wiederhergestellt
    (`POST /repository/branches?branch=<name>&ref=<sha>`); seitdem
    gelöschte Branches sind so **nicht mehr grundsätzlich verloren**,
    solange der zugehörige MR-Datensatz existiert — aber verlassen sollte
    sich niemand darauf, deshalb die Regel „nie löschen" statt „bei Bedarf
    reparieren".
  - **Jede Abschlussnotiz eines Tickets enthält einen direkten,
    klickbaren Link auf den Feature-Branch** (`https://gitserver.example.invalid/tools/
    fritzboxanalyse/-/tree/<branchname>`), nicht nur eine MR-Nummer als
    Text. Die MR-Nummer/-URL bleibt zusätzlich sinnvoll (zeigt Diff,
    Review-Notizen, Selbstreview-Text), ersetzt aber nicht den
    Branch-Link, da ein MR-Datensatz für sich genommen kein git-Objekt
    ist, das man auschecken kann.
  - **Automatische Redmine-Changesets** (Commits direkt im Ticket
    sichtbar, nicht nur über die manuelle Notiz) sind das technisch
    sauberste Ziel, brauchen aber eine einmalige Admin-Konfiguration
    außerhalb der Rechte des Agenten (Redmine-Repository-Objekt, siehe
    `SETUP_Redmine_GitLab_Konfiguration.md` Abschnitt 3) — bis dahin ist
    der manuelle Branch-Link in der Ticketnotiz die verbindliche
    Mindestanforderung, kein Ersatz für das Automatisierungsziel.
  - **Der komplette Workflow (Branch anlegen, bearbeiten, MR erstellen,
    selbst mergen) bleibt vollautomatisch und eigenständig** (Leitprinzip
    Abschnitt 0) — G12 ändert nichts an der Autonomie, sondern nur daran,
    dass der entstandene Zustand dauerhaft nachvollziehbar bleibt, statt
    nach dem Merge zu verschwinden.
- **G13 — Traceability in beide Richtungen (Vorgabe Jörg 2026-07-20):**
  G12 deckt bisher nur die Richtung Ticket → Branch ab (Abschlussnotiz
  verlinkt den Branch). Für lückenlose Nachvollziehbarkeit muss auch die
  Gegenrichtung funktionieren — von einem Branch/MR/Commit in GitLab
  zurück zum Ticket in Redmine, ohne dass jemand raten oder in einer
  externen Liste nachschlagen muss:
  - **Branch-Namenskonvention ist bereits ausreichend** (G2:
    `feature/<nr>-<kurzname>`, `fix/<nr>-<kurzname>`), solange sie
    ausnahmslos eingehalten wird — die Ticketnummer im Branch-Namen ist
    der primäre Rückweg und funktioniert auch offline/ohne API-Zugriff.
  - **Jeder Commit trägt `refs #<nr>`** (G2) — das aktiviert Redmines
    Repository-Integration (sobald das Redmine-Repository-Objekt
    eingerichtet ist, siehe G12/Abschnitt 6 Punkt „Automatische
    Redmine-Changesets") und macht den Commit im Ticket selbst sichtbar,
    nicht nur umgekehrt.
  - **Jede MR-Beschreibung nennt die Ticketnummer explizit** (zusätzlich
    zur automatischen GitLab-Redmine-Verlinkung über `refs #<nr>` in
    Commits), damit ein MR auch ohne funktionierende Integration oder bei
    reinem GitLab-Zugriff (kein Redmine-Login) einem Ticket zuordenbar
    bleibt.
  - Damit ist die Traceability-Kette **in beide Richtungen geschlossen**:
    Redmine-Ticket → Abschlussnotiz → Branch-Link (G12) **und**
    GitLab-Branch/MR/Commit → Ticketnummer im Namen/in `refs #<nr>`/in der
    MR-Beschreibung → Redmine-Ticket (G13). Kein zusätzliches Tooling
    nötig — beide Richtungen ergeben sich aus konsequent eingehaltener
    Namens-/Verweiskonvention, nicht aus einer separaten Datenbank.
- **G14 — Zeitschätzung und realer Aufwand (Vorgabe Jörg 2026-07-20):**
  Damit aus abgeschlossenen Tickets gelernt werden kann (Schätzung vs.
  Realität), gilt für jedes Ticket:
  - **Beim Anlegen:** `estimated_hours` wird gesetzt (API-seitig für die
    KI-Agent-Rolle beschreibbar, real getestet 2026-07-20 — POST/PUT auf
    `issues.json` mit `estimated_hours` liefert 200/201). Bei Epics (4.1)
    bleibt es eine Bandbreite als Text in der Beschreibung, kein
    Punktwert.
  - **Bei Abschluss:** Der reale Aufwand wird in der Abschlussnotiz
    (G4/G12) als Text nachgetragen, z. B. „Realer Aufwand: ca. 2,5h
    (geschätzt: 3h)". **Nicht** über Redmines native Zeitbuchung
    (`time_entries`/`spent_hours`) — dieser Endpunkt liefert für die
    KI-Agent-Rolle 403 (real getestet 2026-07-20, siehe 1.2); eine
    Rechteerweiterung dafür ist nicht beantragt, da der Textvermerk für
    den Lernzweck ausreicht und keine zusätzliche Admin-Konfiguration
    braucht.
  - **Lernzweck:** Größere, wiederkehrende Abweichungen zwischen Schätzung
    und realem Aufwand gehören — analog zu G8 — bei Tragweite über ein
    Einzelticket hinaus ins Redmine-Wiki (z. B. „Tickets mit
    TR-064-Realtest dauern im Schnitt Faktor X länger als geschätzt").
- **G15 — Reale GUI-Tests dürfen die aktive Nutzer-Sitzung nicht stören
  (Vorfall 2026-07-20, siehe 0a):** Automatisierte Verifikation gegen ein
  echtes GUI-Fenster (Pflicht bei GUI-Tickets, siehe 4.4 Stufe 4) darf dem
  Menschen, der parallel am selben System arbeitet, nicht sichtbar in die
  Quere kommen. Konkret verboten: `SetForegroundWindow` oder andere Wege,
  ein Testfenster gewaltsam vor die aktuell sichtbare Arbeit des Nutzers
  zu holen; echte Cursor-Bewegung/Maus-Klicks (`SetCursorPos`+
  `mouse_event`) auf Bildschirmkoordinaten, die zufällig über anderen
  Fenstern liegen können. Stattdessen: Ziel-Widgets direkt ansprechen
  (siehe 4.4 für das konkrete tkinter-Verfahren), Fensterinteraktion ohne
  Fokuswechsel. Ein Testfenster darf technisch bedingt kurz entstehen
  (z. B. `tk.Tk()` erzeugt zwangsläufig ein reales Fenster), aber ohne den
  Fokus/die Eingabesitzung des Menschen zu übernehmen.

### 4.4 Testkonzept: Erzeugen, Ausführen, Beurteilen

Testarbeit ist Teil jedes Tickets, nicht ein separater Schritt danach.
Drei Stufen, aufsteigend in Kosten und Aussagekraft — welche Stufen ein
Ticket braucht, hängt vom Akzeptanzkriterium ab, nicht von Bequemlichkeit:

1. **Unit-Tests (immer, jedes Ticket mit Code-Änderung).** Reine Logik
   ohne externe Abhängigkeit (z. B. `ereignisse.py`, `tray.py`s
   `TrayZustand`, `einrichtung.py`s `AssistentZustand`). Bewährtes Muster
   aus M1/M2: Fachlogik konsequent von GUI/IO trennen (State-Klassen mit
   injizierbarer Zeit-/Verbinder-Funktion), damit sie ohne Mocks für
   Frameworks testbar bleibt. Deckungsanspruch: jede Verzweigung und jeder
   Fehlerpfad (nicht nur der Erfolgsfall) — die 22 Fehlerpfad-Tests aus
   #12/#20/#22 (Auth-/Rechte-/Netzfehler getrennt) sind das Referenzmuster.
2. **Fake-Verbindungstests (bei Systemkontakt, z. B. TR-064, Registry,
   Konsolenprogramme).** Ein injizierbares Protocol (`TR064Verbindung`,
   `RegistryZugriff`) bildet plausible reale Antworten *und* reale
   Fehlerfälle nach (siehe `FakeVerbindung` in `test_fritzbox.py`,
   `FakeRegistry` in `test_autostart.py`). Ziel: schnelle Iteration ohne
   Hardware-Abhängigkeit, inklusive Randfällen, die man real kaum
   provozieren kann (korrupte Antworten, Zeichensatz-Fehler).
3. **Realtest gegen das echte System (Pflicht vor „Erledigt" bei jedem
   Ticket mit Systemkontakt, G6).** Mindestens einmal pro Ticket läuft der
   Code tatsächlich gegen die reale FritzBox/Windows-Registry/echte
   Konsolenprogramme; das Ergebnis (Befehl + tatsächliche Ausgabe, keine
   Paraphrase) gehört in die MR-Beschreibung. Reine Unit-/Fake-Tests
   genügen **nicht** als Endnachweis für Systemkontakt-Code — das war in
   M1/M2 durchgehend so (Tickets #12, #15, #16, #18, #21, #22) und bleibt
   Pflicht.
4. **GUI-Realtest, fokus-neutral (neu, aus M3/M4 abgeleitet, siehe 0a und
   G15).** Für Tickets mit tkinter-Oberfläche (Hauptfenster, Dialoge)
   reicht ein Realtest gegen das echte System (Stufe 3) allein nicht, weil
   die Bedienbarkeit selbst geprüft werden muss — aber echte Maus-/
   Fokus-Simulation (`SetForegroundWindow`, `SetCursorPos`+`mouse_event`,
   `PostMessage`/`SendMessage` mit `BM_CLICK` oder
   `WM_LBUTTONDOWN`/`WM_LBUTTONUP`) ist gegen tkinter-Widgets sowohl
   unzuverlässig (Tcl/Tk-Ereignisschleife reagiert nicht zuverlässig auf
   native Win32-Button-Notifications, real getestet in Ticket #48) als
   auch riskant (G15 — kann dem parallel arbeitenden Menschen den Fokus
   rauben). Stattdessen: das zu testende Programm im Hintergrund-Thread
   starten (`threading.Thread(target=<einstiegsfunktion>, daemon=True)`),
   das erzeugte Widget-Objekt referenzieren (z. B. per Hook auf
   `__init__`), Interaktionen über `fenster.after(0, fn)` in den GUI-Thread
   einschleusen und per `threading.Event` synchron abwarten (tkinter ist
   nicht thread-sicher für Aufrufe von außen). Buttons per `.invoke()`
   auslösen, Entry-Felder per `.insert()`/`.delete()` befüllen — das löst
   exakt denselben Code-Pfad wie ein echter Klick aus, ohne Cursor/Fokus
   zu bewegen.

**Umgang mit Bugs, die ein Realtest aufdeckt (Regel, aus #21/#22
abgeleitet):** Ein Realtest deckt einen Fehler auf, der nicht Teil des
ursprünglichen Akzeptanzkriteriums war → **eigenes neues Ticket** (Tracker
„Fehler"), **eigener Branch**, **eigener MR** — nicht im laufenden Ticket
mitgeflickt. Das laufende Ticket bleibt in Bearbeitung/blockiert, bis der
Fehler-Fix gemerged ist; danach wird der Realtest wiederholt, nicht nur
angenommen, dass der Fix wirkt. Beleg: #15 (Endverifikation) deckte über
den ersten Reallauf #21 und #22 auf, beide separat abgearbeitet, danach
erst #15 final erfolgreich wiederholt.

**Vor dem Bug-Ticket prüfen: eigener Testaufbau als Ursache ausschließen
(neu, aus Ticket #48 abgeleitet, siehe 0a).** Bevor ein während eines
Realtests beobachteter Fehlerbefund zu einem Bug-Ticket wird, erst prüfen,
ob der eigene Testaufbau die Ursache sein könnte — insbesondere mehrere
parallel oder nicht sauber beendete eigene Testläufe/-prozesse
(Zeitstempel-/`rowid`-Reihenfolge der betroffenen Daten gegen die
bekannten eigenen Start-/Stoppzeiten prüfen). Derselbe Grundgedanke wie
G11 (eigene Daten vor externer Ursache), hier auf die eigene
Testumgebung statt auf Redmine/GitLab-Zustand angewendet.

**Was nicht zählt:** ein Testlauf, dessen Ausgabe nicht tatsächlich
eingesehen wurde (Exit-Code allein genügt nicht — Windows-`ping` liefert
z. B. Exit 0 auch bei „Zielhost nicht erreichbar", siehe #14); eine
Behauptung „sollte funktionieren" ohne ausgeführten Befehl (Verstoß gegen
G6 und das oberste Gebot „Prüfung").

### 4.5 Aufsicht und Eingriff (ersetzt die Freigabe-Gates)

- **Volle Sicht:** Jörg sieht jederzeit unter `https://gitserver.example.invalid:3443`
  Dashboard/Aktivität/Journale; jeder Merge ist im GitLab-Audit `nutzer-agent`
  zuordenbar.
- **Kurskorrektur:** Ticket auf „Feedback" setzen + Kommentar → hat in der
  nächsten Agent-Session Vorrang. Nachträglicher Einspruch gegen einen
  Merge → Revert-Ticket, Agent führt den Revert als normalen MR aus.
- **Notausschalter:** Redmine-Konto deaktivieren und/oder GitLab-Token
  widerrufen beendet jede Agentenaktivität sofort und vollständig.

---

## 5. Setup-Checkliste für ein neues Projekt

**M** = einmalig menschlich (strukturell), **A** = Agent per API.
Ausführliche Schritt-für-Schritt-Anleitung mit exakten API-Aufrufen und
benötigten Rechten je Schritt:
[`SETUP_Redmine_GitLab_Konfiguration.md`](SETUP_Redmine_GitLab_Konfiguration.md).

1. **M:** GitLab-Projekt anlegen (Gruppe, privat).
2. **M:** Redmine-Projekt anlegen — Identifier = GitLab-Projektname;
   „Öffentlich"-Häkchen entfernen (Default ist öffentlich!).
3. **M:** Mitglieder: Jörg → Manager, `Nutzer (Agent)` → „KI-Agent".
4. **A:** Meilensteine als Redmine-Versionen anlegen (Rollenrecht seit
   2026-07-18) — Vorlage: Meilensteinliste des Projektkonzepts.
5. **A:** Zugänge verifizieren (beide Systeme, echte API-Antworten, je 200).
6. **A:** Redmine-Integration in GitLab aktivieren + GitLab-Issues
   deaktivieren; per GET nachverifizieren.
7. **M oder A (nach expliziter Freigabe):** Bootstrap-Commit auf `main`
   (Repo-Grundgerüst gemäß Projektkonzept). Der automatische
   Standard-Branch-Schutz (Maintainers) wird beibehalten.
8. **A:** Meilenstein 1 in Tickets herunterbrechen (4.1) und mit der Arbeit
   beginnen. Ab hier: kein menschliches Zutun mehr erforderlich, außer
   `[MENSCH]`-Tickets und „Rückfrage"-Fällen.

---

## 6. Verbleibende Autonomie-Lücken (Entscheidungen für Jörg/Admin-Claude)

**Gelöst am 2026-07-18** (Jörgs Entscheidung „Agent darf und soll alles",
umgesetzt durch Admin-Claude auf gitserver, von hier verifiziert):
Versionen verwalten ✓, Beziehungen verwalten ✓, Unteraufgaben ✓, volle
Workflow-Matrix ✓ (Restlücke: Rückfrage→Erledigt/Abgewiesen fehlt, Umweg
über Gelöst/Feedback vorhanden — kosmetisch). Lösch-Rechte bewusst
weiterhin ausgeschlossen (Journal-Historie = Kontrollgrundlage).

| # | Lücke | Wirkung | Lösungsoption |
|---|---|---|---|
| 2 | Projekt-/Mitglieder-Anlage 403 | Neues Projekt braucht menschliches Setup (Schritte 1–3) | akzeptieren (Struktur-Schritt) oder separater Admin-Agent auf gitserver übernimmt Projektanlage auf Zuruf |
| 3 | Keine CI-Runner | keine automatische Testpflicht als technisches Netz — Selbstverifikation ist reine Agentendisziplin (G6/4.4); in M1+M2 trotzdem lückenlos eingehalten | mittelfristig GitLab-Runner (z. B. auf einem Dev-Rechner) — separates Infrastruktur-Thema, nicht Teil dieses Konzepts |
| 4 | E-Mail-Benachrichtigungen ohne Wirkung (Postfix ohne Relayhost, bekanntes offenes Thema) | Jörg sieht Ticketänderungen nur aktiv im Dashboard, nicht passiv per Mail | Relay-Entscheidung (bestehender offener Punkt aus dem Backup-Projekt) |
| 5 *(neu v2.2)* | `main`-Push-Verbot (G3) ist reine Konvention, technisch nicht erzwungen — real einmal verletzt (0a) | Fehlerhafte Commits können ungeprüft auf `main` landen, wenn die Selbstdisziplin einmal aussetzt | Diskussionswürdig: nutzerbezogene Branch-Schutzregel (push: niemand, merge: nur `nutzer-agent` über MR-API), analog der in v1 verworfenen, dann für v2 bewusst wieder verworfenen Idee — Abwägung Autonomie vs. technische Absicherung, Entscheidung bei Jörg |
| 6 *(neu v2.2)* | Redmine verwirft unzulässige Statusänderungen/Relationen still (0a) — kein API-Fehlercode, nur GET zeigt die Wahrheit | Fehlerhafte Annahmen über den Ticketzustand möglich, wenn `GET` nach jeder Schreiboperation vergessen wird | Bleibt Agentendisziplin (bereits in Abschnitt 7 als Regel verankert); technische Lösung läge bei Redmine selbst (kein Einfluss von hier) |

**Bewusst NICHT als Lücke gewertet:** der Maintainer-Status des Agenten
inkl. Merge-Recht — der ist für dieses Konzept Voraussetzung und bleibt.

---

## 7. Technische Referenz (Kurzform für Agenten)

```
Redmine:  https://gitserver.example.invalid:3443   Header: X-Redmine-API-Key
          Key: Windows-User-Envvar REDMINE_TOKEN (nutzer-agent)
GitLab:   https://gitserver.example.invalid        Header: PRIVATE-TOKEN
          Token: Windows-User-Envvar GITLAB_TOKEN (nutzer-agent, Scope api)
```

- Envvars frisch von Windows lesen (laufende Shells erben Änderungen nicht):
  `powershell.exe -NoProfile -Command "[System.Environment]::GetEnvironmentVariable('REDMINE_TOKEN','User')"`
- Windows-curl (Schannel): `--ssl-no-revoke` nötig (interne CA ohne CRL).
  `git push` funktioniert dagegen ohne Zusatzoption (Root-CA im
  Windows-Speicher; verifiziert 2026-07-18).
- Nie `curl -sf` für Statusprüfungen (verschluckt 401/403) — immer
  `-w "%{http_code}"` plus inhaltliche Prüfung der Antwort.
- Jede Schreiboperation per anschließendem GET verifizieren — Redmine
  verwirft unzulässige Änderungen still mit HTTP 204 (kein Fehlercode,
  siehe 0a); nur `GET`/`allowed_statuses` zeigt die Wahrheit.
- Vor jedem `git push`: `git branch --show-current` prüfen. Ziel darf nie
  `main` sein (G3, ausnahmslos — auch nicht für „nur Doku", siehe 0a).
- Bei blockiertem Statuswechsel/unerwartetem Verhalten: erst eigene,
  kürzlich gesetzte Daten prüfen (v. a. `blocks`-Relationen, `GET
  /issues/:id/relations.json`), bevor eine externe Ursache/Regression
  vermutet und gemeldet wird (G11).
- Token-Werte niemals ausgeben, loggen oder in Dateien übernehmen — auch
  nicht gekürzt. Alte Quellen (`~/.claude/gitserver_token`,
  wiki.example.invalid-Bot-Token) sind obsolet und werden nicht verwendet.

---

## 8. Offene Punkte für die nächste Retrospektive

- **Lücke 5/6 aus Abschnitt 6** (Branch-Schutz vs. G3-Konvention,
  stille Redmine-Ablehnungen) — beobachten, ob G3/G11 als reine
  Selbstdisziplin ausreichen oder ob technische Absicherung nötig wird.
- **G10-Selbstreview** lief bisher immer solo (keine zweite
  Agenteninstanz verfügbar). Sobald eine zweite Identität eingerichtet
  ist, prüfen, ob echte Rollenwechsel-Reviews den Unterschied machen, den
  sich das Konzept davon verspricht.
- **GitLab-Wiki für `tools/fritzboxanalyse` anlegen** (Lücke aus
  Abschnitt 2): Agenten-Handbuch mit dem technischen Kern aus Abschnitt 7
  (Token-Bezug, `--ssl-no-revoke`, Testbefehle) — relevant, sobald ein
  Agent dieses Repo ohne vorherigen Redmine-Kontext öffnet. Bisher nicht
  dringend, da alle Sessions bislang über Redmine gestartet sind.
- **Subagenten-Abbruch durch Session-/Nutzungslimits (neu v2.6, 0a):** In
  dieser Session einmal beobachtet (Ticket #48) und folgenlos überstanden,
  weil der Zwischenstand vollständig im Working Tree lag.
  Beobachten, ob sich daraus ein Muster ergibt, das eine explizite Regel
  braucht (z. B. „Zwischenstand alle N Schritte committen, nicht erst am
  Ticket-Ende" als Sicherheitsnetz) oder ob Einzelfallbehandlung durch den
  koordinierenden Agenten ausreicht.
- **G15 (fokus-neutrale GUI-Tests) ist neu und bisher nur an einem
  Ticket (#48) erprobt** — beobachten, ob die beschriebene
  `after()`+`Event`-Methode auch bei komplexeren GUI-Abläufen (mehrere
  verschachtelte Dialoge, Tray-Icon-Interaktion) trägt oder erweitert
  werden muss.
- **Tray-Icon-Sichtbarkeitsproblem (Ticket #34, `Shell_NotifyIcon`
  liefert `FALSE`) ist bisher nur auf dem Entwicklungssystem ENTWICKLUNGSRECHNER
  beobachtet, Ursache nicht abschließend geklärt** (siehe
  `Docs/Bericht_2026-07-20_Tray-Icon-Systembefund.md`). Beim Feldtest in
  am realen Zielanschluss (M5) beobachten, ob derselbe Effekt dort auftritt — falls
  ja, wäre das ein eigenständiges neues Fehler-Ticket wert (das
  Hauptfenster aus Ticket #47 fängt die Bedienbarkeit zwar auf, aber die
  Ursache selbst bliebe ungeklärt).

---

*v1 erstellt 2026-07-18 (mit menschlichem Merge-Gate analog Pilot
`luft-analyse`); v2 am selben Tag nach Jörgs Leitprinzip-Vorgabe
umgearbeitet: Prozess-Gates eliminiert, Selbst-Merge nach Selbstverifikation,
Mensch-Tickets für physische Schritte, Aufsicht statt Freigabe. v2.1:
Vollrechte für die Agentenrolle umgesetzt, G10 (Rollenwechsel-Selbstreview)
ergänzt. v2.2 (2026-07-19): erste Retrospektive nach abgeschlossenen
Meilensteinen 1+2 (18 Tickets, 14 Merge Requests, 30 Commits, 104 Tests) —
Abschnitt „Lessons Learned" (0a) und „Testkonzept" (4.4) neu, G3 präzisiert
(ausnahmslos, auch für Doku), neue Regel G11 (eigene Daten vor externer
Ursache) nach einem real fehlgedeuteten Vorfall. v2.3 (2026-07-19, selber
Tag): Epic-Muster für Vorausplanung über mehrere Meilensteine (4.1) —
grobe Sammeltickets werden per `parent_issue_id` zu Eltern-Tickets, sobald
Details bekannt sind; real erprobt am Projektabschluss-Epic #40 (Kinder
#25–#28) und der Epic-Markierung von Ticket #37. Grundlage: am 2026-07-18
durchgeführte Rechte- und Funktionstests an Redmine 6.x und GitLab
18.8.4-EE auf gitserver, ergänzt um die Praxiserfahrung aus M1+M2 sowie
die vollständige Restplanung bis Projektabschluss vom 2026-07-19. v2.4
(2026-07-19, selber Tag): neue Regel G12 — lückenlose, dauerhafte
Code-Traceability nach dem Vorbild regulierter Software-Entwicklung
(FDA/Luftfahrt/MIL-Norm, Vorgabe Jörg): Feature-Branches werden nach dem
Merge nicht mehr gelöscht (`remove_source_branch: false`), jede
Abschlussnotiz eines Tickets verlinkt den zugehörigen Branch direkt. Alle
18 bis dahin durch die alte `remove_source_branch: true`-Praxis
gelöschten historischen Branches wurden aus den in den MR-Datensätzen
erhaltenen Commit-SHAs wiederhergestellt und in den jeweiligen Tickets
nachträglich verlinkt. v2.5 (2026-07-20): neue Regel G13 — Traceability
in beide Richtungen; G12 deckte bisher nur Ticket → Branch ab (Vorgabe
Jörg: „für jeden Branch die Nachvollziehbarkeit zum Ticket in Redmine und
in Redmine zu jedem Ticket den Branch in GitLab wiederfinden können"),
G13 schließt die Gegenrichtung über die ohnehin verbindliche
Branch-Namenskonvention, `refs #<nr>` in Commits und die Ticketnummer in
der MR-Beschreibung. Neue Regel G14 — Zeitschätzung beim Anlegen
(`estimated_hours`, API-seitig für die KI-Agent-Rolle real getestet und
nutzbar) und realer Aufwand als Textvermerk in der Abschlussnotiz (native
Zeitbuchung `time_entries` bleibt für die Rolle mit 403 gesperrt, real
erneut bestätigt 2026-07-20), damit aus der Differenz zwischen Schätzung
und Realität gelernt werden kann. v2.6 (2026-07-20, selber Tag): zweite
Retrospektive nach den Tickets #29–#48 (M3 Korrelation+Bericht, M4
EXE-Build). Neue Regel G15 — reale GUI-Tests dürfen die aktive
Nutzer-Sitzung nicht stören (Anlass: ein `SetForegroundWindow`-Aufruf beim
Realtest von Ticket #48 riss dem Nutzer sein sichtbares Arbeitsfenster
weg; korrigiert auf eine fokus-neutrale tkinter-Testmethode). Testkonzept
(4.4) um Stufe 4 „GUI-Realtest, fokus-neutral" ergänzt (`.invoke()`/
`after()`/`threading.Event` statt `SendMessage`/`PostMessage`, die gegen
tkinter-Widgets nachweislich nicht zuverlässig wirken) sowie um die Regel
„vor einem Bug-Ticket aus einem Realtest-Befund den eigenen Testaufbau als
Ursache ausschließen" (G11-Grundgedanke auf die Testumgebung übertragen,
Anlass: Testartefakt durch eigene parallele Testläufe bei Ticket #48 sah
zunächst wie ein Produktivfehler aus). Neuer Lessons-Learned-Abschnitt
(0a) mit fünf bewährten Mustern (u. a. Architektur-Lücken wie Realtest-Bugs
behandeln, Root-Cause-Eingrenzung durch Ausschlussverfahren statt Raten,
Nutzerfeedback kann zu Recht eine Architekturregel statt nur einen Bugfix
auslösen — konkret am Übergang von Ticket #34 zu #47 belegt) und vier zu
korrigierenden Mustern (Subagenten-Abbruch durch Session-Limit blieb ohne
Datenverlust, weil der Zwischenstand vollständig im Working Tree lag;
Fokus-Störung bei GUI-Tests; `SendMessage`/`BM_CLICK` wirkungslos gegen
tkinter; Testartefakte vs. echte Bugs).*
