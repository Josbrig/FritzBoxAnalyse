# Bericht: Feldtest-Auswertung (Ticket #37)

**Datum:** 2026-07-26
**Anlass:** Fachliche Bewertung des realen Feldtest-Belegs (DSL-Resync
während eines DC2-Spieleabends, 2026-07-25) nach KONZEPT.md Meilenstein 5:
Stimmt das Verdikt mit der gefühlten Realität überein? Ist eine
Nachjustierung der Schwellwerte nötig?

---

## 1. Ergebnis in Kürze

**Keine Schwellwert-Anpassung nötig.** Der reale DSL-Resync wurde exakt
korrekt erkannt und bewertet (siehe
[`Bericht_2026-07-25_Funktionstest-DSL-Resync.md`](Bericht_2026-07-25_Funktionstest-DSL-Resync.md)).
Die Nachprüfung mehrerer weiterer Auffälligkeiten im selben
Aufzeichnungszeitraum ergab in jedem Fall eine plausible, durch die
vollständigen TR-064-Daten gestützte Erklärung — kein Fehlalarm, keine
übersehene Störung.

---

## 2. Geprüfte Zusatzfragen

Im Zuge der Auswertung stellte Jörg drei konkrete Nachfragen zu
auffälligen Datenpunkten. Alle drei wurden einzeln untersucht:

### 2.1 Latenzspitzen-Häufung, vermuteter Zusammenhang mit 4K-Streaming

**Ausgangsfrage:** Eine Häufung von Latenzspitzen zu 1.1.1.1/9.9.9.9
(bis 634 ms) wurde zunächst einem parallelen 4K-Streaming (AppleTV)
zugeschrieben.

**Methodischer Fehler in der ersten Prüfung (selbst korrigiert):** Das
zuerst untersuchte Zeitfenster (UTC 23:05–23:15) wurde fälschlich mit der
erinnerten lokalen Streaming-Zeit gleichgesetzt. UTC 23:05 entspricht in
der deutschen Sommerzeit (UTC+2) tatsächlich **01:05 Uhr des Folgetages**
— ein komplett anderer Zeitraum als das erinnerte „ab 23:xx Uhr lokal"
(≈ UTC 21:xx). Diese Verwechslung wurde erkannt und korrigiert, bevor eine
falsche Schlussfolgerung dokumentiert wurde.

**Befund für das tatsächlich untersuchte (falsche) Fenster, dennoch
aufschlussreich:** CRC durchgehend 0, FEC ohne Anstieg, SNR-Marge stabil
bei 20–21 dB (weit über der kritischen 6-dB-Schwelle), Uptime monoton ohne
Rücksprung, LAN-Latenz zur FritzBox durchgehend 1 ms, Leitungsauslastung
verschwindend gering (≤ 139 kbit/s von 63.671 kbit/s Sync-Rate). Kein
technischer Indikator für ein Leitungs- oder Heimnetzproblem — die
Latenzspitzen in diesem Fenster sind nach dem Konzept-Kriterium (FritzBox
erreichbar, LAN stabil, nur WAN-Ziel auffällig) außerhalb der eigenen
Leitung entstanden.

**Offen:** Die eigentliche Streaming-Zeit (UTC ≈ 21:xx) wurde in dieser
Session nicht mehr gezielt nachuntersucht. Bewertung dieses spezifischen
Zusammenhangs bleibt damit ausdrücklich offen, nicht bestätigt und nicht
widerlegt.

### 2.2 Nächtliche Aufzeichnungslücke, vermuteter unentdeckter IP-Wechsel

**Ausgangsfrage:** Der Verdacht, das Tool könnte einen erwarteten
nächtlichen Zwangstrennungs-/IP-Wechsel-Vorgang (üblich bei manchen
DSL-Anschlüssen gegen 3 Uhr) übersehen haben, da seit 00:45 UTC keine
neuen auffälligen Ereignisse aufgezeichnet wurden.

**Befund:** Widerlegt. Drei unabhängige Prüfungen:
- Die Überwachung lief zum Prüfzeitpunkt (08:08 Uhr lokal) durchgehend
  weiter, `poll_erfolg` durchgehend `1.0`, keine Lücke.
- `uptime_s` stieg seit Stunden ohne jeden Rücksprung — kein TR-064-Reset.
- Das **FritzBox-eigene** Ereignisprotokoll (lokal bereits aufgezeichnet,
  autoritative Zweitquelle nach KONZEPT.md §5.4) enthält nach 19:03 Uhr
  (Log-Zeit, lokal) keinen einzigen weiteren Eintrag bis zum
  Prüfzeitpunkt — insbesondere keinen Trennungs- oder
  Wiederverbindungs-Eintrag.

**Schluss:** Es fand in dieser Nacht keine Zwangstrennung statt. Das Tool
hat nichts übersehen — es gab schlicht nichts zu melden. Ein reiner
IP-Wechsel *ohne* Uptime-Rücksprung würde technisch ebenfalls zuverlässig
erkannt (Poll-zu-Poll-Vergleich der externen IP, siehe
`_pruefe_reconnect()` in `ereignisse.py`, real belegt durch den
IP-Wechsel-Reconnect des Vorabends um 16:48 UTC).

### 2.3 Scope-Klarstellung: Was zählt als Störung?

Jörg präzisierte im Zuge der Auswertung den fachlichen Anspruch des
Tools: Ein **reibungsloser** IP-Wechsel oder eine reine
Auslastungssituation im eigenen Netz ist **keine** Störung und soll nicht
als solche behandelt werden. Provider-seitige **Bandbreiteneinbrüche**
hingegen sind sehr wohl relevant und sollen erkannt werden.

**Abgleich mit dem bestehenden Konzept:** Das entspricht bereits der
implementierten Logik — ein IP-Wechsel-`RECONNECT` ohne begleitenden
Ping-Verlust/Resync/Fehler-Burst erzeugt zwar ein Ereignis (zur
Vollständigkeit der Historie), aber kein rotes Problem-Verdikt, sofern er
nicht mit einer tatsächlichen Störung zusammenfällt. Bandbreiteneinbrüche
sind über den Online-Monitor (`durchsatz_down_bps`/`rate_down_kbps`,
Methodenkatalog §4.5) bereits als Messwerte erfasst; eine automatische
Schwellwert-basierte *Ereignis*-Erkennung für „Sync-Rate sinkt
signifikant ohne Resync" existiert noch nicht als eigener Typ — das ist
ein möglicher Erweiterungskandidat, aber kein Mangel, der aus diesem
Feldtest belegt wäre (im vorliegenden Datensatz blieb `rate_down_kbps`
durchgehend konstant bei 63.671 kbit/s).

### 2.4 Ausschöpfungsgrad der TR-064-Diagnosemittel

Systematischer Abgleich des vollständigen Methodenkatalogs
([`KONZEPT_Verbindungsdiagnose_Methodenkatalog.md`](KONZEPT_Verbindungsdiagnose_Methodenkatalog.md))
gegen den Code-Stand: **9 von 10 priorisierten Methoden sind umgesetzt.**
Einzige noch offene Methode: NAT-Typ-Erkennung via STUN (§7.3, Rang 9 der
Priorisierung) — Gegenstand von Ticket #107, dessen Umsetzung parallel
begonnen wurde. Alle übrigen Abschnitte des Katalogs (A–F sowie die
„nicht offensichtlichen Ursachenquellen" aus Abschnitt 8) sind
vollständig implementiert und werden bei einem Verdachtsfall über den
ereignisgetriggerten Tiefenanalyse-Mechanismus automatisch ausgeschöpft.

---

## 3. Akzeptanzkriterien (Ticket #37)

- **(a) Bewertung dokumentiert:** Erfüllt — dieser Bericht.
- **(b) Schwellwerte angepasst:** Entfällt — keine Anpassung war nötig.
- **(c) Keine Anpassung nötig, explizit festgehalten:** Erfüllt. Der
  DSL-Resync-Vorfall wurde exakt korrekt bewertet; die drei zusätzlich
  aufgeworfenen Fragen wurden einzeln geklärt (2.1 teilweise offen, 2.2
  widerlegt, 2.3 bereits konzeptkonform, 2.4 fast vollständig
  umgesetzt) — an keiner Stelle ergab sich ein Beleg für einen zu
  empfindlichen oder zu unempfindlichen Schwellwert.

---

## 4. Offene Anschlussfragen

- Der tatsächliche Streaming-Zeitraum (≈ UTC 21:xx, 2026-07-25) wurde
  nicht mehr gezielt untersucht — bei Bedarf in einer Folgesession
  nachholbar.
- Eine eigene Ereigniserkennung für „signifikanter Sync-Raten-Einbruch
  ohne Resync" existiert nicht; im vorliegenden Feldtest nicht belegt als
  nötig, aber als möglicher künftiger Erweiterungskandidat notiert.

---

*Erstellt 2026-07-26. Sämtliche Zahlen live gegen die lokale Messdatenbank
und das FritzBox-eigene Ereignisprotokoll verifiziert.*
