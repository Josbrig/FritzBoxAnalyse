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

.PARAMETER mitBeziehungen
    Optional. Fragt zusaetzlich die Redmine-Beziehungen (precedes/blocks/
    relates/...) des Tickets ab (include=relations) und gibt sie im
    Anschluss an das JSON als Klartextliste aus. Ohne diesen Schalter
    verhaelt sich das Skript wie bisher (kein include=relations).

.EXAMPLE
    .\get_ticket.ps1 -id 84

.EXAMPLE
    .\get_ticket.ps1 -id 150 -mitBeziehungen
#>
param(
    [Parameter(Mandatory = $true)][int]$id,
    [switch]$mitBeziehungen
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
$uri = "$baseUrl/issues/$id.json"
if ($mitBeziehungen) { $uri += "?include=relations" }
$resp = Invoke-RestMethod -Uri $uri -Headers $headers -SkipCertificateCheck
$resp.issue | ConvertTo-Json -Depth 5

if ($mitBeziehungen) {
    Write-Output ""
    Write-Output "Beziehungen:"
    if ($resp.issue.relations) {
        foreach ($rel in $resp.issue.relations) {
            $zielId = if ($rel.issue_to_id -eq $id) { $rel.issue_id } else { $rel.issue_to_id }
            Write-Output "  $($rel.relation_type) -> #$zielId"
        }
    } else {
        Write-Output "  (keine)"
    }
}
