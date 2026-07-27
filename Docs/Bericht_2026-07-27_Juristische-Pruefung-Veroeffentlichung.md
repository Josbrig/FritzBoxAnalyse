# Bericht: Juristische Prüfung vor Veröffentlichung (Ticket #134)

**Erstellt:** 2026-07-27, im Rahmen von Ticket #134 (EPIC #127, Meilenstein
M11). Prüfgegenstand: der gesamte zu veröffentlichende Bestand (Repo +
GitLab-Wiki), Stand Commit `dc9443d7` auf `main` plus 128 Branches.

**Status:** Prüfung durchgeführt, technisch machbarer Teil abgeschlossen.
Mehrere Punkte erfordern eine Entscheidung von Jörg vor der eigentlichen
Veröffentlichung (siehe Abschnitt 6) — diese Prüfung selbst ersetzt weder
die Freigabe-Formel noch die in Ticket #27 bereits vorgesehene
Lizenz-Rückfrage.

---

## 1. Secret-Scan über alle 129 Branches

**Methode:** `git grep` gegen `git rev-list --all` — durchsucht jeden im
Repository erreichbaren Commit/Blob über alle Branches hinweg, nicht nur
den aktuellen Arbeitsbaum oder `main` (Vorgabe des Tickets: "jeder
einzelne Branch muss geprüft werden, wegen der Ausnahme in Abschnitt 7a").

**Geprüfte Muster:**
- `password\s*=\s*['"][^'"]+['"]`, `api[_-]?key\s*=`, `secret\s*=`,
  `token\s*=\s*['"][a-zA-Z0-9]{10,}` → **keine Treffer**.
- `REDMINE_TOKEN\s*=\s*['"]`, `GITLAB_TOKEN\s*=\s*['"]`,
  `GITHUB_TOKEN\s*=\s*['"]` (hartcodierte Token-Werte statt
  Umgebungsvariablen-Referenz) → **keine Treffer**.
- `fritzbox[_-]?(passwort|password|pw)\s*=\s*['"][^'"]{3,}['"]` →
  **keine Treffer**.

**Befund:** Alle `scripts/redmine/*.ps1` und `scripts/gitlab/*.ps1`
lesen Tokens ausschließlich über
`[System.Environment]::GetEnvironmentVariable(..., "User")` — nirgends im
gesamten Commit-Verlauf aller Branches wurde ein Token- oder
Passwort-Klartextwert gefunden. Das FritzBox-Passwort wird laut
`Docs/KONZEPT.md` und Code (`konfig.py`) ausschließlich über den Windows
Credential Manager (`keyring`) gehalten, nie im Code oder in Berichten.

**Ergebnis: (a) erfüllt — kein Secret-Fund über den gesamten geprüften
Bestand.**

---

## 2. Interne Hostnamen/IP-Adressen/Pfade

**Methode:** `git grep -inE "gitserver|192\.168\.178\.120|ENTWICKLUNGSRECHNER|
wiki\.example\.invalid|192\.168\.178\."` gegen alle Commits aller Branches.

**Befund:** 26.780 Treffer in 41 Dateien. Nach Sichtung sind das
ausschließlich zwei Kategorien, beide funktional notwendig bzw.
unkritisch:

1. **`gitserver`** in `scripts/redmine/*.ps1`, `scripts/gitlab/*.ps1`,
   `scripts/wiki/*.ps1` sowie in `Docs/`-Konzeptdateien und `CLAUDE.md` —
   das ist die dokumentierte, gewollte API-Basis-URL der
   Entwicklungsinfrastruktur, kein Geheimnis, aber ein **interner
   Hostname**, der bei einer Veröffentlichung auf GitHub im Klartext
   sichtbar wäre. Für die GitLab-Phase (Phase 1, gitserver-intern) ist
   das unproblematisch. Für Phase 2 (GitHub) ist das laut
   `KONZEPT_Wiki-Autonomie-Demonstration.md` bereits als zu erwartende
   "Link-/Kompatibilitätsanpassung" vermerkt — die Skripte selbst
   (`scripts/redmine/`, `scripts/gitlab/`) sind Teil der Demonstration
   und referenzieren notwendigerweise die reale Infrastruktur, mit der
   gearbeitet wurde. **Einordnung:** kein Secret, aber ein bewusst
   sichtbar zu machender Infrastrukturbezug — Empfehlung: unverändert
   lassen und im Home-Wiki-Text (bereits in Ticket #133 geschehen)
   transparent als "das ist die reale Arbeitsumgebung des Agenten"
   einordnen, statt zu maskieren.
2. **`192.168.178.1`** in `konfig.py` als `_FALLBACK_ADRESSE` — das ist
   der herstellerseitige FritzBox-Standard-Gateway (jede FritzBox ab
   Werk), kein netzwerkspezifischer Wert von Jörgs Anschluss.
   **Unkritisch.**
3. **`ENTWICKLUNGSRECHNER`** (Jörgs Windows-Rechnername) in Docstring-Kommentaren
   von `monitor.py` als Verifikationshinweis ("real auf ENTWICKLUNGSRECHNER
   getestet"). Das ist ein interner Maschinenname. **Einordnung:**
   geringes Risiko (kein Zugangsweg, keine IP), aber ein Rechnername, der
   bei strikter Auslegung des Akzeptanzkriteriums (c) als "interner
   Hostname" zählt. Empfehlung: siehe Abschnitt 6, Rückfrage.
- `10.0.0.1` (gitserver-IP) und `wiki.example.invalid`: **keine Treffer**
  im Code-/Dokubestand gefunden (nur in der lokalen `CLAUDE.md`-Instruktion
  außerhalb des Repos, die nicht mitveröffentlicht wird).

**Ergebnis: (c) teilweise erfüllt** — keine privaten IP-Adressen oder
Domains außerhalb der bewusst sichtbaren gitserver-Referenz gefunden;
`ENTWICKLUNGSRECHNER` als Rechnername ist der einzige verbliebene Punkt mit
Klärungsbedarf.

---

## 3. Personenbezogene Daten über das notwendige Maß hinaus

**Geprüft:** E-Mail-Adressen (`git grep -inE "@icloud|@gmail|@web\.de|
@gmx"` über HEAD) → **keine Treffer** im Repo-Bestand.

**Ortsbezug "Eckernförde":** `git grep -in "eckernf"` über alle Commits
aller Branches ergab Treffer in **zwei aktuell im HEAD-Stand
vorhandenen Dateien**:
- `Docs/Bericht_2026-07-25_Meilenstein-M10-Planung.md:47`
- `src/fritzboxanalyse/gui.py:4`

Das widerspricht der Ticket-Annahme, der Ortsbezug sei "bereits in einer
früheren Session entfernt worden" — er ist **aktuell noch vorhanden**,
nicht nur in alter Historie. Wichtiger Unterschied zur reinen
Text-Löschung: da alle 128 Branches mitveröffentlicht werden sollen
(Abschnitt 7a-Ausnahme), reicht eine Bereinigung im aktuellen
Arbeitsbaum/HEAD **nicht aus** — der Ortsbezug bliebe über `git log -p`
in der Historie jedes Branches sichtbar, der von einem Commit vor der
Bereinigung abstammt (praktisch alle 128 Branches, da die Fundstellen
aus sehr frühen Commits stammen). Eine echte Entfernung würde eine
Geschichtsumschreibung (`git filter-repo` o. ä.) über das gesamte
Repository erfordern — ein Eingriff mit erheblicher Tragweite (ändert
alle Commit-Hashes, invalidiert alle 128 Branch-Referenzen und alle
bereits gemergten MR-Verweise auf diese Hashes).

**Einordnung:** "Eckernförde" ist ein Ortsname, kein Personenname — die
ODT-Quelldatei (siehe unten) referenziert die Mitspieler ausschließlich
über ihren Standort ("der Spieler aus Eckernförde"), nie über Klarnamen.
In Kombination mit der bereits an anderer Stelle offen genannten
Tatsache, dass Jörg der Projektverantwortliche ist (gewollter Bestandteil
der Demonstration, siehe Ticket #28), ergibt sich daraus ein möglicher,
aber schwacher Rückschluss auf Jörgs ungefähren Wohnort. Das ist ein
geringeres Risiko als ein Klarname oder eine Adresse, aber nicht nichts.

**Ergebnis: Rückfragebedarf, siehe Abschnitt 6** — Umfang der
Geschichtsumschreibung ist eine Entscheidung mit Tragweite, kein
Agent-Alleingang.

---

## 4. Testdaten-Datei `Docs/FritzBoxAnalyse_Delta-3-Problem_bei_DAN.odt`

**Geprüft:** Datei ist seit dem allerersten Commit
(`7fc98d9 Initial commit: Projektdokumentation`) im Repository versioniert
und damit in praktisch jedem der 128 Branches enthalten. Inhalt (`content.xml`
extrahiert und gelesen) beschreibt ein reales Netzwerkproblem dreier
Online-Spieler (Standorte Eckernförde, Bargteheide, Hannover) beim Spiel
"The Division 2" — dies ist erkennbar die **Ursprungs-Problembeschreibung**,
aus der das gesamte FritzBoxAnalyse-Projekt entstanden ist.

**Befund:** Die Datei enthält **keine Klarnamen, keine E-Mail-Adressen,
keine IP-Adressen** — die Mitspieler werden ausschließlich über ihren
Wohnort referenziert ("der Eckernförder", "die anderen Spieler"). Das
widerspricht der in Ticket #27 formulierten Vermutung ("enthält evtl.
private Spielernamen") — nach tatsächlicher Prüfung ist das **nicht**
der Fall. Die drei Ortsnamen sind der einzige personenbezogene Bezug,
identisch zum Befund aus Abschnitt 3.

**Ergebnis:** kein Namens-/Kontaktdaten-Fund, aber dieselben drei
Ortsnamen wie in Abschnitt 3 — siehe Abschnitt 6 für die Empfehlung.

---

## 5. Lizenzprüfung

**Bestand:** Keine `LICENSE`-Datei im Projekt-Root vorhanden (nur
Vendor-Lizenzen innerhalb `.venv/`, die nicht Teil des Repos sind).

**Abhängigkeiten (laut `pyproject.toml`, aktueller Stand):**
- `fritzconnection==1.15.1` — MIT-Lizenz.
- `keyring==25.7.0` — MIT-Lizenz.
- Dev-only: `pytest`, `ruff`, `mypy` — alle MIT/Apache-2.0-artig, für eine
  Veröffentlichung unkritisch, da nicht mitausgeliefert.

Die in Ticket #27 zusätzlich erwähnten `pystray`/`Pillow` sind laut
aktuellem `pyproject.toml` **keine** Abhängigkeiten mehr (vermutlich
Stand aus einer früheren Projektphase, in der Tray-Icon-Funktionalität
anders implementiert war) — kein Handlungsbedarf, aber zur Vollständigkeit
hier vermerkt.

**Ergebnis:** Beide tatsächlichen Laufzeit-Abhängigkeiten sind
MIT-lizenziert und mit praktisch jeder gängigen Open-Source-Lizenz
(MIT, Apache-2.0, GPL-Familie) kompatibel — die Lizenzwahl selbst ist
dadurch **nicht eingeschränkt**. Die eigentliche Lizenzwahl bleibt wie in
Ticket #27 vorgesehen eine Auftraggeber-Entscheidung (G5) — dieser
Bericht trifft sie nicht, sondern bestätigt nur die technische
Unbedenklichkeit aller Optionen.

**Ergebnis: (b) — Lizenzfrage weiterhin offen, siehe Ticket #27 und
Abschnitt 6.**

---

## 6. Offene Punkte — Rückfrage an Jörg statt Agent-Alleingang

Gemäß Akzeptanzkriterium (d) dieses Tickets werden folgende Punkte
**nicht** eigenmächtig entschieden, sondern als Rückfrage dokumentiert:

1. **Lizenzwahl** (bereits in Ticket #27 als Rückfrage vorgesehen,
   hier bestätigt: technisch keine Einschränkung durch Abhängigkeiten).
2. **Umgang mit dem Ortsbezug "Eckernförde"** in Code-Kommentaren/Docs
   und in der ODT-Datei: (a) so belassen, da nur ein Ortsname ohne
   Klarnamen und Teil der authentischen Projekt-Entstehungsgeschichte,
   die die Autonomie-Demonstration ja gerade zeigen soll, oder (b) im
   aktuellen HEAD-Stand durch einen generischen Platzhalter ersetzen
   (deckt nur zukünftige Commits ab, nicht die bestehende Historie) oder
   (c) vollständige Geschichtsumschreibung über alle 128 Branches (hohe
   Tragweite, invalidiert alle Branch-/MR-Referenzen).
3. **Umgang mit `ENTWICKLUNGSRECHNER`** als Rechnername in Docstring-Kommentaren:
   unverändert lassen (geringes Risiko) oder durch einen generischen
   Platzhalter ersetzen.
4. **Umgang mit `gitserver` als Hostname** in Skripten/Doku für die
   spätere GitHub-Phase: unverändert lassen und transparent einordnen
   (Empfehlung dieses Berichts) oder durch Platzhalter ersetzen.

Dieser Bericht selbst ersetzt **nicht** die explizite Freigabe-Formel vor
dem eigentlichen GitHub-Push (G3/Publikationsregelwerk, unverändert) —
das bleibt ein separater, späterer Schritt nach Abschluss von Ticket #135
(GitHub-Bestandsaufnahme) und #136 (Übertragung).
