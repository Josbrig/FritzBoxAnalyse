# Umsetzungskonzept Stufe B — umsetzbar mit Aufwand

**Stand:** 2026-07-22
**Reihenfolge:** [A](KONZEPT_Diagnose-Umsetzung_Stufe-A.md) → Stufe **B**
(dieses Dokument) → [C](KONZEPT_Diagnose-Umsetzung_Stufe-C.md) →
[D](KONZEPT_Diagnose-Umsetzung_Stufe-D.md).
**Voraussetzung:** **Stufe A ist vollständig umgesetzt.** Dieses Konzept setzt
insbesondere voraus, dass es bereits gibt: robuste, nicht sterbende Poll-Threads
(§A.1), den **PC-seitigen System-Poll-Kanal** (§A.5), die SNR-Zeitreihe (§A.2)
und die Log-Zweitquelle (§A.3).
**Grundlage:** [`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md).
**Detailtiefe:** Architektur/Reihenfolge/Abhängigkeiten (Nutzervorgabe); keine
Ticket-Anlage hier.

> **Ziel Stufe B:** alle mit Machbarkeit **B** bewerteten Methoden. Gemeinsames
> Merkmal: sie brauchen **neuen Code/Parsing/Delta-Logik oder eine externe
> Anfrage mit Ansagepflicht** — machbar, aber nicht mehr „kommt gratis mit".

---

## 0. Was B von A erbt und warum das die Reihenfolge rechtfertigt

Stufe A hat zwei Infrastrukturen geschaffen, ohne die B unnötig teuer wäre:

- **Der System-Poll-Kanal** (A.5) — ein langsamer Thread für PowerShell/`netsh`-
  Abfragen. B hängt hier mehrere weitere Windows-Abfragen an (TCP-Statistik,
  DNS, Windows-Ereignisprotokoll), statt jeweils eigene Threads zu bauen.
- **Robuste Threads** (A.1) — B fügt Poll-Zweige und aktive Messungen hinzu; ohne
  A.1 würde jede neue, unerwartete Exception (z. B. `netsh`-Timeout) einen Thread
  killen.

Zusätzlich kann B erstmals **abschnittsübergreifend korrelieren**, weil A die
Bausteine geliefert hat: „SNR-Einbruch (A) UND TCP-Retransmit-Anstieg (B)
gleichzeitig?" ist eine B-Auswertung auf A-Daten.

**Enthaltene B-Methoden** (aus dem Soll-Ist-Vergleich):
- §2.2 TCP-Retransmit-/Fehlerstatistik
- §2.5 / §6.5 DNS-Auflösungsdiagnose (allgemein + gegen Provider-Resolver)
- §2.6 Windows-Ereignisprotokoll (NIC/WLAN-Events) als Zweitquelle
- §3.3 WLAN-Sicht von der FritzBox
- §4.5 Live-Online-Monitor (Durchsatz/QoS) — Last vs. Ausfall
- §6.2 Öffentliche-IP-vs-WAN-IP-Gegenprobe (**extern, Ansagepflicht**)
- §6.3 Pfad-/Hop-Analyse ins Provider-Netz (ausgelöst)
- §6.4 Provider-Kennung & Anschlussart (`X_AVM-DE_GetActiveProvider`)
- §7.2 TCP-Port-Reachability des Ziels
- §7.3 NAT-Typ via STUN (**extern, Ansagepflicht**) + Portfreigaben-Auslesung
- §8.1 IPv6-PMTUD-Blackhole-Erkennung
- §8.4 Doppel-NAT-Erkennung

---

## 1. Windows-Tiefendiagnose auf dem System-Poll-Kanal (§2.2, §2.6, §2.5)

Alle drei nutzen den in A angelegten System-Poll-Kanal; hier kommen die
Parser/Delta-Logiken dazu.

- **§2.2 TCP-Retransmit/-Fehler:** `netstat -s` bzw. TCP-MIB-Zähler parsen,
  Delta über die Zeit bilden (Muster wie CRC/FEC). Messwert
  `tcp_retransmits_delta`; steigende Retransmits = Paketverlust **irgendwo** —
  Summenindikator, der die feinere Lokalisierung (Pfadanalyse §6.3) triggert.
- **§2.6 Windows-Ereignisprotokoll:** `Get-WinEvent` auf Netzwerk-/WLAN-Kanäle;
  Link-Down/Up, Treiber-Resets als **unabhängige Zweitquelle** zur eigenen
  Messung. Erkennt neue Events per Zeitstempel-Marker (wie A.3 beim Box-Log).
  Hoher Wert: bestätigt oder entlastet die eigene Ableitung (CLAUDE.md-Regel
  „Zustand gegen Systemrealität verifizieren").
- **§2.5/§6.5 DNS:** `Resolve-DnsName` mit Zeitmessung gegen den konfigurierten
  **und** einen Referenz-Resolver; trennt „Namensauflösung gestört" von
  „Leitung weg". Provider-Resolver sind aus A bekannt (`GetAddonInfos`).

**Architektur:** rein additive Poll-Aufgaben im System-Poll-Kanal; neue
Metriken/Ereignistypen, kein Schema-Eingriff.

## 2. FritzBox-Erweiterungen mit Parsing/Interpretation (§4.5, §3.3, §6.4)

- **§4.5 Online-Monitor (wichtigste B-FritzBox-Methode):**
  `X_AVM-DE_GetOnlineMonitor` liefert Sekundenarrays für Durchsatz und
  **QoS-Prioritätsklassen** (`prio_realtime_bps` u. a.). Damit lässt sich zum
  Vorfall-Zeitpunkt **„Leitung überlastet" von „Leitung tot"** trennen — beides
  fühlt sich beim Spielen gleich an, hat aber gegensätzliche Handlungs-
  empfehlungen. Braucht Array-Parsing + Einordnung relativ zur Sync-Rate (aus A
  bekannt). Kandidat für einen eigenen Bericht-Abschnitt „Auslastung".
- **§3.3 WLAN-Sicht von der FritzBox:** `WLANConfiguration*/GetStatistics`,
  `X_AVM-DE_GetWLANConnectionInfo`, verbundene Geräte inkl. Signal. Ergänzt die
  PC-seitige WLAN-Sicht (A.6) um die Gegenseite — Fehler auf beiden Seiten
  bestätigen ein Funkproblem.
- **§6.4 Provider-Kennung:** `X_AVM-DE_GetActiveProvider`,
  `X_AVM_DE_GetIPTVInfos` — ordnet das Problem einem konkreten Zugangstyp zu
  (Bericht-Kontext).

## 3. Aktive Pfad-/Port-Diagnose, ausgelöst durch Auffälligkeit (§6.3, §7.2, §8.1)

Diese Methoden sind **aktiv** (senden gezielt Pakete) und **teuer/langsam** —
daher **nicht im Dauertakt**, sondern **ereignisgetriggert**: wenn A/B einen
Verdacht liefern (Ping-Verlust, TCP-Retransmit-Anstieg, SNR-Einbruch), löst das
Tool eine einmalige Tiefenanalyse aus. Das ist die Umsetzung des Auftrags-
Gedankens „bei identifiziertem Problem genauer untersuchen".

- **§6.3 Pfadanalyse:** `pathping`/`tracert`, Auswertung **ab welchem Hop**
  Verlust auftritt. **Interpretationsregel zwingend** (aus Katalog §2.4/§6.3):
  Hop-Verlust zählt nur, wenn er **bis zum Ziel durchgängig** bleibt
  (asymmetrisches Routing / ICMP-Ratenbegrenzung sonst = Fehlalarm).
- **§8.1 IPv6-PMTUD-Blackhole:** `ping -f -l <size>` mit steigender Größe, IPv4
  vs. IPv6, findet die reale Path-MTU. Passt auffällig zum Vorfall-Muster
  (Handshake ok, dann Stillstand). Relevant, weil die Box real Dual-Stack ist.
- **§7.2 TCP-Port-Reachability:** `Test-NetConnection -Port` gegen den Zieldienst
  — „Host pingbar, Dienst tot" = server-seitig.

**Architektur-Weiche:** ein **Trigger-Mechanismus** „bei Verdacht X → einmalige
Tiefenanalyse Y", der Ergebnisse als Ereignisse ablegt. Diesen Mechanismus legt
B an; C/D nutzen ihn mit.

## 4. NAT-Ebene: zweite Projekt-Hypothese (§7.3, §6.2, §8.4)

- **§7.3 NAT-Typ via STUN — [EXTERN, Ansagepflicht]:** STUN-Anfragen an
  öffentliche Server bestimmen Strict/Moderate/Open-NAT. Ein Symmetric NAT
  erklärt Verbindungsabrisse bei P2P-/Echtzeitanwendungen **ohne** Leitungsbezug — über reine Leitungsmessung nie
  sichtbar. **Vor Umsetzung:** klare Ansage (welcher STUN-Server, welche Daten —
  nur IP:Port-Mapping, keine Inhalte) und Nutzerfreigabe. Ergänzend lokal/lesend:
  Portfreigaben/UPnP-Mappings (`GetPortMappingNumberOfEntries` …) auslesen.
- **§6.2 Öffentliche-IP-vs-WAN-IP — [EXTERN, Ansagepflicht]:** generische
  CG-NAT-Gegenprobe; nur nötig, falls §A.4 (`X_AVM_DE_GetDsliteStatus`) für einen
  Anschluss nicht greift. Externe IP-Quelle = Dritt-Dienst → Ansage/Freigabe.
- **§8.4 Doppel-NAT:** Hop-Zählung im Heimnetz (nutzt die Pfadanalyse aus §3);
  ein zusätzlicher privater Hop vor der FritzBox = Doppel-NAT.

## 5. Umsetzungsreihenfolge innerhalb Stufe B

```
1. Windows-Tiefendiagnose auf System-Poll-Kanal (§2.2/2.6/2.5)  ← nutzt A.5, additiv
2. Online-Monitor: Last vs. Ausfall (§4.5)                       ← größter FritzBox-B-Gewinn
3. Trigger-Mechanismus + Pfadanalyse (§6.3, §8.1, §7.2)          ← neue Architektur-Weiche
4. WLAN-Sicht FritzBox (§3.3) + Provider-Kennung (§6.4)          ← additiv
5. NAT-Diagnose STUN + Portfreigaben (§7.3)                      ← EXTERN, Freigabe zuerst
6. IP-Gegenprobe (§6.2) + Doppel-NAT (§8.4)                      ← ergänzend
```

Begründung: 1 nutzt direkt die A-Infrastruktur (schnell). 2 ist der stärkste
FritzBox-Gewinn dieser Stufe. 3 legt den **ereignisgetriggerten Tiefenanalyse-
Mechanismus** an, den 6 (Doppel-NAT) und Stufe C/D mitbenutzen. 5 braucht
zuerst die Nutzerfreigabe für externe Dienste — bewusst nach den lokalen
Methoden.

## 6. Was Stufe B für C/D bereitstellt

- **Ereignisgetriggerter Tiefenanalyse-Mechanismus** (§3) — C nutzt ihn für die
  situativen Methoden (NIC-Energiesparen-Korrelation, DFS-Kanalwechsel), D für
  die grenzwertigen.
- **Freigabe-/Ansage-Muster für externe Dienste** (§4) — einmal etabliert
  (STUN), wiederverwendet D (Looking Glass, Server-Status).
- **Abschnittsübergreifende Korrelation** — B verknüpft erstmals PC-, Leitungs-
  und Provider-Signale; C/D verfeinern die Interpretation.

**Offene Entscheidungen Stufe B:**
- Trigger-Schwellen (ab wann löst ein Verdacht eine Tiefenanalyse aus?) —
  konservativ starten, mit realen Feldtestdaten (#37) nachjustieren.
- Externe Dienste (STUN): welcher konkrete Anbieter, mit welcher Datenschutz-
  Zusage — **Nutzerentscheidung**, vor Umsetzung von §4 einzuholen.
