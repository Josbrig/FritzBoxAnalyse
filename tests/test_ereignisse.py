"""Tests der Ableitungslogik (Docs/KONZEPT.md §5.1/§5.2/§5.4)."""

from fritzboxanalyse.ereignisse import (
    CRC_BURST_SCHWELLE,
    PING_VERLUST_SCHWELLE,
    AbgeleitetesEreignis,
    FritzboxEreignisPruefer,
    PingEreignisPruefer,
    ist_stoerungsverdacht,
)
from fritzboxanalyse.fritzbox import (
    DslFehlerzaehler,
    DslZustand,
    FritzboxMesswerte,
    WanZustand,
)
from fritzboxanalyse.speicher import EreignisTyp


def messwerte(
    uptime: int | None = 1000,
    ip: str | None = "203.0.113.1",
    dsl_up: bool | None = True,
    rate_down: int | None = 100000,
    rate_up: int | None = 40000,
    crc: int | None = 100,
    link: bool | None = True,
    snr_marge_down_db: float | None = None,
    snr_marge_up_db: float | None = None,
    geraete_uptime: int | None = None,
    wlan_kanal: int | None = None,
    wlan_kanal_5ghz: int | None = None,
) -> FritzboxMesswerte:
    return FritzboxMesswerte(
        wan=WanZustand(verbunden=True, uptime_s=uptime, externe_ip=ip),
        dsl=DslZustand(
            status_up=dsl_up,
            rate_down_kbps=rate_down,
            rate_up_kbps=rate_up,
            snr_marge_down_zehntel_db=(
                None if snr_marge_down_db is None else round(snr_marge_down_db * 10)
            ),
            snr_marge_up_zehntel_db=(
                None if snr_marge_up_db is None else round(snr_marge_up_db * 10)
            ),
        ),
        fehler=DslFehlerzaehler(crc=crc, fec=None),
        link_up=link,
        geraete_uptime_s=geraete_uptime,
        wlan_kanal=wlan_kanal,
        wlan_kanal_5ghz=wlan_kanal_5ghz,
    )


def typen(ereignisse: list[AbgeleitetesEreignis]) -> list[EreignisTyp]:
    return [e.typ for e in ereignisse]


# -- FritzboxEreignisPruefer -------------------------------------------------


def test_erster_poll_erzeugt_nichts() -> None:
    pruefer = FritzboxEreignisPruefer()
    assert pruefer.pruefe(messwerte()) == []


def test_uptime_ruecksprung_ist_reconnect() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(uptime=86400))
    ereignisse = pruefer.pruefe(messwerte(uptime=5))
    assert typen(ereignisse) == [EreignisTyp.RECONNECT]
    assert ereignisse[0].details["grund"] == "uptime_ruecksprung"


def test_ip_wechsel_bestaetigt_reconnect() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(uptime=86400, ip="203.0.113.1"))
    ereignisse = pruefer.pruefe(messwerte(uptime=5, ip="203.0.113.99"))
    assert typen(ereignisse) == [EreignisTyp.RECONNECT]
    assert ereignisse[0].details["ip_wechsel"] == "bestaetigt"


def test_ip_wechsel_allein_ist_reconnect() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(ip="203.0.113.1", uptime=1000))
    ereignisse = pruefer.pruefe(messwerte(ip="203.0.113.99", uptime=1010))
    assert typen(ereignisse) == [EreignisTyp.RECONNECT]
    assert ereignisse[0].details["grund"] == "ip_wechsel"


def test_normale_uptime_steigerung_ohne_ereignis() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(uptime=1000))
    assert pruefer.pruefe(messwerte(uptime=1010)) == []


def test_dsl_status_down_ist_resync_nur_als_kante() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(dsl_up=True))
    erst = pruefer.pruefe(messwerte(dsl_up=False))
    zweit = pruefer.pruefe(messwerte(dsl_up=False))
    assert typen(erst) == [EreignisTyp.RESYNC]
    assert erst[0].details["grund"] == "dsl_status_down"
    assert zweit == []


def test_ratenaenderung_ist_resync() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(rate_down=100000))
    ereignisse = pruefer.pruefe(messwerte(rate_down=95000))
    assert typen(ereignisse) == [EreignisTyp.RESYNC]
    assert ereignisse[0].details["grund"] == "ratenaenderung"


def test_link_down_wird_als_resync_abgebildet() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(link=True))
    ereignisse = pruefer.pruefe(messwerte(link=False))
    assert typen(ereignisse) == [EreignisTyp.RESYNC]
    assert ereignisse[0].details["grund"] == "link_down"


def test_crc_burst_ueber_schwelle() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(crc=100))
    ereignisse = pruefer.pruefe(messwerte(crc=100 + CRC_BURST_SCHWELLE + 1))
    assert typen(ereignisse) == [EreignisTyp.FEHLERBURST]
    assert ereignisse[0].details["crc_delta"] == CRC_BURST_SCHWELLE + 1


def test_crc_anstieg_unter_schwelle_ohne_ereignis() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(crc=100))
    assert pruefer.pruefe(messwerte(crc=100 + CRC_BURST_SCHWELLE)) == []


def test_crc_ruecksprung_auf_null_ist_resync_indiz() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(crc=5000))
    ereignisse = pruefer.pruefe(messwerte(crc=2))
    assert typen(ereignisse) == [EreignisTyp.RESYNC]
    assert ereignisse[0].details["grund"] == "zaehler_ruecksprung"


def test_kabel_modus_ohne_dsl_werte_bleibt_still() -> None:
    pruefer = FritzboxEreignisPruefer()
    kabel = messwerte(dsl_up=None, rate_down=None, rate_up=None, crc=None)
    pruefer.pruefe(kabel)
    assert pruefer.pruefe(kabel) == []


# -- SNR-Einbruch (Ticket #69) ------------------------------------------------


def test_snr_marge_einbruch_ist_kante() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(snr_marge_down_db=8.0))
    ereignisse = pruefer.pruefe(messwerte(snr_marge_down_db=4.0))
    assert typen(ereignisse) == [EreignisTyp.SNR_EINBRUCH]
    assert ereignisse[0].details["seite"] == "down"
    assert ereignisse[0].details["marge_db"] == 4.0


def test_snr_marge_einbruch_feuert_nicht_dauerhaft() -> None:
    # Kantenerkennung: bleibt die Marge unterhalb der Schwelle, darf das
    # Ereignis nicht bei jedem Poll erneut entstehen (Analog zum bestehenden
    # Muster bei dsl_status_down/CRC-Burst).
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(snr_marge_down_db=8.0))
    erst = pruefer.pruefe(messwerte(snr_marge_down_db=4.0))
    zweit = pruefer.pruefe(messwerte(snr_marge_down_db=3.5))
    assert typen(erst) == [EreignisTyp.SNR_EINBRUCH]
    assert zweit == []


def test_snr_marge_erholung_dann_erneuter_einbruch_feuert_wieder() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(snr_marge_down_db=8.0))
    pruefer.pruefe(messwerte(snr_marge_down_db=4.0))
    pruefer.pruefe(messwerte(snr_marge_down_db=7.0))  # Erholung ueber Schwelle
    ereignisse = pruefer.pruefe(messwerte(snr_marge_down_db=5.0))
    assert typen(ereignisse) == [EreignisTyp.SNR_EINBRUCH]


def test_snr_marge_up_einbruch_getrennt_von_down() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(snr_marge_down_db=8.0, snr_marge_up_db=8.0))
    ereignisse = pruefer.pruefe(messwerte(snr_marge_down_db=8.0, snr_marge_up_db=3.0))
    assert typen(ereignisse) == [EreignisTyp.SNR_EINBRUCH]
    assert ereignisse[0].details["seite"] == "up"


def test_snr_marge_ohne_werte_bleibt_still() -> None:
    # Kabel-Box/kein DSL-Service: snr_marge_*_db ist None -- kein Ereignis,
    # kein Crash.
    pruefer = FritzboxEreignisPruefer()
    ohne_snr = messwerte()  # snr_marge_down_db=None per Standard
    pruefer.pruefe(ohne_snr)
    assert pruefer.pruefe(ohne_snr) == []


def test_snr_marge_bleibt_stabil_ueber_schwelle_ohne_ereignis() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(snr_marge_down_db=12.0))
    assert pruefer.pruefe(messwerte(snr_marge_down_db=11.5)) == []


# -- Geraete-Neustart (Ticket #74) --------------------------------------------


def test_geraete_uptime_ruecksprung_ist_geraet_neustart() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(uptime=200000, geraete_uptime=100000))
    ereignisse = pruefer.pruefe(messwerte(uptime=5, geraete_uptime=30))
    # Beide Ruecksprungarten treten hier gleichzeitig auf (realistischer
    # Stromausfall-Fall) -- RECONNECT (WAN) UND GERAET_NEUSTART (Geraet)
    # muessen beide erscheinen, nicht nur einer.
    assert EreignisTyp.RECONNECT in typen(ereignisse)
    assert EreignisTyp.GERAET_NEUSTART in typen(ereignisse)


def test_reiner_wan_reconnect_ohne_geraete_uptime_ruecksprung_ist_kein_neustart() -> (
    None
):
    # Regressionstest (Akzeptanzkriterium Ticket #74): ein reiner PPP-
    # Reconnect laesst die Geraete-Uptime unveraendert normal weiterlaufen
    # -- die bestehende Unterscheidung RECONNECT vs. GERAET_NEUSTART darf
    # dadurch nicht verwaessert werden.
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(uptime=200000, geraete_uptime=500000))
    ereignisse = pruefer.pruefe(messwerte(uptime=5, geraete_uptime=500010))
    assert typen(ereignisse) == [EreignisTyp.RECONNECT]
    assert EreignisTyp.GERAET_NEUSTART not in typen(ereignisse)


def test_geraete_uptime_ohne_werte_bleibt_still() -> None:
    pruefer = FritzboxEreignisPruefer()
    ohne_uptime = messwerte(uptime=None, geraete_uptime=None)
    pruefer.pruefe(ohne_uptime)
    assert pruefer.pruefe(ohne_uptime) == []


def test_geraete_uptime_normaler_anstieg_ohne_ereignis() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(geraete_uptime=1000))
    ereignisse = pruefer.pruefe(messwerte(geraete_uptime=1010))
    assert EreignisTyp.GERAET_NEUSTART not in typen(ereignisse)


# -- WLAN-Kanalwechsel (Ticket #85) -------------------------------------------


def test_wlan_kanalwechsel_2ghz_wird_erkannt() -> None:
    # Akzeptanzkriterium Ticket #85: Kanal 36 -> 100 (hier: 2,4-GHz-Band,
    # das Akzeptanzkriterium selbst nennt keine bandtypischen Kanalwerte).
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(wlan_kanal=36))
    ereignisse = pruefer.pruefe(messwerte(wlan_kanal=100))
    assert typen(ereignisse) == [EreignisTyp.WLAN_KANALWECHSEL]
    assert ereignisse[0].details == {
        "band": "2.4GHz",
        "kanal_vorher": 36,
        "kanal_nachher": 100,
    }


def test_wlan_kanalwechsel_5ghz_dfs_wird_erkannt() -> None:
    # Der eigentliche DFS-Fall (Ticket-Titel "DFS-Zwangstrennung"): DFS-
    # Radarerkennung betrifft ausschliesslich das 5-GHz-Band (real an einer
    # 7590 verifiziert: Kanaele 36-140).
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(wlan_kanal_5ghz=44))
    ereignisse = pruefer.pruefe(messwerte(wlan_kanal_5ghz=100))
    assert typen(ereignisse) == [EreignisTyp.WLAN_KANALWECHSEL]
    assert ereignisse[0].details == {
        "band": "5GHz",
        "kanal_vorher": 44,
        "kanal_nachher": 100,
    }


def test_wlan_kanalwechsel_beide_baender_gleichzeitig() -> None:
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(wlan_kanal=1, wlan_kanal_5ghz=36))
    ereignisse = pruefer.pruefe(messwerte(wlan_kanal=6, wlan_kanal_5ghz=100))
    assert typen(ereignisse) == [
        EreignisTyp.WLAN_KANALWECHSEL,
        EreignisTyp.WLAN_KANALWECHSEL,
    ]
    baender = {e.details["band"] for e in ereignisse}
    assert baender == {"2.4GHz", "5GHz"}


def test_wlan_kanal_gleichbleibend_ohne_ereignis() -> None:
    # Akzeptanzkriterium Ticket #85: gleichbleibender Kanal -> kein Ereignis.
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(wlan_kanal=6, wlan_kanal_5ghz=44))
    ereignisse = pruefer.pruefe(messwerte(wlan_kanal=6, wlan_kanal_5ghz=44))
    assert EreignisTyp.WLAN_KANALWECHSEL not in typen(ereignisse)


def test_wlan_kanal_ruecksprung_wird_ebenfalls_erkannt() -> None:
    # Bewusst jeder Wechsel, nicht nur ein Anstieg (siehe Docstring von
    # _pruefe_wlan_kanalwechsel).
    pruefer = FritzboxEreignisPruefer()
    pruefer.pruefe(messwerte(wlan_kanal_5ghz=100))
    ereignisse = pruefer.pruefe(messwerte(wlan_kanal_5ghz=36))
    assert typen(ereignisse) == [EreignisTyp.WLAN_KANALWECHSEL]
    assert ereignisse[0].details["kanal_vorher"] == 100
    assert ereignisse[0].details["kanal_nachher"] == 36


def test_wlan_kanal_ohne_werte_bleibt_still() -> None:
    pruefer = FritzboxEreignisPruefer()
    ohne_kanal = messwerte(wlan_kanal=None, wlan_kanal_5ghz=None)
    pruefer.pruefe(ohne_kanal)
    assert pruefer.pruefe(ohne_kanal) == []


# -- PingEreignisPruefer -----------------------------------------------------

LAN = "192.168.178.1"
WAN = "1.1.1.1"


def test_ping_verlust_fenster_lan_und_wan() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    ereignisse: list[AbgeleitetesEreignis] = []
    for i in range(PING_VERLUST_SCHWELLE):
        ereignisse += pruefer.pruefe(LAN, float(i), None)
        ereignisse += pruefer.pruefe(WAN, float(i), None)
    assert typen(ereignisse) == [
        EreignisTyp.PING_VERLUST_LAN,
        EreignisTyp.PING_VERLUST_WAN,
    ]


def test_ping_verlust_meldet_nur_einmal_pro_fenster() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    gesamt: list[AbgeleitetesEreignis] = []
    for i in range(PING_VERLUST_SCHWELLE * 3):
        gesamt += pruefer.pruefe(WAN, float(i), None)
    assert len(gesamt) == 1


def test_ping_erholung_setzt_fenster_zurueck() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    for i in range(PING_VERLUST_SCHWELLE):
        pruefer.pruefe(WAN, float(i), None)
    pruefer.pruefe(WAN, 10.0, 20.0)
    wieder: list[AbgeleitetesEreignis] = []
    for i in range(PING_VERLUST_SCHWELLE):
        wieder += pruefer.pruefe(WAN, 20.0 + i, None)
    assert typen(wieder) == [EreignisTyp.PING_VERLUST_WAN]


def test_zwei_verluste_sind_kein_fenster() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    ereignisse: list[AbgeleitetesEreignis] = []
    ereignisse += pruefer.pruefe(WAN, 0.0, None)
    ereignisse += pruefer.pruefe(WAN, 1.0, None)
    ereignisse += pruefer.pruefe(WAN, 2.0, 20.0)
    assert ereignisse == []


def test_latenzspitze_nach_stabiler_basis() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    for i in range(12):
        assert pruefer.pruefe(WAN, float(i * 2), 20.0) == []
    ereignisse = pruefer.pruefe(WAN, 30.0, 100.0)
    assert typen(ereignisse) == [EreignisTyp.LATENZSPITZE]
    assert ereignisse[0].details["median_ms"] == 20.0


def test_latenzspitze_feuert_nicht_dauerhaft() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    for i in range(12):
        pruefer.pruefe(WAN, float(i * 2), 20.0)
    erst = pruefer.pruefe(WAN, 30.0, 100.0)
    zweit = pruefer.pruefe(WAN, 32.0, 100.0)
    dritt_normal = pruefer.pruefe(WAN, 34.0, 21.0)
    vierte_spitze = pruefer.pruefe(WAN, 36.0, 100.0)
    assert len(erst) == 1
    assert zweit == []
    assert dritt_normal == []
    assert len(vierte_spitze) == 1


def test_keine_latenzbewertung_ohne_basis() -> None:
    pruefer = PingEreignisPruefer(lan_ziel=LAN)
    assert pruefer.pruefe(WAN, 0.0, 500.0) == []


# -- Delta-Verdacht ----------------------------------------------------------


def test_stoerung_vermutet_typen() -> None:
    assert ist_stoerungsverdacht(EreignisTyp.RECONNECT)
    assert ist_stoerungsverdacht(EreignisTyp.RESYNC)
    assert ist_stoerungsverdacht(EreignisTyp.FEHLERBURST)
    assert ist_stoerungsverdacht(EreignisTyp.PING_VERLUST_WAN)
    assert ist_stoerungsverdacht(EreignisTyp.PING_VERLUST_LAN)
    assert not ist_stoerungsverdacht(EreignisTyp.LATENZSPITZE)
    assert not ist_stoerungsverdacht(EreignisTyp.TIEFENANALYSE_ERGEBNIS)
