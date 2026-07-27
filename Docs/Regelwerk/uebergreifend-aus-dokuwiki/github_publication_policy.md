# GitHub Publication Policy (projektübergreifende DokuWiki-Regel)

> **Herkunft:** DokuWiki-Seite `claude:regeln:github_publication_policy`
> auf `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Momentaufnahme — bei Widerspruch ist das Wiki maßgeblich. Gilt
> projektübergreifend.
>
> **WICHTIG — Abweichungen in diesem Projekt:** siehe
> [`../projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md`](../projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md).
> Am gravierendsten: die Pflicht "Alles auf Englisch — kein deutsches
> Wort in publizierten Dateien" (unten, dritter Punkt) gilt für
> FritzBoxAnalyse **nicht** — das Projekt bleibt bewusst durchgehend
> deutschsprachig, dokumentiert unter Berufung auf die in dieser Policy
> selbst vorgesehene Ausnahme ("bei klar einsprachiger Zielgruppe...
> darf abgewichen werden — bewusst entscheiden und dokumentieren").

**Kernregel:** gitserver = Arbeitsplatz. GitHub = Publikationsort.
gitserver/main und GitHub/main sind äquivalent — zeigen immer denselben
Stand.

## Strategieänderung 2026-06-01

Vorher: `publish/main` als Staging-Branch zwischen gitserver und
GitHub. Jetzt: `gitserver/main` IST der öffentliche Stand. Reinigung
geschieht in `release/*`.

```
gitserver (origin):         GitHub (remote: github):
  develop    ← intern          main  ←── push von gitserver/main
  feature/*  ← intern
  release/*  ← Reinigung
  main       ← ≡ GitHub/main
  main_de    ← archiv (alt)
```

## Drei Pflichten vor jedem Merge auf main

1. **History bereinigen** — `release/*`-Branch squashen. Keine
   WIP-Ketten, keine internen Prozesskommits.
2. **Alles auf Englisch** — Kommentare, Commit-Messages, Docs. Kein
   deutsches Wort in publizierten Dateien.
3. **Kein Entwicklungsmüll** — keine `*.eml`, `todo-*.md`, interne
   Hostnamen, Credentials, gitserver-URLs, `.claude/`-Verzeichnis
   (Skills, Settings, Memory — rein intern).
4. **Commit-Messages = öffentliche Technologie** — Bereinigung,
   Übersetzung und Cleanup WERDEN gemacht (Pflicht), aber sie erscheinen
   NICHT in der Commit-Message. Öffentliche Commit-Messages beschreiben
   nur technische Änderungen am Produkt. Interne Prozesse sind für die
   Außenwelt unsichtbar.

## Release-Commit-Message

Der Merge-Commit auf `main` trägt die Release-Zusammenfassung aus
`CHANGELOG.md`:

```
Release vX.Y.Z — <kurzer Titel>

Added
- Feature A: ...
- Feature B: ...

Fixed
- Bug X: ...

Co-Authored-By: Claude Sonnet 4.6 <noreply@anthropic.com>
```

## Verallgemeinert: Recht & heikle Inhalte (projektneutral)

Über die Branch-/Push-Mechanik hinaus vor JEDER Veröffentlichung prüfen:

- **Lizenz beilegen** — ohne Lizenz ist Code "alle Rechte vorbehalten",
  nicht nutzbar. Permissiv (Apache-2.0/MIT) als Default.
- **Abhängigkeits-/Submodul-Lizenzen prüfen** — eine restriktivere
  Komponente (nicht-kommerziell oder Copyleft) färbt auf die
  Gesamtnutzung ab, solange eingebunden. Drittlizenzen in
  `THIRD_PARTY_LICENSES`/`NOTICE` dokumentieren.
- **Submodul-URLs auf öffentliche Upstreams** umstellen (interne
  Mirrors sind nicht klonbar).
- **Haftung/Nutzung** wo eigene Risiken bestehen: Gewährleistungs-/
  Haftungsausschluss, Datenrechte des Nutzers (Urheber/DSGVO),
  generative KI erfindet Inhalte, Drittdienste, keine Rechtsberatung.
- **Heikle/anstößige Inhalte raus** — auch bei legitimem Zweck
  Reputations-/Plattformrisiko.
- **Fremde Eingabe-/Testdaten** durch selbst erzeugte, gemeinfreie
  Beispiele ersetzen.
- **Sprache:** Englisch ist Default für internationale Projekte; bei
  klar einsprachiger Zielgruppe (privates Werkzeug) darf abgewichen
  werden — bewusst entscheiden und dokumentieren.
- **Verifikation nur über VERSIONIERTE Dateien** greppen (Secrets/
  Interna), nicht über den Arbeitsbaum.

## GitHub-Push Freigabe-Formel

Nur auf explizite Formulierung: "push to github" / "veröffentlich auf
github" / "das darf jetzt auf github". "fertig" / "CI grün" / "los" ohne
GitHub-Kontext → **kein Push**.

## Remote-Setup

```bash
git remote add github https://github.com/<user>/<repo>.git
git fetch github   # remote-tracking refs anlegen, nichts pushen
```
