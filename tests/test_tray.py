"""Tests der Tray-Ampellogik (GUI-frei, injizierte Zeit), des Delta-Knopfs
und des Bericht-Knopfs (Ticket #31)."""

from datetime import UTC, datetime
from pathlib import Path

from fritzboxanalyse.speicher import EreignisTyp, Speicher
from fritzboxanalyse.tray import (  # noqa: PLC2701 (Testzugriff auf _bericht_knopf_gedrueckt)
    AUFFAELLIGKEIT_FENSTER_S,
    NICHT_ERREICHBAR_SCHWELLE_S,
    Ampel,
    TrayZustand,
    _bericht_knopf_gedrueckt,
    bericht_erstellen,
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


# -- Bericht-Knopf (Ticket #31, KONZEPT.md §6.3) ----------------------------

_JETZT = datetime(2026, 7, 20, 12, 0, 0, tzinfo=UTC)


def _gefuellte_db(db_pfad: Path) -> None:
    """Legt einen realistischen Mini-Datenbestand fuer die Bericht-Tests an."""
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben(
            "fritzbox", "uptime_s", 100.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "ping:1.1.1.1", "rtt_ms", 20.0, ts="2026-07-20T10:00:05+00:00"
        )
        sp.messung_schreiben(
            "ping:9.9.9.9", "rtt_ms", 21.0, ts="2026-07-20T10:00:06+00:00"
        )
        sp.messung_schreiben(
            "ping:fritz.box", "rtt_ms", 1.0, ts="2026-07-20T10:00:07+00:00"
        )
        sp.ereignis_schreiben(
            EreignisTyp.RECONNECT,
            {"grund": "uptime_ruecksprung"},
            ts="2026-07-20T10:05:00+00:00",
        )
        sp.ereignis_schreiben(
            EreignisTyp.DELTA_MANUELL, ts="2026-07-20T10:05:30+00:00"
        )
        sitzung_id = sp.sitzung_starten(ts="2026-07-20T09:55:00+00:00")
        sp.sitzung_beenden(sitzung_id, ts="2026-07-20T10:30:00+00:00")


def test_bericht_erstellen_schreibt_datei_auf_desktop(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    ziel = tmp_path / "Desktop"
    pfad = bericht_erstellen(db_pfad, ziel, jetzt=_JETZT)
    assert pfad.is_file()
    assert pfad.parent == ziel
    assert pfad.name == "Leitungsbericht_2026-07-20.html"


def test_bericht_erstellen_enthaelt_verdikt_und_rohdaten(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "Leitung/Provider" in inhalt  # Reconnect im Korrelationsfenster
    assert "rtt_ms (ping:1.1.1.1)" in inhalt
    assert "rtt_ms (ping:9.9.9.9)" in inhalt
    assert "rtt_ms (ping:fritz.box)" in inhalt
    assert "uptime_s" in inhalt


def test_bericht_erstellen_trennt_ping_ziele_nicht_vermischt(tmp_path: Path) -> None:
    # Kernpunkt der (quelle, metrik)-Aufschluesselung: die drei rtt_ms-Werte
    # duerfen nicht unter einer gemeinsamen Ueberschrift landen.
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "<h3>rtt_ms</h3>" not in inhalt  # kein unaufgeschluesseltes "rtt_ms"
    assert inhalt.count("(ping:") == 3


def test_bericht_erstellen_ausserhalb_zeitraum_wird_nicht_beruecksichtigt(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(
            EreignisTyp.DELTA_MANUELL, ts="2026-01-01T00:00:00+00:00"
        )
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "keine Delta-Ereignisse" in inhalt or "Es wurden keine" in inhalt


def test_bericht_erstellen_ohne_daten_erzeugt_trotzdem_datei(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    assert pfad.is_file()


class _FakeOeffner:
    """Faelscht ``webbrowser.open`` fuer den Bericht-Knopf-Callback."""

    def __init__(self, erfolg: bool = True) -> None:
        self.erfolg = erfolg
        self.aufgerufen_mit: list[str] = []

    def __call__(self, url: str) -> bool:
        self.aufgerufen_mit.append(url)
        return self.erfolg


def test_bericht_knopf_gedrueckt_erzeugt_datei_und_oeffnet_sie(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    oeffner = _FakeOeffner()
    _bericht_knopf_gedrueckt(
        db_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    desktop = tmp_path / "Desktop"
    dateien = list(desktop.glob("Leitungsbericht_*.html"))
    assert len(dateien) == 1
    assert len(oeffner.aufgerufen_mit) == 1
    assert oeffner.aufgerufen_mit[0].startswith("file:")
    assert dateien[0].name in oeffner.aufgerufen_mit[0]


def test_bericht_knopf_gedrueckt_browser_fehlschlag_wird_nur_geloggt(
    tmp_path: Path, caplog: object
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    oeffner = _FakeOeffner(erfolg=False)
    # Darf nicht werfen, obwohl der Browser angeblich nicht oeffnen konnte.
    _bericht_knopf_gedrueckt(
        db_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    assert len(oeffner.aufgerufen_mit) == 1


def test_bericht_knopf_gedrueckt_fehler_wird_nicht_propagiert(
    tmp_path: Path,
) -> None:
    # db_pfad zeigt auf ein Verzeichnis statt eine Datei -> Speicher-Fehler.
    kaputter_pfad = tmp_path  # ist ein Verzeichnis, kein gueltiger DB-Pfad
    oeffner = _FakeOeffner()
    # Darf keine Exception nach aussen durchreichen (GUI-Callback-Vertrag).
    _bericht_knopf_gedrueckt(
        kaputter_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    assert oeffner.aufgerufen_mit == []
