<#
.SYNOPSIS
    Schreibt den Inhalt von FritzBoxAnalyse_Home_Inhalt.md in die
    GitHub-Wiki-Startseite "Home".

.DESCRIPTION
    GitHub-Pendant zu aktualisiere_home.ps1 (Ticket #171, EPIC #127).
    GitHub-Wikis haben keine REST-Schreib-API (anders als GitLab) --
    Schreibzugriff funktioniert ausschliesslich per Git-Push auf das
    separate ``<repo>.wiki.git``-Repository (real recherchiert, siehe
    Docs/Bericht_2026-07-28_GitHub-Bestandsaufnahme.md Abschnitt 1.3).

    Ablauf: Wiki-Repo in ein temporaeres Verzeichnis klonen, Zieldatei
    schreiben, committen, pushen. Wiederholt ausfuehrbar (idempotent) --
    ein Commit ohne inhaltliche Aenderung wird uebersprungen.

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\aktualisiere_home-GitHub.ps1
#>
param(
    [string]$githubOwner = "Josbrig",
    [string]$githubRepo = "FritzBoxAnalyse"
)

$ErrorActionPreference = "Stop"

$githubToken = [System.Environment]::GetEnvironmentVariable("GITHUB_TOKEN", "User")
if (-not $githubToken) {
    Write-Error "GITHUB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}

$wikiCloneUrl = "https://x-access-token:$githubToken@github.com/$githubOwner/$githubRepo.wiki.git"
$tempVerzeichnis = Join-Path ([System.IO.Path]::GetTempPath()) "github-wiki-sync-$([System.Guid]::NewGuid().ToString('N'))"

try {
    git clone $wikiCloneUrl $tempVerzeichnis 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone des Wiki-Repos fehlgeschlagen (Exit-Code $LASTEXITCODE)." }

    Push-Location $tempVerzeichnis
    git config user.name "FritzBoxAnalyse-Agent"
    git config user.email "noreply@users.noreply.github.com"

    $quelldatei = Join-Path $PSScriptRoot "FritzBoxAnalyse_Home_Inhalt.md"
    Copy-Item -Path $quelldatei -Destination (Join-Path $tempVerzeichnis "Home.md") -Force

    git add "Home.md"
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Home.md unveraendert -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Home aus FritzBoxAnalyse_Home_Inhalt.md" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen (Exit-Code $LASTEXITCODE)." }
        Write-Output "Aktualisiert: Home"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) {
        Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue
    }
}
