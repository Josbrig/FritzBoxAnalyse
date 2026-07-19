"""Tests der Tray-Ampellogik (GUI-frei, injizierte Zeit) und des Delta-Knopfs."""

from pathlib import Path

from fritzboxanalyse.speicher import EreignisTyp, Speicher
from fritzboxanalyse.tray import (
    AUFFAELLIGKEIT_FENSTER_S,
    NICHT_ERREICHBAR_SCHWELLE_S,
    Ampel,
    TrayZustand,
    delta_knopf_gedrueckt,
)


class Uhr:
    """Steuerbare Zeitquelle fuer deterministische Tests."""

    def __init__(self, start: float = 0.0) -> None:
        self.wert = start

    def __call__(self) -> float:
        return self.wert


def test_anfangszustand_ist_gruen() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    assert zustand.ampel is Ampel.GRUEN


def test_erreichbar_bleibt_gruen() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += 60
    zustand.poll_erfolgreich()
    assert zustand.ampel is Ampel.GRUEN


def test_ereignis_faerbt_gelb_und_klingt_ab() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
    assert zustand.ampel is Ampel.GELB
    uhr.wert += AUFFAELLIGKEIT_FENSTER_S - 1
    assert zustand.ampel is Ampel.GELB
    uhr.wert += 2
    assert zustand.ampel is Ampel.GRUEN


def test_lange_nicht_erreichbar_wird_grau() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.ampel is Ampel.GRAU
    assert zustand.dauerhaft_nicht_erreichbar is True


def test_kurz_nicht_erreichbar_bleibt_gruen() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S - 1
    assert zustand.ampel is Ampel.GRUEN


def test_grau_hat_vorrang_vor_gelb() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    zustand.ereignis_gemeldet(EreignisTyp.FEHLERBURST)
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.ampel is Ampel.GRAU


def test_ohne_poll_keine_graufaerbung() -> None:
    # KONZEPT.md 6.2: grau bedeutet "war erreichbar, ist es jetzt nicht
    # mehr" - vor dem allerersten Poll gibt es dafuer noch keine Grundlage.
    zustand = TrayZustand(jetzt=Uhr(start=99999.0))
    assert zustand.ampel is not Ampel.GRAU


def test_status_saetze_sind_alltagssprachlich() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    assert "gut" in zustand.status_satz().lower()
    zustand.ereignis_gemeldet(EreignisTyp.RESYNC)
    assert "auffaelligkeit" in zustand.status_satz().lower()
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert "nicht erreichbar" in zustand.status_satz().lower()


def test_delta_knopf_schreibt_delta_manuell(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    delta_knopf_gedrueckt(db_pfad)
    with Speicher(db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen(
            "2020-01-01T00:00:00+00:00", "2099-01-01T00:00:00+00:00"
        )
    assert [e.typ for e in ereignisse] == [EreignisTyp.DELTA_MANUELL]
