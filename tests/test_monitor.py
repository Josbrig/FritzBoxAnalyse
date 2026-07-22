"""Tests fuer Monitor._fritzbox_schleife (Ticket #54: Herzschlag-Messwert).

Fake-Verbindungstest (Testkonzept 4.4, Stufe 2): ``Monitor`` erwartet nur ein
Objekt mit einer ``messwerte()``-Methode (Duck-Typing, siehe
``fritzbox.py::FritzboxZugriff``) -- ein minimales Fake genuegt, die volle
TR-064-Kette muss dafuer nicht nachgebaut werden.
"""

import threading
from pathlib import Path

import pytest

from fritzboxanalyse import monitor as monitor_modul
from fritzboxanalyse.fritzbox import (
    DslFehlerzaehler,
    DslZustand,
    FritzboxMesswerte,
    FritzboxNichtErreichbar,
    WanZustand,
)
from fritzboxanalyse.konfig import Konfiguration
from fritzboxanalyse.monitor import Monitor
from fritzboxanalyse.speicher import Speicher

_ERFOLGREICHE_MESSWERTE = FritzboxMesswerte(
    wan=WanZustand(verbunden=True, uptime_s=1000, externe_ip=None),
    dsl=DslZustand(status_up=None, rate_down_kbps=None, rate_up_kbps=None),
    fehler=DslFehlerzaehler(crc=None, fec=None),
    link_up=None,
)


class _FakeZugriffImmerErfolgreich:
    hat_dsl = False

    def messwerte(self) -> FritzboxMesswerte:
        return _ERFOLGREICHE_MESSWERTE


class _FakeZugriffImmerFehlschlag:
    hat_dsl = False

    def messwerte(self) -> FritzboxMesswerte:
        raise FritzboxNichtErreichbar("simulierter Testfehlschlag")


def _konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        spiel_prozessname="Nichtvorhanden.exe",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
    )


@pytest.fixture(autouse=True)
def _kurzes_poll_intervall(monkeypatch: pytest.MonkeyPatch) -> None:
    # FRITZBOX_POLL_INTERVALL_S ist normal 10s (Docs/KONZEPT.md §5.1) -- fuer
    # den Test drastisch verkuerzt, damit ein Durchlauf nicht 10s Realzeit
    # braucht. _fritzbox_schleife liest die Konstante als Modulattribut bei
    # jedem while-Durchlauf neu, daher wirkt das Patchen des Modulattributs.
    monkeypatch.setattr(monitor_modul, "FRITZBOX_POLL_INTERVALL_S", 0.05)


def _einen_durchlauf_ausfuehren(monitor: Monitor) -> None:
    """Laesst ``_fritzbox_schleife`` genau einen Durchlauf ausfuehren."""

    def _nach_erstem_durchlauf_stoppen() -> None:
        # Zwei Intervalle abwarten (erster Durchlauf + etwas Puffer), dann
        # das Stop-Event setzen, damit die while-Schleife nach dem ersten
        # Poll endet, statt endlos weiterzulaufen.
        monitor._stop.wait(timeout=0.15)
        monitor._stop.set()

    wachthread = threading.Thread(target=_nach_erstem_durchlauf_stoppen, daemon=True)
    wachthread.start()
    monitor._fritzbox_schleife()
    wachthread.join(timeout=5)


def test_herzschlag_bei_erfolgreichem_poll(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    _einen_durchlauf_ausfuehren(monitor)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
    poll_erfolg_werte = [w for w in werte if w.quelle == "fritzbox"]
    assert len(poll_erfolg_werte) >= 1
    assert poll_erfolg_werte[-1].wert == 1.0


def test_herzschlag_bei_fehlgeschlagenem_poll(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerFehlschlag())
    _einen_durchlauf_ausfuehren(monitor)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
    poll_erfolg_werte = [w for w in werte if w.quelle == "fritzbox"]
    assert len(poll_erfolg_werte) >= 1
    assert poll_erfolg_werte[-1].wert == 0.0
