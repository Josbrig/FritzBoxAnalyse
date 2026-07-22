# Verbindungsdiagnose: Soll-Ist-Vergleich (umgesetzt vs. Konzept)

**Stand:** 2026-07-22
**Zweck:** Gegenüberstellung dessen, was das Tool **heute tatsächlich erhebt**
(am Code verifiziert, nicht aus dem Gedächtnis), und dessen, was der
[`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md)
als möglich beschreibt, aber **noch nicht umgesetzt** ist. Grundlage für die
Priorisierung von Folge-Tickets.

**Verifikationsbasis (Ist-Stand):** `monitor.py` (erhobene Messwerte/Ereignisse),
`fritzbox.py` (genutzte TR-064-Actions/Felder), `ereignisse.py` (Ableitungs-
logik), `speicher.py` (`EreignisTyp`), Stand `main` @ 2026-07-22. Wo eine Action
zwar aufgerufen wird, aber nur ein Teil ihrer Felder genutzt wird, ist das
ausdrücklich vermerkt — das ist der wichtigste „Halb-umgesetzt"-Fall.

**Legende Status:**
- **✅ umgesetzt** — wird real erhoben/ausgewertet.
- **🟡 teilweise** — Datenquelle wird bereits abgefragt, aber nicht (voll)
  ausgewertet/gespeichert.
- **❌ offen** — im Konzept beschrieben, im Tool nicht vorhanden.

**Legende Machbarkeit** (aus dem Konzept übernommen): A direkt / B mit Aufwand /
C situativ / D grenzwertig.

---

## 1. Abschnitt A — Windows-PC selbst

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| ICMP-Ping-Monitor gegen mehrere Ziele (§2.3) | ✅ umgesetzt | A | `monitor.py` pingt 3 Ziele (FritzBox, 1.1.1.1, 9.9.9.9) alle 2 s, speichert `rtt_ms` je Ziel; Ereignisse `ping_verlust_wan/lan`, `latenzspitze`. |
| Viertes Referenzziel „hinter dem Provider" (§2.3) | ❌ offen | B | Zur Trennung Leitung/Provider-Netz; erfordert nur ein weiteres Ping-Ziel. |
| NIC-Statistik / Discard-Zähler (§2.1) | ❌ offen | A | `Get-NetAdapterStatistics`; schließt den PC als Verlustquelle aus. |
| TCP-Retransmit-/Fehlerstatistik (§2.2) | ❌ offen | B | `netstat -s` / TCP-MIB, Delta-Bildung. |
| DNS-Auflösungsdiagnose (§2.5) | ❌ offen | B | `Resolve-DnsName` mit Zeitmessung. |
| Windows-Ereignisprotokoll (NIC/WLAN-Events) (§2.6) | ❌ offen | B | `Get-WinEvent`; unabhängige Zweitquelle für Link-Verluste. |
| NIC-Energiesparen als Fehlerquelle erkennen (§2.7) | ❌ offen | C | `Get-NetAdapterPowerManagement`. |
| Tiefen-Paketspur `netsh trace` (§2.8) | ❌ offen | C | Nur als manuell ausgelöste Tiefendiagnose; [AKTIVIEREND]. |

## 2. Abschnitt B — Heimnetz-Strecke PC ↔ FritzBox

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| Ping gegen FritzBox als LAN-Referenz (§3.1) | ✅ umgesetzt | A | Teil des 3-Ziel-Ping; `ping_verlust_lan` vorhanden. |
| WLAN-Qualität am PC (§3.2) | ❌ offen | A | `netsh wlan show interfaces` (Signal/Rate/Kanal). Nur relevant, wenn Ziel-PC per WLAN hängt (#8 offen). |
| WLAN-Sicht von der FritzBox (§3.3) | ❌ offen | B | `WLANConfiguration/GetStatistics` etc. (Actions real belegt vorhanden). |
| Powerline-/Homeplug-Diagnose (§3.4) | ❌ offen | C | `X_AVM-DE_Homeplug1` (real belegt, aktuell 0 Geräte). |
| Ethernet-Link-Qualität über FritzBox (§3.5) | ❌ offen | C | `LANEthernetInterfaceConfig1/GetStatistics`. |

## 3. Abschnitt C — die FritzBox als Gerät

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| Herzschlag/Erreichbarkeit des Poll-Threads (§4.1) | 🟡 teilweise | A | `poll_erfolg` (1.0/0.0) wird geschrieben (#54), **aber** der Thread kann sterben und meldet dann gar nichts → **Ticket #65 „Sofort" offen**. Erst nach #65 wirklich „✅". |
| Box-Uptime als Reboot-Detektor (§4.2) | ✅ umgesetzt | A | `GetStatusInfo/NewUptime` gelesen, Uptime-Rücksprung ⇒ `reconnect`. |
| Geräte-Grunddaten/Modellerkennung (§4.3) | 🟡 teilweise | A | Modell/FritzOS werden beim Einrichten erkannt; `DeviceInfo1/GetInfo` wird im Dauerbetrieb **nicht** periodisch für Geräte-Uptime genutzt. |
| **FritzBox-Ereignisprotokoll via TR-064 (§4.4)** | ❌ offen | A | `DeviceInfo1/GetDeviceLog` (real belegt). **Schlüssel-Lücke:** autoritative Zweitquelle, hätte den #65-Vorfall belegt. |
| Live-Online-Monitor (Durchsatz/QoS) (§4.5) | ❌ offen | B | `X_AVM-DE_GetOnlineMonitor` (real belegt). Trennt „überlastet" von „ausgefallen". |

## 4. Abschnitt D — die Zugangsleitung (DSL/Kabel)

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| Sync-Raten (down/up) (§5.1 Teil) | ✅ umgesetzt | A | `GetInfo/NewDownstreamCurrRate`+`NewUpstreamCurrRate` gespeichert; Ratenänderung ⇒ `resync`. |
| **SNR-Marge (Störabstand) auswerten (§5.1)** | 🟡 teilweise | A | **`GetInfo` wird bereits aufgerufen, liefert `NewDownstream/UpstreamNoiseMargin` mit — wird aber nicht gelesen/gespeichert.** Kernmesswert der Projekt-Hypothese, kommt gratis mit. Höchste Priorität. |
| **Dämpfung (Attenuation) auswerten (§5.1)** | 🟡 teilweise | A | Wie SNR: `NewDownstream/UpstreamAttenuation` liegen in derselben Antwort, ungenutzt. |
| Sendeleistung / Max-Rate / DataPath (§5.1) | 🟡 teilweise | A | `NewUpstream/DownstreamPower`, `New…MaxRate`, `NewDataPath` (Fast/Interleaved) — alle in `GetInfo`, ungenutzt. |
| CRC-/FEC-Fehlerzähler-Bursts (§5.2) | ✅ umgesetzt | A | `GetStatisticsTotal/NewCRCErrors`+`NewFECErrors`, Delta ⇒ `fehlerburst`. FEC-als-Frühwarnung (§5.2) noch nicht separat ausgewertet. |
| Resync-/Reconnect-Erkennung (§5.3) | ✅ umgesetzt | A | Über Uptime-Rücksprung, Ratenänderung, DSL-Status-Down, Link-Down. |
| DOCSIS-Werte bei Kabel (§5.4) | ❌ offen | D | Über TR-064 praktisch nicht erreichbar — ehrlich benannte Grenze, kein Umsetzungskandidat. |

## 5. Abschnitt E — Provider, Backbone, Routing, DNS

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| Öffentliche IP erheben (§6.2 Teil) | ✅ umgesetzt | A | `GetExternalIPAddress`; IP-Wechsel ⇒ `reconnect`-Bestätigung. Im Bericht maskiert. |
| DS-Lite/CG-NAT-Status (§6.1) | ❌ offen | A | `X_AVM_DE_GetDsliteStatus` (real belegt: hier `False`). Für Zielanschluss relevant. |
| Öffentliche-IP-vs-WAN-IP-Gegenprobe (§6.2) | ❌ offen | B | Braucht externe IP-Quelle → **Ansagepflicht**. §6.1 löst dieselbe Frage lokal. |
| Pfad-/Hop-Analyse ins Provider-Netz (§6.3) | ❌ offen | B | `pathping`/`tracert`, ausgelöste Tiefenanalyse. |
| Provider-Kennung & Anschlussart (§6.4) | 🟡 teilweise | B | `NewWANAccessType` (DSL/Kabel) beim Einrichten genutzt; `X_AVM-DE_GetActiveProvider` nicht. |
| DNS-Reaktivität gegen Provider-Resolver (§6.5) | ❌ offen | B | Siehe §2.5, gegen Provider-DNS (real belegt auslesbar). |
| Backbone-Sicht via Looking Glass/RIPE Atlas (§6.6) | ❌ offen | D | Externe Dienste → nur manueller Hinweis, keine Auto-Funktion. |

## 6. Abschnitt F — die Gegenstelle (Zielserver)

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| Mehrere Referenzziele vergleichen (§7.1) | 🟡 teilweise | A | 3 Ping-Ziele vorhanden, aber kein Ziel **nah am fraglichen Zielhost**; Server-vs-Pfad-Trennung fehlt. |
| TCP-Port-Reachability des Ziels (§7.2) | ❌ offen | B | `Test-NetConnection -Port`; „Host pingbar, Dienst tot". |
| NAT-Typ via STUN (§7.3) | ❌ offen | B | Zweite Projekt-Hypothese (NAT-Ebene). Externe Server → **Ansagepflicht**. |
| Portfreigaben/UPnP-Mappings auslesen (§7.3) | ❌ offen | B | `GetPortMappingNumberOfEntries`/`GetGenericPortMappingEntry` (real belegt vorhanden), lokal/lesend. |
| Server-Status über offizielle Quellen (§7.4) | ❌ offen | C | Betreiber-Statusseite → externe Anfrage, Ansagepflicht. |

## 7. Abschnitt-übergreifende / nicht offensichtliche Ursachen

| Methode (Konzept §) | Status | Machbarkeit | Anmerkung zum Ist-Stand |
|---|---|---|---|
| IPv6-PMTUD-Blackhole (§8.1) | ❌ offen | B | `ping -f -l <size>` IPv4 vs. IPv6; passt auffällig zum Vorfall-Muster. |
| Happy-Eyeballs-/IPv6-Fallback (§8.2) | ❌ offen | C | Getrennte v4/v6-Reachability zum selben Ziel. Box läuft real Dual-Stack. |
| WLAN-DFS-Radar-Zwangswechsel (§8.3) | ❌ offen | C | Box-Kanal überwachen (`X_AVM-DE_GetWLANExtInfo`). |
| Doppel-NAT im Heimnetz (§8.4) | ❌ offen | B | Hop-Zählung im Heimnetz. |
| MAC-/Treiber-/Firmware-Aussetzer (§8.5) | ❌ offen | C | Win-Ereignisprotokoll + NIC-Zähler (§2.6/2.1). |
| Zeit-/Uhr-Drift als Mess-Störquelle (§8.6) | 🟡 teilweise | B | Intern konsequent UTC (✅); **eindeutige Zeitzonen-Kennzeichnung in der Anzeige** noch nicht durchgängig (führte in dieser Session beinahe zur Fehldeutung). |

---

## 8. Verdichtete Bilanz

**Bereits solide abgedeckt (Ist):**
- Ping-Monitor gegen 3 Ziele inkl. LAN-Referenz (Kern-Lokalisierung Haus vs. außen).
- DSL-Sync-Raten, CRC/FEC-Fehlerburst, Resync/Reconnect, öffentliche IP, Link-Status.
- Herzschlag `poll_erfolg` — **aber mit der gravierenden Lücke aus #65** (Thread-Tod).

**Größte Lücken mit bestem Nutzen/Aufwand (offen, Machbarkeit A):**
1. **SNR-Marge + Dämpfung + DataPath** (§5.1) — Daten kommen bereits mit `GetInfo`, nur nicht gelesen. Direkter Beleg der Kern-Hypothese.
2. **FritzBox-Ereignisprotokoll** (§4.4) — autoritative Zweitquelle über TR-064.
3. **Poll-Thread-Robustheit** (§4.1 / Ticket #65) — Voraussetzung für Verlässlichkeit überhaupt.
4. **DS-Lite/CG-NAT-Status** (§6.1) — klärt die zweite Projekt-Hypothese, lokal/lesend.
5. **NIC-/TCP-Fehlerzähler + Windows-Ereignisprotokoll** (§2.1/2.2/2.6) — schließt den PC sauber aus, unabhängige Zweitquelle.

**Zahlenüberblick** (Methoden im Katalog, grob): von rund 30 gelisteten
Einzelmethoden sind **6 voll umgesetzt**, **7 teilweise** (Datenquelle da, Auswertung
fehlt) und der Rest **offen**. Die „teilweise"-Fälle — allen voran SNR-Marge — sind
die günstigsten Gewinne, weil die Abfrage bereits läuft.

> Hinweis: Diese Bilanz ist eine Momentaufnahme des Codes auf `main` @ 2026-07-22
> und muss nach jedem umgesetzten Diagnose-Ticket aktualisiert werden.
