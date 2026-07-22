# FritzBox-Leitungsdiagnose (Arbeitstitel: LeitungsWächter)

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
