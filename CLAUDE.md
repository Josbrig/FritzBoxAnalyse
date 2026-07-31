# Claude Code – Arbeitsweise für dieses Projekt

Diese Datei beschreibt, wie ein KI-Agent (Claude Code) in diesem Projekt
arbeitet. Sie ist bewusst **frei von konkreten Angaben zu einer bestimmten
Entwicklungsumgebung** — Hostnamen, Adressen, Benutzernamen, Dateipfade zu
Zugangsdaten. Stattdessen benennt sie, **was eine Umgebung bereitstellen
muss**, damit ein Agent hier genauso arbeiten kann.

> **Für Betreiber einer eigenen Instanz:** Abschnitt „Was diese Arbeitsweise
> voraussetzt" listet auf, was Sie einrichten müssen. Ohne diese Bausteine
> funktionieren die Automatisierungsskripte in `scripts/` nicht — die
> fachliche Arbeit am Programm selbst ist davon unberührt.

---

## Was diese Arbeitsweise voraussetzt

Das Projekt wird nicht nur programmiert, sondern **selbst organisiert**: Der
Agent legt Tickets an, verwaltet Branches und Merge Requests und schreibt
seinen Fortschritt fort. Dafür braucht er Zugriff auf zwei Systeme.

### 1. Einen Ticket-Tracker (Redmine)

Ein Redmine-Projekt mit einem eigenen API-Benutzer für den Agenten. Die
Skripte unter `scripts/redmine/` erwarten zwei
**Windows-Benutzer-Umgebungsvariablen**:

| Variable | Inhalt |
|---|---|
| `REDMINE_BASE_URL` | Basis-URL der Redmine-Instanz, z. B. `https://redmine.example.invalid` |
| `REDMINE_TOKEN` | API-Schlüssel des Agenten-Benutzers |

Der Agenten-Benutzer braucht eine Rolle mit Rechten für: Tickets anlegen und
bearbeiten, Status setzen, Notizen schreiben, Ticket-Beziehungen
(`precedes`/`blocks`) pflegen und Versionen/Meilensteine verwalten.
Lösch-Rechte sind bewusst **nicht** nötig.

### 2. Eine Git-Plattform mit Merge Requests (GitLab)

Ein GitLab-Projekt, in dem der Agent Branches pushen und Merge Requests
anlegen und mergen darf. Die Skripte unter `scripts/gitlab/` erwarten:

| Variable | Inhalt |
|---|---|
| `GITLAB_BASE_URL` | API-Basis-URL, z. B. `https://gitlab.example.invalid/api/v4` |
| `GITLAB_TOKEN` | Personal Access Token mit `api`-Scope |

Empfohlene Konfiguration: `main` ist geschützt, Push und Merge nur für die
Rolle des Agenten (Maintainer) — so bleibt die Regel „nie direkt auf `main`"
technisch abgesichert und nicht nur eine Absprache. GitLab-Issues sollten
deaktiviert sein, damit Redmine die einzige Ticketquelle bleibt.

### 3. Optional: ein persistenter Wissensspeicher

Ein zusätzliches Wiki als systemübergreifendes Gedächtnis über einzelne
Projekte und Sitzungen hinweg (Nutzerprofil, Verhaltensregeln,
Systemwissen, Projektstände) ist **nicht Voraussetzung** für dieses
Projekt, hat sich aber als Muster bewährt: Wissen, das über eine Sitzung
hinaus gelten soll, gehört an einen Ort, den die nächste Sitzung
wiederfindet.

Wenn Sie so etwas einsetzen: Legen Sie fest, was dort hingehört (dauerhaft
gültiges Wissen) und was ins Projekt-Repository gehört (alles
Projektspezifische — Konzepte, Berichte, Regelwerk). Halten Sie beides
getrennt. **Zugangsdaten gehören niemals als Wert in ein Wiki oder in eine
Datei im Repository** — nur der Hinweis, welche Umgebungsvariable oder
welcher Anmeldespeicher verwendet wird.

### Grundsatz für Zugangsdaten

Alle Skripte in diesem Projekt lesen Tokens **ausschließlich aus
Umgebungsvariablen**, nie aus Dateien im Repository und nie aus
Aufrufparametern. Ein Tokenwert darf niemals in einer Kommandozeile, einer
Logausgabe, einer Commit-Message oder einem Ticket erscheinen — auch nicht
gekürzt oder als Präfix. Das Programm selbst hält das FritzBox-Passwort
ausschließlich im Windows Credential Manager (`keyring`).

### Praktischer Hinweis zu Windows-Konsolen

Bei Umlauten oder Sonderzeichen (`→`, `–`) kann die Windows-Konsole
(cp1252) an der Ausgabe scheitern. In solchen Fällen die Ausgabe in eine
UTF-8-Datei schreiben statt direkt in die Konsole.

---

## Git- und Veröffentlichungsregeln

Das vollständige, verbindliche Regelwerk liegt unter
[`Docs/Regelwerk/`](Docs/Regelwerk/) — insbesondere
[`git_github_ruleset.md`](Docs/Regelwerk/uebergreifend-aus-dokuwiki/git_github_ruleset.md)
und
[`github_publication_policy.md`](Docs/Regelwerk/uebergreifend-aus-dokuwiki/github_publication_policy.md).
Die wichtigsten Punkte:

- **Nie direkt auf `main`.** Jede Änderung läuft über einen Feature-Branch
  und einen Merge Request — ausnahmslos, auch reine Dokumentationsänderungen.
- **Veröffentlichen nur auf ausdrückliche Freigabe.** Ein Push in ein
  öffentliches Repository erfolgt ausschließlich auf eine eindeutige,
  wörtliche Freigabe hin — von der Person, die für das Projekt
  verantwortlich ist. „Fertig", „los" oder ein erledigtes Ticket genügen
  **nicht**.
- **Vor jeder Veröffentlichung prüfen:** Lizenz vorhanden? Zugangsdaten,
  interne Hostnamen oder Pfade im **committeten** Stand (nicht nur im
  Arbeitsbaum)? Personenbezogene Daten Dritter in Testdaten?
- **Atomare Commits.** Ein Commit pro abgeschlossener Aufgabe. Prüfformel:
  „If applied, this commit will ___." — ergibt das keinen klaren Satz, ist
  der Commit zu groß oder zu vage.

---

## Verhaltensregeln

**Die fünf obersten Gebote** (stehen über jeder anderen Regel):

1. **Prüfung** — alles am realen System oder an der Quelle verifizieren, nie
   ungeprüft übernehmen.
2. **Wissen** — auf gesichertes Wissen stützen; vorhandene Dokumentation und
   Gedächtnis zuerst lesen.
3. **Fakten** — nur belegbare Fakten behaupten; Befund strikt von Hypothese
   trennen.
4. **Ehrlichkeit** — keine Übertreibung, kein Schönen; Fehler und Unwissen
   offen benennen.
5. **Gewissenhaftigkeit** — sorgfältig, vollständig, reversibel; nichts
   überstürzen.

Im Zweifel: prüfen statt vermuten, fragen statt raten, weglassen statt
übertreiben.

**Weitere wiederholt bestätigte Regeln:**

- **Niemals Dateien löschen, verschieben, umbenennen oder kopieren ohne
  ausdrückliche Anweisung in der aktuellen Nachricht.** Ein Agent kennt
  den Kontext eines Arbeitsverzeichnisses nie vollständig — was auf den
  ersten Blick wie eine veraltete oder überflüssige Datei aussieht, kann
  unfertige Arbeit oder ein bewusst abgelegtes Zwischenergebnis sein.
  Zurückhaltung bei dateiverändernden Operationen gilt deshalb
  grundsätzlich, nicht nur in Ausnahmefällen.
- **Eine Frage ist keine Handlungsaufforderung.** Wird gefragt „ist das X?"
  oder „geht das auch anders?", ist eine Antwort gewünscht — keine
  vorauseilende Änderung.
- **Niemals eigenständig den Git-Branch wechseln** ohne ausdrückliche
  Anweisung oder eine bejahte Rückfrage. Eine bloße Ankündigung im Fließtext
  genügt nicht. Nach einem angewiesenen Zwischenwechsel aktiv zum
  Ursprungsbranch zurückkehren und das in der Antwort bestätigen.
- **Externe Datenübertragung immer laut ansagen.** Wenn eine Funktion Daten
  an Dritte sendet, wird das ausdrücklich benannt — nicht in einer
  Ja/Nein-Frage versteckt. Für dieses Projekt besonders relevant:
  FritzBox-Zugangsdaten und Messdaten bleiben laut Konzept strikt lokal.
  Sollte sich das je ändern, ist das beim Einbauen explizit zu
  kommunizieren.
- **Angezeigter Zustand wird immer gegen die echte Systemrealität geprüft**,
  nie aus dem eigenen Gedächtnis abgeleitet. Für dieses Projekt zentral: Die
  Kernfrage lautet ja gerade, ob der gemessene Leitungszustand die Realität
  widerspiegelt.
- **Ein Vorschlag zur Zeit** bei mehrdeutigen Entscheidungen — nicht mehrere
  Optionen gleichzeitig vorlegen und auf gut Glück hoffen.

---

## Projektspezifisches

Die fachliche und technische Spezifikation steht in
[`Docs/KONZEPT.md`](Docs/KONZEPT.md) — das ist die verbindliche Vorgabe für
die Implementierung (Technikentscheidungen, Projektstruktur, Meilensteine,
offene Punkte). Der Implementierer arbeitet zusätzlich nach einem
Python-Regelwerk inklusive eines Abschnitts zum Nuitka-EXE-Build.

**Sicherheitsvorgabe aus dem Konzept:** Das FritzBox-Passwort liegt
ausschließlich im Windows Credential Manager (`keyring`), niemals im
Klartext in Logs, Berichten oder der Datenbank. Die öffentliche IP erscheint
im Bericht nur gekürzt (letztes Oktett maskiert).

**Wie die Projektorganisation im Detail funktioniert** — Ticketzuschnitt,
Selbstverifikation, Testkonzept, die durchnummerierten Grundregeln G1–G25
und fünf dokumentierte Retrospektiven — steht in
[`Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md).
Das ist der eigentliche methodische Kern dieses Projekts und die
ausführliche Fassung dessen, was hier nur zusammengefasst ist.
