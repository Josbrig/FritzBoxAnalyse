<#
.SYNOPSIS
    Listet alle offenen Redmine-Tickets des Projekts (ID, Tracker,
    Betreff, Status).

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md). Nuetzlich, um vor dem
    naechsten Arbeitsschritt zu pruefen, welche Tickets noch offen sind
    und in welcher Reihenfolge sie sinnvoll abgearbeitet werden koennen.

.EXAMPLE
    .\list_open_tickets.ps1
#>
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$baseUrl = "https://gitserver.example.invalid:3443"
$headers = @{ "X-Redmine-API-Key" = $token }

$r = Invoke-RestMethod -Uri "$baseUrl/issues.json?status_id=open&limit=100&sort=id" -Headers $headers -SkipCertificateCheck
foreach ($i in $r.issues) {
    Write-Output "#$($i.id) [$($i.tracker.name)] $($i.subject) -- Status: $($i.status.name)"
}
Write-Output "Gesamt offen: $($r.total_count)"
