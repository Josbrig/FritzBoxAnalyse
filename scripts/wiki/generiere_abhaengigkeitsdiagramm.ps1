<#
.SYNOPSIS
    Generiert die Wiki-Seite "Abhaengigkeiten" mit Mermaid-Graphen der
    precedes/blocks-Ticket-Beziehungen, gruppiert je EPIC/Meilenstein.

.DESCRIPTION
    Teil der projektspezifischen Ausnahme aus
    Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md Abschnitt 7a und
    Docs/KONZEPT_Wiki-Autonomie-Demonstration.md Abschnitt 4 (Ticket
    #127/#128/#130):

    Mermaid `gantt` wurde verworfen (die meisten Tickets haben
    Ein-Tage-Start/Faellig-Werte, das ergaebe keine aussagekraeftigen
    Balken). Stattdessen: Mermaid `graph LR` (gerichteter Graph) je
    EPIC, der precedes/blocks-Beziehungen als Pfeile zwischen
    Ticket-Knoten abbildet -- unabhaengig von Datumswerten, zeigt die
    eigentlich interessante Information (Reihenfolge/Parallelisierbarkeit,
    siehe Hauptkonzept G7).

    Gruppierung je EPIC (Ticket ohne parent, das andere Tickets als
    Kinder hat) statt eines einzigen Mammut-Graphen ueber alle 130+
    Tickets -- sonst unuebersichtlich. Tickets ohne jede
    precedes/blocks-Beziehung und ohne EPIC-Zugehoerigkeit werden nicht
    dargestellt (ein Graph ohne Kanten ist keine Abhaengigkeitsinformation).

    Wiederholt ausfuehrbar (idempotent), analog zu generiere_wiki.ps1
    und generiere_branch_uebersicht.ps1.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad. Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\generiere_abhaengigkeitsdiagramm.ps1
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

function Get-RedmineIssueRelations {
    param([int]$id)
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/issues/$id.json?include=relations" `
        -Headers $redmineHeaders -SkipCertificateCheck).issue.relations
}

function Write-GitLabWikiSeite {
    param([string]$slug, [string]$titel, [string]$inhalt)
    # Siehe generiere_wiki.ps1: "#" muss aus dem Titel entfernt werden,
    # da GitLab bei POST den physischen Datei-Slug aus dem Titel ableitet.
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

function ConvertTo-MermaidKnotenId {
    # Mermaid-Knoten-IDs duerfen kein "#" enthalten -- "T<nr>" statt "#<nr>".
    param([int]$id)
    return "T$id"
}

function Get-MermaidLabel {
    param([string]$text)
    $kurz = if ($text.Length -gt 40) { $text.Substring(0, 40) + "..." } else { $text }
    $kurz = $kurz -replace '"', "'"
    return $kurz
}

Write-Output "Lese alle Redmine-Tickets..."
$issues = Get-AlleRedmineIssues
Write-Output "Gefunden: $($issues.Count) Tickets."

$issuesById = @{}
foreach ($i in $issues) { $issuesById[$i.id] = $i }

# EPICs = Tickets ohne eigenen parent, die von mindestens einem anderen
# Ticket als parent referenziert werden.
$parentIds = $issues | Where-Object { $_.parent } | ForEach-Object { $_.parent.id } | Select-Object -Unique
$epics = $issues | Where-Object { $_.id -in $parentIds -and -not $_.parent } | Sort-Object id

Write-Output "Gefunden: $($epics.Count) EPICs. Lese Relationen je Kind-Ticket..."

$abschnitte = @()
foreach ($epic in $epics) {
    $kinder = $issues | Where-Object { $_.parent -and $_.parent.id -eq $epic.id } | Sort-Object id
    if ($kinder.Count -eq 0) { continue }

    $kanten = @()
    $kinderIds = $kinder | ForEach-Object { $_.id }
    foreach ($kind in $kinder) {
        $relations = Get-RedmineIssueRelations -id $kind.id
        Start-Sleep -Milliseconds 100
        foreach ($rel in $relations) {
            if ($rel.relation_type -notin @("precedes", "blocks")) { continue }
            # Nur Kanten innerhalb desselben EPICs zeichnen -- Kanten zu
            # Tickets ausserhalb (z. B. EPIC-uebergreifend) wuerden den
            # Graphen dieses EPICs unnoetig aufblaehen.
            if ($rel.issue_id -eq $kind.id -and $rel.issue_to_id -in $kinderIds) {
                $von = ConvertTo-MermaidKnotenId -id $rel.issue_id
                $nach = ConvertTo-MermaidKnotenId -id $rel.issue_to_id
                $kanten += "    $von --> $nach"
            }
        }
    }

    if ($kanten.Count -eq 0) {
        Write-Output "  EPIC #$($epic.id): keine precedes/blocks-Kanten, uebersprungen."
        continue
    }
    $kanten = $kanten | Select-Object -Unique

    $knoten = @()
    foreach ($kind in $kinder) {
        $knotenId = ConvertTo-MermaidKnotenId -id $kind.id
        $label = Get-MermaidLabel -text $kind.subject
        $statusMarkierung = if ($kind.status.is_closed) { ":::erledigt" } else { "" }
        $anzeigeText = "#" + $kind.id + ": " + $label
        $knoten += "    " + $knotenId + '["' + $anzeigeText + '"]' + $statusMarkierung
    }

    $fenceOpen = '```mermaid'
    $fenceClose = '```'
    $mermaidZeilen = @($fenceOpen, "graph LR") + $knoten + $kanten + @("    classDef erledigt fill:#d4edda,stroke:#28a745", $fenceClose)
    $mermaid = $mermaidZeilen -join "`n"

    $epicLabel = Get-MermaidLabel -text $epic.subject
    $epicSlug = "Ticket-$($epic.id)"
    $epicLabelSicher = $epicLabel -replace '#(\d+)', '\#$1'
    $epicUeberschrift = "## EPIC [[" + $epicSlug + "|#" + $epic.id + "]]: " + $epicLabelSicher
    $abschnitte += "$epicUeberschrift`n`n$mermaid"
}

$inhalt = @"
# Abhaengigkeiten

Automatisch generiert aus den precedes/blocks-Beziehungen der
Redmine-Tickets dieses Projekts (``scripts/wiki/generiere_abhaengigkeitsdiagramm.ps1``,
Ticket #130). Diese Seite ist eine reine Ableitung -- Aenderungen hier
gehen beim naechsten Lauf verloren, siehe [[FritzBoxAnalyse_Home|Startseite]] fuer den Hintergrund.

**Diagrammtyp:** Mermaid ``graph`` (gerichteter Graph) statt ``gantt`` --
die meisten Tickets haben identische Start-/Faellig-Daten (Ein-Tage-Werte),
ein Gantt-Diagramm haette daher keine aussagekraeftige Dauer gezeigt. Ein
Graph bildet stattdessen die eigentlich interessante Information ab:
Reihenfolge und Parallelisierbarkeit der Arbeit (siehe Hauptkonzept G7).

Je EPIC ein eigener Graph (statt eines Gesamtgraphen ueber alle Tickets),
da ein Mammut-Graph ueber $($issues.Count) Tickets unuebersichtlich waere.
Gruen hinterlegte Knoten sind abgeschlossene Tickets. EPICs ohne
precedes/blocks-Beziehungen zwischen ihren Kind-Tickets werden nicht
dargestellt.

Gesamt: $($abschnitte.Count) EPICs mit Abhaengigkeitsgraph.

$($abschnitte -join "`n`n---`n`n")
"@
Write-GitLabWikiSeite -slug "Abhaengigkeiten" -titel "Abhaengigkeiten" -inhalt $inhalt

Write-Output "Fertig."
