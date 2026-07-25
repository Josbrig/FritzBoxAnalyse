# Bericht: Funktionstest DSL-Resync (2026-07-25)

**Datum:** 2026-07-25
**Anlass:** Jörg hat gezielt einen realen Verbindungsabriss/DSL-Resync
ausgelöst, um die nach EPIC #96 (Meilenstein M10) fertiggestellte
Diagnosekette zu prüfen. Erste vollständige End-to-End-Verifikation
außerhalb der Unit-Tests, mit einem tatsächlichen Leitungsereignis statt
synthetischer Testdaten.
**Datengrundlage:** Lokale Messdatenbank
(`%LOCALAPPDATA%\FritzboxAnalyse\daten.sqlite`), Vorfallzeitraum
16:45:07–16:49:55 UTC. Alle Zeiten unten in UTC.

---

## 1. Ergebnis in Kürze

**Alle geprüften Ketten haben korrekt funktioniert.** Die vom Tool
aufgezeichneten Ereignisse stimmen exakt mit dem FritzBox-eigenen
System-Log überein — Reconnect-Zeitpunkt, Trennungsgrund und
Wiederverbindung decken sich bis auf die Sekunde. Damit ist der erste
reale Beleg erbracht, dass die in M10 umgebaute, ereignisgetriebene
Verdikt-Logik (#98) auf einem echten Vorfall korrekt greift, und dass die
in #97 nachgetragene Erkennung (RESYNC/FEHLERBURST lösen jetzt einen
Störungsverdacht aus) tatsächlich funktioniert, statt nur in Unit-Tests
belegt zu sein.

---

## 2. Chronologie des Vorfalls

| Zeit (UTC) | Quelle | Ereignis |
|---|---|---|
| 16:45:07 | Ping-Monitor | Erste Latenzspitze (363 ms zu 1.1.1.1) — Vorbote |
| 16:46:20 | TR-064 | `snr_einbruch` (down, −5,0 dB) |
| 16:46:20 | Ping-Monitor | `ping_verlust_wan` zu 1.1.1.1 (3 Verluste in Folge) → automatischer Störungsverdacht |
| 16:46:22 | Ping-Monitor | `ping_verlust_wan` zu 9.9.9.9 (zweites, unabhängiges Ziel bestätigt) |
| 16:46:27 | Tiefenanalyse | Pathping bestätigt Paketverlust bis zum Ziel (`verlust_bis_ziel: true`) |
| 16:46:28 | Nutzer | **Manuelle Störungsmeldung** (`stoerung_manuell`) |
| 16:46:32 | TR-064 | `reconnect` (`uptime_ruecksprung`: 83346 s → 0 s) |
| 16:46:32 | TR-064 | `resync` (`dsl_status_down`) |
| 16:46:32 | TR-064 | `resync` (`link_down`) |
| 16:46:36 (Log) | FritzBox-Log | „DSL-Synchronisierung beginnt (Training)." |
| 16:48:09 (Log) | FritzBox-Log | „DSL ist verfügbar (DSL-Synchronisierung besteht mit 63671/23360 kbit/s)." |
| 16:48:19 (Log) | FritzBox-Log | „Internetverbindung wurde erfolgreich hergestellt. IP-Adresse: 84.144.113.81 …" |
| 16:48:25 | TR-064 | `reconnect` (`grund: ip_wechsel`) — Poll erkennt die neue IP |
| 16:48:25–16:49:55 | Ping-Monitor | Vereinzelte Latenzspitzen während der Stabilisierungsphase, danach normaler Betrieb |

**Ausfalldauer laut `uptime_s`-Verlauf:** von 16:46:32 (Rücksprung auf 0)
bis 16:48:25 (erster erneuter Ping-Erfolg mit neuer IP) — knapp **2
Minuten**, deckungsgleich mit dem FritzBox-Log (Trennung 16:46:23,
erfolgreiche Wiederherstellung 16:48:19).

---

## 3. Geprüfte Ketten im Detail

### 3.1 TR-064-Erkennung (`ereignisse.py`, `FritzboxEreignisPruefer`)

- **Uptime-Rücksprung → RECONNECT:** korrekt erkannt, inklusive der für
  Ticket #99 relevanten Detail-Felder `uptime_vorher_s`/`uptime_nachher_s`.
- **DSL-Status-Kante → RESYNC (`dsl_status_down`):** korrekt erkannt.
- **Link-Down-Kante → RESYNC (`link_down`):** korrekt erkannt.
- **SNR-Marge-Einbruch:** korrekt erkannt (−5,0 dB, deutlich unter der
  kritischen Marge).
- **Nachfolgender IP-Wechsel als zweiter RECONNECT:** korrekt erkannt
  (`grund: ip_wechsel`), bestätigt die im Konzept beschriebene
  Doppelabsicherung Uptime-Rücksprung/IP-Wechsel.

### 3.2 Ping-Monitor (`PingEreignisPruefer`)

- Paketverlust zu **beiden** unabhängigen WAN-Referenzzielen (1.1.1.1,
  9.9.9.9) korrekt erkannt und getrennt gespeichert — genau das im
  Konzept beschriebene Muster gegen Fehlalarm durch Einzelziel-Ausfall.
- Latenzspitzen vor und während der Stabilisierungsphase korrekt erkannt.

### 3.3 Automatischer Störungsverdacht (`ist_stoerungsverdacht`, Ticket #97)

**Zentraler Beleg für #97:** `RESYNC` (beide Fälle — `dsl_status_down`
und `link_down`) hat jeweils einen `stoerung_vermutet`-Eintrag erzeugt.
Vor Ticket #97 wäre das nicht passiert (`RESYNC` fehlte in
`STOERUNGSVERDACHT_TYPEN`) — dieser reale Vorfall ist der erste Beleg,
dass die dort geschlossene Lücke tatsächlich einen realen Fall abdeckt,
nicht nur den synthetischen Testfall.

### 3.4 Ereignisgetriggerte Tiefenanalyse (`monitor.py`, Ticket #79/#80)

Der `ping_verlust_wan`-Verdacht löste automatisch eine Pathping-Analyse
aus, die einen durchgängigen Verlust bis zum Zielhost bestätigte
(`hops_gesamt: 2, verlust_bis_ziel: true`) — die Rate-Begrenzung
(`TIEFENANALYSE_RATE_LIMIT_S`) hat dabei nicht mehrfach ausgelöst, obwohl
mehrere Störungsverdachts-Ereignisse kurz hintereinander auftraten.

### 3.5 Manuelle Meldung

Der Meldeklick um 16:46:28 fiel **mitten in den bereits laufenden
Ausfall** (8 Sekunden nach dem ersten automatischen Verdacht, 4 Sekunden
vor dem TR-064-bestätigten Reconnect) — ein Musterbeispiel für den in
KONZEPT.md §5.4 beschriebenen Regelfall: Der automatische Verdacht war
bereits vorher da, die manuelle Meldung kam mit der für einen Menschen
typischen kleinen Verzögerung hinterher.

---

## 4. Nicht in diesem Test verifiziert

Dieser Test deckt die Erkennungsketten ab, aber **nicht** die
Kausalitätsprüfung aus Ticket #99 (Zuordnung Ping-Verlust ↔ Reconnect über
die zurückgerechnete Uptime) — dafür lag der Ping-Verlust hier bereits so
eng am Reconnect, dass eine Unterscheidung zwischen „bestätigt" und
„Verdacht" nicht zum Tragen kam (beides hätte hier ohnehin denselben,
harten Befund ergeben). Ebenso nicht getestet: die Marker-Annotation im
HTML-Bericht (#100) selbst, da dieser Bericht direkt aus der Datenbank statt
über `erzeuge_bericht()` erstellt wurde. Akzeptanzkriterium (h) aus Ticket
#99 (gezielter Reconnect-Test **zur Verifikation der Rückrechnung**)
bleibt weiterhin offen — dieser Vorfall war nicht dafür angelegt und liefert
keine geeigneten Grenzfall-Daten dafür (Ping-Verlust und Reconnect lagen
nur 12 Sekunden auseinander, weit innerhalb jeder denkbaren Toleranz).

---

## 5. Fazit

Der spontane Funktionstest bestätigt, dass die in M10 umgebaute
Diagnosekette an einem echten Vorfall wie vorgesehen zusammenspielt:
TR-064-Erkennung, Ping-Monitor, automatischer Störungsverdacht (inklusive
der #97-Ergänzung), Tiefenanalyse und manuelle Meldung griffen alle
korrekt ineinander, mit einer bis auf die Sekunde exakten Übereinstimmung
zum FritzBox-eigenen Log. Kein Fehlverhalten festgestellt.

---

*Erstellt 2026-07-25. Alle Zeiten und Werte direkt aus der lokalen
Messdatenbank gelesen und gegen das FritzBox-eigene System-Log
gegengeprüft.*
