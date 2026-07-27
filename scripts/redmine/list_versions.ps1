<#
.SYNOPSIS
    Listet die Versionen (Meilensteine) des Projekts samt Ticket-Belegung
    (gesamt / offen).

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md,
    Regel G18: wiederholt gebrauchte Workflow-Schritte gehoeren als
    versioniertes Skript ins Repo, nicht als Einmal-Aufruf).

    Nuetzlich vor der Meilenstein-Zuordnung neuer Tickets (4.1): zeigt,
    welche Meilensteine existieren, wie stark sie belegt sind und welche
    bereits vollstaendig abgearbeitet sind.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.EXAMPLE
    .\list_versions.ps1
#>
param(
    [int]$projectId = 2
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
$headers = @{ "X-Redmine-API-Key" = $token }

$v = Invoke-RestMethod -Uri "$baseUrl/projects/$projectId/versions.json" -Headers $headers -SkipCertificateCheck
foreach ($ver in $v.versions) {
    $q = Invoke-RestMethod -Uri "$baseUrl/issues.json?project_id=$projectId&fixed_version_id=$($ver.id)&status_id=*&limit=100" -Headers $headers -SkipCertificateCheck
    $offen = @($q.issues | Where-Object { -not $_.status.is_closed }).Count
    $faellig = if ($ver.due_date) { $ver.due_date } else { "-" }
    Write-Output ("id={0,-3} {1,-52} Tickets: {2,3} | offen: {3,3} | Status: {4} | faellig: {5}" -f `
        $ver.id, $ver.name, $q.total_count, $offen, $ver.status, $faellig)
}
Write-Output "Versionen gesamt: $($v.total_count)"
