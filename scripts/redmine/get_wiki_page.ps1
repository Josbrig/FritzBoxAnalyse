<#
.SYNOPSIS
    Liest eine einzelne Seite des Redmine-Wikis dieses Projekts.

.PARAMETER titel
    Seitentitel (z. B. "Wiki", "Restplanung", "Rechtetest").

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.EXAMPLE
    .\get_wiki_page.ps1 -titel "Wiki"
#>
param(
    [Parameter(Mandatory = $true)][string]$titel,
    [int]$projectId = 2
)
$token = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $token) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$baseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-redmine-instance" }
$headers = @{ "X-Redmine-API-Key" = $token }
$encodedTitel = [uri]::EscapeDataString($titel)
$resp = Invoke-RestMethod -Uri "$baseUrl/projects/$projectId/wiki/$encodedTitel.json" -Headers $headers -SkipCertificateCheck
Write-Output $resp.wiki_page.text
