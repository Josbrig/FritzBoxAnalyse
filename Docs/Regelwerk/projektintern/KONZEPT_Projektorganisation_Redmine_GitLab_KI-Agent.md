# Konzept: Autonome Projektbearbeitung mit Redmine + GitLab durch einen KI-Agenten

**Status:** ENTWURF v2.13 — wird am Projekt FritzBoxAnalyse erprobt; nach
Bewährung Übernahme ins DokuWiki.

**Teilkonzepte:**
[`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md)
(Wiki- und Informationslandschaft: Redmine-Wiki vs. GitLab-Wiki, Info-Ort
für Laien-Nutzer, Vorsorge für ein mögliches GitHub-Wiki).

**Versionsübersicht** (Details je Version am Dateiende unter
„Änderungsverlauf"):

| Version | Datum | Kernänderung |
|---|---|---|
| v1 | 2026-07-18 | Erstfassung, menschliches Merge-Gate (Pilot `luft-analyse`) |
| v2 | 2026-07-18 | Autonomie-Leitprinzip: Prozess-Gates eliminiert, Selbst-Merge |
| v2.1 | 2026-07-18 | Vollrechte Agentenrolle, G10 (Rollenwechsel-Selbstreview) |
| v2.2 | 2026-07-19 | 1. Retrospektive (M1+M2) — Abschnitte „Lessons Learned"/„Testkonzept" neu, G3 präzisiert, G11 neu |
| v2.3 | 2026-07-19 | Epic-Muster für Vorausplanung (4.1) |
| v2.4 | 2026-07-19 | G12 — dauerhafte Code-Traceability (Branches nie löschen) |
| v2.5 | 2026-07-20 | G13 — Traceability in beide Richtungen; G14 — Zeitschätzung |
| v2.6 | 2026-07-20 | 2. Retrospektive (M3+M4) — G15 (fokus-neutrale GUI-Tests), Testkonzept-Stufe 4 |
| v2.7 | 2026-07-23 | 3. Retrospektive (M6–M9) — G16 (Live-Verifikation), G17 (Status sofort setzen), G18 (Skripte versionieren) |
| v2.8 | 2026-07-23 | Teilkonzept Wiki-Nutzung: Redmine-Wiki vs. GitLab-Wiki, beide Wikis befüllt/korrigiert |
| v2.9 | 2026-07-23 | Teilkonzept Wiki-Nutzung erweitert (v2): Info-Ort für Laien-Nutzer (`README.md`), Vorsorge-Kapitel für ein mögliches künftiges GitHub-Wiki |
| v2.10 | 2026-07-28 | 4. Retrospektive (M10, EPIC #108/#120/#127) — G19 (EXE-Realtest), G20 (Fehlerbehandlung pro Element), G21 (Wiki-Autolink-Prüfung), G22 (Ausführungsumgebung vor Produktfix ausschließen), G23 (Schutz vor destruktivem checkout), Testkonzept-Stufe 5 (EXE-Realtest) |
| v2.11 | 2026-07-29 | G24 — Ad-hoc-API-Lesezugriffe nur bei nachweislicher Skript-Lücke, rein lesend, transparent gezeigt, mit Pflicht zur anschließenden Skript-Ergänzung (Vorfall Ticket #163, Rückfrage Jörgs zur Skript- vs. API-Frage) |
| v2.12 | 2026-07-29 | Testkonzept-Stufe 5 (EXE-Realtest) um explizite Abgrenzung präzisiert (Ticket #147): WANN zusätzlich zu Stufe 3/4 Pflicht (Prozess-/Ressourcenpfad-/GUI-Verhalten) vs. wann NICHT nötig (reine Fachlogik ohne Prozessbezug) |
| v2.13 | 2026-07-29 | **5. Retrospektive** (Tickets #163–#167). Neue Regel G25 — Wirkungsaussagen in nutzersichtbaren Texten gegen den implementierten Code verifizieren, Konzeptdokumente sind dafür keine zulässige Belegquelle (Anlass: nicht belegbare README-Aussagen aus Ticket #165, korrigiert in #166) |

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

### Dritte Retrospektive (nach M6–M9, 2026-07-23)

Datengrundlage: Tickets #65 sowie #75–#91 (Diagnose-Ausbau in vier
Stufen A–D, 27 Tickets/MRs), durchgehend im Rahmen eines einzigen
Dauerauftrags („arbeite alle Tickets der Reihe nach ab, keine Rückfrage
möglich") ohne jede Nutzerinteraktion abgearbeitet — die bisher längste
zusammenhängende autonome Serie unter diesem Konzept. Besonderheit dieser
Session: sehr viele der Tickets betrafen **unbekannte TR-064-Actions/
PowerShell-Ausgaben**, die vor der Umsetzung noch nie live geprüft worden
waren (anders als M1–M5, wo die Kern-TR-064-Schnittstelle bereits
etabliert war) — das erzeugte eine hohe Dichte an Ticket-Text-vs-Realität-
Abweichungen, die sich als eigenes Muster herauskristallisiert hat.

#### Hat sich bewährt (unverändert weiterführen)

- **Ein langer Dauerauftrag ohne jede Rückfragemöglichkeit lässt sich
  diszipliniert durchhalten, wenn „bei Fragen: Ticket statt Frage" von
  Anfang an gilt.** Über 27 Tickets hinweg wurde keine einzige Zwischen-
  frage an den Nutzer gestellt; echte Klärungsbedarfe wurden entweder
  sofort transparent im Code/Commit dokumentiert (siehe G16) oder als
  eigenes Rückfrage-Ticket (`[RÜCKFRAGE]`-Präfix wie bei #92) angelegt,
  ohne die laufende Arbeit zu unterbrechen.
- **G10-Selbstreview fand real einen Bug, bevor er gemergt wurde:** Bei
  der Einführung eines neuen Ampel-Zustands (`Ampel.ROT` für einen toten
  Poll-Thread, Ticket #65) fehlte im Selbstreview-Durchgang zunächst ein
  Eintrag in der Icon-Farbtabelle (`_AMPEL_FARBEN`) — ein `KeyError` beim
  ersten tatsächlichen Auftreten dieses Zustands zur Laufzeit. Der Fund
  entstand durch systematisches Durchsuchen **aller** Verwendungsstellen
  des geänderten Enums (`grep` über den ganzen Quellbaum), nicht durch
  Zufall — bestätigt, dass G10 als *aktive* Suche nach Verwendungsstellen
  betrieben werden muss, nicht als reines nochmaliges Lesen des eigenen
  Diffs.
- **Kombinierte Analysefunktionen statt paralleler Einzelaufrufe bei
  demselben Auslöser:** Als zwei aufeinanderfolgende Tickets (#80
  Pathping, #81 TCP-Port-Reachability) beide an denselben Tiefenanalyse-
  Mechanismus (#79) andocken sollten, wurde eine gemeinsame Wrapper-
  Funktion gebaut, die beide Analysen im selben Tiefenanalyse-Lauf
  ausführt, statt zwei konkurrierende Registrierungen an derselben
  Ausklinkstelle zu erzeugen. Vermeidet stillschweigendes „der zweite
  Aufruf überschreibt den ersten"-Verhalten.

#### Muss angepasst werden / neue Regeln (Vorfälle in dieser Session, konkret)

- **Ticket-Texte enthielten wiederholt konkrete, aber falsche technische
  Annahmen (API-Namen, Feldnamen, Konfigurationsvorgaben) — reine
  Machbarkeitsprüfung reicht nicht, jede konkrete Einzelannahme muss
  selbst verifiziert werden.** Sechs reale Fälle in dieser Session:
  1. Ticket #77 (DNS-Auflösungszeit) nahm `WANDSLLinkConfig1/
     GetAddonInfos` als Quelle für den Provider-DNS-Server an — real
     existierte diese Action nicht, die tatsächliche Adresse liegt unter
     `WANPPPConnection1/X_GetDNSServers`.
  2. Ticket #84 (IPv6-Ping) nahm an, `parse_ping_ausgabe()` (das
     bestehende IPv4-Parsing) sei für IPv6 wiederverwendbar — real
     enthalten IPv6-Antwortzeilen unter Windows **kein** `TTL=`-Feld
     (das bisherige Gültigkeitskriterium), eine erfolgreiche IPv6-Antwort
     wäre also fälschlich als Fehlschlag gewertet worden.
  3. Ticket #85 (WLAN-Kanalwechsel/„DFS-Zwangstrennung") schrieb
     ausschließlich das 2,4-GHz-Band (`WLANConfiguration1`) vor — DFS-
     Radarerkennung betrifft aber laut Standard und real verifiziert
     ausschließlich das 5-GHz-Band. Eine wörtliche Umsetzung hätte den
     im Ticket-*Titel* benannten Zweck komplett verfehlt.
  4. Ticket #86 (Powerline/Homeplug) nahm an, `GetGenericDeviceEntry`
     liefere eine Datenrate — real liefert die Action ausschließlich
     Geräte-Metadaten (MAC, Name, Modell, Aktiv-Status), keine
     Performance-Kennzahl.
  5. Ticket #87 (NIC-Energiesparen) nahm an, `AllowComputerToTurnOffDevice`
     liefere zuverlässig „Enabled“/„Disabled“ — real liefert die
     Eigenschaft auf dem Testsystem bei jedem Adaptertyp einen leeren
     Wert (moderne Treiber melden über eine andere Eigenschaft).
  6. Ticket #88 (Treiber-Korrelation) gab eine Funktionssignatur vor, die
     nur Ereignisse (`list[Ereignis]`) entgegennahm — die dort
     tatsächlich benötigten NIC-Discard-Werte werden im Datenmodell aber
     als *Messungen* (`Messung`, anderer Speicherpfad) geführt und wären
     mit der vorgegebenen Signatur technisch gar nicht erreichbar
     gewesen.

  → **Neue Regel G16** (siehe 4.3): jede im Ticket-Text genannte konkrete
  API-Action, jedes Feldname, jedes Konfigurationsdetail wird **vor** der
  Umsetzung live gegen das reale System/die reale Kommandozeile geprüft —
  nicht nur, *ob* eine Methode grundsätzlich machbar ist, sondern *exakt
  so wie im Ticket beschrieben*. Trifft die Prüfung nicht zu, werden drei
  Reaktionsstufen unterschieden (siehe „Drei-Stufen-Reaktion" unten).
- **Drei-Stufen-Reaktion auf eine Ticket-Text-vs-Realität-Abweichung,
  abhängig von der Tragweite:**
  1. **Reines Implementierungsdetail, Ticket-*Zweck* bleibt erreichbar**
     (Fälle 1, 2, 4, 5, 6 oben): eigenständig mit der real funktionierenden
     Alternative umsetzen, Abweichung ausführlich in Code-Kommentar/
     Docstring, Commit-Message und Ticket-Abschlussnotiz dokumentieren
     (Befund von Annahme trennen, oberstes Gebot „Fakten"). Bei Fall 4
     zusätzlich ein Rückfrage-Ticket (#93) für den dadurch nicht mehr
     erreichbaren Teil des ursprünglichen Ziels (Datenrate), da dort eine
     fachliche Ermessensfrage blieb, wie mit der Lücke weiter umzugehen
     ist — das laufende Ticket wurde davon nicht blockiert.
  2. **Zielkonflikt zwischen Ticket-Wortlaut und Ticket-Zweck** (Fall 3):
     hier reicht eigenständiges Entscheiden nicht, weil zwei plausible
     Lesarten existieren („mach exakt was im Text steht“ vs. „erreiche
     das im Titel benannte Ziel“) und die Tragweite über eine reine
     Implementierungsentscheidung hinausgeht. → **aktive Rückfrage an den
     Nutzer noch während der Bearbeitung** (nicht nur ein Ticket anlegen
     und weiterarbeiten), mit klar benannten Optionen. Ergebnis in diesem
     Fall: Umsetzung auf beide Bänder erweitert, Entscheidung im Commit
     und in der Abschlussnotiz mit Begründung festgehalten.
  3. *(aus früheren Retrospektiven bereits bekannt, hier bestätigt)*:
     reine handwerkliche Signaturlücken (Fall 6) werden ohne Rückfrage
     korrigiert und die Korrektur wird dokumentiert — das ist keine
     fachliche Entscheidung, sondern eine technische Notwendigkeit.
- **Workflow-Skripte (Ticket lesen/starten/schließen, MR erstellen/
  mergen) lagen bis zu dieser Session ausschließlich im
  Sitzungs-Scratchpad — nicht versioniert, für den Menschen nicht
  einsehbar, nach Sitzungsende verloren.** Auf Nutzerhinweis („ich sehe
  gar nicht welche Skripte du benutzt") ins Repo verschoben
  (`scripts/redmine/`, `scripts/gitlab/`), dabei eine hartkodierte
  GitLab-Projekt-ID durch eine zur Laufzeit aufgelöste ersetzt (robuster
  gegen einen künftigen Projekt-Umzug). → **Neue Regel G18** (siehe 4.3).
- **Der Ticket-Status wurde in mehreren Fällen erst kurz vor dem Commit
  auf „In Bearbeitung" gesetzt, nicht beim tatsächlichen Arbeitsbeginn.**
  Für den Menschen, der den Fortschritt nur über das Redmine-Dashboard
  verfolgt (kein Zugriff auf den Agent-Kontext), sah es dadurch zeitweise
  so aus, als würde gerade an gar nichts gearbeitet, obwohl Implementierung
  bereits lief. Auf Nutzerhinweis korrigiert: der Statuswechsel erfolgt
  jetzt als erster Schritt nach dem Anlegen des Feature-Branches, vor der
  eigentlichen Implementierung. → **Neue Regel G17** (siehe 4.3).
- **Ein einmaliger, isoliert nicht reproduzierbarer Testfehlschlag im
  vollen Testlauf** (`pystray.Icon`-Win32-Klassenregistrierung, „Klasse
  ist bereits vorhanden") wurde vor jeder Ticket-Zuschreibung durch
  Wiederholung isoliert *und* im vollen Lauf verifiziert — beide liefen
  danach grün, der Fehler war ein einmaliges Ressourcen-Artefakt
  paralleler `pystray.Icon`-Instanzen innerhalb derselben Testsession,
  kein Code-Fehler. Bestätigt denselben Grundgedanken wie G11 (eigene
  Ursache vor externer Ursache), hier zusätzlich in der Ausprägung
  „vor der Zuschreibung an die eigene Änderung erst die Reproduzierbarkeit
  prüfen" — dieselbe Disziplin wie beim Testartefakt-Fall aus der zweiten
  Retrospektive, hier aber mit dem Unterschied, dass die Ursache nicht im
  eigenen Testaufbau, sondern in einer systembedingten Ressourcen-Race
  einer Fremdbibliothek lag.

### Vierte Retrospektive (nach M10, EPIC #108/#120/#127, 2026-07-28)

Datengrundlage: über 90 Commits seit der dritten Retrospektive —
M10-Fertigstellung, EPIC #108 (Anwendungs-Marker), EPIC #120
(Statusbericht/Tray) sowie EPIC #127 (Wiki-Autonomie-Demonstration,
Tickets #128–#141, #143, #146, dazu #25/#26/#28/#27/#99/#135).
Besonderheit dieser Session: erstmals lag der Schwerpunkt nicht mehr auf
neuer Fachfunktionalität, sondern auf **Produktreife** (Doku,
KI-Kennzeichnung, Hilfe-Dialog, Testabdeckung der Verteilungsform) und auf
einem selbst generierten **Wiki als zweitem, öffentlich sichtbarem
Artefakt** — beides erzeugte neue Fehlerklassen, die in M1–M9 so nicht
auftraten.

#### Hat sich bewährt (unverändert weiterführen)

- **Reale Vorher-Nachher-Vergleiche statt Code-Lektüre zur
  Root-Cause-Verifikation.** Bei Ticket #141 (Zeitstrahl-Kollision) führte
  die erste, rein am Code entwickelte Hypothese (Cluster-zu-Cluster-Abstand)
  in die Irre; erst ein realer Screenshot-Vergleich (Headless-Edge)
  zeigte die tatsächliche Ursache (vertikale Kollision Zeitstempel-Zeile/
  Ereignisreihe). Der falsche Ansatz wurde vollständig verworfen, bevor
  etwas committet wurde — kein Nachbessern an einer falschen Grundannahme.
- **Mehrstufige Eingrenzung durch Ausschlussverfahren bei einem
  schwer reproduzierbaren Bug.** Beim Live-Log-Bug (Ticket #143, real von
  Jörg an der laufenden EXE während eines gemeinsamen Power-Cycle-Tests
  entdeckt) wurde systematisch Schicht für Schicht geprüft — HTML-Bericht
  korrekt, Zeitstrahl korrekt, Datenbankinhalt korrekt, Poll-Erfolgs-Verlauf
  zeigte Fehlschläge vor dem entscheidenden Poll —, bevor die eigentliche
  Ursache (eine unbehandelte Exception in der Ereignis-Verarbeitungsschleife
  bricht bei mehreren gleichzeitigen Ereignissen die Verarbeitung der
  restlichen ab) klar erkennbar war. Vermeidet Schnellschüsse an
  Symptomstellen.
- **DokuWiki-Recherche vor Regelwerk-Bündelung statt aus dem Gedächtnis
  rekonstruieren** (Ticket #139): die sieben übergreifenden Regeln wurden
  live aus dem Wiki abgerufen statt aus dem Sitzungskontext
  zusammengefasst — verhindert, dass eine bereits im Wiki korrigierte
  Formulierung versehentlich wieder in ihrer alten Fassung im Projekt
  landet.
- **Nutzerkorrektur zur Testtiefe unmittelbar in ein systemisches Ticket
  übersetzt statt nur den Einzelfall zu beheben.** Auf den Hinweis, ein
  Test sei gegen die Python-Quelle statt gegen die kompilierte EXE
  gelaufen, wurde nicht nur der eine Test nachgeholt, sondern sofort ein
  eigenes Ticket (#147) für eine systematische EXE-Testpflicht angelegt —
  der Einzelfall als Symptom eines fehlenden Prozessschritts erkannt, nicht
  nur als einmaliger Fehler behandelt.

#### Muss angepasst werden / neue Regeln (Vorfälle in dieser Session, konkret)

- **Tests liefen ausschließlich gegen die `.venv`-Python-Quelle, nie gegen
  die tatsächlich ausgelieferte Nuitka-EXE — obwohl Jörg das Produkt
  ausschließlich über die EXE prüft.** Beim Doppelstart-Test (Ticket #146)
  wurde zunächst nur die Python-Quelle getestet; erst auf Jörgs Hinweis
  („da du gerade nicht die compilierte version verwendet hast, sondern ein
  python-script direkt") wurde die EXE neu gebaut und derselbe Test damit
  wiederholt. Grundproblem: Nuitka-Onefile-Bau, Ressourcenpfade
  (`LOCALAPPDATA`, `--include-data-dir`), Konsolen-Modus
  (`--windows-console-mode=disable`) und Prozessstart-Verhalten
  unterscheiden sich strukturell von einem Python-Interpreter-Start und
  sind durch reine Quellcode-Tests nicht abgedeckt. Jörgs eigene
  Beobachtung dazu: „möglicherweise erklärt das warum Du oft denkst das es
  funktioniert und ich nicht. ich prüfe immer mit der exe." →
  **Neue Regel G19** (siehe 4.3): jede Änderung an Prozessstart,
  Ressourcenpfaden, Logging-Zielen, Konsolen-/Fenster-Verhalten oder
  Einzelinstanz-Schutz wird zusätzlich zum Unit-/Realtest **gegen die
  frisch gebaute EXE** verifiziert, nicht nur gegen die Python-Quelle
  (Testkonzept-Stufe 4 in 4.4 entsprechend ergänzt, vgl. Ticket #147).
- **Eine unbehandelte Exception bei der Verarbeitung eines von mehreren
  gleichzeitig anfallenden Ereignissen brach stillschweigend die
  Verarbeitung der übrigen Ereignisse desselben Zyklus ab** (Ticket #143:
  bei einem Reconnect fielen Reconnect + 3× Resync + Geräteneustart im
  selben Poll an; ein Fehler beim Speichern des ersten Ereignisses
  verhinderte, dass die GERAET_NEUSTART-Meldung — das fachlich wichtigste
  Ereignis — den Live-Log-Callback und die Datenbank erreichte). Eine
  Schleife über mehrere unabhängige Elemente darf nicht durch den Fehler
  eines einzelnen Elements vollständig zum Erliegen kommen, wenn die
  übrigen Elemente eigenständigen fachlichen Wert haben. → **Neue Regel
  G20** (siehe 4.3): bei der Verarbeitung mehrerer unabhängiger Elemente in
  einer Schleife (Ereignisse, Messwerte, Batch-Einträge) wird jedes Element
  einzeln gegen Exceptions abgesichert, mit Logging statt stillem
  Verschlucken — ein fehlschlagendes Element darf niemals die Verarbeitung
  der anderen verhindern, außer eine Abhängigkeit zwischen den Elementen
  macht das fachlich zwingend erforderlich (dann ist das explizit zu
  begründen, nicht die Voreinstellung).
- **Generierter Wiki-Freitext aus Redmine-/GitLab-Quellen enthielt
  `#<nummer>`-Muster (Ticket-/MR-Referenzen), die GitLab Flavored Markdown
  automatisch zu Links auf den privaten Redmine-Tracker umwandelte** —
  ein Leck von internen, nicht-öffentlichen URLs in ein Artefakt, das als
  Teil der Autonomie-Demonstration sichtbar sein sollte (Ticket #139/#142
  im Umfeld). Live am gerenderten Wiki entdeckt, nicht durch Code-Review
  vorhersehbar, weil der Automatismus serverseitig beim Rendern greift,
  nicht beim Schreiben. → **Neue Regel G21** (siehe 4.3): jeder aus
  Ticket-/MR-Freitext automatisiert generierte Wiki- oder Berichtsinhalt
  wird vor der Veröffentlichung gegen die Autolink-/Rendering-Regeln der
  Zielplattform geprüft (z. B. `#<Zahl>`-Escaping bei GitLab), und das
  Ergebnis wird am gerenderten Ergebnis verifiziert, nicht nur am
  Quelltext — GFM-Automatismen sind an rohem Markdown-Text unsichtbar.
- **Ein in der Agenten-Sandbox reproduzierter Hänger
  (`messagebox.showinfo()` kehrt bei aktiver Zweitinstanz nicht zurück)
  wurde vor einer Fehlkorrektur an Jörg zur Prüfung am echten Desktop
  gegeben, statt eigenständig „repariert" zu werden.** Sowohl die
  Python-Quelle als auch die neu gebaute EXE zeigten denselben Hänger in
  der Sandbox; erst der reale Desktop-Test durch Jörg („gut, so wie es
  sein soll.") stellte klar, dass es sich um ein Artefakt dieser
  speziellen Ausführungsumgebung handelt, nicht um einen Produktfehler —
  ein Fix hätte funktionierenden Code beschädigt. Bestätigt und erweitert
  G11 (eigene Ursache vor externer Ursache) um die Kehrseite: bei
  UI-/Prozess-Verhalten, das sich nur in einer bestimmten
  Ausführungsumgebung zeigt und dort nicht auflösbar ist, wird die
  Ausführungsumgebung selbst als Fehlerquelle in Betracht gezogen, bevor
  am Produkt etwas geändert wird — insbesondere wenn kein Fehlerbild aus
  dem realen Einsatz vorliegt. → **Neue Regel G22** (siehe 4.3).
- **Ein diagnostischer `git checkout main -- <Datei>` setzte eigene,
  unfertige Änderungen an derselben Datei zurück**, ohne dass das im
  Moment der Ausführung auffiel — bemerkt erst über den nachfolgenden
  Zustandsabgleich, die Änderungen mussten manuell rekonstruiert werden.
  Ursache: ein isolierter Diagnose-Schritt an einer Datei, an der zur
  selben Zeit noch unfertig gearbeitet wurde, ohne vorherige Prüfung, ob
  der Arbeitsbaum an dieser Datei noch uncommittete Änderungen enthält. →
  **Neue Regel G23** (siehe 4.3): vor jedem checkout/restore/reset auf eine
  einzelne Datei oder den ganzen Baum wird per `git status`/`git diff`
  geprüft, ob genau diese Datei uncommittete eigene Änderungen enthält;
  falls ja, werden diese vorher gesichert (Stash, Kopie oder Commit) statt
  sie stillschweigend zu verwerfen — gilt auch für rein diagnostisch
  gemeinte Zwischenschritte, nicht nur für offensichtlich destruktive
  Befehle.

### Fünfte Retrospektive (Tickets #163–#167, 2026-07-29)

Eine kurze, thematisch geschlossene Session: Prozessklärung (Skript vs.
API), Abarbeitung der offenen Ticketliste und die rechtliche Absicherung
vor einer möglichen Veröffentlichung.

#### Hat sich bewährt (unverändert weiterführen)

- **Ein vermutetes Umgebungsartefakt wurde vor der Bequemlichkeitslösung
  real auf seine Ursache untersucht — und war ein echter Bug.** Ticket
  #156 (`test_zwischenablage_dateipfad_lesen_text_format` schlägt fehl)
  war als „vermutlich Sandbox-Artefakt" angelegt; die naheliegende
  Reaktion wäre gewesen, den Skip-Guard zu verschärfen. Stattdessen wurde
  der Lesepfad Schritt für Schritt real nachgestellt: `GetClipboardData`
  lieferte ohne explizites `restype=c_void_p` einen auf 32 Bit
  abgeschnittenen Handle, `GlobalLock` scheiterte daran. Ein echter,
  plattformübergreifender Fehler, der jeden 64-Bit-Nutzer betroffen hätte
  — verdeckt hinter einem Testfehlschlag, den G22 („Ausführungsumgebung
  als Fehlerquelle in Betracht ziehen") beinahe wegerklärt hätte. **Lehre:**
  G22 rechtfertigt es, die Umgebung zu *verdächtigen*, nie sie ohne
  Nachweis zu *beschuldigen*.
- **Widerspruch zwischen Ticket-Wortlaut und Architektur führte zur
  Rückfrage statt zur wörtlichen Umsetzung.** Ticket #150 forderte
  Auto-Scroll „zum jüngsten Eintrag unten", während die Liste bewusst
  neueste-oben sortiert ist (mit eigens dafür eingeführter Beschriftung
  aus EPIC #151). Die wörtliche Umsetzung hätte eine kurz zuvor getroffene
  Designentscheidung stillschweigend rückgängig gemacht. Nach Rückfrage:
  Sortierung bleibt, Ticket ohne Codeänderung geschlossen. Bestätigt die
  G16-Reaktionsstufe „Zielkonflikt zwischen Wortlaut und erkennbarem Zweck
  → aktiv rückfragen".
- **Eine Rückfrage des Nutzers zur Arbeitsweise wurde als Regelungslücke
  behandelt, nicht nur beantwortet.** Jörgs Frage, was gegen rohe
  API-Zugriffe spricht, führte zu Bericht + Skript-Ergänzung + neuer
  Regel G24 (Ticket #163), statt nur zu einer Chat-Antwort.

#### Muss angepasst werden / neue Regeln (Vorfälle in dieser Session, konkret)

- **Nicht belegbare Wirkungsversprechen in der `README.md` — eingebaut
  ausgerechnet im Ticket über ehrliche Erwartungssteuerung.** Beim
  README-Umbau (Ticket #165, Gegenstand: Haftungsausschluss und
  Klarstellung „kein zertifiziertes Messmittel") entstanden zwei am Code
  widerlegbare Aussagen: „sagt Ihnen im Nachhinein **exakt**, wo die
  Ursache lag" und die Aufzählung „bei Ihrem PC, **Ihrem WLAN**, der
  FritzBox, …" als Verdikt-Ebenen. Real kennt `korrelation.py` vier
  gröbere Kategorien und trennt WLAN und Kabel gerade **nicht** (beides
  fällt unter „Heimnetz"). Von Jörg beanstandet („exakt stimmt sowas von
  nicht"; „WLAN ist nie getestet worden!"), korrigiert in Ticket #166.
  **Drei Ursachen, alle systematisch:** (1) Die Formulierung stammte aus
  `KONZEPT.md` §1 — dort korrekt als *Zielbild*, in der README aber als
  *Wirkungsversprechen* gelesen; ein Konzeptdokument als Beleg für eine
  Nutzeraussage zu verwenden, ist der Kernfehler. (2) Der
  G10-Selbstreview vor dem Merge prüfte Diff-Umfang und Code-Korrektheit,
  aber nicht „deckt der Code diese Aussage?". (3) Absolutheitswörter und
  Fähigkeits-Aufzählungen sind genau die Stellen, an denen Übertreibung
  entsteht, und wurden nicht als prüfbedürftig erkannt.
  → **Neue Regel G25** (siehe 4.3). Ausdrücklich **keine** neue
  Regelkategorie „Marketingsprache" — auf Jörgs Hinweis hin klargestellt:
  der Fehler fällt vollständig unter die bestehenden obersten Gebote 3
  (nur belegbare Fakten) und 4 (keine Übertreibung); G25 operationalisiert
  sie nur für nutzersichtbare Texte.
- **Eine bereits durchgeführte juristische Prüfung war bei erneuter
  Kontrolle in mehreren Punkten überholt und in einem Punkt sachlich
  falsch.** Der Bericht vom 2026-07-27 (Ticket #134) nannte Nuitka
  implizit als unkritisch; die reale Prüfung an der Primärquelle ergab
  **AGPLv3** (mit Binary-Ausnahme, daher im Ergebnis unschädlich — aber
  eben nicht das, was angenommen worden war). Zusätzlich fehlten CPython
  und Tcl/Tk in der Betrachtung, obwohl beide durch
  `--standalone`/`--onefile` real in die ausgelieferte EXE eingebettet
  werden. **Lehre:** Ein Prüfbericht ist eine Momentaufnahme mit
  Verfallsdatum, kein dauerhafter Nachweis — vor einer Veröffentlichung
  ist er neu zu verifizieren, nicht zu zitieren. Das gilt besonders für
  Aussagen über Abhängigkeiten, deren Lizenzen sich mit jeder
  Versionsanhebung ändern können.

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
| **GitLab-Wiki** | Technisches Agenten-Handbuch: wie arbeitet man *in diesem Repo* (Branch-Namen, Testbefehle, Eigenheiten) | Jeder Agent, der dieses Repo per `git clone` frisch aufmacht — auch ohne Redmine-Zugriff | Wenn sich etwas an der technischen Arbeitsweise selbst ändert (neue Testbefehle, neue Eigenheiten wie `--ssl-no-revoke`) |
| **DokuWiki wiki.example.invalid** | Projektübergreifendes, quasi-öffentliches Gedächtnis über Sessions/Rechner/Zeit hinweg | Jörg + jeder künftige Agent auf jedem System, nicht nur diesem Repo | **Nur an zwei Zeitpunkten** (siehe unten) — nie laufend |

**Wiki- und Informationslandschaft im Detail** (Redmine-Wiki vs. GitLab-Wiki,
plus wo sich ein Mensch ohne Entwicklerhintergrund informiert, plus Vorsorge
für ein mögliches künftiges GitHub-Wiki): siehe eigenes Teilkonzept
[`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md).
Kurzfassung: Redmine-Wiki für alles, was an den Ticket-/Meilensteinverlauf
gebunden ist; GitLab-Wiki für technisches Repo-Wissen, das auch ganz ohne
Redmine-Kontext (reiner `git clone`) erreichbar sein muss; `README.md` trägt
zusätzlich einen laienverständlichen Einstieg für den eigentlichen
Programm-Zielnutzer; ein mögliches künftiges GitHub-Wiki (bei bislang nicht
entschiedener Veröffentlichung) wäre der öffentliche, von internem
Governance-Wissen bereinigte Ort für Externe. Kein Spiegeln/Verlinken
zwischen den internen Wikis — beide verweisen stattdessen auf dasselbe
Hauptkonzept-Dokument hier im Repo.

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

### Lücke, geschlossen 2026-07-23

Das GitLab-Wiki für `tools/fritzboxanalyse` enthielt bis 2026-07-23 nur
einen Platzhaltertitel ohne echten Inhalt (real per API verifiziert, siehe
Teilkonzept Wiki-Nutzung Abschnitt 1.2) — obwohl Abschnitt 1.3 es bereits
als vorgesehenen Ort für das „Agenten-Handbuch" nannte. Mit dem Teilkonzept
[`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md)
wurde die Seite mit einem echten Einstieg befüllt (Kurz-Setup, Verweise auf
`scripts/README.md` und die Konzeptdokumente). Ebenfalls dabei entdeckt:
das Redmine-Wiki, das in den ersten zwei Projekttagen aktiv gepflegt wurde,
war seit 2026-07-19 verwaist — die Seite `Restplanung` wurde entsprechend
als überholt gekennzeichnet statt stillschweigend veraltet zu bleiben.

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
- **G16 — Live-Verifikation jeder konkreten technischen Einzelannahme
  eines Tickets, nicht nur der grundsätzlichen Machbarkeit (Vorfälle
  M6–M9, sechs reale Fälle, siehe 0a dritte Retrospektive):** Ticket-Texte
  können eine Methode grundsätzlich richtig beschreiben, aber bei
  konkreten Details danebenliegen (falscher API-Service/Action-Name,
  falsches Antwortfeld, falsche Geräte-/Protokoll-Annahme, unvollständige
  Funktionssignatur). Deshalb gilt: **vor** der Umsetzung wird jede im
  Ticket genannte konkrete technische Einzelheit — TR-064-Service/Action,
  PowerShell-/Kommandozeilen-Ausgabeformat, Konfigurationsfeld — gegen das
  reale System geprüft (Live-Aufruf, nicht Dokumentation/Vermutung). Bei
  Abweichung gilt eine der drei Reaktionsstufen:
  1. **Reines Implementierungsdetail, der im Ticket beschriebene *Zweck*
     bleibt vollständig erreichbar:** eigenständig mit der real
     funktionierenden Alternative umsetzen, Abweichung in Code-Kommentar,
     Commit-Message und Ticket-Abschlussnotiz dokumentieren (Befund von
     ursprünglicher Annahme trennen, oberstes Gebot „Fakten"). Bleibt ein
     Teil des ursprünglichen Ziels dadurch unerreichbar (z. B. eine
     erhoffte Kennzahl existiert schlicht nicht in der realen API), dafür
     zusätzlich ein Rückfrage-Ticket anlegen, ohne das laufende Ticket zu
     blockieren.
  2. **Zielkonflikt zwischen Ticket-Wortlaut und erkennbarem Ticket-Zweck**
     (z. B. der Wortlaut schreibt eine Komponente vor, die fachlich den im
     Ticket-Titel benannten Effekt gar nicht erzeugen kann): **aktive
     Rückfrage an den Nutzer noch während der Bearbeitung**, mit konkret
     benannten Optionen — hier reicht eigenständiges Entscheiden nicht,
     weil die Tragweite über eine reine Implementierungsentscheidung
     hinausgeht.
  3. **Reine handwerkliche Lücke** (z. B. eine vorgegebene
     Funktionssignatur kann den geforderten Datenzugriff technisch nicht
     leisten): ohne Rückfrage korrigieren, Korrektur dokumentieren — das
     ist keine fachliche Entscheidung, sondern eine technische
     Notwendigkeit (vgl. G9 „ehrliches Scheitern" wäre hier fehl am
     Platz, weil es gar kein Scheitern ist, nur ein zu behebender
     Formfehler im Ticket-Text selbst).
- **G17 — Ticket-Status auf „In Bearbeitung" beim tatsächlichen
  Arbeitsbeginn setzen, nicht erst kurz vor dem Commit (Vorfall M6–M9,
  siehe 0a dritte Retrospektive):** Der Statuswechsel erfolgt als **erster
  Schritt nach dem Anlegen des Feature-Branches**, vor jeder
  Implementierung — nicht erst, wenn der Code bereits fertig ist. Grund:
  der Mensch verfolgt den Fortschritt über das Redmine-Dashboard, nicht
  über den Agent-Kontext; ein spät gesetzter Status lässt eine laufende
  Bearbeitung wie Stillstand aussehen.
- **G18 — Workflow-Skripte (Redmine-/GitLab-Automatisierung) werden im
  Projekt-Repo versioniert, nicht nur im Sitzungs-Scratchpad abgelegt
  (Vorfall M6–M9, siehe 0a dritte Retrospektive):** Skripte, die
  wiederholt für den Ticket-Workflow gebraucht werden (Ticket lesen/
  starten/schließen, MR erstellen und mergen), gehören unter einen festen
  Pfad im Repo (z. B. `scripts/redmine/`, `scripts/gitlab/`) — nicht in
  einen sitzungsgebundenen, nach Sitzungsende verlorenen und für den
  Menschen unsichtbaren Scratchpad-Ordner. Enthaltene Umgebungs-/
  Projekt-IDs werden bevorzugt zur Laufzeit aufgelöst statt hartkodiert
  (robuster gegen spätere Projekt-/Infrastrukturänderungen). Tokens
  bleiben dabei ausschließlich als Referenz auf User-Umgebungsvariablen
  im Skript, niemals als Wert.
- **G19 — Realtest gegen die kompilierte EXE, nicht nur gegen die
  Python-Quelle, bei prozess-/ressourcenpfad-relevanten Änderungen
  (Vorfall Ticket #146, siehe 0a vierte Retrospektive):** Änderungen an
  Prozessstart, Ressourcenpfaden (z. B. `LOCALAPPDATA`,
  `--include-data-dir`), Logging-Zielen, Konsolen-/Fenster-Verhalten oder
  Einzelinstanz-Schutz werden zusätzlich zum Test gegen die
  `.venv`-Python-Quelle gegen eine frisch gebaute Nuitka-EXE verifiziert
  (siehe Testkonzept-Stufe 4 in 4.4). Grund: die EXE unterscheidet sich in
  genau diesen Aspekten strukturell vom Interpreter-Start — der Mensch
  prüft ausschließlich über die EXE, ein nur an der Quelle bestandener
  Test ist daher keine verlässliche Aussage über das ausgelieferte
  Produkt.
- **G20 — Fehlerbehandlung pro Einzelelement bei der Verarbeitung
  mehrerer unabhängiger Elemente in einer Schleife (Vorfall Ticket #143,
  siehe 0a vierte Retrospektive):** Bei Schleifen über mehrere fachlich
  unabhängige Elemente (Ereignisse, Messwerte, Batch-Einträge) wird jedes
  Element einzeln gegen Exceptions abgesichert (try/except pro Element,
  mit Logging statt stillem Verschlucken). Ein fehlschlagendes Element
  darf die Verarbeitung der übrigen nicht verhindern, außer eine
  Abhängigkeit zwischen den Elementen macht das fachlich zwingend
  erforderlich — das ist dann explizit zu begründen, nicht die
  Voreinstellung.
- **G21 — Generierter Wiki-/Berichtsinhalt aus Ticket-/MR-Freitext wird
  am gerenderten Ergebnis gegen Autolink-/Rendering-Automatismen der
  Zielplattform geprüft, nicht nur am Quelltext (Vorfall Ticket #139,
  siehe 0a vierte Retrospektive):** Plattform-Automatismen wie GitLab
  Flavored Markdowns `#<Zahl>`-Autolink zu einem extern hinterlegten
  Issue-Tracker sind an rohem Markdown-Text unsichtbar und greifen erst
  serverseitig beim Rendern. Vor Veröffentlichung wird deshalb das
  gerenderte Ergebnis (nicht der Quelltext) geprüft, und bekannte
  Autolink-Muster werden beim Generieren aktiv escaped.
- **G22 — Ausführungsumgebung als Fehlerquelle in Betracht ziehen, bevor
  an funktionierendem Produktcode „repariert" wird (Vorfall
  Doppelstart-Untersuchung, siehe 0a vierte Retrospektive; Ergänzung zu
  G11):** Zeigt sich ein UI-/Prozess-Verhalten ausschließlich in einer
  bestimmten Ausführungsumgebung (z. B. der Agenten-Sandbox) und liegt
  kein Fehlerbild aus dem realen Einsatz vor, wird vor einem Fix am
  Produkt der reale Zielkontext geprüft (hier: Test am echten Desktop
  durch den Menschen) — sonst droht eine Fehlkorrektur an Code, der im
  tatsächlichen Einsatz bereits korrekt funktioniert.
- **G23 — Vor jedem checkout/restore/reset auf Dateiebene erst auf eigene
  uncommittete Änderungen an genau dieser Datei prüfen (Vorfall
  versehentlicher `git checkout main -- gui.py`, siehe 0a vierte
  Retrospektive):** Auch rein diagnostisch gemeinte Zwischenschritte
  (z. B. „wie sah die Datei auf main aus") werden vorher per
  `git status`/`git diff` gegen den aktuellen Arbeitsbaum geprüft; enthält
  die Zieldatei eigene uncommittete Änderungen, werden diese gesichert
  (Stash, Kopie oder Zwischen-Commit), bevor der Befehl ausgeführt wird.
- **G24 — Ad-hoc-API-Lesezugriffe nur bei echter Skript-Lücke, danach
  Lücke zwingend schließen (Vorfall Ticket #163, Rückfrage Jörgs zur
  Skript- vs. API-Frage, siehe Bericht
  `Docs/Bericht_2026-07-29_Skript-vs-API-Zugriffe.md`):** Workflow-Skripte
  (G18) bleiben für **jede schreibende** Redmine-/GitLab-Operation
  ausnahmslos Pflicht. Ein direkter, roher API-Aufruf ist ausschließlich
  dann vertretbar, wenn **alle drei** Bedingungen zugleich erfüllt sind:
  (a) rein lesend, keine Schreiboperation; (b) das vorhandene Skript-Set
  deckt genau diese Abfrage nachweislich nicht ab (z. B. ein fehlender
  `include=`-Parameter); (c) der Aufruf wird im Chat/der Sitzung
  transparent gezeigt, nicht verdeckt ausgeführt. Liegt ein solcher Fall
  vor, ist die aufgedeckte Lücke **im selben oder einem unmittelbaren
  Folgeticket** durch eine Skript-Ergänzung zu schließen — ein einmal
  genutzter Ad-hoc-Zugriff darf nicht zum wiederholten Ersatz für ein
  fehlendes Skript werden. Grund: Skripte sind laut Jörgs ausdrücklicher
  Vorgabe seine Wahl gerade wegen Sichtbarkeit und manueller
  Nachvollziehbarkeit für ihn und das Projekt (G18) — ein Ad-hoc-Zugriff
  darf diese Eigenschaft höchstens einmalig und transparent unterlaufen,
  nie dauerhaft.
- **G25 — Jede Wirkungsaussage in einem nutzersichtbaren Text wird gegen
  den implementierten Code verifiziert; Konzeptdokumente sind dafür keine
  zulässige Quelle (Vorfall Ticket #165/#166):** Bevor ein Text, den ein
  Endnutzer zu sehen bekommt (`README.md`, GUI-Beschriftungen, generierte
  Berichte, öffentliche Wiki-Startseiten), gemerged wird, wird **jede
  Aussage darüber, was das Programm leistet**, an der tatsächlich
  implementierenden Stelle nachgeprüft — konkret: die betreffende Datei
  öffnen und die Aussage gegen den Code halten, nicht sprachlich glätten.
  Besonders zu prüfen sind Absolutheitswörter („exakt", „immer",
  „zuverlässig", „beweist") und **Aufzählungen von Fähigkeiten oder
  Kategorien** — bei Letzteren muss jedes einzelne aufgezählte Element im
  Code existieren.
  **Konzeptdokumente (`KONZEPT.md` u. ä.) sind ausdrücklich keine
  zulässige Belegquelle:** Sie beschreiben ein Zielbild, das dem
  Umsetzungsstand vorauslaufen darf und es real auch tut. Genau daraus
  entstand der Anlassfall — die Formulierung „PC → WLAN/Heimnetz →
  FritzBox → …" wurde aus `KONZEPT.md` §1 (Zielbild) in die `README.md`
  (Wirkungsversprechen) übernommen, obwohl `korrelation.py` nur vier
  gröbere Kategorien kennt und WLAN und Kabel gerade **nicht** trennt.
  Zusätzlich war „sagt Ihnen exakt, wo die Ursache lag" nicht belegbar:
  die Verdikt-Texte im Code sind bewusst vorsichtig formuliert.
  **Abgrenzung zu G16:** G16 prüft die technischen Einzelannahmen eines
  **Ticket-Texts vor der Umsetzung** („stimmt, was das Ticket über die
  TR-064-Action behauptet?"). G25 prüft die Wirkungsaussagen eines
  **nutzersichtbaren Texts vor der Veröffentlichung** („deckt der Code,
  was wir dem Nutzer versprechen?"). Beide Richtungen sind nötig; die
  zweite fehlte bisher.
  Diese Regel erfindet keine neue Kategorie, sondern operationalisiert die
  bestehenden obersten Gebote 3 (nur belegbare Fakten, Befund strikt von
  Hypothese trennen) und 4 (Ehrlichkeit — keine Übertreibung, kein
  Schönen) für den Fall nutzersichtbarer Texte.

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
5. **EXE-Realtest (neu, aus M10/EPIC #127 abgeleitet, siehe 0a vierte
   Retrospektive und G19; präzisiert nach Ticket #147).** Pflicht
   zusätzlich zu Stufe 3/4, wenn die Änderung Prozessstart,
   Ressourcenpfade, Logging-Ziele, Konsolen-/Fenster-Verhalten oder
   Einzelinstanz-Schutz betrifft — reiner Quellcode-Test genügt hier
   nicht, weil sich der Nuitka-Onefile-Bau (entpackter Bootstrap- +
   Hauptprozess, andere Pfadauflösung, kein Konsolenfenster bei
   `--windows-console-mode=disable`) strukturell vom Interpreter-Start
   unterscheidet — genau diese Diskrepanz (Agent testet gegen `.venv`,
   Jörg prüft ausschließlich über die ausgelieferte EXE) hat wiederholt zu
   widersprüchlichen Befunden geführt (Ticket #146: Mutex-Erkennung lief
   in beiden Formen gleich, aber ein `messagebox.showinfo()`-Hänger zeigte
   sich nur in der Agenten-Sandbox, nicht am echten Desktop). Ablauf:
   `scripts/build_exe.ps1` (oder äquivalent) neu bauen lassen, den
   Testfall gegen die frische EXE wiederholen, Ausgabe/Verhalten wie bei
   Stufe 3 tatsächlich einsehen statt nur den Exit-Code zu prüfen. Zeigt
   sich ein Verhalten ausschließlich in der Agenten-Sandbox und nicht im
   realen Einsatz, gilt vor einem Fix zusätzlich G22 (Ausführungsumgebung
   als Fehlerquelle ausschließen, z. B. durch Test am echten Desktop durch
   den Menschen). **Abgrenzung, wann Stufe 5 NICHT zusätzlich nötig ist:**
   reine Fachlogik-Realtests ohne Prozess-/GUI-/Ressourcenpfad-Bezug
   (z. B. TR-064-Datenauswertung, Korrelationslogik, Berichts-HTML-
   Erzeugung) bleiben bei Stufe 3 — ein mehrminütiger EXE-Build vor jedem
   kleinen Fachlogik-Ticket wäre unverhältnismäßiger Mehraufwand ohne
   zusätzliche Aussagekraft, da diese Codepfade sich zwischen Quelle und
   EXE nachweislich nicht unterscheiden.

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

**Fertige, versionierte Workflow-Skripte (G18, seit v2.7):** statt jeden
API-Aufruf neu zu formulieren, zuerst `scripts/redmine/` und
`scripts/gitlab/` im Repo prüfen (`scripts/README.md` listet alle
Skripte mit Aufrufbeispiel). Neue, wiederholt gebrauchte Automatisierung
gehört dort ergänzt, nicht nur in einer sitzungsgebundenen Scratchpad-
Kopie. Ein roher API-Aufruf statt eines Skripts ist nur unter den drei
Bedingungen aus G24 vertretbar (rein lesend, nachweisliche Skript-Lücke,
transparent gezeigt) — und zieht die Pflicht nach sich, die Lücke danach
zu schließen.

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
- ~~GitLab-Wiki für `tools/fritzboxanalyse` anlegen~~ — **erledigt
  2026-07-23**, siehe [`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md).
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
- **`pystray.Icon`-Win32-Klassenregistrierung ist im vollen Testlauf
  gelegentlich flaky** (neu v2.7, „Klasse ist bereits vorhanden" bei
  parallel/nacheinander instanziierten `TrayIcon`-Testobjekten innerhalb
  derselben pytest-Session) — einmal beobachtet, durch isolierte
  Wiederholung und erneuten vollen Lauf als Ressourcen-Artefakt bestätigt,
  kein Code-Fehler. Bisher kein wiederkehrendes Muster; beobachten, ob es
  bei wachsender Testanzahl häufiger auftritt und ggf. eine Testisolation
  (z. B. `Icon`-Objekte explizit zwischen Tests freigeben) nötig wird.
- ~~GitLab-Wiki für `tools/fritzboxanalyse` weiterhin nicht angelegt~~ —
  **erledigt 2026-07-23**, siehe [`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md).
  Neu offen: ob das Redmine-Wiki-Statuslog (`Wiki`-Seite, G8) neben den
  Hauptkonzept-Retrospektiven noch einen eigenständigen Zweck hat — siehe
  Abschnitt 6 des Teilkonzepts.
- **G16 (Live-Verifikation jeder Ticket-Einzelannahme) ist neu und bisher
  nur an einer Session mit ungewöhnlich hoher Dichte unbekannter
  TR-064-/PowerShell-Schnittstellen erprobt** — beobachten, ob sich die
  Trefferquote „Ticket-Text stimmt nicht mit der Realität überein" bei
  besser bereits erschlossenen Schnittstellen (z. B. künftige Tickets auf
  bereits verifizierten Services) deutlich verringert, oder ob dieselbe
  Prüftiefe dauerhaft nötig bleibt.

---

## Änderungsverlauf

| Version | Datum | Änderungen |
|---|---|---|
| v1 | 2026-07-18 | Erstfassung, mit menschlichem Merge-Gate analog Pilot `luft-analyse`. |
| v2 | 2026-07-18 | Nach Jörgs Leitprinzip-Vorgabe umgearbeitet: Prozess-Gates eliminiert, Selbst-Merge nach Selbstverifikation, Mensch-Tickets für physische Schritte, Aufsicht statt Freigabe. |
| v2.1 | 2026-07-18 | Vollrechte für die Agentenrolle umgesetzt. G10 (Rollenwechsel-Selbstreview) ergänzt. |
| v2.2 | 2026-07-19 | **1. Retrospektive** nach abgeschlossenen Meilensteinen 1+2 (18 Tickets, 14 MRs, 30 Commits, 104 Tests). Neue Abschnitte „Lessons Learned" (0a) und „Testkonzept" (4.4). G3 präzisiert (ausnahmslos, auch für Doku). Neue Regel G11 (eigene Daten vor externer Ursache) nach einem real fehlgedeuteten Vorfall. |
| v2.3 | 2026-07-19 | Epic-Muster für Vorausplanung über mehrere Meilensteine (4.1) — grobe Sammeltickets werden per `parent_issue_id` zu Eltern-Tickets, sobald Details bekannt sind; erprobt am Projektabschluss-Epic #40 (Kinder #25–#28) und der Epic-Markierung von Ticket #37. Grundlage: Rechte-/Funktionstests an Redmine 6.x und GitLab 18.8.4-EE vom 2026-07-18, ergänzt um die Praxiserfahrung aus M1+M2 sowie die vollständige Restplanung bis Projektabschluss. |
| v2.4 | 2026-07-19 | Neue Regel G12 — lückenlose, dauerhafte Code-Traceability (FDA-/Luftfahrt-/MIL-Norm-Vorbild, Vorgabe Jörg): Feature-Branches werden nach dem Merge nicht mehr gelöscht (`remove_source_branch: false`), jede Abschlussnotiz verlinkt den Branch direkt. Alle 18 bis dahin durch die alte Praxis gelöschten historischen Branches aus den MR-Commit-SHAs wiederhergestellt und nachträglich verlinkt. |
| v2.5 | 2026-07-20 | Neue Regel G13 — Traceability in beide Richtungen (G12 deckte bisher nur Ticket→Branch ab; G13 schließt die Gegenrichtung über Branch-Namenskonvention, `refs #<nr>` in Commits und Ticketnummer in der MR-Beschreibung). Neue Regel G14 — Zeitschätzung `estimated_hours` beim Anlegen (real getestet, nutzbar), realer Aufwand als Textvermerk in der Abschlussnotiz (native Zeitbuchung `time_entries` bleibt 403-gesperrt). |
| v2.6 | 2026-07-20 | **2. Retrospektive** nach den Tickets #29–#48 (M3 Korrelation+Bericht, M4 EXE-Build). Neue Regel G15 — reale GUI-Tests dürfen die aktive Nutzer-Sitzung nicht stören (Anlass: `SetForegroundWindow` riss dem Nutzer bei Ticket #48 sein Arbeitsfenster weg; korrigiert auf fokus-neutrale tkinter-Testmethode). Testkonzept (4.4) um Stufe 4 „GUI-Realtest, fokus-neutral" ergänzt (`.invoke()`/`after()`/`threading.Event` statt `SendMessage`/`PostMessage`, die gegen tkinter-Widgets nachweislich nicht zuverlässig wirken). Neue Regel „vor einem Bug-Ticket aus einem Realtest-Befund den eigenen Testaufbau als Ursache ausschließen" (G11-Grundgedanke auf die Testumgebung übertragen). Neuer Lessons-Learned-Abschnitt (0a) mit fünf bewährten Mustern (u. a. Architektur-Lücken wie Realtest-Bugs behandeln, Root-Cause-Eingrenzung durch Ausschlussverfahren, Nutzerfeedback kann zu Recht eine Architekturregel statt nur einen Bugfix auslösen — Ticket #34→#47) und vier zu korrigierenden Mustern (Subagenten-Abbruch durch Session-Limit ohne Datenverlust; Fokus-Störung bei GUI-Tests; `SendMessage`/`BM_CLICK` wirkungslos gegen tkinter; Testartefakte vs. echte Bugs). |
| v2.7 | 2026-07-23 | **3. Retrospektive** nach den Tickets #65 sowie #75–#91 (M6–M9, Diagnose-Ausbau in vier Stufen, 27 Tickets/MRs, durchgehend autonom ohne Rückfragen unter einem langen Dauerauftrag abgearbeitet). Neue Regel G16 — Live-Verifikation jeder konkreten technischen Einzelannahme eines Ticket-Texts vor der Umsetzung (nicht nur der grundsätzlichen Machbarkeit), mit drei Reaktionsstufen je nach Tragweite der Abweichung (Implementierungsdetail eigenständig lösen+dokumentieren; Zielkonflikt zwischen Wortlaut und erkennbarem Zweck aktiv beim Nutzer rückfragen; reine Signaturlücken ohne Rückfrage korrigieren) — Anlass: sechs reale Ticket-Text-vs-Realität-Abweichungen (u. a. falsch vermutete TR-064-Actions, IPv6-Ping-Parsing ohne `TTL=`-Feld, WLAN-Kanalwechsel-Vorgabe mit falschem Frequenzband für den im Ticket-Titel benannten DFS-Zweck — Letzteres per aktiver Rückfrage geklärt). Neue Regel G17 — Ticket-Status wechselt auf „In Bearbeitung" als erster Schritt nach dem Branch-Anlegen, nicht erst kurz vor dem Commit (Anlass: Nutzer konnte über das Dashboard während laufender Bearbeitung keinen Fortschritt erkennen). Neue Regel G18 — Workflow-Skripte werden versioniert im Repo abgelegt (`scripts/redmine/`, `scripts/gitlab/`) statt nur im Scratchpad (Anlass: direkter Nutzerhinweis). Neuer Lessons-Learned-Unterabschnitt (0a) mit drei bewährten Mustern (disziplinierte Rückfrage-freie Abarbeitung eines langen Dauerauftrags; G10-Selbstreview fand real einen Bug durch aktives Durchsuchen aller Verwendungsstellen eines geänderten Enums; kombinierte Analysefunktionen statt konkurrierender Einzelregistrierungen am selben Auslöser). |
| v2.8 | 2026-07-23 | Neues Teilkonzept [`KONZEPT_Projektorganisation_Wiki-Nutzung.md`](KONZEPT_Projektorganisation_Wiki-Nutzung.md): klärt die bisher offene Lücke, wofür Redmine-Wiki und GitLab-Wiki jeweils zuständig sind, nach realer Bestandsaufnahme (Redmine-Wiki seit 2026-07-19 verwaist, GitLab-Wiki nur Platzhalter). Redmine-Wiki bleibt Entscheidungs-/Meilensteinlog dieses Projekts, GitLab-Wiki wird technisches Agenten-Handbuch für Zugriff ganz ohne Redmine-Kontext. Beide Wikis in dieser Session entsprechend befüllt/korrigiert; Abschnitt 2 hier auf das Teilkonzept verschlankt statt Inhalte doppelt zu pflegen. |
| v2.9 | 2026-07-23 | Teilkonzept Wiki-Nutzung um zwei Punkte erweitert (Jörgs Rückfrage): (1) fehlender Info-Ort für einen Menschen ohne Entwicklerhintergrund identifiziert — `README.md` bekommt einen laienverständlichen Abschnitt „Worum es geht" vor dem bisherigen, unveränderten Entwickler-Teil, kein neues Dokument; (2) Vorsorge-Kapitel für den Fall einer künftigen GitHub-Veröffentlichung, bei der es (anders als bei Redmine+GitLab) nur ein einziges Wiki gibt — Zuordnung nach Zugriffsebene (gitserver-intern vs. öffentlich) statt nach System, GitHub-Wiki würde bereinigte, öffentliche Kurzfassung enthalten, keinen internen Governance-Apparat. Reine Konzeptarbeit, keine GitHub-Anbindung ausgelöst — CLAUDE.md-Vorgabe (Veröffentlichung noch nicht entschieden) bleibt unberührt. |
| v2.10 | 2026-07-28 | **4. Retrospektive** nach M10 sowie EPIC #108 (Anwendungs-Marker), #120 (Statusbericht/Tray) und #127 (Wiki-Autonomie-Demonstration, über 90 Commits seit der 3. Retrospektive). Neue Regel G19 — Realtest zusätzlich gegen die kompilierte Nuitka-EXE bei prozess-/ressourcenpfad-relevanten Änderungen, nicht nur gegen die Python-Quelle (Anlass: Doppelstart-Test in Ticket #146 lief zunächst nur gegen `.venv`, Nutzer prüft ausschließlich über die EXE; Testkonzept 4.4 um Stufe 5 „EXE-Realtest" ergänzt). Neue Regel G20 — Fehlerbehandlung pro Einzelelement bei Schleifen über mehrere unabhängige Elemente, ein fehlschlagendes Element darf die übrigen nicht blockieren (Anlass: Ticket #143, ein Speicherfehler beim ersten von mehreren gleichzeitigen Ereignissen brach die gesamte Poll-Verarbeitung ab und verschluckte die fachlich wichtigste Meldung). Neue Regel G21 — generierter Wiki-/Berichtsinhalt aus Ticket-/MR-Freitext wird am gerenderten Ergebnis gegen Autolink-Automatismen der Zielplattform geprüft, nicht nur am Quelltext (Anlass: GitLab Flavored Markdown wandelte `#<Zahl>`-Muster automatisch in Links zum privaten Redmine-Tracker um, Ticket #139). Neue Regel G22 — Ausführungsumgebung als Fehlerquelle ausschließen, bevor an funktionierendem Produktcode „repariert" wird, als Ergänzung zu G11 (Anlass: ein in der Agenten-Sandbox reproduzierter `messagebox.showinfo()`-Hänger beim Doppelstart erwies sich nach Test am echten Desktop durch Jörg als Sandbox-Artefakt, kein Produktfehler). Neue Regel G23 — vor jedem dateibezogenen checkout/restore/reset erst auf eigene uncommittete Änderungen an genau dieser Datei prüfen, auch bei rein diagnostisch gemeinten Zwischenschritten (Anlass: ein versehentlicher `git checkout main -- gui.py` setzte eigene unfertige Logging-Änderungen zurück, musste manuell rekonstruiert werden). Neuer Lessons-Learned-Unterabschnitt (0a) mit vier bewährten Mustern (reale Vorher-Nachher-Vergleiche statt reiner Code-Lektüre bei Ticket #141; mehrstufige Ausschluss-Eingrenzung beim Live-Log-Bug #143; DokuWiki-Live-Recherche vor Regelwerk-Bündelung bei Ticket #139; Nutzerkorrektur zur Testtiefe direkt in ein systemisches Folgeticket #147 übersetzt). |
| v2.11 | 2026-07-29 | Neue Regel G24 — Ad-hoc-API-Lesezugriffe statt eines Workflow-Skripts sind nur vertretbar, wenn alle drei Bedingungen zugleich gelten: rein lesend, nachweisliche Lücke im vorhandenen Skript-Set, transparent im Chat gezeigt; die aufgedeckte Lücke ist danach zwingend im selben oder einem unmittelbaren Folgeticket durch eine Skript-Ergänzung zu schließen (Anlass: Ticket #163, Jörgs Rückfrage nach einem rohen `Invoke-RestMethod`-Aufruf während einer Ticket-Abhängigkeitsanalyse, weil `get_ticket.ps1` bis dahin kein `include=relations` unterstützte — siehe `Docs/Bericht_2026-07-29_Skript-vs-API-Zugriffe.md`). `get_ticket.ps1` um den optionalen Schalter `-mitBeziehungen` erweitert (Redmine-Beziehungen als Klartextliste), `scripts/README.md` entsprechend ergänzt. |
| v2.12 | 2026-07-29 | Testkonzept-Stufe 5 (EXE-Realtest, seit v2.10/G19) um eine explizite Abgrenzung präzisiert (Ticket #147, Anlass: Jörgs Verdacht, dass wiederholt widersprüchliche Befunde daraus entstanden, dass der Agent gegen die `.venv`-Python-Quelle testet, Jörg aber ausschließlich gegen die kompilierte EXE prüft). Klargestellt: Stufe 5 ist zusätzlich zu Stufe 3/4 Pflicht bei Prozessstart-/Ressourcenpfad-/GUI-Fenster-/Einzelinstanz-Bezug (konkretes, bereits real durchgeführtes Beispiel: Ticket #146, Doppelstart-Test sowohl gegen `.venv` als auch gegen die frisch gebaute EXE, inklusive Desktop-Gegentest durch Jörg) — bleibt aber bei reiner Fachlogik ohne Prozessbezug (TR-064-Auswertung, Korrelationslogik, Berichts-HTML) bei Stufe 3, um keinen unverhältnismäßigen Build-Mehraufwand pro kleinem Ticket zu erzwingen. |
| v2.13 | 2026-07-29 | **5. Retrospektive** nach den Tickets #163–#167 (Prozessklärung Skript vs. API, Abarbeitung der offenen Ticketliste, rechtliche Absicherung). Neue Regel G25 — jede Wirkungsaussage in einem nutzersichtbaren Text (README, GUI, generierte Berichte, öffentliche Wiki-Seiten) wird vor dem Merge gegen den tatsächlich implementierenden Code verifiziert; Konzeptdokumente sind dafür ausdrücklich **keine** zulässige Belegquelle, weil sie ein Zielbild beschreiben, das dem Umsetzungsstand vorausläuft. Anlass: beim README-Umbau in Ticket #165 (Gegenstand ausgerechnet: ehrliche Erwartungssteuerung und Haftungsausschluss) entstanden zwei am Code widerlegbare Aussagen — „sagt Ihnen exakt, wo die Ursache lag" (real: vier grobe Verdikt-Kategorien mit bewusst vorsichtigen Texten) und „Ihrem WLAN" als eigene Verdikt-Ebene (real: WLAN und Kabel fallen gemeinsam unter „Heimnetz", eine WLAN-Verdikt-Ebene existiert nicht); von Jörg beanstandet und in Ticket #166 korrigiert. Klargestellt auf Jörgs Hinweis: Es entsteht **keine** neue Regelkategorie „Marketingsprache" — der Fehler fällt vollständig unter die bestehenden obersten Gebote 3 (nur belegbare Fakten) und 4 (Ehrlichkeit, keine Übertreibung), G25 operationalisiert diese nur für nutzersichtbare Texte. Abgrenzung zu G16 explizit ergänzt (G16: Ticket-Text vor Umsetzung; G25: nutzersichtbarer Text vor Veröffentlichung). Neuer Lessons-Learned-Unterabschnitt (0a) mit drei bewährten Mustern (vermutetes Sandbox-Artefakt real untersucht und als echter 64-Bit-Handle-Bug entlarvt — Ticket #156; Zielkonflikt zwischen Ticket-Wortlaut und Architektur per Rückfrage statt wörtlicher Umsetzung gelöst — #150; Nutzer-Rückfrage zur Arbeitsweise als Regelungslücke behandelt statt nur beantwortet — #163) und zwei zu korrigierenden Mustern (die README-Übertreibung selbst; ein bereits durchgeführter juristischer Prüfbericht erwies sich bei erneuter Kontrolle als überholt und in einem Punkt sachlich falsch — Nuitka ist AGPLv3 statt wie angenommen unkritisch, CPython/Tcl-Tk fehlten ganz: ein Prüfbericht ist eine Momentaufnahme mit Verfallsdatum, kein dauerhafter Nachweis). |
