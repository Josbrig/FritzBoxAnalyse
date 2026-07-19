"""Tests der Autostart-Logik mit einer Fake-Registry (winreg ist Windows-only)."""

from fritzboxanalyse.autostart import (
    AUTOSTART_WERT_NAME,
    aktivieren,
    anwenden,
    deaktivieren,
    ist_aktiv,
)


class FakeRegistry:
    """Nachgebildeter HKCU-Run-Schluessel im Speicher."""

    def __init__(self) -> None:
        self.werte: dict[str, str] = {}

    def lesen(self, wert_name: str) -> str | None:
        return self.werte.get(wert_name)

    def schreiben(self, wert_name: str, kommando: str) -> None:
        self.werte[wert_name] = kommando

    def loeschen(self, wert_name: str) -> None:
        self.werte.pop(wert_name, None)


def test_anfangszustand_ist_inaktiv() -> None:
    registry = FakeRegistry()
    assert ist_aktiv(registry) is False


def test_aktivieren_setzt_eintrag() -> None:
    registry = FakeRegistry()
    aktivieren(registry)
    assert ist_aktiv(registry) is True
    assert AUTOSTART_WERT_NAME in registry.werte


def test_deaktivieren_entfernt_eintrag() -> None:
    registry = FakeRegistry()
    aktivieren(registry)
    deaktivieren(registry)
    assert ist_aktiv(registry) is False


def test_deaktivieren_ohne_vorherigen_eintrag_ist_kein_fehler() -> None:
    registry = FakeRegistry()
    deaktivieren(registry)  # darf nicht werfen
    assert ist_aktiv(registry) is False


def test_anwenden_true_aktiviert() -> None:
    registry = FakeRegistry()
    anwenden(True, registry)
    assert ist_aktiv(registry) is True


def test_anwenden_false_deaktiviert() -> None:
    registry = FakeRegistry()
    aktivieren(registry)
    anwenden(False, registry)
    assert ist_aktiv(registry) is False


def test_kommando_verweist_auf_aktuellen_interpreter() -> None:
    import sys

    registry = FakeRegistry()
    aktivieren(registry)
    assert sys.executable in registry.werte[AUTOSTART_WERT_NAME]


def test_wiederholtes_aktivieren_ist_idempotent() -> None:
    registry = FakeRegistry()
    aktivieren(registry)
    erster_wert = registry.werte[AUTOSTART_WERT_NAME]
    aktivieren(registry)
    assert registry.werte[AUTOSTART_WERT_NAME] == erster_wert
    assert len(registry.werte) == 1
