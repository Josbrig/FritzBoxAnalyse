# Analyse: Der implizit gelebte Scrum-Prozess in FritzBoxAnalyse

**Erstellt:** 2026-07-27, auf Anfrage Jörg ("beschreibe den gesamten
Scrum-Prozess wie er hier in diesem Projekt gelebt wurde").

**Methodischer Hinweis vorab:** Der Begriff "Scrum" kommt in keinem
Projektdokument vor (per Volltextsuche geprüft) — weder im
Governance-Regelwerk noch in den Retrospektiven-Abschnitten noch in
Redmine. Was folgt, ist deshalb keine Innensicht ("wir haben Scrum
gemacht"), sondern eine nachträgliche Zuordnung: Es wird gezeigt, wo
tatsächlich gelebte Projektpraktiken zu Scrum-Rollen und -Artefakten
funktional äquivalent sind — mit Fundstelle (Datei/Zeile bzw.
Ticketnummer), nicht als Behauptung. Wo die Praxis von einem
Lehrbuch-Scrum abweicht, wird das explizit benannt statt glattgebügelt.

**Verwandtes Dokument:** [`Regelwerk/README.md`](Regelwerk/README.md)
bündelt alle den hier zitierten Regeln zugrunde liegenden Quellen
(projektinterne KONZEPT-Dateien plus projektübergreifende
DokuWiki-Regeln) an einem Ort, unabhängig vom gitserver/DokuWiki-
Zugriff lesbar — inklusive einer expliziten Auflistung, wo die
tatsächliche Projektpraxis vom generischen Regelwerk abweicht.

**Quellenbasis:** `Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
(v2.9, Governance-Regelwerk G1–G18 mit drei dokumentierten
Retrospektiven), `Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md`,
`Docs/KONZEPT_Wiki-Autonomie-Demonstration.md`, `CLAUDE.md`,
`scripts/README.md`, Git-Historie (276 Commits, 2026-07-18 bis
2026-07-27), Redmine-API (12 Meilensteine, 138 Tickets zum
Erstellungszeitpunkt, EPICs #40 und #127 als Beispiele).

---

## 1. Rollenbild: zwei Parteien statt drei

Scrum kennt klassisch Product Owner, Scrum Master und Development Team
als getrennte Rollen. In FritzBoxAnalyse gibt es nur zwei Parteien —
Jörg Simbrig und den KI-Agenten (Claude Code) —, die sich drei
Funktionen teilen. Das Leitprinzip dazu steht in
`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`, Abschnitt 0
(Zeile 36–46): Jörg wird dort wörtlich als **"Auftraggeber und Aufsicht,
nicht Prozess-Gate"** beschrieben — eine bewusste Abgrenzung von einem
Modell, in dem der Mensch jeden Schritt freigeben müsste.

### 1.1 Product-Owner-Funktion — bei Jörg, mit klarer Grenzlinie

Die Grenze, welche Entscheidungen beim Auftraggeber liegen, ist nicht
implizit erraten, sondern als eigene Regel kodifiziert: **G5**
("Rückfrage nur für Auftraggeber-Entscheidungen", Zeile 646–650) zählt
abschließend auf, was der Agent NICHT selbst entscheiden darf:
Scope-/Zieländerungen, finanzielle Fragen, Zugriffe auf externe Systeme
Dritter, sicherheitsrelevante Grundsatzfragen, physische Schritte. Der
Rest — die überwiegende Mehrheit der Tickets — entscheidet der Agent
selbst.

Reale Belege für PO-Entscheidungen:
- Ticket #47: die Vorgabe "es muss immer ein Fenster geben, das
  Tray-Icon wird optional" wird in der Retrospektive nach M3/M4
  ausdrücklich als **direkte Vorgabe Jörgs** verzeichnet (Zeile
  176–182) — eine Architekturentscheidung mit Produktcharakter, keine
  technische Detailfrage.
- Tickets #92 (NAT-Typ-Erkennung, externer STUN-Anbieter) und #93
  (Homeplug-Datenrate) sind reale Rückfrage-Tickets: der Agent legt die
  Optionen vor, entscheidet aber nicht selbst, weil ein externer
  Systemzugriff bzw. eine Zielkonflikt-Abwägung betroffen ist.
- EPIC #127 (Meilenstein M11, Veröffentlichung als Autonomie-
  Demonstration): eine wörtliche, weitreichende Scope-Weisung Jörgs
  ("dies gilt NUR für dieses Projekt! keine regel darf verändert oder
  angepasst werden…", 2026-07-27) — eine klassische PO-Entscheidung mit
  Tragweite über ein einzelnes Ticket hinaus.
- Abnahme als laufender Rückkanal statt Sprint-Review-Termin: Abschnitt
  4.2 (Zeile 616–618) beschreibt den Ticketstatus "Feedback" — Jörg kann
  jederzeit ein beliebiges Ticket dorthin verschieben und kommentieren
  (Kurskorrektur, Einspruch, neue Information); solche Tickets haben in
  der nächsten Agenten-Session automatisch Vorrang vor neuen Tickets.
  Das ist funktional eine PO-Abnahme, aber ereignisgetrieben statt an
  einen festen Termin gebunden.

### 1.2 Scrum-Master-Funktion — geteilt, situativ, ohne dritte Person

Hier zeigt sich die deutlichste Abweichung von einem Lehrbuchmodell: es
gibt keine dritte Person, die ausschließlich Prozesshüter ist. Die
Funktion wird von beiden Seiten je nach Anlass übernommen.

**Jörg als Prozesshüter** greift dort ein, wo der Agent einen realen
Regelverstoß begeht und der Mensch ihn bemerkt:
- Nutzerhinweis "ich sehe gar nicht welche Skripte du benutzt" führte
  direkt zu **G18** (Zeile 348–355): Workflow-Skripte müssen versioniert
  im Repository liegen statt nur im flüchtigen Scratchpad.
- Ein Hinweis zum verspäteten Statuswechsel führte zu **G17** (Zeile
  356–363): der Ticketstatus muss auf "In Bearbeitung" wechseln, sobald
  die Arbeit tatsächlich beginnt, nicht erst kurz vor dem Abschluss.

**Der Agent als Prozesshüter seiner selbst** übernimmt die Funktion, wo
kein Mensch im Fluss steht, um sie auszuüben:
- **G10** (Rollenwechsel-Selbstreview, Zeile 668–679) ist im Kern eine
  Reviewer-/Scrum-Master-Funktion, die sich der Agent selbst auferlegt
  — die Regel benennt das explizit: der bewusste Perspektivwechsel
  "ersetzt den fehlenden menschlichen Reviewer".
- **G11** (Zeile 680–689, "eigene Daten vor externer Ursache") ist eine
  vom Agenten selbst etablierte Disziplin zur Beseitigung von
  Prozess-Blockaden (blockierte Statuswechsel wegen übersehener
  `blocks`-Relationen) — entstanden, nachdem in der ersten Retrospektive
  eine solche Blockade fälschlich als Systemregression gedeutet wurde.
- Die drei dokumentierten Retrospektiven selbst (siehe Abschnitt 3
  unten) werden vom Agenten verfasst und strukturiert — er moderiert
  damit seine eigene Prozessverbesserung, während Jörgs Beitrag darin
  aus konkreten Korrekturanlässen besteht (die G17/G18 auslösenden
  Hinweise), nicht aus einer moderierenden Rolle im Retro-Termin selbst
  (es gibt keinen solchen Termin).

### 1.3 Development-Team-Funktion — beim Agenten, mit eingebauter Selbstkontrolle

Der Agent trägt die Umsetzung vollständig allein, mit einem
Selbstorganisationszyklus, der in Abschnitt 3 ("Betriebsmodell", Zeile
515–539) beschrieben ist: offene Tickets abfragen → priorisieren
(Reihenfolge: Feedback-Tickets zuerst, dann laufende "In
Bearbeitung"-Tickets, dann neue nach Priorität, sonst Selbstplanung
eines neuen Zuschnitts) → lokalen Arbeitsbaum-Zustand prüfen →
arbeiten → am Sitzungsende den Zwischenstand so dokumentieren, dass eine
andere Instanz nahtlos übernehmen könnte.

Die Selbstkontrolle vor jedem Abschluss ist mehrstufig und nicht nur
behauptet, sondern belegt wirksam:
- Ein vierstufiges Testkonzept (Abschnitt 4.4, Zeile 839–913): Unit-Tests
  immer, Fake-Verbindungstests bei jedem Systemkontakt, ein Realtest
  gegen das echte System als Pflicht vor "Erledigt" bei
  Systemkontakt-Tickets, ein fokus-neutraler GUI-Realtest bei
  tkinter-Änderungen.
- G10-Selbstreview fand real einen Bug: bei Ticket #65 fehlte ein
  Eintrag in der Ampel-Farbtabelle, entdeckt durch aktives Grep über
  alle Verwendungsstellen des geänderten Symbols (Zeile 264–273) — ein
  Beleg, dass die Regel nicht nur auf dem Papier steht.
- Ticket #48 zeigt eigenständige Architekturarbeit im Ticket-Journal
  dokumentiert ("Entscheidung für Callback-Injektion statt
  State-Container, da das Projekt durchgängig dieses Muster nutzt") und
  eine Fortsetzung nach einem durch Session-Limit abgebrochenen
  vorherigen Lauf — ohne Rückfrage an Jörg, komplett aus dem
  dokumentierten Zwischenstand heraus rekonstruiert.

### 1.4 Innerhalb der Development-Team-Funktion: mehrere Rollen in einer Instanz

Die bisherige Darstellung ordnet "Development Team" pauschal dem
Agenten zu — das verdeckt, dass innerhalb eines einzigen
Ticket-Durchlaufs mehrere, in echtem Scrum getrennte Funktionen
nacheinander von derselben Instanz eingenommen werden. Das ist keine
nachträgliche Interpretation dieser Analyse, sondern im Regelwerk
selbst so benannt: die zentrale Regel für den Review-Schritt heißt
wörtlich **"G10 — Rollenwechsel-Selbstreview"** (Zeile 668), nicht nur
"Selbstreview". Der Rollenwechsel ist damit ausdrücklicher
Regelungsgegenstand, nicht nur eine Beobachtung von außen.

Konkret durchläuft ein einzelnes Ticket typischerweise diese Abfolge
unterschiedlicher Funktionen, alle in derselben Agenteninstanz:

- **Planer/Estimator:** beim Anlegen bzw. Zuschneiden eines Tickets wird
  `estimated_hours` gesetzt (G14) und die Beziehung zu anderen Tickets
  als Graph modelliert (Abschnitt 4, Zeile 561–562) — das ist die
  Sprint-Planning-Funktion in Miniatur, pro Ticket statt pro Sprint.
- **Autor/Entwickler:** die eigentliche Implementierung inklusive
  Architekturentscheidungen (Beleg Ticket #48, s. o.).
- **Tester:** Ausführung des vierstufigen Testkonzepts (4.4) — eine von
  der Implementierung fachlich unterscheidbare Tätigkeit, die geübte
  Scrum-Teams oft ebenfalls in Personalunion, aber mit wechselnder
  Aufmerksamkeitshaltung ausüben.
- **Reviewer/Prüfer:** G10 selbst beschreibt den Wechsel in dieser
  Funktion mit einer expliziten Gegenüberstellung zweier Blickrichtungen
  auf denselben Diff — "nicht als Autor ('was wollte ich bauen'),
  sondern als kritischer Prüfer ('was ist hier falsch, unvollständig,
  gegen die Akzeptanzkriterien oder das Regelwerk?')" (Zeile 671–673).
  Das Ergebnis dieses Rollenwechsels wird eigens dokumentiert (Befunde
  oder ausdrücklich "keine Befunde" in der MR-Beschreibung/als
  MR-Kommentar) — real wirksam belegt am Ampel-Farbtabellen-Fund bei
  Ticket #65.
- **Genehmiger/Merger:** der eigentliche Merge-Vollzug nach
  abgeschlossenem Review ist im Regelwerk als eigener Schritt mit
  eigenen Voraussetzungen benannt (G4: Selbst-Merge erst nach real
  geprüften Akzeptanzkriterien, dokumentierten Testnachweisen,
  eingehaltenem 5-Gebote-Standard) — organisatorisch von der Prüfung
  getrennt, auch wenn zeitlich unmittelbar aufeinanderfolgend.
- **Dokumentator/Verwalter:** Abschlussnotiz mit Aufwandsvergleich (G14),
  Branch-Verlinkung (G12/G13), Ticketstatus-Pflege (G17) — eine von
  Implementierung und Review nochmals unterscheidbare, eher
  administrative Funktion.

Das Regelwerk erkennt die Grenzen dieses Modells selbst an, statt sie
zu verschweigen: Zeile 676–679 sieht ausdrücklich vor, bei besonders
kritischen Änderungen (Messlogik, Sicherheit, Datenbank-Schema) "eine
getrennte Agenteninstanz/zweite Rollenidentität für das Review"
heranzuziehen, **sobald eine solche eingerichtet ist** — und Zeile
1017–1020 vermerkt im offenen Punkte-Abschnitt, dass "G10-Selbstreview
bisher immer solo (keine zweite Agenteninstanz verfügbar)" lief, mit der
offenen Frage, "ob echte Rollenwechsel-Reviews den Unterschied machen,
den sich das Konzept davon verspricht". Das Konzept selbst markiert den
Rollenwechsel damit als **bewusst unvollständige Notlösung** — ein
disziplinierter Perspektivwechsel innerhalb derselben Instanz, nicht als
gleichwertiger Ersatz für eine tatsächlich zweite, unabhängige Instanz.

Diese Selbsteinschätzung deckt sich mit einer bekannten Grenze von
Selbstreview generell (unabhängig davon, ob ein Mensch oder ein Agent
es ausführt): blinde Flecken des Autors — Annahmen, die beim Schreiben
plausibel wirkten und deshalb beim eigenen Nochmal-Lesen seltener
auffallen als einem unabhängigen Dritten — werden durch einen
Perspektivwechsel *innerhalb* derselben Instanz nur teilweise
kompensiert. Der reale G10-Fund bei Ticket #65 zeigt, dass die Methode
nicht wirkungslos ist; er beweist aber nicht, dass sie ebenso viele
Fehler findet wie ein tatsächlich zweiter, unabhängiger Prüfer — dazu
gibt es im Projekt (Stand dieser Analyse) keinen Vergleichsfall, da eine
zweite Rollenidentität laut obigem Zitat noch nicht eingerichtet wurde.

---

## 2. Sprints/Meilensteine — thematisch, nicht zeitgebunden

Ein zentraler Unterschied zu klassischem Scrum: Meilensteine sind keine
festen Zeitboxen, sondern inhaltlich abgegrenzte Abschnitte mit einer
harten Sequenzregel. `KONZEPT.md` §8 (Zeile 231–239) formuliert das
explizit: "Jeder Meilenstein endet lauffähig; nicht mit 2 beginnen,
bevor 1 gegen eine echte FritzBox verifiziert ist." Das ist eine
Abhängigkeitskette, kein Kalenderrhythmus.

| Meilenstein | Thema | Tickets gesamt | davon offen |
|---|---|---|---|
| M1 | Kern-Messung | 11 | 0 |
| M2 | Einrichtungsassistent + Tray + Störungs-Marker | 4 | 0 |
| M3 | Korrelation + Bericht | 6 | 0 |
| M4 | EXE-Build (Nuitka) | 9 | 1 |
| M5 | Feldtest an realem Anschluss | 11 | 5 |
| M6 | Diagnose-Ausbau Stufe A | 9 | 0 |
| M7 | Diagnose-Ausbau Stufe B | 10 | 0 |
| M8 | Diagnose-Ausbau Stufe C | 7 | 0 |
| M9 | Diagnose-Ausbau Stufe D | 3 | 0 |
| M10 | Autonome, markerunabhängige Leitungsbewertung | 6 | 2 |
| M11 | Veröffentlichung als Redmine-Demo | 1 | 1 |

Das Redmine-Feld `due_date` ist bei allen zwölf Versionen faktisch
ungenutzt ("fällig: -") — es gibt also keine geplanten Enddaten auf
Meilenstein-Ebene. Aufwandsschätzung existiert dagegen sehr wohl, aber
auf Ticket-Ebene: `estimated_hours` ist über **G14** verpflichtend, mit
Soll-Ist-Abgleich in der Abschlussnotiz.

Ein Beleg dafür, dass "ein Sprint" in diesem Projekt eher eine
ununterbrochene Arbeitsserie als ein Kalenderzeitraum ist: die dritte
Retrospektive (nach M6–M9) beschreibt, dass 27 Tickets/MRs "im Rahmen
eines einzigen Dauerauftrags […] ohne jede Nutzerinteraktion"
durchlaufen wurden (Zeile 244–248) — vier komplette Meilensteine in
einem einzigen, ununterbrochenen Agentenlauf.

---

## 3. Retrospektiven — die eigentliche Scrum-Substanz dieses Projekts

Hier ist die Parallele am stärksten und am besten belegt: das
Governance-Dokument enthält drei explizit als "Retrospektive"
bezeichnete Abschnitte, die nach abgeschlossenen Meilenstein-Gruppen
verfasst wurden und jeweils in konkrete Regeländerungen münden — exakt
die Funktion einer Sprint-Retrospektive (Was lief gut? Was ändern wir?
→ Prozessanpassung für die nächste Iteration).

### Retrospektive 1 (2026-07-19, nach M1+M2)

Grundlage: 18 Tickets (#5–#22), 14 Merge Requests, 30 Commits, 104 Tests.

**Bewährt, unverändert fortgeführt:** die Grundkette
Ticket→Branch→Selbstverifikation→G10-Review→Merge→Notiz; das
zweistufige Testmuster (Fake-Verbindung, dann Realtest); die Regel,
dass `[MENSCH]`-markierte Tickets nur sich selbst blockieren; die
Scope-Disziplin bei Ticket #17; Realtests deckten in #21/#22 echte Bugs
auf, statt nur die Theorie zu bestätigen.

**Korrigiert, mit unmittelbarer Prozessfolge:**
- G3 wurde real gebrochen — ein Doku-Commit ging direkt auf `main` statt
  über Branch+MR. Folge: G3 wurde präzisiert, um klarzustellen, dass sie
  ausnahmslos für *jede* Datei gilt, nicht nur Code.
- Redmine verwirft unzulässige Feldänderungen still mit HTTP 204 ohne
  Fehlermeldung. Folge: verpflichtende GET-Nachprüfung nach jedem
  Schreibzugriff.
- Eine übersehene `blocks`-Relation wurde fälschlich als
  Systemregression gedeutet. Folge: **neue Regel G11** (zuerst eigene
  Daten/Blockaden prüfen, dann externe Ursache vermuten).
- G6 war zu vage formuliert. Folge: das vierstufige Testkonzept (4.4)
  wurde neu eingeführt.

### Retrospektive 2 (2026-07-20, nach M3/M4)

Grundlage: Tickets #29–#48, drei Realtest-Zusatztickets, ein
Nutzerfeedback-Ticket.

**Bewährt:** parallele Hintergrund-Agenten mit knapp gekapselten
Aufträgen funktionieren; Architektur-Lücken, die ein Realtest aufdeckt,
werden als eigenes Ticket behandelt statt nebenbei mitgeflickt (#44);
Root-Cause-Eingrenzung per Ausschlussverfahren statt Ratespiel
(Tray-Icon-Befund); Nutzerfeedback kann eine Architekturregel auslösen,
nicht nur einen Bugfix (#47); die `precedes`-Relation verhindert
Merge-Konflikte zwischen parallel laufenden Agenten.

**Korrigiert:**
- Ein Subagent brach durch ein Session-Limit ab, der Zwischenstand war
  aber vollständig aus dem Ticket-Journal rekonstruierbar. Lehre:
  niemals auf das Agentengedächtnis allein verlassen, immer in Tickets
  dokumentieren.
- GUI-Tests störten aktiv den Nutzerfokus (Mausklicks/Fenster-Aktivierung
  während der Testausführung). Folge: **neue Regel G15**
  (fokus-neutrale GUI-Tests).
- Windows-Nachrichten wie `SendMessage`/`BM_CLICK` funktionieren nicht
  zuverlässig gegen tkinter-Widgets. Folge: Ersatzverfahren
  (`.invoke()`, `after()`, synthetische Events) als neue Teststufe 4
  im Testkonzept.
- Eigene Testartefakte wurden von echten Bugs unterschieden, bevor ein
  Fehlerticket eröffnet wurde — als bewusste Disziplin festgehalten.

### Retrospektive 3 (2026-07-23, nach M6–M9)

Grundlage: Ticket #65 sowie #75–#91, 27 Tickets/MRs in einem
ununterbrochenen Dauerauftrag ohne Rückfrage.

**Bewährt:** ein langer Dauerauftrag ohne Rückfrage ist diszipliniert
durchhaltbar, solange die Regel "bei Fragen: Ticket statt Frage" gilt;
G10-Selbstreview fand den bereits erwähnten Ampel-Farbtabellen-Bug real
durch aktives Grep; zusammengeführte Analysefunktionen erwiesen sich
gegenüber konkurrierenden Einzelregistrierungen als robuster.

**Korrigiert, mit der höchsten Regeldichte einer einzelnen
Retrospektive:**
- Sechs reale Abweichungen zwischen Ticket-Text und tatsächlichem
  Systemverhalten wurden gefunden (falsche TR-064-Aktionsnamen,
  fehlendes `TTL=`-Feld bei IPv6-Antworten, falsches WLAN-Band bei
  DFS-Kanälen, fehlender Datenratenwert bei Homeplug, ein leerer
  Rückgabewert bei NIC-Energiesparen, eine falsche
  Funktionssignatur-Annahme). Folge: **neue Regel G16** — jede
  Einzelannahme wird live gegen das reale System verifiziert, mit einer
  dreistufigen Reaktion je nach Tragweite der Abweichung.
- Workflow-Skripte lagen nur im flüchtigen Scratchpad statt im Repo, auf
  Nutzerhinweis korrigiert. Folge: **neue Regel G18**.
- Der Ticketstatus wechselte zu spät auf "In Bearbeitung", auf
  Nutzerhinweis korrigiert. Folge: **neue Regel G17**.
- Ein einmaliger, flaky Testfehlschlag (`pystray.Icon`) wurde isoliert
  reproduziert, bevor er einem Code-Bug zugeschrieben wurde — verhindert
  eine Fehlkorrektur an funktionierendem Code.

### Weitere, nicht als "Retrospektive" betitelte, aber gleichartige Korrekturzyklen

- 2026-07-23: Das Redmine-Wiki war seit dem 2026-07-19 verwaist,
  obwohl eine eigene Regel (G8) dessen Pflege vorschreibt — erkannt und
  in einem eigenen Teilkonzept (`KONZEPT_Projektorganisation_Wiki-Nutzung.md`)
  neu geregelt: Redmine-Wiki als Entscheidungslog, GitLab-Wiki als
  technisches Handbuch, mit klarer Aufgabentrennung.
- 2026-07-27: Abschnitt 7a erweitert die Governance nicht durch eine
  neue G-Regel, sondern durch eine explizit als **projektspezifische
  Ausnahme** gekennzeichnete Erweiterung des Veröffentlichungsumfangs
  (siehe Abschnitt 5 unten) — mit der ausdrücklichen Klarstellung, dass
  das übergreifende Regelwerk selbst unverändert bleibt.

---

## 4. Backlog-Management: Epic-Muster statt zwei getrennter Backlogs

Es gibt kein separates Product Backlog und Sprint Backlog als zwei
Artefakte — Redmine selbst ist das einzige Backlog, gefiltert über
Meilenstein-Zuordnung und Priorität. Was die Funktion eines groben
Product Backlogs übernimmt, ist das **Epic-Muster** (Abschnitt 4.1,
Zeile 575–602): ein grobes Sammelticket wird angelegt, wenn der Umfang
noch nicht feststeht, ausdrücklich als grob gekennzeichnet (sonst
Verstoß gegen die Ehrlichkeitsregel G9). Sobald Details klar sind, wird
es per `parent_issue_id` zum Elternticket, die konkreten Arbeitsschritte
werden eigene Kind-Tickets — das ist die Funktion eines Sprint-Backlog-
Zuschnitts, aber fließend statt an einen Planungstermin gebunden.

Zwei reale Beispiele belegen das Muster an beiden Enden seiner
Entwicklung:
- **EPIC #40** ("M5 Projektabschluss-Dokumentation"): ursprünglich ein
  reines Sammelticket für vier Abschlusstickets (#25–#28), mit dem
  Vermerk, dass die feinere Zerlegung erst erfolgt, "sobald der
  konkrete Umfang nach dem Feldtest bekannt ist" — ein bewusst
  unfertiger Zuschnitt, `done_ratio: 25`.
- **EPIC #127** (Veröffentlichung als Autonomie-Demonstration): bereits
  vollständig in acht Kind-Tickets (#128–#134 sowie Folgetickets)
  heruntergebrochen, mit übergeordneten Akzeptanzkriterien und einer
  Zwei-Phasen-Struktur (GitLab, dann GitHub).

Die "Selbstplanung" (Zeile 546–574) übernimmt praktisch die
Sprint-Planning-Funktion: der Agent zerlegt einen Meilenstein
eigenständig in atomare Tickets mit Ziel, Akzeptanzkriterien, Tracker,
Meilenstein-Zuordnung, Redmine-Beziehungen (`precedes`/`blocks`) und
Aufwandsschätzung — und plant dabei explizit als Abhängigkeitsgraph,
nicht als lineare Liste, damit Parallelisierbarkeit im Gantt-Diagramm
sichtbar wird (Zeile 561–562).

---

## 5. Definition of Done

Ein wiederkehrendes, über praktisch alle geprüften Tickets hinweg
konsistentes Kriterienset, bevor ein Ticket als "Erledigt" gilt oder ein
Merge Request gemergt wird:

- **G6:** kein Merge und kein "Erledigt" ohne einen tatsächlich
  ausgeführten, dokumentierten Testnachweis — ein bloßer Exit-Code
  reicht ausdrücklich nicht ("Windows-`ping` liefert Exit 0 auch bei
  'Zielhost nicht erreichbar'", Zeile 908–912).
- **G4:** Selbst-Merge ist erst zulässig, wenn (a) die
  Akzeptanzkriterien real geprüft wurden, (b) Testnachweise in der
  MR-Beschreibung dokumentiert sind, (c) die fünf obersten Gebote
  eingehalten wurden.
- **G10:** verpflichtendes Selbstreview aus einer bewussten
  Reviewer-Perspektive vor jedem Merge, das Ergebnis wird in der
  MR-Beschreibung oder einem MR-Kommentar festgehalten.
- Das vierstufige Testkonzept (Abschnitt 4.4) legt fest, welche
  Teststufe für welche Art von Änderung zwingend ist.
- **G12/G13:** Traceability als Teil von "fertig" — der Feature-Branch
  bleibt nach dem Merge erhalten, die Abschlussnotiz verlinkt ihn
  direkt, der MR nennt die Ticketnummer.
- **G14:** die Abschlussnotiz enthält verpflichtend einen
  Soll-Ist-Aufwandsvergleich, real belegt in Ticket #48: "Realer
  Aufwand: ca. 2,5h (geschätzt: 2h)".

Ticket #48 zeigt das komplette Kriterienset an einem Beispiel
ausbuchstabiert (Akzeptanzkriterien a–h, u. a. "(f) mypy strict/ruff/
pytest grün; (g) REALER Nachweis […]; (h) via MR mit G10-Selbstreview
gemergt").

---

## 6. Daily-artige Mechanismen: kontinuierlich statt terminiert

Es gibt keinen festen täglichen Rhythmus, aber einen funktional
äquivalenten, ereignisgetriebenen Kommunikationsfluss über das
**Ticket-Journal**: jedes Ticket erhält beim Arbeitsbeginn eine
Plan-Notiz (G1) und beim Abschluss eine Abschlussnotiz (G4/G12/G14) —
ein durchgehendes, asynchrones Status-Update statt eines synchronen
15-Minuten-Meetings.

**G17** ist explizit auf genau diesen Sichtbarkeitszweck zugeschnitten:
der Ticketstatus wechselt auf "In Bearbeitung", sobald die Arbeit
tatsächlich beginnt, "damit der Mensch, der den Fortschritt nur über
das Redmine-Dashboard verfolgt […], nicht denkt, es werde gerade an gar
nichts gearbeitet" (Zeile 356–363, 818–825) — eine Regel, die den
fehlenden direkten Einblick in den Agentenkontext ausdrücklich durch
einen Status-Update-Mechanismus kompensiert.

Abschnitt 4.5 ("Aufsicht und Eingriff", Zeile 914–923) beschreibt ein
passives Pull-Modell: Jörg hat jederzeit volle Sicht über
Dashboard, Aktivität und Journale, statt dass ein aktiver
Synchronisationstermin nötig wäre. Die "Session-Ende"-Regel (Zeile
531–534) — kein Ticket bleibt in einem undokumentierten
Zwischenzustand — entspricht funktional einer Übergabedokumentation
zwischen Arbeitseinheiten, unabhängig davon, ob die nächste Session
vom selben oder einem anderen Agentenlauf bearbeitet wird.

---

## 7. Increment: durch Disziplin statt durch Pipeline erzwungen

Ein wesentlicher struktureller Unterschied zu vielen Scrum-Teams: es
gibt keine CI/Pipeline, die ein Increment automatisch absichert
(Abschnitt 1.3, Zeile 422 vermerkt das Fehlen ausdrücklich). Die
Increment-Garantie — nach jedem Merge ein potenziell auslieferbarer
Stand — wird stattdessen vollständig durch die Kombination aus G3
(ausnahmslos über Branch+MR), G6 (Testpflicht vor Merge) und G4
(Selbst-Merge-Kriterien) sichergestellt, ohne automatisierte
Durchsetzung.

Auf Meilenstein-Ebene gilt zusätzlich die bereits zitierte Regel aus
`KONZEPT.md` §8: "Jeder Meilenstein endet lauffähig" — eine
Increment-Garantie eine Ebene über der einzelnen MR.

Die Commit-Historie bestätigt, dass die Kette Ticket→Branch→Commit→Merge
tatsächlich durchgängig eingehalten wurde: praktisch jeder
Feature-Commit wird unmittelbar von einem
`Merge branch 'feature/<nr>-…' into 'main'`-Commit gefolgt (z. B.
Merge von `feature/116…` direkt im Anschluss an den zugehörigen
Implementierungs-Commit für Ticket #116). Insgesamt 276 Commits über
acht Kalendertage (18.–27.07.2026), mit deutlichen Spitzen an einzelnen
Tagen (63 Commits am 23.07., 58 am 22.07.) — eine sehr hohe, aber
ungleichmäßige Kadenz, konsistent mit den in Retrospektive 3
beschriebenen langen, rückfragefreien Arbeitsserien.

---

## 8. Zusammenfassende Einordnung

Der in FritzBoxAnalyse gelebte Prozess ist **funktional Scrum-artig,
strukturell aber ein Zwei-Parteien-Modell** statt des klassischen
Drei-Rollen-Schemas:

- Die **Product-Owner-Funktion** liegt klar und mit einer kodifizierten
  Grenzlinie (G5) bei Jörg — hier ist die Parallele am saubersten.
- Die **Scrum-Master-Funktion** existiert nicht als eigene Person,
  sondern als geteilte Praxis: Jörg greift bei realen Regelverstößen
  korrigierend ein (G17, G18 entstanden so), der Agent übernimmt die
  laufende Selbstkontrolle für sich selbst (G10, G11) und moderiert die
  eigenen Retrospektiven.
- Die **Development-Team-Funktion** liegt vollständig beim Agenten —
  aber selbst darin steckt kein einzelner, undifferenzierter Job,
  sondern eine Abfolge bewusst getrennter Funktionen in derselben
  Instanz: Planer/Estimator, Autor, Tester, Reviewer/Prüfer,
  Genehmiger/Merger und Dokumentator. G10 benennt diesen Wechsel wörtlich
  als "Rollenwechsel-Selbstreview" und beschreibt ihn als bewussten
  Ersatz für den fehlenden menschlichen Reviewer — mit einer vom
  Regelwerk selbst offen eingeräumten Grenze: eine echte zweite,
  unabhängige Agenteninstanz für kritische Reviews ist vorgesehen, aber
  bisher (Stand dieser Analyse) nicht eingerichtet.
- **Sprints** existieren nicht als Zeitboxen, sondern als thematisch
  abgegrenzte, sequenziell abhängige Meilensteine (M1–M11), teils in
  sehr langen, ununterbrochenen Arbeitsserien durchlaufen.
- **Retrospektiven** sind das am dichtesten belegte Scrum-Element: drei
  explizit benannte, mit klaren "bewährt/korrigiert"-Abschnitten und
  jeweils unmittelbaren, nachvollziehbaren Regeländerungen (G11, G15–G18
  entstanden alle direkt aus einer Retrospektive oder einem
  gleichartigen Korrekturanlass).
- Ein **Product Backlog** im engeren Sinn existiert nicht getrennt vom
  Sprint Backlog — das Epic-Muster übernimmt die Funktion einer groben
  Vorausplanung, die bei Bedarf in konkrete Tickets zerlegt wird.
- Die **Definition of Done** ist ungewöhnlich präzise kodifiziert (G4,
  G6, G10, G12–G14) und wird ohne automatisierte Pipeline rein durch
  Agentendisziplin durchgesetzt — real wirksam belegt (Ticket #65,
  G10-Fund).
- **Daily-Kommunikation** findet asynchron über das Ticket-Journal statt
  einem synchronen Termin statt, mit G17 als expliziter Regel für
  Status-Sichtbarkeit.

Bemerkenswert als Abschluss dieser Analyse: Das Projekt hat inzwischen
selbst begonnen, diesen Prozess offenzulegen. Seit EPIC #127
(Meilenstein M11) ist die Veröffentlichung des gesamten hier
beschriebenen Governance-Apparats — nicht nur des fertigen Produkts —
ein eigenes Projektziel, mit der ausdrücklichen Vorgabe Jörgs, dass dies
eine einmalige, projektspezifische Ausnahme ist und keine
projektübergreifende Regel verändert.
