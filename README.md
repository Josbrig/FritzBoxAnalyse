# FritzBox-Leitungsdiagnose (Arbeitstitel: LeitungsWächter)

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
**Projektorganisation (Redmine/GitLab/Agent):**
[Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md](Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md)

## Entwicklung

```powershell
C:\Python314\python -m venv .venv
.venv\Scripts\python -m pip install -e .[dev]
.venv\Scripts\python -m pytest
.venv\Scripts\python -m ruff check src tests
.venv\Scripts\python -m mypy
```

Konsolenversion (Meilenstein 1, Tray-Modul separat in `tray.py` — die
Verdrahtung zu einem einzigen GUI-Einstieg folgt in Meilenstein 2) starten:

```powershell
.venv\Scripts\python -m fritzboxanalyse
```

Beim ersten Start fragt das Programm nach FritzBox-Benutzer und -Passwort,
prüft sie live gegen die Box und merkt sie sich erst bei Erfolg — danach
loggt es sich ohne Rückfrage ein. Welche Rechte der FritzBox-Benutzer
dafür braucht (und wie man einen eigenen Minimalbenutzer nur fürs Tool
anlegt): [Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md](Docs/ANLEITUNG_FritzBox_Benutzer_Einrichten.md).
Zugangsdaten ändern:

```powershell
.venv\Scripts\python -m fritzboxanalyse --zugangsdaten-aendern
```

Alle Messdaten bleiben lokal (SQLite in `%LOCALAPPDATA%\FritzboxAnalyse\`).
Das FritzBox-Passwort liegt ausschließlich im Windows Credential Manager
(Dienst `fritzboxanalyse`), niemals in Dateien oder Logs.
