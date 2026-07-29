# Regelwerk für FritzBoxAnalyse — vollständig, projektintern, unabhängig lesbar

**Erstellt:** 2026-07-27, im Rahmen von Ticket #139 (EPIC #127,
Meilenstein M11). **Zweck:** alle für dieses Projekt tatsächlich
relevanten und/oder angewendeten Regeln — sowohl die
projektspezifischen als auch die projektübergreifenden — an einem Ort
bündeln, als vollständiges Regelwerk, das **ohne Zugriff auf das
gitserver/DokuWiki-System lesbar ist**. Dieser Ordner ist damit auch
Vorbereitung für eine spätere, separate Aufgabe: aus diesem
projektspezifischen Regelwerk ein verallgemeinertes,
projektübergreifendes Regelwerk für andere Projekte abzuleiten.

## Struktur

```
Docs/Regelwerk/
├── README.md                                      ← diese Datei
├── projektintern/
│   ├── KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md   ← G1–G25, fünf Retrospektiven
│   ├── KONZEPT_Projektorganisation_Wiki-Nutzung.md              ← Wiki-Arbeitsteilung, Abschnitt 7a
│   ├── KONZEPT_Wiki-Autonomie-Demonstration.md                  ← technisches Umsetzungskonzept EPIC #127
│   └── ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md            ← wo Projektpraxis vom generischen Regelwerk abweicht
└── uebergreifend-aus-dokuwiki/
    ├── git_github_ruleset.md              ← Branch-/Commit-/Push-Regeln (Momentaufnahme)
    ├── github_publication_policy.md       ← Veröffentlichungspflichten (Momentaufnahme)
    ├── ki_kennzeichnung_eu_ai_act.md       ← EU-AI-Act Art. 50 (Momentaufnahme)
    ├── korrektheit_vor_ausbau.md           ← Verifikationsprinzip (Momentaufnahme)
    ├── memories_proaktiv_lesen.md          ← Memory-Nutzungsdisziplin (Momentaufnahme)
    ├── python_lessons.md                   ← Python/GUI-Lehren (Momentaufnahme)
    ├── dokuwiki_lese_und_sync_pflicht.md   ← Meta-Regel zum Wiki-Umgang (Momentaufnahme)
    └── feedback_relevante_auszuege.md      ← Auswahl aus claude:memory:feedback (Momentaufnahme)
```

## Zwei Kategorien, ein wichtiger Unterschied in der Pflege

**`projektintern/`** enthält Dateien, die **in diesem Projekt selbst**
entstanden sind und hier auch weiterhin gepflegt werden. Sie sind
physische Kopien der Originale unter `Docs/KONZEPT_*.md` — bei einer
künftigen Änderung an den Originalen müssen diese Kopien manuell
nachgezogen werden, sonst laufen sie auseinander. Die Originale unter
`Docs/` bleiben die primär gepflegten, maßgeblichen Dateien; die
Kopien hier dienen der Vollständigkeit dieses Ordners.

**`uebergreifend-aus-dokuwiki/`** enthält **Momentaufnahmen** von
Regeln, die eigentlich im `wiki.example.invalid`-DokuWiki gepflegt werden und
für alle mit Claude Code bearbeiteten Projekte gelten, nicht nur für
FritzBoxAnalyse. Jede Datei trägt am Anfang einen Herkunfts-Hinweis mit
Wiki-Seiten-ID und Abrufdatum (2026-07-27). **Bei Widerspruch zwischen
diesen Dateien und dem aktuellen Wiki-Stand ist das Wiki maßgeblich**
— diese Kopien werden nicht automatisch synchronisiert.

## Warum das Regelwerk hier abweicht: `ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md`

FritzBoxAnalyse lebt in mehreren Punkten bewusst **nicht** die
generischen DokuWiki-Regeln — am auffälligsten: durchgehend Deutsch
statt der generischen Englisch-Pflicht, ein direkter
`feature→main`-Branch-Fluss statt der vierstufigen
`feature→develop→release→main`-Hierarchie, und (als projektspezifische
Ausnahme, nur für dieses eine Projekt) die vollständige Mitveröffentlichung
des eigenen Governance-Apparats. Diese Abweichungen sind **bewusst und
begründet**, nicht versehentlich — sie werden in
[`projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md`](projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md)
einzeln mit Begründung dokumentiert, inklusive eines Punktes, der
**noch offen** ist (EU-AI-Act-Kennzeichnungspflicht, Art. 50 —
real erst bei der Recherche zu diesem Ticket entdeckt, bisher nicht in
den Veröffentlichungs-Tickets #134–#136 berücksichtigt).

## Bezug zur Scrum-Prozessanalyse

Parallel zu diesem Regelwerk-Ordner ist
[`../Analyse_2026-07-27_Impliziter-Scrum-Prozess.md`](../Analyse_2026-07-27_Impliziter-Scrum-Prozess.md)
entstanden — eine Analyse, wie die hier gebündelten Regeln in der
Projektpraxis tatsächlich zu scrum-artigen Rollen und Abläufen führen
(Product-Owner-Funktion, Rollenwechsel innerhalb der Agentenarbeit,
Retrospektiven als konkrete Regeländerungen). Die Analyse verweist auf
dieselben Regelquellen wie dieser Ordner, aus einer anderen
Blickrichtung (Prozessbeschreibung statt Regelsammlung).

## Verwendung für eine spätere Verallgemeinerung

Dieser Ordner ist bewusst so aufgebaut, dass eine spätere, separate
Aufgabe ("leite aus diesem projektspezifischen Regelwerk ein
allgemeingültiges Regelwerk für andere Projekte ab") direkt darauf
aufbauen kann:

- `projektintern/` zeigt, wie ein konkretes Projekt ein
  Governance-Regelwerk von Grund auf entwickelt und in vier
  dokumentierten Retrospektiven weiterentwickelt hat (G1–G25).
- `uebergreifend-aus-dokuwiki/` zeigt den generischen Ausgangspunkt,
  von dem aus projektspezifisch abgewichen wurde.
- `projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md` liefert
  bereits die Diff-Analyse zwischen beiden — genau die Information, die
  für eine Verallgemeinerung ("welche Abweichungen sind
  projektspezifisch sinnvoll, welche sollten ins generische Regelwerk
  zurückfließen?") gebraucht wird.
