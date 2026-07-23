# Wie die EXE dieses Projekts gebaut wird

Datum: 2026-07-23
Zweck: Erklärt für Nicht-Python-Entwickler (und als Nachschlagewerk für den
Agenten selbst), was beim Bau von `fritzboxanalyse-<Version>.exe` genau
passiert, womit, wozu und wie — insbesondere die Rolle des C-Compilers und
was am Python-Code deswegen anders geschrieben wurde als in einem normalen,
nur-interpretierten Python-Projekt.

Quellen dieses Dokuments: [`build/nuitka_build.ps1`](../build/nuitka_build.ps1)
(das tatsächliche Build-Skript), [`Bericht_2026-07-20_Nuitka-Build.md`](Bericht_2026-07-20_Nuitka-Build.md)
(Protokoll des realen ersten Builds), [`KONZEPT.md`](KONZEPT.md) §4 (Technikentscheidung),
sowie das projektübergreifende `python`-Regelwerk (Skill `python`, Abschnitt 18),
das die generellen Nuitka-Grundlagen festhält.

---

## 1. Warum überhaupt ein Build-Schritt — was soll erreicht werden

Laut [`KONZEPT.md`](KONZEPT.md) §2 ist der Nutzer ein technischer Laie: Er
soll das Programm per Doppelklick starten können, ohne Python zu
installieren, ohne Abhängigkeiten, ohne Installer. Das Ziel ist also eine
**interpreter-freie** `.exe` — eine Datei, die auf einem Windows-Rechner
läuft, auf dem gar kein Python vorhanden ist.

Ein normales Python-Programm (`python gui.py`) braucht zwingend einen
installierten Python-Interpreter auf dem Zielrechner. Um das zu vermeiden,
gibt es grundsätzlich zwei unterschiedliche Wege — und der Unterschied
zwischen beiden ist die Antwort auf die Frage, warum hier tatsächlich ein
C-Compiler zum Einsatz kommt:

| Werkzeugtyp | Beispiele | Was es tut | Interpreter-frei? |
|---|---|---|---|
| **Bundler** | PyInstaller, cx_Freeze, py2exe | Packt den kompletten Python-Interpreter zusammen mit dem `.pyc`-Bytecode in eine Datei | **Nein** — im Inneren steckt weiterhin ein vollständiger Python-Interpreter, der zur Laufzeit den Bytecode ausführt |
| **Compiler** | **Nuitka** | Übersetzt den Python-Code tatsächlich in C-Quellcode und lässt diesen von einem echten C-Compiler zu Maschinencode kompilieren | **Ja** — es entsteht echter, nativer Maschinencode, kein Python-Interpreter läuft mehr mit |

Dieses Projekt verwendet **Nuitka**, weil nur ein echter Compiler das
Konzept-Ziel „keine Python-Installation nötig" tatsächlich erfüllt. Ein
Bundler würde zwar auch eine einzelne `.exe` erzeugen, aber diese `.exe`
enthielte technisch gesehen weiterhin einen kompletten Python-Interpreter
plus den unveränderten Python-Bytecode — nur eben mitverpackt statt separat
installiert.

---

## 2. Wozu genau ein C-Compiler gebraucht wird

Nuitka arbeitet in zwei Schritten, die beide beim Build ablaufen:

1. **Python → C** — Nuitka selbst liest den Python-Quellcode
   (`src/fritzboxanalyse/gui.py` und alles, was von dort aus importiert
   wird) und übersetzt ihn in C-Quellcode, der bei Ausführung dasselbe
   Verhalten zeigt wie das ursprüngliche Python-Programm.
2. **C → Maschinencode** — Dieser erzeugte C-Quellcode wird anschließend von
   einem **normalen C-Compiler** übersetzt und gelinkt, genau wie jedes
   andere in C geschriebene Windows-Programm auch. Nuitka bringt dafür
   selbst keinen eigenen Compiler mit — es setzt einen bereits auf dem
   Rechner installierten C-Compiler voraus.

Auf Windows ist das **MSVC** (der Microsoft-C/C++-Compiler `cl.exe`, Teil
der Visual Studio Build Tools). Beim ersten realen Build dieses Projekts
(Ticket #32, [Bericht_2026-07-20_Nuitka-Build.md](Bericht_2026-07-20_Nuitka-Build.md))
wurde konkret `cl 14.3` verwendet, gefunden über bereits installierte Visual
Studio 2019 Build Tools / 2022 Community Voraussetzung dafür ist die
Workload „Desktop-Entwicklung mit C++" — ohne einen installierten
C-Compiler bricht der Nuitka-Build mit einem Fehler ab, noch bevor er
überhaupt ein Binary erzeugt.

**Auf anderen Plattformen wäre das analog, aber ein anderer Compiler:**
Linux verwendet GCC, macOS Clang (Xcode Command Line Tools). Das ist der
Grund, warum **Cross-Compilation nicht möglich ist** — eine Windows-`.exe`
kann nur auf einem Windows-System mit installiertem MSVC gebaut werden,
nicht z. B. auf Linux „für Windows nebenbei". Deshalb muss
`build/nuitka_build.ps1` auf demselben Windows-Zielsystem laufen, für das
gebaut wird (dokumentiert im Skript-Kopf).

**Warum das dem Nutzer nichts abverlangt:** Der C-Compiler wird nur auf dem
**Build-Rechner** gebraucht (also z. B. bei Jörg beim Erzeugen der `.exe`).
Der Endnutzer, der die fertige `.exe` per Doppelklick startet, braucht
weder Python noch einen C-Compiler noch sonst irgendeine Entwicklungsumgebung
— das fertige Binary ist bereits vollständig kompilierter, eigenständiger
Maschinencode.

---

## 3. Der konkrete Build-Ablauf in diesem Projekt

Ausgeführt wird [`build/nuitka_build.ps1`](../build/nuitka_build.ps1), ein
PowerShell-Skript, das den Nuitka-Aufruf reproduzierbar kapselt (statt den
langen Befehl jedes Mal von Hand einzutippen). Ablauf:

1. **Voraussetzungen prüfen:** Projekt-`.venv` mit installiertem Nuitka
   muss existieren; `pyproject.toml` muss vorhanden sein.
2. **Versionsnummer lesen:** Die Version (aktuell `0.1.0`) wird aus
   `pyproject.toml` ausgelesen statt fest im Build-Skript zu stehen — vermeidet,
   dass Skript und Projektversion auseinanderlaufen.
3. **Screenshots prüfen:** Die Bild-Dateien für die Fehlschlag-Hilfe im
   Einrichtungsassistenten (`Docs/screenshots/`) müssen vorhanden sein, da
   sie in die `.exe` eingebettet werden (siehe Punkt 5).
4. **Nuitka aufrufen** mit folgenden Optionen (jede einzelne Flag wurde
   laut Build-Skript-Kommentar und Build-Bericht recherchiert, nicht
   geraten):

   | Flag | Bedeutung | Warum hier nötig |
   |---|---|---|
   | `--standalone` | Alle Python-Abhängigkeiten mit einbetten | Kein System-Python auf dem Zielrechner nötig |
   | `--onefile` | Alles in eine einzige Datei packen | Konzept-Vorgabe „eine EXE" |
   | `--enable-plugin=tk-inter` | Nuitka-Zusatzmodul für `tkinter` | Die GUI (Einrichtungsassistent, Tray-Fenster) nutzt `tkinter`; ohne dieses Plugin fehlen Tcl/Tk-Laufzeitdateien im Binary |
   | `--windows-console-mode=disable` | Kein Konsolenfenster | Reines GUI-Programm für einen Laien; Nuitkas Standardverhalten würde sonst zusätzlich ein schwarzes Konsolenfenster öffnen |
   | `--include-data-dir=...=screenshots` | Bettet `Docs/screenshots/` als Unterverzeichnis `screenshots` ein | Die Bilder für die Fehlschlag-Hilfe müssen zur Laufzeit im Binary auffindbar sein (siehe Abschnitt 4) |
   | `--output-filename`, `--company-name`, `--product-name`, `--file-version`, `--product-version` | Metadaten der `.exe` | Saubere Windows-Dateieigenschaften (rechte Maustaste → Eigenschaften zeigt Herausgeber/Version) |
   | `--assume-yes-for-downloads` | Erlaubt Nuitka, benötigte Hilfskomponenten automatisch nachzuladen | Vermeidet interaktive Rückfragen im Build |

5. **Ergebnis prüfen und dokumentieren:** Nach dem Build wird die erzeugte
   `.exe` auf Existenz geprüft, ihre SHA256-Prüfsumme berechnet und als
   `<name>.exe.sha256` neben der Binary abgelegt (Integritätsnachweis, siehe
   python-Regelwerk 18.10).

**Zwei Bibliotheken, die keine Zusatz-Flags brauchen**, obwohl man das
vermuten könnte, weil beide Verfahren nutzen, die Nuitka grundsätzlich
Probleme bereiten (dynamische Imports, plattformabhängige Backends):

- **`keyring`** (Zugriff auf den Windows Credential Manager fürs
  FritzBox-Passwort): Nuitkas eigene, mitgelieferte Paketkonfiguration bindet
  `keyring.backends.*` bereits automatisch korrekt ein.
- **`pystray`** (Tray-Icon): wählt sein Windows-Backend über eine einfache,
  statische `if`-Verzweigung auf `sys.platform` — kein dynamischer Import,
  Standardverhalten reicht aus.

Beide Annahmen wurden nicht nur aus der Nuitka-Dokumentation übernommen,
sondern zusätzlich an einem echten Testbuild verifiziert (siehe
[Bericht_2026-07-20_Nuitka-Build.md](Bericht_2026-07-20_Nuitka-Build.md)).

**Ergebnis des ersten realen Builds:** `fritzboxanalyse-0.1.0.exe`, 9,7 MB,
lief ohne Python-Installation auf dem Build-System.

---

## 4. Was am Python-Code gezielt für den Compiler anders geschrieben wurde

Die kurze Antwort: **Ja, an zwei Stellen musste der Code bewusst anders
geschrieben werden, als es ein reines, nur-interpretiertes Python-Skript
erfordern würde** — beide Male, weil sich das Programm zur Laufzeit anders
verhält, je nachdem ob es als `.py`-Quellcode über den Interpreter läuft
oder als von Nuitka erzeugtes `.exe`-Binary. Der übrige Code
(`monitor.py`, `fritzbox.py`, `speicher.py`, `ereignisse.py`, `korrelation.py`
usw.) musste **nicht** angepasst werden — Nuitka kompiliert normalen,
idiomatischen Python-Code ohne besondere Vorkehrungen.

### 4.1 Ressourcenpfade: „Wo liegen meine Dateien wirklich?"

Betroffen: [`einrichtung.py::standard_screenshots_dir()`](../src/fritzboxanalyse/einrichtung.py)

Ein normales Python-Skript kann seinen eigenen Speicherort über `__file__`
ermitteln und davon ausgehend relative Pfade zu Datendateien bilden (z. B.
„die Screenshots liegen zwei Ordner höher unter `Docs/screenshots`"). Das
funktioniert beim direkten Ausführen aus dem Quellcode-Verzeichnis.

Im **Nuitka-`--onefile`-Binary** stimmt diese Annahme nicht mehr: Die `.exe`
wird beim Start zunächst in ein **temporäres Verzeichnis entpackt**, und
sowohl `sys.executable` als auch `__file__` zeigen dann auf dieses
Extraktionsverzeichnis — nicht auf den Ort, an dem der Nutzer die `.exe`
tatsächlich abgelegt hat. Über `--include-data-dir` eingebettete Dateien
(hier: die Screenshots) landen ebenfalls dort.

Der Code unterscheidet deshalb explizit zwei Fälle:

```python
if getattr(sys, "frozen", False) or "__compiled__" in globals():
    return Path(sys.executable).resolve().parent / "screenshots"
return Path(__file__).resolve().parent.parent.parent / "Docs" / "screenshots"
```

Läuft das Programm kompiliert, wird der Pfad relativ zu `sys.executable`
gebildet; läuft es als Quellcode, relativ zu `__file__`. Damit funktioniert
derselbe Code unverändert in beiden Betriebsarten.

### 4.2 Autostart-Registrierung: „Mit welchem Befehl starte ich mich selbst neu?"

Betroffen: [`autostart.py::_programmkommando()`](../src/fritzboxanalyse/autostart.py)

Für den optionalen Windows-Autostart trägt das Programm einen Befehl in die
Registry ein (`HKCU\...\Run`), der beim nächsten Windows-Start ausgeführt
wird. Dieser Befehl muss aber unterschiedlich lauten, je nachdem, wie das
Programm gerade läuft:

- **Als Quellcode:** Windows muss `python.exe -m fritzboxanalyse` aufrufen
  (Python-Interpreter + Modulname).
- **Als kompilierte `.exe`:** Windows muss direkt den Pfad zur `.exe`
  aufrufen — ein Aufruf über `python.exe -m ...` wäre hier falsch, da auf
  dem Zielrechner des Laien gar kein Python installiert ist.

Auch hier entscheidet derselbe `sys.frozen`/`__compiled__`-Check, welcher
Befehl eingetragen wird.

### 4.3 Der dabei gefundene und behobene Fehler: `dir()` vs. `globals()`

Beide Stellen enthielten ursprünglich `"__compiled__" in dir()` statt
`"__compiled__" in globals()`. Das ist ein leicht zu übersehener
Python-Stolperstein, der beim reinen Lesen des Quellcodes nicht auffällt,
sich aber real auswirkt: `__compiled__` ist ein Attribut, das Nuitka im
**Modul**-Namensraum setzt. `dir()` ohne Argument liefert aber, wenn es
**innerhalb einer Funktion** aufgerufen wird, den **lokalen**
Funktions-Namensraum — nicht den Modul-Namensraum. Der Check fand
`__compiled__` deshalb im kompilierten Binary nie und fiel still auf den
Quellcode-Zweig zurück: Der Autostart-Eintrag zeigte fälschlich auf
`python.exe -m fritzboxanalyse` (obwohl kein Python installiert war), und
die Screenshot-Suche zeigte auf den falschen Pfad.

Der Fehler wurde erst durch einen **echten Nuitka-Testbuild** entdeckt, mit
dem gezielt geprüft wurde, was `dir()` und `globals()` innerhalb einer
Funktion im kompilierten Binary tatsächlich enthalten — er wäre durch reines
Lesen des Codes oder durch Tests, die gegen simulierte Objekte laufen, nicht
aufgefallen. Das ist ein Beispiel für die im Projekt geltende Regel, dass
nur ein Test am echten, kompilierten System solche Unterschiede zwischen
Quellcode- und Binary-Verhalten zuverlässig aufdeckt (vgl.
[`KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md`](KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md),
G16 „Live-Verifikation"). Fix: `dir()` durch `globals()` ersetzt, an beiden
Stellen.

### 4.4 Was NICHT verändert wurde

Ausdrücklich **keine** Nuitka-getriebenen Anpassungen gab es an:

- der fachlichen Logik (Messwert-Erfassung, Korrelation, Berichtserstellung),
- der Datenbankanbindung (SQLite über `speicher.py`),
- der TR-064-Kommunikation mit der FritzBox (`fritzconnection`),
- den Unit-Tests (die laufen weiterhin normal über den Python-Interpreter,
  nicht gegen das kompilierte Binary — nur die zwei betroffenen
  Ressourcenpfad-Funktionen wurden zusätzlich per echtem Testbuild
  verifiziert, weil genau dort interpretiertes und kompiliertes Verhalten
  auseinanderlaufen konnten).

Der Code wurde also nicht generell „für den Compiler umgeschrieben",
sondern nur an den beiden Stellen ergänzt, an denen das Programm zur
Laufzeit tatsächlich wissen muss, in welcher der beiden Betriebsarten
(Quellcode vs. kompiliertes Binary) es sich gerade befindet.

---

## 5. Kurzfassung

- **Werkzeug:** Nuitka — ein echter Python-zu-C++-Compiler, kein bloßer
  Bundler wie PyInstaller.
- **C-Compiler:** Ja, zwingend nötig — Nuitka übersetzt Python nach C++ und
  lässt diesen C++-Code von einem echten, auf dem Build-Rechner
  installierten C-Compiler (unter Windows: MSVC `cl.exe`) zu nativem
  Maschinencode kompilieren. Ohne installierten C-Compiler kein Build.
  Der Endnutzer der fertigen `.exe` braucht diesen Compiler nicht.
- **Warum:** nur so entsteht ein wirklich interpreter-freies Binary, wie es
  KONZEPT.md für den Laien-Nutzer verlangt.
- **Python-Code-Anpassungen für den Compiler:** zwei gezielte Stellen
  (Ressourcenpfad-Ermittlung, Autostart-Befehl), beide über denselben
  Erkennungsmechanismus (`sys.frozen` / `__compiled__`), weil sich dort das
  Laufzeitverhalten zwischen Quellcode und kompiliertem Binary tatsächlich
  unterscheidet. Der Rest des Programms ist unverändert normaler
  Python-Code.
