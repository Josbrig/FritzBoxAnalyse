"""Tests der GUI-Einstiegspunkt-Verzweigungslogik (Ticket #44).

Echte tkinter-/pystray-Fenster sind nicht sinnvoll unittestbar (GUI-Loop,
siehe einrichtung.py/tray.py-Docstrings) -- getestet wird stattdessen die
Entscheidungslogik "Assistent zeigen oder nicht" und "Verbindung mit
gespeicherten Zugangsdaten gelingt/scheitert", jeweils mit injizierten
Fakes/Monkeypatches, analog zum Muster in test_anmeldung.py/
test_monitor_konfig.py.
"""

from pathlib import Path

import pytest

from fritzboxanalyse import gui, konfig
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import Konfiguration


@pytest.fixture
def konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="messuser",
        anwendungs_prozessname="Beispielanwendung.exe",
        ping_ziele_wan=("1.1.1.1", "9.9.9.9"),
        datenverzeichnis=tmp_path,
    )


class FakeZugriff:
    hat_dsl = True


# -- verbinden_mit_gespeicherten_zugangsdaten --------------------------------


def test_kein_gespeichertes_passwort_liefert_none(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(konfig.keyring, "get_password", lambda dienst, nutzer: None)
    assert gui.verbinden_mit_gespeicherten_zugangsdaten(konfiguration) is None


def test_gespeichertes_passwort_verbindet_erfolgreich(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        konfig.keyring, "get_password", lambda dienst, nutzer: "geheim"
    )

    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        assert passwort == "geheim"
        return FakeZugriff()  # type: ignore[return-value]

    monkeypatch.setattr(gui, "verbinden_mit_fallback", _mit_verbinder(verbinder))
    ergebnis = gui.verbinden_mit_gespeicherten_zugangsdaten(konfiguration)
    assert isinstance(ergebnis, FakeZugriff)


@pytest.mark.parametrize(
    "fehler",
    [
        FritzboxZugangVerweigert("abgelehnt"),
        FritzboxRechteFehlt("kein Recht"),
        FritzboxNichtErreichbar("keine Antwort"),
    ],
)
def test_verbindungsfehler_liefert_none(
    konfiguration: Konfiguration,
    monkeypatch: pytest.MonkeyPatch,
    fehler: Exception,
) -> None:
    monkeypatch.setattr(
        konfig.keyring, "get_password", lambda dienst, nutzer: "geheim"
    )

    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        raise fehler

    monkeypatch.setattr(gui, "verbinden_mit_fallback", _mit_verbinder(verbinder))
    assert gui.verbinden_mit_gespeicherten_zugangsdaten(konfiguration) is None


def _mit_verbinder(verbinder: object) -> object:
    """Ersetzt verbinden_mit_fallback durch eine Variante mit festem verbinder.

    ``verbinden_mit_fallback`` selbst (fritzbox.py) ist bereits getestet
    (test_fritzbox.py) -- hier wird nur geprueft, dass gui.py sie mit dem
    Passwort aus dem Credential Manager aufruft, nicht ihr Fallback-Verhalten
    erneut.
    """

    def ersatz(
        adresse: str,
        fallback_adresse: str,
        benutzer: str,
        passwort: str,
    ) -> FritzboxZugriff:
        return verbinder(adresse, benutzer, passwort)  # type: ignore[operator]

    return ersatz


# -- main(): Assistent vs. direkt Tray ---------------------------------------


def test_main_zeigt_assistent_wenn_zugangsdaten_unbekannt(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[str] = []
    monkeypatch.setattr(gui, "instanz_pruefen", lambda: False)
    monkeypatch.setattr(gui, "konfiguration_laden", lambda: konfiguration)
    monkeypatch.setattr(gui, "zugangsdaten_bekannt", lambda k: False)
    monkeypatch.setattr(
        gui, "_assistent_zeigen", lambda k: aufrufe.append("assistent")
    )
    monkeypatch.setattr(
        gui,
        "verbinden_mit_gespeicherten_zugangsdaten",
        lambda k: FakeZugriff(),  # type: ignore[return-value]
    )
    monkeypatch.setattr(
        gui, "_hauptfenster_mit_monitor_zeigen", lambda k, z: aufrufe.append("tray")
    )
    code = gui.main()
    assert code == 0
    assert aufrufe == ["assistent", "tray"]


def test_main_ueberspringt_assistent_wenn_zugangsdaten_bekannt(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[str] = []
    monkeypatch.setattr(gui, "instanz_pruefen", lambda: False)
    monkeypatch.setattr(gui, "konfiguration_laden", lambda: konfiguration)
    monkeypatch.setattr(gui, "zugangsdaten_bekannt", lambda k: True)
    monkeypatch.setattr(
        gui, "_assistent_zeigen", lambda k: aufrufe.append("assistent")
    )
    monkeypatch.setattr(
        gui,
        "verbinden_mit_gespeicherten_zugangsdaten",
        lambda k: FakeZugriff(),  # type: ignore[return-value]
    )
    monkeypatch.setattr(
        gui, "_hauptfenster_mit_monitor_zeigen", lambda k, z: aufrufe.append("tray")
    )
    code = gui.main()
    assert code == 0
    assert aufrufe == ["tray"]


def test_main_bricht_ab_wenn_keine_verbindung_zustandekommt(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(gui, "instanz_pruefen", lambda: False)
    monkeypatch.setattr(gui, "konfiguration_laden", lambda: konfiguration)
    monkeypatch.setattr(gui, "zugangsdaten_bekannt", lambda k: True)
    monkeypatch.setattr(
        gui, "verbinden_mit_gespeicherten_zugangsdaten", lambda k: None
    )
    code = gui.main()
    assert code == 2


# -- main(): Einzelinstanz-Schutz (Ticket #46) -------------------------------


def test_main_meldet_doppelstart_und_beendet_sich_ohne_konfiguration_zu_laden(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Bei erkanntem Doppelstart darf main() keine Nebenwirkung erzeugen.

    Insbesondere darf konfiguration_laden() nicht aufgerufen werden --
    Akzeptanzkriterium (c) aus Ticket #46 verlangt, dass die zweite Instanz
    die erste in keiner Weise stoert (kein Konfigurations-Zugriff, keine
    FritzBox-Verbindung, keine Messwerte).
    """
    aufrufe: list[str] = []
    monkeypatch.setattr(gui, "instanz_pruefen", lambda: True)
    monkeypatch.setattr(
        gui, "_doppelstart_melden", lambda: aufrufe.append("meldung")
    )
    monkeypatch.setattr(
        gui,
        "konfiguration_laden",
        lambda: aufrufe.append("konfiguration_laden"),  # type: ignore[func-returns-value]
    )
    code = gui.main()
    assert code == gui.EXIT_CODE_DOPPELSTART
    assert aufrufe == ["meldung"]


def test_main_laeuft_normal_wenn_keine_zweite_instanz_erkannt(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[str] = []
    monkeypatch.setattr(gui, "instanz_pruefen", lambda: False)
    monkeypatch.setattr(
        gui, "_doppelstart_melden", lambda: aufrufe.append("meldung")
    )
    monkeypatch.setattr(gui, "konfiguration_laden", lambda: konfiguration)
    monkeypatch.setattr(gui, "zugangsdaten_bekannt", lambda k: True)
    monkeypatch.setattr(
        gui,
        "verbinden_mit_gespeicherten_zugangsdaten",
        lambda k: FakeZugriff(),  # type: ignore[return-value]
    )
    monkeypatch.setattr(
        gui, "_hauptfenster_mit_monitor_zeigen", lambda k, z: aufrufe.append("tray")
    )
    code = gui.main()
    assert code == 0
    assert aufrufe == ["tray"]
