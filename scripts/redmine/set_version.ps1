<#
.SYNOPSIS
    Ordnet ein oder mehrere Tickets einer Version (Meilenstein) zu und
    verifiziert das Ergebnis per GET.

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md
    Abschnitt 4.1: Version/Meilenstein gehoert zu den Pflichtangaben eines
    Tickets; Regel G18: als versioniertes Skript statt Einmal-Aufruf).

    WICHTIG -- Verifikationspflicht: Redmine verwirft unzulaessige
    Feldaenderungen still mit HTTP 204 ohne Fehlermeldung (dokumentierter
    Vorfall, siehe Konzept Abschnitt 0a, erste Retrospektive). Dieses
    Skript prueft deshalb nach jedem PUT per GET nach, ob die Zuordnung
    tatsaechlich gesetzt wurde, und meldet Abweichungen als Fehler.

.PARAMETER ids
    Eine oder mehrere Redmine-Issue-IDs. Akzeptiert sowohl ein echtes
    PowerShell-Array (-ids 96,97) als auch eine kommaseparierte
    Zeichenkette (-ids "96,97") -- letzteres ist noetig, weil beim Aufruf
    ueber `pwsh -File` alle Argumente als Strings ankommen und ein
    typisiertes [int[]] dort nicht greift.

.PARAMETER versionId
    ID der Ziel-Version (Meilenstein). Ermittelbar via list_versions.ps1.

.EXAMPLE
    .\set_version.ps1 -ids 96,97,98,99,100 -versionId 11

.EXAMPLE
    pwsh -File .\set_version.ps1 -ids "96,97,98,99,100" -versionId 11
#>
param(
    [Parameter(Mandatory = $true)][string[]]$ids,
    [Parameter(Mandatory = $true)][int]$versionId
)
# Sowohl -ids 96,97 als auch -ids "96,97" unterstuetzen (siehe .PARAMETER).
$idListe = @(
    $ids | ForEach-Object { $_ -split "," } |
        Where-Object { $_ -ne "" } | ForEach-Object { [int]$_.Trim() }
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

$fehler = 0
foreach ($id in $idListe) {
    $body = @{ issue = @{ fixed_version_id = $versionId } } | ConvertTo-Json
    try {
        Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Method Put -Headers $headers -Body $body -SkipCertificateCheck | Out-Null
    } catch {
        Write-Output "#$id  FEHLER beim PUT: $($_.Exception.Message)"
        $fehler++
        continue
    }
    # Pflicht-Nachpruefung: Redmine verwirft Unerlaubtes still (204).
    $c = Invoke-RestMethod -Uri "$baseUrl/issues/$id.json" -Headers $headers -SkipCertificateCheck
    if ($c.issue.fixed_version.id -eq $versionId) {
        Write-Output "#$id  OK -> $($c.issue.fixed_version.name)"
    } else {
        $ist = if ($c.issue.fixed_version) { $c.issue.fixed_version.name } else { "(keine)" }
        Write-Output "#$id  NICHT GESETZT (still verworfen) -- ist: $ist"
        $fehler++
    }
}
if ($fehler -gt 0) {
    Write-Error "$fehler von $($idListe.Count) Zuordnungen fehlgeschlagen -- manuell pruefen!"
    exit 1
}
Write-Output "Alle $($idListe.Count) Tickets der Version $versionId zugeordnet."
