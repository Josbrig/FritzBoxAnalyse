"""Tests des Status-/Qualitaetsberichts (Ticket #124), kein Dateisystemzugriff
ausser fuer schreibe_statusbericht."""

import html
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fritzboxanalyse.bericht import KI_KENNZEICHNUNG_HINWEIS
from fritzboxanalyse.speicher import Messung
from fritzboxanalyse.statusbericht import (
    StatusberichtDaten,
    erzeuge_statusbericht,
    schreibe_statusbericht,
)

_VON = "2026-07-26T08:00:00+00:00"
_BIS = "2026-07-26T10:00:00+00:00"


def _crc_reihe(werte: list[float]) -> list[Messung]:
    basis = datetime(2026, 7, 26, 8, 0, tzinfo=UTC)
    return [
        Messung(
            ts=(basis + timedelta(hours=i)).isoformat(),
            quelle="fritzbox",
            metrik="crc_gesamt",
            wert=wert,
        )
        for i, wert in enumerate(werte)
    ]


def _daten(**overrides: object) -> StatusberichtDaten:
    basis = {
        "snr_marge_down_db": 21.0,
        "snr_marge_up_db": 20.0,
        "rate_down_kbps": 63671.0,
        "max_rate_down_kbps": 65000.0,
        "rate_up_kbps": 23360.0,
        "max_rate_up_kbps": 24000.0,
        "data_path": "Fast",
        "crc_werte": _crc_reihe([0.0, 0.0]),
        "fec_werte": _crc_reihe([0.0, 0.0]),
        "von_ts": _VON,
        "bis_ts": _BIS,
    }
    basis.update(overrides)
    return StatusberichtDaten(**basis)  # type: ignore[arg-type]


def test_bericht_hat_eigenen_titel_getrennt_vom_stoerungsbericht() -> None:
    html_text = erzeuge_statusbericht(_daten())
    assert "Status- und Qualitaetsbericht" in html_text
    assert "<title>Status- und Qualitaetsbericht</title>" in html_text


def test_bericht_erwaehnt_praeventiven_charakter() -> None:
    html_text = erzeuge_statusbericht(_daten())
    assert "unabhaengig davon, ob" in html_text
    assert "Leitungsbericht" in html_text  # Verweis auf den anderen Bericht


def test_bericht_zeigt_ki_kennzeichnung_sichtbar_und_maschinenlesbar() -> None:
    html_text = erzeuge_statusbericht(_daten())
    assert html.escape(KI_KENNZEICHNUNG_HINWEIS) in html_text
    assert '<meta name="ai-generated" content="true">' in html_text
    body_start = html_text.index("<body>")
    hinweis_position = html_text.index(html.escape(KI_KENNZEICHNUNG_HINWEIS))
    assert body_start < hinweis_position < html_text.index("<h1>"), (
        "KI-Hinweis muss sichtbar VOR der Hauptueberschrift stehen"
    )


def test_bericht_zeigt_ausgewerteten_zeitraum() -> None:
    html_text = erzeuge_statusbericht(_daten())
    von_erwartet = (
        datetime.fromisoformat(_VON).astimezone().strftime("%d.%m.%Y %H:%M")
    )
    bis_erwartet = (
        datetime.fromisoformat(_BIS).astimezone().strftime("%d.%m.%Y %H:%M")
    )
    assert von_erwartet in html_text
    assert bis_erwartet in html_text


def test_bericht_bei_guten_werten_enthaelt_keine_kritischen_texte() -> None:
    html_text = erzeuge_statusbericht(_daten())
    assert "kritisch" not in html_text.lower()
    assert "#c62828" not in html_text


def test_bericht_bei_kritischer_snr_marge_zeigt_rote_ampel() -> None:
    daten = _daten(snr_marge_down_db=2.0)
    html_text = erzeuge_statusbericht(daten)
    assert "#c62828" in html_text
    assert "kritisch" in html_text.lower()


def test_bericht_bei_grenzwertiger_snr_marge_zeigt_gelbe_ampel() -> None:
    daten = _daten(snr_marge_down_db=7.0)
    html_text = erzeuge_statusbericht(daten)
    assert "#dbab09" in html_text


def test_bericht_ohne_snr_marge_zeigt_nicht_verfuegbar() -> None:
    daten = _daten(snr_marge_down_db=None, snr_marge_up_db=None)
    html_text = erzeuge_statusbericht(daten)
    assert "nicht verfuegbar" in html_text


def test_bericht_bei_hoher_crc_rate_zeigt_kritischen_fehlertext() -> None:
    daten = _daten(
        crc_werte=_crc_reihe([0.0, 50_000.0]),
        fec_werte=_crc_reihe([0.0, 10_000.0]),
    )
    html_text = erzeuge_statusbericht(daten)
    assert "auffaellig hohe Fehlerrate" in html_text


def test_bericht_ohne_genug_fehlerzaehler_daten_sagt_das() -> None:
    daten = _daten(crc_werte=_crc_reihe([0.0]), fec_werte=_crc_reihe([0.0]))
    html_text = erzeuge_statusbericht(daten)
    assert "nicht genug" in html_text.lower()


def test_bericht_zeigt_latenzpfad_information() -> None:
    daten = _daten(data_path="Interleaved")
    html_text = erzeuge_statusbericht(daten)
    assert "Interleaved" in html_text


def test_bericht_niemals_enthaelt_konfigurationsanleitung() -> None:
    # Regressionstest ueber den kompletten erzeugten Bericht (nicht nur die
    # einzelnen Textbausteine aus test_qualitaetsempfehlung.py).
    daten = _daten(
        snr_marge_down_db=2.0,
        rate_down_kbps=10_000.0,
        max_rate_down_kbps=65000.0,
        crc_werte=_crc_reihe([0.0, 50_000.0]),
        fec_werte=_crc_reihe([0.0, 10_000.0]),
    )
    html_text = erzeuge_statusbericht(daten).lower()
    for muster in ("stellen sie", "schalten sie", "aendern sie", "ändern sie"):
        assert muster not in html_text


def test_erzeugt_am_default_ist_lokalzeit_und_konsistent() -> None:
    zeitpunkt = "2026-07-26T12:00:00+00:00"
    html_text = erzeuge_statusbericht(_daten(), erzeugt_am=zeitpunkt)
    erwartet = (
        datetime.fromisoformat(zeitpunkt).astimezone().strftime("%d.%m.%Y %H:%M:%S")
    )
    assert erwartet in html_text
    assert "(UTC)" not in html_text


def test_schreibe_statusbericht_nutzt_eigenen_dateinamen(tmp_path: Path) -> None:
    inhalt = erzeuge_statusbericht(_daten())
    jetzt = datetime(2026, 7, 26, 12, 0)
    pfad = schreibe_statusbericht(inhalt, tmp_path, jetzt=jetzt)
    assert pfad.name == "Statusbericht_2026-07-26.html"
    assert pfad.is_file()
    assert pfad.name != "Leitungsbericht_2026-07-26.html"
