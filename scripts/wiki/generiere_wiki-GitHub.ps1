<#
.SYNOPSIS
    Generiert die GitHub-Wiki-Seiten "Tickets-Uebersicht" und "Ticket-<nr>"
    aus dem historischen Redmine-Ticketbestand.

.DESCRIPTION
    GitHub-Pendant zu generiere_wiki.ps1 (Ticket #171, EPIC #127) -- siehe
    dort fuer Hintergrund. Die Datenquelle bleibt Redmine (das private
    Ticket-System der urspruenglichen Entwicklung, siehe
    Docs/UEBERGABE_Interne-zu-GitHub.md) -- diese Seiten sind eine reine,
    einmalig gepflegte historische Nachbildung, KEIN aktiver Ticket-Import
    (Entscheidung Ticket #142, Option A, bestaetigt).

    Unterschiede zur GitLab-Fassung:
    - Wiki-Schreibmechanik: Git-Push auf das .wiki.git-Repo statt REST-API.
      Anders als beim GitLab-Skript (ein API-Aufruf pro Seite) werden hier
      ALLE Seiten in einem einzigen Clone/Commit/Push-Zyklus geschrieben --
      222 Einzelpushes waeren unnoetig langsam und wuerden 222 Commits im
      Wiki-Repo erzeugen, ein Sammel-Commit ist fuer generierte,
      automatisch ersetzbare Seiten sachgerecht (anders als bei
      Programmcode, wo atomare Commits gelten -- diese Ausnahme ist in G-
      Regelwerk-Sinne begruendet: es ist kein Feature-Fortschritt, sondern
      ein einmaliger Sync-Vorgang).
    - [[Seite|Text]]-Wikilinks -> normale Markdown-Links [Text](Seite).
    - Keine "#<nr>"-Escaping-Notwendigkeit mehr: GitHub-Wikis haben (anders
      als das damalige GitLab-Setup mit externem Redmine-Issue-Tracker)
      keinen aktiven Issue-Tracker hinterlegt, der "#<nr>" automatisch in
      einen Link umwandeln wuerde -- real am GitHub-Wiki geprueft. Das
      Escaping bleibt dennoch bestehen, um konsistent mit den anderen
      generierten Seiten zu sein und robust zu bleiben, falls GitHub
      Issues fuer dieses Repo doch aktiviert werden.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\generiere_wiki-GitHub.ps1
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

function Get-RedmineIssueDetail {
    param([int]$id)
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/issues/$id.json?include=journals,relations" `
        -Headers $redmineHeaders -SkipCertificateCheck).issue
}

function Get-BranchAusJournal {
    param($journals)
    foreach ($j in $journals) {
        if ($j.notes -match '^Branch:\s*(\S+)') {
            return $Matches[1]
        }
    }
    return $null
}

function ConvertTo-TicketWikiSeitenname {
    param([int]$id)
    return "Ticket-$id"
}

function ConvertTo-SicherenWikiText {
    <# Escaped "#<nr>" im rohen Redmine-Freitext -- siehe .DESCRIPTION. #>
    param([string]$text)
    if (-not $text) { return $text }
    return ($text -replace '#(\d+)', '\#$1')
}

function ConvertTo-Anonymisiert {
    <#
    KRITISCH: Redmine selbst wurde nie durch den git-filter-repo-Lauf
    bereinigt (der lief nur gegen das Code-Repo) -- Ticket-Texte enthalten
    daher weiterhin interne Namen im Klartext (real geprueft an Ticket
    #169: "raspiforge", "Simbrig" u.a. kommen im rohen Beschreibungstext
    vor). Diese Funktion wendet dieselbe, im finalen Mirror-Filterlauf
    verwendete Ersetzungsliste zur Laufzeit auf jeden aus Redmine
    gelesenen Freitext an, bevor er auf das oeffentliche GitHub-Wiki
    geschrieben wird. Reihenfolge wie im Filterlauf: spezifische Muster
    vor generischen (sonst wuerde z.B. "simbr" bereits "simbrig.eu"
    verstuemmeln, bevor die eigene Regel dafuer greift).

    WICHTIG: "Simbrig" (Grossschreibung, Nachname/Copyright) wird bewusst
    NICHT ersetzt -- nur die spezifischen Muster unten.
    #>
    param([string]$text)
    if (-not $text) { return $text }
    # Array-Paare statt Hashtable: PowerShell-Hashtables sind
    # case-insensitive, wuerden "RaspiForge" und "Raspiforge" faelschlich
    # als denselben Schluessel behandeln (real reproduziert: "Duplicate
    # keys" Parserfehler beim Testen dieser Funktion).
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

Write-Output "Lese alle Redmine-Tickets..."
$issuesKurz = Get-AlleRedmineIssues
Write-Output "Gefunden: $($issuesKurz.Count) Tickets. Lese Details (Journals/Relations)..."

$issuesDetail = @{}
$i = 0
foreach ($kurz in $issuesKurz) {
    $i++
    if ($i % 20 -eq 0) { Write-Output "  ... $i / $($issuesKurz.Count)" }
    $issuesDetail[$kurz.id] = Get-RedmineIssueDetail -id $kurz.id
    Start-Sleep -Milliseconds 100
}

Write-Output "Erzeuge Uebersichtsseite..."
$uebersichtZeilen = @("| ID | Titel | Tracker | Status | Meilenstein |", "|---|---|---|---|---|")
foreach ($kurz in $issuesKurz) {
    $meilenstein = if ($kurz.fixed_version) { $kurz.fixed_version.name } else { "" }
    $seitenname = ConvertTo-TicketWikiSeitenname -id $kurz.id
    $titelEscaped = (ConvertTo-Anonymisiert -text $kurz.subject) -replace '\|', '\|'
    $uebersichtZeilen += "| [#$($kurz.id)]($seitenname) | $titelEscaped | $($kurz.tracker.name) | $($kurz.status.name) | $meilenstein |"
}
$uebersichtInhalt = @"
# Tickets-Uebersicht

Automatisch generiert aus dem historischen Redmine-Ticketbestand dieses
Projekts (``scripts/wiki/generiere_wiki-GitHub.ps1``, Ticket #171). Diese
Seite ist eine reine, einmalig erzeugte Ableitung -- kein aktiver
Ticket-Import, siehe [Startseite](Home) fuer den Hintergrund. Neue
Aenderungswuensche laufen ueber GitHub Issues, nicht ueber diese Seiten.

Gesamt: $($issuesKurz.Count) Tickets.

$($uebersichtZeilen -join "`n")
"@

Write-Output "Erzeuge Einzelseiten je Ticket (im Speicher, noch kein Push)..."
$ticketSeiten = @{}
foreach ($kurz in $issuesKurz) {
    $detail = $issuesDetail[$kurz.id]
    $seitenname = ConvertTo-TicketWikiSeitenname -id $kurz.id
    $branch = Get-BranchAusJournal -journals $detail.journals

    $beziehungenZeilen = @()
    foreach ($rel in $detail.relations) {
        if ($rel.issue_id -eq $kurz.id) {
            $beziehungenZeilen += "- $($rel.relation_type) [#$($rel.issue_to_id)](Ticket-$($rel.issue_to_id))"
        } else {
            $beziehungenZeilen += "- (rueckwaertig) $($rel.relation_type) von [#$($rel.issue_id)](Ticket-$($rel.issue_id))"
        }
    }
    if ($detail.parent) {
        $beziehungenZeilen += "- Uebergeordnetes Ticket: [#$($detail.parent.id)](Ticket-$($detail.parent.id))"
    }

    $journalZeilen = @()
    foreach ($j in $detail.journals) {
        if ($j.notes) {
            $notizSicher = ConvertTo-SicherenWikiText -text (ConvertTo-Anonymisiert -text $j.notes)
            $journalZeilen += "### $($j.created_on)`n`n$notizSicher`n"
        }
    }

    $meilenstein = if ($detail.fixed_version) { $detail.fixed_version.name } else { "(keiner)" }
    $branchZeile = if ($branch) { "**Branch:** ``$branch``" } else { "**Branch:** (kein Branch verzeichnet)" }
    $beschreibungSicher = ConvertTo-SicherenWikiText -text (ConvertTo-Anonymisiert -text $detail.description)
    $titelSicher = ConvertTo-Anonymisiert -text $detail.subject

    $inhalt = @"
# Ticket #$($detail.id): $titelSicher

[Zurueck zur Uebersicht](Tickets-Uebersicht)

**Tracker:** $($detail.tracker.name) | **Status:** $($detail.status.name) | **Meilenstein:** $meilenstein

$branchZeile

## Beschreibung

$beschreibungSicher

## Beziehungen

$(if ($beziehungenZeilen.Count -gt 0) { $beziehungenZeilen -join "`n" } else { "(keine)" })

## Journal / Notizen

$(if ($journalZeilen.Count -gt 0) { $journalZeilen -join "`n" } else { "(keine Notizen)" })
"@
    $ticketSeiten[$seitenname] = $inhalt
}

Write-Output "Schreibe $($ticketSeiten.Count + 1) Seiten in einem Sammel-Commit..."
$githubWikiCloneUrl = "https://x-access-token:$githubToken@github.com/$githubOwner/$githubRepo.wiki.git"
$tempVerzeichnis = Join-Path ([System.IO.Path]::GetTempPath()) "github-wiki-sync-$([System.Guid]::NewGuid().ToString('N'))"
try {
    git clone $githubWikiCloneUrl $tempVerzeichnis 2>&1 | Out-Null
    if ($LASTEXITCODE -ne 0) { throw "git clone des Wiki-Repos fehlgeschlagen." }
    Push-Location $tempVerzeichnis
    git config user.name "FritzBoxAnalyse-Agent"
    git config user.email "noreply@users.noreply.github.com"

    Set-Content -Path "Tickets-Uebersicht.md" -Value $uebersichtInhalt -NoNewline
    foreach ($seitenname in $ticketSeiten.Keys) {
        Set-Content -Path "$seitenname.md" -Value $ticketSeiten[$seitenname] -NoNewline
    }

    git add "Tickets-Uebersicht.md" (($ticketSeiten.Keys | ForEach-Object { "$_.md" }))
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Keine Aenderungen -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Tickets-Uebersicht und $($ticketSeiten.Count) Ticket-Seiten" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen." }
        Write-Output "Aktualisiert: Tickets-Uebersicht + $($ticketSeiten.Count) Ticket-Seiten"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) { Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue }
}

Write-Output "Fertig. $($issuesKurz.Count) Ticket-Seiten + 1 Uebersichtsseite generiert."
