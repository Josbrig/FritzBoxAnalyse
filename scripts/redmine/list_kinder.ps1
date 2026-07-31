<#
.SYNOPSIS
    Listet alle Kind-Tickets eines Redmine-Elterntickets (EPIC) auf.

.PARAMETER parentId
    Redmine-Issue-ID des Elterntickets.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.EXAMPLE
    .\list_kinder.ps1 -parentId 127
#>
param(
    [Parameter(Mandatory = $true)][int]$parentId,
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
$resp = Invoke-RestMethod -Uri "$baseUrl/issues.json?project_id=$projectId&parent_id=$parentId&status_id=*&limit=100" -Headers $headers -SkipCertificateCheck
$resp.issues | Sort-Object id | ForEach-Object { Write-Output "#$($_.id) [$($_.status.name)] $($_.subject)" }
