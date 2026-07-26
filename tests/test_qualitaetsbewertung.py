"""Tests der ereignisunabhaengigen Grundqualitaets-Bewertung (Ticket #121)."""

from fritzboxanalyse.qualitaetsbewertung import (
    SNR_MARGE_GRENZWERTIG_DB,
    SNR_MARGE_KOMFORTABEL_DB,
    SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL,
    SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL,
    Qualitaetsstufe,
    datenpfad_bewerten,
    snr_marge_bewerten,
    sync_rate_reserve_bewerten,
)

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
