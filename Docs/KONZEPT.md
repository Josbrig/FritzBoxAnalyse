# FritzBox-Leitungsdiagnose – Konzept

**Arbeitstitel:** LeitungsWächter (endgültiger Name offen)
**Stand:** 2026-07-26 (v2.13 — §5.3 neu gefasst: Anwendungs-Marker jetzt komfortabel bedienbar (Pfad-Dialog, Drag&Drop-Ersatz über Zwischenablage, Ein/Aus-Statusanzeige) und optional automatisch erkennbar (Vordergrundfenster + Netzwerkverbindungs-Vorhandensein); v2.12: §5.6 neu, ereignisunabhängiger Status- und Qualitätsbericht als zweiter, eigenständiger Berichtstyp neben dem Störungsbericht — praeventive Einschätzung der Grundqualität (SNR-Marge, Sync-Rate-Reserve, Fehlerzähler-Trend, Latenzpfad) mit Alltagssprache-Empfehlungen, bewusst OHNE Anleitung zu einer FritzBox-Konfigurationsänderung; siehe EPIC #120/#108)
**Zweck dieses Dokuments:** Vollständige Vorgabe für die Implementierung durch einen Agenten. Alle Entscheidungen, die der Implementierer nicht selbst treffen soll, stehen hier. Offene Punkte sind am Ende gesammelt.

---

## 1. Zweck und Diagnosefrage

Das Tool überwacht dauerhaft die Internetverbindung eines Anschlusses hinter einer **AVM FritzBox** und dient zwei Zielen:

1. **Ein Verbindungsproblem zeitnah erkennen** und es im Nachhinein **exakt zeitlich verorten** (wann genau trat es auf, wie lange dauerte es).
2. **Ursache und Ort des Problems eingrenzen** – also feststellen, an welchem Abschnitt der Kette das Problem entsteht: **PC → WLAN/Heimnetz → FritzBox → DSL-/Kabelleitung → Provider/Zugangsnetz → weiteres Internet/Gegenstelle**. Damit weiß der Nutzer, **wo** das Problem zu beheben ist, statt blind bei allen Beteiligten zu suchen.

> **Umsetzungsstand gegenüber diesem Zielbild (Ticket #166):** Die oben genannte Kette ist das *angestrebte* Auflösungsniveau. Tatsächlich implementiert (`korrelation.py`) sind vier gröbere Verdikt-Kategorien: **Leitung/Provider**, **Leitung grenzwertig**, **Provider-Netz** und **Heimnetz**. Insbesondere wird **PC und WLAN/Heimnetz nicht getrennt** – beides fällt unter „Heimnetz" mit dem Hinweis „WLAN/Kabel im Haus prüfen". WLAN-Einzelwerte (Kanalwechsel, Signalstärke, Statistik) werden zwar erhoben, fließen aber nicht als eigenständige Verdikt-Ebene ein. Nutzersichtbare Texte (README, Bericht) dürfen daher keine feinere Auflösung versprechen, als hier tatsächlich vorliegt.

Ein besonders wichtiger Anwendungsfall: der **beweiskräftige Nachweis, dass die eigene Seite in Ordnung ist**. Wenn die eigene Leitung und das eigene Heimnetz nachweislich sauber sind, das Problem aber besteht, liegt es an der Gegenstelle bzw. deren Infrastruktur – und der Bericht belegt das, sodass man dem Betreiber des anderen Systems sagen kann: „Bei mir ist alles in Ordnung, sieh bei deinem System nach."

> **Einordnung von „beweiskräftig" (Ticket #165):** gemeint ist die *fachliche* Belegkraft gegenüber einem Gesprächspartner (Mitspieler, Provider-Hotline) – nachvollziehbare, zeitlich zugeordnete Eigenmessung statt bloßer Behauptung. Es ist ausdrücklich **kein** eichrechtlich, behördlich oder gerichtlich anerkanntes Messergebnis; der erzeugte Bericht weist das selbst aus (`RECHTLICHER_HINWEIS` in `bericht.py`), ebenso [README.md](../README.md) und [SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md](SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md).

**Die eine Frage, die das Tool zu jedem beobachteten Verbindungsproblem beantworten muss:**

> Fällt zum Zeitpunkt eines beobachteten Problems die Internetverbindung der FritzBox tatsächlich aus (Neusynchronisation, Reconnect, Fehler-Burst auf der Leitung) – **oder bleibt sie stabil**? Und falls sie ausfällt: **an welchem Abschnitt der Kette**?

- Verbindung fiel auf der Leitung aus → Ursache ist **Leitung/Provider** (typisch: grenzwertiger Störabstand, Leitung pendelt sich unter Last erst ein). Handlungsempfehlung: Provider-Störungsmeldung mit den gesammelten Belegen.
- Verbindung blieb stabil → das Problem liegt auf höherer Ebene bzw. außerhalb der eigenen Leitung: **Heimnetz (WLAN/Powerline/PC)**, **NAT/DS-Lite/CG-NAT** oder die **Gegenstelle**. Handlungsempfehlung je nach eingegrenztem Ort.

Diese Unterscheidung und die Ortsbestimmung sind der Kern; alles Weitere ist Beiwerk.

---

## 2. Zielgruppe und UX-Leitplanken

Der Nutzer ist ein **technischer Laie** ohne Interesse an Netzwerktechnik. Daraus folgt kompromisslos:

1. **Eine einzige EXE**, keine Python-Installation, keine Abhängigkeiten, kein Installer mit Optionen. Doppelklick → läuft.
2. **Ersteinrichtung als Assistent mit maximal drei Schritten** (siehe §6.1). Kein Fachvokabular: nicht „TR-064-Endpunkt", sondern „Verbindung zu deiner FritzBox".
3. **Ampellogik statt Zahlen.** Der Nutzer sieht Grün/Gelb/Rot und einen Satz in Alltagssprache. Rohdaten existieren, sind aber hinter „Details" verborgen.
4. **Ein großer Knopf für den Ernstfall:** „Störung jetzt markieren" – ein Klick, wenn dem Nutzer gerade ein Problem auffällt. Das ist die einzige aktive Handlung, die der Nutzer im Betrieb je ausführen muss (und selbst die ist optional, siehe §5.4).
5. **Der Bericht erklärt sich selbst** und ist als HTML-Datei weiterleitbar – an eine technisch versierte Person oder an den Betreiber der Gegenstelle, um das eigene System zu entlasten. Adressat des Berichts ist der versierte Leser, Adressat der Oberfläche der Laie.
6. Keine Cloud, kein Konto, keine Telemetrie. Alle Daten bleiben lokal.

---

## 3. Funktionsumfang

### 3.1 Version 1 (MVP – das, was gebaut wird)

- Hintergrund-Monitor (Tray-Icon), pollt die FritzBox und führt einen Ping-Monitor (Details §5).
- Erkennung und Protokollierung von: WAN-Reconnects, DSL-Neusynchronisationen, Änderung der öffentlichen IP, CRC/FEC-Fehler-Bursts, Ping-Ausfällen/Latenzspitzen.
- **Optionaler Anwendungs-Marker** (§5.3, komfortabel bedienbar seit v2.13): drei Betriebsarten — aus, manuell (Programmauswahl per Pfad-Dialog oder Zwischenablage, mit Statusanzeige und Ein/Aus-Schalter) oder automatisch (Erkennung über Vordergrundfenster + Netzwerkverbindungs-Vorhandensein) — zur Hervorhebung des zugehörigen Nutzungszeitraums im Bericht. Rein optional – die Leitungsüberwachung läuft unabhängig davon durchgehend.
- Störungs-Marker zur manuellen Zeitstempelung eines beobachteten Problems – **rein visueller Hinweis im Bericht, ohne Einfluss auf die Bewertung** (§5.4).
- **Durchgehende, markerunabhängige Bewertung** aller Leitungs-Ereignisse mit klarem Verdikt (§5.5).
- HTML-Bericht (Zeitstrahl + Verdikt + Rohdaten-Anhang), erzeugbar per Knopfdruck.
- **Ereignisunabhängiger Status- und Qualitätsbericht** (§5.6, ab v2.12): eine zweite, eigenständige Berichtsart neben dem Störungsbericht — praeventive Einschätzung der Grundqualität der Leitung, jederzeit per eigenem Knopf abrufbar, unabhängig davon, ob gerade ein Störungsverdacht vorliegt.
- Autostart mit Windows (opt-in im Assistenten, Standard: an).

### 3.2 Ausdrücklich NICHT in Version 1

- Keine Paketmitschnitte (kein pcap, kein Treiber – das schreckt ab und braucht Adminrechte).
- Keine automatische Fehlerbehebung, keine Änderungen an der FritzBox (reiner Lesezugriff).
- Kein Auslesen des FritzBox-Ereignisprotokolls über die Lua-/Session-API (query.lua). Begründung: fragil über FritzOS-Versionen, TR-064 liefert das Nötige. Erst erwägen, falls sich TR-064 als unzureichend erweist (§9).
- Keine Unterstützung für Nicht-FritzBox-Router.

---

## 4. Technikentscheidungen

| Bereich | Entscheidung | Begründung |
|---|---|---|
| Sprache | Python 3.12+ | fritzconnection ist die reifste TR-064-Bibliothek; Nutzer-Regelwerk (Skill `python`) vorhanden |
| Verteilung | **Nuitka onefile** → eine EXE, signiertes Manifest, kein Adminrecht nötig | Laie, Doppelklick |
| FritzBox-API | **TR-064** via `fritzconnection` | dokumentiert, versionsstabil, Benutzername+Passwort genügen |
| GUI | `tkinter` + `pystray` (Tray) | keine weiteren Laufzeitabhängigkeiten, klein, für 3 Fenster (Assistent, Status, Bericht-Knopf) völlig ausreichend |
| Datenhaltung | SQLite (eine Datei `daten.sqlite` neben der EXE bzw. in `%LOCALAPPDATA%\FritzboxAnalyse\`) | robust, korrelierbar, kein Server |
| Passwort-Ablage | **Windows Credential Manager** via `keyring` | niemals Klartext auf Platte oder im Log |
| Bericht | statisches HTML mit Inline-CSS/SVG (kein JS-Framework, keine externen Ressourcen) | offline versendbar, öffnet überall |
| Logging | rotierendes Textlog (Technik), getrennt von den Messdaten | Diagnose des Tools selbst |

**Wichtig für den Implementierer:** In sämtlichen Logs, Berichten und Fehlermeldungen dürfen weder das FritzBox-Passwort noch Sitzungs-IDs erscheinen. Die öffentliche IP darf im Bericht erscheinen, aber gekürzt (letztes Oktett maskiert), da der Bericht weitergegeben wird.

---

## 5. Messlogik

### 5.1 FritzBox-Polling (alle 10 s)

Über TR-064, rein lesend:

| Messwert | TR-064-Service/Action | Abgeleitetes Ereignis |
|---|---|---|
| WAN-Verbindungsstatus + Uptime | `WANIPConnection1` / `WANPPPConnection1` → `GetStatusInfo` | Uptime-Rücksprung ⇒ **Reconnect** |
| Öffentliche IP | dito → `GetExternalIPAddress` | IP-Wechsel ⇒ **Reconnect** (Bestätigung) |
| DSL-Status, Sync-Raten (up/down) | `WANDSLInterfaceConfig1` → `GetInfo` | Ratenänderung oder Status ≠ Up ⇒ **Resync** |
| CRC-/FEC-Fehlerzähler | `WANDSLInterfaceConfig1` → `GetStatisticsTotal` | Delta > Schwellwert (Start: 50 CRC / 10 s) ⇒ **Fehler-Burst**; Zähler-Rücksprung auf ~0 ⇒ Indiz für **Resync** |
| Link-Status physisch | `WANCommonInterfaceConfig1` → `GetCommonLinkProperties` | Link down ⇒ **Ausfall** |

**Herzschlag-Messwert `poll_erfolg` (Ticket #54, seit v2.7):** Zusätzlich zu den fachlichen Messwerten oben schreibt jeder Durchlauf des FritzBox-Poll-Threads unabhängig vom Ergebnis einen Messwert `poll_erfolg` (Quelle `fritzbox`, 1.0 bei Erfolg, 0.0 bei Fehlschlag) — auch dann, wenn die FritzBox nicht erreichbar ist oder ein Rechteproblem vorliegt. Grund: Ohne diesen garantierten Beleg ist eine kurze Störung von einer langen Überwachungslücke nicht unterscheidbar, da die übrigen Messwerte/Ereignisse nur bei Erfolg bzw. bei einer erkannten Zustandsänderung anfallen (siehe Ticket #52/#54, ausgelöst durch Nutzerfeedback: „Verbunden als: X" stand dauerhaft im Hauptfenster, ohne dass belegt war, dass tatsächlich durchgehend überwacht wurde).

**Kabel-FritzBoxen (6591/6690 u. ä.):** Es gibt keinen DSL-Service; DOCSIS-Werte sind über TR-064 nicht erreichbar. Das Tool erkennt das beim Einrichten (Service nicht vorhanden) und arbeitet dann nur mit WAN-Status, Uptime, IP und Ping-Monitor – das genügt für die Kernfrage. Der Bericht vermerkt den reduzierten Modus. Der Verbindungstyp (DSL/Kabel) wird im Assistenten erkannt und gespeichert, nicht abgefragt.

**Voraussetzung in der FritzBox:** „Zugriff für Anwendungen zulassen" (Heimnetz → Netzwerk → Netzwerkeinstellungen) – ab Werk aktiv. Der Assistent prüft das und zeigt bei Fehlschlag eine bebilderte Anleitung (Screenshots liegen dem Projekt bei, siehe §8 Meilenstein 2).

### 5.2 Ping-Monitor (alle 2 s, parallel)

ICMP-Ping (via `ping.exe`-Aufruf, um Adminrechte für Raw Sockets zu vermeiden) gegen drei Ziele:

1. FritzBox selbst (LAN-Gateway) – trennt Heimnetzproblem von Leitungsproblem,
2. 1.1.1.1 (Referenz Internet),
3. 9.9.9.9 (zweite Referenz, gegen Fehlalarm durch Einzelziel-Ausfall).

Abgeleitete Ereignisse: **Paketverlust-Fenster** (≥3 verlorene Pings in Folge je Ziel) und **Latenzspitzen** (RTT > 4× gleitender Median über 5 min). Entscheidend ist die Kombination als Ortsbestimmung: FritzBox erreichbar + Internet-Ziele tot ⇒ Leitung/Provider; alles tot ⇒ Heimnetz/WLAN/PC; alles erreichbar, aber trotzdem Problem ⇒ höhere Ebene (NAT/Gegenstelle).

### 5.3 Optionaler Anwendungs-Marker (alle 30 s, komfortabel bedienbar seit v2.13)

Optional prüft das Tool die Prozessliste auf ein zu überwachendes Programm. Läuft dieser Prozess, werden Start/Ende als „markierter Zeitraum" gespeichert; der Bericht kann solche Zeiträume hervorheben. Dies ist ein reines Kontext-Hilfsmittel – die Leitungsüberwachung läuft **durchgehend und unabhängig** davon, in allen drei Betriebsarten.

**Drei Betriebsarten** (EPIC #108, `AnwendungsMarkerModus` in `konfig.py`):

- **Aus** (Standard): kein Marker, ersatzlos, ohne die Überwachung einzuschränken.
- **Manuell:** der Nutzer legt das zu überwachende Programm selbst fest — per Windows-Datei-Auswahl-Dialog (`filedialog`, gefiltert auf `.exe`) oder durch Einfügen eines im Explorer kopierten Dateipfads aus der Zwischenablage (liest sowohl das `CF_HDROP`-Format als auch reinen Text, jeweils nur bei aktivem Nutzerklick, nicht dauerhaft im Hintergrund). Ein Ein/Aus-Schalter im Hauptfenster zeigt den konfigurierten Prozessnamen und den Live-Status („läuft gerade"/„läuft gerade nicht") und lässt den Marker jederzeit abschalten, ohne die eingestellte Programmauswahl zu verlieren. (Drag&Drop wurde technisch geprüft und als nicht sinnvoll umsetzbar befunden — reines `tkinter` unterstützt kein natives Datei-Drop, die Alternativen hätten entweder eine neue Abhängigkeit oder einen fragilen Eigenbau erfordert; die Zwischenablage-Variante deckt denselben Bedienzweck ab.)
- **Automatisch:** das Tool ermittelt selbst, welches Programm gerade „genutzt" wird, aus der Kombination zweier lokal gelesener Werte: (a) welches Fenster gerade im Vordergrund steht (`GetForegroundWindow`/`GetWindowThreadProcessId`/`QueryFullProcessImageNameW`, das eigene Programmfenster wird dabei bewusst ausgeschlossen) und (b) ob dieses Programm gerade eine bestehende TCP-Verbindung hält (`Get-NetTCPConnection`, reines Vorhandensein-Kriterium). Eine ursprünglich angedachte Rangfolge nach „höchster Netzwerklast" erwies sich als über Windows-Bordmittel nicht zuverlässig umsetzbar (siehe Ticket #114 — weder `Get-Counter` noch die WMI-Perf-Klasse `Win32_PerfFormattedData_PerfProc_Process` liefern eine echte, netzwerkspezifische Bytes/s-Rate pro Prozess; letztere vermischt Datei-, Netzwerk- und Pipe-I/O). Eine Hysterese (mehrere aufeinanderfolgende Polls müssen ein neues Ergebnis bestätigen) verhindert, dass kurze Fokuswechsel ständig Sitzungen öffnen/schließen.

Alle Bedienwege sind **rein lokal und rein lesend** — keine der drei Betriebsarten sendet Daten an einen Server (Details siehe `Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md` Abschnitt 2.2.1).

### 5.4 Störungs-Marker: rein visueller Hinweis, keine Analysefunktion (überarbeitet v2.10)

**Grundsatz (Vorgabe Jörg, 2026-07-25):** Das Tool ist ein **autonomes** Leitungsüberwachungstool. Der Nutzer soll gerade *nicht* dauerhaft davor sitzen müssen, um Probleme zu erkennen — würde er das tun wollen, bräuchte er das Tool nicht. Die Erkennung und Bewertung der Leitungsqualität (§5.5) läuft deshalb **vollständig unabhängig von jedem Marker**, durchgehend über den gesamten Aufzeichnungszeitraum.

- **Manuell:** Klick auf Tray-Icon → großes Fenster mit einem Knopf „Störung jetzt markieren". Speichert den Zeitstempel, zu dem der Nutzer ein Problem *bemerkt* hat (Ereignistyp `stoerung_manuell`). **Wichtig:** Der Nutzer sitzt in aller Regel nicht ununterbrochen am PC, sondern wird durch das Problem bei einer anderen Tätigkeit gestört. Er reagiert typischerweise verzögert und mit unbestimmtem Abstand: Er versucht das Problem zunächst selbst zu lokalisieren, bevor er den Marker setzt. Der Zeitstempel des Markers ist deshalb **kein verlässlicher Anker** für den tatsächlichen Störungszeitpunkt, sondern lediglich ein Hinweis „hier vermutet ein Mensch rückblickend, dass etwas nicht stimmte".
- **Automatisch:** Fällt ein Ping-Ausfall oder Reconnect an, wird das Ereignis auch ohne Knopfdruck als vermuteter Vorfall (`stoerung_vermutet`) markiert.
- **Verwendung beider Marker-Typen:** Ausschließlich als **visuelle Annotation** auf der Zeitachse des Berichts (§6.3) — ein Hinweis-Symbol an der Marker-Zeit, das den durchgehend berechneten Verdikt-Verlauf (§5.5) an dieser Stelle für den Leser hervorhebt. Marker fließen **nicht** in die Ampel-/Klartext-Berechnung ein, verändern kein Zeitfenster und haben keine Priorität gegenüber unmarkierten Zeiträumen. Sie können dem Leser helfen, gezielt den Bereich um eine vom Nutzer subjektiv wahrgenommene Störung genauer zu betrachten — mehr nicht.

### 5.5 Durchgehende Leitungsbewertung und Verdikt (überarbeitet v2.10)

Die Bewertung läuft **ereignisgetrieben über den gesamten Auswertungszeitraum**, nicht markergetrieben: Jedes Leitungs-Ereignis (Resync, Reconnect, Fehler-Burst, Ping-Verlust-Fenster) erzeugt für sich einen bewerteten Vorfall-Abschnitt, unabhängig davon, ob zu diesem Zeitpunkt ein Störungs-Marker (§5.4) existiert.

| Befund | Verdikt (Ampel) | Klartext im Bericht |
|---|---|---|
| Resync oder Reconnect | 🔴 **Leitung/Provider** | „Die Internetverbindung ist genau in diesem Moment abgerissen. Das ist ein Fall für den Internetanbieter." |
| Fehler-Burst ohne Resync | 🟡 **Leitung grenzwertig** | „Die Leitung hatte Übertragungsfehler, brach aber nicht ganz ab." |
| Ping-Verlust nur zu Internet-Zielen, FritzBox erreichbar, **kein** demselben Ausfall zuzuordnender Reconnect (Rückrechnung s. u.) | 🟡 **Provider-Netz (Verdacht)** | „Die FritzBox war erreichbar, das Internet dahinter kurz nicht. Eine Bestätigung durch die FritzBox selbst (Reconnect) liegt zu diesem Zeitpunkt nicht vor." |
| Ping-Verlust auch zur FritzBox, **kein** demselben Ausfall zuzuordnender Reconnect (Rückrechnung s. u.) | 🟡 **Heimnetz (Verdacht)** | „Der PC hat kurz die FritzBox nicht erreicht – WLAN/Kabel im Haus prüfen. Eine Bestätigung durch die FritzBox selbst liegt zu diesem Zeitpunkt nicht vor." |
| *(kein Einzel-Verdikt)* Gar kein Leitungs-Ereignis im gesamten Auswertungszeitraum | 🟢 **Leitung war stabil** — nur als **Gesamtaussage**, siehe unten | „Die Verbindung war im Auswertungszeitraum nachweislich in Ordnung. Die Ursache liegt außerhalb der eigenen Leitung (NAT oder Gegenstelle) – dieser Bericht belegt das gegenüber Dritten." |

**Zuordnung Ping-Verlust ↔ bestätigter Reconnect:** Der harte „Leitung/Provider"-Text ist ausschließlich Ereignissen vorbehalten, die durch die FritzBox selbst (TR-064) bestätigt wurden. Ein Ping-Verlust erhält den harten Text nur, wenn er **demselben Ausfall** zuzuordnen ist wie ein bestätigter Reconnect — nicht schon deshalb, weil irgendwo im weiteren Auswertungszeitraum zusätzlich ein Resync/Reconnect auftrat.

**Die Zuordnung erfolgt über den zurückgerechneten Abrisszeitpunkt, nicht über einen kalibrierten Zeitschwellwert** (Vorgabe Jörg, 2026-07-25). Ein fester Verzögerungs-Grenzwert wäre nicht tragfähig: Er hinge von FritzBox-Modell, Anschlussart (DSL/Kabel), FritzOS-Version und Konfiguration ab; ein am eigenen Gerät gemessener Wert wäre am Zielanschluss ungültig. Stattdessen liefert die FritzBox die Information selbst:

```
abriss_zeitpunkt = poll_zeitpunkt − uptime_nachher_s
```

`uptime_nachher_s` (Sekunden seit Verbindungsaufbau, aus `GetStatusInfo`) wird bereits heute bei jedem Uptime-Rücksprung als Ereignis-Detail gespeichert. Ein Ping-Verlust gilt als zugehörig, wenn er in das so bestimmte Ausfallfenster fällt. Die einzige verbleibende Unschärfe ist das **bekannte Poll-Intervall** (§5.1, `FRITZBOX_POLL_INTERVALL_S`) — der Reconnect wird frühestens beim nächsten Poll bemerkt. Diese Toleranz ist konstant und aus der Konstante ableitbar, kein gerätespezifischer Messwert.

> **Fallback, wenn keine Uptime vorliegt:** Wird ein Reconnect allein über den IP-Wechsel erkannt, oder liefert das Gerät (z. B. manche Kabel-Modelle) keine Uptime, ist keine Rückrechnung möglich. Dann gilt die konservative Regel: **den vorsichtigeren „(Verdacht)"-Text wählen** — kein Rückfall auf einen geschätzten Zeitschwellwert. Begründung: oberstes Gebot „Fakten" — ein Befund darf nie stärker dargestellt werden, als er belegt ist.

**Keine Bewertung ereignisfreier Zeit (Vorgabe Jörg, 2026-07-25):** Es werden **ausschließlich Leitungs-Ereignisse** zu Einzel-Verdikten. Ereignisfreie Zeiträume erzeugen **keine** grünen Einzel-Verdikte und keine künstliche Abschnittsbildung (weder feste Intervalle noch Lücken-Abschnitte). Der stabile Zustand wird stattdessen **als Gesamtaussage** im Bericht dargestellt („im Auswertungszeitraum keine Auffälligkeit festgestellt", zusammen mit den Überwachungslücken nach §5.1/§6.3). *Begründung:* Eine intervallbasierte Abschnittsbildung würde an einem ruhigen Tag beliebig viele grüne Verdikte erzeugen, die jedes rote Einzel-Verdikt im Mehrheitsbild überstimmen — die Handlungsempfehlung würde faktisch nie mehr auslösen. Die 🟢-Zeile der Tabelle oben ist damit **keine** Einzel-Verdikt-Kategorie, sondern beschreibt die Gesamtaussage bei vollständig ereignisfreiem Zeitraum.

Das **Gesamt-Verdikt** des Berichts aggregiert alle Vorfall-Abschnitte des Auswertungszeitraums (Mehrheitsbild + Auflistung der Einzelfälle, mit Marker-Annotation an den jeweiligen Zeitpunkten, sofern vorhanden). Ab drei gleichlautenden Einzel-Verdikten formuliert der Bericht eine konkrete Handlungsempfehlung (Textbausteine für die Störungsmeldung beim Provider inklusive Ereignisliste; bzw. NAT-/Gegenstellen-Checkliste).

### 5.6 Ereignisunabhängiger Status- und Qualitätsbericht (neu v2.12)

**Grundsatz (Vorgabe Jörg, 2026-07-26, EPIC #120; Anlass: Rückfrage zu den FritzBox-eigenen Menüpunkten „Übersicht/DSL/Spektrum/Statistik/Störsicherheit"):** Zusätzlich zur ereignisgetriebenen Störungsdiagnose (§1, §5.5 — „fällt die Verbindung zu einem beobachteten Zeitpunkt tatsächlich aus?") soll das Tool auf Wunsch eine **präventive, vom Auftreten eines konkreten Vorfalls unabhängige** Einschätzung der grundsätzlichen Leitungsqualität liefern — samt einer laienverständlichen Empfehlung, was auffällig ist.

**Klare Trennung von der Störungsdiagnose:** Dieser Bericht ist ein **eigener, zweiter Berichtstyp** (eigene Datei `Statusbericht_JJJJ-MM-TT.html`, eigener Knopf im Hauptfenster, eigene Bewertungslogik) — keine Erweiterung des bestehenden Störungsberichts und keine Vermischung mit dessen ereignisgetriebener Verdikt-Logik (§5.5). Beide Berichte beantworten unterschiedliche Fragen: „ist gerade/war kürzlich etwas ausgefallen?" (Störungsbericht) vs. „wie ist die Leitung grundsätzlich einzuschätzen, unabhängig von akuten Vorfällen?" (Statusbericht).

**Bewertete Kennwerte** (alle bereits vom Tool über TR-064 gelesen, keine neuen Systemzugriffe):
- **Störabstand-Marge (SNR), Downstream und Upstream:** dreistufig bewertet (komfortabel/grenzwertig/kritisch), Schwellwerte an öffentlich dokumentierten DSL-Praxisrichtwerten orientiert.
- **Sync-Rate-Reserve:** Abstand der aktuellen Sync-Rate zur von der Leitung als maximal möglich gemeldeten Rate — bewusst OHNE Ursachenzuschreibung (kann Leitungsproblem oder bewusste Providerdrosselung sein, beides ist von hier aus nicht unterscheidbar).
- **CRC-/FEC-Fehlerzähler-Trend:** Fehlerrate pro Stunde über den gesamten Aufzeichnungszeitraum (nicht nur akute Bursts wie in §5.1/§5.2), FEC-Anstieg als separater Frühwarn-Hinweis.
- **Latenzpfad (Fast/Interleaved):** rein informativ, keine Ampel-Bewertung — eine bewusste Provider-Einstellung, kein Qualitätsmangel.

**Was der Menüpunkt „Spektrum" und „Störsicherheit" betrifft:** Spektrale Rauschabstand-Kurven sind über TR-064 nicht erreichbar (nur über die vom Konzept bewusst gemiedene Weboberfläche) und bleiben daher außerhalb des Funktionsumfangs. „Störsicherheit"/Interleaving ist eine *Einstellung*, kein Lesewert — das Tool bleibt strikt lesend (§4, Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md).

**Verbindliche Abgrenzung — keine Handlungsanleitung:** Die Empfehlungstexte dürfen **niemals** zu einer konkreten FritzBox-Konfigurationsänderung anleiten (kein „stellen Sie X auf Y um"). Eine Konfigurationsänderung ist eine aktive Maßnahme an der Leitung und bewusst außerhalb des Diagnose-Scopes (vgl. die bereits bestehende Abgrenzung bei DSL-Störsicherheit/Interleaving-Anpassung im Methodenkatalog). Erlaubt ist ausschließlich: Einordnung des Befunds in Alltagssprache + ggf. der Hinweis, dass eine Meldung mit den ermittelten Werten beim Internetanbieter helfen kann — analog zur bestehenden Formulierung bei einem Stoerungsverdikt in §5.5.

---

## 6. UX im Detail

### 6.1 Ersteinrichtung (einmalig, drei Schritte)

1. **Begrüßung:** Ein Absatz, was das Tool tut („beobachtet deine Internetverbindung durchgehend und findet heraus, woran Verbindungsprobleme liegen und wo sie entstehen"). Ein Knopf: „Los geht's".
2. **FritzBox verbinden:** Feld für das FritzBox-Passwort (+ optional Benutzername; Vorbelegung: leer, das Tool probiert die bei FritzOS 7.5+ übliche Benutzerliste über TR-064 `LANConfigSecurity` bzw. den Standardnutzer). Adresse fest `fritz.box` mit Fallback `192.168.178.1`; ein „Erweitert"-Link erlaubt abweichende Adressen. Live-Test mit deutlichem Erfolg/Fehlschlag. Bei Fehlschlag: bebilderte Hilfe, keine Fehlercodes.
3. **Fertig:** Hinweis auf Tray-Icon und Störungs-Marker („Wenn dir ein Problem auffällt: unten rechts aufs Symbol, großen Knopf drücken. Mehr musst du nie tun."). Checkbox „Mit Windows starten" (vorausgewählt).

### 6.2 Laufender Betrieb

- Tray-Icon mit Zustandsfarbe (grün: alles gut; gelb: gerade Auffälligkeit; grau: FritzBox nicht erreichbar).
- Linksklick: Statusfenster mit Störungs-Marker-Knopf (setzt einen rein visuellen Hinweis, §5.4 – die Überwachung läuft davon unabhängig weiter), Ampel-Status in einem Satz, Knopf „Bericht erstellen".
- Keine Popups, keine Benachrichtigungen im Normalbetrieb. Einzige Ausnahme: FritzBox dauerhaft (>10 min) nicht erreichbar → dezenter Hinweis, denn dann ist die Messung blind.

### 6.3 Bericht

- Knopf „Bericht erstellen" → HTML-Datei auf dem Desktop (`Leitungsbericht_JJJJ-MM-TT.html`), öffnet sich direkt im Browser.
- **Zweiter, eigenständiger Knopf „Status- und Qualitätsbericht erstellen"** (ab v2.12, §5.6) → eigene HTML-Datei (`Statusbericht_JJJJ-MM-TT.html`), ebenfalls Desktop, ebenfalls direkt im Browser geöffnet. Bewusst getrennt vom Störungsbericht-Knopf, damit der Nutzer klar zwischen akuter Diagnose und präventiver Einschätzung wählt.
- Aufbau: ① Gesamt-Verdikt in zwei Sätzen Alltagssprache, ② Zeitstrahl (SVG: markierte Nutzungszeiträume als Balken, bewertete Leitungs-Ereignisse als Marker, Störungs-Marker als eigene, optisch klar unterscheidbare Annotations-Reihe darüber – §5.4), ③ Tabelle der Einzel-Verdikte, ④ einklappbarer Rohdaten-Anhang für den versierten Leser (Sync-Raten, Fehlerzähler-Verläufe, Ping-Statistik).
- **Problembericht-Prinzip (Ticket #64, ab v2.7):** Der Bericht ist auf Problemdiagnose ausgerichtet, nicht auf ein lückenloses Protokoll. In der Tabelle der Einzel-Verdikte (③) bleiben rote/gelbe Verdikte (tatsächliche Auffälligkeiten) immer einzeln mit vollen Details sichtbar; grüne Verdikte („Leitung war stabil") werden ab zwei gleichlautenden Einträgen zu einer Sammelzeile zusammengefasst (Anzahl + alle Zeitpunkte, aber keine eigene Zeile pro Ereignis). Überwachungslücken (§5.1, §6.2) bleiben davon strikt unberührt und immer als eigener, unabhängiger Abschnitt sichtbar — „keine Störung erkannt" und „nicht überwacht" sind zwei verschiedene Aussagen und dürfen im Bericht niemals verschmelzen oder verwechselbar werden.
- **Zeitstrahl-Aussagekraft (Ticket #63, ab v2.7, konsequente Anwendung des Problembericht-Prinzips auf den Zeitstrahl ②):** Statt aller Marker gleichrangig darzustellen, wird optisch hervorgehoben, wo tatsächlich ein Problem vorlag. (a) Um jedes rote/gelbe Einzel-Verdikt wird ein dezenter Hintergrundbereich gezeichnet, der den zugehörigen Vorfall-Zeitraum sichtbar macht — beantwortet die Kernfrage des Projekts („fiel die Leitung GENAU IN DIESEM MOMENT aus?", §1) auf einen Blick; grüne Verdikte erhalten keinen Bereich. (b) Grüne Einzel-Verdikte werden kleiner und blasser dargestellt als rote/gelbe, konsistent mit der Verdichtung in der Verdikt-Tabelle (③, Ticket #64). (c) Die Verbindungsqualitäts-Linie (§6.3 unten, Ticket #52/#56) erhält einen medianbasierten farbcodierten Hintergrundstreifen (grün/gelb/rot je nach Verhältnis zum Median der RTT-Werte im dargestellten Zeitraum) — durchgehend schlechte Phasen sind so erfassbar, ohne der dünnen Linie im Detail folgen zu müssen. (d) Über dem Zeitstrahl steht eine kurze Kennzahlen-Zeile (Anzahl Reconnects/Resyncs, Anzahl Problem-Verdikte, Anzahl und längste Überwachungslücke im dargestellten Zeitraum) als Einstieg vor dem Detailbild.

---

## 7. Projektstruktur (Ist-Stand, siehe `Docs/CHANGELOG.md` für die Entstehung)

```
fritzboxanalyse/
├── KONZEPT.md              ← dieses Dokument
├── pyproject.toml
├── src/fritzboxanalyse/
│   ├── __main__.py         # Konsolen-Einstieg
│   ├── gui.py               # GUI-Einstiegspunkt: Assistent + Hauptfenster + optionales Tray
│   ├── einrichtung.py      # Assistent (tkinter)
│   ├── einzelinstanz.py     # Einzelinstanz-Schutz gegen versehentlichen Doppelstart
│   ├── autostart.py         # Windows-Autostart via HKCU-Run-Eintrag
│   ├── monitor.py          # Poll-Schleifen (Threads: fritzbox, ping, system, anwendungs-marker)
│   ├── fritzbox.py         # TR-064-Zugriff, Kapselung fritzconnection, Kabel-Fallback
│   ├── ereignisse.py       # Ableitungslogik (§5.1–5.4), Schwellwerte zentral
│   ├── korrelation.py      # Verdikt-Logik (§5.5), zurückgerechnete Uptime-Kausalitätsprüfung
│   ├── qualitaetsbewertung.py  # Praeventive Grundqualitaets-Bewertung (§5.6)
│   ├── qualitaetsempfehlung.py # Empfehlungstexte dazu, keine Konfig-Anleitung
│   ├── speicher.py         # SQLite-Schicht (Schema s. u.)
│   ├── bericht.py          # HTML/SVG-Erzeugung (Störungsbericht), KI-Kennzeichnung
│   ├── statusbericht.py    # HTML-Erzeugung (Status-/Qualitaetsbericht, §5.6)
│   ├── tray.py             # pystray, Statusfenster/Hauptfenster, Störungs-Marker
│   └── konfig.py           # INI in %LOCALAPPDATA%, keyring-Anbindung
├── tests/                  # pytest; fritzbox.py gegen aufgezeichnete SOAP-Antworten
├── scripts/                 # Redmine-/GitLab-/Wiki-Agentenworkflow-Skripte (siehe scripts/README.md)
├── Docs/Regelwerk/          # Gebuendeltes Governance-Regelwerk (projektintern + DokuWiki-Kopien)
└── build/nuitka_build.ps1  # reproduzierbarer EXE-Build
```

SQLite-Schema (Kern): Tabelle `messung` (ts, quelle, metrik, wert), Tabelle `ereignis` (ts, typ, details_json), Tabelle `sitzung` (start, ende — markierte Nutzungszeiträume des optionalen Anwendungs-Markers). Ereignistypen: `reconnect`, `resync`, `fehlerburst`, `ping_verlust_wan`, `ping_verlust_lan`, `latenzspitze`, `stoerung_manuell`, `stoerung_vermutet`. (Historische Aufzeichnungen mit den früheren Typnamen `delta_manuell`/`delta_verdacht` werden beim Auswerten weiterhin abwärtskompatibel als gleichwertig erkannt.)

Der Implementierer arbeitet nach dem Regelwerk des Skills `python` (inkl. Nuitka-Abschnitt).

---

## 8. Meilensteine

Ursprünglich als fünf Meilensteine geplant (1–5, siehe Historie in
`Docs/CHANGELOG.md`), im Projektverlauf um weitere Ausbaustufen
erweitert, sobald der jeweils vorherige Meilenstein lauffähig
verifiziert war:

1. **Kern-Messung:** `fritzbox.py` + `speicher.py` + `monitor.py` als Konsolenversion; nachweislich korrekte Erkennung von Reconnect/Resync.
2. **Einrichtungsassistent + Tray + Störungs-Marker.**
3. **Korrelation + Bericht.**
4. **EXE-Build (Nuitka), Test auf jungfräulichem Windows-11-System.**
5. **Feldtest an einem realen Anschluss.**
6. **Diagnose-Ausbau Stufe A** (u. a. Watchdog, robuste Poll-Threads).
7. **Diagnose-Ausbau Stufe B** (u. a. SNR/Dämpfung, DS-Lite, Ereignisprotokoll, WLAN-Signal am PC).
8. **Diagnose-Ausbau Stufe C** (u. a. Tiefenanalyse-Trigger, Pathping, TCP-Port-Reachability).
9. **Diagnose-Ausbau Stufe D** (u. a. Powerline-Diagnose, NIC-Energiesparen).
10. **Autonome, markerunabhängige Leitungsbewertung** (Konzept v2.10/2.11): Kausalitätsprüfung über zurückgerechnete FritzBox-Uptime statt kalibriertem Zeitschwellwert; Anwendungs-Marker (EPIC #108) und ereignisunabhängiger Status-/Qualitätsbericht (EPIC #120) als optionale, nicht mehr verdikt-relevante Zusatzfunktionen.
11. **Veröffentlichung als Redmine/GitLab-Autonomie-Demonstration** (EPIC #127): projektspezifische Ausnahme, siehe `Docs/KONZEPT_Projektorganisation_Wiki-Nutzung.md` Abschnitt 7a.

Jeder Meilenstein endet lauffähig; ein Meilenstein beginnt erst, wenn
der vorherige gegen eine echte FritzBox verifiziert ist. Details zu
jedem Meilenstein (Ticketnummern, MRs, Lessons Learned) stehen in
`Docs/Regelwerk/projektintern/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`
(Abschnitt 0a, drei dokumentierte Retrospektiven) sowie im GitLab-Wiki
dieses Projekts (Tickets-Übersicht, generiert aus dem vollständigen
Redmine-Bestand).

---

## 9. Risiken und offene Punkte

- **FritzOS-Vielfalt:** TR-064-Actions differieren leicht zwischen Versionen. Gegenmaßnahme: fritzconnection kapselt vieles; zusätzlich defensives Abfragen (Service vorhanden? Action vorhanden?) statt Versionsweichen. Welche FritzBox (Modell, DSL oder Kabel, FritzOS-Version) am jeweiligen Anschluss steht, ist vorab zu ermitteln – davon hängt ab, ob der DSL-Zweig oder der Kabel-Fallback der primäre Pfad ist.
- **SmartScreen/Virenscanner:** Unsignierte Nuitka-EXEs lösen gelegentlich Warnungen aus – für einen Laien abschreckend. Optionen: Code-Signing-Zertifikat (Kosten), oder die Installation am Zielrechner durch eine versierte Person (Fernwartung/Besuch). Entscheidung beim Nutzer.
- **Ursache jenseits der Messreichweite:** Bleibt die Leitung nachweislich stabil (grünes Gesamt-Verdikt), ist das Tool-Ziel dennoch erreicht – der Befund „Leitung entlastet, NAT/Gegenstelle prüfen" ist ein Ergebnis, kein Scheitern. Der Bericht muss das so kommunizieren.
- **Ereignisprotokoll der FritzBox** (Lua-API) bewusst ausgeklammert (§3.2); falls Meilenstein 1 zeigt, dass Resyncs über TR-064 unzuverlässig erkannt werden, ist das der erste Erweiterungskandidat.
- **Ping unter Windows:** `ping.exe`-Parsing ist lokalisierungsabhängig (deutsche/englische Ausgabe). Implementierung muss beide Formate parsen oder auf Rückgabecode + `-n 1 -w`-Timeout-Logik ausweichen.
