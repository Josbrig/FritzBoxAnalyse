# Umsetzungskonzept Stufe C — eingeschränkt/situativ

**Stand:** 2026-07-22
**Reihenfolge:** [A](KONZEPT_Diagnose-Umsetzung_Stufe-A.md) →
[B](KONZEPT_Diagnose-Umsetzung_Stufe-B.md) → Stufe **C** (dieses Dokument) →
[D](KONZEPT_Diagnose-Umsetzung_Stufe-D.md).
**Voraussetzung:** **Stufe A und B sind vollständig umgesetzt.** C setzt
insbesondere voraus: System-Poll-Kanal (A.5), robuste Threads (A.1), den
**ereignisgetriggerten Tiefenanalyse-Mechanismus** (B.3) und die
abschnittsübergreifende Korrelation (B).
**Grundlage:** [`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md).
**Detailtiefe:** Architektur/Reihenfolge/Abhängigkeiten (Nutzervorgabe); keine
Ticket-Anlage hier.

> **Ziel Stufe C:** die mit Machbarkeit **C** bewerteten Methoden. Gemeinsames
> Merkmal: sie funktionieren **nur unter bestimmten Bedingungen** oder haben
> **begrenzte/situative Aussagekraft**. Der Ertrag liegt weniger im Dauerbetrieb
> als in der **gezielten Aktivierung bei passendem Verdacht** — genau wofür B den
> Trigger-Mechanismus gebaut hat.

---

## 0. Warum C nach A+B kommt

C-Methoden lohnen sich erst, wenn das Fundament steht:

- Sie sind **bedingungsabhängig** (nur bei WLAN, nur bei Powerline, nur bei
  bestimmten Verdachtslagen) — ohne die Korrelationsbasis aus B würde man sie
  „blind" laufen lassen und mit Fehlalarmen zumüllen.
- Mehrere sind **ereignisgetriggert** — sie brauchen den B.3-Trigger, statt
  Dauerlast zu erzeugen.
- Sie **verfeinern die Interpretation** vorhandener Signale, statt neue
  Primärquellen zu erschließen. Ihr Wert ist „die letzten Prozent Trennschärfe".

**Enthaltene C-Methoden** (aus dem Soll-Ist-Vergleich):
- §2.7 NIC-Energiesparen als Fehlerquelle erkennen
- §2.8 Tiefen-Paketspur `netsh trace` (ausgelöst) — [AKTIVIEREND]
- §3.4 Powerline-/Homeplug-Diagnose
- §3.5 Ethernet-Link-Qualität über die FritzBox
- §5.4 DOCSIS bei Kabel (nur benennen — praktisch nicht über TR-064; s. u.)
- §7.4 Server-Status über offizielle Quellen (**extern, Ansagepflicht**)
- §8.2 Happy-Eyeballs-/IPv6-Fallback-Verzögerung
- §8.3 WLAN-DFS-Radar-Zwangswechsel
- §8.5 MAC-/Treiber-/Firmware-Aussetzer
- §8.6 Zeit-/Uhr-Drift als Mess-Störquelle (Anzeige-Klarstellung)

---

## 1. Bedingungsabhängige Heimnetz-Diagnose (§3.4, §3.5, §2.7)

Diese greifen nur, wenn die jeweilige Technik im Zielhaushalt überhaupt im
Einsatz ist — das Tool erkennt das selbst und hält den Strang sonst inaktiv
(keine Fehlermeldung, kein Fehlalarm).

- **§3.4 Powerline/Homeplug:** `X_AVM-DE_Homeplug1` (real belegt, aktuell 0
  Geräte). Sind Adapter vorhanden: Datenrate/Fehlerzahl je Adapter überwachen —
  eine klassische „mal ist's weg"-Ursache. Strang aktiviert sich, wenn
  `GetNumberOfDeviceEntries > 0`.
- **§3.5 Ethernet-Link über FritzBox:** `LANEthernetInterfaceConfig1/GetStatistics`.
  Begrenzte Tiefe (Summen, keine Port-CRC), daher C. Nur relevant, wenn der
  Mess-PC am LAN der Box hängt.
- **§2.7 NIC-Energiesparen:** `Get-NetAdapterPowerManagement` (nutzt A.5-Kanal).
  Korreliert Aussetzer mit Idle-Phasen — ein „Abriss zu Beginn" könnte ein
  verzögert aufwachender Adapter sein. **[AKTIVIEREND]-Variante:** das
  Energiesparen *abschalten* ist ein Systemeingriff → nur mit Freigabe, klar als
  Änderung angesagt.

## 2. Verfeinerte Ursachen-Trennung für das Vorfall-Muster (§8.2, §8.3, §8.5)

Diese drei erklären jeweils ein „Abriss zu Beginn, danach stabil"-Szenario, das
ohne sie fälschlich der Leitung angelastet würde.

- **§8.2 Happy-Eyeballs/IPv6-Fallback:** getrennte Reachability über IPv4 **und**
  IPv6 zum selben Ziel (nutzt die Ping-/Port-Infrastruktur aus A/B). Divergiert
  die Qualität, ist „halb kaputtes IPv6" der Übeltäter — erklärt Verzögerungen
  **genau beim Verbindungsaufbau**. Box ist real Dual-Stack, also relevant.
- **§8.3 WLAN-DFS-Radar:** Box-Kanal überwachen (`X_AVM-DE_GetWLANExtInfo` /
  Kanalinfo, teils schon in A.6/B.2 erhoben). Ein Kanalwechsel **exakt zum
  Abriss** = 10-90 s DFS-Zwangstrennung, reines Funkthema, keine Leitung. Nutzt
  den B-Korrelationsmechanismus (Kanalwechsel-Zeit vs. Vorfall-Zeit).
- **§8.5 Treiber-/Firmware-Aussetzer:** Kombination aus Windows-Ereignis-
  protokoll (B §2.6) und NIC-Fehlerzählern (A §2.1) — hier nur die
  **Zusammenführung/Interpretation** („Treiber-Reset zum Vorfall-Zeitpunkt?").

## 3. Ausgelöste Tiefstdiagnose & externe Statusabfrage (§2.8, §7.4)

- **§2.8 Paketspur `netsh trace` — [AKTIVIEREND]:** ETL-Spur in einem
  Problemfenster, über den B.3-Trigger ausgelöst (nicht automatisch dauerhaft —
  Datenmenge, und die Spur enthält Verkehrsinhalte → strikt lokal, nie
  versenden, KONZEPT.md §2/§4). Höchste Detailtiefe als letzte Instanz.
- **§7.4 Server-Status — [EXTERN, Ansagepflicht]:** offizielle Betreiber-Status-
  quelle abrufen, um eine **bekannte** Betreiberstörung zu erkennen. Nutzt das
  in B.4 etablierte Freigabe-/Ansage-Muster für externe Dienste. Situativ
  (nur bei offiziell gemeldeten Störungen), daher C.

## 4. Mess-Qualität statt Netz-Ursache (§8.6)

- **§8.6 Zeit-/Uhr-Klarstellung:** intern läuft schon alles in UTC (✅ aus dem
  Ist-Stand). C ergänzt die **durchgängig eindeutige Zeitzonen-Kennzeichnung in
  jeder Nutzer-Anzeige** (Hauptfenster, Bericht, Live-Log) — der Vorfall
  2026-07-22 führte beinahe zur Fehldeutung eines korrekt gemessenen
  Zeitfensters. Kleine, aber wichtige Ehrlichkeits-Verbesserung.

## 5. Die ehrliche Grenze: DOCSIS bei Kabel (§5.4)

**§5.4 gehört nominell zu D** (grenzwertig/verworfen), wird hier nur erwähnt,
weil es thematisch zur Leitungsdiagnose passt: DOCSIS-Signalwerte sind über
TR-064 **praktisch nicht erreichbar** (nur Weboberflächen-Scraping, das das
Konzept meidet). Konsequenz für C: steht am Anschluss eine Kabel-Box, fallen
mehrere DSL-spezifische Methoden (SNR/Dämpfung aus A) weg, und C kann die Lücke
**nicht** schließen. Das muss der Bericht klar ausweisen (Problembericht-Prinzip:
„wenig Leitungsdetail" ≠ „Leitung ok"). Die eigentliche D-Bewertung steht in
[Stufe D](KONZEPT_Diagnose-Umsetzung_Stufe-D.md).

## 6. Umsetzungsreihenfolge innerhalb Stufe C

```
1. Zeit-/Zeitzonen-Klarstellung in Anzeigen (§8.6)          ← klein, sofort Nutzen, entkoppelt
2. IPv6-Fallback- & DFS-Korrelation (§8.2/8.3)              ← nutzt B-Korrelation, erklärt das Vorfall-Muster
3. Treiber-/Firmware-Zusammenführung (§8.5)                 ← Interpretation vorhandener Signale
4. Bedingte Heimnetz-Diagnose (§3.4/3.5/2.7)               ← nur bei vorhandener Technik aktiv
5. Server-Status extern (§7.4)                             ← EXTERN, nutzt B-Freigabemuster
6. Paketspur netsh trace (§2.8)                            ← AKTIVIEREND, letzte Instanz
```

Begründung: 1 ist entkoppelt und sofort wertvoll (Ehrlichkeit der Anzeige).
2-3 liefern die Vorfall-Muster-Trennschärfe, für die A/B die Bausteine gelegt
haben. 4 ist bedingungsabhängig (teils #8-abhängig). 5-6 sind die „schwersten
Geschütze" (extern bzw. aktivierend) und kommen bewusst zuletzt.

## 7. Was Stufe C für D bereitstellt / offene Punkte

- **Vollständige Ursachen-Trennung des Vorfall-Musters** — nach C kann das Tool
  Leitung / Funk (DFS) / IPv6 / Treiber / Server sauber auseinanderhalten. D
  fügt nur noch die grenzwertigen, großflächigen bzw. verworfenen Methoden hinzu.
- **Etabliertes [AKTIVIEREND]- und [EXTERN]-Muster** — D nutzt es für Looking
  Glass / RIPE Atlas und die verbliebenen Konfigurationseingriffe.

**Offene Entscheidungen Stufe C:**
- Welche C-Methoden am jeweiligen Anschluss überhaupt relevant sind, hängt an #8
  (WLAN/LAN/Powerline, DSL/Kabel) und wird erst mit dem Feldtest (#35/#36)
  final entscheidbar.
- [AKTIVIEREND]-Methoden (NIC-Energiesparen abschalten, Paketspur) nur mit
  ausdrücklicher Nutzerfreigabe — je Methode einzeln einzuholen.
