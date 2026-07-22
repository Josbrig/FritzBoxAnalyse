# Konzept: Vollständiger Methodenkatalog zur Verbindungsdiagnose

**Stand:** 2026-07-22
**Autor:** Agent (im Auftrag Jörg Simbrig), auf Basis eigener Recherche + realer
Sondierung der FritzBox 7590 in Betrieb (FritzOS 8.25) und der laufenden
Produktions-Datenbank des Tools.
**Zweck:** Dieses Dokument sammelt — so vollständig und gründlich wie möglich —
**alle Methoden**, mit denen sich ein Verbindungsproblem auf dem Weg vom
Windows-PC (auf dem das Tool läuft) bis zu einem beliebigen Ziel im Internet
**erkennen, lokalisieren und benennen** lässt. Es ist bewusst methoden-
orientiert und ausführlich; es ist die Recherche- und Bewertungsgrundlage für
spätere Umsetzungs-Tickets, **nicht** selbst schon eine Implementierungs-
vorgabe. Die verbindliche fachliche Spezifikation des Tools bleibt
[`KONZEPT.md`](KONZEPT.md); dieses Dokument erweitert dessen §5 (Messlogik) um
die Breite der theoretisch verfügbaren Verfahren.

> **Verhältnis zur Kernfrage (KONZEPT.md §1):** Die eine Frage bleibt „Fällt zum
> Zeitpunkt eines beobachteten Verbindungsproblems die Verbindung aus — oder bleibt sie stabil?".
> Jede hier gelistete Methode wird danach bewertet, **wie stark sie zur
> Beantwortung dieser Frage beiträgt** und **welchen Abschnitt der Kette sie
> beleuchtet**. Breite Diagnose ist Mittel zum Zweck der Lokalisierung, nicht
> Selbstzweck.

---

## 0. Leseregeln für diesen Katalog

**Zwei Klassen von Methoden** (bewusste Entscheidung Jörg, 2026-07-22, um die
MVP-Leitplanke „reiner Lesezugriff, keine Änderungen an der FritzBox" aus
KONZEPT.md §3.2 nicht stillschweigend zu unterlaufen):

- **[LESEND]** — rein passiv/lesend, verändert nichts am System oder an der
  FritzBox. Darf im Normalbetrieb automatisch laufen.
- **[AKTIVIEREND]** — erfordert das Einschalten einer nicht-aktiven Funktion,
  das Auslösen einer aktiven Messung (z. B. ein Speedtest erzeugt Last), oder
  eine Konfigurationsänderung. **Nur nach ausdrücklicher Nutzerfreigabe** und
  mit klarer Ansage, was verändert/ausgelöst wird. Für aktivierende Methoden,
  die Daten an Dritte senden würden, gilt zusätzlich die Ansagepflicht aus
  CLAUDE.md.

**Machbarkeitsbewertung** je Methode in vier Stufen:

- **A — direkt umsetzbar:** Technik im Tool bereits vorhanden oder trivial
  ergänzbar, hohe Aussagekraft. Kandidat für zeitnahe Tickets.
- **B — umsetzbar mit Aufwand:** machbar, aber neuer Code/neue Abhängigkeit
  oder sorgfältige Fehlerbehandlung nötig.
- **C — eingeschränkt/situativ:** funktioniert nur unter Bedingungen, oder die
  Aussagekraft ist begrenzt (Grenzen ehrlich benannt).
- **D — grenzwertig/verworfen:** theoretisch möglich, aber Aufwand/Nutzen oder
  Risiko sprechen dagegen; hier dokumentiert, damit die Überlegung nicht später
  erneut angestellt werden muss.

**Belegstatus:** Wo eine Methode an der realen 7590 (192.168.178.1, FritzOS
8.25) am 2026-07-22 verifiziert wurde, steht **[real belegt]**. Wo sie nur
recherchiert wurde, steht **[recherchiert]**. Diese Trennung ist strikt (Gebot
3: Befund ≠ Hypothese).

---

## 1. Die Verbindungskette als Diagnose-Landkarte

Ein „Verbindungsproblem zu einem beliebigen Ziel im Internet" kann in **sechs
klar trennbaren Abschnitten** entstehen. Der einzige Weg, die Ursache zu
*lokalisieren* (nicht nur zu *bemerken*), ist, jeden Abschnitt einzeln zu
prüfen und den ersten auffälligen von innen nach außen zu finden:

```
[A] Windows-PC        (NIC, Treiber, TCP/IP-Stack, Energiesparen, lokale SW)
      │  LAN/WLAN/Powerline
[B] Heimnetz-Strecke  (Kabel, WLAN-Funkfeld/DFS, Powerline-Qualität)
      │
[C] FritzBox          (Gerät selbst: Last, Reboot, Dienste)
      │  DSL/Kabel-Anschlussleitung
[D] Zugangsleitung    (SNR-Marge, Dämpfung, CRC/FEC, Resync, Reconnect)
      │
[E] Provider/Backbone (PPPoE-Session, DS-Lite/CG-NAT, Routing, Peering, DNS)
      │
[F] Gegenstelle       (Zielserver erreichbar? NAT-Typ? Server-seitiges Problem?)
```

Die Projekt-Kernfrage aus §1 ist letztlich: **liegt der erste Fehler in
[C]/[D] (⇒ Leitung/Provider) oder erst in [E]/[F] (⇒ höhere Ebene,
NAT/Routing/Server)?** Alle folgenden Methoden ordnen sich einem dieser
Abschnitte zu.

---

## 2. Abschnitt A — Diagnose auf dem Windows-PC selbst

Ziel: ausschließen (oder nachweisen), dass das Problem im PC entsteht, bevor
überhaupt ein Paket das Gerät verlässt. Ein Problem hier würde jede Messung
„weiter draußen" verfälschen.

### 2.1 [LESEND] NIC-Statistik & Discard-/Fehlerzähler — **Bewertung A**
- **Erkennt:** Paketverluste/Verwerfungen direkt auf der Netzwerkkarte
  (Puffer-Überlauf, Treiberfehler), noch bevor das Paket auf die Leitung geht.
- **Technik:** PowerShell `Get-NetAdapterStatistics` (liefert u. a.
  `ReceivedDiscardedPackets`, `OutboundDiscardedPackets`) sowie
  `Get-NetAdapter | Select Name,ifOperStatus,LinkSpeed`. Ergänzend
  `netsh interface ipv4 show tcpstats` bzw. die Performance-Counter für
  Discard-Zähler [recherchiert, Microsoft Learn: „Diagnose Packet Loss"].
- **Aussagekraft:** hoch als *Ausschlusskriterium* („der PC verwirft nichts").
- **Machbarkeit:** trivial über `subprocess`-Aufruf oder `pywin32`/WMI; reine
  Zählerabfrage, ideal als periodischer Herzschlag-Zusatz.

### 2.2 [LESEND] TCP-Retransmit- & Fehlerstatistik — **Bewertung B**
- **Erkennt:** wie viele TCP-Segmente erneut gesendet werden mussten — ein
  guter Summenindikator für Paketverlust *irgendwo* auf dem Pfad (lokalisiert
  aber noch nicht *wo*).
- **Technik:** `netstat -s` / `Get-NetTCPConnection` + TCP-MIB-Zähler
  (`netsh interface ipv4 show tcpstats`) [recherchiert].
- **Aussagekraft:** mittel — steigende Retransmits über die Zeit sind ein
  starkes Frühwarnsignal, ohne selbst aktiv Last zu erzeugen.
- **Machbarkeit:** Parsing der Zähler nötig; Delta-Bildung über die Zeit
  analog zum bestehenden CRC/FEC-Delta-Muster in `ereignisse.py`.

### 2.3 [LESEND] ICMP-Ping-Monitor gegen mehrere Ziele — **Bewertung A (vorhanden)**
- **Erkennt:** Round-Trip-Zeit, Paketverlust, Jitter gegen definierte Ziele.
- **Technik:** bereits im Tool umgesetzt (`monitor.py`, `ping.exe`-Aufruf gegen
  FritzBox, 1.1.1.1, 9.9.9.9 — KONZEPT.md §5.2). **Real belegt** in der
  laufenden DB (2 s-Intervall, drei Ziele).
- **Aussagekraft:** hoch und schon Kern des Tools. Erweiterungsidee: **ein
  viertes Ziel „nahe, aber jenseits des Providers"** (z. B. der erste
  Backbone-Hop, s. §6) trennt „Leitung" von „Provider-Netz".
- **Grenze:** ICMP kann von Zwischenknoten depriorisiert werden; ein
  ICMP-Verlust ist nicht 1:1 ein Nutzdaten-Verlust. Diese Ehrlichkeit gehört
  in jede Auswertung.

### 2.4 [LESEND] Pfadanalyse: `pathping` / `tracert` / MTR-artig — **Bewertung B**
- **Erkennt:** *pro Hop* Latenz und Verlust — der wichtigste Einzelhebel, um zu
  sagen, **ab welchem Hop** es klemmt (Heimnetz? erster Provider-Router?
  Peering-Übergang?).
- **Technik:** Windows-`pathping -n <ziel>` liefert je Hop Verluststatistik
  (Default 100 Sonden/Hop) [recherchiert, mehrere Quellen]. Für kontinuierliches
  Bild MTR-Prinzip (WinMTR bzw. eigene Schleife über `tracert`-Hops).
- **Aussagekraft:** sehr hoch für die *Lokalisierung*.
- **Grenze [wichtig, recherchiert]:** `pathping`/`tracert` zeigen primär den
  **Vorwärtspfad**; die RTT-Rückläufer können einen anderen Weg nehmen
  (asymmetrisches Routing). Verlust an einem mittleren Hop kann bloße
  ICMP-Ratenbegrenzung dieses Routers sein, **nicht** echter Nutzdatenverlust —
  entscheidend ist Verlust, der ab einem Hop **bis zum Ziel durchgängig**
  bleibt. Diese Interpretationsregel muss das Tool kennen, sonst meldet es
  Fehlalarme.
- **Machbarkeit:** `pathping` dauert Minuten (nicht für 2 s-Takt); sinnvoll als
  **gezielt ausgelöste Tiefenanalyse** bei erkanntem Problem, nicht als
  Dauermessung. → passt zum „bei identifiziertem Problem genauer untersuchen"-
  Gedanken des Auftrags.

### 2.5 [LESEND] DNS-Auflösungsdiagnose — **Bewertung B**
- **Erkennt:** ob Namensauflösung langsam/fehlerhaft ist — ein oft übersehener
  „gefühlter Verbindungsabbruch", der gar kein Leitungsproblem ist.
- **Technik:** `Resolve-DnsName` mit Zeitmessung gegen den konfigurierten
  Resolver und einen Referenz-Resolver; Vergleich der Antwortzeiten.
- **Aussagekraft:** mittel; trennt „Internet weg" von „Namensauflösung weg".

### 2.6 [LESEND] Windows-Ereignisprotokoll (NIC-/WLAN-Events) — **Bewertung B**
- **Erkennt:** Treiber-Resets, Link-Down/Up der NIC, WLAN-Trennungen mit Grund
  — vom Betriebssystem selbst protokolliert, unabhängig von unserer Messung.
- **Technik:** `Get-WinEvent` auf Kanäle wie
  `Microsoft-Windows-NetworkProfile/Operational` und die WLAN-AutoConfig-Logs;
  `netsh wlan show wlanreport` erzeugt einen WLAN-Verbindungsverlaufsbericht.
- **Aussagekraft:** hoch als **unabhängige Zweitquelle** — „hat Windows selbst
  einen Link-Verlust zur exakt gleichen Zeit gesehen?" bestätigt oder entlastet
  unsere eigene Messung (deckt sich mit der CLAUDE.md-Regel „angezeigter
  Zustand gegen echte Systemrealität verifizieren").

### 2.7 [LESEND] NIC-Energiesparen als Fehlerquelle erkennen — **Bewertung C**
- **Erkennt:** ob die Netzwerkkarte per **NDIS Selective Suspend** / „Energie
  sparen"-Häkchen in einen Schlafzustand geht und dadurch Pakete/Verbindungen
  verliert [recherchiert, Microsoft Learn].
- **Technik:** Auslesen der Power-Management-Einstellung des Adapters
  (`Get-NetAdapterPowerManagement`), Korrelation von Aussetzern mit
  Idle-Phasen.
- **Aussagekraft:** situativ, aber ein realer „Abriss zu Beginn" könnte hier
  liegen (Karte war im Sparmodus, wacht verzögert auf).
- **[AKTIVIEREND]-Variante — Bewertung C:** das Energiesparen des Adapters
  *abschalten* (`Set-NetAdapterPowerManagement`/`Disable-NetAdapterPowerManagement`
  oder Registry) ist ein Systemeingriff → nur mit Nutzerfreigabe, klar als
  Änderung angesagt.

### 2.8 [AKTIVIEREND] Tiefen-Paketspur bei Bedarf — **Bewertung C**
- **Erkennt:** exakte Paket-für-Paket-Sicht in einem Problemfenster.
- **Technik:** `netsh trace start scenario=InternetClient` … `netsh trace stop`
  erzeugt eine ETL-Spur ohne Zusatzsoftware [recherchiert]. (Vollwertiges pcap
  via Npcap wäre eine externe Abhängigkeit — KONZEPT.md §3.2 lehnt pcap für V1
  bewusst ab.)
- **Aussagekraft:** sehr hoch, aber Datenmenge/Analyseaufwand hoch; als
  **manuell auslösbare Tiefendiagnose** im Ernstfall denkbar, nicht automatisch.
- **Datenschutz:** eine Paketspur enthält Verkehrsinhalte → strikt lokal, nie
  automatisch versenden (KONZEPT.md §2/§4).

---

## 3. Abschnitt B — die Heimnetz-Strecke PC ↔ FritzBox

Ziel: trennen, ob ein Problem schon **zwischen PC und FritzBox** entsteht
(WLAN-Funkloch, schlechtes Powerline, defektes Kabel) — das sähe von außen wie
ein „Internetproblem" aus, ist aber rein hausintern.

### 3.1 [LESEND] Ping gegen die FritzBox als LAN-Referenz — **Bewertung A (vorhanden)**
- **Erkennt:** Verlust/Latenz auf der reinen Hausstrecke. **Real belegt:** das
  Tool pingt `fritz.box` bereits als LAN-Referenz; im Stromausfall-Vorfall
  2026-07-22 war es genau dieser Ping (`ping_verlust_lan`), der die Lücke als
  Erstes markierte.
- **Kernlogik:** FritzBox-Ping schlecht **und** Internet-Ping schlecht ⇒
  Problem im Haus (B) oder in der Box (C). FritzBox-Ping gut, aber
  Internet-Ping schlecht ⇒ Problem ab der Leitung (D) nach außen. Dieser
  Vergleich ist bereits das schärfste Lokalisierungsmittel des Tools.

### 3.2 [LESEND] WLAN-Verbindungsqualität am PC — **Bewertung A**
- **Erkennt:** Signalstärke, Senderate, Kanal, Roaming-/Verbindungswechsel des
  PC-WLANs.
- **Technik:** `netsh wlan show interfaces` liefert u. a. `Signal` (%),
  `Receive/Transmit rate`, `Channel`, `BSSID`, `State` [recherchiert, mehrere
  Quellen]. Wiederholtes Abfragen macht Roaming/Signaleinbrüche sichtbar.
- **Aussagekraft:** hoch, **falls** der PC per WLAN hängt. Ein Signaleinbruch
  exakt zum Vorfall-Zeitpunkt verlagert die Ursache ins Funkfeld, nicht auf die
  Leitung. (Ob der überwachte PC WLAN oder LAN nutzt, ist über
  KONZEPT.md-Ticket #8 [MENSCH] noch zu klären — die Methode ist nur relevant,
  wenn WLAN.)

### 3.3 [LESEND] WLAN-Sicht von der FritzBox aus — **Bewertung B [real belegt]**
- **Erkennt:** dieselbe Funkstrecke aus Router-Perspektive — Fehlerraten,
  verbundene Geräte, Funkfeld-Statistik.
- **Technik (7590, real belegt):** `WLANConfiguration{1,2,3}` bietet u. a.
  `GetStatistics`, `GetPacketStatistics`,
  `X_AVM-DE_GetWLANConnectionInfo`, `GetGenericAssociatedDeviceInfo`
  (verbundene Geräte inkl. Signal/Speed). Die reinen Paketzähler lieferten im
  Test 0 (kein WLAN-Client aktiv) — die Actions **existieren** und sind
  abrufbar.
- **Aussagekraft:** ergänzt 3.2 um die Gegenseite; Fehler auf beiden Seiten
  bestätigen ein Funkproblem.

### 3.4 [LESEND] Powerline-/Homeplug-Diagnose über die FritzBox — **Bewertung C [real belegt]**
- **Erkennt:** ob Powerline-Adapter (falls im Einsatz) mit schlechter
  Datenrate/hoher Fehlerzahl arbeiten — eine klassische, schwer zu findende
  „mal ist's weg"-Ursache.
- **Technik (7590, real belegt):** `X_AVM-DE_Homeplug1` mit
  `GetNumberOfDeviceEntries` / `GetGenericDeviceEntry`. Im Test:
  `NewNumberOfEntries = 0` (aktuell kein Powerline im Netz).
- **Aussagekraft:** hoch **falls** Powerline genutzt wird; sonst leer.
- **Machbarkeit:** nur sinnvoll, wenn am Anschluss Powerline im Einsatz ist
  (über Ticket #8 zu klären).

### 3.5 [LESEND] Ethernet-Link-Qualität über die FritzBox — **Bewertung C [real belegt]**
- **Erkennt:** Fehler/Verwürfe auf den LAN-Ports der Box.
- **Technik (7590, real belegt):** `LANEthernetInterfaceConfig1/GetStatistics`
  (Bytes/Packets), `GetInfo`. Im Test lieferten die Zähler 0 (der Mess-PC hängt
  hier nicht am LAN der 7590) — Action vorhanden.
- **Grenze:** liefert Summen, keine feinen CRC-Fehler pro Port; begrenzte Tiefe.

---

## 4. Abschnitt C — die FritzBox als Gerät

Ziel: erkennen, ob die Box selbst der Ausfallpunkt ist (Reboot, Überlast,
Dienst-Neustart) — abzugrenzen vom Leitungsproblem dahinter.

### 4.1 [LESEND] Herzschlag/Erreichbarkeit des Poll-Threads — **Bewertung A (vorhanden, s. Ticket #65!)**
- **Erkennt:** ob die Box per TR-064 überhaupt antwortet. **Real belegt & aktuell
  kritisch:** Ticket #54 führte `poll_erfolg` ein; der Vorfall 2026-07-22 zeigte
  aber, dass der Poll-**Thread selbst sterben** kann und dann gar nichts mehr
  meldet (Ticket #65, „Sofort"). Diese Diagnose-Ebene ist also Voraussetzung
  für alle anderen FritzBox-Methoden und muss zuerst robust sein.

### 4.2 [LESEND] Box-Uptime als Reboot-Detektor — **Bewertung A (vorhanden)**
- **Erkennt:** einen Neustart/Stromausfall der Box (Uptime-Rücksprung).
- **Technik:** `WAN…Connection/GetStatusInfo → NewUptime` (WAN-Uptime) **real
  belegt**; ergänzend Geräte-Uptime über `DeviceInfo1/GetInfo`.
- **Hinweis:** die WAN-Uptime springt auch bei reinem PPP-Reconnect zurück,
  nicht nur bei Geräte-Reboot — beide über das Ereignisprotokoll (§4.4)
  unterscheidbar.

### 4.3 [LESEND] Geräte-Grunddaten & Modellerkennung — **Bewertung A [real belegt]**
- **Technik:** `DeviceInfo1/GetInfo` (Modell, FritzOS, Seriennummer, Uptime).
  Real belegt: Modell **FRITZ!Box 7590**, FritzOS **8.25** — beantwortet
  nebenbei einen Teil des [MENSCH]-Tickets #8 für **diesen** Testaufbau (das
  Zielgerät am jeweiligen Anschluss kann abweichen).

### 4.4 [LESEND] FritzBox-Ereignisprotokoll über TR-064 — **Bewertung A [real belegt] — Schlüsselfund**
- **Erkennt:** die **von der Box selbst geführte** Chronik aller relevanten
  Ereignisse: „Internetverbindung hergestellt/getrennt", DSL-Sync,
  IPv6-Präfixwechsel, Anmeldungen, u. v. m. — mit Zeitstempel und Klartext.
- **Technik (7590, real belegt):** `DeviceInfo1/GetDeviceLog →
  NewDeviceLog` (mehrzeiliger Text) sowie `X_AVM-DE_GetDeviceLogPath`.
- **Belegkraft für den Vorfall:** im Log stand für den Stromausfall 2026-07-22
  sauber „Internetverbindung wurde erfolgreich hergestellt" um **14:16 Uhr** —
  also **genau der Reconnect, den das Tool wegen des toten Poll-Threads (Ticket
  #65) verpasst hat.** Das Log ist damit eine **unabhängige, autoritative
  Zweitquelle**, die viele der eigenen Ableitungen bestätigen oder ersetzen
  könnte.
- **Wichtig ggü. KONZEPT.md §3.2:** Dort wurde das Auslesen des Ereignis-
  protokolls über die **Lua-/query.lua-API** bewusst ausgeschlossen (fragil).
  Der hier gefundene Weg ist **TR-064, nicht Lua** — genau der im Konzept
  vorgesehene Fall „erst erwägen, falls TR-064 es liefert". **Es liefert es.**
  → eigenes Umsetzungs-Ticket wert.
- **Datenschutz:** das Log kann IPv6-Präfixe/IP-Adressen enthalten → im Bericht
  maskieren (wie öffentliche IP, KONZEPT.md §4).

### 4.5 [LESEND] Live-Online-Monitor (Durchsatz-Historie) — **Bewertung B [real belegt]**
- **Erkennt:** sekundengenaue Sende-/Empfangsraten inkl. **QoS-Priorität**
  (Echtzeit/hoch/default/niedrig) — zeigt, ob im Delta-Moment die Leitung
  gesättigt war (Bufferbloat/Überlast) statt ausgefallen.
- **Technik (7590, real belegt):** `WANCommonInterfaceConfig1/
  X_AVM-DE_GetOnlineMonitor(NewSyncGroupIndex=0)` liefert Arrays
  `ds_current_bps`, `us_current_bps` und die `prio_*_bps`-Klassen (je 20
  Sekundenwerte). Zusätzlich `WANCommonIFC1/GetAddonInfos` mit
  `ByteSendRate`/`ByteReceiveRate` und den DNS-Servern.
- **Aussagekraft:** hoch für die Unterscheidung **„Leitung tot" vs. „Leitung
  überlastet"** — beides fühlt sich beim Spielen wie Delta an, hat aber völlig
  verschiedene Ursachen und Handlungsempfehlungen.

---

## 5. Abschnitt D — die Zugangsleitung (DSL/Kabel)

Ziel: das **Herzstück der Projekt-Hypothese** (KONZEPT.md §1: „grenzwertiger
Störabstand, Leitung pendelt sich unter Abendlast erst ein"). Hier liegen die
aussagekräftigsten physikalischen Messwerte.

### 5.1 [LESEND] SNR-Marge (Störabstand) & Dämpfung — **Bewertung A [real belegt] — Kernmesswert, aktuell ungenutzt**
- **Erkennt:** wie viel „Sicherheitsabstand" die Leitung zum Rauschen hat. Ein
  **Einbruch der SNR-Marge am Abend** ist die direkteste physikalische
  Bestätigung der Projekt-Hypothese. Sinkt sie unter ~6 dB, wird die Leitung
  instabil und synchronisiert neu (Resync ⇒ Verbindungsabbruch).
- **Technik (7590, real belegt):** `WANDSLInterfaceConfig1/GetInfo` liefert —
  **zusätzlich zu den bereits genutzten Sync-Raten** — diese bislang im Tool
  **nicht ausgewerteten** Felder (Werte real gemessen, in Zehntel-dB):
  - `NewDownstreamNoiseMargin = 210` → **21,0 dB** SNR-Marge Downstream
  - `NewUpstreamNoiseMargin = 200` → **20,0 dB** Upstream
  - `NewDownstreamAttenuation = 150` → **15,0 dB** Dämpfung Downstream
  - `NewUpstreamAttenuation = 140` → **14,0 dB** Upstream
  - `NewDownstreamPower = 508`, `NewUpstreamPower = 502` → Sendeleistung
  - `NewDataPath = Fast` → **Latenzpfad** (Fast vs. Interleaved; Interleaved
    kostet Latenz, bringt Fehlerkorrektur — relevant für latenzsensiblen Verkehr)
  - `NewUpstreamMaxRate = 44870` / `NewDownstreamMaxRate = 103809` → die
    *maximal mögliche* Rate; der Abstand zur aktuellen Sync-Rate ist die
    Reserve.
- **Warum A und warum jetzt:** das Tool ruft `GetInfo` **bereits auf** (nur die
  Rate wird gelesen), d. h. diese Goldwerte kommen **ohne Zusatzabfrage** mit —
  sie müssen nur gespeichert und ausgewertet werden. Höchstes Nutzen/Aufwand-
  Verhältnis im ganzen Katalog. → eigenes Ticket, hohe Priorität.
- **Grenze:** nur bei DSL vorhanden; Kabel (DOCSIS) liefert andere Werte (s.
  5.4). Der Anschlusstyp am jeweiligen Anschluss ist vorab zu ermitteln.

### 5.2 [LESEND] CRC-/FEC-Fehlerzähler-Bursts — **Bewertung A (vorhanden)**
- **Erkennt:** kurzzeitige Leitungsstörungen (Bursts von Prüfsummenfehlern), die
  der Resync-Schwelle vorausgehen.
- **Technik:** `WANDSLInterfaceConfig1/GetStatisticsTotal → NewCRCErrors,
  NewFECErrors` — **im Tool bereits genutzt** (KONZEPT.md §5.1, Delta-Bildung).
  Ergänzung: FEC (korrigierte Fehler) steigt oft **vor** CRC (unkorrigierbar) —
  FEC-Anstieg als **Frühwarnung**, CRC-Burst als akutes Störsignal.

### 5.3 [LESEND] Resync-/Reconnect-Erkennung — **Bewertung A (vorhanden, s. #65)**
- **Erkennt:** die eigentlichen Abbruch-Ereignisse (Neusynchronisation der
  DSL-Schicht, PPP-Reconnect). Uptime-Rücksprung + Ratenänderung + Zähler-
  Rücksprung auf ~0 zusammen = sicheres Resync-Indiz (KONZEPT.md §5.1). Der
  Abgleich mit dem Ereignisprotokoll (§4.4) macht das noch belastbarer.

### 5.4 [LESEND] DOCSIS-Werte bei Kabel-Anschluss — **Bewertung C [recherchiert]**
- **Erkennt:** bei Kabel-FritzBoxen (6591/6690) die Kabel-Signalqualität
  (Pegel, SNR pro Kanal, korrigierte/unkorrigierbare Codewörter).
- **Grenze [wichtig]:** Über **TR-064 sind DOCSIS-Details i. d. R. NICHT
  verfügbar** (KONZEPT.md §5.1 vermerkt das bereits). Sie stehen nur in der
  Weboberfläche/`docsInformation.lua`. ⇒ für dieses Tool aktuell **D** (nur über
  Weboberflächen-Scraping erreichbar, das das Konzept meidet). Ehrlich als
  Lücke benannt: bei Kabel bleibt die Diagnose auf WAN-Status + Ping beschränkt.

### 5.5 [AKTIVIEREND] DSL-Störsicherheit / Interleaving anpassen — **Bewertung D**
- **Möglich:** die FritzBox kann auf „mehr Stabilität" (mehr Interleaving,
  niedrigere Rate) umgestellt werden, wenn die Leitung grenzwertig ist.
- **Bewertung:** das ist eine **Konfigurationsänderung an der Leitung** und
  gehört zu Handlungs*empfehlungen*, nicht zur Diagnose. Nur mit ausdrücklicher
  Freigabe, und eher Sache des Providers. Hier nur der Vollständigkeit halber
  vermerkt, bewusst außerhalb des Diagnose-Scopes.

---

## 6. Abschnitt E — Provider, Backbone, Routing, DNS

Ziel: erkennen, ob die Leitung zwar steht, aber **dahinter** (im Provider-Netz
oder weiter draußen) etwas klemmt — und das vom reinen „Server down" trennen.

### 6.1 [LESEND] DS-Lite / CG-NAT-Status — **Bewertung A [real belegt]**
- **Erkennt:** ob der Anschluss hinter Carrier-Grade-NAT / DS-Lite hängt — die
  **zweite große Hypothese** aus KONZEPT.md §1 (NAT-Ebene statt Leitung).
- **Technik (7590, real belegt):** `WANCommonIFC1/X_AVM_DE_GetDsliteStatus →
  NewX_AVM_DE_DsliteStatus`. **Real gemessen: `False`** → dieser Anschluss ist
  **echtes Dual-Stack mit nativem IPv4**, **kein** DS-Lite/CG-NAT. Für den
  Testaufbau ist die CG-NAT-Hypothese damit **ausgeschlossen** (Befund, nicht
  Vermutung). Für den jeweiligen Anschluss separat zu prüfen.
- **Ergänzung:** `X_GetDNSServers`/`GetAddonInfos` liefern die genutzten
  DNS-Server und die öffentliche IPv6-Präfix-Info (real belegt: Telekom-DNS,
  Dual-Stack).

### 6.2 [LESEND] Öffentliche-IP- vs. WAN-IP-Vergleich (CG-NAT-Gegenprobe) — **Bewertung B**
- **Erkennt:** generisch (auch ohne AVM-Sonderaction) CG-NAT: stimmt die von
  der Box gemeldete WAN-IP **nicht** mit der von außen sichtbaren öffentlichen
  IP überein, sitzt ein Carrier-NAT dazwischen [recherchiert].
- **Technik:** Box-WAN-IP aus `GetExternalIPAddress` (real belegt vorhanden) vs.
  eine extern ermittelte öffentliche IP.
- **[externe Datenübertragung — Ansagepflicht!]:** die öffentliche IP „von
  außen" zu erfragen heißt, **eine Anfrage an einen Dritt-Dienst** zu senden.
  Das ist genau der in CLAUDE.md geregelte Fall: **laut ansagen** (welcher
  Dienst, welche Daten) und nur nach Freigabe. Alternative ohne Dritt-Dienst:
  `X_AVM_DE_GetDsliteStatus` (§6.1) beantwortet die CG-NAT-Frage bereits lokal.

### 6.3 [LESEND/AKTIVIEREND] Pfad-/Hop-Analyse ins Provider-Netz — **Bewertung B**
- **Erkennt:** ab welchem Hop hinter der Box Verlust/Latenz auftritt — trennt
  „erster Provider-Router" (Zugangsnetz) von „Peering-Übergang" (Backbone).
- **Technik:** `pathping`/`tracert` vom PC (§2.4) — der **erste Hop hinter der
  FritzBox** ist der Provider-BNG; Verlust *ab dort* = Provider, Verlust erst
  *später* = Backbone/Transit.
- **[AKTIVIEREND]-Note:** ein aktiver Traceroute erzeugt minimal Last und sendet
  Pakete an Zwischenknoten — harmlos, aber es ist eine aktive Messung, kein
  reines Lauschen. Als **ausgelöste Tiefenanalyse** einordnen.
- **Grenze (wie §2.4):** asymmetrisches Routing; Hop-Verlust ≠ Nutzdatenverlust.

### 6.4 [LESEND] Provider-Kennung & Anschlussart — **Bewertung B [real belegt]**
- **Technik (7590, real belegt):** `WANCommonInterfaceConfig1/
  X_AVM-DE_GetActiveProvider`, `GetCommonLinkProperties →
  NewWANAccessType = DSL`, `X_AVM_DE_GetIPTVInfos`. Ordnet das Problem einem
  konkreten Zugangstyp/Provider zu.

### 6.5 [LESEND] DNS-Reaktivität gegen Provider-Resolver — **Bewertung B**
- **Erkennt:** ob der Provider-DNS langsam/gestört ist (fühlt sich wie
  „Internet weg" an). Technik s. §2.5; hier speziell gegen die von der Box
  gemeldeten Provider-Resolver (real belegt: 217.237.150.205/.149.142).

### 6.6 [AKTIVIEREND, extern] Backbone-Sicht via Looking Glass / RIPE Atlas — **Bewertung D**
- **Erkennt:** ob ein Routing-/Peering-Problem **großflächig** besteht (nicht nur
  bei uns) — über öffentliche Looking-Glass-Server oder RIPE-Atlas-Messungen
  [recherchiert].
- **Bewertung D für dieses Tool:** setzt Anfragen an **externe Dienste** voraus
  (Ansage-/Freigabepflicht) und liefert nur grobe „liegt's am Backbone?"-
  Aussagen. Für einen Laien-Desktop-Client überdimensioniert; als *manueller*
  Recherche-Hinweis im Bericht denkbar („falls Provider-Störung vermutet:
  Looking Glass X"), nicht als automatische Funktion.

---

## 7. Abschnitt F — die Gegenstelle (Zielserver)

Ziel: die schwierigste Frage — hat **die andere Seite** das Problem? Vollständig
sicher ist das von außen nie zu klären, aber es lässt sich eingrenzen.

### 7.1 [LESEND] Erreichbarkeit mehrerer Referenzziele vergleichen — **Bewertung A**
- **Erkennt:** ob **nur ein bestimmtes Ziel** oder **das ganze Internet**
  betroffen ist. Wenn 1.1.1.1 und 9.9.9.9 sauber antworten, aber ein bestimmter Zielhost
  nicht ⇒ Problem liegt **beim Ziel oder auf dem spezifischen Pfad dorthin**,
  nicht bei uns. Genau diese Mehrziel-Logik hat das Tool im Ansatz schon.
- **Erweiterung:** ein Referenzziel **nah am fraglichen Zielhost** (gleiche Region/AS)
  trennt „Pfad zum Server kaputt" von „Server selbst kaputt".

### 7.2 [LESEND/AKTIVIEREND] TCP-Port-Reachability des Ziels — **Bewertung B**
- **Erkennt:** ob der Zieldienst auf seinem Port antwortet (nicht nur ICMP).
- **Technik:** `Test-NetConnection -Port` / TCP-Connect-Versuch [recherchiert].
  Aktiv (baut eine Verbindung auf), daher [AKTIVIEREND]-nah, aber harmlos.
- **Aussagekraft:** unterscheidet „Host pingbar, Dienst aber tot" — ein
  klassisches server-seitiges Problem.

### 7.3 [AKTIVIEREND] NAT-Typ-Bestimmung via STUN — **Bewertung B**
- **Erkennt:** ob der eigene Anschluss „Strict/Moderate/Open"-NAT hat — bei
  Verbindungsabrissen bei P2P-/Echtzeitanwendungen eine der häufigsten Ursachen
  **jenseits der Leitung** [recherchiert].
- **Technik:** STUN-Anfragen an öffentliche STUN-Server von mehreren Ports;
  aus dem Vergleich der gemeldeten externen IP:Port folgt der NAT-Typ (Full
  Cone / Restricted / Symmetric).
- **[externe Datenübertragung — Ansagepflicht!]:** STUN kontaktiert **externe
  Server** → laut ansagen, welcher Server, welche Daten (nur IP:Port-Mapping,
  keine Inhalte), Freigabe einholen.
- **Aussagekraft:** hoch für die **zweite Projekt-Hypothese** (NAT-Ebene). Ein
  „Symmetric NAT" erklärt Verbindungsabrisse bei P2P-/Echtzeitanwendungen, die **nichts** mit der Leitung zu tun
  haben — und wäre über die reine Leitungsmessung nie sichtbar.
- **Ergänzung FritzBox-seitig [LESEND]:** offene Portfreigaben/UPnP-Mappings
  lassen sich lokal auslesen (`GetPortMappingNumberOfEntries` /
  `GetGenericPortMappingEntry`, real belegt vorhanden) — zeigt, ob die Anwendung
  überhaupt eine Portfreigabe bekommen hat.

### 7.4 [LESEND] Server-Status über offizielle Quellen — **Bewertung C**
- **Erkennt:** ob eine **bekannte** Störung beim Betreiber der Gegenstelle vorliegt (Status-Seite/API des jeweiligen Dienstes
  Server-Status-Seite/API).
- **[externe Datenübertragung]:** Abruf einer Status-Seite = Anfrage an Dritten
  → Ansage/Freigabe. Aussagekraft situativ (nur bei offiziell gemeldeten
  Störungen). Eher manueller Hinweis im Bericht als automatische Funktion.

---

## 8. Weitere, nicht offensichtliche Ursachenquellen (quer zu den Abschnitten)

Diese wurden vom Auftraggeber nicht explizit genannt, sind aber reale, teils
schwer auffindbare Ursachen für „Abriss zu Beginn, danach stabil" — das genaue
typische Muster „Abriss zu Beginn, danach stabil" (KONZEPT.md §1). Sie verdienen eigene Erkennungslogik.

### 8.1 IPv6-PMTUD-Blackhole — **Bewertung B [recherchiert] — passt auffällig gut zum Muster**
- **Ursache:** Werden ICMPv6-„Packet Too Big"-Nachrichten von einer Firewall
  verschluckt, gelingt der TCP-Handshake, aber **große Pakete versickern
  lautlos** — die Verbindung „steht", stallt aber beim ersten großen Transfer
  [recherchiert]. Genau das Bild „Verbindungsaufbau/Spielstart bricht ab,
  danach (kleinere Pakete) läuft's".
- **Erkennung:** Ping mit gesetztem „Don't Fragment"-Bit und steigender
  Paketgröße gegen das Ziel (`ping -f -l <size>`), um die tatsächliche Path-MTU
  zu finden; Vergleich IPv4 vs. IPv6.

### 8.2 Happy-Eyeballs-/IPv6-Fallback-Verzögerung — **Bewertung C [recherchiert]**
- **Ursache:** Dual-Stack-Clients probieren IPv6 zuerst und fallen erst nach
  250-300 ms auf IPv4 zurück [recherchiert, RFC 6555]. Ist IPv6 „halb kaputt",
  entstehen genau **zu Verbindungsbeginn** Verzögerungen/Abbrüche, während eine
  bereits stehende IPv4-Verbindung stabil bleibt. **Real belegt:** die 7590
  läuft Dual-Stack mit aktivem IPv6-Präfix — dieser Pfad ist also relevant.
- **Erkennung:** getrennte Reachability-Messung über IPv4 **und** IPv6 zum
  gleichen Ziel; divergiert die Qualität, ist IPv6 der Übeltäter.

### 8.3 WLAN-DFS-Radar-Zwangswechsel — **Bewertung C [recherchiert]**
- **Ursache:** Nutzt das 5-GHz-WLAN einen DFS-Kanal und erkennt die Box ein
  Radarsignal, **muss** sie den Kanal wechseln; die Clients werden dabei
  **10-90 Sekunden getrennt** [recherchiert]. Tritt scheinbar zufällig auf,
  gern „mal am Abend" — verwechselbar mit Leitungsabriss.
- **Erkennung:** WLAN-Kanal der Box überwachen (`X_AVM-DE_GetWLANExtInfo` /
  Kanalinfo); ein Kanalwechsel exakt zum Abriss-Zeitpunkt entlarvt DFS als
  Ursache — reines Funkthema, keine Leitung.

### 8.4 Doppel-NAT im Heimnetz — **Bewertung B [recherchiert]**
- **Ursache:** ein zweiter Router hinter der FritzBox erzeugt eine zweite
  NAT-Schicht → UPnP/Portfreigaben brechen, P2P-/Echtzeitverbindungen reißen
  [recherchiert].
- **Erkennung:** Traceroute/Hop-Zählung im Heimnetz; taucht **vor** der
  FritzBox-IP ein weiterer privater Hop auf, liegt Doppel-NAT vor.

### 8.5 MAC-/Treiber-/Firmware-Aussetzer — **Bewertung C**
- **Ursache:** NIC-Treiber-Resets, WLAN-Firmware-Hänger.
- **Erkennung:** Windows-Ereignisprotokoll (§2.6) + NIC-Fehlerzähler (§2.1).

### 8.6 Zeit-/Uhr-Drift als Mess-Störquelle — **Bewertung B [real relevant]**
- **Beobachtung aus dieser Session:** Die Systemuhr des Mess-PCs lief in UTC,
  der Nutzer denkt in Lokalzeit (MESZ). Bei der Vorfallanalyse führte das
  beinahe zu einer Fehlinterpretation des Zeitfensters. **Konsequenz für das
  Tool:** alle Zeitstempel intern konsequent in UTC führen (tut es), aber in
  jeder Nutzer-Anzeige **eindeutig mit Zeitzone** darstellen — sonst wird eine
  korrekte Messung falsch *gelesen*. Das ist eine Diagnose-*Qualitäts*quelle,
  keine Netz-Ursache, gehört aber hierher.

---

## 9. Zusammenfassende Priorisierung (Nutzen × Machbarkeit)

Reihenfolge als Vorschlag für spätere Tickets — die obersten drei sind
„tiefhängende Früchte" mit maximalem Beitrag zur Kernfrage bei minimalem
Aufwand, weil die Daten teils schon abgerufen werden:

| Rang | Methode | Abschnitt | Klasse | Bewertung | Warum zuerst |
|---|---|---|---|---|---|
| 1 | SNR-Marge & Dämpfung auswerten (§5.1) | D | LESEND | A | Direkter Beleg der Kern-Hypothese; Daten kommen mit vorhandenem `GetInfo` **gratis** mit |
| 2 | FritzBox-Ereignisprotokoll (§4.4) | C | LESEND | A | Autoritative Zweitquelle; hätte den #65-Vorfall belegt |
| 3 | Poll-Thread-Robustheit (§4.1) | C | LESEND | A | **Voraussetzung** für alles andere; bereits als Ticket #65 „Sofort" offen |
| 4 | Online-Monitor: Last vs. Ausfall (§4.5) | C | LESEND | B | Trennt „Leitung überlastet" von „Leitung tot" |
| 5 | Windows-Ereignisprotokoll als Zweitquelle (§2.6) | A | LESEND | B | Unabhängige Bestätigung eigener Messungen |
| 6 | NIC-/TCP-Fehlerzähler (§2.1/2.2) | A | LESEND | A/B | Schließt den PC als Ursache sauber aus |
| 7 | Gezielte Pfadanalyse bei Problem (§2.4/6.3) | A/E | LESEND* | B | Lokalisiert den ersten auffälligen Hop |
| 8 | IPv6/PMTUD & Happy-Eyeballs-Prüfung (§8.1/8.2) | E/F | LESEND | B/C | Erklärt „Abriss nur beim Aufbau" |
| 9 | NAT-Typ via STUN (§7.3) | F | AKTIVIEREND | B | Zweite Kern-Hypothese (NAT-Ebene); **externe Anfrage — Ansagepflicht** |
| 10 | DS-Lite/CG-NAT-Status (§6.1) | E | LESEND | A | Für Zielanschluss; hier schon als „kein CG-NAT" belegt |

\* Traceroute ist streng genommen aktiv, aber ohne Systemänderung — als
ausgelöste Tiefendiagnose eingeordnet.

---

## 10. Offene Punkte & ehrliche Grenzen

- **Kabelanschluss-Diagnose ist die größte Lücke:** DOCSIS-Signalwerte sind über
  TR-064 praktisch nicht erreichbar (§5.4). Steht am Anschluss eine
  Kabel-Box, schrumpft die Leitungsdiagnose auf WAN-Status + Ping. Das ist
  keine Schwäche des Konzepts, sondern eine Grenze der Schnittstelle — sie
  gehört offen in den Bericht, damit „wenig Leitungsdetail" nicht als „Leitung
  ok" missverstanden wird (Problembericht-Prinzip, Ticket #64/#56).
- **Anschlusstyp/Endgerät am jeweiligen Anschluss unbekannt** (KONZEPT.md-Ticket
  #8, [MENSCH]): DSL vs. Kabel, WLAN vs. LAN, Powerline ja/nein entscheiden,
  welche der obigen Methoden dort überhaupt greifen. Der reale Testaufbau hier
  (7590, DSL, Dual-Stack, kein Powerline) ist **nicht** automatisch übertragbar.
- **Externe Dienste (STUN, Looking Glass, IP-von-außen, Server-Status):** jede
  dieser Methoden sendet Daten an Dritte. Für dieses Projekt gilt strikt: **nur
  nach Nutzerfreigabe mit klarer Ansage von Anbieter, Risiko und Daten** — das
  ist als projektweite Regel bereits gesetzt und wird hier je Methode markiert.
- **Traceroute-/Hop-Interpretation ist fehleranfällig** (asymmetrisches Routing,
  ICMP-Ratenbegrenzung): Verlust an einem Zwischen-Hop ist erst dann ein
  echtes Problem, wenn er **bis zum Ziel durchgängig** bleibt. Ohne diese Regel
  produziert Pfadanalyse Fehlalarme.
- **Aktivierende FritzBox-Funktionen** (DSL-Interleaving, Energiespar-Abschaltung
  der NIC, Speedtest-Auslösung) verändern das System oder erzeugen Last — sie
  sind hier dokumentiert, aber bewusst aus dem automatischen Diagnosebetrieb
  herausgehalten.

---

## Quellen (Recherche)

- Windows-Diagnose (pathping/tracert/MTR, Paketverlust): TechTarget, Microsoft
  Learn „Diagnose Packet Loss", OneUptime, NetBeez, WinMTR.
- Windows WLAN/NIC/Power (`netsh wlan show interfaces`,
  `Get-NetAdapterStatistics`, NDIS Selective Suspend, `netsh trace`): Microsoft
  Learn, CellStream, NetBeez, Cyber Raiden.
- FritzBox TR-064 (WANDSLInterfaceConfig, DeviceLog, SNR/Dämpfung): AVM
  „TR-064 First Steps", kbr/fritzconnection (Issue #120: dB × 10),
  fritzconnection-Doku; **plus reale Sondierung der 7590 (FritzOS 8.25) am
  2026-07-22**.
- Backbone/Routing (asymmetrisches Routing, BGP, Looking Glass): Noction,
  OneUptime, NetSecCloud.
- NAT/P2P (STUN, NAT-Typen, CG-NAT/Doppel-NAT): SpeedTestHQ, ITU Online,
  CapyToolkit, Netgate-Forum.
- IPv6/PMTUD/Happy Eyeballs, WLAN-DFS: IETF RFC 6555, APNIC, Exoscale,
  Cisco/Meraki-DFS-Doku, Microsoft Learn (NDIS).
