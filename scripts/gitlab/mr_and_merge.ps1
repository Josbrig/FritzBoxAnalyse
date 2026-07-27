<#
.SYNOPSIS
    Erstellt eine GitLab-Merge-Request fuer einen Feature-Branch und
    merged sie (mit Retry, da GitLab die Mergefaehigkeit asynchron
    berechnet).

.DESCRIPTION
    Teil des Redmine/GitLab-Agentenworkflows fuer dieses Projekt
    (CLAUDE.md, projekt_redmine_gitlab_setup.md, G3: ausnahmslos ueber
    Branch+MR, nie direkter Push auf main). Die Projekt-ID wird dynamisch
    per Projektpfad aufgeloest (nicht hartkodiert) -- robuster gegen
    einen spaeteren Projekt-Umzug/-Umbenennung auf gitserver.

    Merge-Versuche: GitLab berechnet "mergeable" asynchron nach dem
    Erstellen der MR; ein sofortiger Merge-Versuch kann daher kurzzeitig
    mit "Branch cannot be merged" fehlschlagen, obwohl kein echter
    Konflikt vorliegt. Bis zu 6 Versuche im 3s-Abstand sind in der Praxis
    ausreichend (siehe Nutzung in Tickets #37-#84 dieses Projekts).

.PARAMETER branch
    Name des Source-Branches (muss bereits gepusht sein).

.PARAMETER title
    MR-Titel.

.PARAMETER desc
    MR-Beschreibung.

.PARAMETER ticketId
    Zugehoerige Redmine-Ticket-ID (nur zur Dokumentation/Nachvollziehbarkeit
    im Aufruf, wird nicht an GitLab uebermittelt -- die Verknuepfung
    Ticket<->MR geschieht ueber die Redmine-Notiz von start_ticket.ps1/
    close_ticket.ps1).

.PARAMETER projectPath
    GitLab-Projektpfad (Namespace/Projekt). Default: "tools/fritzboxanalyse"
    (aus der lokalen "origin"-Remote-URL dieses Projekts).

.EXAMPLE
    .\mr_and_merge.ps1 -branch "feature/84-ipv6-ipv4-vergleich" `
        -title "IPv6-vs-IPv4-Reachability-Vergleich (Ticket #84)" `
        -desc "..." -ticketId 84
#>
param(
    [Parameter(Mandatory = $true)][string]$branch,
    [Parameter(Mandatory = $true)][string]$title,
    [Parameter(Mandatory = $true)][string]$desc,
    [Parameter(Mandatory = $true)][int]$ticketId,
    [string]$projectPath = "tools/fritzboxanalyse"
)
$token = [System.Environment]::GetEnvironmentVariable("GITLAB_TOKEN", "User")
if (-not $token) {
    Write-Error "GITLAB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$headers = @{ "PRIVATE-TOKEN" = $token; "Content-Type" = "application/json" }
# Platzhalter-Default -- fuer die eigene GitLab-Instanz per User-Umgebungs-
# variable GITLAB_BASE_URL ueberschreiben (analog zu GITLAB_TOKEN).
$baseUrl = [System.Environment]::GetEnvironmentVariable("GITLAB_BASE_URL", "User")
if (-not $baseUrl) { $baseUrl = "https://your-gitlab-instance/api/v4" }

$encodedPath = [uri]::EscapeDataString($projectPath)
$project = Invoke-RestMethod -Uri "$baseUrl/projects/$encodedPath" -Headers $headers
$projId = $project.id

$body = @{
    source_branch        = $branch
    target_branch        = "main"
    title                = $title
    description           = $desc
    remove_source_branch = $false
} | ConvertTo-Json
$mr = Invoke-RestMethod -Uri "$baseUrl/projects/$projId/merge_requests" -Method Post -Headers $headers -Body $body
Write-Output "MR erstellt: !$($mr.iid) (Ticket #$ticketId)"
$iid = $mr.iid

$gemergt = $false
for ($i = 1; $i -le 6; $i++) {
    Start-Sleep -Seconds 3
    try {
        $res = Invoke-RestMethod -Uri "$baseUrl/projects/$projId/merge_requests/$iid/merge" -Method Put -Headers $headers -Body (@{ should_remove_source_branch = $false } | ConvertTo-Json)
        Write-Output ("Merged: state={0} sha={1}" -f $res.state, $res.merge_commit_sha)
        $gemergt = $true
        break
    } catch {
        Write-Output ("Versuch {0} fehlgeschlagen: {1}" -f $i, $_.ErrorDetails.Message)
    }
}
if (-not $gemergt) { Write-Error "MERGE FEHLGESCHLAGEN nach allen Versuchen -- manuell pruefen!"; exit 1 }
Write-Output "MR_IID=$iid"
