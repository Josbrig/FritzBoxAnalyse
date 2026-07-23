"""Tests der Korrelations-/Verdikt-Logik (Docs/KONZEPT.md §5.5)."""

from fritzboxanalyse.korrelation import (
    _INTERLEAVING_HINWEIS_TEXT,
    HANDLUNGSEMPFEHLUNG_SCHWELLE,
    KORRELATIONSFENSTER_S,
    TREIBER_AUSSETZER_FENSTER_S,
    Ampel,
    korrelieren,
    treiber_aussetzer_korrelieren,
)
from fritzboxanalyse.speicher import Ereignis, EreignisTyp, Messung

T0 = "2026-07-19T20:00:00+00:00"


def e(typ: EreignisTyp, sekunden_versatz: float = 0.0) -> Ereignis:
    """Erzeugt ein Ereignis ``sekunden_versatz`` Sekunden nach T0."""
    from datetime import UTC, datetime, timedelta

    ts = (
        datetime.fromisoformat(T0) + timedelta(seconds=sekunden_versatz)
    ).astimezone(UTC).isoformat()
    return Ereignis(ts=ts, typ=typ, details={})


def m(metrik: str, sekunden_versatz: float = 0.0, wert: float = 5.0) -> Messung:
    """Erzeugt eine Messung ``sekunden_versatz`` Sekunden nach T0."""
    from datetime import UTC, datetime, timedelta

    ts = (
        datetime.fromisoformat(T0) + timedelta(seconds=sekunden_versatz)
    ).astimezone(UTC).isoformat()
    return Messung(ts=ts, quelle="system", metrik=metrik, wert=wert)


def test_kein_delta_ereignis_liefert_leeres_gesamtverdikt() -> None:
    ergebnis = korrelieren([e(EreignisTyp.RECONNECT)])
    assert ergebnis.einzelverdikte == ()
    assert ergebnis.mehrheitsbild is None
    assert ergebnis.handlungsempfehlung is None


def test_reconnect_im_fenster_ist_leitung_provider() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_MANUELL), e(EreignisTyp.RECONNECT, 10)]
    )
    assert len(ergebnis.einzelverdikte) == 1
    v = ergebnis.einzelverdikte[0]
    assert v.ampel is Ampel.ROT
    assert v.bezeichnung == "Leitung/Provider"


def test_resync_im_fenster_ist_leitung_provider() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_VERMUTET), e(EreignisTyp.RESYNC, -30)]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_fehlerburst_ohne_resync_ist_grenzwertig() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_MANUELL), e(EreignisTyp.FEHLERBURST, 5)]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung grenzwertig"
    assert ergebnis.einzelverdikte[0].ampel is Ampel.GELB


def test_ping_verlust_wan_ist_provider_netz() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_MANUELL), e(EreignisTyp.PING_VERLUST_WAN, -5)]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Provider-Netz"


def test_ping_verlust_lan_ist_heimnetz() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_MANUELL), e(EreignisTyp.PING_VERLUST_LAN, 0)]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz"


def test_nichts_im_fenster_ist_leitung_stabil() -> None:
    ergebnis = korrelieren([e(EreignisTyp.STOERUNG_MANUELL)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung war stabil"
    assert ergebnis.einzelverdikte[0].ampel is Ampel.GRUEN


def test_ereignis_ausserhalb_des_fensters_zaehlt_nicht() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL),
            e(EreignisTyp.RECONNECT, KORRELATIONSFENSTER_S + 1),
        ]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung war stabil"


def test_ereignis_genau_am_fensterrand_zaehlt() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL),
            e(EreignisTyp.RECONNECT, KORRELATIONSFENSTER_S),
        ]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_prioritaet_reconnect_schlaegt_pingverlust() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL),
            e(EreignisTyp.PING_VERLUST_LAN, -1),
            e(EreignisTyp.RECONNECT, 1),
        ]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_prioritaet_wan_schlaegt_lan() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL),
            e(EreignisTyp.PING_VERLUST_LAN, -1),
            e(EreignisTyp.PING_VERLUST_WAN, 1),
        ]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Provider-Netz"


def test_mehrheitsbild_bei_mehreren_delta_ereignissen() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL, 0),
            e(EreignisTyp.RECONNECT, 1),
            e(EreignisTyp.STOERUNG_MANUELL, 1000),
            e(EreignisTyp.RECONNECT, 1001),
            e(EreignisTyp.STOERUNG_MANUELL, 2000),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 3
    assert ergebnis.mehrheitsbild is Ampel.ROT


def test_handlungsempfehlung_ab_schwelle() -> None:
    ereignisse = []
    for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE):
        versatz = i * 1000
        ereignisse.append(e(EreignisTyp.STOERUNG_MANUELL, versatz))
        ereignisse.append(e(EreignisTyp.RECONNECT, versatz + 1))
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert "Störungsmeldung" in ergebnis.handlungsempfehlung


def test_keine_handlungsempfehlung_unter_schwelle() -> None:
    ereignisse = []
    for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE - 1):
        versatz = i * 1000
        ereignisse.append(e(EreignisTyp.STOERUNG_MANUELL, versatz))
        ereignisse.append(e(EreignisTyp.RECONNECT, versatz + 1))
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is None


def test_handlungsempfehlung_bei_stabiler_leitung_ist_nat_hinweis() -> None:
    ereignisse = [
        e(EreignisTyp.STOERUNG_MANUELL, i * 1000)
        for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE)
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert "NAT" in ergebnis.handlungsempfehlung


def test_stoerung_vermutet_wird_wie_stoerung_manuell_behandelt() -> None:
    ergebnis = korrelieren(
        [e(EreignisTyp.STOERUNG_VERMUTET), e(EreignisTyp.RECONNECT, 1)]
    )
    assert len(ergebnis.einzelverdikte) == 1
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_ausschlaggebendes_ereignis_wird_mitgeliefert() -> None:
    reconnect = e(EreignisTyp.RECONNECT, 10)
    reconnect = Ereignis(
        ts=reconnect.ts,
        typ=reconnect.typ,
        details={"uptime_vorher_s": 86400, "uptime_nachher_s": 5},
    )
    ergebnis = korrelieren([e(EreignisTyp.STOERUNG_MANUELL), reconnect])
    v = ergebnis.einzelverdikte[0]
    assert v.ausschlaggebend is not None
    assert v.ausschlaggebend.typ is EreignisTyp.RECONNECT
    assert v.ausschlaggebend.details["uptime_vorher_s"] == 86400


def test_leitung_stabil_hat_kein_ausschlaggebendes_ereignis() -> None:
    ergebnis = korrelieren([e(EreignisTyp.STOERUNG_MANUELL)])
    assert ergebnis.einzelverdikte[0].ausschlaggebend is None


def test_ausschlaggebendes_ereignis_ist_das_zeitlich_naechste() -> None:
    fern = e(EreignisTyp.RECONNECT, -100)
    nah = e(EreignisTyp.RECONNECT, 5)
    ergebnis = korrelieren([e(EreignisTyp.STOERUNG_MANUELL), fern, nah])
    assert ergebnis.einzelverdikte[0].ausschlaggebend is not None
    assert ergebnis.einzelverdikte[0].ausschlaggebend.ts == nah.ts


def test_einzelverdikte_sind_zeitlich_sortiert() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL, 2000),
            e(EreignisTyp.STOERUNG_MANUELL, 0),
            e(EreignisTyp.STOERUNG_MANUELL, 1000),
        ]
    )
    zeiten = [v.vorfall_ts for v in ergebnis.einzelverdikte]
    assert zeiten == sorted(zeiten)


# -- Treiber-/Firmware-Aussetzer-Korrelation (Ticket #88) --------------------


def test_treiber_aussetzer_findet_nahes_paar() -> None:
    # Akzeptanzkriterium Ticket #88: ein WINDOWS_NETZWERK_EVENT und ein
    # zeitlich nahes NIC-Discard-Ereignis -> ein Treffer.
    ereignisse = [e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0)]
    messungen = [m("nic_rx_discards_delta", 10.0)]
    funde = treiber_aussetzer_korrelieren(ereignisse, messungen)
    assert len(funde) == 1
    assert funde[0]["nic_discard_metrik"] == "nic_rx_discards_delta"
    assert funde[0]["abstand_s"] == 10.0


def test_treiber_aussetzer_ignoriert_weit_entfernte_ereignisse() -> None:
    # Akzeptanzkriterium Ticket #88: zeitlich weit auseinanderliegende
    # Ereignisse -> kein Treffer.
    ereignisse = [e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0)]
    messungen = [m("nic_rx_discards_delta", TREIBER_AUSSETZER_FENSTER_S + 60.0)]
    assert treiber_aussetzer_korrelieren(ereignisse, messungen) == []


def test_treiber_aussetzer_genau_am_fensterrand_zaehlt() -> None:
    ereignisse = [e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0)]
    messungen = [m("nic_tx_discards_delta", TREIBER_AUSSETZER_FENSTER_S)]
    funde = treiber_aussetzer_korrelieren(ereignisse, messungen)
    assert len(funde) == 1


def test_treiber_aussetzer_knapp_ausserhalb_fenster_kein_treffer() -> None:
    ereignisse = [e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0)]
    messungen = [m("nic_tx_discards_delta", TREIBER_AUSSETZER_FENSTER_S + 0.1)]
    assert treiber_aussetzer_korrelieren(ereignisse, messungen) == []


def test_treiber_aussetzer_ignoriert_andere_ereignistypen() -> None:
    ereignisse = [e(EreignisTyp.RECONNECT, 0.0)]
    messungen = [m("nic_rx_discards_delta", 1.0)]
    assert treiber_aussetzer_korrelieren(ereignisse, messungen) == []


def test_treiber_aussetzer_ignoriert_andere_metriken() -> None:
    ereignisse = [e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0)]
    messungen = [m("wlan_signal_pct", 1.0)]
    assert treiber_aussetzer_korrelieren(ereignisse, messungen) == []


def test_treiber_aussetzer_leere_eingaben_liefert_leer() -> None:
    assert treiber_aussetzer_korrelieren([], []) == []


def test_treiber_aussetzer_mehrere_windows_events_mehrere_nic_spitzen() -> None:
    ereignisse = [
        e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 0.0),
        e(EreignisTyp.WINDOWS_NETZWERK_EVENT, 1000.0),
    ]
    messungen = [
        m("nic_rx_discards_delta", 5.0),
        m("nic_tx_discards_delta", 1005.0),
        m("nic_rx_discards_delta", 5000.0),  # zu weit von beiden Events entfernt
    ]
    funde = treiber_aussetzer_korrelieren(ereignisse, messungen)
    assert len(funde) == 2


# -- Interleaving-Hinweis bei SNR-Einbruch (Ticket #90) -----------------------


def test_interleaving_hinweis_bei_snr_einbruch() -> None:
    # Akzeptanzkriterium Ticket #90: SNR_EINBRUCH-Ereignis unter den
    # zugrundeliegenden Daten -> Interleaving-Hinweis in der Empfehlung.
    ereignisse = [
        e(EreignisTyp.STOERUNG_MANUELL, 0),
        e(EreignisTyp.SNR_EINBRUCH, 5),
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung


def test_kein_interleaving_hinweis_ohne_snr_einbruch() -> None:
    # Akzeptanzkriterium Ticket #90: kein SNR_EINBRUCH -> kein Hinweis.
    ereignisse = [e(EreignisTyp.STOERUNG_MANUELL, 0)]
    ergebnis = korrelieren(ereignisse)
    if ergebnis.handlungsempfehlung is not None:
        assert _INTERLEAVING_HINWEIS_TEXT not in ergebnis.handlungsempfehlung


def test_interleaving_hinweis_ergaenzt_bestehende_empfehlung() -> None:
    # Additiv: eine bereits bestehende (haeufigkeitsbasierte) Empfehlung
    # bleibt erhalten, der Interleaving-Hinweis wird ergaenzt, nicht
    # ersetzt.
    ereignisse = [e(EreignisTyp.SNR_EINBRUCH, -5)]
    for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE):
        versatz = i * 1000
        ereignisse.append(e(EreignisTyp.STOERUNG_MANUELL, versatz))
        ereignisse.append(e(EreignisTyp.RECONNECT, versatz + 1))
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert "Störungsmeldung" in ergebnis.handlungsempfehlung
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung


def test_interleaving_hinweis_allein_ohne_schwellen_empfehlung() -> None:
    # Ein einzelner SNR_EINBRUCH ohne genug Vorfaelle fuer die
    # haeufigkeitsbasierte Empfehlung soll den Hinweis trotzdem allein
    # liefern koennen.
    ereignisse = [
        e(EreignisTyp.STOERUNG_MANUELL, 0),
        e(EreignisTyp.SNR_EINBRUCH, 1),
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung == _INTERLEAVING_HINWEIS_TEXT


def test_snr_einbruch_ausserhalb_jedes_fensters_zaehlt_trotzdem() -> None:
    # Ticket #90: leitungs_ereignisse wird VOLLSTAENDIG geprueft, nicht
    # nur die je Einzelverdikt "ausschlaggebenden" Ereignisse -- ein
    # SNR_EINBRUCH weit ausserhalb jedes Korrelationsfensters zaehlt
    # trotzdem, da er als eigenstaendiger Nachweis (nicht als
    # Vorfall-Erklaerung) gilt.
    ereignisse = [
        e(EreignisTyp.STOERUNG_MANUELL, 0),
        e(EreignisTyp.SNR_EINBRUCH, KORRELATIONSFENSTER_S + 500),
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung
