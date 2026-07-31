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

    Zwei Datenquellen, klar getrennt in eigenen Seitenabschnitten:
    1. GitHub Pull Requests (ab der Veroeffentlichung entstanden).
    2. Historische GitLab-Merge-Requests (urspruengliche private
       Entwicklung) -- werden von der weiterhin erreichbaren internen
       raspiforge-GitLab-API gelesen (analog zu Redmine als Datenquelle
       fuer die Ticket-Seiten) und mit derselben Anonymisierungsfunktion
       wie generiere_wiki-GitHub.ps1 behandelt, bevor sie geschrieben
       werden. Ohne diesen zweiten Abschnitt fehlten die ca. 138
       historischen MRs vollstaendig im GitHub-Wiki (real bemerkt und
       nachgetragen).

    Unterschiede zur GitLab-Fassung (Abschnitt 1):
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

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad des internen, historischen Repos.
    Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\generiere_mr_uebersicht-GitHub.ps1
#>
param(
    [string]$githubOwner = "Josbrig",
    [string]$githubRepo = "FritzBoxAnalyse",
    [string]$gitlabProjectPath = "tools/fritzboxanalyse"
)

$ErrorActionPreference = "Stop"

$githubToken = [System.Environment]::GetEnvironmentVariable("GITHUB_TOKEN", "User")
if (-not $githubToken) {
    Write-Error "GITHUB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$githubHeaders = @{ "Authorization" = "Bearer $githubToken"; "Accept" = "application/vnd.github+json" }
$githubApiBase = "https://api.github.com/repos/$githubOwner/$githubRepo"

$gitlabToken = [System.Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "User")
if (-not $gitlabToken) {
    Write-Error "GITLAB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$gitlabBaseUrl = [System.Environment]::GetEnvironmentVariable("GITLAB_BASE_URL", "User")
if (-not $gitlabBaseUrl) { $gitlabBaseUrl = "https://your-gitlab-instance/api/v4" }
$gitlabHeaders = @{ "PRIVATE-TOKEN" = $gitlabToken; "Content-Type" = "application/json" }
$encodedGitlabPath = [uri]::EscapeDataString($gitlabProjectPath)
$gitlabProjectId = (Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$encodedGitlabPath" -Headers $gitlabHeaders).id

function Get-AlleGitLabMergeRequests {
    $alle = @()
    $seite = 1
    do {
        $resp = Invoke-WebRequest -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/merge_requests?state=all&per_page=100&page=$seite" -Headers $gitlabHeaders
        $alle += ($resp.Content | ConvertFrom-Json)
        $naechste = $resp.Headers["X-Next-Page"] | Select-Object -First 1
        $seite = if ($naechste -and $naechste -ne "") { [int]$naechste } else { 0 }
    } while ($seite -gt 0)
    return $alle
}

function ConvertTo-Anonymisiert {
    <# Siehe generiere_wiki-GitHub.ps1 fuer den vollen Befund/Kontext:
       Redmine/GitLab selbst wurden nie durch den Mirror-Filterlauf
       bereinigt, Freitexte enthalten interne Namen im Klartext. Inkl.
       Branch-URL-Umschreibung auf echte GitHub-Links. #>
    param([string]$text)
    if (-not $text) { return $text }
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/tree/([a-zA-Z0-9/_.-]+?)([.,;\s]|$)', "https://github.com/Josbrig/FritzBoxAnalyse/tree/`$1`$2")
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/merge_requests/(\d+)', ([char]96 + 'interner MR !$1 (kein GitHub-Aequivalent)' + [char]96))
    $text = [regex]::Replace($text, '(https://raspiforge[a-zA-Z0-9/_.:-]*)', ([char]96 + '$1' + [char]96))
    $muster = @(
        'SimbrigEuApiKey', 'simbrig-dokuwiki', 'claude:skills:simbrig:',
        'simbrig\.eu', 'simbrig.eu', 'JOS_ADMIN_TOKEN',
        'mirrors/fritzboxanalyse_github', 'fritzboxanalyse_github',
        'kai@raspiforge', 'kai@', 'agent@raspiforge', 'jos-agent',
        'jos (Agent)', 'jos', '.config/simbrig/', 'simbr',
        '192.168.178.120', 'MEGAGAMER', 'DAN-O-MAT', 'RASPIFORGE_TOKEN',
        'https://raspiforge:3443', 'https://raspiforge', 'raspiforge:3443',
        'RASPIFORGE', 'RaspiForge', 'Raspiforge', 'raspiforge'
    )
    $ersatz = @(
        'WikiApiKey', 'agent-dokuwiki', 'claude:skills:agent:',
        'wiki.example.invalid', 'wiki.example.invalid', 'NUTZER_ADMIN_TOKEN',
        'mirrors/interner-mirror', 'interner-mirror',
        'agent@gitserver.example.invalid', 'agent@',
        'agent@gitserver.example.invalid', 'nutzer-agent',
        'Nutzer (Agent)', 'nutzer', '.config/wiki-example-invalid/', 'nutzer',
        '10.0.0.1', 'ENTWICKLUNGSRECHNER', 'ZUSATZSYSTEM', 'GITLAB_ADMIN_TOKEN',
        'https://gitserver.example.invalid:3443', 'https://gitserver.example.invalid',
        'gitserver.example.invalid:3443', 'GITSERVER', 'GitServer', 'Gitserver', 'gitserver'
    )
    for ($i = 0; $i -lt $muster.Count; $i++) {
        $text = $text.Replace($muster[$i], $ersatz[$i])
    }
    return $text
}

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

Write-Output "Lese alle GitHub Pull Requests..."
$mrs = Get-AlleGitHubPulls
Write-Output "Gefunden: $($mrs.Count) Pull Requests."

# Reine Meta-Tickets ueber die Veroeffentlichungsvorbereitung selbst --
# siehe generiere_wiki-GitHub.ps1 fuer Begruendung/vollen Befund. Deren
# Ticket-Seiten werden nicht generiert, ein Link darauf waere tot.
$script:ausgeschlosseneMetaTickets = @(134, 135, 136, 137, 138, 142, 165, 168, 169, 170, 172, 219, 220, 221, 222, 223)

$gruppen = $mrs | Group-Object { if ($_.merged_at) { "gemergt" } elseif ($_.state -eq "closed") { "geschlossen (ohne Merge)" } else { "offen" } }
$reihenfolge = @("offen", "gemergt", "geschlossen (ohne Merge)")
$gruppenSortiert = $reihenfolge | ForEach-Object { $name = $_; $gruppen | Where-Object { $_.Name -eq $name } } | Where-Object { $_ }

$abschnitte = @()
foreach ($gruppe in $gruppenSortiert) {
    $zeilen = @("| PR | Titel | Ticket | Quellbranch | Merge-Commit |", "|---|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object number
    foreach ($mr in $sortiert) {
        $ticketNr = Get-TicketAusMrTitel -titel $mr.title
        if ($ticketNr -and $ticketNr -in $script:ausgeschlosseneMetaTickets) {
            $ticketLink = "#$ticketNr (interne Veroeffentlichungsvorbereitung)"
        } else {
            $ticketLink = if ($ticketNr) { "[#$ticketNr](Ticket-$ticketNr)" } else { "-" }
        }
        $titelEscaped = ($mr.title -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $sha = if ($mr.merge_commit_sha) { $mr.merge_commit_sha.Substring(0, 8) } else { "-" }
        $zeilen += "| [#$($mr.number)]($($mr.html_url)) | $titelEscaped | $ticketLink | ``$($mr.head.ref)`` | $sha |"
    }
    $abschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

Write-Output "Lese alle historischen GitLab-Merge-Requests..."
$gitlabMrs = Get-AlleGitLabMergeRequests
Write-Output "Gefunden: $($gitlabMrs.Count) historische Merge Requests."

$gitlabGruppen = $gitlabMrs | Group-Object { if ($_.state -eq "merged") { "gemergt" } elseif ($_.state -eq "closed") { "geschlossen (ohne Merge)" } else { "offen" } }
$gitlabGruppenSortiert = $reihenfolge | ForEach-Object { $name = $_; $gitlabGruppen | Where-Object { $_.Name -eq $name } } | Where-Object { $_ }

$gitlabAbschnitte = @()
foreach ($gruppe in $gitlabGruppenSortiert) {
    $zeilen = @("| MR | Titel | Ticket | Quellbranch | Merge-Commit |", "|---|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object iid
    foreach ($mr in $sortiert) {
        $titelAnonymisiert = ConvertTo-Anonymisiert -text $mr.title
        $ticketNr = Get-TicketAusMrTitel -titel $titelAnonymisiert
        if ($ticketNr -and $ticketNr -in $script:ausgeschlosseneMetaTickets) {
            $ticketLink = "#$ticketNr (interne Veroeffentlichungsvorbereitung)"
        } else {
            $ticketLink = if ($ticketNr) { "[#$ticketNr](Ticket-$ticketNr)" } else { "-" }
        }
        $titelEscaped = ($titelAnonymisiert -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $quellbranchAnonymisiert = ConvertTo-Anonymisiert -text $mr.source_branch
        $sha = if ($mr.merge_commit_sha) { $mr.merge_commit_sha.Substring(0, 8) } else { "-" }
        # Keine Web-URL zum internen GitLab verlinken -- waere ein toter
        # bzw. unerreichbarer Link fuer aussenstehende Leser, siehe
        # Docs/Bericht_2026-07-28_GitHub-Bestandsaufnahme.md Abschnitt 4.
        $zeilen += "| !$($mr.iid) | $titelEscaped | $ticketLink | ``$quellbranchAnonymisiert`` | $sha |"
    }
    $gitlabAbschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

$einleitungZeilen = @(
    "# Merge-Requests",
    "",
    "Automatisch generiert aus zwei Quellen",
    "(``scripts/wiki/generiere_mr_uebersicht-GitHub.ps1``, Ticket #171). Diese",
    "Seite ist eine reine Ableitung -- Aenderungen hier gehen beim naechsten",
    "Lauf verloren, siehe [Startseite](Home) fuer den Hintergrund.",
    "",
    "Ticket-Zuordnung wird per Regex aus dem Titel abgeleitet (Muster",
    "``#<nr>``) -- Eintraege ohne Ticketnummer im Titel bleiben ohne",
    "Zuordnung.",
    "",
    "## GitHub Pull Requests",
    "",
    "Direkt auf GitHub entstanden, ab der Veroeffentlichung.",
    "",
    "Gesamt: $($mrs.Count) Pull Requests in $($gruppenSortiert.Count) Gruppen.",
    "",
    ($abschnitte -join "`n`n"),
    "",
    "## Historische Merge Requests (urspruengliche private Entwicklung)",
    "",
    "Aus dem privaten Ticket-System der urspruenglichen Entwicklung",
    "(siehe [Startseite](Home) fuer den Hintergrund) -- keine echten",
    "GitHub-PR-Objekte, reine Text-Nachbildung ohne funktionierenden Link",
    "zum internen System.",
    "",
    "Gesamt: $($gitlabMrs.Count) historische Merge Requests in",
    "$($gitlabGruppenSortiert.Count) Gruppen.",
    "",
    ($gitlabAbschnitte -join "`n`n")
)
$inhalt = $einleitungZeilen -join "`n"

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
