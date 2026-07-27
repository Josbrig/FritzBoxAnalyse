<#
.SYNOPSIS
    Listet ALLE Redmine-Tickets des Projekts (offen und geschlossen).

.DESCRIPTION
    Ergaenzung zu list_open_tickets.ps1 fuer Projektanalysen, die den
    vollstaendigen Ticketbestand brauchen (nicht nur den aktuell offenen).

    HINWEIS FUER EINEN NEUEN CLONE DIESES REPOS: Dieses Skript dokumentiert
    den Redmine-Workflow, mit dem dieses Projekt entwickelt wurde -- es ist
    ohne eigene Redmine-Instanz nicht lauffaehig. Die damit erzeugte/
    dokumentierte Information ist stattdessen im (GitHub-)Wiki dieses
    Projekts nachlesbar, siehe scripts/README.md.

.EXAMPLE
    .\list_all_tickets.ps1
#>
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
# Platzhalter-Default -- fuer die eigene Redmine-Instanz per User-Umgebungs-
# variable REDMINE_BASE_URL ueberschreiben (analog zu REDMINE_TOKEN).
$baseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-redmine-instance" }
$headers = @{ "X-Redmine-API-Key" = $token }

$r = Invoke-RestMethod -Uri "$baseUrl/issues.json?project_id=2&status_id=*&limit=100&sort=id" -Headers $headers -SkipCertificateCheck
foreach ($i in $r.issues) {
    Write-Output "#$($i.id) [$($i.tracker.name)] [$($i.status.name)] $($i.subject)"
}
Write-Output "Gesamt: $($r.total_count)"
