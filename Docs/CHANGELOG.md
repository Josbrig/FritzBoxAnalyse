# Changelog

Meilenstein-Historie und wichtigste Entscheidungen von FritzBoxAnalyse
(LeitungsWächter). Vollständige Ticket-/MR-Details stehen im
GitLab-Wiki dieses Projekts (generiert aus dem kompletten Redmine-
Bestand, siehe `Docs/KONZEPT_Wiki-Autonomie-Demonstration.md`) sowie in
`Docs/Regelwerk/projektintern/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
Abschnitt 0a (drei dokumentierte Retrospektiven mit Lessons Learned).

Dieses Changelog folgt keinem strengen SemVer-Schema (kein
Bibliotheks-Release), sondern gliedert sich nach den Redmine-
Meilensteinen M1–M11.

## M11 — Veröffentlichung als Redmine/GitLab-Autonomie-Demonstration (laufend)

Projektspezifische Ausnahme (Vorgabe Jörg, 2026-07-27): Neben dem
fertigen Produkt wird auch die komplette Projektorganisation
(Tickets, Merge Requests, Branches, Governance-Regelwerk) als
Nachweis autonomer KI-Agent-Projektführung veröffentlicht — siehe
`Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md` Abschnitt 7a.

- GitLab-Wiki generiert aus dem vollständigen Redmine-Bestand
  (Tickets-Übersicht, Abhängigkeitsgraph, Merge-Requests, Branches).
- Lizenz: Apache License 2.0.
- KI-Kennzeichnung nach EU AI Act Art. 50 an vier Stellen (README,
  Wiki-Startseite, beide HTML-Berichte, Hauptfenster).
- Gebündeltes, projektinternes Regelwerk unter `Docs/Regelwerk/`.
- GitHub-Übertragung: reine Analyse (Bestandsaufnahme) noch offen,
  tatsächlicher Push erst nach expliziter Freigabe.

## M10 — Autonome, markerunabhängige Leitungsbewertung

Kernentscheidung (Konzept v2.10/v2.11): die Leitungsbewertung wird
unabhängig vom optionalen Störungs-Marker — jedes Leitungs-Ereignis
wird durchgehend bewertet, nicht nur, wenn der Nutzer eine Störung
markiert hat.

- Kausalitätsprüfung Ping-Verlust ↔ Reconnect über die aus der
  FritzBox-Uptime zurückgerechnete Ausfallzeit statt eines fest
  kalibrierten Zeitschwellwerts (geräteunabhängig, real verifiziert
  über einen gezielten Reconnect-Test).
- Windows-Ereignisprotokoll-Duplikate durch RecordId-Deduplizierung
  behoben.
- Anwendungs-Marker (EPIC #108): optionale, automatisch erkennbare
  Programmüberwachung (Pfad-Dialog, Zwischenablage, Vordergrundfenster
  + Netzwerklast-Vorhandensein) — bewusst ohne Einfluss auf das
  Leitungsverdikt selbst.
- Ereignisunabhängiger Status- und Qualitätsbericht (EPIC #120):
  präventive Einschätzung der Grundqualität (SNR-Marge, Sync-Rate-
  Reserve, Fehlerzähler-Trend, Datenpfad) als zweiter, eigenständiger
  Berichtstyp — bewusst ohne Anleitung zu einer
  FritzBox-Konfigurationsänderung.
- Überwachungslücken werden nicht mehr einzeln benannt, nur noch der
  überwachte Gesamtzeitraum als Text.
- Durchgehend Lokalzeit statt UTC in allen Nutzer-Anzeigen.

## M6–M9 — Diagnose-Ausbau Stufen A–D

Schrittweise erweiterte Diagnosetiefe, von "direkt umsetzbar" (Stufe A)
bis "grenzwertig/situativ" (Stufe D):

- Watchdog für stillstehende Poll-Threads, robuste Fehlerbehandlung.
- SNR-Marge/Dämpfung/Sendeleistung/DataPath-Auswertung, SNR-Einbruch
  als eigenes Ereignis.
- DS-Lite/CG-NAT-Status, FritzBox-Ereignisprotokoll als Zweitquelle.
- System-Poll-Kanal (PC-seitig): NIC-Discard-Zähler, WLAN-Signalqualität
  am PC, Geräte-Uptime, TCP-Retransmit-Statistik.
- STUN-basierte NAT-Typ-Erkennung.
- Ereignisgetriggerte Tiefenanalyse (Pathping, TCP-Port-Reachability)
  bei Störungsverdacht, mit Rate-Begrenzung.
- WLAN-Kanalwechsel-Erkennung, Powerline-Diagnose (bedingt aktiv),
  NIC-Energiesparen, Treiber-/Firmware-Korrelation.
- DOCSIS-Kabel-Lücke, Interleaving-Hinweis, Looking-Glass-Hinweis als
  Handlungsempfehlungen.

## M5 — Feldtest an realem Anschluss

Erster realer Feldbefund (DC2/Delta-3-Problem, Ursprungsfall des
Projekts). Ergebnis: keine Schwellwert-Anpassung nötig — die
Erkennungslogik traf den realen Vorfall wie konzipiert.

## M4 — EXE-Build (Nuitka)

Reproduzierbarer Build via `build/nuitka_build.ps1`. Konsolenfenster
von `ping.exe`/`tasklist.exe` im EXE-Build unterdrückt. EXE-Smoke-Test
ohne Python-Umgebung dokumentiert.

## M3 — Korrelation + Bericht

Verdikt-Logik (`korrelation.py`) und HTML/SVG-Berichtserzeugung
(`bericht.py`). Bericht-Knopf im Statusfenster verdrahtet.

## M2 — Einrichtungsassistent + Tray + Störungs-Marker

Dreischrittiger Einrichtungsassistent, Ampellogik im Tray/Statusfenster,
Autostart via HKCU-Run-Eintrag (kein Adminrecht nötig).

## M1 — Kern-Messung

Grundgerüst: `fritzbox.py` (TR-064-Kapselung mit Kabel-Fallback),
`speicher.py` (SQLite-Schicht), `ereignisse.py` (Ableitungslogik),
`monitor.py` (Konsolenversion). Nachweislich korrekte Erkennung von
Reconnect/Resync gegen eine echte FritzBox.

## Projektübergreifend: Governance-Entwicklung

Parallel zur Produktentwicklung entwickelte sich das
Redmine/GitLab-Agentenworkflow-Regelwerk (G1–G18) in drei
dokumentierten Retrospektiven weiter — siehe
`Docs/Regelwerk/projektintern/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
Abschnitt 0a sowie `Docs/Analyse_2026-07-27_Impliziter-Scrum-Prozess.md`
für eine Einordnung dieses Prozesses.
