# Bericht: Erster realer Feldbefund — DC2/Delta-3 (2026-07-25)

**Datum:** 2026-07-25
**Anlass:** Jörg hat Delta Command 2 (DC2) gespielt, einen Delta-3-Fehler
erlebt und ihn zeitnah über den Störungs-Marker des Tools gemeldet. Erster
realer Anwendungsfall nach Abschluss von EPIC #96 (Meilenstein M10).
**Datengrundlage:** Lokale Messdatenbank (`%LOCALAPPDATA%\FritzboxAnalyse\daten.sqlite`),
Aufzeichnungszeitraum 2026-07-25 08:58:59 – 16:43:05 UTC. EXE frisch
kompiliert um 13:54:05 UTC (nach dem #95-Merge, 13:07:51 UTC).

---

## 1. Der Störungs-Marker

Um **14:02:48 UTC** (16:02:48 Lokalzeit) wurde ein `stoerung_manuell`-Ereignis
gespeichert — der Meldeknopf hat funktioniert und den Zeitpunkt korrekt
erfasst. Die zugehörige Anwendungs-Sitzung (DC2) lief laut Sitzungstabelle
von 13:56:50 bis 16:41:39 UTC und deckt den Meldezeitpunkt ab.

---

## 2. Fachlicher Befund: Leitung war durchgehend stabil

Geprüft wurde der gesamte Aufzeichnungszeitraum sowie im Detail das Fenster
±5 Minuten um die Meldung (13:55–14:05 UTC):

| Prüfgröße | Befund |
|---|---|
| RECONNECT-Ereignisse | **0** im gesamten Zeitraum |
| RESYNC-Ereignisse | **0** im gesamten Zeitraum |
| FEHLERBURST-Ereignisse | **0** im gesamten Zeitraum |
| PING_VERLUST_WAN/LAN-Ereignisse | **0** im gesamten Zeitraum |
| `uptime_s`-Verlauf um die Meldung | Monoton steigend (73157 → 73655), **kein Rücksprung** |
| `crc_gesamt` um die Meldung | Konstant **0** |
| `fec_gesamt` um die Meldung | Konstant **21** (kein Anstieg) |
| Latenzspitzen | 72 im Gesamtzeitraum, keine ungewöhnliche Häufung um 14:02 |

**Verdikt nach KONZEPT.md v2.11 §5.5:** Da kein einziges Leitungs-Ereignis
vorlag, entsteht laut der seit Ticket #98 geltenden Logik kein
Einzel-Verdikt für diesen Zeitraum — die Gesamtaussage lautet „keine
Auffälligkeit festgestellt". Das ist die korrekte, konzeptkonforme
Reaktion: Der Störungs-Marker selbst hat seit Ticket #100 **keinen**
Einfluss auf diese Bewertung (rein visuelle Annotation).

**Fachliche Einordnung (KONZEPT.md §1):** Die eigene Leitung war zum
gemeldeten Zeitpunkt nachweislich in Ordnung. Ein Delta-3-Fehler in DC2 bei
gleichzeitig stabiler, TR-064-bestätigter Leitung deutet auf eine Ursache
**außerhalb der eigenen Leitung** hin — Heimnetz (WLAN/PC), NAT/CGNAT, oder
die Gegenstelle (Spielserver/Matchmaking-Infrastruktur). Das ist exakt der
im Konzept beschriebene Kernnutzen: der Nachweis, dass die eigene Seite
nicht die Ursache ist.

---

## 3. Offener Nebenbefund: Windows-Event-Duplikate trotz #95-Fix

Um **13:58:31 UTC**, kurz vor der Störungsmeldung, wurden **7** identische
`windows_netzwerk_event`-Einträge gespeichert (gleicher Text, gleicher
Zeitstempel):

> „Netzwerkstatusänderung ausgelöst / Neues Internetverbindungsprofil:
> false / Verbindungskosten geändert: false / Domänenkonnektivitätsebene
> geändert: false / Netzwerkkonnektivitätsebene geändert: true / Hostname
> geändert: false / Wwan-Registrierungsstatus geändert: false /
> Tetheringbetriebsstatus geändert: false / Tetheringclientanzahl
> geändert: false"

**Wichtig zur Einordnung:** Dieser Ereignistyp ist nicht in
`STOERUNGSVERDACHT_TYPEN` enthalten und beeinflusst damit weder die
Vorfall-Erkennung noch das Verdikt (§2 dieses Berichts bleibt davon
unberührt). Es handelt sich um einen unabhängigen Beobachtungsbefund.

### Prüfung: Regression von Ticket #95?

Die EXE, mit der Jörg spielte, wurde laut Zeitstempel **nach** dem
#95-Merge kompiliert:

| Ereignis | Zeitpunkt (UTC) |
|---|---|
| Merge-Commit #95 (`92b7070`) | 13:07:51 |
| EXE-Build (`dist/fritzboxanalyse-0.1.0.exe`) | 13:54:05 |
| Duplikat-Vorfall | 13:58:31 |

Der Quellcode zum Build-Zeitpunkt enthielt die RecordId-basierte
Deduplizierung aus Ticket #95 bereits vollständig
(`_windows_netzwerk_events_lesen()`, `monitor.py`). Der Speicher-Code
(`monitor.py:1326-1332`) schreibt für jedes von der Funktion gelieferte
`(record_id, text)`-Tupel genau einen Eintrag und verfolgt die höchste
gesehene `RecordId` — bei einer echten Wiederholung derselben `RecordId`
würde kein zweiter Eintrag entstehen.

**Das bedeutet:** Wenn die sieben Einträge tatsächlich sieben
*unterschiedliche* `RecordId`s hatten, ist das **kein Fehler** des
#95-Fixes, sondern reales Windows-Verhalten — eine einzelne
Netzwerkstatusänderung kann im `NetworkProfile/Operational`-Log mehrere
separate, aber textgleiche Einzeleinträge erzeugen. Falls stattdessen
dieselbe `RecordId` mehrfach geliefert wurde, läge doch ein Restfehler vor.

### Nicht abschließend klärbar

Ein Versuch, die konkreten `RecordId`s des Vorfalls nachträglich am
System zu verifizieren, scheiterte: Das Windows-Eventlog
`Microsoft-Windows-NetworkProfile/Operational` ist inzwischen rotiert
(`OldestRecordNumber` = 6038 zum Prüfzeitpunkt), der Zeitraum 13:58:31 Uhr
ist nicht mehr abrufbar. Die Datenbank selbst speichert nur den Message-Text,
keine `RecordId` — ein nachträglicher Abgleich ist damit nicht mehr möglich.

**Status:** Offen, nicht als Bug bestätigt, nicht als unbedenklich
widerlegt. Betrifft ausschließlich die Diagnose-Nebendatenspur, nicht das
fachliche Verdikt aus §2.

---

## 4. Empfehlung

1. **Für den DC2-Vorfall selbst:** Der Bericht des Tools stützt die
   Aussage „meine Leitung war zum Zeitpunkt des Delta-3-Fehlers
   nachweislich stabil". Das ist als Beleg gegenüber Dritten (Server-/
   Matchmaking-Betreiber) nutzbar, sollte der Fehler wiederholt auftreten.
2. **Für den Windows-Event-Nebenbefund:** Sollte sich das Muster
   wiederholen, empfiehlt sich eine gezielte Live-Beobachtung — z. B.
   `RecordId` testweise mit in `details_json` speichern (aktuell nicht
   der Fall), um bei einem erneuten Auftreten sofort zu sehen, ob es
   dieselbe oder unterschiedliche `RecordId`s sind. Das würde die offene
   Frage aus Abschnitt 3 beim nächsten Vorkommen klären, ohne auf das
   flüchtige System-Eventlog angewiesen zu sein.

---

*Erstellt 2026-07-25. Alle Zahlen direkt aus der lokalen Messdatenbank
gelesen und verifiziert; der Windows-Event-Nebenbefund ist ausdrücklich
als ungeklärt gekennzeichnet (oberstes Gebot „Fakten": Befund von
Hypothese getrennt).*
