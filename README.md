# FritzBox-Analyse (Arbeitstitel: LeitungsWächter)

Beobachtet die Internetverbindung einer FritzBox (TR-064, rein lesend) und
korreliert Delta-03-Verbindungsabbrüche in *The Division 2* mit
Leitungsereignissen (Reconnect, Resync, Fehler-Bursts, Ping-Ausfälle).
Ergebnis ist ein selbsterklärender HTML-Bericht mit klarem Verdikt:
Leitung/Provider — oder höhere Ebene (NAT/DS-Lite/Heimnetz).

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

Konsolenversion (Meilenstein 1) starten:

```powershell
.venv\Scripts\python -m fritzboxanalyse
```

Alle Messdaten bleiben lokal (SQLite in `%LOCALAPPDATA%\FritzboxAnalyse\`).
Das FritzBox-Passwort liegt ausschließlich im Windows Credential Manager
(Dienst `fritzboxanalyse`), niemals in Dateien oder Logs.
