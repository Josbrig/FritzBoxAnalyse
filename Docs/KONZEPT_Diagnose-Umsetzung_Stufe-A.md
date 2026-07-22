# Umsetzungskonzept Stufe A — direkt umsetzbare Diagnosemethoden

**Stand:** 2026-07-22
**Reihenfolge:** Stufe **A** (dieses Dokument) → [B](KONZEPT_Diagnose-Umsetzung_Stufe-B.md)
→ [C](KONZEPT_Diagnose-Umsetzung_Stufe-C.md) → [D](KONZEPT_Diagnose-Umsetzung_Stufe-D.md).
**Grundlage:** [`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md)
(alle Methoden + Bewertung) und [`Verbindungsdiagnose_Soll-Ist-Vergleich.md`](Verbindungsdiagnose_Soll-Ist-Vergleich.md)
(Ist-Stand).
**Detailtiefe:** Architektur, Reihenfolge, Abhängigkeiten, offene Entscheidungen
(Nutzervorgabe 2026-07-22). Die feindetaillierte Bauanleitung entsteht je Methode
erst im zugehörigen Redmine-Ticket; dieses Dokument legt **keine** Tickets an.

> **Ziel Stufe A:** alle im Katalog mit Machbarkeit **A** bewerteten Methoden
> umsetzen. Das sind die höchsten Nutzen/Aufwand-Gewinne, überwiegend rein
> lesend, und mehrere davon „teilweise" (Datenquelle wird bereits abgefragt,
> Auswertung fehlt).

---

## 0. Warum A zuerst und was A gemeinsam hat

Die A-Methoden teilen drei Eigenschaften, die sie als erste Stufe qualifizieren:

1. **Kein neues Architekturkonzept nötig** — sie fügen sich in die bestehenden
   drei Poll-Threads (`fritzbox`/`ping`/`spiel`) und das generische
   Messmodell (`messung(quelle, metrik, wert)`) ein. Dieses Schema erlaubt
   **neue Messwerte ohne DB-Migration** — ein zentraler Vorteil, den Stufe A
   voll ausnutzt.
2. **Überwiegend „teilweise umgesetzt"** — die Abfrage läuft schon, es fehlt nur
   Auslesen/Speichern/Auswerten. Minimales Risiko, maximaler Ertrag.
3. **Direkter Beitrag zur Kernfrage** (KONZEPT.md §1) — SNR-Marge, Ereignis-
   protokoll und Poll-Robustheit sind genau die Werkzeuge, die den Vorfall-
   Vorfall physikalisch belegen bzw. überhaupt erst verlässlich messbar machen.

**Enthaltene A-Methoden** (aus dem Soll-Ist-Vergleich):
- §4.1 Poll-Thread-Robustheit (= Ticket #65, „Sofort") — **Fundament**
- §5.1 SNR-Marge, Dämpfung, Sendeleistung, DataPath auswerten
- §4.4 FritzBox-Ereignisprotokoll via TR-064
- §6.1 DS-Lite/CG-NAT-Status
- §4.3 Geräte-Grunddaten periodisch (Geräte-Uptime)
- §2.1 NIC-Statistik / Discard-Zähler
- §3.2 WLAN-Qualität am PC
- §2.3-Erweiterung: viertes Ping-Referenzziel „hinter dem Provider"
- §7.1-Ansatz: Referenzziel nah am fraglichen Zielhost (Server-vs-Pfad-Trennung)

---

## 1. Fundament zuerst: Poll-Thread-Robustheit (§4.1 / Ticket #65)

**Muss vor allem anderen kommen.** Solange der FritzBox-Poll-Thread bei einer
unerwarteten Exception lautlos sterben kann (belegt im Vorfall 2026-07-22),
sind **alle** neuen FritzBox-Messwerte dieser Stufe wertlos — sie würden im
selben Moment mitsterben.

**Architektureingriff (`monitor.py`):**
- Jede Thread-Schleife (`_fritzbox_schleife`, `_ping_schleife`,
  `_anwendungs_schleife`) bekommt einen **äußeren Auffang** gegen *jede* Exception,
  sodass ein einzelner fehlgeschlagener Durchlauf `poll_erfolg=0.0` schreibt und
  die Schleife weiterläuft, statt den Thread zu beenden.
- **Zweite Verteidigungslinie:** ein leichtgewichtiger Watchdog (im
  `laufen_bis_abbruch`-Loop oder eigener Timer), der erkennt, wenn ein Thread
  über mehrere erwartete Intervalle keinen Datensatz geschrieben hat, und dann
  (a) es sichtbar meldet und (b) den Thread neu startet.

**Offene Entscheidung:** Watchdog als eigener Thread vs. Prüfung im bestehenden
Haupt-Loop. Empfehlung: im Haupt-Loop (kein weiterer Thread, einfacher).

**Abnahme:** ein erzwungener Fehler (FritzBox während Poll nicht erreichbar,
Stromausfall-Simulation) führt zu lückenlosen `poll_erfolg=0.0`-Einträgen, nicht
zu Stille; nach Wiederkehr läuft der Thread ohne Neustart der App weiter.

---

## 2. Der größte Einzelgewinn: DSL-Leitungsphysik auswerten (§5.1)

**Kernpunkt:** `WANDSLInterfaceConfig1/GetInfo` wird **bereits aufgerufen**
(`fritzbox.py::dsl_zustand`), das Tool liest daraus nur die Sync-Rate. Alle
folgenden Felder kommen **ohne Zusatzabfrage** mit und sind ungenutzt:

| Feld (roh) | Bedeutung | Einheit |
|---|---|---|
| `NewDownstreamNoiseMargin` / `NewUpstreamNoiseMargin` | **SNR-Marge (Störabstand)** | 1/10 dB |
| `NewDownstreamAttenuation` / `NewUpstreamAttenuation` | Dämpfung | 1/10 dB |
| `NewDownstreamPower` / `NewUpstreamPower` | Sendeleistung | 1/10 dBm |
| `NewUpstreamMaxRate` / `NewDownstreamMaxRate` | max. mögliche Rate (Reserve) | kbit/s |
| `NewDataPath` | Latenzpfad Fast/Interleaved | Text |

**Architektur:**
- `fritzbox.py`: `DslZustand`-Dataclass um die neuen Felder erweitern;
  `dsl_zustand()` liest sie mit (dieselbe `GetInfo`-Antwort, `× 0.1` für die
  dB-Werte). Kabel-/None-Fälle wie bisher defensiv.
- `monitor.py::_messwerte_speichern`: neue Metriken schreiben
  (`snr_margin_down_db`, `snr_margin_up_db`, `attenuation_down_db`, …,
  `datapath`). Passt ins generische Messmodell — **keine Schema-Migration.**
- `ereignisse.py`: neue Ableitung **„SNR-Marge-Einbruch"** — fällt die Marge
  unter einen Schwellwert (Startwert z. B. 6 dB, konfigurierbar) oder um einen
  relevanten Betrag gegenüber dem Tagesmittel, ist das das **direkte
  physikalische Vorzeichen** eines drohenden Resync. Neuer `EreignisTyp` (z. B.
  `SNR_EINBRUCH`) — Schema-Erweiterung der Enum, keine DB-Änderung.

**Bericht (`bericht.py`):** die SNR-Marge über die Zeit ist der ideale zweite
Qualitätsgraph neben der Ping-Kurve (die Infrastruktur dafür existiert seit
Ticket #52/#56/#63). Ein Margen-Einbruch **exakt zum Vorfall-Zeitpunkt** ist der
stärkste denkbare Beleg für „Leitung war die Ursache".

**Aussagekraft/Kernfrage:** höchste. Beantwortet §1 physikalisch statt nur über
Ping-Symptome.

---

## 3. Autoritative Zweitquelle: FritzBox-Ereignisprotokoll (§4.4)

**Kernpunkt:** `DeviceInfo1/GetDeviceLog` (real belegt) liefert die von der Box
selbst geführte Ereignischronik im Klartext — inklusive der Ereignisse, die die
eigene Ableitung verpassen kann (der #65-Vorfall stand dort korrekt drin).

**Architektur:**
- `fritzbox.py`: neue Methode `ereignisprotokoll()` → `GetDeviceLog`, liefert die
  Rohzeilen. Robust gegen fehlende Action (ältere FritzOS).
- **Neuer, langsamer Poll-Zweig** (z. B. alle 60 s, nicht im 10-s-Takt — das Log
  ändert sich selten): liest das Log, erkennt **neue** Zeilen seit dem letzten
  Abruf (Marker/Hash-Vergleich, analog zum Ereignislisten-Marker aus Ticket #50)
  und legt relevante Zeilen als eigene Ereignisse/Messwerte ab.
- **Parsing-Strategie:** Muster-Erkennung für die relevanten deutschen Klartext-
  Meldungen („Internetverbindung … hergestellt/getrennt", „DSL … synchronisiert",
  „IPv6-Präfix …"). Bewusst tolerant: unbekannte Zeilen werden gezählt, nicht
  verworfen.
- **Datenschutz:** Log-Zeilen können IPs/Präfixe enthalten → im Bericht maskieren
  (wie öffentliche IP, KONZEPT.md §4). Keine Roh-Logzeilen mit IP in die DB ohne
  Maskierung.

**Abhängigkeit:** ergänzt/validiert die bestehende Ableitung (§5.3). Bewusst als
**Zweitquelle**, die die eigene Messung bestätigt — nicht als Ersatz (die eigene
10-s-Messung ist feiner als das Log).

**Offene Entscheidung:** Log-Ereignisse als eigener `quelle="fritzbox_log"`-Strang
vs. Einspeisung in die bestehenden `EreignisTyp`. Empfehlung: eigener Strang, um
„selbst gemessen" von „laut Box-Log" unterscheidbar zu halten (Ehrlichkeit).

---

## 4. Zweite Projekt-Hypothese lokal klären: DS-Lite/CG-NAT (§6.1)

**Kernpunkt:** `WANCommonIFC1/X_AVM_DE_GetDsliteStatus` (real belegt: hier
`False`) beantwortet **lokal und lesend**, ob der Anschluss hinter Carrier-NAT
sitzt — die zweite große Hypothese aus §1 (NAT-Ebene statt Leitung).

**Architektur:**
- `fritzbox.py`: `dslite_status()` → bool. Einmalig beim Start + gelegentlich
  (ändert sich fast nie), als Messwert `dslite_aktiv` (1.0/0.0).
- **Bericht:** eine klare Zeile „Anschlusstyp: Dual-Stack / DS-Lite (CG-NAT)".
  Bei CG-NAT ändert das die Handlungsempfehlung fundamental (Dual-Stack beim
  Provider beantragen statt Leitung reklamieren).
- Ergänzend `X_GetDNSServers` / `GetAddonInfos` (real belegt) für die genutzten
  DNS-Server im Bericht.

**Aufwand:** minimal (eine Action, ein Bool). Hohe diagnostische Trennschärfe.

---

## 5. PC als Fehlerquelle ausschließen (§2.1, §3.2)

Damit „das Internet ist weg" nicht fälschlich der Leitung angelastet wird,
obwohl der PC selbst das Problem ist.

**§2.1 NIC-Statistik / Discard-Zähler:**
- **Neuer PC-Mess-Strang** (kann im Ping-Thread mitlaufen oder eigener
  langsamer Thread): `Get-NetAdapterStatistics` via PowerShell/`subprocess`
  liefert Discard-/Fehlerzähler; Delta-Bildung analog CRC/FEC.
- Messwerte `nic_rx_discards`, `nic_tx_discards`; Ereignis bei sprunghaftem
  Anstieg.

**§3.2 WLAN-Qualität am PC:**
- `netsh wlan show interfaces` parsen (Signal %, Rate, Kanal, Status).
- **Nur aktiv, wenn der Mess-PC per WLAN hängt** — automatisch erkennen (kein
  WLAN-Interface aktiv ⇒ Strang inaktiv, keine Fehlermeldung). Für den jeweiligen Anschluss
  hängt die Relevanz an #8 (WLAN vs. LAN unbekannt).
- Messwerte `wlan_signal_pct`, `wlan_rate_mbps`; Ereignis bei Signaleinbruch
  oder Kanalwechsel (Letzteres greift DFS-Thema aus §8.3 vor).

**Architektur-Hinweis:** beide brauchen einen **PC-seitigen Mess-Kanal**, den es
bisher nicht gibt (nur Ping nutzt `ping.exe`). Empfehlung: ein gemeinsamer,
langsamer „System-Poll"-Thread (z. B. 10-30 s) für alle PowerShell/`netsh`-
basierten Windows-Abfragen dieser und späterer Stufen — **einmal sauber
angelegt, von B/C mitbenutzt.** Das ist die wichtigste architektonische Weiche
dieser Stufe.

---

## 6. Ping-Topologie schärfen (§2.3-Erweiterung, §7.1-Ansatz)

- **Viertes Referenzziel „erster Hop hinter dem Provider":** trennt Leitung
  (D) von Provider-Zugangsnetz (E). Der erste Nicht-Privat-Hop lässt sich einmal
  per `tracert` ermitteln und dann als festes viertes Ping-Ziel führen.
- **Referenzziel nah am fraglichen Zielhost:** trennt „Pfad zum Server kaputt" von
  „Server selbst kaputt" (§7.1). Erfordert Kenntnis eines stabilen Hosts in der
  Ziel-Region/AS.
- **Architektur:** rein additiv — die Ping-Schleife iteriert bereits über eine
  Ziel-Liste; es kommen Ziele hinzu. Konfigurierbar in `konfig.py`.

**Offene Entscheidung:** die beiden Zusatzziele sind sinnvoll erst final
bestimmbar, wenn der reale Ziel-/Provider-Pfad am jeweiligen Anschluss bekannt ist
(#8/#35/#36). Bis dahin generische Platzhalter (z. B. Telekom-Backbone-Hop).

---

## 7. Umsetzungsreihenfolge innerhalb Stufe A

```
1. Poll-Thread-Robustheit (§4.1, #65)      ← Fundament, blockiert den Rest
2. DSL-Leitungsphysik SNR/Dämpfung (§5.1)   ← größter Einzelgewinn, kein neuer Kanal
3. DS-Lite-Status (§6.1)                     ← minimal, hohe Trennschärfe
4. FritzBox-Ereignisprotokoll (§4.4)         ← Zweitquelle, neuer langsamer Zweig
5. System-Poll-Kanal + NIC-Statistik (§2.1)  ← neue Architektur-Weiche
6. WLAN-Qualität am PC (§3.2)                ← nutzt System-Poll-Kanal
7. Ping-Topologie (§2.3/§7.1)                ← additiv, teils #8-abhängig
8. Geräte-Uptime periodisch (§4.3)           ← klein, Reboot-vs-Reconnect schärfen
```

Begründung: 1 ist Voraussetzung. 2-4 sind reine FritzBox-Erweiterungen ohne
neuen Kanal (schnell, risikoarm). 5 legt den **PC-seitigen Mess-Kanal** an, den
6 und alle Windows-Methoden späterer Stufen brauchen — daher bewusst in A, auch
wenn nur NIC/WLAN ihn zuerst nutzen.

---

## 8. Was Stufe A für die Folgestufen bereitstellt

- **Robuste Thread-Infrastruktur** (§1) — B/C/D können neue Poll-Zweige ergänzen,
  ohne die Sterbe-Lücke zu erben.
- **Generisches Messmodell voll ausgereizt** — neue Metriken ohne Migration.
- **PC-seitiger System-Poll-Kanal** (§5) — Fundament für alle Windows-`netsh`/
  PowerShell-Methoden in B (TCP-Retransmit, DNS, Ereignisprotokoll) und C
  (NIC-Energiesparen, Pfadanalyse-Auslösung).
- **SNR-Zeitreihe + Log-Zweitquelle** — B/C bauen darauf Korrelationen (z. B.
  „SNR-Einbruch UND Windows-Link-Down gleichzeitig?").

**Nicht in A enthalten** (bewusst später): alles, was aktive Messungen erzeugt
(Traceroute-Auslösung, Speedtest), externe Dienste kontaktiert (STUN, Looking
Glass, Server-Status) oder tiefere Auswertung/Interpretation braucht — das ist
Gegenstand von B, C, D.
