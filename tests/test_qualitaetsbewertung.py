"""Tests der ereignisunabhaengigen Grundqualitaets-Bewertung (Ticket #121/#122)."""

from datetime import UTC, datetime, timedelta

from fritzboxanalyse.qualitaetsbewertung import (
    CRC_RATE_GRENZWERTIG_PRO_STUNDE,
    CRC_RATE_KOMFORTABEL_PRO_STUNDE,
    SNR_MARGE_GRENZWERTIG_DB,
    SNR_MARGE_KOMFORTABEL_DB,
    SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL,
    SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL,
    Qualitaetsstufe,
    datenpfad_bewerten,
    fehlerzaehler_trend_bewerten,
    snr_marge_bewerten,
    sync_rate_reserve_bewerten,
)
from fritzboxanalyse.speicher import Messung

# -- SNR-Marge -----------------------------------------------------------


def test_snr_marge_exakt_komfortabel_schwelle_ist_gut() -> None:
    ergebnis = snr_marge_bewerten(SNR_MARGE_KOMFORTABEL_DB)
    assert ergebnis.stufe == Qualitaetsstufe.GUT


def test_snr_marge_knapp_darueber_ist_gut() -> None:
    ergebnis = snr_marge_bewerten(SNR_MARGE_KOMFORTABEL_DB + 0.1)
    assert ergebnis.stufe == Qualitaetsstufe.GUT


def test_snr_marge_knapp_darunter_ist_grenzwertig() -> None:
    ergebnis = snr_marge_bewerten(SNR_MARGE_KOMFORTABEL_DB - 0.1)
    assert ergebnis.stufe == Qualitaetsstufe.GRENZWERTIG


def test_snr_marge_exakt_grenzwertig_schwelle_ist_grenzwertig() -> None:
    ergebnis = snr_marge_bewerten(SNR_MARGE_GRENZWERTIG_DB)
    assert ergebnis.stufe == Qualitaetsstufe.GRENZWERTIG


def test_snr_marge_knapp_darunter_ist_kritisch() -> None:
    ergebnis = snr_marge_bewerten(SNR_MARGE_GRENZWERTIG_DB - 0.1)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH


def test_snr_marge_deutlich_kritisch() -> None:
    ergebnis = snr_marge_bewerten(2.0)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH


def test_snr_marge_bewahrt_rohwert() -> None:
    ergebnis = snr_marge_bewerten(21.0)
    assert ergebnis.marge_db == 21.0


# -- Sync-Rate-Reserve -----------------------------------------------------


def test_sync_rate_exakt_komfortabel_schwelle_ist_gut() -> None:
    max_rate = 100_000.0
    rate = max_rate * SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL
    ergebnis = sync_rate_reserve_bewerten(rate, max_rate)
    assert ergebnis.stufe == Qualitaetsstufe.GUT


def test_sync_rate_knapp_darunter_ist_grenzwertig() -> None:
    max_rate = 100_000.0
    rate = max_rate * SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL - 1
    ergebnis = sync_rate_reserve_bewerten(rate, max_rate)
    assert ergebnis.stufe == Qualitaetsstufe.GRENZWERTIG


def test_sync_rate_exakt_grenzwertig_schwelle_ist_grenzwertig() -> None:
    max_rate = 100_000.0
    rate = max_rate * SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL
    ergebnis = sync_rate_reserve_bewerten(rate, max_rate)
    assert ergebnis.stufe == Qualitaetsstufe.GRENZWERTIG


def test_sync_rate_knapp_darunter_ist_kritisch() -> None:
    max_rate = 100_000.0
    rate = max_rate * SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL - 1
    ergebnis = sync_rate_reserve_bewerten(rate, max_rate)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH


def test_sync_rate_volle_ausschoepfung_ist_gut() -> None:
    ergebnis = sync_rate_reserve_bewerten(100_000.0, 100_000.0)
    assert ergebnis.stufe == Qualitaetsstufe.GUT
    assert ergebnis.anteil == 1.0


def test_sync_rate_ungueltige_maximalrate_liefert_defensiv_gut() -> None:
    # max_rate_kbps <= 0 ist in der Praxis nicht erwartet -- keine
    # Ursachenzuschreibung ohne belastbare Datenlage (Gebot "Fakten").
    ergebnis = sync_rate_reserve_bewerten(1000.0, 0.0)
    assert ergebnis.stufe == Qualitaetsstufe.GUT


# -- Datenpfad (reine Information, keine Ampel-Bewertung) ------------------


def test_datenpfad_fast_wird_unveraendert_durchgereicht() -> None:
    ergebnis = datenpfad_bewerten("Fast")
    assert ergebnis.data_path == "Fast"


def test_datenpfad_interleaved_wird_unveraendert_durchgereicht() -> None:
    ergebnis = datenpfad_bewerten("Interleaved")
    assert ergebnis.data_path == "Interleaved"


def test_datenpfad_none_bleibt_none() -> None:
    ergebnis = datenpfad_bewerten(None)
    assert ergebnis.data_path is None


# -- CRC-/FEC-Fehlerzaehler-Trend (Ticket #122) -----------------------------


def _messreihe(basis: datetime, werte_pro_stunde: list[float]) -> list[Messung]:
    """Baut eine chronologische Messreihe: ein Wert je volle Stunde ab
    ``basis``, kumulativer Zaehlerstand wie crc_gesamt/fec_gesamt."""
    return [
        Messung(
            ts=(basis + timedelta(hours=i)).isoformat(),
            quelle="fritzbox",
            metrik="crc_gesamt",
            wert=wert,
        )
        for i, wert in enumerate(werte_pro_stunde)
    ]


_BASIS = datetime(2026, 7, 26, 8, 0, tzinfo=UTC)


def test_trend_stabile_leitung_ohne_fehler_ist_gut() -> None:
    crc = _messreihe(_BASIS, [0.0, 0.0, 0.0, 0.0])
    fec = _messreihe(_BASIS, [0.0, 0.0, 0.0, 0.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.genug_daten
    assert ergebnis.stufe == Qualitaetsstufe.GUT
    assert ergebnis.crc_rate_pro_stunde == 0.0
    assert not ergebnis.fec_fruehwarnung


def test_trend_leicht_steigende_crc_rate_unterhalb_schwelle_ist_gut() -> None:
    # 300 CRC-Fehler ueber 3 Stunden = 100/h, deutlich unter 600/h.
    crc = _messreihe(_BASIS, [0.0, 300.0])
    fec = _messreihe(_BASIS, [0.0, 100.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.GUT
    assert ergebnis.crc_rate_pro_stunde == 300.0


def test_trend_crc_rate_exakt_komfortabel_schwelle_ist_grenzwertig() -> None:
    crc = _messreihe(_BASIS, [0.0, CRC_RATE_KOMFORTABEL_PRO_STUNDE])
    fec = _messreihe(_BASIS, [0.0, 0.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.GRENZWERTIG


def test_trend_crc_rate_exakt_grenzwertig_schwelle_ist_kritisch() -> None:
    crc = _messreihe(_BASIS, [0.0, CRC_RATE_GRENZWERTIG_PRO_STUNDE])
    fec = _messreihe(_BASIS, [0.0, 0.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH


def test_trend_deutlich_steigende_crc_rate_ist_kritisch() -> None:
    crc = _messreihe(_BASIS, [0.0, 50_000.0])
    fec = _messreihe(_BASIS, [0.0, 10_000.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH


def test_trend_fec_fruehwarnung_bei_stabilem_crc() -> None:
    # FEC steigt bereits deutlich, CRC bleibt bei 0 -- Fruehwarnung, aber
    # weiterhin GUT (Methodenkatalog §5.2: FEC steigt oft VOR CRC).
    crc = _messreihe(_BASIS, [0.0, 0.0])
    fec = _messreihe(_BASIS, [0.0, CRC_RATE_KOMFORTABEL_PRO_STUNDE])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.GUT
    assert ergebnis.fec_fruehwarnung


def test_trend_keine_fruehwarnung_wenn_bereits_kritisch() -> None:
    crc = _messreihe(_BASIS, [0.0, CRC_RATE_GRENZWERTIG_PRO_STUNDE])
    fec = _messreihe(_BASIS, [0.0, CRC_RATE_GRENZWERTIG_PRO_STUNDE])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.stufe == Qualitaetsstufe.KRITISCH
    assert not ergebnis.fec_fruehwarnung


def test_trend_resync_ruecksprung_wird_nicht_als_negative_rate_gewertet() -> None:
    # Zaehler springt bei einem Resync auf ~0 zurueck -- die Trend-
    # Bewertung darf das nicht als "sinkende Fehlerrate" missverstehen.
    crc = _messreihe(_BASIS, [500.0, 2.0])
    fec = _messreihe(_BASIS, [200.0, 1.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert ergebnis.crc_rate_pro_stunde == 0.0
    assert ergebnis.stufe == Qualitaetsstufe.GUT


def test_trend_zu_wenig_daten_liefert_genug_daten_false() -> None:
    crc = _messreihe(_BASIS, [0.0])
    fec = _messreihe(_BASIS, [0.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert not ergebnis.genug_daten


def test_trend_leere_reihen_liefert_genug_daten_false() -> None:
    ergebnis = fehlerzaehler_trend_bewerten([], [])
    assert not ergebnis.genug_daten


def test_trend_asymmetrische_datenlage_liefert_genug_daten_false() -> None:
    # CRC hat genug Messwerte, FEC nur einen -- beide Reihen muessen
    # ausreichend sein, sonst waere die Bewertung nur teilweise belegt.
    crc = _messreihe(_BASIS, [0.0, 10.0])
    fec = _messreihe(_BASIS, [0.0])
    ergebnis = fehlerzaehler_trend_bewerten(crc, fec)
    assert not ergebnis.genug_daten
