"""Tests der Einzelinstanz-Erkennung mit einem Fake-Mutex (Ticket #46).

``ctypes.windll`` ist nur unter Windows nutzbar -- getestet wird deshalb
ausschliesslich die Erkennungslogik (:func:`instanz_pruefen`) gegen ein
injiziertes Fake, analog zum Muster in test_autostart.py (FakeRegistry).
"""

from fritzboxanalyse.einzelinstanz import MUTEX_NAME, instanz_pruefen


class FakeMutex:
    """Simuliert einen systemweiten Mutex im Prozessspeicher.

    ``bereits_belegt`` bildet nach, dass eine andere (fiktive) Instanz den
    Mutex schon haelt, bevor ``erstellen_oder_pruefen`` je aufgerufen wurde
    -- z. B. um den Fall "diese Instanz ist die zweite" direkt zu testen,
    ohne zwei FakeMutex-Objekte denselben Zustand teilen zu lassen.
    """

    def __init__(self, bereits_belegt: bool = False) -> None:
        self._existiert = bereits_belegt
        self.aufrufe: list[str] = []

    def erstellen_oder_pruefen(self, name: str) -> bool:
        self.aufrufe.append(name)
        existierte_schon = self._existiert
        self._existiert = True
        return existierte_schon


def test_erste_instanz_erkennt_keinen_doppelstart() -> None:
    mutex = FakeMutex()
    assert instanz_pruefen(mutex) is False


def test_zweite_instanz_erkennt_doppelstart() -> None:
    mutex = FakeMutex(bereits_belegt=True)
    assert instanz_pruefen(mutex) is True


def test_erster_aufruf_verwendet_den_definierten_mutex_namen() -> None:
    mutex = FakeMutex()
    instanz_pruefen(mutex)
    assert mutex.aufrufe == [MUTEX_NAME]


def test_wiederholter_aufruf_meldet_erst_beim_zweiten_mal_doppelstart() -> None:
    # Zwei aufeinanderfolgende Aufrufe auf demselben FakeMutex-Objekt bilden
    # nach, was innerhalb *eines* Prozesses passieren wuerde, wenn
    # instanz_pruefen() versehentlich zweimal aufgerufen wird: erst nach dem
    # ersten Aufruf "existiert" der Mutex aus Sicht dieses Fakes.
    mutex = FakeMutex()
    erster = instanz_pruefen(mutex)
    zweiter = instanz_pruefen(mutex)
    assert erster is False
    assert zweiter is True


def test_mutex_name_ist_systemweit_qualifiziert() -> None:
    # "Global\\"-Praefix ist Voraussetzung dafuer, dass der Schutz auch
    # sitzungsuebergreifend (mehrere angemeldete Benutzer/RDP) greift.
    assert MUTEX_NAME.startswith("Global\\")
