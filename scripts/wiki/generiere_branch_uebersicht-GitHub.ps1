<#
.SYNOPSIS
    Generiert die GitHub-Wiki-Seite "Branches" mit allen Git-Branches
    dieses Projekts (inkl. bereits gemergter) und deren Ticket-Zuordnung.

.DESCRIPTION
    GitHub-Pendant zu generiere_branch_uebersicht.ps1 (Ticket #171,
    EPIC #127) -- siehe dort fuer Hintergrund/Begruendung der
    Praefix-Gruppierung, die hier unveraendert uebernommen wird.

    Zwei Unterschiede zur GitLab-Fassung:
    - Branches-API: GitHub statt GitLab (anderes Antwortformat, aber
      strukturell vergleichbar -- siehe Docs/Bericht_2026-07-28_GitHub-
      Bestandsaufnahme.md Abschnitt 1.2).
    - Wiki-Schreibmechanik: Git-Push auf das .wiki.git-Repo statt
      REST-API (kein Aequivalent bei GitHub, siehe Abschnitt 1.3 dort).
      [[Seite|Text]]-Wikilinks (MediaWiki-Syntax, GitLab) werden durch
      normale Markdown-Links [Text](Seite) ersetzt, da GitHub-Wikis im
      Markdown-Modus die Kurzsyntax nicht rendern (Abschnitt 3 dort).

    Wiederholt ausfuehrbar (idempotent).

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\generiere_branch_uebersicht-GitHub.ps1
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

function Get-AlleGitHubBranches {
    $alle = @()
    $seite = 1
    do {
        $resp = Invoke-RestMethod -Uri "$githubApiBase/branches?per_page=100&page=$seite" -Headers $githubHeaders
        $alle += $resp
        $seite++
    } while ($resp.Count -eq 100)
    return $alle
}

function Get-CommitKurztitel {
    # GitHub liefert im branches-Endpunkt nur SHA+URL, keine Commit-
    # Message (anders als GitLab, das die volle Commit-Struktur
    # mitliefert) -- deshalb pro Branch ein Zusatzaufruf noetig, real
    # gegen die API geprueft.
    param([string]$sha)
    $commit = Invoke-RestMethod -Uri "$githubApiBase/commits/$sha" -Headers $githubHeaders
    return $commit.commit.message.Split("`n")[0]
}

function Get-TicketAusBranchname {
    param([string]$name)
    if ($name -match '^[a-zA-Z]+/(\d+)-') {
        return [int]$Matches[1]
    }
    return $null
}

function Get-BranchPraefix {
    param([string]$name)
    if ($name -match '^([a-zA-Z]+)/') {
        return $Matches[1]
    }
    return "(ohne Praefix)"
}

Write-Output "Lese alle Branches von GitHub..."
$branches = Get-AlleGitHubBranches
Write-Output "Gefunden: $($branches.Count) Branches."

# Merge-Status ist bei GitHub nicht direkt im branches-Endpunkt enthalten
# (anders als GitLab); wird deshalb ueber die Pulls-API ermittelt: jeder
# gemergte PR kennt seinen head.ref-Branchnamen.
$prsResp = Invoke-RestMethod -Uri "$githubApiBase/pulls?state=all&per_page=100" -Headers $githubHeaders
$gemergteBranches = @{}
foreach ($pr in $prsResp) {
    if ($pr.merged_at) { $gemergteBranches[$pr.head.ref] = $true }
}

# Reine Meta-Tickets ueber die Veroeffentlichungsvorbereitung selbst --
# siehe generiere_wiki-GitHub.ps1 fuer Begruendung/vollen Befund. Deren
# Ticket-Seiten werden nicht generiert, ein Link darauf waere tot.
$script:ausgeschlosseneMetaTickets = @(134, 135, 136, 137, 138, 142, 165, 168, 169, 170, 172, 219, 220, 221, 222, 223)

$gruppen = $branches | Group-Object { Get-BranchPraefix -name $_.name } | Sort-Object Name

$abschnitte = @()
foreach ($gruppe in $gruppen) {
    $zeilen = @("| Branch | Ticket | Status | Letzter Commit |", "|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object name
    foreach ($b in $sortiert) {
        $ticketNr = Get-TicketAusBranchname -name $b.name
        if ($ticketNr -and $ticketNr -in $script:ausgeschlosseneMetaTickets) {
            $ticketLink = "#$ticketNr (interne Veroeffentlichungsvorbereitung)"
        } else {
            $ticketLink = if ($ticketNr) { "[#$ticketNr](Ticket-$ticketNr)" } else { "-" }
        }
        $status = if ($gemergteBranches.ContainsKey($b.name)) { "gemergt" } else { "offen" }
        $branchUrl = "https://github.com/$githubOwner/$githubRepo/tree/$($b.name)"
        # "#<nr>" im Commit-Titel escapen, damit es auf der Wiki-Seite
        # nicht als (nicht existierender) GitHub-Issue-Link interpretiert
        # wird -- analog zum GitLab-Skript, dort wegen des externen
        # Redmine-Issue-Trackers noetig.
        $commitTitel = ((Get-CommitKurztitel -sha $b.commit.sha) -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $zeilen += "| [$($b.name)]($branchUrl) | $ticketLink | $status | $commitTitel |"
    }
    $abschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

$inhalt = @"
# Branches

Automatisch generiert aus dem GitHub-Repository dieses Projekts
(``scripts/wiki/generiere_branch_uebersicht-GitHub.ps1``, Ticket #171).
Diese Seite ist eine reine Ableitung -- Aenderungen hier gehen beim
naechsten Lauf verloren, siehe [Startseite](Home) fuer den Hintergrund.

**Hinweis:** Abweichend vom sonst ueblichen Vorgehen, nur Standard-/
veroeffentlichte Branches zu zeigen, listet diese Seite ALLE Branches
dieses Projekts, auch bereits gemergte Feature-Branches -- siehe
[Startseite](Home) fuer die Begruendung (vollstaendige Nachvollziehbarkeit
als Demonstrationszweck).

Gesamt: $($branches.Count) Branches in $($gruppen.Count) Gruppen.

$($abschnitte -join "`n`n")
"@

$githubWikiCloneUrl = "https://x-access-token:$githubToken@github.com/$githubOwner/$githubRepo.wiki.git"
$tempVerzeichnis = Join-Path ([System.IO.Path]::GetTempPath()) "github-wiki-sync-$([System.Guid]::NewGuid().ToString('N'))"
try {
    git clone $githubWikiCloneUrl $tempVerzeichnis 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone des Wiki-Repos fehlgeschlagen." }
    Push-Location $tempVerzeichnis
    git config user.name "FritzBoxAnalyse-Agent"
    git config user.email "noreply@users.noreply.github.com"
    Set-Content -Path "Branches.md" -Value $inhalt -NoNewline
    git add "Branches.md"
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Branches.md unveraendert -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Branches-Uebersicht" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen." }
        Write-Output "Aktualisiert: Branches"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) { Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue }
}

Write-Output "Fertig."
