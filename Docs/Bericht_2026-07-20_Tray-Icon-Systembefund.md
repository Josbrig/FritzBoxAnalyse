# Bericht: Tray-Icon auf ENTWICKLUNGSRECHNER nicht sichtbar — Systembefund, kein Projekt-Bug (Ticket #34)

Datum: 2026-07-20
Branch: `doku/34-tray-icon-systembefund`

## Ausgangslage

Jörg fuehrte Ticket #34 ([MENSCH] Test auf diesem System) durch: Build-
Skript neu ausgefuehrt, `dist\fritzboxanalyse-0.1.0.exe` gestartet (bereits
mit dem #45-Fix gegen das Konsolenfenster-Flackern). Beobachtung: keine
Fenster flackern mehr (Ticket #45 erfolgreich bestaetigt), aber es ist
auch sonst **nichts sichtbar** — kein Tray-Icon, kein Log, kein
Statusueberblick.

## Eingrenzung (alle Schritte real durchgefuehrt, nicht nur Code-Lektuere)

1. **Prozess laeuft:** `Get-Process fritzboxanalyse-0.1.0` zeigte zwei
   laufende, reagierende Prozesse (Onefile-Bootstrap + entpackter Prozess).
   Kein Absturz.
2. **Monitor/Datenbank funktionieren:** `daten.sqlite` (`%LOCALAPPDATA%\
   FritzboxAnalyse\daten.sqlite`) erhielt waehrend des Laufs fortlaufend
   neue Messwerte (WAN-Rate, Uptime, FEC/CRC-Zaehler) — die TR-064-
   Verbindung und der Hintergrund-Monitor arbeiten korrekt.
3. **Windows kennt das Icon, zeigt es aber nicht:**
   `HKCU:\Control Panel\NotifyIconSettings\*` enthaelt einen Eintrag mit
   `ExecutablePath` = Pfad zur EXE — Windows hat also einmal versucht, das
   Icon zu registrieren. Weder im sichtbaren noch im ausgeblendeten
   Taskleisten-Bereich (`^`-Pfeil) erscheint dennoch ein Icon (von Jörg
   selbst am System geprueft).
4. **Nicht Nuitka-spezifisch:** Direktstart ueber
   `python -m fritzboxanalyse.gui` (kein EXE-Build) zeigt exakt dasselbe
   Verhalten — Monitor laeuft (TR-064-Verbindung im Log bestaetigt), aber
   kein Icon sichtbar.
5. **Nicht Projekt-Code-spezifisch:** Ein absolutes Minimalbeispiel, das
   ausschliesslich `pystray` und `PIL` verwendet (kein einziger Import aus
   `fritzboxanalyse`), zeigt ebenfalls kein Icon — obwohl `visible = True`
   ohne Python-Exception gesetzt wird.
6. **`explorer.exe`-Neustart brachte keine Aenderung:** Explorer wurde
   neu gestartet (Taskleiste/Notification Area komplett neu initialisiert),
   derselbe Minimaltest zeigte danach weiterhin kein Icon — die Hypothese
   "verwaister Notification-Area-Zustand durch sehr lange Laufzeit" ist
   damit widerlegt.
7. **Root Cause auf Win32-API-Ebene bestaetigt:** `pystray._util.win32.
   Shell_NotifyIcon` wurde per Monkey-Patch instrumentiert, um den
   tatsaechlichen Win32-Rueckgabewert zu sehen (pystray selbst prueft ihn
   nicht). Ergebnis:

   ```
   Shell_NotifyIcon(code=1 [NIM_ADD]) -> ok=0 GetLastError=0
   Shell_NotifyIcon(code=0 [NIM_DELETE]) -> ok=1 GetLastError=0
   ```

   Der Aufruf, der das Icon tatsaechlich sichtbar machen soll (`NIM_ADD`),
   liefert `FALSE` (Fehlschlag) — aber `GetLastError()` liefert `0`, also
   keinen auswertbaren Windows-Fehlercode. `pystray` selbst prueft den
   Rueckgabewert an keiner Stelle und meldet den Fehlschlag daher nicht.

## Einordnung

Dies ist **kein Fehler im fritzboxanalyse-Code** — belegt durch Schritt 4
(Nuitka-unabhaengig) und Schritt 5 (Projekt-code-unabhaengig). Die Ursache
liegt in der Windows-Shell/Notification-Area dieses konkreten
Entwicklungsrechners (ENTWICKLUNGSRECHNER). Eine registrierte, aber >85 Eintraege
umfassende `NotifyIconSettings`-Liste (viele dauerhaft installierte
Programme) ist ein plausibler Mitverursacher, aber nicht zweifelsfrei
belegt (`explorer.exe`-Neustart haette diese Hypothese gestuetzt, tat es
aber nicht).

**Kein Ticket angelegt:** Es gibt am Projekt-Code nichts zu reparieren.
Ein Ticket, das den Agenten anweist, gegen ein nicht reproduzierbar
behebbares Systemphaenomen weiter zu testen, waere nicht zielfuehrend.

## Bedeutung fuer den Feldtest (Meilenstein 5, Eckernfoerde)

Das Zielsystem in Eckernfoerde hat vermutlich deutlich weniger dauerhaft
installierte Programme mit eigenem Tray-Icon als ENTWICKLUNGSRECHNER (Entwickler-
Arbeitsplatz mit sehr vielen Tools). Das Risiko, dass derselbe Effekt dort
auftritt, ist daher geringer, aber **nicht ausgeschlossen** — das ist
neues Wissen, das vorher nicht bekannt war (KONZEPT.md §9 "Risiken und
offene Punkte" kannte nur SmartScreen als Anzeigerisiko, nicht ein
lautlos fehlschlagendes Tray-Icon). Sollte der Effekt beim echten
Feldtest (#35/#36) ebenfalls auftreten, gilt derselbe Befund: Monitor und
Datenerfassung laufen trotzdem korrekt (siehe Schritt 2 oben) — nur die
sichtbare Ampel/der Statuszugriff fuer den Laien-Nutzer waeren dann nicht
erreichbar. Das waere in diesem Fall ein eigenstaendiges, neues
Fehler-Ticket wert (z. B. sichtbare Fehlermeldung/Log-Datei als Fallback,
falls `Shell_NotifyIcon` fehlschlaegt) — aber erst, wenn es dort
tatsaechlich real beobachtet wird, nicht vorab spekulativ.

## Ticket #34: Bewertung

Teilweise erfolgreich: Kernfunktionen (EXE startet ohne Konsolenfenster-
Flackern, TR-064-Verbindung, Hintergrund-Monitor, Datenbank-Schreiben)
sind auf diesem System nachweislich lauffaehig. Die GUI-Sichtbarkeit
(Tray-Icon) konnte auf ENTWICKLUNGSRECHNER nicht verifiziert werden — aus den oben
genannten Gruenden ausserhalb des Projekt-Codes. Jörg entscheidet, ob
Ticket #34 damit als abgeschlossen gilt oder ob ein weiterer Testversuch
(z. B. auf einem anderen Windows-Geraet) sinnvoll ist.
