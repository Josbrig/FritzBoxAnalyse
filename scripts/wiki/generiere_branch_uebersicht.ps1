<#
.SYNOPSIS
    Generiert die Wiki-Seite "Branches" mit allen Git-Branches dieses
    Projekts (inkl. bereits gemergter) und deren Ticket-Zuordnung.

.DESCRIPTION
    Teil der projektspezifischen Ausnahme aus
    Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md Abschnitt 7a und
    Docs/KONZEPT_Wiki-Autonomie-Demonstration.md (Ticket #127/#128/#132):
    ABWEICHEND vom sonst geltenden Grundsatz "nur Standard-Branches
    veroeffentlichen" werden hier ALLE Branches gelistet, da die
    vollstaendige Nachvollziehbarkeit selbst der Nachweis ist, den dieses
    Projekt erbringen soll.

    Gruppierung nach Praefix (feature/fix/doku/chore/sonstige) --
    begruendet: bei ueber 120 Branches ist eine chronologische oder
    Ticket-sortierte Liste unuebersichtlich, waehrend die Praefixe
    bereits eine im Projekt etablierte, aussagekraeftige Kategorisierung
    sind (siehe Commit-Historie: feature=Funktionsumsetzung,
    fix=Fehlerbehebung, doku=reine Dokumentation, chore=Werkzeuge/Skripte).

    Ticket-Zuordnung ueber Regex auf den Branch-Namen
    (^<praefix>/(\d+)-...) -- deckt die ueberwiegende Mehrheit ab; Branches
    ohne Ticketnummer im Namen (z. B. reine Konzept-Branches) bleiben ohne
    Zuordnung, das ist korrekt (nicht jeder Branch gehoert zu genau einem
    Ticket).

    Wiederholt ausfuehrbar (idempotent), analog zu generiere_wiki.ps1.

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad. Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\generiere_branch_uebersicht.ps1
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

function Get-AlleBranches {
    $alle = @()
    $seite = 1
    do {
        $resp = Invoke-WebRequest -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/repository/branches?per_page=100&page=$seite" -Headers $gitlabHeaders
        $alle += ($resp.Content | ConvertFrom-Json)
        $naechste = $resp.Headers["X-Next-Page"] | Select-Object -First 1
        $seite = if ($naechste -and $naechste -ne "") { [int]$naechste } else { 0 }
    } while ($seite -gt 0)
    return $alle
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

Write-Output "Lese alle Branches..."
$branches = Get-AlleBranches
Write-Output "Gefunden: $($branches.Count) Branches."

$gruppen = $branches | Group-Object { Get-BranchPraefix -name $_.name } | Sort-Object Name

$abschnitte = @()
foreach ($gruppe in $gruppen) {
    $zeilen = @("| Branch | Ticket | Status | Letzter Commit |", "|---|---|---|---|")
    $sortiert = $gruppe.Group | Sort-Object name
    foreach ($b in $sortiert) {
        $ticketNr = Get-TicketAusBranchname -name $b.name
        $ticketLink = if ($ticketNr) { "[[Ticket-$ticketNr|#$ticketNr]]" } else { "-" }
        $status = if ($b.merged) { "gemergt" } else { "offen" }
        # "#<nr>" im Commit-Titel muss escaped werden, sonst wandelt GitLab
        # Flavored Markdown es automatisch in einen Link zum extern
        # hinterlegten Issue-Tracker (Redmine) um -- siehe
        # generiere_wiki.ps1/ConvertTo-SicherenWikiText fuer den vollen
        # Befund (real beobachtet: Ticketnummer-Klick landete auf Redmine,
        # widerspricht der redmine-freien GitHub-Vorbereitung).
        $commitTitel = ($b.commit.title -replace '\|', '\|') -replace '#(\d+)', '\#$1'
        $zeilen += "| [$($b.name)]($($b.web_url)) | $ticketLink | $status | $commitTitel |"
    }
    $abschnitte += "## $($gruppe.Name) ($($gruppe.Count))`n`n$($zeilen -join "`n")"
}

$inhalt = @"
# Branches

Automatisch generiert aus dem GitLab-Repository dieses Projekts
(``scripts/wiki/generiere_branch_uebersicht.ps1``, Ticket #132). Diese
Seite ist eine reine Ableitung -- Aenderungen hier gehen beim naechsten
Lauf verloren, siehe [[FritzBoxAnalyse_Home|Startseite]] fuer den Hintergrund.

**Hinweis:** Abweichend vom sonst ueblichen Vorgehen, nur Standard-/
veroeffentlichte Branches zu zeigen, listet diese Seite ALLE Branches
dieses Projekts, auch bereits gemergte Feature-Branches -- siehe
[[FritzBoxAnalyse_Home|Startseite]] fuer die Begruendung (vollstaendige
Nachvollziehbarkeit als Demonstrationszweck).

Gesamt: $($branches.Count) Branches in $($gruppen.Count) Gruppen.

$($abschnitte -join "`n`n")
"@
Write-GitLabWikiSeite -slug "Branches" -titel "Branches" -inhalt $inhalt

Write-Output "Fertig."
