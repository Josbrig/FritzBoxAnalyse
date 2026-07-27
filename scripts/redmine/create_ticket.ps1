<#
.SYNOPSIS
    Legt ein neues Redmine-Ticket im Projekt an.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Wird u. a. fuer
    Rueckfrage-Tickets genutzt, wenn eine Ticket-Umsetzungsvorgabe sich
    live als fachlich falsch/nicht umsetzbar herausstellt (siehe z. B.
    Ticket #92 als Muster fuer den "[RUECKFRAGE]"-Titel-Praefix und die
    Beschreibungsstruktur).

.PARAMETER subject
    Ticket-Titel.

.PARAMETER description
    Ticket-Beschreibung (Markdown/Textile je nach Redmine-Konfiguration).

.PARAMETER trackerId
    Tracker-ID (1=Fehler, 2=Feature, 3=Unterstuetzung -- siehe
    check_trackers-Aufruf in fruehreren Sessions bzw. Redmine-Adminbereich
    fuer die aktuelle Zuordnung in diesem Projekt).

.PARAMETER fixedVersionId
    Milestone-ID (optional, z. B. 9 fuer "M8: Diagnose-Ausbau Stufe C").

.PARAMETER priorityId
    Prioritaets-ID (optional, Default 2 = Normal).

.PARAMETER parentId
    Redmine-Issue-ID des uebergeordneten Epics/Sammeltickets (optional,
    siehe Epic-Muster in projekt_redmine_gitlab_setup.md / Epic #40, #96).

.EXAMPLE
    .\create_ticket.ps1 -subject "[RUECKFRAGE] ..." -description "..." `
        -trackerId 3 -fixedVersionId 9

.EXAMPLE
    .\create_ticket.ps1 -subject "..." -description "..." `
        -trackerId 2 -parentId 108
#>
param(
    [Parameter(Mandatory = $true)][string]$subject,
    [Parameter(Mandatory = $true)][string]$description,
    [Parameter(Mandatory = $true)][int]$trackerId,
    [int]$fixedVersionId,
    [int]$priorityId = 2,
    [int]$parentId
)
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
# Platzhalter-Default -- fuer die eigene Redmine-Instanz per User-Umgebungs-
# variable REDMINE_BASE_URL ueberschreiben (analog zu REDMINE_TOKEN).
$baseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-redmine-instance" }
$headers = @{ "X-Redmine-API-Key" = $token; "Content-Type" = "application/json" }

$issue = @{
    project_id  = 2
    subject     = $subject
    description = $description
    tracker_id  = $trackerId
    priority_id = $priorityId
}
if ($fixedVersionId) { $issue["fixed_version_id"] = $fixedVersionId }
if ($parentId) { $issue["parent_issue_id"] = $parentId }

$body = @{ issue = $issue } | ConvertTo-Json -Depth 5
$resp = Invoke-RestMethod -Uri "$baseUrl/issues.json" -Method Post -Headers $headers -Body $body -SkipCertificateCheck
Write-Output "Ticket #$($resp.issue.id) erstellt: $($resp.issue.subject)"
