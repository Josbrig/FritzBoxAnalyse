"""GUI-Einstiegspunkt: Assistent + Tray als laufendes Programm (Ticket #44).

Docs/KONZEPT.md §6.1/§6.2 beschreiben die vom Nutzer (Laie in Eckernfoerde)
tatsaechlich zu bedienende Programmform: beim ersten Start ohne bekannte
Zugangsdaten der Einrichtungsassistent (:class:`fritzboxanalyse.einrichtung.
EinrichtungsFenster`), danach bzw. bei bereits bekannten Zugangsdaten direkt
das Tray-Icon (:class:`fritzboxanalyse.tray.TrayIcon`) mit laufendem
Hintergrund-Monitor (:class:`fritzboxanalyse.monitor.Monitor`). ``__main__.py``
bleibt bewusst unveraendert der Konsoleneinstieg aus Meilenstein 1 (siehe
dessen Moduldocstring "Konsoleneinstieg der Kern-Messung") -- ein eigener
Einstiegspunkt vermeidet, dieses bereits dokumentierte, getestete Modul mit
einer zweiten Bedeutung zu ueberladen, und gibt Nuitka (build/nuitka_build.ps1)
ein eindeutiges Ziel fuer den GUI-Modus.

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

**Ablauf der beiden GUI-Frameworks (bewusste Entscheidung, kein Parallel-
betrieb):** tkinter (``Tk.mainloop()``) und pystray (``Icon.run()``) sind
beides *blockierende* Event-Loops desselben Prozesses. Ein echter
Parallelbetrieb (z. B. tkinter-Mainloop in einem Thread, pystray-Loop im
Hauptthread) ist fuer dieses Ticket nicht noetig, weil KONZEPT.md §6.1/§6.2
den Ablauf ohnehin als Abfolge beschreibt, nicht als Nebeneinander: der
Assistent laeuft **nur einmalig bei der Ersteinrichtung** und schliesst sich
danach selbst (``EinrichtungsFenster._abschliessen`` ruft ``self._fenster.
destroy()``, was ``mainloop()`` beendet und die Kontrolle an den Aufrufer
zurueckgibt); danach beginnt der eigentliche Dauerbetrieb im Tray. Die beiden
Loops laufen deshalb rein sequenziell im selben Thread -- Assistent zuerst
(und nur, wenn noetig), Tray danach. ``TrayIcon`` oeffnet sein Statusfenster
ohnehin nur kurzzeitig on-demand (``_statusfenster_oeffnen``, ebenfalls ein
eigenes ``mainloop()``, blockierend bis Schliessen) -- dasselbe Sequenz-
prinzip, bereits so in Ticket #17 entschieden und hier nur uebernommen, nicht
neu erfunden. Der Monitor selbst laeuft in eigenen Hintergrund-Threads
(``Monitor.starten()``, nicht blockierend) und ist von dieser Sequenzfrage
unabhaengig.

**Monitor-Anbindung:** ``TrayZustand.poll_erfolgreich``/``ereignis_gemeldet``
sind laut ihren eigenen Docstrings genau fuer diesen Zweck vorgesehen ("z. B.
fuer die Tray-Ampellogik, Ticket #17"), wurden aber bisher nirgends verdrahtet
-- ohne diese Verdrahtung wuerde das Tray-Icon dauerhaft gruen bleiben, ohne
je tatsaechlich zu messen. Das ist Teil der in diesem Ticket verlangten
Verdrahtung ("GUI-Hauptprogramm als Einstiegspunkt"), nicht eine inhaltliche
Erweiterung von ``monitor.py``/``tray.py`` selbst (deren Fachlogik
unveraendert bleibt).
"""

import logging
import sys

from fritzboxanalyse.einrichtung import EinrichtungsFenster, standard_screenshots_dir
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
from fritzboxanalyse.tray import TrayIcon, TrayZustand

__all__ = ["main", "verbinden_mit_gespeicherten_zugangsdaten"]

logger = logging.getLogger(__name__)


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


def _tray_mit_monitor_zeigen(
    konfiguration: Konfiguration, zugriff: FritzboxZugriff
) -> None:
    """Startet den Monitor im Hintergrund und zeigt das Tray-Icon (blockierend)."""
    zustand = TrayZustand()
    monitor = Monitor(
        konfiguration,
        zugriff,
        bei_poll_erfolg=zustand.poll_erfolgreich,
        bei_ereignis=zustand.ereignis_gemeldet,
    )
    monitor.starten()
    try:
        icon = TrayIcon(zustand, konfiguration.db_pfad)
        icon.ausfuehren()
    finally:
        monitor.stoppen()


def main() -> int:
    """GUI-Einstiegspunkt; liefert den Prozess-Exit-Code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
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
    _tray_mit_monitor_zeigen(konfiguration, zugriff)
    return 0


if __name__ == "__main__":
    sys.exit(main())
