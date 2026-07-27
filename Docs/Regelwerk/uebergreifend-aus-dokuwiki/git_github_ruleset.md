# GitHub Strict Ruleset (projektübergreifende DokuWiki-Regel)

> **Herkunft:** DokuWiki-Seite `claude:regeln:git_github_ruleset` auf
> `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Diese Kopie ist eine **Momentaufnahme** zum Abrufzeitpunkt — bei
> Widerspruch zwischen dieser Datei und dem aktuellen Wiki-Stand ist das
> **Wiki maßgeblich** (siehe `claude:regeln:dokuwiki_lese_und_sync_pflicht`).
> Diese Regel gilt projektübergreifend für alle mit Claude Code
> bearbeiteten Repositories, nicht nur für FritzBoxAnalyse.
>
> **WICHTIG — Abweichungen in diesem Projekt:** siehe
> [`../projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md`](../projektintern/ABWEICHUNGEN_vom_uebergreifenden_Regelwerk.md).
> FritzBoxAnalyse folgt **nicht** der unten beschriebenen
> `feature→develop→release→main`-Branch-Strategie, sondern einem
> direkten `feature→main`-Fluss ohne Übersetzungspflicht — das ist eine
> bewusste, dokumentierte projektspezifische Entscheidung, keine
> versehentliche Nichtbeachtung dieser Regel.

## Absolute Verbote (kein Ermessen)

- Direkter Commit auf `main` oder `develop`
- Force-Push auf `main`/`develop` ohne explizite Namensautorisierung
- Push ohne explizites Nutzerwort ("push", "los", "veröffentlich das")
- Commit ohne explizites Nutzerwort
- Secret/Credential/API-Key in einem Commit
- Datei ohne SPDX-Identifier auf `develop`/`main` mergen
- Lizenz-inkompatible Abhängigkeit einführen
- Merge ohne grünes CI
- `--no-verify` verwenden
- Deutschen Text in Dateien auf `release/*` oder `main` committen
- WIP- oder Prozesskommits in den öffentlichen `main`-Verlauf aufnehmen
- Gitserver-URLs, interne Hostnamen oder Credentials in publizierten Dateien

## Immer zwingend

- Feature-Branch für jede Arbeit
- `git merge --no-ff` immer (außer bei Release-Squash)
- Weg: `feature/* → develop → release/<X> → main`

## Branch-Strategie (Strategieänderung 2026-06-01)

```
gitserver (origin):
  develop           ← interne Integration (deutsch OK)
  feature/<X>       ← Entwicklungsarbeit (deutsch OK)
  release/<X>       ← Reinigung: squash, Englisch, kein Müll
  main              ← ÄQUIVALENT zu GitHub/main (clean, English, public-ready)
  main_de           ← archivierte deutsche Entwicklungshistorie (read-only)

GitHub (remote: github):
  main              ← empfängt NUR von gitserver/main via explizitem Push
```

`gitserver/main = GitHub/main` — beide zeigen immer denselben Stand.
Lokales `main` wird wie `GitHub/main` behandelt: sauber, englisch,
öffentlich.

## release/* Workflow

```bash
git checkout -b release/v1.1.0 develop
# squash, Englisch prüfen, Müll entfernen:
git rebase -i $(git merge-base release/v1.1.0 main)
grep -rn " und \| oder \| mit \| für " --include="*.cpp" --include="*.md" .
git diff main release/v1.1.0          # Diff gegen aktuellen Stand
git checkout main && git merge --no-ff release/v1.1.0
git push origin main                  # gitserver main aktuell halten
```

## GitHub-Push

Von `gitserver/main` direkt auf `GitHub/main`:

```bash
git push github main:main
git tag -a v1.1.0 main -m "Release v1.1.0"
git push github v1.1.0
```

**Freigabe-Formel:** "push to github" / "veröffentlich auf github" /
"das darf jetzt auf github"
