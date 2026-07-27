<#
.SYNOPSIS
    Liest ein Redmine-Ticket (vollstaendige Details als JSON) aus.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Nutzt ausschliesslich
    den REDMINE_TOKEN aus der User-Umgebungsvariable -- niemals einen
    Tokenwert im Skripttext oder in Aufrufparametern.

.PARAMETER id
    Redmine-Issue-ID.

.EXAMPLE
    .\get_ticket.ps1 -id 84
#>
param(
    [Parameter(Mandatory = $true)][int]$id
)
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$headers = @{ "X-Redmine-API-Key" = $token }
# Platzhalter-Default -- fuer die eigene Redmine-Instanz per User-Umgebungs-
# variable REDMINE_BASE_URL ueberschreiben (analog zu REDMINE_TOKEN).
$baseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-redmine-instance" }
$resp = Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Headers $headers -SkipCertificateCheck
$resp.issue | ConvertTo-Json -Depth 5
