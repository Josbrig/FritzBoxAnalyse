<#
.SYNOPSIS
    Listet ALLE Redmine-Tickets des Projekts (offen und geschlossen).

.DESCRIPTION
    Ergaenzung zu list_open_tickets.ps1 fuer Projektanalysen, die den
    vollstaendigen Ticketbestand brauchen (nicht nur den aktuell offenen).

.EXAMPLE
    .\list_all_tickets.ps1
#>
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$baseUrl = "https://gitserver.example.invalid:3443"
$headers = @{ "X-Redmine-API-Key" = $token }

$r = Invoke-RestMethod -Uri "$baseUrl/issues.json?project_id=2&status_id=*&limit=100&sort=id" -Headers $headers -SkipCertificateCheck
foreach ($i in $r.issues) {
    Write-Output "#$($i.id) [$($i.tracker.name)] [$($i.status.name)] $($i.subject)"
}
Write-Output "Gesamt: $($r.total_count)"
