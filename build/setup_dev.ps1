#Requires -Version 5.1
<#
.SYNOPSIS
    Richtet die Entwicklungsumgebung fuer fritzboxanalyse (LeitungsWaechter) ein.

.DESCRIPTION
    Legt ein frisches .venv an und installiert das Projekt inklusive
    Entwicklungsabhaengigkeiten (Ticket #175). Entstanden aus einem real
    aufgetretenen Fehler: ein manuelles Abtippen der README-Befehlszeilen
    deckte einen fehlenden Eintrag in pyproject.toml auf (pystray/Pillow),
    der im lange bestehenden Arbeits-.venv nie auffiel. Dieses Skript ist
    der primaere, empfohlene Weg -- es fuehrt exakt die Schritte aus, die
    sonst manuell abgetippt wuerden, prueft aber das Ergebnis zusaetzlich.

    Idempotent: ein bereits vorhandenes .venv wird nicht neu angelegt,
    sondern die Installation nur wiederholt (z. B. nach Aenderungen an
    pyproject.toml).

.PARAMETER Neu
    Loescht ein vorhandenes .venv vor der Einrichtung (fuer einen echten
    Frisch-Test wie in Ticket #175 oder wenn das venv beschaedigt ist).

.EXAMPLE
    .\build\setup_dev.ps1

.EXAMPLE
    .\build\setup_dev.ps1 -Neu
#>
param(
    [switch]$Neu
)

$ErrorActionPreference = "Stop"
$ProjektWurzel = Split-Path -Parent $PSScriptRoot
$VenvPfad = Join-Path $ProjektWurzel ".venv"

if ($Neu -and (Test-Path $VenvPfad)) {
    Write-Output "Entferne vorhandenes .venv (-Neu angegeben) ..."
    Remove-Item -Recurse -Force $VenvPfad
}

if (-not (Test-Path $VenvPfad)) {
    Write-Output "Lege .venv an ..."
    # Python-Interpreter ueber PATH aufloesen statt einen festen Pfad
    # anzunehmen -- funktioniert unabhaengig davon, wo Python 3.12+
    # installiert ist.
    $PythonBefehl = Get-Command python -ErrorAction SilentlyContinue
    if (-not $PythonBefehl) {
        throw "Kein 'python' im PATH gefunden. Python 3.12 oder neuer installieren (siehe pyproject.toml: requires-python)."
    }
    & $PythonBefehl.Source -m venv $VenvPfad
    if ($LASTEXITCODE -ne 0) {
        throw "venv-Erstellung fehlgeschlagen (Exit-Code $LASTEXITCODE)."
    }
} else {
    Write-Output ".venv existiert bereits, wird wiederverwendet (-Neu fuer einen Frisch-Test)."
}

$VenvPython = Join-Path $VenvPfad "Scripts\python.exe"

Write-Output "Installiere Projekt inklusive Entwicklungsabhaengigkeiten ..."
& $VenvPython -m pip install -e "$ProjektWurzel[dev]"
if ($LASTEXITCODE -ne 0) {
    throw "pip install fehlgeschlagen (Exit-Code $LASTEXITCODE)."
}

Write-Output ""
Write-Output "Pruefe die Installation (Ticket #175: genau diese drei Schritte deckten den fehlenden pystray/Pillow-Eintrag auf) ..."

& $VenvPython -m pytest (Join-Path $ProjektWurzel "tests")
$TestErgebnis = $LASTEXITCODE

& $VenvPython -m ruff check (Join-Path $ProjektWurzel "src") (Join-Path $ProjektWurzel "tests")
$RuffErgebnis = $LASTEXITCODE

Push-Location $ProjektWurzel
& $VenvPython -m mypy
$MypyErgebnis = $LASTEXITCODE
Pop-Location

Write-Output ""
if ($TestErgebnis -eq 0 -and $RuffErgebnis -eq 0 -and $MypyErgebnis -eq 0) {
    Write-Output "Einrichtung erfolgreich abgeschlossen. Alle Pruefungen gruen."
} else {
    Write-Warning "Einrichtung abgeschlossen, aber mindestens eine Pruefung meldete einen Fehler (pytest=$TestErgebnis, ruff=$RuffErgebnis, mypy=$MypyErgebnis). Ausgabe oben pruefen."
    exit 1
}
