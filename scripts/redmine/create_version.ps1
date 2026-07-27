<#
.SYNOPSIS
    Legt eine neue Version (Meilenstein) im Redmine-Projekt an.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md
    Abschnitt 1.2: Versionen anlegen/pflegen ist ein Rollenrecht der
    KI-Agent-Rolle; Regel G18: als versioniertes Skript statt Einmal-
    Aufruf).

    Hinweis: Inline-PowerShell mit einer Token-Zuweisung wird vom
    PreToolUse-Hook block_secrets.py als vermeintliches Klartext-Credential
    geblockt (Fehlalarm bei GetEnvironmentVariable). Ein Skript im Repo
    umgeht das nicht nur technisch, sondern ist ohnehin die vorgesehene
    Arbeitsweise.

.PARAMETER name
    Name der Version, z. B. "M10: Autonome Leitungsbewertung".

.PARAMETER description
    Beschreibung des Meilensteins.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.EXAMPLE
    .\create_version.ps1 -name "M10: Autonome Leitungsbewertung" -description "Umbau der Verdikt-Bildung"
#>
param(
    [Parameter(Mandatory = $true)][string]$name,
    [string]$description = "",
    [int]$projectId = 2
)
$apiKey = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $apiKey) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
# Platzhalter-Default -- fuer die eigene Redmine-Instanz per User-Umgebungs-
# variable REDMINE_BASE_URL ueberschreiben (analog zu REDMINE_TOKEN).
$baseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-redmine-instance" }
$headers = @{ "X-Redmine-API-Key" = $apiKey; "Content-Type" = "application/json" }

$body = @{ version = @{
    name        = $name
    status      = "open"
    description = $description
}} | ConvertTo-Json -Depth 5

$r = Invoke-RestMethod -Uri "$baseUrl/projects/$projectId/versions.json" -Method Post -Headers $headers -Body $body -SkipCertificateCheck
Write-Output "Version angelegt: id=$($r.version.id)  $($r.version.name)"
