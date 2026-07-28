# FritzBox-Leitungsdiagnose (Arbeitstitel: LeitungsWächter)

> **KI-generiert:** Dieses gesamte Programm — Code, Tests, Dokumentation
> und die komplette Projektorganisation (Tickets, Merge Requests,
> Branches, Governance-Regelwerk) — wurde von einem KI-Agenten (Claude
> Code, Anthropic) erstellt. Das ist hier kein Nebenaspekt: das Projekt
> dient bewusst auch dazu zu testen und zu demonstrieren, wie ein
> KI-Agent ein Softwareprojekt eigenständig mit Redmine/GitLab führen
> kann — siehe [`Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md`](Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md)
> Abschnitt 7a. Kennzeichnung im Sinne der EU-Transparenzpflicht
> (Verordnung (EU) 2024/1689, Artikel 50). Inhaltliche Verantwortung:
> Jörg Simbrig.

## Worum es geht

Hattest du schon einmal eine Internet-Aussetzer beim Online-Spielen oder
Videocall und wusstest nicht: lag das an deiner eigenen Leitung, an deinem
WLAN oder am Provider — oder war die Gegenstelle schuld? Dieses Programm
beantwortet genau das.

Es läuft unauffällig im Hintergrund auf einem Windows-Rechner hinter einer
AVM FritzBox, beobachtet ständig den Zustand der Internetverbindung (ganz
ohne die FritzBox zu verändern — reiner Lesezugriff) und merkt sich, wann
und wo genau ein Problem auftrat. Auf Knopfdruck entsteht daraus ein
verständlicher Bericht mit einer klaren Aussage: **War es die eigene
Leitung/das Heimnetz, oder lag es außerhalb?** Damit lässt sich im
Streitfall belegen: „Bei mir ist alles in Ordnung, sieh bei deinem System
nach."

Gedacht für jeden, der seine Internetverbindung nutzt, ohne selbst
Netzwerktechniker zu sein: Ampel statt Fachbegriffe, ein Knopf zum manuellen
Markieren einer Störung, ein fertiger HTML-Bericht zum Weitergeben. Keine
Cloud, kein Konto, keine Telemetrie — alle Daten bleiben auf dem eigenen
Rechner. Ausführliche Beschreibung: [Docs/KONZEPT.md](Docs/KONZEPT.md)
Abschnitt 1–2.

**„Kann ich das gefahrlos laufen lassen? Gefährdet das meine FritzBox?"** —
diese berechtigte Frage beantwortet ausführlich und nachprüfbar:
[Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md](Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md)
(was das Tool tut, was nicht, was es könnte aber nie tut, und wie Sie das
selbst überprüfen und einschränken können).

---

## Für Entwickler / Agenten

Überwacht die Internetverbindung hinter einer FritzBox (TR-064, rein lesend)
durchgehend, erkennt Verbindungsprobleme zeitnah und verortet sie im
Nachhinein exakt zeitlich. Beobachtete Vorfälle werden mit Leitungsereignissen
(Reconnect, Resync, Fehler-Bursts, Ping-Ausfälle) korreliert. Ergebnis ist ein
selbsterklärender HTML-Bericht mit klarem Verdikt zu **Ursache und Ort** des
Problems: PC / WLAN-Heimnetz / FritzBox / DSL-Leitung / Provider / Gegenstelle —
inklusive des beweiskräftigen Nachweises „die eigene Leitung ist in Ordnung,
das Problem liegt außerhalb".

**Verbindliche Spezifikation:** [Docs/KONZEPT.md](Docs/KONZEPT.md)
(Abschnitt 7 für die vollständige Architektur-/Modulübersicht)
**Glossar/Terminologie:** [Docs/GLOSSAR.md](Docs/GLOSSAR.md) (Fach- und
Projektbegriffe alphabetisch erklärt)
**Projektorganisation (Redmine/GitLab/Agent):**
[Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md](Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)
**Änderungshistorie/Meilensteine:** [Docs/CHANGELOG.md](Docs/CHANGELOG.md)
**Gebündeltes Governance-Regelwerk:** [Docs/Regelwerk/README.md](Docs/Regelwerk/README.md)
**Autor:innen:** [AUTHORS.md](AUTHORS.md)

## Entwicklung

```powershell
C:\Python314\python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check src tests
.venv\Scripts\python -m mypy
```

**GUI-Version** (primäre, für den Endnutzer vorgesehene Programmform —
Einrichtungsassistent bei unbekannten Zugangsdaten, sonst dauerhaftes
Hauptfenster mit optionalem Tray-Icon, siehe `Docs/KONZEPT.md` §6.1/§6.2):

```powershell
.venv\Scripts\python -m fritzboxanalyse.gui
```

**Konsolenversion** (`__main__.py`, ursprünglicher Meilenstein-1-Einstieg
ohne grafische Oberfläche — weiterhin lauffähig, aber nicht die für
Endnutzer vorgesehene Form):

```powershell
.venv\Scripts\python -m fritzboxanalyse
```

Alle CLI-Optionen der Konsolenversion:

| Option | Wirkung |
|---|---|
| `--version` | Programmversion ausgeben und beenden |
| `--zugangsdaten-aendern` | Benutzer/Passwort neu abfragen, live gegen die FritzBox prüfen, gespeicherte Werte ersetzen |

Beim ersten Start fragt das Programm nach FritzBox-Benutzer und -Passwort,
prüft sie live gegen die Box und merkt sie sich erst bei Erfolg — danach
loggt es sich ohne Rückfrage ein. Welche Rechte der FritzBox-Benutzer
dafür braucht (und wie man einen eigenen Minimalbenutzer nur fürs Tool
anlegt): [Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md](Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md).

Alle Messdaten bleiben lokal (SQLite in `%LOCALAPPDATA%\FritzboxAnalyse\`).
Das FritzBox-Passwort liegt ausschließlich im Windows Credential Manager
(Dienst `fritzboxanalyse`), niemals in Dateien oder Logs.

## EXE-Build

Reproduzierbarer Nuitka-Build (Einstiegspunkt `gui.py`, nicht
`__main__.py`):

```powershell
.\build\nuitka_build.ps1
```

Details zum Build-Vorgang selbst (warum Nuitka statt PyInstaller, welche
Nuitka-Optionen und warum): [Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md](Docs/Bericht_2026-07-23_EXE-Build-Erklaerung.md).
Cross-Compilation ist nicht möglich — der Build muss auf einem
Windows-System mit installiertem MSVC laufen.

## Troubleshooting

- **Kein Tray-Icon sichtbar:** auf manchen Windows-Systemen registriert
  sich das `pystray`-Icon zwar bei Windows, wird aber trotzdem nicht
  angezeigt (real reproduziert, kein Bug dieses Projekts — Details:
  [Docs/Bericht_2026-07-20_Tray-Icon-Systembefund.md](Docs/Bericht_2026-07-20_Tray-Icon-Systembefund.md)).
  **Kein Problem in der Praxis:** seit dem dauerhaften Hauptfenster
  (Ticket #47) ist das Tray-Icon nur noch eine optionale Zusatzanzeige,
  die primäre Oberfläche ist das Hauptfenster.
- **SmartScreen-Warnung beim ersten EXE-Start:** möglich, da die EXE
  unsigniert ist (kein Code-Signing-Zertifikat). Im dokumentierten
  Smoke-Test trat sie nicht auf, ist aber je nach System/Windows-Version
  nicht ausgeschlossen — „Weitere Informationen" → „Trotzdem ausführen".
- **Programm startet doppelt / scheint nichts zu tun:** Einzelinstanz-
  Schutz (`einzelinstanz.py`) verhindert einen versehentlichen
  Doppelstart automatisch; ein zweiter Start beendet sich sofort wieder,
  ohne die laufende Instanz zu stören.
- **Zugangsdaten falsch/FritzBox-Benutzer ohne ausreichende Rechte:**
  siehe [Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md](Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md)
  für die benötigten Mindestrechte und wie man einen eigenen
  Minimalbenutzer anlegt.
