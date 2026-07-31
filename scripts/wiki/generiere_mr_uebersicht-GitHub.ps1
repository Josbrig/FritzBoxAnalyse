<#
.SYNOPSIS
    Generiert die GitHub-Wiki-Seite "Merge-Requests" mit allen historischen
    Pull Requests dieses Projekts (offen, gemergt, geschlossen) und deren
    Ticket-/Branch-Verlinkung.

.DESCRIPTION
    GitHub-Pendant zu generiere_mr_uebersicht.ps1 (Ticket #171, EPIC #127)
    -- siehe dort fuer Hintergrund/Begruendung der Status-Gruppierung, die
    hier unveraendert uebernommen wird. Seitenname "Merge-Requests" bleibt
    bewusst erhalten (historischer Bezug zu den urspruenglichen GitLab-MRs),
    auch wenn GitHub den Begriff "Pull Request" verwendet.

    Unterschiede zur GitLab-Fassung:
    - API: GitHub Pulls-API statt GitLab Merge-Requests-API. Feldnamen
      unterscheiden sich (siehe Docs/Bericht_2026-07-28_GitHub-
      Bestandsaufnahme.md Abschnitt 1.1): iid->number,
      source_branch/target_branch->head.ref/base.ref,
      merge_commit_sha->merge_commit_sha (identisch).
    - Wiki-Schreibmechanik: Git-Push auf das .wiki.git-Repo statt REST-API.
    - [[Seite|Text]]-Wikilinks -> normale Markdown-Links [Text](Seite).

    Wiederholt ausfuehrbar (idempotent).

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\generiere_mr_uebersicht-GitHub.ps1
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
$githubHeaders = @{ "Authorization" = "Bearer $githubToken"; "Accept" = "application/vnd.github+json" }
$githubApiBase = "https://api.github.com/repos/$githubOwner/$githubRepo"

function Get-AlleGitHubPulls {
    $alle = @()
    $seite = 1
    do {
        $resp = Invoke-RestMethod -Uri "$githubApiBase/pulls?state=all&per_page=100&page=$seite" -Headers $githubHeaders
        $alle += $resp
        $seite++
    } while ($resp.Count -eq 100)
    return $alle
}

function Get-TicketAusMrTitel {
    param([string]$titel)
    if ($titel -match '#(\d+)') {
        return [int]$Matches[1]
    }
    return $null
}

Write-Output "Lese alle Pull Requests..."
$mrs = Get-AlleGitHubPulls
Write-Output "Gefunden: $($mrs.Count) Pull Requests."

$gruppen = $mrs | Group-Object { if ($_.merged_at) { "gemergt" } elseif ($_.state -eq "closed") { "geschlossen (ohne Merge)" } else { "offen" } }
$reihenfolge = @("offen", "gemergt", "geschlossen (ohne Merge)")
$gruppenSortiert = $reihenfolge | ForEach-Object { $name = $_; $gruppen | Where-Object { $_.Name -eq $name } } | Where-Object { $_ }

$abschnitte = @()
foreach ($gruppe in $gruppenSortiert) {
    $zeilen = @("| PR | Titel | Ticket | Quellbranch | Merge-Commit |", "|---|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object number
    foreach ($mr in $sortiert) {
        $ticketNr = Get-TicketAusMrTitel -titel $mr.title
        $ticketLink = if ($ticketNr) { "[#$ticketNr](Ticket-$ticketNr)" } else { "-" }
        $titelEscaped = ($mr.title -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $sha = if ($mr.merge_commit_sha) { $mr.merge_commit_sha.Substring(0, 8) } else { "-" }
        $zeilen += "| [#$($mr.number)]($($mr.html_url)) | $titelEscaped | $ticketLink | ``$($mr.head.ref)`` | $sha |"
    }
    $abschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

$einleitungZeilen = @(
    "# Merge-Requests",
    "",
    "Automatisch generiert aus den GitHub-Pull-Requests dieses Projekts",
    "(``scripts/wiki/generiere_mr_uebersicht-GitHub.ps1``, Ticket #171). Diese",
    "Seite ist eine reine Ableitung -- Aenderungen hier gehen beim naechsten",
    "Lauf verloren, siehe [Startseite](Home) fuer den Hintergrund.",
    "",
    "**Hinweis:** Diese Seite zeigt nur Pull Requests, die direkt auf",
    "GitHub entstanden sind (ab der Veroeffentlichung). Die zahlreichen",
    "historischen Merge Requests aus der urspruenglichen, privaten",
    "Entwicklung sind nicht als GitHub-PRs uebertragen (siehe",
    "[Tickets-Uebersicht](Tickets-Uebersicht) fuer die zugehoerigen Branch-",
    "Namen je historischem Ticket).",
    "",
    "Ticket-Zuordnung wird per Regex aus dem PR-Titel abgeleitet (Muster",
    "``#<nr>``) -- PRs ohne Ticketnummer im Titel bleiben ohne Zuordnung.",
    "",
    "Gesamt: $($mrs.Count) Pull Requests in $($gruppenSortiert.Count) Gruppen.",
    ""
)
$inhalt = ($einleitungZeilen -join "`n") + "`n" + ($abschnitte -join "`n`n")

$githubWikiCloneUrl = "https://x-access-token:$githubToken@github.com/$githubOwner/$githubRepo.wiki.git"
$tempVerzeichnis = Join-Path ([System.IO.Path]::GetTempPath()) "github-wiki-sync-$([System.Guid]::NewGuid().ToString('N'))"
try {
    git clone $githubWikiCloneUrl $tempVerzeichnis 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone des Wiki-Repos fehlgeschlagen." }
    Push-Location $tempVerzeichnis
    git config user.name "FritzBoxAnalyse-Agent"
    git config user.email "noreply@users.noreply.github.com"
    Set-Content -Path "Merge-Requests.md" -Value $inhalt -NoNewline
    git add "Merge-Requests.md"
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Merge-Requests.md unveraendert -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Merge-Requests-Uebersicht" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen." }
        Write-Output "Aktualisiert: Merge-Requests"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) { Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue }
}

Write-Output "Fertig."
