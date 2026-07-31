<#
.SYNOPSIS
    Listet alle Seiten des Redmine-Wikis dieses Projekts auf.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.EXAMPLE
    .\get_wiki_index.ps1
#>
param(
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
$resp = Invoke-RestMethod -Uri "$baseUrl/projects/$projectId/wiki/index.json" -Headers $headers -SkipCertificateCheck
$resp.wiki_pages | ForEach-Object { Write-Output "$($_.title) -- zuletzt geaendert: $($_.updated_on)" }
