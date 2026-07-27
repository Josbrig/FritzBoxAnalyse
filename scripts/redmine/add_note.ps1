<#
.SYNOPSIS
    Fuegt einem Redmine-Ticket eine Notiz hinzu, OHNE den Status zu
    veraendern.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Ergaenzt start_ticket.ps1
    (setzt Status auf "In Bearbeitung" + Notiz) und close_ticket.ps1
    (setzt Status auf "Erledigt" + Notiz) um den Fall, dass ein offenes
    Ticket nachtraeglich ergaenzt werden soll (z. B. ein weiterer
    Klaerungspunkt zu einer laufenden Rueckfrage) -- der Journal-Verlauf
    zeigt so den Erkenntnisfortschritt nachvollziehbar, statt die
    urspruengliche Beschreibung nachtraeglich unsichtbar zu veraendern.

.PARAMETER id
    Redmine-Issue-ID.

.PARAMETER note
    Notiztext (wird als Ticket-Kommentar gespeichert).

.EXAMPLE
    .\add_note.ps1 -id 137 -note "Ergaenzung: ..."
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

$body = @{ issue = @{ notes = $note } } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Method Put -Headers $headers -Body $body -SkipCertificateCheck | Out-Null
$check = Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Headers $headers -SkipCertificateCheck
Write-Output "Ticket #$id -> Notiz hinzugefuegt, Status unveraendert: $($check.issue.status.name)"
