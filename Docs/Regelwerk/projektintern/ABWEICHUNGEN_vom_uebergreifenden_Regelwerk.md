# Abweichungen von den projektübergreifenden DokuWiki-Regeln

**Erstellt:** 2026-07-27, im Rahmen von Ticket #139 (EPIC #127).
**Zweck:** Wo die tatsächlich in FritzBoxAnalyse gelebte Praxis vom
generischen, projektübergreifenden Regelwerk aus
`../uebergreifend-aus-dokuwiki/` abweicht, wird das hier **explizit
benannt und begründet** — statt die Abweichung stillschweigend zu
übernehmen oder zu verschleiern. Das ist selbst eine Anwendung der
obersten Gebote (Ehrlichkeit, Fakten strikt von Hypothese trennen):
eine Abweichung, die nicht als solche kenntlich gemacht wird, sieht wie
eine übersehene Regel aus, nicht wie eine bewusste Entscheidung.

---

## 1. Sprache: durchgehend Deutsch statt Englisch-Pflicht

**Generische Regel** (`github_publication_policy.md`, Pflicht 2 vor
jedem Merge auf `main`): "Alles auf Englisch — Kommentare,
Commit-Messages, Docs. Kein deutsches Wort in publizierten Dateien."

**Tatsächliche Praxis in FritzBoxAnalyse:** Durchgehend Deutsch — Code-
Kommentare, Docstrings, Commit-Messages, alle `Docs/`-Dateien, Redmine-
Tickets, generierte Wiki-Seiten.

**Grundlage der Abweichung:** Die generische Regel sieht selbst diese
Ausnahme vor: "Sprache: Englisch ist Default für internationale
Projekte; bei klar einsprachiger Zielgruppe (privates Werkzeug) darf
abgewichen werden — bewusst entscheiden und dokumentieren." Genau diese
Bedingung trifft zu: FritzBoxAnalyse ist ein privates Werkzeug für
Jörg (und ggf. seine Mitspieler, Ursprung siehe die ODT-Datei zum
Delta-3-Problem), keine internationale Bibliothek. Die Entscheidung für
Deutsch wurde nicht neu getroffen, sondern zieht sich seit dem ersten
Commit konsistent durch das gesamte Projekt.

**Konsequenz für die geplante GitHub-Veröffentlichung:** bleibt so —
keine nachträgliche Übersetzung vorgesehen (im Unterschied zur
generischen Regel, die für andere Projekte eine Übersetzungspflicht vor
Veröffentlichung vorsieht).

---

## 2. Branch-Strategie: direkt `feature → main` statt vierstufiger Hierarchie

**Generische Regel** (`git_github_ruleset.md`): `feature/* → develop →
release/<X> → main`, mit `main` als sauberem, englischem,
publikationsreifem Stand und `main_de` als separatem, archiviertem
Deutsch-Zweig.

**Tatsächliche Praxis in FritzBoxAnalyse:** direkter Weg `feature/<nr>-
<name> → main` (siehe G3 in
`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`, Zeile
630–632). Es gibt kein `develop`, kein `release/*`, kein `main_de` —
`main` ist zugleich Integrations- und (künftiger) Publikationsstand.

**Grundlage der Abweichung:** Eine direkte Folge aus Abweichung 1 —
ohne Übersetzungspflicht entfällt der Hauptzweck des
`release/*`-Zwischenschritts (Squash + Übersetzung vor Veröffentlichung).
G3 selbst benennt den Grund für den direkten Fluss anders: Nachvollzieh-
barkeit und Audit, nicht Freigabe-Gate — ein zusätzlicher
`develop`-Integrationsschritt hätte in einem Ein-Personen-plus-Agent-
Projekt keinen Mehrwert gebracht, den G3 nicht bereits über MR-Pflicht
und G10-Selbstreview abdeckt.

**Konsequenz für die geplante GitHub-Veröffentlichung:** Wegen der
projektspezifischen Ausnahme in `KONZEPT_Projektorganisation_Wiki-Nutzung.md`
Abschnitt 7a wird für FritzBoxAnalyse *zusätzlich* von der generischen
Vorgabe abgewichen, nur Standard-Branches zu veröffentlichen —
**sämtliche** Branches (auch bereits gemergte Feature-Branches) werden
mitveröffentlicht, weil die vollständige Nachvollziehbarkeit selbst der
Nachweis ist, den das Projekt als Autonomie-Demonstration erbringen
soll. Diese zweite Abweichung gilt ausdrücklich **nur für dieses
Projekt** (wörtliche Vorgabe Jörg, siehe EPIC #127).

---

## 3. Redmine statt GitLab-Issues als primäres Ticketsystem

**Generische Regel:** kein explizites Vorbild in den abgerufenen
DokuWiki-Regeln — diese setzen implizit GitHub Issues oder gar kein
strukturiertes Ticketsystem voraus (die Ruleset-Dateien sprechen nur von
Branches/MRs, nicht von einem Ticket-Backend).

**Tatsächliche Praxis in FritzBoxAnalyse:** vollständiges Redmine-
Ticketsystem auf gitserver als primäre Steuerungsebene (Meilensteine,
EPICs, Beziehungen, Journal), GitLab nur für Branches/MRs.

**Grundlage der Abweichung:** kein Widerspruch im engeren Sinn, sondern
eine Erweiterung, die durch den spezifischen Projektzweck begründet ist
(Erprobung autonomer KI-Agent-Projektführung mit Redmine/GitLab-
Kombination, siehe EPIC #127-Beschreibung). Für die GitHub-Phase ergibt
sich daraus die in Ticket #135 zu klärende Frage, ob Redmine-Tickets als
GitHub Issues oder als reine Wiki-Nachbildung übertragen werden — bei
Ticket-Anlage von #135 noch offen.

---

## 4. Keine automatisierte CI/Pipeline

**Generische Regel** (`git_github_ruleset.md`, Absolute Verbote): "Merge
ohne grünes CI" ist verboten — setzt also eine CI-Pipeline als
Normalfall voraus.

**Tatsächliche Praxis in FritzBoxAnalyse:** keine CI/Pipeline
eingerichtet (`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`,
Abschnitt 1.3 vermerkt das Fehlen ausdrücklich). Stattdessen wird die
Increment-Garantie vollständig durch Agentendisziplin sichergestellt:
G6 (Testpflicht vor Merge, real ausgeführt und dokumentiert) und G10
(Selbstreview vor jedem Merge) ersetzen die automatisierte
CI-Absicherung.

**Grundlage der Abweichung:** pragmatisch — für ein Ein-Personen-
plus-Agent-Projekt ohne eigenen CI-Runner wäre eine Pipeline zusätzlicher
Infrastrukturaufwand ohne klaren Mehrwert gegenüber der bereits
etablierten, real wirksamen Selbstverifikationsdisziplin (siehe
G10-Fund bei Ticket #65 als Beleg für Wirksamkeit).

**Konsequenz:** sollte bei einer künftigen Verallgemeinerung dieses
Regelwerks für andere Projekte explizit als offene Frage behandelt
werden — die generische Regel verlangt CI, die hier gelebte Praxis
verzichtet bewusst darauf.

---

## 5. Governance-Apparat selbst wird mitveröffentlicht (nur dieses Projekt)

**Generische Regel** (`github_publication_policy.md`, Pflicht 3): "Kein
Entwicklungsmüll — ... `.claude/`-Verzeichnis (Skills, Settings, Memory
— rein intern)" — die interne Prozessführung wird bei einer
Veröffentlichung normalerweise ausdrücklich ausgeschlossen.

**Tatsächliche Praxis in FritzBoxAnalyse (geplant, EPIC #127):** der
komplette Governance-Apparat (G1–G18-Regelwerk, alle Retrospektiven,
alle Redmine-Tickets, alle MRs, alle Branches) wird bei der
Veröffentlichung bewusst **mitgezeigt**, nicht ausgeschlossen.

**Grundlage der Abweichung:** wörtliche, ausdrücklich als
**projektspezifische Ausnahme** gekennzeichnete Vorgabe Jörgs
(2026-07-27, siehe `KONZEPT_Projektorganisation_Wiki-Nutzung.md`
Abschnitt 7a): "dies gilt NUR für dieses Projekt! keine regel darf
verändert oder angepasst werden. im dokuwiki oder anderen regeln darf
nicht verändert oder angepasst werden." Diese Ausnahme betrifft
ausschließlich, welche Inhalte als "zu veröffentlichen" gelten — nicht
die Publikationsregeln selbst (Freigabe-Formel, Secret-Scan,
Lizenzprüfung bleiben unverändert).

---

## 6. EU-AI-Act-Kennzeichnungspflicht (Art. 50) — erledigt (Ticket #140)

**Generische Regel** (`ki_kennzeichnung_eu_ai_act.md`): KI-generierte
Artefakte müssen ab dem 2. August 2026 sichtbar und maschinenlesbar als
KI-generiert gekennzeichnet werden.

**Status bei Erstellung dieser Datei (Ticket #139, 2026-07-27):** noch
nicht in den Akzeptanzkriterien von Ticket #134/#135/#136
berücksichtigt — eine bisher offene Lücke, keine bewusste Abweichung.

**Aktueller Stand (Ticket #140, 2026-07-27, noch am selben Tag
umgesetzt):** Bei diesem Projekt ist die KI-Generierung nicht nur eine
Pflichtangabe, sondern der Projektzweck selbst — die Kennzeichnung
wurde deshalb bewusst prominent an vier Orten umgesetzt (nicht klein im
Footer versteckt, wie von der Regel gefordert): README.md,
Wiki-Startseite, beide generierten HTML-Berichte (sichtbar UND
maschinenlesbar per `<meta name="ai-generated">`), sowie das
Programm-Hauptfenster selbst. Details siehe Redmine-Ticket #140 und
Merge Request !134 (Branch `feature/140-ki-kennzeichnung-eu-ai-act`).

Diese Zeile bleibt als Beleg stehen, dass die Lücke real existierte und
zeitnah geschlossen wurde — passend zur generellen Traceability-Haltung
dieses Projekts (G12/G13), keine nachträgliche Glättung der Historie.

---

## Zusammenfassung: welche Abweichungen bewusst sind, welche noch offen

| # | Thema | Status |
|---|---|---|
| 1 | Sprache Deutsch statt Englisch | bewusst, seit Projektbeginn, durch generische Regel selbst gedeckt |
| 2 | Direkter `feature→main` statt `feature→develop→release→main` | bewusst, G3 seit 2026-07-18 |
| 3 | Redmine als primäres Ticketsystem | bewusst, Projektzweck-bedingt |
| 4 | Keine CI/Pipeline | bewusst, Agentendisziplin als Ersatz |
| 5 | Governance-Apparat wird mitveröffentlicht | bewusst, projektspezifische Ausnahme (nur dieses Projekt) |
| 6 | EU-AI-Act-Kennzeichnung (Art. 50) | **erledigt** (Ticket #140, 2026-07-27, MR !134) — bewusst prominent umgesetzt, nicht versteckt |
