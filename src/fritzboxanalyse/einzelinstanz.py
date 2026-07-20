"""Einzelinstanz-Schutz gegen versehentlichen Doppelstart (Ticket #46).

Hintergrund: Solange das Tray-Icon auf manchen Systemen nicht sichtbar ist
(Ticket #34, Docs/Bericht_2026-07-20_Tray-Icon-Systembefund.md), ist nach
dem Start der EXE zunaechst nichts zu sehen. Ein Nutzer koennte daraus
faelschlich schliessen, das Programm sei nicht gestartet, und es ein
zweites Mal starten. Ohne Schutz laeuft dieser zweite Prozess unabhaengig
vom ersten los: doppelte Messwerte im 2-Sekunden-Ping-Takt verzerren
Korrelation (korrelation.py) und Bericht (bericht.py), zusaetzlich
unnoetige doppelte TR-064-Last (fritzbox.py).

**Mechanismus-Wahl (Ticket #46, begruendet):** Ein systemweiter Named
Mutex ueber ``ctypes.windll.kernel32.CreateMutexW`` -- nicht ``pywin32``
(keine bestehende Projektabhaengigkeit, pyproject.toml enthaelt nur
``fritzconnection``/``keyring``; ``ctypes`` ist Python-Standardbibliothek,
keine neue Abhaengigkeit) und nicht eine Lock-Datei mit PID+Zeitstempel
(erfordert manuelles Pruefen, ob der Prozess mit dieser PID noch existiert
-- fehleranfaellig bei PID-Wiederverwendung durch das Betriebssystem nach
einem Absturz, und eine theoretische Race Condition zwischen "Datei
existiert nicht" und "Datei anlegen" bei gleichzeitigem Start zweier
Prozesse). Ein Named Mutex wird vom Betriebssystem selbst verwaltet: er
wird beim Prozessende (auch bei Absturz) automatisch freigegeben, und
``CreateMutexW`` ist atomar -- kein Race-Fenster. Das Projekt nutzt bereits
denselben Stil eines injizierbaren Protocol fuer Windows-spezifischen
Zugriff (siehe :class:`fritzboxanalyse.autostart.RegistryZugriff`); dieses
Modul uebernimmt dasselbe Muster fuer den Mutex, damit die Erkennungslogik
ohne echten zweiten Windows-Prozess testbar bleibt (Testkonzept 4.4, Stufe
1: Unit-Test mit Fake).

``Global\\``-Praefix im Mutex-Namen: wirkt sitzungsuebergreifend (nicht nur
innerhalb der aktuellen Windows-Anmeldesitzung), damit der Schutz auch bei
mehreren angemeldeten Benutzern / RDP-Sitzungen greift.
"""

import logging
import sys
from typing import Protocol

__all__ = [
    "MUTEX_NAME",
    "MutexZugriff",
    "instanz_pruefen",
]

logger = logging.getLogger(__name__)

MUTEX_NAME = r"Global\FritzboxAnalyse_LeitungsWaechter_SingleInstance"

# Windows-API-Fehlercode ERROR_ALREADY_EXISTS (winerror.h) -- kein Modul-
# Import von ``winerror``/``pywin32`` noetig, der Zahlenwert ist stabiler
# Teil der oeffentlichen Windows-API.
_ERROR_ALREADY_EXISTS = 183


class MutexZugriff(Protocol):
    """Minimale Schnittstelle zum Erstellen eines systemweiten Mutex.

    Injizierbar fuer Tests (siehe :class:`fritzboxanalyse.autostart.
    RegistryZugriff` fuer dasselbe Muster) -- ``ctypes.windll`` existiert
    nur unter Windows und laesst sich in einem plattformunabhaengigen
    Testlauf nicht direkt verwenden.
    """

    def erstellen_oder_pruefen(self, name: str) -> bool:
        """Erstellt/oeffnet den benannten Mutex.

        Liefert ``True``, wenn der Mutex bereits vor diesem Aufruf existierte
        (d. h. eine andere Instanz haelt ihn bereits) -- ``False``, wenn er
        gerade neu angelegt wurde (diese Instanz ist die erste).
        """
        ...  # pragma: no cover


class _WinApiMutex:
    """Echter systemweiter Named Mutex via ``ctypes`` (nur unter Windows).

    Das Mutex-Handle wird bewusst nicht geschlossen/freigegeben: es lebt
    fuer die gesamte Prozesslaufzeit und wird von Windows beim Prozessende
    automatisch geschlossen (auch bei Absturz) -- genau das macht den
    Mutex robuster als eine Lock-Datei mit manueller PID-Pruefung.
    """

    def erstellen_oder_pruefen(self, name: str) -> bool:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.CreateMutexW(None, False, name)
        fehlercode = kernel32.GetLastError()
        if not handle:
            # CreateMutexW selbst fehlgeschlagen (z. B. Zugriff verweigert,
            # ungueltiger Name) -- kein "Mutex existiert bereits"-Fall.
            # Sicherheitsbewusste Entscheidung: im Zweifel KEINEN Doppelstart
            # annehmen, damit ein API-Fehler nicht faelschlich die einzige
            # laufende Instanz blockiert (das waere schlimmer als ein nicht
            # erkannter, seltener Doppelstart -- siehe Ticket #46 Scope:
            # reines Robustheitsfeature, kein Sicherheitsmechanismus).
            logger.warning(
                "CreateMutexW fehlgeschlagen (Fehlercode %s) - Einzel"
                "instanz-Erkennung wird uebersprungen.",
                fehlercode,
            )
            return False
        return bool(fehlercode == _ERROR_ALREADY_EXISTS)


def _standard_zugriff() -> MutexZugriff:
    return _WinApiMutex()


def instanz_pruefen(zugriff: MutexZugriff | None = None) -> bool:
    """Prueft, ob bereits eine andere Instanz des Programms laeuft.

    Liefert ``True``, wenn eine andere Instanz bereits laeuft (Doppelstart
    erkannt) -- ``False``, wenn diese Instanz die einzige ist. Muss in
    ``gui.py::main()`` als allererste Aktion aufgerufen werden, bevor
    Konfiguration geladen oder eine FritzBox-Verbindung aufgebaut wird
    (Akzeptanzkriterium (a)/(c) aus Ticket #46: die zweite Instanz darf
    keine Nebenwirkungen wie Messwerte oder TR-064-Zugriffe erzeugen).
    """
    aufgeloester_zugriff = zugriff or _standard_zugriff()
    doppelstart = aufgeloester_zugriff.erstellen_oder_pruefen(MUTEX_NAME)
    if doppelstart:
        logger.warning(
            "Doppelstart erkannt (Mutex %s existiert bereits) - diese"
            " Instanz wird beendet.",
            MUTEX_NAME,
        )
    else:
        logger.debug("Einzelinstanz-Mutex angelegt (%s).", MUTEX_NAME)
    return doppelstart


if sys.platform != "win32":  # pragma: no cover
    logger.debug(
        "einzelinstanz.py auf Nicht-Windows-Plattform importiert -"
        " _WinApiMutex waere zur Laufzeit nicht nutzbar (ctypes.windll"
        " existiert nur unter Windows). Das Projekt ist laut KONZEPT.md"
        " Windows-only; dieser Hinweis dient nur der Fehlersuche in"
        " abweichenden Umgebungen."
    )
