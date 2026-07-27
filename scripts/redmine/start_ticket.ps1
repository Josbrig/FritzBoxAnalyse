<#
.SYNOPSIS
    Markiert ein Redmine-Ticket als "In Bearbeitung" (status_id=2) und
    hinterlaesst eine Notiz mit dem zugehoerigen Git-Branch.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Wird zu BEGINN der
    Arbeit an einem Ticket aufgerufen -- direkt nach dem Anlegen des
    Feature-Branches, VOR der eigentlichen Implementierung -- damit der
    Redmine-Status jederzeit den tatsaechlichen Fortschritt widerspiegelt
    (nicht erst kurz vor dem Commit).

.PARAMETER id
    Redmine-Issue-ID.

.PARAMETER branch
    Name des zugehoerigen Git-Feature-Branches (nur zur Dokumentation in
    der Ticket-Notiz, loest keine Git-Operation aus).

.EXAMPLE
    .\start_ticket.ps1 -id 84 -branch "feature/84-ipv6-ipv4-vergleich"
#>
param(
    [Parameter(Mandatory = $true)][int]$id,
    [Parameter(Mandatory = $true)][string]$branch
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

$body = @{ issue = @{ status_id = 2; notes = "Branch: $branch" } } | ConvertTo-Json
Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Method Put -Headers $headers -Body $body -SkipCertificateCheck | Out-Null
$check = Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Headers $headers -SkipCertificateCheck
Write-Output "Ticket #$id -> Status: $($check.issue.status.name)"
