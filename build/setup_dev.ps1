#Requires -Version 5.1
<#
.SYNOPSIS
    Richtet die Entwicklungsumgebung fuer fritzboxanalyse (LeitungsWaechter) ein.

.DESCRIPTION
    Legt bei Bedarf ein frisches .venv an und installiert das Projekt
    inklusive Entwicklungsabhaengigkeiten (Ticket #175). Entstanden aus
    einem real aufgetretenen Fehler: ein manuelles Abtippen der README-
    Befehlszeilen deckte einen fehlenden Eintrag in pyproject.toml auf
    (pystray/Pillow), der im lange bestehenden Arbeits-.venv nie auffiel.
    Dieses Skript ist der primaere, empfohlene Weg -- es fuehrt exakt die
    Schritte aus, die sonst manuell abgetippt wuerden, prueft aber das
    Ergebnis zusaetzlich.

    Selbstheilend (Ticket #176): eine vorhandene .venv wird nicht blind
    wiederverwendet, sondern zuerst auf Gesundheit geprueft --
    Scripts\python.exe vorhanden und lauffaehig, pyvenv.cfg lesbar und
    Python-Version darin erfuellt requires-python aus pyproject.toml. Bei
    einem Defekt oder einer Versionsabweichung wird die .venv automatisch
    verworfen und frisch angelegt (impliziter -Neu-Fall), statt mit einer
    kaputten oder zu alten Umgebung fortzufahren. Die Installation laeuft
    zusaetzlich mit --upgrade, damit Versionsabweichungen zu
    pyproject.toml zuverlaessig korrigiert werden, nicht nur fehlende
    Pakete ergaenzt werden.

    Idempotent: eine bereits vorhandene, gesunde .venv wird nicht neu
    angelegt, sondern die Installation nur wiederholt (z. B. nach
    Aenderungen an pyproject.toml).

.PARAMETER Neu
    Loescht ein vorhandenes .venv vor der Einrichtung (fuer einen echten
    Frisch-Test wie in Ticket #175 oder wenn ein manueller Neuaufbau
    gewuenscht ist). Der automatische Gesundheitscheck greift unabhaengig
    davon ohnehin bei jedem Lauf.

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
$PyprojectPfad = Join-Path $ProjektWurzel "pyproject.toml"

function Get-GefordertePythonVersion {
    # Liest "requires-python = ">=3.12"" aus pyproject.toml und liefert
    # die Mindestversion als [Version]-Objekt. Das Projekt verwendet
    # ausschliesslich die einfache ">=X.Y"-Form (siehe pyproject.toml),
    # ein vollstaendiger PEP-508-Parser ist daher nicht erforderlich.
    $zeile = Select-String -Path $PyprojectPfad -Pattern 'requires-python\s*=\s*"\s*>=\s*([0-9]+\.[0-9]+)' | Select-Object -First 1
    if (-not $zeile) {
        throw "requires-python konnte nicht aus pyproject.toml gelesen werden."
    }
    return [Version]$zeile.Matches[0].Groups[1].Value
}

function Test-VenvGesund {
    param([string]$Pfad, [Version]$MindestVersion)

    # Write-Warning statt Write-Output fuer die Diagnosemeldungen: Write-Output
    # innerhalb einer Funktion landet auf derselben Pipeline wie der
    # Rueckgabewert und wuerde $false zu einem zweielementigen Array
    # verfaelschen (das in einem if(-not(...)) immer als $true gilt).
    $python = Join-Path $Pfad "Scripts\python.exe"
    if (-not (Test-Path $python)) {
        Write-Warning "  -> Scripts\python.exe fehlt."
        return $false
    }

    $cfgPfad = Join-Path $Pfad "pyvenv.cfg"
    if (-not (Test-Path $cfgPfad)) {
        Write-Warning "  -> pyvenv.cfg fehlt."
        return $false
    }
    $cfgZeile = Select-String -Path $cfgPfad -Pattern '^version\s*=\s*([0-9]+\.[0-9]+)' | Select-Object -First 1
    if (-not $cfgZeile) {
        Write-Warning "  -> pyvenv.cfg enthaelt keine lesbare Versionsangabe."
        return $false
    }
    $venvVersion = [Version]$cfgZeile.Matches[0].Groups[1].Value
    if ($venvVersion -lt $MindestVersion) {
        Write-Warning "  -> Python-Version in .venv ($venvVersion) unterschreitet requires-python ($MindestVersion)."
        return $false
    }

    & $python -c "import sys" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Warning "  -> python.exe in .venv ist nicht lauffaehig (Exit-Code $LASTEXITCODE)."
        return $false
    }

    return $true
}

$MindestVersion = Get-GefordertePythonVersion

if ($Neu -and (Test-Path $VenvPfad)) {
    Write-Output "Entferne vorhandenes .venv (-Neu angegeben) ..."
    Remove-Item -Recurse -Force $VenvPfad
}

if (Test-Path $VenvPfad) {
    Write-Output "Pruefe Gesundheit der vorhandenen .venv ..."
    if (-not (Test-VenvGesund -Pfad $VenvPfad -MindestVersion $MindestVersion)) {
        Write-Output "Vorhandene .venv ist defekt oder veraltet -- wird verworfen und neu angelegt ..."
        Remove-Item -Recurse -Force $VenvPfad
    } else {
        Write-Output ".venv ist vorhanden und gesund, wird wiederverwendet."
    }
}

if (-not (Test-Path $VenvPfad)) {
    Write-Output "Lege .venv an ..."
    # Python-Interpreter ueber PATH aufloesen statt einen festen Pfad
    # anzunehmen -- funktioniert unabhaengig davon, wo Python 3.12+
    # installiert ist. Bei mehreren PATH-Treffern wird der erste
    # verwendet, der requires-python erfuellt (z. B. wenn python.exe im
    # PATH zufaellig auf eine zu alte Version zeigt).
    $Kandidaten = Get-Command python -All -ErrorAction SilentlyContinue
    if (-not $Kandidaten) {
        throw "Kein 'python' im PATH gefunden. Python $MindestVersion oder neuer installieren (siehe pyproject.toml: requires-python)."
    }
    $PythonBefehl = $null
    foreach ($Kandidat in $Kandidaten) {
        $versionsAusgabe = & $Kandidat.Source -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')" 2>$null
        if ($LASTEXITCODE -eq 0 -and [Version]$versionsAusgabe -ge $MindestVersion) {
            $PythonBefehl = $Kandidat
            break
        }
    }
    if (-not $PythonBefehl) {
        throw "Keine der im PATH gefundenen Python-Installationen erfuellt requires-python ($MindestVersion). Python $MindestVersion oder neuer installieren."
    }
    & $PythonBefehl.Source -m venv $VenvPfad
    if ($LASTEXITCODE -ne 0) {
        throw "venv-Erstellung fehlgeschlagen (Exit-Code $LASTEXITCODE)."
    }
}

$VenvPython = Join-Path $VenvPfad "Scripts\python.exe"

Write-Output "Installiere Projekt inklusive Entwicklungsabhaengigkeiten (--upgrade, damit Versionsabweichungen zu pyproject.toml korrigiert werden) ..."
& $VenvPython -m pip install --upgrade -e "$ProjektWurzel[dev]"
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
