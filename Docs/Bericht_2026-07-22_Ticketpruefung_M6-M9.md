# Bericht: Prüfung der Umsetzungstickets M6–M9 (#66–#91)

**Datum:** 2026-07-22
**Anlass:** Auftrag Jörg — die zuvor angelegten Tickets für die Meilensteine
M6–M9 (Diagnose-Ausbau Stufe A–D) auf Richtigkeit prüfen: Konzepttreue,
technische Machbarkeit und Korrektheit der beschriebenen Umsetzung.
**Prüfmethode:** Ticket-Texte direkt aus Redmine gelesen (nicht aus dem
Gedächtnis), Behauptungen gegen den echten Code auf `main` geprüft,
TR-064-Feldnamen an der **realen FritzBox 7590** (FritzOS 8.25) verifiziert,
Windows-Befehle auf **diesem realen System** (ENTWICKLUNGSRECHNER) praktisch ausgeführt.

---

## Gesamtergebnis

Von 26 Umsetzungstickets sind **die meisten inhaltlich und technisch korrekt**.
Die Verifikation an der realen Hardware bestätigte fast alle behaupteten
TR-064-Felder **exakt**. Es gibt jedoch **eine projektweite, systematische
Fehlannahme** (betrifft 6 Tickets) und **drei einzelne technische Fehler**, die
Sonnet 5 bei der Umsetzung in die Irre führen würden. Diese sind unten benannt
und wurden in den Tickets korrigiert.

---

## A. Verifizierte, korrekte Behauptungen (Auszug)

**TR-064-Felder an der realen 7590 bestätigt** (alle als vorhanden verifiziert):
- `WANDSLInterfaceConfig1/GetInfo`: `NewDownstreamNoiseMargin=210`,
  `NewUpstreamNoiseMargin=200`, `NewDownstreamAttenuation=150`,
  `NewUpstreamAttenuation=140`, `NewDownstreamPower=508`, `NewUpstreamPower=502`,
  `NewDownstreamMaxRate`, `NewUpstreamMaxRate`, `NewDataPath=Fast` → **Ticket #68
  (A.3) vollständig korrekt.**
- `WANCommonIFC1/X_AVM_DE_GetDsliteStatus=False` → **Ticket #70 Feldname korrekt.**
- `DeviceInfo1/GetDeviceLog/NewDeviceLog` → **Ticket #71 korrekt.**
- `WANCommonIFC1/GetAddonInfos/NewDNSServer1+2` → **Ticket #77 korrekt.**
- `WANCommonInterfaceConfig1/X_AVM-DE_GetOnlineMonitor` mit allen sechs
  `New…_bps`-Feldern → **Ticket #78 vollständig korrekt.**
- `WLANConfiguration1/GetStatistics/NewTotalPacketsSent+Received` → **Ticket #82
  korrekt.**
- `WLANConfiguration1/GetChannelInfo/NewChannel=6` → **Ticket #85 korrekt.**
- `X_AVM-DE_Homeplug1/GetNumberOfDeviceEntries/NewNumberOfEntries=0` → **Ticket
  #86 korrekt.**

**Windows-Befehle praktisch bestätigt:**
- `Get-NetAdapterStatistics | ConvertTo-Json` liefert exakt das erwartete
  JSON-Format → **Ticket #72 (A.6) korrekt.**

**Code-Anbindungspunkte bestätigt:** `_ereignis_speichern` /
`ist_stoerungsverdacht` (für #79), `_neue_ereignisse_seit` (Muster für #71),
`laufen_bis_abbruch` / `self._threads` (für #67), `_messwerte_speichern` (für
#68) existieren wie beschrieben.

---

## B. Befund 1 (systematisch, 6 Tickets): Fehlannahme über `_action`-Verhalten bei fehlendem Service

**Fehler:** Die Tickets #70 (A.4), #71 (A.5), #78 (B.4), #82 (B.8), #85 (C.3),
#86 (C.4) behaupten, ihre neue Methode liefere bei fehlender Action/fehlendem
Service **`None`** „über das bestehende defensive Muster in `_action()`
(`except (AttributeError, KeyError)`)".

**Realität (an der 7590 verifiziert):** Ein fehlender Service wirft
`FritzServiceError`, eine fehlende Action `FritzActionError` — **beide sind
Subklassen von `FritzConnectionException`**. Der bestehende `_action()`-Code
(`fritzbox.py` Zeile 235) fängt `FritzConnectionException` ab und wirft daraus
`FritzboxNichtErreichbar` **hoch**. Der `except (AttributeError, KeyError)`-Zweig
wird praktisch **nie** erreicht. Auf einer Kabel-Box oder älterem FritzOS würde
die neue Methode also eine **Exception werfen statt sauber `None` zu liefern** —
und (ohne die Poll-Robustheit aus #66) potenziell den Thread mitreißen.

**Korrektes Vorbild im Code:** `link_up()` (`fritzbox.py` Zeile 290) macht es
richtig — es prüft `if _LINK_SERVICE not in self._verbindung.services: return
None` **vor** dem `_action`-Aufruf.

**Korrektur:** In allen sechs Tickets ergänzt: die neue Methode muss die
Service-Existenz vorab prüfen (`if "<service>" not in
self._verbindung.services: return None`), nach dem Vorbild von `link_up()` —
nicht auf das `_action`-interne `except` vertrauen.

---

## C. Befund 2 (Ticket #75, B.1): Falscher Feldname im tcpstats-Parsing

**Fehler:** Ticket #75 gibt `netsh interface ipv4 show tcpstats` als Befehl vor
und sagt, man solle die Zeile mit „Segments Retransmitted" (englisch) bzw. dem
deutschen Pendant parsen, wobei „retransmit bzw. **erneut**" als Suchbegriff
genannt wird.

**Realität (auf ENTWICKLUNGSRECHNER ausgeführt):** Der Befehl liefert die Zeile
**„Neuübertragene Segmente: 39657"** — das deutsche Wort ist **„Neuübertragene",
nicht „erneut"**. Das im Ticket vorgeschlagene Parsing-Muster würde die deutsche
Ausgabe **verfehlen**.

**Korrektur:** Ticket präzisiert — deutscher Feldname ist „Neuübertragene
Segmente", englischer „Segments Retransmitted". Lokalisierungsfestes Parsing
muss beide Wortstämme abdecken (z. B. Zeile mit „bertragene Segmente" ODER
„retransmit" case-insensitive, dann die enthaltene Zahl). Reale
Beispielausgaben beider Sprachen als Test-Fixture aufgenommen.

---

## D. Befund 3 (Ticket #87, C.5): Unzuverlässige Annahme über PowerManagement-Ausgabe

**Fehler:** Ticket #87 nimmt an, `Get-NetAdapterPowerManagement …
AllowComputerToTurnOffDevice` liefere „Enabled"/„Disabled".

**Realität (auf ENTWICKLUNGSRECHNER ausgeführt):** Für **alle** Adapter dieses Systems ist
der Wert **leer/null** (die vorhandenen Adapter sind teils virtuell, teils WLAN,
ohne diese Eigenschaft belegt). Das Ticket-Parsing würde hier durchgehend `None`
ergeben. Das ist kein Absturz (None ist vorgesehen), aber die
Ausgabeformat-Annahme ist unzuverlässig und der Test „Ausgabe = Enabled/Disabled"
spiegelt die Realität nicht.

**Korrektur:** Ticket präzisiert — der Wert kann leer/null sein (dann `None`);
nur ein physischer Ethernet-/WLAN-Adapter mit tatsächlich gesetzter Eigenschaft
liefert einen belegten Wert. Test soll auch den Leer-Fall abdecken. Die Methode
sollte über alle Adapter iterieren und den ersten belegten Wert nehmen, statt
blind `Select-Object -First 1`.

---

## E. Befund 4 (Ticket #90, D.2): Unterschätzter Umbau für SNR-Ereignis-Durchleitung

**Fehler:** Ticket #90 will in `_handlungsempfehlung` einen Fall für
`SNR_EINBRUCH`-Ereignisse ergänzen und sagt „ggf. Funktionssignatur minimal
erweitern".

**Realität (Code geprüft):** `_handlungsempfehlung(einzelverdikte)` bekommt nur
`list[EinzelVerdikt]`. Diese entstehen ausschließlich aus STOERUNG-Markern.
`SNR_EINBRUCH` ist ein **Leitungs-Ereignis** und taucht in den Einzelverdikten
**überhaupt nicht** auf — es müsste die **volle Ereignisliste** durchgereicht
werden. Der Umbau betrifft also `korrelieren()` (muss die Liste weitergeben) UND
`_handlungsempfehlung()` (neue Signatur) — „minimal" ist untertrieben.

**Korrektur:** Ticket präzisiert den tatsächlichen Umbaupfad: `korrelieren()`
reicht die schon vorhandene `ereignisse`-Liste an `_handlungsempfehlung()`
weiter (zusätzlicher Parameter), das SNR_EINBRUCH-Ereignisse daraus zählt.
Aufwand von 2h auf 2,5h erhöht.

---

## F. Kleinere Präzisierungen (kein Blocker)

- **Ticket #74 (A.8):** Die Verifikation bestätigt eindeutig
  `DeviceInfo1/GetInfo/NewUpTime` (großes T) — und `NewUptime` (WAN-Schreibweise)
  existiert dort **nicht**. Das Ticket forderte zur Prüfung auf; der verifizierte
  Fakt wurde als Gewissheit ins Ticket eingetragen, damit Sonnet 5 nicht erneut
  raten muss.

---

## G. Nicht beanstandet

- Die vier zugrundeliegenden Konzeptdateien (Stufe A–D) sind in sich stimmig und
  konzepttreu; die Tickets bilden ihre Abschnitte korrekt ab.
- Meilenstein-Zuordnung, Zeitschätzungen und das precedes-Abhängigkeitsnetz sind
  plausibel und vollständig.
- Das Rückfrage-Ticket #92 (STUN) ist korrekt als Entscheidungsticket
  ausgewiesen, kein Umsetzungsticket.

---

## Fazit

Die Ticketplanung ist tragfähig. Die Verifikation an realer Hardware war den
Aufwand wert: Sie bestätigte die Mehrheit der Feldnamen exakt, deckte aber eine
systematische Fehlannahme (`_action`/None) auf, die sonst bei jeder
Kabel-Box-/Alt-FritzOS-Nutzung zu Abstürzen geführt hätte, sowie zwei konkrete
Windows-Parsing-Fehler. Alle vier substanziellen Befunde (B–E) und die
Präzisierung (F) wurden direkt in den betroffenen Redmine-Tickets korrigiert.
