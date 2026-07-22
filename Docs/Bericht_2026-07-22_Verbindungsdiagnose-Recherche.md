# Bericht: Recherche & reale Sondierung zur Verbindungsdiagnose

**Datum:** 2026-07-22
**Anlass:** Auftrag Jörg — einen vollständigen Methodenkatalog erstellen, der
sich intensiv allen Verfahren widmet, mit denen Verbindungsprobleme entlang der
gesamten Kette (Windows-PC → FritzBox → Provider → Backbone → Gegenstelle)
erkannt, lokalisiert und benannt werden können.
**Ergebnisdokument:** [`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md)

---

## Was gemacht wurde

1. **Webrecherche** über alle sechs Verbindungsabschnitte (Windows-Diagnose,
   Heimnetz/WLAN/Powerline, FritzBox-TR-064, Provider/Backbone/BGP,
   NAT/P2P-Gegenstelle, Quer-Ursachen wie PMTUD/DFS/IPv6-Fallback).
2. **Reale Sondierung der laufenden FritzBox 7590** (192.168.178.1, FritzOS
   8.25) über den vorhandenen TR-064-Zugang — kein blindes Übernehmen von
   Foren-Wissen, sondern Prüfung, welche Services/Actions/Felder die konkrete
   Box **tatsächlich** liefert (Gebot 1). Passwort ausschließlich aus dem
   Windows Credential Manager, kein Klartext.
3. **Prüfung der laufenden Produktions-DB** zum Abgleich mit dem realen
   Stromausfall-Vorfall von heute (siehe Ticket #65).

## Die wichtigsten real belegten Funde

- **SNR-Marge und Dämpfung liegen bereits im Datenstrom, werden aber nicht
  genutzt.** `WANDSLInterfaceConfig1/GetInfo` — das das Tool **schon aufruft**
  (nur die Sync-Rate wird gelesen) — liefert zusätzlich `NewDownstreamNoiseMargin
  = 210` (21,0 dB), `NewUpstreamNoiseMargin = 200`, Dämpfung, Sendeleistung und
  den Latenzpfad (Fast/Interleaved). Das ist die **direkteste physikalische
  Bestätigung der Kern-Hypothese** aus KONZEPT.md §1 („grenzwertiger Störabstand
  unter Abendlast") — und praktisch gratis, weil die Abfrage bereits läuft.
  Höchstes Nutzen/Aufwand-Verhältnis im ganzen Katalog.

- **Das FritzBox-Ereignisprotokoll ist über TR-064 abrufbar** (`DeviceInfo1/
  GetDeviceLog`), nicht nur über die in KONZEPT.md §3.2 verworfene Lua-API. Es
  enthielt für den heutigen Stromausfall sauber „Internetverbindung
  hergestellt" um 14:16 Uhr — **also genau den Reconnect, den das Tool wegen des
  toten Poll-Threads (Ticket #65) verpasst hat.** Damit ist das Log eine
  autoritative, unabhängige Zweitquelle.

- **CG-NAT ist für diesen Anschluss ausgeschlossen** (Befund, nicht Vermutung):
  `X_AVM_DE_GetDsliteStatus = False`, echtes Dual-Stack mit nativem IPv4. Die
  zweite große Hypothese aus §1 (NAT-Ebene) betrifft diesen Testaufbau also
  nicht — für den jeweiligen Anschluss bleibt sie offen.

- **Weitere nutzbare Diagnosequellen real bestätigt:** Live-Online-Monitor mit
  sekundengenauer Durchsatz-/QoS-Historie (`X_AVM-DE_GetOnlineMonitor`),
  Powerline-Diagnose (`X_AVM-DE_Homeplug1`, hier 0 Geräte), WLAN-Statistik,
  Provider-/DNS-Infos, Portfreigaben-Auslesung.

## Was daraus folgt (Vorschlag, keine eigenmächtige Umsetzung)

Der Katalog priorisiert die Methoden in Abschnitt 9. Die drei tiefhängenden
Früchte für eigene Tickets wären:

1. **SNR-Marge/Dämpfung speichern & auswerten** (Daten kommen schon mit).
2. **FritzBox-Ereignisprotokoll als Zweitquelle einlesen** (hätte #65 belegt).
3. **Poll-Thread-Robustheit** — bereits als Ticket #65 („Sofort") offen und
   Voraussetzung dafür, dass überhaupt zuverlässig gemessen wird.

## Abgrenzung / Ehrlichkeit

- Der reale Testaufbau (7590, DSL, Dual-Stack, kein Powerline) ist **nicht**
  automatisch auf den Zielanschluss übertragbar — Anschlusstyp/Endgerät dort sind
  weiter offen (Ticket #8, [MENSCH]).
- **DOCSIS-Kabeldiagnose** ist über TR-064 praktisch nicht erreichbar — die
  größte ehrlich benannte Lücke, falls dort eine Kabel-Box steht.
- Alle Methoden, die **externe Dienste** kontaktieren (STUN, Looking Glass,
  öffentliche IP „von außen", Server-Status), sind im Katalog markiert und
  unterliegen der Ansage-/Freigabepflicht — sie sind bewusst nicht Teil eines
  automatischen Diagnosebetriebs.
- Aktivierende FritzBox-/System-Eingriffe sind dokumentiert, aber strikt von den
  lesenden Methoden getrennt (Nutzervorgabe 2026-07-22).
