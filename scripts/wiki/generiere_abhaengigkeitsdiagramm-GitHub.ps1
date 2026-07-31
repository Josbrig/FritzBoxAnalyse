<#
.SYNOPSIS
    Generiert die GitHub-Wiki-Seite "Abhaengigkeiten" mit Mermaid-Graphen
    der precedes/blocks-Ticket-Beziehungen, gruppiert je EPIC/Meilenstein.

.DESCRIPTION
    GitHub-Pendant zu generiere_abhaengigkeitsdiagramm.ps1 (Ticket #171,
    EPIC #127) -- siehe dort fuer Hintergrund/Begruendung von Diagrammtyp
    und Gruppierung, die hier unveraendert uebernommen werden. Mermaid
    ``graph``-Codebloecke sind auf GitHub und GitLab identisch (real
    geprueft, siehe Docs/Bericht_2026-07-28_GitHub-Bestandsaufnahme.md
    Abschnitt 2) -- keine Diagrammtyp-Aenderung noetig.

    Unterschiede zur GitLab-Fassung:
    - Wiki-Schreibmechanik: Git-Push auf das .wiki.git-Repo statt REST-API.
    - [[Seite|Text]]-Wikilinks -> normale Markdown-Links [Text](Seite).
    - Ticket-Titel (Mermaid-Knoten-Label) werden vor der Verwendung durch
      dieselbe Anonymisierungsfunktion wie in generiere_wiki-GitHub.ps1
      geschickt -- Redmine selbst wurde nie durch den git-filter-repo-Lauf
      bereinigt, Ticket-Titel koennen daher interne Namen im Klartext
      enthalten (siehe dort fuer den vollen Befund).

    Wiederholt ausfuehrbar (idempotent).

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\generiere_abhaengigkeitsdiagramm-GitHub.ps1
#>
param(
    [int]$projectId = 2,
    [string]$githubOwner = "Josbrig",
    [string]$githubRepo = "FritzBoxAnalyse"
)

$ErrorActionPreference = "Stop"

$redmineToken = [System.Environment]::GetEnvironmentVariable("REDMINE_TOKEN", "User")
if (-not $redmineToken) {
    Write-Error "REDMINE_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}
$githubToken = [System.Environment]::GetEnvironmentVariable("GITHUB_TOKEN", "User")
if (-not $githubToken) {
    Write-Error "GITHUB_TOKEN (User-Umgebungsvariable) ist nicht gesetzt."
    exit 1
}

$redmineBaseUrl = [System.Environment]::GetEnvironmentVariable("REDMINE_BASE_URL", "User")
if (-not $redmineBaseUrl) { $redmineBaseUrl = "https://your-redmine-instance" }
$redmineHeaders = @{ "X-Redmine-API-Key" = $redmineToken }

function Get-AlleRedmineIssues {
    $alle = @()
    $offset = 0
    $limit = 100
    do {
        $seite = Invoke-RestMethod -Uri "$redmineBaseUrl/issues.json?project_id=$projectId&status_id=*&limit=$limit&offset=$offset&sort=id" `
            -Headers $redmineHeaders -SkipCertificateCheck
        $alle += $seite.issues
        $offset += $limit
    } while ($offset -lt $seite.total_count)
    return $alle
}

function Get-RedmineIssueRelations {
    param([int]$id)
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/issues/$id.json?include=relations" `
        -Headers $redmineHeaders -SkipCertificateCheck).issue.relations
}

function ConvertTo-MermaidKnotenId {
    param([int]$id)
    return "T$id"
}

function ConvertTo-Anonymisiert {
    <# Siehe generiere_wiki-GitHub.ps1 fuer den vollen Befund/Kontext,
       inkl. der Branch-URL-Umschreibung auf echte GitHub-Links. #>
    param([string]$text)
    if (-not $text) { return $text }
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/tree/([a-zA-Z0-9/_.-]+?)([.,;\s]|$)', "https://github.com/Josbrig/FritzBoxAnalyse/tree/`$1`$2")
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/merge_requests/(\d+)', ([char]96 + 'interner MR !$1 (kein GitHub-Aequivalent)' + [char]96))
    $text = [regex]::Replace($text, '(https://raspiforge[a-zA-Z0-9/_.:-]*)', ([char]96 + '$1' + [char]96))
    $muster = @(
        'SimbrigEuApiKey', 'simbrig-dokuwiki', 'claude:skills:simbrig:',
        'simbrig\.eu', 'simbrig.eu', 'JOS_ADMIN_TOKEN',
        'mirrors/fritzboxanalyse_github', 'fritzboxanalyse_github',
        'kai@raspiforge', 'kai@', 'agent@raspiforge', 'jos-agent',
        'jos (Agent)', 'jos', '.config/simbrig/', 'simbr',
        '192.168.178.120', 'MEGAGAMER', 'DAN-O-MAT', 'RASPIFORGE_TOKEN',
        'https://raspiforge:3443', 'https://raspiforge', 'raspiforge:3443',
        'RASPIFORGE', 'RaspiForge', 'Raspiforge', 'raspiforge'
    )
    $ersatz = @(
        'WikiApiKey', 'agent-dokuwiki', 'claude:skills:agent:',
        'wiki.example.invalid', 'wiki.example.invalid', 'NUTZER_ADMIN_TOKEN',
        'mirrors/interner-mirror', 'interner-mirror',
        'agent@gitserver.example.invalid', 'agent@',
        'agent@gitserver.example.invalid', 'nutzer-agent',
        'Nutzer (Agent)', 'nutzer', '.config/wiki-example-invalid/', 'nutzer',
        '10.0.0.1', 'ENTWICKLUNGSRECHNER', 'ZUSATZSYSTEM', 'GITLAB_ADMIN_TOKEN',
        'https://gitserver.example.invalid:3443', 'https://gitserver.example.invalid',
        'gitserver.example.invalid:3443', 'GITSERVER', 'GitServer', 'Gitserver', 'gitserver'
    )
    for ($i = 0; $i -lt $muster.Count; $i++) {
        $text = $text.Replace($muster[$i], $ersatz[$i])
    }
    return $text
}

function Get-MermaidLabel {
    param([string]$text)
    $text = ConvertTo-Anonymisiert -text $text
    $kurz = if ($text.Length -gt 40) { $text.Substring(0, 40) + "..." } else { $text }
    $kurz = $kurz -replace '"', "'"
    return $kurz
}

# Reine Meta-Tickets ueber die Veroeffentlichungsvorbereitung/Anonymisierung
# selbst -- siehe generiere_wiki-GitHub.ps1 fuer den vollen Befund/die
# Begruendung. Werden hier ebenfalls ausgeschlossen: Mermaid-Knoten sind
# zwar nicht anklickbar, zeigen aber Ticket-Nummer+Titel als Text an --
# das widerspraeche sonst dem Ausschluss trotz fehlendem Link.
$script:ausgeschlosseneMetaTickets = @(134, 135, 136, 137, 138, 142, 165, 168, 169, 170, 172, 219, 220, 221, 222, 223)

Write-Output "Lese alle Redmine-Tickets..."
$issuesAlle = Get-AlleRedmineIssues
$issues = $issuesAlle | Where-Object { $_.id -notin $script:ausgeschlosseneMetaTickets }
Write-Output "Gefunden: $($issuesAlle.Count) Tickets, davon $($script:ausgeschlosseneMetaTickets.Count) Meta-Tickets ausgeschlossen. Verbleibend: $($issues.Count)."

$issuesById = @{}
foreach ($i in $issues) { $issuesById[$i.id] = $i }

$parentIds = $issues | Where-Object { $_.parent } | ForEach-Object { $_.parent.id } | Select-Object -Unique
$epics = $issues | Where-Object { $_.id -in $parentIds -and -not $_.parent } | Sort-Object id

Write-Output "Gefunden: $($epics.Count) EPICs. Lese Relationen je Kind-Ticket..."

$abschnitte = @()
foreach ($epic in $epics) {
    $kinder = $issues | Where-Object { $_.parent -and $_.parent.id -eq $epic.id } | Sort-Object id
    if ($kinder.Count -eq 0) { continue }

    $kanten = @()
    $kinderIds = $kinder | ForEach-Object { $_.id }
    foreach ($kind in $kinder) {
        $relations = Get-RedmineIssueRelations -id $kind.id
        Start-Sleep -Milliseconds 100
        foreach ($rel in $relations) {
            if ($rel.relation_type -notin @("precedes", "blocks")) { continue }
            if ($rel.issue_id -eq $kind.id -and $rel.issue_to_id -in $kinderIds) {
                $von = ConvertTo-MermaidKnotenId -id $rel.issue_id
                $nach = ConvertTo-MermaidKnotenId -id $rel.issue_to_id
                $kanten += "    $von --> $nach"
            }
        }
    }

    if ($kanten.Count -eq 0) {
        Write-Output "  EPIC #$($epic.id): keine precedes/blocks-Kanten, uebersprungen."
        continue
    }
    $kanten = $kanten | Select-Object -Unique

    $knoten = @()
    foreach ($kind in $kinder) {
        $knotenId = ConvertTo-MermaidKnotenId -id $kind.id
        $label = Get-MermaidLabel -text $kind.subject
        $statusMarkierung = if ($kind.status.is_closed) { ":::erledigt" } else { "" }
        $anzeigeText = "#" + $kind.id + ": " + $label
        $knoten += "    " + $knotenId + '["' + $anzeigeText + '"]' + $statusMarkierung
    }

    $fenceOpen = '```mermaid'
    $fenceClose = '```'
    $mermaidZeilen = @($fenceOpen, "graph LR") + $knoten + $kanten + @("    classDef erledigt fill:#d4edda,stroke:#28a745", $fenceClose)
    $mermaid = $mermaidZeilen -join "`n"

    $epicLabel = Get-MermaidLabel -text $epic.subject
    $epicSeitenname = "Ticket-$($epic.id)"
    $epicLabelSicher = $epicLabel -replace '#(\d+)', '\#$1'
    $epicUeberschrift = "## EPIC [#" + $epic.id + "](" + $epicSeitenname + "): " + $epicLabelSicher
    $abschnitte += "$epicUeberschrift`n`n$mermaid"
}

$inhalt = @"
# Abhaengigkeiten

Automatisch generiert aus den precedes/blocks-Beziehungen der
historischen Redmine-Tickets dieses Projekts
(``scripts/wiki/generiere_abhaengigkeitsdiagramm-GitHub.ps1``, Ticket #171).
Diese Seite ist eine reine Ableitung -- Aenderungen hier gehen beim
naechsten Lauf verloren, siehe [Startseite](Home) fuer den Hintergrund.

**Diagrammtyp:** Mermaid ``graph`` (gerichteter Graph) statt ``gantt`` --
die meisten Tickets haben identische Start-/Faellig-Daten (Ein-Tage-Werte),
ein Gantt-Diagramm haette daher keine aussagekraeftige Dauer gezeigt. Ein
Graph bildet stattdessen die eigentlich interessante Information ab:
Reihenfolge und Parallelisierbarkeit der Arbeit.

Je EPIC ein eigener Graph (statt eines Gesamtgraphen ueber alle Tickets),
da ein Mammut-Graph ueber $($issues.Count) Tickets unuebersichtlich waere.
Gruen hinterlegte Knoten sind abgeschlossene Tickets. EPICs ohne
precedes/blocks-Beziehungen zwischen ihren Kind-Tickets werden nicht
dargestellt.

Gesamt: $($abschnitte.Count) EPICs mit Abhaengigkeitsgraph.

$($abschnitte -join "`n`n---`n`n")
"@

$githubWikiCloneUrl = "https://x-access-token:$githubToken@github.com/$githubOwner/$githubRepo.wiki.git"
$tempVerzeichnis = Join-Path ([System.IO.Path]::GetTempPath()) "github-wiki-sync-$([System.Guid]::NewGuid().ToString('N'))"
try {
    git clone $githubWikiCloneUrl $tempVerzeichnis 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone des Wiki-Repos fehlgeschlagen." }
    Push-Location $tempVerzeichnis
    git config user.name "FritzBoxAnalyse-Agent"
    git config user.email "noreply@users.noreply.github.com"
    Set-Content -Path "Abhaengigkeiten.md" -Value $inhalt -NoNewline
    git add "Abhaengigkeiten.md"
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Abhaengigkeiten.md unveraendert -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Abhaengigkeitsdiagramm" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen." }
        Write-Output "Aktualisiert: Abhaengigkeiten"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) { Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue }
}

Write-Output "Fertig."
