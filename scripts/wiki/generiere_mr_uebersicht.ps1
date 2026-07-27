<#
.SYNOPSIS
    Generiert die Wiki-Seite "Merge-Requests" mit allen GitLab-MRs dieses
    Projekts (offen und gemergt) und deren Ticket-/Branch-Verlinkung.

.DESCRIPTION
    Teil der projektspezifischen Ausnahme aus
    Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md Abschnitt 7a und
    Docs/KONZEPT_Wiki-Autonomie-Demonstration.md (Ticket #127/#128/#131).

    Ticket-Zuordnung ueber Regex auf den MR-Titel ("... (Ticket #<nr>)"
    oder "Fix #<nr>" o.ae.) -- deckt die ueberwiegende Mehrheit ab, da
    saemtliche bisherigen MRs dieses Projekts durchgehend "#<nr>" im
    Titel fuehren (siehe Commit-/MR-Historie).

    Analog zu generiere_branch_uebersicht.ps1: Gruppierung nach Status
    (gemergt/offen), da bei ueber 120 MRs eine flache Liste unuebersichtlich
    waere; innerhalb der Gruppe sortiert nach MR-IID.

    Wiederholt ausfuehrbar (idempotent).

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad. Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\generiere_mr_uebersicht.ps1
#>
param(
    [string]$gitlabProjectPath = "tools/fritzboxanalyse"
)

$gitlabToken = [System.Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "User")
if (-not $gitlabToken) {
    Write-Error "GITLAB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}

# Platzhalter-Default -- fuer die eigene GitLab-Instanz per User-Umgebungs-
# variable GITLAB_BASE_URL ueberschreiben (analog zu GITLAB_TOKEN).
$gitlabBaseUrl = [System.Environment]::GetEnvironmentVariable("GITLAB_BASE_URL", "User")
if (-not $gitlabBaseUrl) { $gitlabBaseUrl = "https://your-gitlab-instance/api/v4" }
$gitlabHeaders = @{ "PRIVATE-TOKEN" = $gitlabToken; "Content-Type" = "application/json" }

$encodedGitlabPath = [uri]::EscapeDataString($gitlabProjectPath)
$gitlabProjectId = (Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$encodedGitlabPath" -Headers $gitlabHeaders).id

function Get-AlleMergeRequests {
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

function Get-TicketAusMrTitel {
    param([string]$titel)
    if ($titel -match '#(\d+)') {
        return [int]$Matches[1]
    }
    return $null
}

function Write-GitLabWikiSeite {
    param([string]$slug, [string]$titel, [string]$inhalt)
    $titelBereinigt = $titel -replace '#', ''
    $body = @{ title = $titelBereinigt; content = $inhalt; format = "markdown" } | ConvertTo-Json -Depth 5
    try {
        Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/wikis/$slug" -Method Put -Headers $gitlabHeaders -Body $body | Out-Null
        Write-Output "Aktualisiert: $slug"
    } catch {
        Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/wikis" -Method Post -Headers $gitlabHeaders -Body $body | Out-Null
        Write-Output "Neu angelegt: $slug"
    }
}

Write-Output "Lese alle Merge Requests..."
$mrs = Get-AlleMergeRequests
Write-Output "Gefunden: $($mrs.Count) Merge Requests."

$gruppen = $mrs | Group-Object { if ($_.state -eq "merged") { "gemergt" } elseif ($_.state -eq "closed") { "geschlossen (ohne Merge)" } else { "offen" } }
$reihenfolge = @("offen", "gemergt", "geschlossen (ohne Merge)")
$gruppenSortiert = $reihenfolge | ForEach-Object { $name = $_; $gruppen | Where-Object { $_.Name -eq $name } } | Where-Object { $_ }

$abschnitte = @()
foreach ($gruppe in $gruppenSortiert) {
    $zeilen = @("| MR | Titel | Ticket | Quellbranch | Merge-Commit |", "|---|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object iid
    foreach ($mr in $sortiert) {
        $ticketNr = Get-TicketAusMrTitel -titel $mr.title
        $ticketLink = if ($ticketNr) { "[[Ticket-$ticketNr|#$ticketNr]]" } else { "-" }
        # "#<nr>" im MR-Titel muss escaped werden -- siehe
        # generiere_wiki.ps1/ConvertTo-SicherenWikiText fuer den vollen
        # Befund (GitLab Flavored Markdown wandelt "#<nr>" sonst in einen
        # Link zum extern hinterlegten Issue-Tracker Redmine um).
        $titelEscaped = ($mr.title -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $sha = if ($mr.merge_commit_sha) { $mr.merge_commit_sha.Substring(0, 8) } else { "-" }
        $zeilen += "| [!$($mr.iid)]($($mr.web_url)) | $titelEscaped | $ticketLink | ``$($mr.source_branch)`` | $sha |"
    }
    $abschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

$einleitungZeilen = @(
    "# Merge-Requests",
    "",
    "Automatisch generiert aus den GitLab-Merge-Requests dieses Projekts",
    "(``scripts/wiki/generiere_mr_uebersicht.ps1``, Ticket #131). Diese Seite",
    "ist eine reine Ableitung -- Aenderungen hier gehen beim naechsten Lauf",
    "verloren, siehe [[FritzBoxAnalyse_Home|Startseite]] fuer den Hintergrund.",
    "",
    "Ticket-Zuordnung wird per Regex aus dem MR-Titel abgeleitet (Muster",
    "``#<nr>``) -- MRs ohne Ticketnummer im Titel bleiben ohne Zuordnung.",
    "",
    "Gesamt: $($mrs.Count) Merge Requests in $($gruppenSortiert.Count) Gruppen.",
    ""
)
$inhalt = ($einleitungZeilen -join "`n") + "`n" + ($abschnitte -join "`n`n")
Write-GitLabWikiSeite -slug "Merge-Requests" -titel "Merge-Requests" -inhalt $inhalt

Write-Output "Fertig."
