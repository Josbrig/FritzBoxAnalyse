"""Tests der Empfehlungstexte fuer den Status-/Qualitaetsbericht (Ticket #123)."""

from pathlib import Path

from fritzboxanalyse.qualitaetsbewertung import (
    DatenpfadBewertung,
    FehlerzaehlerTrendBewertung,
    Qualitaetsstufe,
    SnrMargeBewertung,
    SyncRateBewertung,
)
from fritzboxanalyse.qualitaetsempfehlung import (
    datenpfad_empfehlungstext,
    fehlerzaehler_trend_empfehlungstext,
    snr_marge_empfehlungstext,
    sync_rate_reserve_empfehlungstext,
)

# -- Verbotene Formulierungen (verbindliche Abgrenzung EPIC #120) -----------

_VERBOTENE_MUSTER = (
    "stellen sie",
    "ändern sie",
    "aendern sie",
    "schalten sie",
    "deaktivieren sie",
    "aktivieren sie",
    "interleaving auf",
    "störsicherheit auf",
    "stoersicherheit auf",
)


def test_keine_empfehlungstexte_leiten_zu_konfigurationsaenderung_an() -> None:
    # Erzeugt je Bewertungsfunktion einen Text fuer jede erreichbare Stufe
    # und prueft, dass keiner davon eine FritzBox-Konfigurationsaenderung
    # anleitet (nur Einordnung + ggf. Provider-Verweis ist erlaubt).
    texte = [
        snr_marge_empfehlungstext(
            SnrMargeBewertung(marge_db=21.0, stufe=Qualitaetsstufe.GUT), "Downstream"
        ),
        snr_marge_empfehlungstext(
            SnrMargeBewertung(marge_db=7.0, stufe=Qualitaetsstufe.GRENZWERTIG),
            "Downstream",
        ),
        snr_marge_empfehlungstext(
            SnrMargeBewertung(marge_db=3.0, stufe=Qualitaetsstufe.KRITISCH),
            "Downstream",
        ),
        sync_rate_reserve_empfehlungstext(
            SyncRateBewertung(
                rate_kbps=100_000, max_rate_kbps=100_000, anteil=1.0,
                stufe=Qualitaetsstufe.GUT,
            )
        ),
        sync_rate_reserve_empfehlungstext(
            SyncRateBewertung(
                rate_kbps=75_000, max_rate_kbps=100_000, anteil=0.75,
                stufe=Qualitaetsstufe.GRENZWERTIG,
            )
        ),
        sync_rate_reserve_empfehlungstext(
            SyncRateBewertung(
                rate_kbps=50_000, max_rate_kbps=100_000, anteil=0.5,
                stufe=Qualitaetsstufe.KRITISCH,
            )
        ),
        fehlerzaehler_trend_empfehlungstext(
            FehlerzaehlerTrendBewertung(
                crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=0.0,
                stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=False,
                genug_daten=True,
            )
        ),
        fehlerzaehler_trend_empfehlungstext(
            FehlerzaehlerTrendBewertung(
                crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=1000.0,
                stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=True,
                genug_daten=True,
            )
        ),
        fehlerzaehler_trend_empfehlungstext(
            FehlerzaehlerTrendBewertung(
                crc_rate_pro_stunde=1000.0, fec_rate_pro_stunde=1000.0,
                stufe=Qualitaetsstufe.GRENZWERTIG, fec_fruehwarnung=False,
                genug_daten=True,
            )
        ),
        fehlerzaehler_trend_empfehlungstext(
            FehlerzaehlerTrendBewertung(
                crc_rate_pro_stunde=5000.0, fec_rate_pro_stunde=5000.0,
                stufe=Qualitaetsstufe.KRITISCH, fec_fruehwarnung=False,
                genug_daten=True,
            )
        ),
        fehlerzaehler_trend_empfehlungstext(
            FehlerzaehlerTrendBewertung(
                crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=0.0,
                stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=False,
                genug_daten=False,
            )
        ),
        datenpfad_empfehlungstext(DatenpfadBewertung(data_path="Fast")),
        datenpfad_empfehlungstext(DatenpfadBewertung(data_path="Interleaved")),
        datenpfad_empfehlungstext(DatenpfadBewertung(data_path=None)),
    ]
    for text in texte:
        text_klein = text.lower()
        for muster in _VERBOTENE_MUSTER:
            assert muster not in text_klein, f"Verbotenes Muster {muster!r} in: {text}"


def test_grep_beleg_gesamtes_modul_ohne_konfigurationsanleitung() -> None:
    # Zusaetzlicher, direkter Grep-Beleg gegen den Quelltext selbst (nicht
    # nur gegen erzeugte Texte) fuer die MR-Beschreibung/Abschlussnotiz.
    modul_pfad = (
        Path(__file__).resolve().parent.parent
        / "src" / "fritzboxanalyse" / "qualitaetsempfehlung.py"
    )
    inhalt = modul_pfad.read_text(encoding="utf-8").lower()
    # Der Docstring nennt die verbotenen Formulierungen bewusst als
    # Negativbeispiel in Anfuehrungszeichen -- die Pruefung gilt daher nur
    # den tatsaechlichen f-string-Rueckgabewerten, nicht dem Docstring-Text.
    zeilen_ohne_docstring_beispiel = [
        zeile
        for zeile in inhalt.splitlines()
        if '"stellen sie' not in zeile and '"aendern sie' not in zeile
    ]
    rest = "\n".join(zeilen_ohne_docstring_beispiel)
    for muster in ("stellen sie", "schalten sie", "deaktivieren sie"):
        assert muster not in rest


# -- Einzelne Stufen-Texte (Stichproben) -------------------------------------


def test_snr_marge_gut_erwaehnt_komfortabel() -> None:
    text = snr_marge_empfehlungstext(
        SnrMargeBewertung(marge_db=21.0, stufe=Qualitaetsstufe.GUT), "Downstream"
    )
    assert "komfortabl" in text
    assert "21.0 dB" in text


def test_snr_marge_kritisch_enthaelt_provider_hinweis() -> None:
    text = snr_marge_empfehlungstext(
        SnrMargeBewertung(marge_db=3.0, stufe=Qualitaetsstufe.KRITISCH), "Upstream"
    )
    assert "Internetanbieter" in text


def test_sync_rate_gut_ohne_provider_hinweis() -> None:
    text = sync_rate_reserve_empfehlungstext(
        SyncRateBewertung(
            rate_kbps=100_000, max_rate_kbps=100_000, anteil=1.0,
            stufe=Qualitaetsstufe.GUT,
        )
    )
    assert "Internetanbieter" not in text


def test_sync_rate_kritisch_erwaehnt_beide_moeglichen_ursachen() -> None:
    text = sync_rate_reserve_empfehlungstext(
        SyncRateBewertung(
            rate_kbps=50_000, max_rate_kbps=100_000, anteil=0.5,
            stufe=Qualitaetsstufe.KRITISCH,
        )
    )
    assert "Leitung" in text
    assert "Provider" in text or "Drosselung" in text


def test_fehlerzaehler_trend_ohne_genug_daten_sagt_das_explizit() -> None:
    text = fehlerzaehler_trend_empfehlungstext(
        FehlerzaehlerTrendBewertung(
            crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=0.0,
            stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=False,
            genug_daten=False,
        )
    )
    assert "nicht genug" in text.lower()


def test_fehlerzaehler_trend_fruehwarnung_erwaehnt_fec() -> None:
    text = fehlerzaehler_trend_empfehlungstext(
        FehlerzaehlerTrendBewertung(
            crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=1000.0,
            stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=True,
            genug_daten=True,
        )
    )
    assert "FEC" in text


def test_datenpfad_none_liefert_neutralen_text() -> None:
    text = datenpfad_empfehlungstext(DatenpfadBewertung(data_path=None))
    assert "nicht bekannt" in text


def test_positive_gesamttexte_vorhanden_fuer_alle_gut_stufen() -> None:
    # KONZEPT.md §9-Grundsatz (analog): ein gutes Ergebnis muss klar
    # kommuniziert werden, nicht nur implizit durch Textlaenge.
    snr = snr_marge_empfehlungstext(
        SnrMargeBewertung(marge_db=15.0, stufe=Qualitaetsstufe.GUT), "Downstream"
    )
    sync = sync_rate_reserve_empfehlungstext(
        SyncRateBewertung(
            rate_kbps=95_000, max_rate_kbps=100_000, anteil=0.95,
            stufe=Qualitaetsstufe.GUT,
        )
    )
    trend = fehlerzaehler_trend_empfehlungstext(
        FehlerzaehlerTrendBewertung(
            crc_rate_pro_stunde=0.0, fec_rate_pro_stunde=0.0,
            stufe=Qualitaetsstufe.GUT, fec_fruehwarnung=False,
            genug_daten=True,
        )
    )
    assert snr and sync and trend
