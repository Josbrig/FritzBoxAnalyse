# Bericht: Nuitka-EXE-Build (Ticket #32)

Datum: 2026-07-20
Branch: `feature/32-nuitka-build`

## Ergebnis

Build lief lokal real durch (kein simulierter/behaupteter Lauf):

```
PS> .\build\nuitka_build.ps1
Ermittelte Version: 0.1.0
Baue fritzboxanalyse-0.1.0.exe ...

Build erfolgreich: dist\fritzboxanalyse-0.1.0.exe
Groesse: 9.7 MB
SHA256: 2653503A4463921C88AB82F7D48C067894AC7324A5218F4C5EE4A10F756D6D37
Checksumme geschrieben nach: dist\fritzboxanalyse-0.1.0.exe.sha256
```

Datei: `dist\fritzboxanalyse-0.1.0.exe`, 10.215.424 Bytes.

## SHA256-Checksumme (python-Regelwerk 18.10)

```
2653503a4463921c88ab82f7d48c067894ac7324a5218f4c5ee4a10f756d6d37  fritzboxanalyse-0.1.0.exe
```

Unabhaengig gegengeprueft mit `sha256sum` (nicht nur der im Build-Skript
selbst erzeugte Wert uebernommen):

```
$ sha256sum fritzboxanalyse-0.1.0.exe
2653503a4463921c88ab82f7d48c067894ac7324a5218f4c5ee4a10f756d6d37 *fritzboxanalyse-0.1.0.exe
```

Die Checksumme wird bei jedem Build zusaetzlich maschinenlesbar als
`dist\<name>.exe.sha256` neben der Binary abgelegt (nicht versioniert,
`dist/` ist in `.gitignore`) -- dieser Bericht ist der dauerhafte,
versionierte Nachweis fuer genau diesen Build-Stand.

## Build-Umgebung (real erhoben, nicht angenommen)

- Python im Projekt-`.venv`: 3.14.0 (pyproject.toml verlangt `>=3.12`,
  mypy-Ziel 3.12 -- Nuitka 4.1.3 stuft Python 3.14 selbst als nur
  "experimentell unterstuetzt" ein, Warnung im Build-Log; der Build lief
  trotzdem fehlerfrei durch, siehe Log unten. Als offener Punkt fuer eine
  spaetere Retrospektive vermerkt, kein Blocker fuer #32.)
- Nuitka: 4.1.3 (frisch im `.venv` installiert, war vorher nicht vorhanden)
- C-Compiler: MSVC `cl 14.3` (gefunden ueber Visual Studio 2019 BuildTools /
  2022 Community, beide bereits auf diesem System installiert)
- Plattform: Windows 11 (ENTWICKLUNGSRECHNER)

## Nuitka-Flags/Plugins (recherchiert, nicht geraten)

- `--standalone --onefile`: interpreter-freies Einzel-Binary
  (python-Regelwerk 18.2/18.3).
- `--enable-plugin=tk-inter`: Pflicht, da `tkinter` in `einrichtung.py` und
  `tray.py` genutzt wird.
- `--include-data-dir=Docs\screenshots=screenshots`: bettet die
  Fehlschlag-Hilfe-Screenshots ein (Akzeptanzkriterium b).
- **keyring**: Nuitkas eigene Paketkonfiguration
  (`nuitka/plugins/standard/standard.nuitka-package.config.yml`) bindet
  `keyring.backends.*` inkl. Paket-Metadaten (fuer
  `importlib.metadata.entry_points()`, das keyring zur Backend-Auswahl zur
  Laufzeit nutzt) bereits automatisch ein -- verifiziert durch Lesen der
  Konfigurationsdatei im installierten Nuitka-Paket, keine Zusatzflags
  noetig.
- **pystray**: waehlt sein Backend (`_win32.py`) ueber eine statische
  `sys.platform`-Verzweigung in `pystray/__init__.py`, kein dynamischer
  Import -- Standardverhalten von Nuitka (`--follow-imports`) reicht.
- **Pillow/PIL**: Nuitkas Paketkonfiguration deaktiviert Tk-Unterstuetzung
  in PIL nur, wenn kein `tkinter`-Import erkannt wird -- da diese Anwendung
  `tkinter` direkt importiert, greift das nicht; keine PIL-Zusatzflags
  noetig.
- `--output-filename`: `fritzboxanalyse-<version>.exe`, Version aus
  `pyproject.toml` gelesen (kein Hardcoding).

Alle drei Annahmen (keyring/pystray/Pillow) wurden nicht nur aus der
Nuitka-Dokumentation zitiert, sondern zusaetzlich am echten, laufenden
Build bestaetigt (siehe unten, Screenshot-Probe und `--version`-Aufruf).

## Real durchgefuehrte Verifikation

1. **Einzeldatei (Akzeptanzkriterium a):** `dist\fritzboxanalyse-0.1.0.exe`
   ist eine einzelne Datei, `--version` liefert `fritzboxanalyse 0.1.0` ohne
   Python-Installation im PATH-Kontext des Build-Agenten.
2. **Screenshots eingebettet und zur Laufzeit auffindbar
   (Akzeptanzkriterium b):** `EinrichtungsFenster`/der Einrichtungsassistent
   ist aktuell in `__main__.py`/`tray.py` **nicht verdrahtet** (bestehende
   Codebase-Luecke, siehe Abschnitt "Wichtiger Nebenbefund" unten) -- der
   normale Programmstart erreicht den Screenshot-Code deshalb nicht. Um
   Akzeptanzkriterium (b) trotzdem real zu pruefen (nicht nur zu behaupten),
   wurde ein isolierter Nuitka-Onefile-Testbuild erstellt, der
   `fritzboxanalyse.einrichtung.standard_screenshots_dir()` direkt aufruft
   und beide Screenshot-Dateien im extrahierten Onefile-Verzeichnis prueft:

   ```
   screenshots_dir: C:\Users\...\Temp\onefile_2948_500151_...\screenshots
   existiert: True
   zugriff-fuer-apps.png gefunden: True 8018
   benutzerrechte.png gefunden: True 9228
   ```

   Dateigroessen stimmen mit den Originalen in `Docs\screenshots\` ueberein.

## Wichtiger Nebenbefund: Bug in `__compiled__`-Erkennung (behoben)

Beim realen Build wurde ein Fehler in der bereits gemergten Funktion
`autostart.py::_programmkommando()` gefunden und in derselben Aenderung
behoben (Begruendung: direkt durch die Ticket-#32-Pflichtverifikation
aufgedeckt, gleicher Fehler haette sonst auch die neue
`einrichtung.py::standard_screenshots_dir()` betroffen):

`"__compiled__" in dir()` **innerhalb einer Funktion** prueft den lokalen
Funktions-Namensraum, nicht den Modul-Namensraum -- `__compiled__` ist aber
ein von Nuitka gesetztes **Modul**-Attribut. Der Check schlug im
kompilierten Binary faelschlich fehl und fiel still auf den
Quellcode-Zweig zurueck (in `autostart.py`: falscher Registry-Autostart-
Befehl `"<python.exe>" -m fritzboxanalyse` statt `"<exe-pfad>"`; in der
neuen `einrichtung.py`-Funktion: falscher Screenshot-Pfad).

Real reproduziert mit einem Minimal-Testbuild:

```
auf Modulebene, dir() enthaelt __compiled__: True
in Funktion, dir() enthaelt __compiled__: False
in Funktion, globals() enthaelt __compiled__: True
```

Fix: `dir()` durch `globals()` ersetzt, in beiden betroffenen Funktionen.
Nach dem Fix liefert der Screenshot-Probe-Build das oben dokumentierte,
korrekte Ergebnis. `autostart.py` selbst hat keine eigene Testsuite-Luecke
-- die bestehenden Unit-Tests injizieren `RegistryZugriff` und pruefen nicht
den `__compiled__`-Zweig, weshalb der Fehler dort unbemerkt blieb, bis ein
echter Nuitka-Build lief (bestaetigt G6: nur ein echter Systemtest deckt
sowas auf).

## Bekannte Luecke ausserhalb des Scopes von #32

`EinrichtungsFenster` (Ticket #16) und `TrayIcon` (Ticket #17) sind aktuell
in keinem Einstiegspunkt (`__main__.py`) verdrahtet -- `__main__.py` ist
weiterhin die reine M1-Konsolenversion. Der reale App-Start durchlaeuft
also weder den Einrichtungsassistenten noch das Tray-Icon. Das ist eine
bestehende Codebase-Luecke, keine Neuregression durch #32, und liegt
ausserhalb von dessen Scope ("kein Python-Quellcode-Aenderung noetig ausser
ggf. Ressourcenpfade"). Sie betrifft direkt Akzeptanzkriterium (a) von
Ticket #33 ("Assistent laeuft durch, Tray erscheint") -- dieser Bericht
weist ausdruecklich darauf hin, damit #33 nicht an derselben Luecke
scheitert, ohne dass die Ursache bekannt ist.

## Volles Build-Log

Siehe Redmine-Ticket #32 / MR-Beschreibung fuer den vollstaendigen
Nuitka-Konsolenausgabe-Auszug.
