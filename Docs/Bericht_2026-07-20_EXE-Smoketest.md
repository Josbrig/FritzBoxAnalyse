# Bericht: EXE-Smoke-Test ohne Python-Umgebung (Ticket #33)

Datum: 2026-07-20
Branch: `feature/33-exe-smoketest`

## Ausgangslage

Die bisherige EXE aus Ticket #32 (`dist\fritzboxanalyse-0.1.0.exe`, Stand
2026-07-20 02:06) startete noch die alte Konsolenversion, da Ticket #44
(GUI-Hauptprogramm-Verdrahtung `gui.py`) erst danach gemergt wurde. Erster
Schritt dieses Tickets war daher ein Neubau mit dem aktuellen
`build/nuitka_build.ps1`, das seit #44 auf `src/fritzboxanalyse/gui.py`
zeigt (verifiziert durch Lesen des Skripts vor dem Build, siehe Kopf-
Docstring "Einstiegspunkt gui.py (Ticket #44) statt der bisherigen
Konsolenversion").

## 1. Neubau

```
PS> .\build\nuitka_build.ps1
Ermittelte Version: 0.1.0
Baue fritzboxanalyse-0.1.0.exe ...
...
Build erfolgreich: C:\Users\nutzer\Projects\fritzboxanalyse\build\..\dist\fritzboxanalyse-0.1.0.exe
Groesse: 16.8 MB
SHA256: 722E188AD8E55A7AE244ADCDADD7A1D6056B0D3D14DC86FD3B53D915077E79C4
Checksumme geschrieben nach: ...\dist\fritzboxanalyse-0.1.0.exe.sha256
BUILD_EXIT_CODE=0
```

Datei: `dist\fritzboxanalyse-0.1.0.exe`, 17.655.296 Bytes, Zeitstempel
20.07.2026 02:31 (neuer als der alte Stand aus #32, 02:06 -- eindeutig
der neue Build). Groesse gegenueber #32 (9,7 MB) deutlich groesser
(16,8 MB) -- plausibel durch die volle tkinter/Tcl-Einbettung
(89 Tk- + 837 Tcl-Datendateien laut Build-Log), die der alte
Konsolen-Build nicht brauchte.

SHA256 unabhaengig gegengeprueft:

```
$ sha256sum dist/fritzboxanalyse-0.1.0.exe
722e188ad8e55a7ae244adcdadd7a1d6056b0d3d14dc86fd3b53d915077e79c4 *dist/fritzboxanalyse-0.1.0.exe
```

Stimmt mit der vom Build-Skript geschriebenen Checksumme ueberein.

## 2. Testumgebung ohne Python/pip-Sichtbarkeit (real verifiziert)

Diese Maschine hat Python systemweit installiert (`C:\Python314`,
`%LOCALAPPDATA%\Python\bin`), nicht nur im Projekt-`.venv` -- ein reines
"venv aus PATH entfernen" haette also nicht ausgereicht, um eine wirklich
Python-freie Sicht zu erzeugen. Stattdessen wurde ein Kindprozess mit
bereinigtem `PATH` (alle Python- und `Scripts`-Verzeichnisse entfernt)
gestartet und die Abwesenheit von `python`/`pip` **tatsaechlich pruefen
lassen**, nicht nur angenommen:

```
where python:
INFORMATION: Es konnten keine Dateien mit dem angegebenen Muster gefunden werden.
where pip:
INFORMATION: Es konnten keine Dateien mit dem angegebenen Muster gefunden werden.
PATH-Eintraege gesamt: 81
```

Die EXE wurde exakt in diesem Kindprozess-Kontext (eigene
`ProcessStartInfo` mit demselben bereinigten `PATH`, `UseShellExecute =
false`) gestartet -- kein ererbter `.venv`- oder System-Python-Pfad.

## 3. Beobachtung: Start, Tray, Monitor (Akzeptanzkriterium a, Teil 1)

Auf diesem System liegen aus vorherigen Tickets bereits echte
Zugangsdaten fuer die FRITZ!Box 7590 vor (`%LOCALAPPDATA%\
FritzboxAnalyse\konfig.ini`, Benutzer `nutzer-agent`, Passwort im Windows
Credential Manager) -- erwarteter Pfad war daher **direkt Tray ohne
Assistent**, was tatsaechlich eintrat.

Prozessstart (2 Prozesse, wie bei Nuitka-Onefile erwartet: aeusserer
Bootstrap + innerer extrahierter Programmprozess):

```
Id    ProcessName            StartTime           ParentProcessId
23452 fritzboxanalyse-0.1.0  20.07.2026 02:32:00  30928  (extrahiert, laeuft das Programm)
30928 fritzboxanalyse-0.1.0  20.07.2026 02:32:00   3136  (Onefile-Bootstrap)
```

Beide Prozesse blieben nach dem Start dauerhaft aktiv (kein Sofort-
Absturz), akkumulierten CPU-Zeit und Arbeitsspeicher (Prozess 23452 wuchs
von anfaenglich klein auf 85,7 MB, spaeter 91,8 MB Working Set) -- Indiz
fuer laufenden Programmcode, nicht fuer einen haengenden/leeren Prozess.

**Tray-Icon nachgewiesen (nicht nur behauptet):** Fensterklassen-
Enumeration ueber `EnumWindows`/`GetClassName` fand fuer den Prozess
zwei Fenster der Klasse `fritzboxanalyse3063044664896SystemTrayIcon`
-- das ist exakt das Namensmuster, das pystrays Win32-Backend
(`_win32.py::_register_class`) fuer sein Tray-Fenster erzeugt. Zusaetzlich
lieferte `Shell_NotifyIconGetRect()` fuer eines der beiden Fenster ein
gueltiges Bildschirm-Rechteck `(3539,2112)-(3579,2160)` (HRESULT 0) --
das funktioniert nur, wenn `Shell_NotifyIcon(NIM_ADD, ...)` beim
Windows-Shell erfolgreich registriert wurde. Das Tray-Icon existiert also
nachweislich als registriertes Icon, auch wenn es (siehe Abschnitt 5)
nicht in der sofort sichtbaren Taskleisten-Ecke auftauchte, sondern im
Windows-11-ueblichen "neues Icon, noch nicht angeheftet"-Zustand
verblieb.

**Monitor-Hintergrundbetrieb nachgewiesen:** Die SQLite-Datenbank
(`%LOCALAPPDATA%\FritzboxAnalyse\daten.sqlite`) wurde waehrend des
Testlaufs aktiv weitergeschrieben (WAL-Datei `daten.sqlite-wal` wuchs
zwischen zwei Messzeitpunkten von Zeitstempel 02:32:06 auf 02:32:59,
danach durchgehend weiter bis zum Testende, Enddatenmenge nach Abschluss
laut Abfrage:

```
$ sqlite3 daten.sqlite "SELECT typ, COUNT(*), MIN(ts), MAX(ts) FROM ereignis GROUP BY typ;"
latenzspitze|162|2026-07-19T08:28:02+00:00|2026-07-20T00:39:33+00:00
reconnect|1|2026-07-19T08:28:09+00:00|2026-07-19T08:28:09+00:00
```

Die juengsten Zeitstempel (bis 2026-07-20T00:39:33Z = 02:39:33 lokal)
liegen im tatsaechlichen Testfenster (Start 02:32, Ende 02:40) -- der
Monitor-Thread hat also waehrend des Smoke-Tests real gegen die FritzBox
gemessen und Ereignisse erkannt, nicht nur einen leeren Prozess offen
gehalten. (Die Datenbank wird ueber Sessions/Tickets hinweg fortgefuehrt,
enthaelt also auch aeltere Eintraege aus fruaeheren Testlaeufen.)

**Statusfenster real geoeffnet:** Ein Linksklick auf das Tray-Icon
(Default-Menuepunkt "Status") wurde technisch simuliert, indem die
identische Windows-Nachricht (`WM_NOTIFY` mit `lParam=WM_LBUTTONUP`, die
Konstanten aus `pystray/_util/win32.py` uebernommen) direkt an das
registrierte Tray-Fenster gesendet wurde -- das ist der reale
Code-Pfad, den `pystray.Icon._on_notify()` fuer einen Linksklick
ausfuehrt (`self()`, das den Default-Menuepunkt aufruft), keine
Umgehung der Anwendungslogik. Danach erschien tatsaechlich ein neues
Fenster:

```
hWnd=854878 visible=True class='TkTopLevel' title='LeitungsWaechter — Status'
```

Kind-Fenster-Enumeration bestaetigte die erwarteten zwei Knoepfe
("Delta-Fehler jetzt!" und "Bericht erstellen") plus das Status-Label
gemaess `tray.py::_statusfenster_oeffnen`.

## 4. Bericht-Erstellung -- NICHT abschliessend verifizierbar (Sperrbildschirm)

Akzeptanzkriterium (a) verlangt zusaetzlich, dass sich ueber den
Tray-Bericht-Knopf tatsaechlich ein Bericht erzeugen laesst. Dieser
Teil-Test **konnte in dieser Session nicht zu Ende gefuehrt werden** --
ehrlicher Befund statt Beschoenigung:

- Drei unterschiedliche, technisch unabhaengige Methoden, einen echten
  Mausklick auf den "Bericht erstellen"-Knopf zu simulieren, wurden
  versucht: `BM_CLICK` per `SendMessage`, `WM_LBUTTONDOWN`/`WM_LBUTTONUP`
  per `PostMessage` direkt an das Button-Fenster, sowie `SendInput` mit
  absoluten Bildschirmkoordinaten (Hardware-Ebene, die auch reale
  UI-Automatisierungswerkzeuge nutzen). Alle drei loesten **keine**
  erkennbare Reaktion aus (weder eine neue/aktualisierte
  `Leitungsbericht_2026-07-20.html` auf dem Desktop noch, im
  Kontrollversuch mit dem Delta-Knopf, eine neue `delta_manuell`-Zeile in
  der Datenbank).
- Ursache gefunden, nicht nur vermutet: `WindowFromPoint()` an der
  Zielkoordinate des Knopfes lieferte ein Fenster der Klasse
  `Windows.UI.Core.CoreWindow` mit Titel **"Windows-Standardsperr-
  bildschirm"**. Zusaetzlich bestaetigt durch einen laufenden
  `LogonUI.exe`-Prozess und `query session`/`quser`: die einzige
  Konsolen-Sitzung (ID 1, Benutzer `nutzer`) ist **gesperrt**. Es gibt
  keine zweite, ungesperrte Sitzung, auf die ausgewichen werden koennte.
- Der Tray-Icon-Klick funktionierte trotzdem, weil `WM_NOTIFY` direkt an
  pystrays eigene Win32-Fensterprozedur geht (reiner Nachrichtenversand,
  unabhaengig vom Eingabefokus/Sperrzustand des Desktops). Tk-Buttons
  verarbeiten Klicks dagegen ueber Tcls eigene Ereignisschleife, die --
  anders als pystrays schlichte `WndProc` -- an den tatsaechlichen
  Eingabe-Desktop gebunden ist und synthetische Fenster-Nachrichten am
  gesperrten Bildschirm nicht als echten Klick akzeptiert.
- Ein Entsperren der Sitzung haette eine echte Anmeldedaten-Eingabe
  erfordert -- das ist eine physische/interaktive Nutzerhandlung, keine
  Aufgabe, die im Rahmen dieses autonomen Tickets ausgefuehrt werden
  sollte oder durfte.

**Ersatzbeleg fuer die Bericht-Erstellung selbst:** Die Kernfunktionen
`bericht.py::bericht_erstellen()` und `tray.py::_bericht_knopf_gedrueckt()`
sind bereits durch bestehende, in fruaeheren Tickets (#17, #31) gemergte
Unit-Tests abgedeckt (`tests/test_tray.py`, u. a.
`test_bericht_knopf_gedrueckt_erzeugt_datei_und_oeffnet_sie`,
`test_bericht_erstellen_schreibt_datei_auf_desktop`) und liefen bei der
Testsuite-Ausfuehrung fuer diesen Bericht erneut gruen (siehe Abschnitt
6). Das deckt die Fachlogik ab, **nicht** aber den vollstaendigen
UI-Klickpfad im kompilierten Binary auf dem gesperrten System -- diese
Luecke bleibt offen und wird als eigener, klar abgegrenzter Punkt an
Jörg zurueckgegeben (siehe Abschnitt 7).

## 5. Nebenbefund: Tray-Icon zunaechst nicht in der sichtbaren Taskleiste

Das neu registrierte Tray-Icon erschien nicht sofort im sichtbaren
Bereich der Taskleiste, sondern (Windows-11-typisch fuer neue,
"unbekannte" Icons) offenbar im ausgeblendeten Bereich -- eine
UI-Automation-Abfrage der Taskleiste fand jedoch **keinen** Chevron/
"Zeige ausgeblendete Symbole"-Button und auch keinen `SystemTrayIcon`-
Eintrag mit Namen "LeitungsWaechter" unter den sichtbaren Icons. Das
Icon war technisch vorhanden (`Shell_NotifyIconGetRect` erfolgreich,
siehe Abschnitt 3), aber fuer eine UI-Automation ohne direkten
Fenster-Handle schwer/nicht zuverlaessig auffindbar. Das ist eine
Windows-11-Eigenheit bei neu registrierten Icons und keine Auffaelligkeit
der Anwendung selbst (der direkte, HWND-basierte Nachweis in Abschnitt 3
ist der verlaessliche Beleg). Kein SmartScreen-Hinweis trat bei keinem
der Testlaeufe auf.

## 6. Testsuite (begleitende Absicherung, kein Ersatz fuer den Realtest)

```
PS> .venv\Scripts\python.exe -m pytest
...
168 passed in 3.44s
```
(im Projekt-`.venv`, separat vom EXE-Smoke-Test -- Fachlogik-Absicherung
fuer Abschnitt 4, nicht Teil des Python-freien Smoke-Tests selbst)

## 7. Sauberes Beenden

Statusfenster per `WM_CLOSE`, danach beide Prozesse (23452, 30928) per
`Stop-Process -Force` beendet. Verifiziert:

```
Keine verbleibenden fritzboxanalyse-Prozesse.
```

## 8. Ergebnis gegen die Akzeptanzkriterien

| Akzeptanzkriterium | Ergebnis |
|---|---|
| (a) .exe startet ohne Python/pip | **Erfuellt**, real verifiziert (Abschnitt 2/3) |
| (a) Tray erscheint | **Erfuellt**, real verifiziert per Fensterklasse + `Shell_NotifyIconGetRect` (Abschnitt 3) |
| (a) Assistent laeuft durch (falls noetig) | Nicht ausgeloest, da Zugangsdaten bereits bekannt -- das ist der erwartete, korrekte Pfad laut Ticket-Text, kein offener Punkt |
| (a) Bericht laesst sich ueber den Tray-Knopf erzeugen | **Nicht abschliessend verifiziert** -- Sperrbildschirm verhinderte den echten Klick-Test (Abschnitt 4); Fachlogik separat per Unit-Test abgedeckt |
| (b) Ergebnis dokumentiert | Dieser Bericht |

## 9. Offener Punkt fuer Jörg (kein neues Fehler-Ticket, kein Anwendungsfehler)

Der einzige nicht abgeschlossene Teil dieses Tickets ist keine
Anwendungsstoerung, sondern eine Einschraenkung der Testumgebung: die
Konsolen-Sitzung war waehrend des automatisierten Testlaufs gesperrt. Um
Akzeptanzkriterium (a) vollstaendig (inkl. echtem Klick auf "Bericht
erstellen") abzuschliessen, muss der Smoke-Test-Teil "Bericht ueber den
Tray-Knopf erzeugen" bei entsperrter, aktiver Sitzung wiederholt werden
-- entweder durch Jörg selbst (kurzer manueller Klick) oder durch den
Agenten in einer kuenftigen Session mit entsperrtem Bildschirm. Bis
dahin bleibt dieser Teilaspekt unverifiziert; alles andere in Abschnitt 8
ist vollstaendig und real belegt.
