<#
.SYNOPSIS
    Legt eine Beziehung (Relation) zwischen zwei Redmine-Tickets an.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Fuer
    Ticket-Abhaengigkeiten innerhalb eines Epics (Gantt-sichtbar), siehe
    Memory feedback_ticket_abhaengigkeiten.

.PARAMETER id
    Redmine-Issue-ID des Ausgangstickets.

.PARAMETER toId
    Redmine-Issue-ID des Zieltickets.

.PARAMETER relationType
    Beziehungstyp (Redmine-Vokabular): "precedes", "follows", "blocks",
    "blocked", "relates", "duplicates", "duplicated". Default "precedes"
    (Ausgangsticket muss vor dem Zielticket erledigt werden).

.EXAMPLE
    .\add_relation.ps1 -id 109 -toId 110 -relationType "precedes"
#>
param(
    [Parameter(Mandatory = $true)][int]$id,
    [Parameter(Mandatory = $true)][int]$toId,
    [string]$relationType = "precedes"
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

$body = @{
    relation = @{
        issue_to_id    = $toId
        relation_type  = $relationType
    }
} | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "$baseUrl/issues/$id/relations.json" -Method Post -Headers $headers -Body $body -SkipCertificateCheck | Out-Null
Write-Output "Relation angelegt: #$id $relationType #$toId"
