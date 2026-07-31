<#
.SYNOPSIS
    Bildet die Seiten des internen Redmine-Wikis (Entscheidungs-/Status-
    log, Restplanung, Rechtetest) als GitHub-Wiki-Seiten nach.

.DESCRIPTION
    Neue vierte historische Datenquelle neben Tickets/Branches/Merge-
    Requests (Ticket #171/#224, EPIC #127) -- war urspruenglich bei der
    GitLab->GitHub-Umstellung uebersehen worden: Redmine hat neben den
    Tickets ein EIGENES Wiki-Modul mit drei Seiten (Rechtetest, Wiki,
    Restplanung), das kein bisheriges Skript gelesen hat.

    Redmine-Wiki-Text ist Textile-Format, nicht Markdown -- einfache,
    aber ausreichende Grundkonvertierung (h1./h2. -> #/##, "* " ->
    "- ", "*text*" -> "**text**" fuer Fettschrift) direkt hier, kein
    externes Konvertierungswerkzeug fuer drei kurze Seiten noetig.

    WICHTIGER ZUSAETZLICHER FUND beim Lesen der Seiten: 'Restplanung'
    enthaelt den Ortsnamen 'Eckernfoerde' (FritzBox-Ausliefer-Ziel) --
    genau der schwache Personenbezug, der im urspruenglichen
    Anonymisierungsbericht (Ticket #134/#165) bereits im Code entfernt
    wurde, hier aber in einer bislang ungeprueften Datenquelle weiter
    vorkam. Nach Ruecksprache mit Joerg (2026-07-31) wird er beim Export
    generisch ersetzt (konsistent zur damaligen Entscheidung), das
    Original in Redmine bleibt unangetastet.

.PARAMETER projectId
    Redmine-Projekt-ID. Default: 2 (fritzboxanalyse).

.PARAMETER githubOwner
    GitHub-Benutzer-/Organisationsname. Default: "Josbrig".

.PARAMETER githubRepo
    GitHub-Repository-Name. Default: "FritzBoxAnalyse".

.EXAMPLE
    .\generiere_redmine_wiki-GitHub.ps1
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

function Get-RedmineWikiIndex {
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/projects/$projectId/wiki/index.json" -Headers $redmineHeaders -SkipCertificateCheck).wiki_pages
}

function Get-RedmineWikiSeite {
    param([string]$titel)
    $encodedTitel = [uri]::EscapeDataString($titel)
    return (Invoke-RestMethod -Uri "$redmineBaseUrl/projects/$projectId/wiki/$encodedTitel.json" -Headers $redmineHeaders -SkipCertificateCheck).wiki_page
}

function ConvertTo-Anonymisiert {
    <# Siehe generiere_wiki-GitHub.ps1 fuer den vollen Befund/Kontext,
       inkl. der Branch-URL-Umschreibung auf echte GitHub-Links. #>
    param([string]$text)
    if (-not $text) { return $text }

    # Drei spezifische Phrasen mit dem Ortsbezug 'Eckernfoerde' (siehe
    # .DESCRIPTION) individuell umformuliert statt per genereller
    # Wortersetzung -- eine einzelne Ersatzform passt nicht grammatikalisch
    # in jeden Satzkontext (Eigenname vs. normales Nomen mit/ohne Artikel,
    # real getestet und verworfen: "FritzBox dem Zielort" war falsch). Nur
    # drei bekannte Vorkommen ueber die Seiten Restplanung/Wiki.
    $text = $text.Replace('Ausliefern nach Eckernfoerde + Ersteinrichtung', 'Ausliefern zum Zielort + Ersteinrichtung')
    $text = $text.Replace('(FritzBox Eckernfoerde) ist seit Projektstart offen', '(FritzBox am Zielort) ist seit Projektstart offen')
    $text = $text.Replace('#8 [MENSCH] offen (Eckernfoerde-Box)', '#8 [MENSCH] offen (FritzBox am Zielort)')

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

function ConvertFrom-Textile {
    <#
    Einfache, bewusst nicht vollstaendige Textile->Markdown-Konvertierung
    -- ausreichend fuer die drei kurzen, ueberschaubar strukturierten
    Redmine-Wiki-Seiten dieses Projekts (Ueberschriften, Aufzaehlungen,
    Fettschrift). Kein allgemeines Konvertierungswerkzeug.
    #>
    param([string]$text)
    $zeilen = $text -split "`n" | ForEach-Object {
        $z = $_
        $z = $z -replace '^h1\.\s*', '# '
        $z = $z -replace '^h2\.\s*', '## '
        $z = $z -replace '^h3\.\s*', '### '
        $z = $z -replace '^\*\s+', '- '
        $z
    }
    $text = $zeilen -join "`n"
    # Textile-Fettschrift *text* -> Markdown **text** -- nur wo das
    # Sternchen-Paar nicht bereits Teil einer Markdown-Aufzaehlung ist
    # (die wurde oben bereits in "- " umgewandelt, daher keine
    # Ueberschneidung).
    $text = $text -replace '\*([^*\n]+)\*', '**$1**'
    return $text
}

Write-Output "Lese Redmine-Wiki-Index..."
$seiten = Get-RedmineWikiIndex
Write-Output "Gefunden: $($seiten.Count) Seiten."

$abschnitte = @()
foreach ($seite in $seiten) {
    $detail = Get-RedmineWikiSeite -titel $seite.title
    $inhaltAnonymisiert = ConvertTo-Anonymisiert -text $detail.text
    $inhaltMarkdown = ConvertFrom-Textile -text $inhaltAnonymisiert
    $abschnitte += "## $($seite.title)`n`n*Zuletzt geaendert im internen Redmine: $($seite.updated_on)*`n`n$inhaltMarkdown"
}

$inhalt = @"
# Redmine-Wiki (historische Nachbildung)

Automatisch generiert aus dem internen Redmine-Wiki dieses Projekts
(``scripts/wiki/generiere_redmine_wiki-GitHub.ps1``, Ticket #224). Diese
Seite ist eine reine Ableitung -- Aenderungen hier gehen beim naechsten
Lauf verloren, siehe [Startseite](Home) fuer den Hintergrund.

Redmine hat neben den Tickets (siehe [Tickets-Uebersicht](Tickets-Uebersicht))
ein eigenes Wiki-Modul, das als Entscheidungs-/Statuslog der fruehen
Projektphase genutzt wurde. Format war Textile, hier grob nach Markdown
konvertiert.

Gesamt: $($seiten.Count) Seiten.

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
    Set-Content -Path "Redmine-Wiki.md" -Value $inhalt -NoNewline
    git add "Redmine-Wiki.md"
    $status = git status --porcelain
    if (-not $status) {
        Write-Output "Redmine-Wiki.md unveraendert -- kein Commit noetig."
    } else {
        git commit -m "Aktualisiere Redmine-Wiki-Nachbildung" | Out-Null
        git push origin master 2>&1 | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "git push fehlgeschlagen." }
        Write-Output "Aktualisiert: Redmine-Wiki"
    }
    Pop-Location
} finally {
    if (Test-Path $tempVerzeichnis) { Remove-Item -Recurse -Force $tempVerzeichnis -ErrorAction SilentlyContinue }
}

Write-Output "Fertig."
