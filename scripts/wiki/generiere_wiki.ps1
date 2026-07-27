<#
.SYNOPSIS
    Generiert die Wiki-Seiten "Tickets-Uebersicht" und "Ticket-<nr>" im
    GitLab-Wiki aus dem aktuellen Redmine-Ticketbestand.

.DESCRIPTION
    Teil der projektspezifischen Ausnahme aus
    Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md Abschnitt 7a und
    Docs/KONZEPT_Wiki-Autonomie-Demonstration.md (Ticket #127/#128/#129):
    FritzBoxAnalyse veroeffentlicht seine komplette Redmine-Organisation
    als Demonstration autonomer KI-Agent-Projektfuehrung.

    Wiederholt ausfuehrbar (idempotent): jeder Lauf ueberschreibt die
    generierten Seiten vollstaendig neu aus dem aktuellen API-Stand.
    Generierte Seiten sind reine Ableitung -- keine manuelle
    Nachbearbeitung vorgesehen (siehe Konzept Abschnitt 1).

    Nutzt Paginierung fuer Redmine (>100 Tickets) -- bei aktuell 132
    Tickets zwingend, sonst wuerden nur die ersten 100 erfasst.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad. Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\generiere_wiki.ps1
#>
param(
    [int]$projectId = 2,
    [string]$gitlabProjectPath = "tools/fritzboxanalyse"
)

$redmineToken = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $redmineToken) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$gitlabToken = [System.Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "User")
if (-not $gitlabToken) {
    Write-Error "GITLAB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}

# Platzhalter-Default -- fuer die eigene Redmine-Instanz per User-Umgebungs-
# variable REDMINE_BASE_URL ueberschreiben (analog zu REDMINE_TOKEN).
$redmineBaseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $redmineBaseUrl) { $redmineBaseUrl = "https://your-redmine-instance" }
$redmineHeaders = @{ "X-Redmine-API-Key" = $redmineToken }
# Platzhalter-Default -- fuer die eigene GitLab-Instanz per User-Umgebungs-
# variable GITLAB_BASE_URL ueberschreiben (analog zu GITLAB_TOKEN).
$gitlabBaseUrl = [System.Environment]::GetEnvironmentVariable("GITLAB_BASE_URL", "User")
if (-not $gitlabBaseUrl) { $gitlabBaseUrl = "https://your-gitlab-instance/api/v4" }
$gitlabHeaders = @{ "PRIVATE-TOKEN" = $gitlabToken; "Content-Type" = "application/json" }

$encodedGitlabPath = [uri]::EscapeDataString($gitlabProjectPath)
$gitlabProjectId = (Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$encodedGitlabPath" -Headers $gitlabHeaders).id

function Get-AlleRedmineIssues {
    <# Liest ALLE Tickets des Projekts (offen+geschlossen) mit Journals+Relations, paginiert. #>
    $alle = @()
    $offset = 0
    $limit = 100
    do {
        $seite = Invoke-RestMethod -Uri "$redmineBaseUrl/issues.json?project_id=$projectId&status_id=*&limit=$limit&offset=$offset&sort=id" `
            -Headers $redmineHeaders -SkipCertificateCheck
        $alle += $seite.issues
        $offset += $limit
    } while ($offset -lt $seite.total_count)
    return $alle
}

function Get-RedmineIssueDetail {
    param([int]$id)
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/issues/$id.json?include=journals,relations" `
        -Headers $redmineHeaders -SkipCertificateCheck).issue
}

function Get-BranchAusJournal {
    <# Extrahiert den Branch-Namen aus der "Branch: <name>"-Journal-Notiz (start_ticket.ps1-Konvention). #>
    param($journals)
    foreach ($j in $journals) {
        if ($j.notes -match '^Branch:\s*(\S+)') {
            return $Matches[1]
        }
    }
    return $null
}

function Write-GitLabWikiSeite {
    param([string]$slug, [string]$titel, [string]$inhalt)
    # WICHTIG: $titel darf kein "#" enthalten -- GitLab leitet bei POST
    # (Neuanlage) den Datei-Slug aus dem Titel ab, unabhaengig vom
    # separat mitgegebenen $slug-Feld. Ein Titel wie "Ticket #108" fuehrt
    # dann zu einer physischen Datei "Ticket-#108.md" statt "Ticket-108.md"
    # -- bei einer spaeteren Aktualisierung (PUT auf den "sauberen" Slug
    # "Ticket-108") findet GitLab die Seite nicht (404), faellt auf POST
    # zurueck, der wegen Namenskollision im Dateisystem fehlschlaegt
    # ("Duplicate page"). Real reproduziert und hier behoben, indem "#"
    # konsequent aus dem Titel entfernt wird, bevor er an GitLab geht.
    $titelBereinigt = $titel -replace '#', ''
    $body = @{ title = $titelBereinigt; content = $inhalt; format = "markdown" } | ConvertTo-Json -Depth 5
    try {
        Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/wikis/$slug" -Method Put -Headers $gitlabHeaders -Body $body | Out-Null
        Write-Output "Aktualisiert: $slug"
    } catch {
        # Seite existiert noch nicht -> anlegen.
        Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/wikis" -Method Post -Headers $gitlabHeaders -Body $body | Out-Null
        Write-Output "Neu angelegt: $slug"
    }
}

function ConvertTo-TicketWikiSlug {
    param([int]$id)
    return "Ticket-$id"
}

function ConvertTo-SicherenWikiText {
    <#
    GitLab Flavored Markdown wandelt "#<nr>" im Fliesstext automatisch in
    einen Issue-Link um -- bei diesem Projekt ist im GitLab-Projekt
    Redmine als externer Issue-Tracker hinterlegt, wodurch dieser Autolink
    NICHT auf ein (nicht existierendes) GitLab-Issue zeigt, sondern direkt
    auf die Redmine-Instanz gitserver.example.invalid:3443 verweist (real beobachtet:
    Klick auf eine Ticketnummer im rohen Beschreibungstext landete auf
    Redmine). Das widerspricht dem Zweck dieses Wikis (redmine-freie
    Spiegelung als GitHub-Vorbereitung) fundamental -- ein spaeter auf
    GitHub veroeffentlichtes Wiki darf keinen Pfad zurueck ins private
    gitserver-Redmine haben.

    Fix: "#<nr>" im rohen Redmine-Text wird escaped ("\#<nr>"), damit GFM
    es als literalen Text statt als Issue-Referenz rendert. Betrifft
    Ticket-Beschreibungen und Journal-Notizen, die als Freitext aus
    Redmine kommen -- NICHT die von diesem Skript selbst erzeugten
    Wiki-Links (die nutzen bereits [[Ticket-<nr>|#<nr>>]] und sind davon
    nicht betroffen, da sie nach diesem Aufruf eingefuegt werden).
    #>
    param([string]$text)
    if (-not $text) { return $text }
    return ($text -replace '#(\d+)', '\#$1')
}

Write-Output "Lese alle Redmine-Tickets..."
$issuesKurz = Get-AlleRedmineIssues
Write-Output "Gefunden: $($issuesKurz.Count) Tickets. Lese Details (Journals/Relations)..."

$issuesDetail = @{}
$i = 0
foreach ($kurz in $issuesKurz) {
    $i++
    if ($i % 20 -eq 0) { Write-Output "  ... $i / $($issuesKurz.Count)" }
    $issuesDetail[$kurz.id] = Get-RedmineIssueDetail -id $kurz.id
    Start-Sleep -Milliseconds 100
}

Write-Output "Erzeuge Uebersichtsseite..."
$uebersichtZeilen = @("| ID | Titel | Tracker | Status | Meilenstein |", "|---|---|---|---|---|")
foreach ($kurz in $issuesKurz) {
    $meilenstein = if ($kurz.fixed_version) { $kurz.fixed_version.name } else { "" }
    $slug = ConvertTo-TicketWikiSlug -id $kurz.id
    $titelEscaped = $kurz.subject -replace '\|', '\|'
    $uebersichtZeilen += "| [[$slug|#$($kurz.id)]] | $titelEscaped | $($kurz.tracker.name) | $($kurz.status.name) | $meilenstein |"
}
$uebersichtInhalt = @"
# Tickets-Uebersicht

Automatisch generiert aus dem Redmine-Ticketbestand dieses Projekts
(``scripts/wiki/generiere_wiki.ps1``, Ticket #129). Diese Seite ist eine
reine Ableitung -- Aenderungen hier gehen beim naechsten Lauf verloren,
siehe [[FritzBoxAnalyse_Home|Startseite]] fuer den Hintergrund.

Gesamt: $($issuesKurz.Count) Tickets.

$($uebersichtZeilen -join "`n")
"@
Write-GitLabWikiSeite -slug "Tickets-Uebersicht" -titel "Tickets-Uebersicht" -inhalt $uebersichtInhalt

Write-Output "Erzeuge Einzelseiten je Ticket..."
foreach ($kurz in $issuesKurz) {
    $detail = $issuesDetail[$kurz.id]
    $slug = ConvertTo-TicketWikiSlug -id $kurz.id
    $branch = Get-BranchAusJournal -journals $detail.journals

    $beziehungenZeilen = @()
    foreach ($rel in $detail.relations) {
        if ($rel.issue_id -eq $kurz.id) {
            $beziehungenZeilen += "- $($rel.relation_type) [[$(ConvertTo-TicketWikiSlug -id $rel.issue_to_id)|#$($rel.issue_to_id)]]"
        } else {
            $beziehungenZeilen += "- (rueckwaertig) $($rel.relation_type) von [[$(ConvertTo-TicketWikiSlug -id $rel.issue_id)|#$($rel.issue_id)]]"
        }
    }
    if ($detail.parent) {
        $beziehungenZeilen += "- Uebergeordnetes Ticket: [[$(ConvertTo-TicketWikiSlug -id $detail.parent.id)|#$($detail.parent.id)]]"
    }

    $journalZeilen = @()
    foreach ($j in $detail.journals) {
        if ($j.notes) {
            $notizSicher = ConvertTo-SicherenWikiText -text $j.notes
            $journalZeilen += "### $($j.created_on)`n`n$notizSicher`n"
        }
    }

    $meilenstein = if ($detail.fixed_version) { $detail.fixed_version.name } else { "(keiner)" }
    $branchZeile = if ($branch) { "**Branch:** ``$branch``" } else { "**Branch:** (kein Branch verzeichnet)" }
    $beschreibungSicher = ConvertTo-SicherenWikiText -text $detail.description

    $inhalt = @"
# Ticket #$($detail.id): $($detail.subject)

[[Tickets-Uebersicht|Zurueck zur Uebersicht]]

**Tracker:** $($detail.tracker.name) | **Status:** $($detail.status.name) | **Meilenstein:** $meilenstein

$branchZeile

## Beschreibung

$beschreibungSicher

## Beziehungen

$(if ($beziehungenZeilen.Count -gt 0) { $beziehungenZeilen -join "`n" } else { "(keine)" })

## Journal / Notizen

$(if ($journalZeilen.Count -gt 0) { $journalZeilen -join "`n" } else { "(keine Notizen)" })
"@
    Write-GitLabWikiSeite -slug $slug -titel "Ticket #$($detail.id)" -inhalt $inhalt
    Start-Sleep -Milliseconds 100
}

Write-Output "Fertig. $($issuesKurz.Count) Ticket-Seiten + 1 Uebersichtsseite generiert."
