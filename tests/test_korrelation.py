"""Tests der Korrelations-/Verdikt-Logik (Docs/KONZEPT.md §5.5)."""

from fritzboxanalyse.korrelation import (
    _INTERLEAVING_HINWEIS_TEXT,
    HANDLUNGSEMPFEHLUNG_SCHWELLE,
    KORRELATIONSFENSTER_S,
    RECONNECT_BESTAETIGUNG_TOLERANZ_S,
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


def reconnect_mit_uptime(
    poll_versatz_s: float, uptime_nachher_s: float
) -> Ereignis:
    """Erzeugt ein RECONNECT-Ereignis mit ``uptime_nachher_s``-Detail, wie
    es ``_pruefe_reconnect()`` (ereignisse.py) bei einem Uptime-Ruecksprung
    liefert -- fuer Tests der Kausalitaetspruefung (Ticket #99). Der
    zurueckgerechnete Abrisszeitpunkt ist ``poll_versatz_s -
    uptime_nachher_s`` Sekunden nach T0."""
    reconnect = e(EreignisTyp.RECONNECT, poll_versatz_s)
    return Ereignis(
        ts=reconnect.ts,
        typ=reconnect.typ,
        details={"uptime_nachher_s": uptime_nachher_s},
    )


def m(metrik: str, sekunden_versatz: float = 0.0, wert: float = 5.0) -> Messung:
    """Erzeugt eine Messung ``sekunden_versatz`` Sekunden nach T0."""
    from datetime import UTC, datetime, timedelta

    ts = (
        datetime.fromisoformat(T0) + timedelta(seconds=sekunden_versatz)
    ).astimezone(UTC).isoformat()
    return Messung(ts=ts, quelle="system", metrik=metrik, wert=wert)


# -- Ereignisgetriebene Vorfall-Erzeugung (Ticket #98) -----------------------


def test_keine_leitungs_ereignisse_liefert_leeres_gesamtverdikt() -> None:
    ergebnis = korrelieren([])
    assert ergebnis.einzelverdikte == ()
    assert ergebnis.mehrheitsbild is None
    assert ergebnis.handlungsempfehlung is None
    assert ergebnis.marker == ()


def test_nur_marker_ohne_leitungs_ereignis_liefert_leeres_gesamtverdikt() -> None:
    # Ticket #98/KONZEPT.md v2.11: Marker allein erzeugen KEIN Einzelverdikt.
    ergebnis = korrelieren([e(EreignisTyp.STOERUNG_MANUELL)])
    assert ergebnis.einzelverdikte == ()
    assert len(ergebnis.marker) == 1


def test_reconnect_allein_ist_leitung_provider() -> None:
    ergebnis = korrelieren([e(EreignisTyp.RECONNECT)])
    assert len(ergebnis.einzelverdikte) == 1
    v = ergebnis.einzelverdikte[0]
    assert v.ampel is Ampel.ROT
    assert v.bezeichnung == "Leitung/Provider"


def test_resync_allein_ist_leitung_provider() -> None:
    ergebnis = korrelieren([e(EreignisTyp.RESYNC)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_fehlerburst_ohne_resync_ist_grenzwertig() -> None:
    ergebnis = korrelieren([e(EreignisTyp.FEHLERBURST)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung grenzwertig"
    assert ergebnis.einzelverdikte[0].ampel is Ampel.GELB


def test_ping_verlust_wan_ohne_reconnect_ist_provider_netz_verdacht() -> None:
    # Ticket #99: ohne TR-064-bestaetigten Reconnect bleibt es beim
    # vorsichtigeren "(Verdacht)"-Text.
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_WAN)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Provider-Netz (Verdacht)"


def test_ping_verlust_lan_ohne_reconnect_ist_heimnetz_verdacht() -> None:
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_LAN)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_marker_beeinflusst_verdikt_nicht() -> None:
    # Ticket #98: Stoerungs-Marker fliessen NICHT mehr in Ampel/Klartext
    # ein -- ob ein Marker vorhanden ist oder nicht, aendert am Verdikt
    # nichts.
    mit_marker = korrelieren(
        [e(EreignisTyp.STOERUNG_MANUELL), e(EreignisTyp.PING_VERLUST_LAN, 5)]
    )
    ohne_marker = korrelieren([e(EreignisTyp.PING_VERLUST_LAN, 5)])
    assert mit_marker.einzelverdikte == ohne_marker.einzelverdikte
    assert len(mit_marker.marker) == 1
    assert len(ohne_marker.marker) == 0


def test_zwei_ereignisse_ausserhalb_des_fensters_sind_getrennte_vorfaelle() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.RECONNECT, 0),
            e(EreignisTyp.RECONNECT, KORRELATIONSFENSTER_S + 1),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 2


def test_ereignis_genau_am_fensterrand_zaehlt_zum_selben_vorfall() -> None:
    # Prueft die Buendelungsgrenze aus Ticket #98 (unabhaengig von der
    # Kausalitaetspruefung #99): ohne Ping-Verlust im Cluster bleibt ein
    # Reconnect immer hart.
    ergebnis = korrelieren(
        [
            e(EreignisTyp.FEHLERBURST, 0),
            e(EreignisTyp.RECONNECT, KORRELATIONSFENSTER_S),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 1
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_prioritaet_wan_schlaegt_lan_ohne_reconnect() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.PING_VERLUST_LAN, -1),
            e(EreignisTyp.PING_VERLUST_WAN, 1),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 1
    assert ergebnis.einzelverdikte[0].bezeichnung == "Provider-Netz (Verdacht)"


# -- Kausalitaetspruefung Ping-Verlust <-> bestaetigter Reconnect (Ticket #99) -


def test_ping_verlust_mit_unmittelbar_zugehoerigem_reconnect_bleibt_hart() -> None:
    # Akzeptanzkriterium (c): Reconnect bestaetigt den Ping-Verlust ueber
    # die zurueckgerechnete Uptime -> harter Text bleibt.
    reconnect = reconnect_mit_uptime(poll_versatz_s=10, uptime_nachher_s=11)
    # Zurueckgerechneter Abriss: 10 - 11 = -1s nach T0.
    ergebnis = korrelieren(
        [e(EreignisTyp.PING_VERLUST_LAN, -1), reconnect]
    )
    assert len(ergebnis.einzelverdikte) == 1
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_ping_verlust_ohne_reconnect_im_cluster_bleibt_verdacht() -> None:
    # Akzeptanzkriterium (b): kein Reconnect im Fenster -> Verdacht-Text.
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_LAN, -1)])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_ping_verlust_mit_spaeterem_unbestaetigtem_reconnect_bleibt_verdacht() -> None:
    # Akzeptanzkriterium (d): der Feldtest-Fall aus Ticket #94/#99 -- ein
    # frueher Ping-Verlust und ein erst 77s spaeter TR-064-bestaetigter
    # Reconnect liegen zwar im selben 120s-Cluster, sind aber laut
    # zurueckgerechneter Uptime NICHT derselbe Ausfall.
    reconnect = reconnect_mit_uptime(poll_versatz_s=77, uptime_nachher_s=0)
    # Zurueckgerechneter Abriss: 77 - 0 = 77s nach T0, Ping-Verlust bei 0s
    # -> Abstand 77s, weit ausserhalb RECONNECT_BESTAETIGUNG_TOLERANZ_S.
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_LAN, 0), reconnect])
    assert len(ergebnis.einzelverdikte) == 1
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_ping_verlust_wan_spaeterer_unbestaetigter_reconnect_bleibt_verdacht() -> None:
    reconnect = reconnect_mit_uptime(poll_versatz_s=77, uptime_nachher_s=0)
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_WAN, 0), reconnect])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Provider-Netz (Verdacht)"


def test_reconnect_ohne_uptime_bestaetigt_ping_verlust_nicht() -> None:
    # Akzeptanzkriterium (d)/Fallback: Reconnect nur per IP-Wechsel erkannt
    # (kein uptime_nachher_s-Detail, wie ereignisse.py es bei einem reinen
    # ip_wechsel liefert) -> keine Rueckrechnung moeglich, Verdacht-Text.
    reconnect_ohne_uptime = e(EreignisTyp.RECONNECT, 1)
    ergebnis = korrelieren(
        [e(EreignisTyp.PING_VERLUST_LAN, 0), reconnect_ohne_uptime]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_resync_ohne_reconnect_bestaetigt_ping_verlust_nicht() -> None:
    # Fallback: ein RESYNC allein liefert nie eine Uptime (nur RECONNECT
    # transportiert uptime_nachher_s) -> auch bei RESYNC im selben Cluster
    # bleibt ein Ping-Verlust unbestaetigt.
    ergebnis = korrelieren(
        [e(EreignisTyp.PING_VERLUST_LAN, 0), e(EreignisTyp.RESYNC, 1)]
    )
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_bestaetigung_genau_an_der_toleranzgrenze_zaehlt() -> None:
    reconnect = reconnect_mit_uptime(
        poll_versatz_s=RECONNECT_BESTAETIGUNG_TOLERANZ_S, uptime_nachher_s=0
    )
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_LAN, 0), reconnect])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Leitung/Provider"


def test_bestaetigung_knapp_ausserhalb_der_toleranz_bleibt_verdacht() -> None:
    reconnect = reconnect_mit_uptime(
        poll_versatz_s=RECONNECT_BESTAETIGUNG_TOLERANZ_S + 0.1,
        uptime_nachher_s=0,
    )
    ergebnis = korrelieren([e(EreignisTyp.PING_VERLUST_LAN, 0), reconnect])
    assert ergebnis.einzelverdikte[0].bezeichnung == "Heimnetz (Verdacht)"


def test_vorfaelle_werden_zeitlich_gebuendelt_nicht_gesplittet() -> None:
    # Vorgabe Joerg 2026-07-25: ein Ausfall (Reconnect + der dadurch
    # ausgeloeste Ping-Verlust) soll EIN Vorfall sein, nicht zwei.
    ergebnis = korrelieren(
        [
            e(EreignisTyp.PING_VERLUST_LAN, -1),
            e(EreignisTyp.RECONNECT, 0),
            e(EreignisTyp.PING_VERLUST_LAN, 1),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 1


def test_gleitendes_fenster_reiht_laengeren_ausfall_zu_einem_vorfall() -> None:
    # Ein Ereignis darf innerhalb des Fensters zum ZULETZT hinzugefuegten
    # Ereignis des Clusters liegen (gleitendes Fenster) -- nicht nur zum
    # Cluster-Beginn, sonst wuerde ein laenger andauernder Ausfall
    # kuenstlich in mehrere Vorfaelle zerfallen.
    ergebnis = korrelieren(
        [
            e(EreignisTyp.RECONNECT, 0),
            e(EreignisTyp.PING_VERLUST_LAN, KORRELATIONSFENSTER_S - 1),
            e(
                EreignisTyp.PING_VERLUST_WAN,
                2 * (KORRELATIONSFENSTER_S - 1),
            ),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 1


def test_mehrheitsbild_bei_mehreren_vorfaellen() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.RECONNECT, 0),
            e(EreignisTyp.RECONNECT, 1000),
            e(EreignisTyp.PING_VERLUST_LAN, 2000),
        ]
    )
    assert len(ergebnis.einzelverdikte) == 3
    assert ergebnis.mehrheitsbild is Ampel.ROT


def test_handlungsempfehlung_ab_schwelle() -> None:
    ereignisse = [
        e(EreignisTyp.RECONNECT, i * 1000) for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE)
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert "Störungsmeldung" in ergebnis.handlungsempfehlung


def test_keine_handlungsempfehlung_unter_schwelle() -> None:
    ereignisse = [
        e(EreignisTyp.RECONNECT, i * 1000)
        for i in range(HANDLUNGSEMPFEHLUNG_SCHWELLE - 1)
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is None


def test_ausschlaggebendes_ereignis_wird_mitgeliefert() -> None:
    reconnect = e(EreignisTyp.RECONNECT, 0)
    reconnect = Ereignis(
        ts=reconnect.ts,
        typ=reconnect.typ,
        details={"uptime_vorher_s": 86400, "uptime_nachher_s": 5},
    )
    ergebnis = korrelieren([reconnect])
    v = ergebnis.einzelverdikte[0]
    assert v.ausschlaggebend is not None
    assert v.ausschlaggebend.typ is EreignisTyp.RECONNECT
    assert v.ausschlaggebend.details["uptime_vorher_s"] == 86400


def test_ausschlaggebendes_ereignis_ist_naechste_am_vorfallbeginn() -> None:
    frueher = e(EreignisTyp.RECONNECT, 0)
    spaeter = e(EreignisTyp.RECONNECT, 5)
    ergebnis = korrelieren([frueher, spaeter])
    assert len(ergebnis.einzelverdikte) == 1
    ausschlaggebend = ergebnis.einzelverdikte[0].ausschlaggebend
    assert ausschlaggebend is not None
    assert ausschlaggebend.ts == frueher.ts


def test_einzelverdikte_sind_zeitlich_sortiert() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.RECONNECT, 2000),
            e(EreignisTyp.RECONNECT, 0),
            e(EreignisTyp.RECONNECT, 1000),
        ]
    )
    zeiten = [v.vorfall_ts for v in ergebnis.einzelverdikte]
    assert zeiten == sorted(zeiten)


def test_marker_werden_zeitlich_sortiert_zurueckgegeben() -> None:
    ergebnis = korrelieren(
        [
            e(EreignisTyp.STOERUNG_MANUELL, 2000),
            e(EreignisTyp.STOERUNG_VERMUTET, 0),
            e(EreignisTyp.STOERUNG_MANUELL, 1000),
        ]
    )
    zeiten = [ma.ts for ma in ergebnis.marker]
    assert zeiten == sorted(zeiten)
    assert len(ergebnis.marker) == 3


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
        e(EreignisTyp.RECONNECT, 0),
        e(EreignisTyp.SNR_EINBRUCH, 5),
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung


def test_kein_interleaving_hinweis_ohne_snr_einbruch() -> None:
    # Akzeptanzkriterium Ticket #90: kein SNR_EINBRUCH -> kein Hinweis.
    ereignisse = [e(EreignisTyp.RECONNECT, 0)]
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
        ereignisse.append(e(EreignisTyp.RECONNECT, versatz))
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert "Störungsmeldung" in ergebnis.handlungsempfehlung
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung


def test_interleaving_hinweis_allein_ohne_schwellen_empfehlung() -> None:
    # Ein einzelner SNR_EINBRUCH ohne genug Vorfaelle fuer die
    # haeufigkeitsbasierte Empfehlung soll den Hinweis trotzdem allein
    # liefern koennen.
    ereignisse = [
        e(EreignisTyp.RECONNECT, 0),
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
        e(EreignisTyp.RECONNECT, 0),
        e(EreignisTyp.SNR_EINBRUCH, KORRELATIONSFENSTER_S + 500),
    ]
    ergebnis = korrelieren(ereignisse)
    assert ergebnis.handlungsempfehlung is not None
    assert _INTERLEAVING_HINWEIS_TEXT in ergebnis.handlungsempfehlung
