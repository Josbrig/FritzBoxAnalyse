"""GUI-Einstiegspunkt: Assistent + Hauptfenster + optionales Tray (Ticket #44,
seit Ticket #47 mit dauerhaftem Hauptfenster als primaerer Oberflaeche).

Docs/KONZEPT.md §6.1/§6.2 beschreiben die vom Nutzer (technischer Laie)
tatsaechlich zu bedienende Programmform: beim ersten Start ohne bekannte
Zugangsdaten der Einrichtungsassistent (:class:`fritzboxanalyse.einrichtung.
EinrichtungsFenster`), danach bzw. bei bereits bekannten Zugangsdaten das
dauerhafte Hauptfenster (:class:`fritzboxanalyse.tray.HauptFenster`, Ticket
#47) mit laufendem Hintergrund-Monitor (:class:`fritzboxanalyse.monitor.
Monitor`) und einem zusaetzlichen, optionalen Tray-Icon
(:class:`fritzboxanalyse.tray.TrayIcon`) -- siehe Ticket #47 fuer die
Begruendung, warum das Tray-Icon nicht mehr die primaere/einzige
Bedienoberflaeche ist. ``__main__.py`` bleibt bewusst unveraendert der
Konsoleneinstieg aus Meilenstein 1 (siehe dessen Moduldocstring
"Konsoleneinstieg der Kern-Messung") -- ein eigener Einstiegspunkt vermeidet,
dieses bereits dokumentierte, getestete Modul mit einer zweiten Bedeutung zu
ueberladen, und gibt Nuitka (build/nuitka_build.ps1) ein eindeutiges Ziel
fuer den GUI-Modus.

**Wiederverwendung statt Duplikation:** Die Frage "kennen wir schon ein
Passwort?" nutzt dieselbe Kernfunktion wie der Konsolen-Anmeldefluss
(:func:`fritzboxanalyse.konfig.zugangsdaten_bekannt`, neu in diesem Ticket
aus der bisher nur in ``__main__.py::_anmelden`` inline vorhandenen Pruefung
extrahiert); die eigentliche Verbindung nutzt dieselbe
:func:`fritzboxanalyse.fritzbox.verbinden_mit_fallback` wie Konsole und
Assistent (Ticket #16). Der interaktive Zugangsdaten-Dialog
(``__main__.py::zugangsdaten_dialog``, ``input()``-basiert) wird bewusst
**nicht** wiederverwendet -- sein GUI-Aequivalent ist der bereits
vorhandene :class:`~fritzboxanalyse.einrichtung.EinrichtungsFenster`.

**Ablauf der beiden GUI-Frameworks seit Ticket #47 (echter Parallelbetrieb,
Architekturaenderung):** Vor Ticket #47 liefen tkinter und pystray rein
sequenziell im selben Thread (Assistent zuerst und nur einmalig, danach
blockierender pystray-Loop) -- dokumentiert war das damals als bewusster
Verzicht auf Parallelbetrieb. Jörgs Grundsatzanforderung in #47 ("immer ein
sichtbares Hauptfenster, Tray-Icon nur optional") macht genau diesen
Parallelbetrieb noetig: das tkinter-Hauptfenster (:class:`~fritzboxanalyse.
tray.HauptFenster`) muss dauerhaft im Hauptthread laufen, *waehrend* das
optionale Tray-Icon (falls es gelingt) gleichzeitig existiert. Die
Recherche im venv-Quellcode (``.venv/Lib/site-packages/pystray/_win32.py``)
ergab: ``pystray.Icon.run_detached()`` startet unter Windows einen
vollstaendig eigenstaendigen Hintergrund-Thread mit eigenem verstecktem
Fenster und eigener nativer Nachrichtenschleife -- keine Kopplung an
tkinter's Mainloop noetig (Details siehe :class:`~fritzboxanalyse.tray.
TrayIcon`-Docstring). Der Ablauf ist daher: Assistent zuerst (unveraendert,
nur einmalig bei Ersteinrichtung), danach Monitor starten, danach Tray-Icon
*fehlertolerant* per ``run_detached()`` versuchen (schlaegt es fehl oder
bleibt es unsichtbar, wird das geloggt, siehe Ticket #34, aber nicht weiter
verfolgt), und zuletzt das Hauptfenster blockierend im Hauptthread
ausfuehren (``HauptFenster.ausfuehren()``) -- das ist jetzt der
Programm-Dauerbetrieb, nicht mehr der Tray-Loop.

**Monitor-Anbindung:** ``TrayZustand.poll_erfolgreich``/``ereignis_gemeldet``
sind laut ihren eigenen Docstrings genau fuer diesen Zweck vorgesehen ("z. B.
fuer die Tray-Ampellogik, Ticket #17"), wurden aber bisher nirgends verdrahtet
-- ohne diese Verdrahtung wuerde das Tray-Icon dauerhaft gruen bleiben, ohne
je tatsaechlich zu messen. Das ist Teil der in diesem Ticket verlangten
Verdrahtung ("GUI-Hauptprogramm als Einstiegspunkt"), nicht eine inhaltliche
Erweiterung von ``monitor.py``/``tray.py`` selbst (deren Fachlogik
unveraendert bleibt).

**Einzelinstanz-Schutz (Ticket #46):** ``main()`` prueft ganz am Anfang
-- vor ``konfiguration_laden()`` und jedem FritzBox-Zugriff -- ueber
:func:`fritzboxanalyse.einzelinstanz.instanz_pruefen`, ob bereits eine
andere Instanz laeuft (systemweiter Named Mutex, siehe dortiger
Moduldocstring fuer die Begruendung gegen Lock-Datei/pywin32). Bei
erkanntem Doppelstart zeigt ``_doppelstart_melden()`` eine
``tkinter.messagebox``-Rueckmeldung und der Prozess beendet sich mit
``EXIT_CODE_DOPPELSTART`` (3), ohne dass Konfiguration geladen oder
Messwerte erzeugt werden.
"""

import logging
import logging.handlers
import os
import sys
import tkinter
from datetime import UTC, datetime
from pathlib import Path
from tkinter import messagebox

from fritzboxanalyse.einrichtung import EinrichtungsFenster, standard_screenshots_dir
from fritzboxanalyse.einzelinstanz import instanz_pruefen
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
    verbinden_mit_fallback,
)
from fritzboxanalyse.konfig import (
    KonfigFehler,
    Konfiguration,
    konfiguration_laden,
    passwort_lesen,
    zugangsdaten_bekannt,
)
from fritzboxanalyse.monitor import Monitor
from fritzboxanalyse.speicher import datenbank_zuruecksetzen
from fritzboxanalyse.tray import HauptFenster, TrayIcon, TrayZustand

__all__ = ["main", "verbinden_mit_gespeicherten_zugangsdaten"]

logger = logging.getLogger(__name__)

# Exit-Code fuer den erkannten Doppelstart-Abbruch (Ticket #46) -- bewusst
# ungleich den bestehenden Codes 0 (Erfolg), 1 (Konfigurationsfehler), 2
# (kein FritzBox-Zugriff), damit der Fall eindeutig von aussen (z. B. per
# Prozessbeobachtung/Testskript) unterscheidbar bleibt.
EXIT_CODE_DOPPELSTART = 3


def _doppelstart_melden() -> None:
    """Zeigt die Doppelstart-Rueckmeldung an (Akzeptanzkriterium (b)).

    ``wurzel.withdraw()`` versteckt nur das (ungenutzte) Root-Fenster --
    der eigentliche ``messagebox.showinfo``-Dialog bleibt ein eigenes,
    sichtbares Win32-Fenster (Klasse ``#32770``). Real per Win32-
    ``EnumWindows``/``GetClassName``/``IsWindowVisible`` verifiziert
    (Ticket #46): das Root-Fenster (Klasse ``TkTopLevel``) ist wie
    beabsichtigt unsichtbar, der Dialog selbst ``IsWindowVisible() ==
    True``. Zusaetzliche Versuche, den Dialog per ``-topmost``/
    ``focus_force``/fester ``geometry`` in den Vordergrund zu zwingen,
    wurden verworfen -- ein realer Testlauf zeigte, dass diese Kombination
    den modalen Dialog sofort (ohne Nutzerinteraktion) wieder schliesst,
    statt ihn zu blockieren.
    """
    wurzel = tkinter.Tk()
    wurzel.withdraw()
    messagebox.showinfo(
        "LeitungsWaechter laeuft bereits",
        "LeitungsWaechter laeuft bereits im Hintergrund.\n\n"
        "Bitte pruefen Sie den Tray-Symbolbereich (unten rechts neben der"
        " Uhr, ggf. im ausklappbaren Bereich fuer versteckte Symbole).",
    )
    wurzel.destroy()


def _assistent_zeigen(konfiguration: Konfiguration) -> None:
    """Zeigt den Einrichtungsassistenten; blockiert bis er geschlossen wird."""
    fenster = EinrichtungsFenster(konfiguration, standard_screenshots_dir())
    fenster.ausfuehren()


def verbinden_mit_gespeicherten_zugangsdaten(
    konfiguration: Konfiguration,
) -> FritzboxZugriff | None:
    """Verbindet mit dem im Credential Manager hinterlegten Passwort.

    Liefert ``None``, wenn kein Passwort hinterlegt ist oder die
    Verbindung fehlschlaegt (Fehler wird geloggt, nicht propagiert) --
    fuer den GUI-Einstieg ist "kein lauffaehiger Zugriff" ein einheitlicher
    Abbruchfall, unabhaengig von der genauen Ursache. Ein erneuter
    interaktiver Dialog bei abgelehnten/veralteten Zugangsdaten ist bewusst
    nicht Teil dieses Tickets (Scope: Verdrahtung von Assistent und Tray,
    nicht Fehlerbehandlung fuer nachtraeglich geaenderte FritzBox-Passwoerter
    -- dafuer existiert bereits ``--zugangsdaten-aendern`` in der
    Konsolenversion).
    """
    passwort = passwort_lesen(konfiguration.fritzbox_benutzer)
    if not passwort:
        return None
    try:
        return verbinden_mit_fallback(
            konfiguration.fritzbox_adresse,
            konfiguration.fritzbox_fallback_adresse,
            konfiguration.fritzbox_benutzer,
            passwort,
        )
    except FritzboxZugangVerweigert:
        logger.error(
            "Gespeicherte Zugangsdaten wurden abgelehnt (Passwort auf der"
            " FritzBox geaendert?). Bitte '--zugangsdaten-aendern' in der"
            " Konsolenversion nutzen oder den Assistenten erneut ausfuehren."
        )
        return None
    except FritzboxRechteFehlt as fehler:
        logger.error("%s", fehler)
        return None
    except FritzboxNichtErreichbar as fehler:
        logger.error("Keine FritzBox erreichbar: %s", fehler)
        return None


def _monitor_starten(
    konfiguration: Konfiguration, zugriff: FritzboxZugriff, zustand: TrayZustand
) -> Monitor:
    """Baut einen neuen, bereits gestarteten :class:`Monitor` fuer ``zustand``."""
    monitor = Monitor(
        konfiguration,
        zugriff,
        bei_poll_erfolg=zustand.poll_erfolgreich,
        bei_ereignis=zustand.ereignis_gemeldet,
    )
    monitor.starten()
    return monitor


def _hauptfenster_mit_monitor_zeigen(
    konfiguration: Konfiguration, zugriff: FritzboxZugriff
) -> None:
    """Startet Monitor + optionales Tray-Icon, zeigt das Hauptfenster (blockierend).

    Architekturaenderung Ticket #47 (Nachfolger von
    ``_tray_mit_monitor_zeigen``, KONZEPT.md §6.2): das dauerhafte
    :class:`~fritzboxanalyse.tray.HauptFenster` ist jetzt die primaere,
    immer vorhandene Bedienoberflaeche (Akzeptanzkriterium (a)+(b)) --
    ``HauptFenster.ausfuehren()`` blockiert im Hauptthread bis "Beenden"/
    Fenster-X, nicht mehr ``TrayIcon.ausfuehren()``. Das Tray-Icon wird
    weiterhin erzeugt und per ``versuchen_zu_starten()`` fehlertolerant
    gestartet (Akzeptanzkriterium (c)+(d); siehe ``TrayIcon``-Docstring fuer
    die Begruendung des dafuer noetigen echten Parallelbetriebs ueber
    ``run_detached()``) -- gelingt das nicht, laeuft das Hauptfenster
    unveraendert weiter, ohne dass der Aufrufer hier etwas Besonderes tun
    muss (``versuchen_zu_starten()`` wirft nie).

    Sowohl Monitor als auch (falls gestartet) Tray-Icon werden beim
    Schliessen des Hauptfensters ueber dessen ``bei_beenden``-Hook sauber
    gestoppt -- ``finally`` bleibt zusaetzlich als Netz fuer den Fall, dass
    ``ausfuehren()`` selbst mit einer Exception endet.

    **Einloggen-Knopf (Ticket #48):** ``_laufender_monitor`` ist eine
    Ein-Element-Liste statt einer einfachen Variable, damit der innere
    Callback ``_login_umschalten`` sie per Closure mutieren kann (eine
    Klasse waere hier Overengineering fuer einen einzigen veraenderlichen
    Verweis). ``HauptFenster`` ruft ``_login_umschalten`` erst NACH einem
    bereits erfolgreichen, live-getesteten Verbindungsaufbau auf (siehe
    ``LoginZustand``/``HauptFenster._login_erfolgreich`` in tray.py) -- die
    dort verlangte Reihenfolge "neue Verbindung zuerst, dann alten Monitor
    stoppen" (Ticket #48 Punkt 6) ist hier dadurch automatisch erfuellt:
    diese Funktion bekommt den neuen ``zugriff`` bereits fertig aufgebaut
    uebergeben und stoppt den alten Monitor erst, nachdem der neue Monitor
    schon steht. Ein neuer ``TrayZustand`` wird bewusst erzeugt (Begruendung
    siehe ``HauptFenster``-Klassendocstring, Abschnitt
    "TrayZustand-Handling").
    """
    # programmstart (Ticket #59): Zeitpunkt des GUI-Prozessstarts, Grundlage
    # fuer den Bericht-Zeitraum-Modus "seit Programmstart" -- bewusst hier
    # (nicht bei Monitor-Neustarts nach Login-Wechsel/Reset) gesetzt, siehe
    # HauptFenster.__init__-Docstring fuer die Begruendung.
    programmstart = datetime.now(UTC)
    zustand = TrayZustand()
    monitor = _monitor_starten(konfiguration, zugriff, zustand)
    tray = TrayIcon(zustand, konfiguration.db_pfad)
    _laufender_monitor = [monitor]
    # Ein-Element-Liste analog zu ``_laufender_monitor`` (Ticket #48):
    # _watchdog_tick() (Ticket #65) muss nach einem Login-Wechsel/Reset
    # IMMER den gerade aktiven TrayZustand melden, nicht den urspruenglichen
    # aus dem umschliessenden Scope -- sonst wuerde ein toter fritzbox-
    # Thread nach einem Zustandswechsel am falschen (verworfenen)
    # TrayZustand landen und nie im sichtbaren HauptFenster ankommen.
    _aktueller_zustand = [zustand]

    def _login_umschalten(benutzer: str, neuer_zugriff: FritzboxZugriff) -> TrayZustand:
        # Aktuelle Konfiguration (mit neuem Benutzernamen) frisch laden statt
        # nur das benutzer-Feld lokal zu ersetzen -- konsistent mit dem
        # bestehenden Muster nach dem Assistenten (siehe main(), Kommentar
        # "Assistent speichert Zugangsdaten bei Erfolg selbst").
        neue_konfiguration = konfiguration_laden()
        neuer_zustand = TrayZustand()
        neuer_monitor = _monitor_starten(
            neue_konfiguration, neuer_zugriff, neuer_zustand
        )
        # Erst NACHDEM der neue Monitor erfolgreich steht, den alten stoppen
        # -- Ticket #48 Punkt 6 ("nie umgekehrt, sonst Totalausfall bei
        # fehlgeschlagenem Login"). An dieser Stelle ist ein Fehlschlag
        # aber bereits ausgeschlossen: HauptFenster ruft diesen Callback
        # erst nach erfolgreichem Live-Test auf (siehe Docstring oben).
        _laufender_monitor[0].stoppen()
        _laufender_monitor[0] = neuer_monitor
        _aktueller_zustand[0] = neuer_zustand
        logger.info("Monitor nach Login-Wechsel neu gestartet (Benutzer %s)", benutzer)
        return neuer_zustand

    def _reset_durchfuehren() -> TrayZustand:
        """Stoppt den Monitor, loescht die Datenbank, startet neu (Ticket #58).

        Anders als beim Login-Umschalten (``_login_umschalten``) gibt es
        hier keinen neuen, bereits verifizierten Verbindungsaufbau, der
        vorgezogen werden koennte -- ``zugriff`` (aus dem umschliessenden
        Scope) bleibt unveraendert derselbe, die Downtime-Quelle ist der
        Reset selbst. Reihenfolge daher zwingend: erst stoppen (kein
        Thread darf noch auf die Datei zugreifen, siehe
        ``speicher.py::datenbank_zuruecksetzen``-Docstring), dann loeschen,
        dann neu starten.

        **G10-Selbstreview-Fund:** Schlaegt ``datenbank_zuruecksetzen()``
        fehl (z. B. Datei durch einen Virenscanner kurz gesperrt), darf der
        Monitor nicht im gestoppten Zustand haengen bleiben -- das waere ein
        stiller Totalausfall der Ueberwachung, den der Nutzer ausser einer
        Fehlermeldung nicht bemerken wuerde. Der ``finally``-Block startet
        den Monitor deshalb in jedem Fall neu, auch wenn der Loeschversuch
        scheitert (dann eben mit den unveraenderten Altdaten weiter).
        """
        _laufender_monitor[0].stoppen()
        try:
            datenbank_zuruecksetzen(konfiguration.db_pfad)
        finally:
            neuer_zustand = TrayZustand()
            _laufender_monitor[0] = _monitor_starten(
                konfiguration, zugriff, neuer_zustand
            )
            _aktueller_zustand[0] = neuer_zustand
        logger.info("Datenbank zurueckgesetzt, Monitor neu gestartet.")
        return neuer_zustand

    def _aufraeumen() -> None:
        tray.stoppen()
        _laufender_monitor[0].stoppen()

    _gemeldete_tote_threads: set[str] = set()

    def _watchdog_tick() -> None:
        # Ticket #67: GUI-seitiger Anschluss des Monitor-Watchdogs -- die
        # tkinter-mainloop blockiert im Hauptthread, Monitor.laufen_bis_
        # abbruch() (Konsolenversion) wird hier nie erreicht. Immer den
        # AKTUELLEN Monitor pruefen (_laufender_monitor[0] kann sich nach
        # Login-Wechsel/Reset geaendert haben); _gemeldete_tote_threads wird
        # bewusst NICHT bei einem Monitor-Wechsel zurueckgesetzt -- ein
        # Thread-Name ("fritzbox"/"ping"/"anwendungsmarker") ist stabil
        # ueber Neustarts hinweg, doppelte Meldungen bei kurzzeitigem
        # Ueberlapp waeren ohnehin nur kosmetisch redundant, kein Fehler.
        neu_tot = _laufender_monitor[0].tote_threads_melden(_gemeldete_tote_threads)
        if "fritzbox" in neu_tot:
            # Ticket #65: der Poll-Thread der Kernueberwachung ist
            # gestorben -- das ist ein PROGRAMMFEHLER, kein blosses
            # Leitungsproblem. Muss dem Nutzer unmissverstaendlich
            # angezeigt werden (Ampel.ROT), nicht nur geloggt. IMMER den
            # aktuell aktiven TrayZustand melden (siehe Kommentar bei
            # _aktueller_zustand oben), nicht den urspruenglichen.
            _aktueller_zustand[0].poll_thread_tot_gemeldet()

    def _anwendungs_marker_laeuft() -> bool:
        # Ticket #113: IMMER den AKTUELLEN Monitor abfragen (kann sich
        # nach Login-Wechsel/Reset geaendert haben), gleiche Begruendung
        # wie bei _watchdog_tick oben.
        return _laufender_monitor[0].anwendungs_marker_status()

    def _anwendungs_marker_automatisch_erkannt() -> str | None:
        # Ticket #116: gleiche Begruendung wie _anwendungs_marker_laeuft.
        return _laufender_monitor[0].anwendungs_marker_automatisch_erkannt()

    try:
        tray.versuchen_zu_starten()
        hauptfenster = HauptFenster(
            zustand,
            konfiguration.db_pfad,
            konfiguration=konfiguration,
            bei_erfolgreichem_login=_login_umschalten,
            bei_beenden=_aufraeumen,
            bei_reset_angefordert=_reset_durchfuehren,
            programmstart=programmstart,
            bei_periodischem_tick=_watchdog_tick,
            anwendungs_marker_laeuft=_anwendungs_marker_laeuft,
            anwendungs_marker_automatisch_erkannt=_anwendungs_marker_automatisch_erkannt,
        )
        # Ticket #178: TrayIcon existiert bereits (oben, vor HauptFenster),
        # bekommt aber erst jetzt Zugriff auf die Tk-Root -- vorher wuerden
        # Status-/Hilfefenster aus dem Tray-Icon heraus eine eigene,
        # zweite tk.Tk()-Instanz im pystray-Hintergrundthread erzeugen
        # (Thread-unsicher, zusaetzlich ein dokumentiertes Risiko fuer
        # sporadische TclError bei mehreren Tcl-Interpretern im selben
        # Prozess, siehe HauptFenster.tray_verdrahten-Docstring).
        hauptfenster.tray_verdrahten(tray)
        hauptfenster.ausfuehren()
    finally:
        _aufraeumen()


_LOG_DATEINAME = "programm.log"
_LOG_MAX_BYTES = 2_000_000
_LOG_BACKUP_ANZAHL = 2


def _log_datei_ergaenzen(datenverzeichnis: Path) -> None:
    """Ergaenzt einen rotierenden Datei-Handler zum Root-Logger (Ticket
    #143) -- ``logging.basicConfig()`` allein loggt nur nach ``stderr``,
    das bei der GUI-EXE (kein Konsolenfenster, Ticket #45) komplett ins
    Leere geht. Dadurch blieb ein real aufgetretener Fehler (verschluckte
    Exception beim Verarbeiten eines Leitungs-Ereignisses, siehe
    ``Monitor._laufe``) bisher vollstaendig unnachvollziehbar. Rotierend
    (max. 2 MB, 2 Backups) statt unbegrenzt wachsend, da das Programm laut
    KONZEPT.md dauerhaft im Hintergrund laufen soll (Autostart). Ein
    Fehlschlag beim Einrichten des Datei-Handlers (z. B. Schreibrechte)
    wird bewusst nur geloggt, nicht als fataler Fehler behandelt -- die
    bestehende ``stderr``-Ausgabe aus ``basicConfig`` bleibt in jedem Fall
    erhalten."""
    try:
        datenverzeichnis.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            datenverzeichnis / _LOG_DATEINAME,
            maxBytes=_LOG_MAX_BYTES,
            backupCount=_LOG_BACKUP_ANZAHL,
            encoding="utf-8",
        )
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
        )
        logging.getLogger().addHandler(handler)
    except OSError:
        logger.exception(
            "Log-Datei konnte nicht eingerichtet werden (ignoriert, Logging"
            " bleibt auf stderr beschraenkt)."
        )


def main() -> int:
    """GUI-Einstiegspunkt; liefert den Prozess-Exit-Code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    # Log-Datei VOR jedem anderen Schritt einrichten (Ticket #146,
    # Nachtrag zu #143): der Einzelinstanz-Check und dessen Meldedialog
    # liegen VOR konfiguration_laden(), das den Pfad sonst erst liefert --
    # ein Fehler in genau diesem fruehen Codepfad blieb bisher unsichtbar
    # (nur stderr, das bei der EXE ohne Konsolenfenster ins Leere geht).
    # LOCALAPPDATA direkt statt ueber Konfiguration.datenverzeichnis, da
    # Letzteres an dieser Stelle noch nicht existiert -- derselbe Pfad wie
    # konfig.py::_standard_datenverzeichnis() liefern wuerde.
    localappdata = os.environ.get("LOCALAPPDATA")
    if localappdata:
        _log_datei_ergaenzen(Path(localappdata) / "FritzboxAnalyse")
    # Einzelinstanz-Schutz (Ticket #46): ganz am Anfang, vor jedem
    # Konfigurations-Laden oder FritzBox-Zugriff -- eine erkannte zweite
    # Instanz darf keinerlei Nebenwirkung (Messwerte, TR-064-Last) erzeugen.
    if instanz_pruefen():
        _doppelstart_melden()
        return EXIT_CODE_DOPPELSTART
    try:
        konfiguration = konfiguration_laden()
    except KonfigFehler as fehler:
        logger.error("%s", fehler)
        return 1
    try:
        if not zugangsdaten_bekannt(konfiguration):
            _assistent_zeigen(konfiguration)
            # Assistent speichert Zugangsdaten bei Erfolg selbst (konfig.ini
            # aendert sich dabei: neuer Benutzername) -- Konfiguration daher
            # neu laden, statt den veralteten Stand weiterzuverwenden.
            konfiguration = konfiguration_laden()
    except KonfigFehler as fehler:
        logger.error("%s", fehler)
        return 1
    zugriff = verbinden_mit_gespeicherten_zugangsdaten(konfiguration)
    if zugriff is None:
        logger.error(
            "Kein lauffaehiger FritzBox-Zugriff nach Assistent/Zugangsdaten"
            " - Abbruch."
        )
        return 2
    logger.info(
        "Verbunden. DSL-Modus: %s. Datenbank: %s",
        "ja" if zugriff.hat_dsl else "nein (reduzierter Modus)",
        konfiguration.db_pfad,
    )
    _hauptfenster_mit_monitor_zeigen(konfiguration, zugriff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
