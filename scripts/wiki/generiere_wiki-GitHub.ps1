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
    - AUSSCHLUSSLISTE (Joerg-Vorgabe 2026-07-31): reine Meta-Tickets, die
      ausschliesslich die Veroeffentlichungsvorbereitung/Anonymisierung
      SELBST beschreiben (Rueckfragen, Optionen, Entscheidungen zum
      Transfer), werden NICHT als Wiki-Seite generiert -- der Grundsatz
      ist "der Transfer wird erwaehnt, nicht in Einzelheiten dokumentiert
      und dann diese Dokumentation selbst wieder dokumentiert". Tickets,
      die tatsaechliche Werkzeugentwicklung enthalten (z.B. die
      Wiki-Generatorskripte selbst), bleiben sichtbar. Siehe
      $script:ausgeschlosseneMetaTickets unten fuer die konkrete Liste.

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

# Reine Meta-Tickets ueber die Veroeffentlichungsvorbereitung/Anonymisierung
# selbst -- siehe .DESCRIPTION. Vor den Funktionen definiert, die sie
# nutzen (Get-TicketVerweis).
$script:ausgeschlosseneMetaTickets = @(134, 135, 136, 137, 138, 142, 165, 168, 169, 170, 172, 219, 220, 221, 222, 223)

function Get-TicketVerweis {
    <# Liefert einen klickbaren Markdown-Link auf die Ticket-Wiki-Seite,
       oder nur Klartext ohne Link, falls das Ticket zu den ausgeschlossenen
       Meta-Tickets gehoert (deren Seite nicht generiert wird -- ein Link
       darauf waere sonst ein toter Verweis, real gefunden in Ticket #133
       [precedes #134] und #173 [blocks von #136]). #>
    param([int]$id)
    if ($id -in $script:ausgeschlosseneMetaTickets) {
        return "#$id (interne Veroeffentlichungsvorbereitung)"
    }
    return "[#$id]($(ConvertTo-TicketWikiSeitenname -id $id))"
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

    # VOR der generischen Wortersetzung: Branch-URLs auf ECHTE,
    # funktionierende GitHub-Links umschreiben (Joerg-Fund: ein toter
    # Platzhalter-Link auf gitserver.example.invalid wirkt fuer den Leser
    # wie ein kaputter Verweis -- der Branch existiert aber tatsaechlich
    # auf GitHub, real verifiziert). Merge-Request-URLs haben KEIN
    # Aequivalent (historische MRs wurden nicht als echte PRs importiert,
    # Ticket #142) und werden stattdessen als Code-Text dargestellt, damit
    # sie nicht als klickbarer toter Link erscheinen. Muss vor der
    # raspiforge->gitserver-Wortersetzung laufen, sonst greift das Muster
    # nicht mehr (Hostname waere schon ersetzt).
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/tree/([a-zA-Z0-9/_.-]+?)([.,;\s]|$)', "https://github.com/Josbrig/FritzBoxAnalyse/tree/`$1`$2")
    $text = [regex]::Replace($text, 'https://raspiforge/tools/fritzboxanalyse/-/merge_requests/(\d+)', ([char]96 + 'interner MR !$1 (kein GitHub-Aequivalent)' + [char]96))
    $text = [regex]::Replace($text, '(https://raspiforge[a-zA-Z0-9/_.:-]*)', ([char]96 + '$1' + [char]96))

    # Ortsbezug 'Eckernfoerde' (schwacher Personenbezug, siehe Ticket
    # #134/#165 -- im Code bereits entfernt, kommt aber in den
    # Ticket-Texten selbst noch vor, real gefunden in 9 Entwicklungs-
    # tickets/12 Saetzen). Kontextsensitive Regelkette statt einzelnem
    # 1:1-Ersatzwort, da eine einzelne Form nicht in jedem Satzkontext
    # (Praeposition, Klammer, Kompositum) grammatikalisch passt --
    # real an allen 12 bekannten Saetzen getestet.
    $text = $text.Replace('Testdurchfuehrung in Eckernfoerde/vor Ort', 'Testdurchfuehrung vor Ort')
    $text = $text.Replace('in Eckernfoerde', 'vor Ort')
    $text = $text.Replace('(Eckernfoerde)', '(der Testort)')
    $text = $text.Replace('(Eckernfoerde,', '(der Testort,')
    $text = $text.Replace('Eckernfoerde-Anschluss', 'Testanschluss')
    $text = $text.Replace('Ortsbezug Eckernfoerde', 'Ortsbezug des Testorts')
    $text = $text.Replace('Eckernfoerde', 'der Testort')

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
$issuesKurzAlle = Get-AlleRedmineIssues
$issuesKurz = $issuesKurzAlle | Where-Object { $_.id -notin $script:ausgeschlosseneMetaTickets }
Write-Output "Gefunden: $($issuesKurzAlle.Count) Tickets, davon $($script:ausgeschlosseneMetaTickets.Count) reine Veroeffentlichungs-Meta-Tickets ausgeschlossen. Verbleibend: $($issuesKurz.Count). Lese Details (Journals/Relations)..."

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
            $beziehungenZeilen += "- $($rel.relation_type) $(Get-TicketVerweis -id $rel.issue_to_id)"
        } else {
            $beziehungenZeilen += "- (rueckwaertig) $($rel.relation_type) von $(Get-TicketVerweis -id $rel.issue_id)"
        }
    }
    if ($detail.parent) {
        $beziehungenZeilen += "- Uebergeordnetes Ticket: $(Get-TicketVerweis -id $detail.parent.id)"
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

    # Seiten fuer ausgeschlossene Meta-Tickets aus einem fruaheren Lauf
    # entfernen, falls vorhanden -- sonst blieben sie als verwaiste,
    # nicht mehr aktualisierte Dateien im Wiki-Repo stehen und waeren
    # weiterhin ueber direkten Link/Wiki-Suche erreichbar.
    foreach ($ausgeschlosseneId in $script:ausgeschlosseneMetaTickets) {
        $ausgeschlosseneDatei = "$(ConvertTo-TicketWikiSeitenname -id $ausgeschlosseneId).md"
        if (Test-Path $ausgeschlosseneDatei) {
            git rm --quiet $ausgeschlosseneDatei | Out-Null
            Write-Output "Entfernt (Meta-Ticket-Ausschluss): $ausgeschlosseneDatei"
        }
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
