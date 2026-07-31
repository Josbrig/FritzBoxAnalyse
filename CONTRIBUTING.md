# Mitarbeiten an FritzBoxAnalyse

Dieses Repository ist der aktive Ort für Weiterentwicklung — Änderungen,
Fehlermeldungen und Vorschläge sind willkommen.

## Ablauf für Änderungen

1. **Issue anlegen** — beschreibt das Problem oder den Wunsch, bevor Code
   entsteht. Bei Bugs: Schritte zur Reproduktion, erwartetes vs.
   tatsächliches Verhalten.
2. **Branch anlegen** von `main`, benannt nach Thema/Issue (z. B.
   `fix/123-kurzbeschreibung`).
3. **Änderung umsetzen**, dabei die Testsuite lokal ausführen
   (`.\build\setup_dev.ps1`, siehe [README](README.md#entwicklung)).
4. **Pull Request** gegen `main`, mit Bezug auf das Issue (z. B.
   `Fixes #123`) — schließt das Issue automatisch beim Merge.

Es gibt keine feste Vorlage für Issues/PRs; eine klare Beschreibung
dessen, was sich ändert und warum, reicht.

## Woher dieses Projekt kommt

Die Historie dieses Repositories (alle Branches, alle Commit-Nachrichten)
zeigt, wie das Projekt ursprünglich mit einem KI-Agenten (Claude Code)
nach einem Ticket-basierten Arbeitsmodell entstanden ist — Details dazu in
[Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md](Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md).
Dieses Modell war an eine private Entwicklungsinfrastruktur gebunden, die
außerhalb dieses Repositories liegt. Für die Weiterentwicklung hier gilt
ab jetzt der einfachere, oben beschriebene Ablauf über GitHub Issues und
Pull Requests.

## Was in Beiträge nicht hineingehört

- Keine Zugangsdaten, Tokens oder Passwörter — auch nicht als Beispiel
  oder in Kommentaren.
- Keine internen Hostnamen, IP-Adressen oder Benutzernamen einer eigenen
  Infrastruktur. Skripte, die externe Dienste ansprechen, lesen
  Konfigurationswerte aus Umgebungsvariablen mit einem generischen
  Platzhalter als Rückfallwert — siehe z. B. `scripts/redmine/*.ps1` und
  `scripts/gitlab/*.ps1` als Muster (`REDMINE_BASE_URL`/`GITLAB_BASE_URL`
  mit `https://your-*-instance`-Platzhalter statt fest codierter URL).
- Keine personenbezogenen Daten Dritter in Testdaten oder Beispielen.

## Entwicklungsumgebung

Siehe [README.md, Abschnitt „Entwicklung"](README.md#entwicklung) für
Einrichtung, Tests, Linting und den EXE-Build.
