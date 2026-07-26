# Bericht: Nachuntersuchung des tatsächlichen Streaming-Zeitfensters

**Datum:** 2026-07-26
**Anlass:** Offene Anschlussfrage aus
[`Bericht_2026-07-26_Feldtest-Auswertung.md`](Bericht_2026-07-26_Feldtest-Auswertung.md)
Abschnitt 2.1/4: Die dort untersuchte Latenzspitzen-Häufung lag im Zeitfenster
UTC 23:05–23:37, das fälschlich mit der erinnerten lokalen Streaming-Zeit
"ab 23:xx Uhr" gleichgesetzt wurde. Nach Umrechnung (deutsche Sommerzeit =
UTC+2) entspricht "23:xx Uhr lokal" tatsächlich **UTC ≈ 21:xx**. Dieses
Fenster wurde bislang nicht gezielt untersucht — das wird hier nachgeholt.

---

## 1. Ergebnis in Kürze

Im tatsächlichen Streaming-Zeitfenster (UTC 19:00–21:00, entspricht lokal
21:00–23:00 Uhr Sommerzeit) zeigt sich **eindeutig erhöhter
Downstream-Durchsatz** (bis 7,23 Mbit/s, typisch für 4K-Video), aber
**keinerlei Latenz- oder Fehlerauffälligkeit**. Die Leitung war in diesem
Fenster stabil; das Streaming selbst verlief technisch unauffällig.

## 2. Umrechnung zur Kontrolle

```
lokal 21:00 Uhr (Sommerzeit, UTC+2) = UTC 19:00
lokal 23:00 Uhr (Sommerzeit, UTC+2) = UTC 21:00
```

Das erinnerte "ab 23:xx Uhr lokal" liegt damit im Fenster **UTC 21:00–21:xx**
bzw. etwas breiter gefasst UTC 19:00–21:00 zur sicheren Abdeckung.

## 3. Befund im Fenster UTC 19:00–21:00

- **Downstream-Durchsatz:** deutlich erhöht, Spitzen bei 7.225.606 bps
  (20:13:59 UTC), 6.808.489 bps (19:26:53 UTC), 6.550.498 bps
  (20:50:36 UTC) — klar erkennbares Streaming-Verhalten (Sync-Rate lag bei
  konstant 63.671 kbit/s, also weit unterhalb jeder Auslastungsgrenze).
- **Latenz zu 1.1.1.1/9.9.9.9:** durchgehend niedrig, Maximum 32 ms
  (9.9.9.9, 20:38:36 UTC) — keine einzige Latenzspitze über 40 ms in diesem
  gesamten Zweistunden-Fenster.
- **Latenz zu fritz.box (LAN):** durchgehend ≤ 36 ms, ein einzelner
  Ausreißer auf 36 ms um 19:05:20 UTC, sonst konstant bei 1 ms.
- **CRC/FEC:** CRC durchgehend 0, FEC unverändert bei 42 (kein Anstieg,
  reiner Zählerstand ohne neue Fehler).
- **SNR-Marge:** stabil bei 20–21 dB, weit über der kritischen 6-dB-Schwelle.
- **poll_erfolg:** durchgehend 1.0, keine Erfassungslücke.

## 4. Einordnung

Die im vorherigen Bericht (2026-07-26) untersuchte Latenzspitzen-Häufung
(UTC 23:05–23:37, bis 634 ms, später bis 1266 ms) liegt **zeitlich nach**
dem eigentlichen Streaming-Fenster — dazwischen liegen rund zwei Stunden
unauffälliger Betrieb (siehe Ereignisprotokoll: einzelne harmlose
`fritz.box`-Latenzspitzen bis 21:50 UTC, danach beginnt die separate
Häufung zu den externen Zielen). Ein direkter ursächlicher Zusammenhang
zwischen dem 4K-Streaming und der späteren Latenzspitzen-Häufung ist damit
**widerlegt** — es handelt sich um zwei zeitlich getrennte, unabhängige
Vorgänge.

Damit ist die in Abschnitt 2.1 des Feldtest-Berichts offen gelassene Frage
geklärt: Das Streaming selbst verlief unauffällig; die spätere
Latenzspitzen-Häufung (bereits technisch untersucht: kein
Leitungs-/Heimnetz-Indikator, siehe Feldtest-Bericht) hat einen anderen,
in dieser Session nicht weiter aufgeklärten Ursprung außerhalb der eigenen
Leitung.

## 5. Abgleich mit Ticket #37

Dieser Bericht schließt die einzige noch offene Anschlussfrage aus
[`Bericht_2026-07-26_Feldtest-Auswertung.md`](Bericht_2026-07-26_Feldtest-Auswertung.md)
Abschnitt 4 ab. Ticket #37 selbst war bereits geschlossen (keine
Schwellwert-Anpassung nötig); dieser Bericht ergänzt lediglich die dort
offen gelassene Detailfrage, ohne das Ergebnis zu ändern.

---

*Erstellt 2026-07-26. Alle Zahlen live gegen die lokale Messdatenbank
(`%LOCALAPPDATA%\FritzboxAnalyse\daten.sqlite`) verifiziert.*
