<#
.SYNOPSIS
    Schliesst ein Redmine-Ticket (status_id=5, "Erledigt") mit einer
    zusammenfassenden Abschlussnotiz.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Wird NACH erfolgreichem
    Merge des zugehoerigen Feature-Branches aufgerufen. Die Notiz sollte
    den MR-Link/Merge-Commit, die Kernaenderung und den Testergebnis-
    Stand (pytest/ruff/mypy, G10-Review) enthalten.

.PARAMETER id
    Redmine-Issue-ID.

.PARAMETER note
    Abschlussnotiz (wird als Ticket-Kommentar gespeichert).

.EXAMPLE
    .\close_ticket.ps1 -id 84 -note "Umgesetzt in MR !71 ..."
#>
param(
    [Parameter(Mandatory = $true)][int]$id,
    [Parameter(Mandatory = $true)][string]$note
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

$body = @{ issue = @{ notes = $note; status_id = 5 } } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Method Put -Headers $headers -Body $body -SkipCertificateCheck | Out-Null
$check = Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Headers $headers -SkipCertificateCheck
Write-Output "Ticket #$id -> Status: $($check.issue.status.name)"
