# Python-Lessons: Chaos vermeiden

> **Herkunft:** DokuWiki-Seite `claude:regeln:python_lessons` auf
> `wiki.example.invalid/dokuwiki`, real per XML-RPC abgerufen am 2026-07-27.
> Erstellt 2026-06-15 aus einer PixelVersteher-GUI-Überarbeitung.
> Momentaufnahme — bei Widerspruch ist das Wiki maßgeblich. Direkt
> relevant, da FritzBoxAnalyse ein Python-Projekt mit GUI (tkinter) ist.

Systemübergreifende Lehren für Python-Projekte (besonders mit GUI /
mehreren Verarbeitungspfaden). Abgeleitet aus konkreten, wiederkehrenden
Fehlern. **Nicht** mangelnde Python-Kenntnis war die Ursache, sondern
fehlende Verifikation und Code-Duplikation.

## Die fünf Regeln

| # | Regel | Erkennungsmerkmal / Beispiel |
|---|---|---|
| A | **Keine parallelen Code-Pfade (DRY für Varianten).** Derselbe Ablauf in mehreren Varianten (Einzel vs. Batch, CLI vs. GUI) gehört in EINE Funktion; Varianten nur per Argument. | Ein Bugfix muss an zwei Stellen gemacht werden / ein Feature wirkt nur in einem Modus. |
| B | **Annahmen messen, nicht raten.** Aussagen zu Performance/GPU/Layout/Bibliotheksverhalten sind Hypothesen bis gemessen. Messskript schreiben, Zahlen in Commit. | "größere Tiles = schneller" war 3x langsamer. |
| C | **Cache-Keys über Inhalt, nicht `id()`.** `id()` veränderlicher Objekte (NumPy-Arrays) wird nach Freigabe recycelt → Fehltreffer. Inhalts-Fingerprint nutzen. | Anzeige aktualisierte nicht, weil `id(array)` als Cache-Key recycelt wurde. |
| D | **GUI/Render headless testbar + getestet.** Render-Code gegen Mock-Backend testen, das Exceptions durchreicht; Smoke-Test je Zustand. Logik von Darstellung trennen. | `NameError` durch verrutschten Block crashte erst beim Klick. |
| E | **Verifikations-Ehrlichkeit.** Trennen: verifiziert / teilweise (nur Logik) / unverifiziert (nur gelesen). Nie "behoben" sagen, wenn nur Teil geprüft. | Headless-Test beweist "kein Absturz", NICHT "sieht im Fenster richtig aus". |

## Wichtigste Konsequenz

Bei jedem Bugfix zuerst prüfen, ob es einen **Zwillingspfad** gibt, der
dasselbe tut. Wenn ja: erst zusammenführen, dann fixen — nicht zweimal
patchen. Das war die Wurzel der meisten Folgefehler.

## Bezug zu FritzBoxAnalyse

Regel E deckt sich inhaltlich mit den "5 obersten Geboten" dieses
Projekts (Prüfung, Wissen, Fakten, Ehrlichkeit, Gewissenhaftigkeit,
siehe
[`../projektintern/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](../projektintern/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md))
und mit dem projektspezifischen **G16** ("Live-Verifikation jeder
Einzelannahme"). Regel D (headless testbar) ist im Projekt als eigenes,
noch feiner ausgearbeitetes **G15** ("fokus-neutrale GUI-Tests")
umgesetzt.
