# Hinweis: Rückwirkende Anonymisierung dieses Repositories

Dieses Repository ist eine gefilterte Fassung des ursprünglichen,
internen Arbeits-Repositories. Vor der Veröffentlichung wurde die
**gesamte Commit-Historie über alle Branches** mit
[`git filter-repo`](https://github.com/newren/git-filter-repo)
durchsucht und bereinigt — nicht nur der aktuelle Stand, sondern jeder
einzelne Commit, damit interne Angaben nicht über `git log -p` in
älteren Commits sichtbar bleiben.

## Warum das nötig war

Die ursprüngliche, interne Entwicklung fand auf privater Infrastruktur
statt (eigenes GitLab, eigenes Wiki, eigene Rechner). Diese Angaben sind
harmlos, solange sie intern bleiben, aber in einem öffentlichen
Repository unnötig — sie geben Rückschlüsse auf private Netzwerke und
Systeme preis, ohne dass das dem Projekt selbst einen Nutzen bringt.

## Was das für Sie als Leser bedeutet

Weil die Bereinigung **automatisiert per Textersetzung** über hunderte
Commits lief, wirken einzelne Stellen dadurch etwas ungewöhnlich:

- Domainnamen, die auf **`.invalid`** enden (z. B.
  `gitserver.example.invalid`, `wiki.example.invalid`). Diese Endung ist
  laut [RFC 2606](https://www.rfc-editor.org/rfc/rfc2606) dauerhaft für
  genau diesen Zweck reserviert — sie kann nie an eine echte Domain
  vergeben werden und ist damit absichtlich und erkennbar unecht.
- Bezeichner, Skript- und Kontonamen, die generisch klingen (z. B.
  `nutzer-agent`, `gitserver-gitlab`), wo im Original ein konkreter,
  privater Benutzer- oder Servername stand.
- Vereinzelt leicht andere Formulierungen an Stellen, an denen der
  Originaltext einen jetzt entfernten Namen enthielt.

Das ist keine Unsauberkeit im Projekt, sondern eine bewusste, technisch
notwendige Folge der nachträglichen Anonymisierung.

## Was NICHT verändert wurde

- Der **Urheberrechtsvermerk** ("Jörg Simbrig") in `LICENSE`, `NOTICE`
  und den KI-Kennzeichnungshinweisen — das ist keine interne
  Systemangabe, sondern die gesetzlich vorgesehene Urheberangabe, und
  bleibt bewusst im Klartext.
- Die fachliche/technische Substanz von Code, Tests und Dokumentation.
- Keine Zugangsdaten (Tokens, Passwörter) waren jemals im Repository im
  Klartext enthalten — das wurde vor der Veröffentlichung eigens per
  Secret-Scan über die gesamte Historie geprüft.

## Wo die Weiterentwicklung stattfindet

Das ursprüngliche interne Repository gilt seit dieser Veröffentlichung
als abgeschlossen. Weitere Änderungen an diesem Projekt entstehen direkt
in diesem öffentlichen Repository.
