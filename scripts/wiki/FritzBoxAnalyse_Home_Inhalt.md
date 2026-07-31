> **KI-generiert:** Dieses gesamte Projekt — Code, Tests, Dokumentation
> und die hier abgebildete Projektorganisation (Tickets, Merge Requests,
> Branches, Governance-Regelwerk) — wurde von einem KI-Agenten (Claude
> Code, Anthropic) erstellt. Kennzeichnung im Sinne der
> EU-Transparenzpflicht (Verordnung (EU) 2024/1689, Artikel 50).
> Inhaltliche Verantwortung: Jörg Simbrig.

# FritzBoxAnalyse — Agenten-Handbuch

Diese Seite ist der technische Einstieg für jeden, der dieses Repository
per `git clone` öffnet.

## Wozu die vollständige Offenlegung dieses Wikis dient

FritzBoxAnalyse ist in erster Linie ein **Experiment/eine Demonstration
zur autonomen KI-Agent-Projektführung** — das Netzwerk-Diagnose-Tool
selbst ist der funktionsfähige *Träger* dieses Experiments, nicht der
alleinige Zweck des Projekts.

Die ursprüngliche Entwicklung entstand mit einem Ticket-basierten
Arbeitsmodell (Details:
[Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)).
Statt nur den Programmcode zu veröffentlichen, wurde bewusst die
**vollständige Entwicklungshistorie** mitveröffentlicht — alle Git-Branches
(auch längst gemergte Feature-Branches) und das Regelwerk, nach dem der
Agent selbst arbeitet. Der Grund: die **lückenlose Nachvollziehbarkeit
selbst ist der Nachweis**, den dieses Projekt erbringen soll — wie ein
KI-Agent ein Softwareprojekt eigenständig führt, einschließlich seiner
Fehlschläge, Korrekturen und der schrittweisen Entwicklung seines eigenen
Arbeitsprozesses.

Die ursprünglichen Tickets stammen aus einem privaten Ticket-System, das
nicht Teil dieser Veröffentlichung ist — sie sind hier als reine
Text-Nachbildung sichtbar (siehe [Tickets-Übersicht](Tickets-Uebersicht)).
Weiterentwicklung ab jetzt läuft über
[GitHub Issues und Pull Requests](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/CONTRIBUTING.md).

## Navigation durch die offengelegte Projektorganisation

| Seite | Inhalt |
|---|---|
| [Tickets-Übersicht](Tickets-Uebersicht) | Alle historischen Tickets dieses Projekts, mit Status/Meilenstein/Tracker |
| [Abhängigkeiten](Abhaengigkeiten) | Mermaid-Diagramme der precedes/blocks-Beziehungen, je EPIC |
| [Merge-Requests](Merge-Requests) | Alle historischen Merge Requests, mit Ticket-/Branch-Verweis |
| [Branches](Branches) | Alle Git-Branches dieses Projekts, auch bereits gemergte |

## Wo steht was (Kurzfassung)

| Frage | Antwort |
|---|---|
| Was soll das Programm tun? | [Docs/KONZEPT.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/KONZEPT.md) |
| Wie ist das Projekt ursprünglich entstanden (Ticket-Organisation)? | [Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md) — **maßgeblich**, diese Wiki-Seite dupliziert dessen Inhalt nicht |
| Wie geht es nach der Veröffentlichung weiter? | [Docs/UEBERGABE_Interne-zu-GitHub.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/UEBERGABE_Interne-zu-GitHub.md), [CONTRIBUTING.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/CONTRIBUTING.md) |
| Wie wurde dieses Wiki erzeugt (Skripte)? | [scripts/README.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/scripts/README.md), `scripts/wiki/*-GitHub.ps1` |
| Wie wird die EXE gebaut (Nuitka/C-Compiler)? | [Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md) |
| Warum wirken manche Stellen im Code seltsam formuliert? | [Docs/HINWEIS_Anonymisierung.md](https://github.com/Josbrig/FritzBoxAnalyse/blob/main/Docs/HINWEIS_Anonymisierung.md) |

## Setup

```
python -m venv .venv
.venv\Scripts\pip install -e ".[dev]"
```

## Tests

```
.venv\Scripts\pytest
.venv\Scripts\ruff check .
.venv\Scripts\mypy src
```

## Bekannte technische Eigenheiten

- Cross-Compilation für die EXE ist nicht möglich — Build muss auf einem
  Windows-System mit installiertem MSVC laufen (siehe Build-Erklärung oben).

## Zuständigkeit dieser Seite

Diese Seite wird **nicht** durch ein Generatorskript überschrieben —
anders als Tickets-Übersicht/Abhängigkeiten/Merge-Requests/Branches ist
sie der Ort für redaktionelle Einordnung, die kein automatisierter Lauf
ableiten kann.
