#Requires -Version 5.1
<#
.SYNOPSIS
    Reproduzierbarer Nuitka-Onefile-Build fuer fritzboxanalyse (LeitungsWaechter).

.DESCRIPTION
    Baut eine interpreter-freie, einzelne .exe aus src/fritzboxanalyse nach
    Docs/KONZEPT.md Abschnitt 7 und dem python-Regelwerk Abschnitt 18
    (Ticket #32, Einstiegspunkt seit Ticket #44: gui.py statt __main__.py).
    Liest die Versionsnummer aus pyproject.toml (nicht hart codiert), bettet
    die Fehlschlag-Hilfe-Screenshots als Datenverzeichnis ein (siehe
    src/fritzboxanalyse/einrichtung.py::standard_screenshots_dir) und
    dokumentiert am Ende die SHA256-Checksumme der erzeugten Binary
    (python-Regelwerk 18.10).

    Einstiegspunkt gui.py (Ticket #44) statt der bisherigen Konsolenversion
    __main__.py: gui.py zeigt bei fehlenden Zugangsdaten den Einrichtungs-
    assistenten, danach (bzw. sofort bei bekannten Zugangsdaten) das
    Tray-Icon mit laufendem Hintergrund-Monitor -- die vom Endnutzer
    (Laie am Zielrechner) tatsaechlich zu bedienende Programmform.
    --windows-console-mode=disable unterdrueckt das Konsolenfenster, das
    Nuitkas Standardmodus 'force' sonst zusaetzlich zu Assistent/Tray
    oeffnen wuerde (verifiziert per `nuitka --help`, python-Regelwerk 18.3
    verlangt Recherche statt Raten bei Nuitka-Flags).

    Nuitka-Plugins/Flags folgen aus einer echten Recherche im installierten
    Nuitka-Paket (nicht geraten):
    - tk-inter: Pflicht, da tkinter genutzt wird (einrichtung.py, tray.py).
    - keyring: Nuitkas eingebaute Paketkonfiguration
      (nuitka/plugins/standard/standard.nuitka-package.config.yml) bindet
      keyring.backends.* inkl. Metadaten fuer importlib.metadata.entry_points()
      bereits automatisch ein (implicit-imports/data-files-Plugins,
      auto-enabled) -- keine Zusatzflags noetig, real durch Testbuild
      verifiziert.
    - pystray: waehlt sein Backend (_win32.py) ueber eine statische
      sys.platform-Verzweigung in pystray/__init__.py, kein dynamischer
      Import -- Standard --follow-imports reicht, real verifiziert.
    - Pillow (PIL): Nuitkas Paketkonfiguration deaktiviert Tk-Unterstuetzung
      in PIL, wenn "use_tkinter" nicht erkannt wird. Da diese Anwendung
      tkinter direkt importiert, wird das automatisch korrekt erkannt;
      keine PIL-Zusatzflags noetig.

.NOTES
    Voraussetzung: Nuitka im Projekt-venv installiert (siehe
    python-Regelwerk 18.2 fuer Installation), MSVC-Build-Tools auf dem
    Windows-Build-System (Visual Studio Build Tools/Community mit
    "Desktop-Entwicklung mit C++"-Workload).

    Cross-Compilation ist nicht moeglich (python-Regelwerk 18.9) -- dieses
    Skript muss auf einem Windows-System mit demselben Ziel-Windows laufen.
#>

[CmdletBinding()]
param(
    [string]$VenvPython = (Join-Path $PSScriptRoot "..\.venv\Scripts\python.exe"),
    [string]$OutputDir = (Join-Path $PSScriptRoot "..\dist")
)

$ErrorActionPreference = "Stop"

$ProjektWurzel = Resolve-Path (Join-Path $PSScriptRoot "..")
$PyprojectPfad = Join-Path $ProjektWurzel "pyproject.toml"
$EinstiegPfad = Join-Path $ProjektWurzel "src\fritzboxanalyse\gui.py"
$ScreenshotsQuelle = Join-Path $ProjektWurzel "Docs\screenshots"

if (-not (Test-Path $VenvPython)) {
    throw "Python-venv nicht gefunden unter '$VenvPython'. Projekt-.venv anlegen (build\setup_dev.ps1) und Nuitka installieren (pip install -e .[build])."
}

if (-not (Test-Path $PyprojectPfad)) {
    throw "pyproject.toml nicht gefunden unter '$PyprojectPfad'."
}

# Eigene, verstaendliche Fehlermeldung statt der rohen pip-Fehlermeldung, falls
# nuitka in der .venv fehlt (Ticket #177: nuitka steht in pyproject.toml im
# separaten "build"-Extra, wird von setup_dev.ps1 bewusst NICHT mitinstalliert).
& $VenvPython -c "import nuitka" 2>$null
if ($LASTEXITCODE -ne 0) {
    throw "nuitka ist in dieser .venv nicht installiert. Installieren mit: $VenvPython -m pip install -e `"$ProjektWurzel[build]`""
}

# Version aus pyproject.toml auslesen (nicht hart codieren, Ticket #32-Vorgabe).
$VersionZeile = Select-String -Path $PyprojectPfad -Pattern '^\s*version\s*=\s*"([^"]+)"' | Select-Object -First 1
if (-not $VersionZeile) {
    throw "Konnte 'version = ...' nicht in pyproject.toml finden."
}
$Version = $VersionZeile.Matches[0].Groups[1].Value
Write-Host "Ermittelte Version: $Version" -ForegroundColor Cyan

if (-not (Test-Path $ScreenshotsQuelle)) {
    throw "Screenshot-Verzeichnis nicht gefunden unter '$ScreenshotsQuelle'. Fehlschlag-Hilfe braucht diese Assets (Ticket #19)."
}

$AusgabeName = "fritzboxanalyse-$Version"

Write-Host "Baue $AusgabeName.exe ..." -ForegroundColor Cyan

# --standalone --onefile: interpreter-freies Einzel-Binary (python-Regelwerk 18.2/18.3).
# --enable-plugin=tk-inter: Pflicht, tkinter wird in einrichtung.py/tray.py genutzt.
# --windows-console-mode=disable: kein Konsolenfenster (GUI-Programm, Ticket #44) --
#   Nuitkas Default 'force' wuerde sonst zusaetzlich zu Assistent/Tray ein
#   Konsolenfenster oeffnen, das fuer den Laien-Nutzer nur verwirrt.
# --include-data-dir bettet die Fehlschlag-Hilfe-Screenshots als Unterverzeichnis
#   "screenshots" neben dem Modul-Code ein -- genau das Verzeichnis, das
#   einrichtung.py::standard_screenshots_dir() im kompilierten Binary erwartet
#   (sys.executable-Musterauswertung, dort dokumentiert, python-Regelwerk 18.5).
# Ausgabe zusaetzlich in eine temporaere Datei mitschreiben (Tee), damit
# nach einem Fehlschlag gezielt auf das bekannte Antivirus-Muster geprueft
# werden kann, ohne die gewohnte Live-Ausgabe fuer den Nutzer zu verlieren.
$NuitkaLogPfad = Join-Path ([System.IO.Path]::GetTempPath()) "nuitka_build_$([System.Guid]::NewGuid().ToString('N')).log"
& $VenvPython -m nuitka `
    --standalone `
    --onefile `
    --enable-plugin=tk-inter `
    --windows-console-mode=disable `
    --output-filename="$AusgabeName.exe" `
    --output-dir="$OutputDir" `
    --include-data-dir="$ScreenshotsQuelle=screenshots" `
    --company-name="Joerg Simbrig" `
    --product-name="LeitungsWaechter" `
    --file-version="$Version.0" `
    --product-version="$Version.0" `
    --assume-yes-for-downloads `
    "$EinstiegPfad" 2>&1 | Tee-Object -FilePath $NuitkaLogPfad

if ($LASTEXITCODE -ne 0) {
    # Bekanntes, in der Praxis wiederholt aufgetretenes Muster: ein
    # Virenscanner (z. B. Windows Defender) sperrt kurzzeitig den Zugriff
    # auf die frisch geschriebene .exe, waehrend Nuitka sie im letzten
    # Onefile-Packschritt noch nachbearbeitet (PermissionError WinError 5).
    # Erkennbar am Log, nicht am Exit-Code allein -- Nuitka liefert dafuer
    # keinen eigenen, unterscheidbaren Exit-Code.
    $LogInhalt = Get-Content -Raw -Path $NuitkaLogPfad -ErrorAction SilentlyContinue
    $VirenscannerVerdacht = $LogInhalt -and (
        $LogInhalt -match "PermissionError" -and $LogInhalt -match "WinError 5"
    )
    Remove-Item -Path $NuitkaLogPfad -ErrorAction SilentlyContinue

    if ($VirenscannerVerdacht) {
        throw @"
Nuitka-Build fehlgeschlagen (Exit-Code $LASTEXITCODE) -- vermutlich Virenscanner-Sperre, kein Code-Fehler.

Erkanntes Muster: PermissionError/WinError 5 beim Schreiben der frisch erzeugten .exe im letzten Onefile-Packschritt. Das tritt auf, wenn ein Virenscanner (z. B. Windows Defender) die Datei kurzzeitig sperrt, waehrend Nuitka sie noch nachbearbeitet.

Alternative, die in der Praxis zuverlaessig funktioniert: Ausschluss fuer die Ordner 'build\' und 'dist\' dieses Projekts unter Windows-Sicherheit -> Viren- und Bedrohungsschutz -> Einstellungen fuer den Viren- und Bedrohungsschutz verwalten -> Ausschluesse hinzufuegen oder entfernen eintragen, danach diesen Build erneut ausfuehren.
"@
    }
    throw "Nuitka-Build fehlgeschlagen (Exit-Code $LASTEXITCODE). Ausgabe oben pruefen."
}
Remove-Item -Path $NuitkaLogPfad -ErrorAction SilentlyContinue

$ExePfad = Join-Path $OutputDir "$AusgabeName.exe"
if (-not (Test-Path $ExePfad)) {
    throw "Erwartete Ausgabedatei '$ExePfad' wurde nicht erzeugt."
}

# SHA256-Checksumme dokumentieren (python-Regelwerk 18.10 -- Integritaetspruefung).
$Hash = Get-FileHash -Path $ExePfad -Algorithm SHA256
$HashZeile = "$($Hash.Hash)  $AusgabeName.exe"
$HashDatei = Join-Path $OutputDir "$AusgabeName.exe.sha256"
Set-Content -Path $HashDatei -Value $HashZeile -Encoding ascii -NoNewline

Write-Host ""
Write-Host "Build erfolgreich: $ExePfad" -ForegroundColor Green
Write-Host "Groesse: $([math]::Round((Get-Item $ExePfad).Length / 1MB, 1)) MB" -ForegroundColor Green
Write-Host "SHA256: $($Hash.Hash)" -ForegroundColor Green
Write-Host "Checksumme geschrieben nach: $HashDatei" -ForegroundColor Green
