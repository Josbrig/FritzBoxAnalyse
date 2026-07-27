<#
.SYNOPSIS
    Schreibt den Inhalt von FritzBoxAnalyse_Home_Inhalt.md in die
    GitLab-Wiki-Startseite "FritzBoxAnalyse_Home".

.DESCRIPTION
    Teil von Ticket #133 (EPIC #127). Anders als die uebrigen
    scripts/wiki/*.ps1-Skripte KEIN wiederholt automatisch laufendes
    Generatorskript -- die Startseite ist bewusst redaktionell gepflegt
    (siehe Docs/KONZEPT_Wiki-Autonomie-Demonstration.md Abschnitt 1).
    Dieses Skript ist ein einmaliges Publish-Werkzeug: es liest die
    versionierte Markdown-Quelle und schreibt sie unveraendert ins Wiki,
    damit die Startseite denselben Review-/Traceability-Weg (Commit -> MR)
    durchlaeuft wie jede andere Aenderung in diesem Projekt.

.PARAMETER gitlabProjectPath
    GitLab-Projektpfad. Default: "tools/fritzboxanalyse".

.EXAMPLE
    .\aktualisiere_home.ps1
#>
param(
    [string]$gitlabProjectPath = "tools/fritzboxanalyse"
)

$gitlabToken = [System.Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "User")
if (-not $gitlabToken) {
    Write-Error "GITLAB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}

$gitlabBaseUrl = "https://gitserver.example.invalid/api/v4"
$gitlabHeaders = @{ "PRIVATE-TOKEN" = $gitlabToken; "Content-Type" = "application/json" }

$encodedGitlabPath = [uri]::EscapeDataString($gitlabProjectPath)
$gitlabProjectId = (Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$encodedGitlabPath" -Headers $gitlabHeaders).id

$quelldatei = Join-Path $PSScriptRoot "FritzBoxAnalyse_Home_Inhalt.md"
$inhalt = Get-Content -Path $quelldatei -Raw

$body = @{ title = "FritzBoxAnalyse_Home"; content = $inhalt; format = "markdown" } | ConvertTo-Json -Depth 5
Invoke-RestMethod -Uri "$gitlabBaseUrl/projects/$gitlabProjectId/wikis/FritzBoxAnalyse_Home" -Method Put -Headers $gitlabHeaders -Body $body | Out-Null
Write-Output "Aktualisiert: FritzBoxAnalyse_Home"
