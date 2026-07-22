"""Tests fuer die SQLite-Schicht (Schema, Schreiben/Lesen, Fehlerpfade)."""

from pathlib import Path

import pytest

from fritzboxanalyse.speicher import (
    EreignisTyp,
    Speicher,
    SpeicherFehler,
    datenbank_zuruecksetzen,
)

T0 = "2026-07-18T20:00:00+00:00"
T_TAG_ANFANG = "2026-07-18T00:00:00+00:00"
T_TAG_ENDE = "2026-07-19T00:00:00+00:00"


@pytest.fixture
def db_pfad(tmp_path: Path) -> Path:
    return tmp_path / "daten.sqlite"


def test_messung_schreiben_und_lesen(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben("fritzbox", "uptime_s", 120.0, ts=T0)
        sp.messung_schreiben(
            "fritzbox", "uptime_s", 130.0, ts="2026-07-18T20:00:10+00:00"
        )
        sp.messung_schreiben("ping", "rtt_ms", 25.5, ts="2026-07-18T20:00:05+00:00")
        werte = sp.messungen_lesen(
            "uptime_s", T0, "2026-07-18T20:59:59+00:00"
        )
    assert [m.wert for m in werte] == [120.0, 130.0]
    assert werte[0].quelle == "fritzbox"


def test_messung_zeitfenster_grenzen(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben("ping", "rtt_ms", 1.0, ts="2026-07-18T19:59:59+00:00")
        sp.messung_schreiben("ping", "rtt_ms", 2.0, ts="2026-07-18T20:00:00+00:00")
        werte = sp.messungen_lesen(
            "rtt_ms", T0, "2026-07-18T21:00:00+00:00"
        )
    assert [m.wert for m in werte] == [2.0]


def test_ereignis_roundtrip_mit_details(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(
            EreignisTyp.RECONNECT,
            {"uptime_vorher": 86400, "uptime_nachher": 5},
            ts="2026-07-18T20:15:00+00:00",
        )
        ereignisse = sp.ereignisse_lesen(
            T0, "2026-07-18T21:00:00+00:00"
        )
    assert len(ereignisse) == 1
    assert ereignisse[0].typ is EreignisTyp.RECONNECT
    assert ereignisse[0].details["uptime_nachher"] == 5


def test_ereignis_korrupter_typ_wird_gemeldet(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp._db.execute(
            "INSERT INTO ereignis (ts, typ, details_json) VALUES (?, ?, ?)",
            (T0, "unbekannter_typ", "{}"),
        )
        sp._db.commit()
        with pytest.raises(SpeicherFehler, match="Korrupter Ereignis-Datensatz"):
            sp.ereignisse_lesen(T_TAG_ANFANG, T_TAG_ENDE)


def test_sitzung_lebenszyklus(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        assert sp.offene_sitzung() is None
        sid = sp.sitzung_starten(ts=T0)
        offen = sp.offene_sitzung()
        assert offen is not None and offen.id == sid and offen.ende is None
        sp.sitzung_beenden(sid, ts="2026-07-18T22:00:00+00:00")
        assert sp.offene_sitzung() is None
        alle = sp.sitzungen_lesen()
    assert len(alle) == 1
    assert alle[0].ende == "2026-07-18T22:00:00+00:00"


def test_sitzung_beenden_unbekannte_id(db_pfad: Path) -> None:
    with (
        Speicher(db_pfad) as sp,
        pytest.raises(SpeicherFehler, match="existiert nicht"),
    ):
        sp.sitzung_beenden(999)


def test_sitzung_doppelt_beenden(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sid = sp.sitzung_starten()
        sp.sitzung_beenden(sid)
        with pytest.raises(SpeicherFehler, match="bereits beendet"):
            sp.sitzung_beenden(sid)


def test_zugriff_ohne_with_block(db_pfad: Path) -> None:
    sp = Speicher(db_pfad)
    with pytest.raises(SpeicherFehler, match="nicht geoeffnet"):
        sp.messung_schreiben("x", "y", 1.0)


def test_daten_ueberleben_neuoeffnung(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(
            EreignisTyp.STOERUNG_MANUELL, ts="2026-07-18T20:30:00+00:00"
        )
    with Speicher(db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen(
            T_TAG_ANFANG, T_TAG_ENDE
        )
    assert [e.typ for e in ereignisse] == [EreignisTyp.STOERUNG_MANUELL]


def test_ereignisse_lesen_erkennt_historische_delta_typen_abwaertskompatibel(
    db_pfad: Path,
) -> None:
    # Vor der Umbenennung (delta_manuell/delta_verdacht -> stoerung_manuell/
    # stoerung_vermutet) geschriebene Datensaetze muessen weiterhin korrekt
    # eingelesen werden, damit bereits aufgezeichnete Vorfaelle nach einem
    # Tool-Update nicht "verschwinden".
    import sqlite3

    with Speicher(db_pfad):
        pass  # Schema anlegen
    roh = sqlite3.connect(db_pfad)
    roh.execute(
        "INSERT INTO ereignis (ts, typ, details_json) VALUES (?, ?, ?)",
        (T0, "delta_manuell", "{}"),
    )
    roh.execute(
        "INSERT INTO ereignis (ts, typ, details_json) VALUES (?, ?, ?)",
        ("2026-07-18T20:05:00+00:00", "delta_verdacht", "{}"),
    )
    roh.commit()
    roh.close()

    with Speicher(db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen(T_TAG_ANFANG, T_TAG_ENDE)
    assert [e.typ for e in ereignisse] == [
        EreignisTyp.STOERUNG_MANUELL,
        EreignisTyp.STOERUNG_VERMUTET,
    ]


def test_unlesbarer_pfad_meldet_speicherfehler(tmp_path: Path) -> None:
    # Eine Datei als "Verzeichnis" missbrauchen -> mkdir muss scheitern.
    datei = tmp_path / "blockiert"
    datei.write_text("x")
    with (
        pytest.raises(SpeicherFehler, match="kann nicht geoeffnet werden"),
        Speicher(datei / "daten.sqlite"),
    ):
        pass


# -- datenbank_zuruecksetzen (Ticket #58) ------------------------------------


def test_datenbank_zuruecksetzen_loescht_dateien(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(EreignisTyp.RECONNECT, ts=T0)
    assert db_pfad.is_file()

    datenbank_zuruecksetzen(db_pfad)

    assert not db_pfad.exists()


def test_datenbank_zuruecksetzen_loescht_wal_und_shm(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(EreignisTyp.RECONNECT, ts=T0)
    # WAL-Begleitdateien kuenstlich anlegen, um zu verifizieren, dass sie
    # mit entfernt werden (im Normalbetrieb legt SQLite selbst an/raeumt
    # per Checkpoint auf, daher hier explizit nachgestellt).
    wal = db_pfad.with_name(db_pfad.name + "-wal")
    shm = db_pfad.with_name(db_pfad.name + "-shm")
    wal.write_bytes(b"")
    shm.write_bytes(b"")

    datenbank_zuruecksetzen(db_pfad)

    assert not wal.exists()
    assert not shm.exists()


def test_datenbank_zuruecksetzen_ohne_vorhandene_datei_kein_fehler(
    db_pfad: Path,
) -> None:
    assert not db_pfad.exists()
    datenbank_zuruecksetzen(db_pfad)  # darf nicht werfen


def test_datenbank_nach_reset_neu_nutzbar(db_pfad: Path) -> None:
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(EreignisTyp.RECONNECT, ts=T0)

    datenbank_zuruecksetzen(db_pfad)

    with Speicher(db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen(T_TAG_ANFANG, T_TAG_ENDE)
    assert ereignisse == []
