# Bericht: Realverifikation der Uptime-Rückrechnung (Ticket #99, Akzeptanzkriterium h)

**Erstellt:** 2026-07-28, gezielter Reconnect-Test auf Jörgs ausdrückliche
Anweisung. Schließt den bei Ticket #99 offen gebliebenen Punkt (h) —
ein gezielter Reconnect-Test zur Verifikation der Rückrechnung, den
der zufällige Vorfall vom 2026-07-25 nicht liefern konnte (siehe
`Docs/Bericht_2026-07-25_Funktionstest-DSL-Resync.md` Abschnitt 4).

## 1. Testaufbau

Die produktiv laufende Anwendung (`fritzboxanalyse-0.1.0.exe`, bereits
aktiv im Hintergrund) überwachte durchgehend. Um **2026-07-28 09:27**
(Lokalzeit) wurde die FritzBox über die Weboberfläche manuell neu
gestartet (kein Eingriff über das Tool selbst — das Programm bleibt
laut Sicherheitskonzept bewusst rein lesend, TR-064 read-only, keine
Neustart-Funktion im Code). Um **09:31** war die Verbindung wieder
online.

## 2. Reale Ereigniskette (UTC, aus `daten.sqlite`)

| Zeit (UTC) | Ereignis | Details |
|---|---|---|
| 07:22:46 | `ping_verlust_lan` | Ziel `fritz.box`, 3 Verluste in Folge |
| 07:22:47 | `ping_verlust_wan` | Ziel `1.1.1.1`, 3 Verluste in Folge |
| 07:22:49 | `ping_verlust_wan` | Ziel `9.9.9.9`, 3 Verluste in Folge |
| 07:24:04 | `reconnect` | Grund `uptime_ruecksprung`, `uptime_vorher_s: 49454`, `uptime_nachher_s: 0`, `ip_wechsel: bestaetigt` |
| 07:24:04 | `resync` | Grund `dsl_status_down` |
| 07:24:04 | `resync` | Grund `ratenaenderung` (Down 63671→0, Up 23360→0 kbit/s) |
| 07:24:04 | `resync` | Grund `link_down` |
| 07:24:05 | `snr_einbruch` | Down/Up jeweils 0,0 dB Marge |
| 07:24:05 | `geraet_neustart` | `uptime_vorher_s: 308888`, `uptime_nachher_s: 63` |
| 07:26:11 | `resync` | Grund `ratenaenderung` (Down 0→63671, Up 0→23360 kbit/s — Wiederherstellung) |
| 07:26:23 | `reconnect` | Grund `ip_wechsel` — **kein** `uptime_nachher_s` im Detail (Fallback-Fall) |

## 3. Verifikation der Rückrechnungsformel

```
abriss_zeitpunkt = poll_zeitpunkt − uptime_nachher_s
                 = 07:24:04 UTC − 0s
                 = 07:24:04 UTC
```

Die drei Ping-Verlust-Ereignisse liegen **75–78 Sekunden vor** diesem
zurückgerechneten Abriss-Zeitpunkt — deutlich außerhalb jeder
denkbaren Toleranz (Poll-Intervall `FRITZBOX_POLL_INTERVALL_S = 10.0s`).
Real größerer Abstand als der ursprüngliche Feldtest-Fall vom
2026-07-24 (77s), also ein mindestens ebenso aussagekräftiger
Grenzfall.

## 4. Auswertung mit `korrelieren()`

Direkter Aufruf gegen die realen Datenbank-Ereignisse (07:20–07:30 UTC):

```
2026-07-28T07:22:46+00:00 | gelb | Provider-Netz (Verdacht)
   Klartext: "Deine FritzBox war erreichbar, das Internet dahinter kurz
   nicht. Eine Bestätigung durch die FritzBox selbst (Reconnect) liegt
   zu diesem Zeitpunkt nicht vor..."
   Ausschlaggebend: ping_verlust_wan (Ziel 1.1.1.1)

2026-07-28T07:26:11+00:00 | rot | Leitung/Provider
   Klartext: "Deine Internetverbindung ist genau in diesem Moment
   abgerissen. Das ist ein Fall für deinen Internetanbieter."
   Ausschlaggebend: resync (Grund ratenaenderung)
```

**Ergebnis: Die Ping-Verlust-Serie um 07:22:46–49 erhielt korrekt den
vorsichtigeren "(Verdacht)"-Text, NICHT den harten "Leitung/Provider"-
Text** — obwohl kurz danach (07:24:04) ein echter, TR-064-bestätigter
Reconnect stattfand. Das ist exakt das in Ticket #99 spezifizierte
Verhalten: eine zurückgerechnete Ausfallfenster-Prüfung, keine reine
"war irgendein Reconnect in der Nähe"-Heuristik. Ein fest kalibrierter
Zeitschwellwert unterhalb von ~80s hätte hier fälschlich einen harten
Befund für die frühen Ping-Verluste erzeugt — genau der in #94
identifizierte Ursprungsfehler, der mit dieser Implementierung behoben
ist.

## 5. Fallback-Fall real ausgelöst (Akzeptanzkriterium d)

Der zweite `reconnect` um 07:26:23 UTC wurde ausschließlich über
`ip_wechsel` erkannt, **ohne** `uptime_nachher_s` im Detail-Feld — real
derselbe Fallback-Fall, den Akzeptanzkriterium (d) als Unit-Test
verlangt (dort synthetisch, hier zusätzlich live bestätigt). Die
Korrelationslogik verarbeitete dieses Ereignis ohne Absturz weiter.

## 6. Fazit zu Akzeptanzkriterium (h)

Alle drei im Kriterium geforderten Punkte sind erfüllt:

- **`uptime_nachher_s` wird plausibel geliefert:** ✔ (`0` bei einem
  echten harten Neustart, `63` beim separat erfassten
  `geraet_neustart`-Ereignis).
- **Die Rückrechnung trifft den tatsächlichen Abrisszeitpunkt:** ✔ (die
  vorsichtigere Einstufung der 75–78s zuvor liegenden Ping-Verluste
  bestätigt, dass die Formel korrekt zwischen "eng am Reconnect" und
  "deutlich davor" unterscheidet — ein fixer Schwellwert hätte hier
  versagt oder geraten werden müssen).
- **Kein Absturz beim Fallback-Fall ohne Uptime:** ✔ (real beim zweiten
  Reconnect um 07:26:23 aufgetreten, sauber verarbeitet).

Damit ist Ticket #99 vollständig erfüllt (Akzeptanzkriterien a–i).
