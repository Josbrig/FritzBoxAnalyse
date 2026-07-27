> **KI-generiert:** Dieses gesamte Projekt — Code, Tests, Dokumentation
> und die hier abgebildete Projektorganisation (Tickets, Merge Requests,
> Branches, Governance-Regelwerk) — wurde von einem KI-Agenten (Claude
> Code, Anthropic) erstellt. Kennzeichnung im Sinne der
> EU-Transparenzpflicht (Verordnung (EU) 2024/1689, Artikel 50).
> Inhaltliche Verantwortung: Jörg Simbrig.

# FritzBoxAnalyse — Agenten-Handbuch (GitLab-Wiki)

Diese Seite ist der technische Einstieg für jeden Agenten, der dieses
Repository per `git clone` öffnet — auch **ohne** vorherigen Redmine-Kontext.

## Wozu die vollständige Offenlegung dieses Wikis dient

FritzBoxAnalyse ist in erster Linie ein **Experiment/eine Demonstration
zur autonomen KI-Agent-Projektführung** mit Redmine und GitLab — das
Netzwerk-Diagnose-Tool selbst ist der funktionsfähige *Träger* dieses
Experiments, nicht der alleinige Zweck des Projekts.

Deshalb weicht dieses Wiki bewusst von der sonst für Jörgs Projekte
geltenden Praxis ab: normalerweise werden nur Standard-Branches
veröffentlicht, interne Arbeits-Branches und der Governance-Apparat
bleiben privat. **Hier ist es umgekehrt** — alle Redmine-Tickets, alle
Merge Requests, alle Git-Branches (auch längst gemergte
Feature-Branches) und sogar das Regelwerk, nach dem der Agent selbst
arbeitet, werden mitveröffentlicht. Der Grund: die **lückenlose
Nachvollziehbarkeit selbst ist der Nachweis**, den dieses Projekt
erbringen soll — wie ein KI-Agent ein Softwareprojekt eigenständig über
Ticket → Branch → Merge Request → Review hinweg führt, einschließlich
seiner Fehlschläge, Korrekturen und der schrittweisen Entwicklung seines
eigenen Arbeitsprozesses (nicht nur der Entwicklung des Programmcodes).

Diese Ausnahme gilt **ausschließlich für dieses Projekt** und ändert
keine der sonst geltenden Projektregeln — Details und Begründung:
[`Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md`](../-/blob/main/Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md)
Abschnitt 7a.

## Navigation durch die offengelegte Projektorganisation

| Seite | Inhalt |
|---|---|
| [[Tickets-Uebersicht|Tickets-Übersicht]] | Alle Redmine-Tickets dieses Projekts, mit Status/Meilenstein/Tracker |
| [[Abhaengigkeiten|Abhängigkeiten]] | Mermaid-Diagramme der precedes/blocks-Beziehungen, je EPIC |
| [[Merge-Requests]] | Alle GitLab-Merge-Requests, mit Ticket-/Branch-Verweis |
| [[Branches]] | Alle Git-Branches dieses Projekts, auch bereits gemergte |

## Wo steht was (Kurzfassung)

| Frage | Antwort |
|---|---|
| Was soll das Programm tun? | [`Docs/KONZEPT.md`](../-/blob/main/Docs/KONZEPT.md) |
| Wie wird hier mit Redmine/GitLab gearbeitet (Regeln G1–G18)? | [`Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](../-/blob/main/Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md) — **maßgeblich**, diese Wiki-Seite dupliziert dessen Inhalt nicht |
| Warum gibt es zwei Wikis (hier + Redmine) und wer pflegt was? | [`Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md`](../-/blob/main/Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md) |
| Wie und wozu wird die Redmine-Organisation hierher gespiegelt? | [`Docs/KONZEPT_Wiki-Autonomie-Demonstration.md`](../-/blob/main/Docs/KONZEPT_Wiki-Autonomie-Demonstration.md) |
| Wie läuft der Ticket-/Merge-Workflow konkret ab (Skripte)? | [`scripts/README.md`](../-/blob/main/scripts/README.md), `scripts/redmine/`, `scripts/gitlab/`, `scripts/wiki/` |
| Wie wird die EXE gebaut (Nuitka/C-Compiler)? | [`Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md`](../-/blob/main/Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md) |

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

## Bekannte technische Eigenheiten dieses Systems

- gitserver nutzt ein selbst signiertes/internes Zertifikat — bei
  `curl`/`Invoke-RestMethod` ggf. `-k` / `-SkipCertificateCheck` nötig,
  siehe Skill `gitserver-gitlab`.
- Cross-Compilation für die EXE ist nicht möglich — Build muss auf einem
  Windows-System mit installiertem MSVC laufen (siehe Build-Erklärung oben).

## Zuständigkeit dieser Seite

Diese Seite wird **nicht** durch ein Generatorskript überschrieben —
anders als Tickets-Übersicht/Abhängigkeiten/Merge-Requests/Branches ist
sie der Ort für redaktionelle Einordnung, die kein automatisierter Lauf
ableiten kann (siehe
[`Docs/KONZEPT_Wiki-Autonomie-Demonstration.md`](../-/blob/main/Docs/KONZEPT_Wiki-Autonomie-Demonstration.md)
Abschnitt 1 für diese Architekturentscheidung). Siehe
`Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md` für die vollständige
Begründung, warum Redmine-Wiki und GitLab-Wiki unterschiedliche Zwecke
haben.
