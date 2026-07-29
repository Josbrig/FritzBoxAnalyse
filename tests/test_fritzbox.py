"""Tests fuer die TR-064-Kapselung mit nachgebildeten Antworten (ohne Netz)."""

from datetime import datetime, timedelta, timezone
from typing import Any

import pytest
from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzSecurityError,
)

from fritzboxanalyse.fritzbox import (
    FritzboxFehler,
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)

DSL_ANTWORTEN: dict[tuple[str, str], dict[str, Any]] = {
    ("WANPPPConnection1", "GetStatusInfo"): {
        "NewConnectionStatus": "Connected",
        "NewUptime": 86400,
    },
    ("WANPPPConnection1", "GetExternalIPAddress"): {
        "NewExternalIPAddress": "203.0.113.42",
    },
    ("WANDSLInterfaceConfig1", "GetInfo"): {
        "NewStatus": "Up",
        "NewDownstreamCurrRate": 100000,
        "NewUpstreamCurrRate": 40000,
        # Ticket #68: Werte wie real an einer FritzBox 7590 gemessen
        # (Zehntel-dB/dBm).
        "NewDownstreamNoiseMargin": 210,
        "NewUpstreamNoiseMargin": 200,
        "NewDownstreamAttenuation": 150,
        "NewUpstreamAttenuation": 140,
        "NewDownstreamPower": 508,
        "NewUpstreamPower": 502,
        "NewDownstreamMaxRate": 103809,
        "NewUpstreamMaxRate": 45018,
        "NewDataPath": "Fast",
    },
    ("WANDSLInterfaceConfig1", "GetStatisticsTotal"): {
        "NewCRCErrors": 17,
        "NewFECErrors": 230,
    },
    ("WANCommonInterfaceConfig1", "GetCommonLinkProperties"): {
        "NewPhysicalLinkStatus": "Up",
    },
}


class FakeVerbindung:
    """Nachgebildete TR-064-Verbindung mit konfigurierbaren Antworten."""

    def __init__(
        self,
        antworten: dict[tuple[str, str], dict[str, Any]],
        services: list[str] | None = None,
    ) -> None:
        self.antworten = antworten
        self._services = services or sorted({s for s, _ in antworten})

    @property
    def services(self) -> dict[str, Any]:
        return dict.fromkeys(self._services)

    def call_action(
        self, service_name: str, action_name: str, **kwargs: Any
    ) -> dict[str, Any]:
        schluessel = (service_name, action_name)
        if schluessel not in self.antworten:
            raise AttributeError(f"Action {schluessel} nicht vorhanden")
        antwort = self.antworten[schluessel]
        if isinstance(antwort.get("__raise__"), Exception):
            raise antwort["__raise__"]
        return antwort


def test_dsl_box_vollstaendiger_schnappschuss() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert zugriff.hat_dsl is True
    mw = zugriff.messwerte()
    assert mw.wan.verbunden is True
    assert mw.wan.uptime_s == 86400
    assert mw.wan.externe_ip == "203.0.113.42"
    assert mw.dsl.status_up is True
    assert mw.dsl.rate_down_kbps == 100000
    assert mw.fehler.crc == 17
    assert mw.fehler.fec == 230
    assert mw.link_up is True


def test_dsl_zustand_liefert_snr_daempfung_power_unskaliert() -> None:
    # Ticket #68: fritzbox.py liefert die Rohwerte GENAU wie von der Box
    # gemeldet (Zehntel-dB/dBm) -- keine Umrechnung an dieser Stelle.
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    dsl = zugriff.dsl_zustand()
    assert dsl.snr_marge_down_zehntel_db == 210
    assert dsl.snr_marge_up_zehntel_db == 200
    assert dsl.daempfung_down_zehntel_db == 150
    assert dsl.daempfung_up_zehntel_db == 140
    assert dsl.sendeleistung_down_zehntel_dbm == 508
    assert dsl.sendeleistung_up_zehntel_dbm == 502
    assert dsl.max_rate_down_kbps == 103809
    assert dsl.max_rate_up_kbps == 45018
    assert dsl.data_path == "Fast"


def test_dsl_zustand_kabel_box_hat_keine_snr_werte() -> None:
    antworten = {
        k: v for k, v in DSL_ANTWORTEN.items() if not k[0].startswith("WANDSL")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    dsl = zugriff.dsl_zustand()
    assert dsl.snr_marge_down_zehntel_db is None
    assert dsl.data_path is None


def test_kabel_box_reduzierter_modus() -> None:
    antworten = {
        k: v for k, v in DSL_ANTWORTEN.items() if not k[0].startswith("WANDSL")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.hat_dsl is False
    mw = zugriff.messwerte()
    assert mw.wan.verbunden is True
    assert mw.dsl.status_up is None
    assert mw.dsl.rate_down_kbps is None
    assert mw.fehler.crc is None
    assert mw.link_up is True


def test_ip_statt_ppp_service() -> None:
    antworten = {
        (("WANIPConnection1", a) if s == "WANPPPConnection1" else (s, a)): v
        for (s, a), v in DSL_ANTWORTEN.items()
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wan_zustand().verbunden is True


def test_kein_wan_service_ist_fehler() -> None:
    with pytest.raises(FritzboxFehler, match="Kein WAN-Service"):
        FritzboxZugriff(FakeVerbindung({}, services=["DeviceInfo1"]))


def test_getrennte_verbindung() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "NewConnectionStatus": "Disconnected",
        "NewUptime": 0,
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    wan = zugriff.wan_zustand()
    assert wan.verbunden is False
    assert wan.uptime_s == 0


def test_verbindungsfehler_wird_uebersetzt() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "__raise__": FritzConnectionException("intern")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    with pytest.raises(FritzboxNichtErreichbar, match="GetStatusInfo"):
        zugriff.wan_zustand()


def test_fehlende_action_liefert_none_felder() -> None:
    antworten = {
        k: v
        for k, v in DSL_ANTWORTEN.items()
        if k != ("WANDSLInterfaceConfig1", "GetStatisticsTotal")
    }
    # Service bleibt gelistet, nur die Action fehlt.
    zugriff = FritzboxZugriff(
        FakeVerbindung(antworten, services=sorted({s for s, _ in DSL_ANTWORTEN}))
    )
    zaehler = zugriff.dsl_fehlerzaehler()
    assert zaehler.crc is None
    assert zaehler.fec is None


def test_unplausible_werte_werden_none() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "NewConnectionStatus": "Connected",
        "NewUptime": "kaputt",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wan_zustand().uptime_s is None


def test_auth_pruefen_erkennt_fehlendes_recht() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "__raise__": FritzSecurityError("security")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    with pytest.raises(FritzboxRechteFehlt, match="FRITZ!Box Einstellungen"):
        zugriff._auth_pruefen("fritz.box", "messuser")


def test_auth_pruefen_erkennt_abgelehnte_daten() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "__raise__": FritzAuthorizationError("auth")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    with pytest.raises(FritzboxZugangVerweigert):
        zugriff._auth_pruefen("fritz.box", "messuser")


def test_auth_pruefen_erfolg_wirft_nichts() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    zugriff._auth_pruefen("fritz.box", "messuser")  # keine Exception


def test_security_error_bei_laufender_abfrage_ist_rechtefehler() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "__raise__": FritzSecurityError("security")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    with pytest.raises(FritzboxRechteFehlt, match="FRITZ!Box Einstellungen"):
        zugriff.wan_zustand()


def test_keine_zugangsdaten_in_fehlermeldung() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "GetStatusInfo")] = {
        "__raise__": FritzConnectionException("passwort=geheim123")
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    with pytest.raises(FritzboxNichtErreichbar) as info:
        zugriff.wan_zustand()
    assert "geheim123" not in str(info.value)


# -- DS-Lite/CG-NAT-Status (Ticket #70) --------------------------------------


def test_dslite_aktiv_liefert_false_bei_dual_stack() -> None:
    # Wert wie real an einer FritzBox 7590 gemessen: kein DS-Lite/CG-NAT.
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANCommonIFC1", "X_AVM_DE_GetDsliteStatus")] = {
        "NewX_AVM_DE_DsliteStatus": "false",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.dslite_aktiv() is False


def test_dslite_aktiv_liefert_true_bei_cgnat() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANCommonIFC1", "X_AVM_DE_GetDsliteStatus")] = {
        "NewX_AVM_DE_DsliteStatus": "true",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.dslite_aktiv() is True


def test_dslite_aktiv_liefert_none_wenn_service_fehlt() -> None:
    # Kernfall aus der Ticketpruefung (Docs/Bericht_2026-07-22_
    # Ticketpruefung_M6-M9.md): der Service-Existenzcheck MUSS vor dem
    # _action-Aufruf greifen, sonst wuerde fritzconnection bei einem
    # fehlenden Service eine FritzboxNichtErreichbar-Exception werfen statt
    # sauber None zu liefern (aeltere FritzOS-Version/Kabel-Box ohne
    # diesen Service). DSL_ANTWORTEN enthaelt keinen "WANCommonIFC1"-Key.
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "WANCommonIFC1" not in zugriff._verbindung.services
    assert zugriff.dslite_aktiv() is None


# -- FritzBox-Zeit via TR-064 (Ticket #144) ----------------------------------


def test_fritzbox_zeit_liefert_tz_aware_datetime() -> None:
    # Antwortformat wie real an einer FritzBox 7590 verifiziert.
    antworten = dict(DSL_ANTWORTEN)
    antworten[("Time1", "GetInfo")] = {
        "NewCurrentLocalTime": "2026-07-29T09:21:36+02:00",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    ergebnis = zugriff.fritzbox_zeit()
    erwartet = datetime(2026, 7, 29, 9, 21, 36, tzinfo=timezone(timedelta(hours=2)))
    assert ergebnis == erwartet


def test_fritzbox_zeit_liefert_none_wenn_service_fehlt() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "Time1" not in zugriff._verbindung.services
    assert zugriff.fritzbox_zeit() is None


def test_fritzbox_zeit_liefert_none_bei_unparsbarer_antwort() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("Time1", "GetInfo")] = {"NewCurrentLocalTime": "kein-datum"}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.fritzbox_zeit() is None


def test_fritzbox_zeit_liefert_none_bei_leerem_wert() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("Time1", "GetInfo")] = {"NewCurrentLocalTime": ""}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.fritzbox_zeit() is None


# -- FritzBox-Ereignisprotokoll (Ticket #71) ---------------------------------


def test_ereignisprotokoll_zerlegt_in_zeilen() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("DeviceInfo1", "GetDeviceLog")] = {
        "NewDeviceLog": (
            "22.07.26 14:31:29 IPv6-Praefix wurde erfolgreich aktualisiert.\n"
            "22.07.26 14:16:34 Internetverbindung IPv6 wurde hergestellt.\n"
            "\n"
            "22.07.26 14:16:29 Internetverbindung wurde hergestellt.\n"
        ),
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    zeilen = zugriff.ereignisprotokoll()
    assert len(zeilen) == 3
    assert zeilen[0] == "22.07.26 14:31:29 IPv6-Praefix wurde erfolgreich aktualisiert."


def test_ereignisprotokoll_leer_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "DeviceInfo1" not in zugriff._verbindung.services
    assert zugriff.ereignisprotokoll() == []


def test_ereignisprotokoll_leer_ohne_logfeld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("DeviceInfo1", "GetDeviceLog")] = {}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.ereignisprotokoll() == []


# -- Geraete-Uptime (Ticket #74) ----------------------------------------------


def test_geraete_uptime_s_liest_new_uptime_feld() -> None:
    # NewUpTime (grosses T) ist ein ANDERES Feld als das bereits genutzte
    # NewUptime (WAN-Status) -- real an einer 7590 verifiziert.
    antworten = dict(DSL_ANTWORTEN)
    antworten[("DeviceInfo1", "GetInfo")] = {"NewUpTime": 33302}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.geraete_uptime_s() == 33302


def test_geraete_uptime_s_none_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "DeviceInfo1" not in zugriff._verbindung.services
    assert zugriff.geraete_uptime_s() is None


# -- Provider-DNS-Server (Ticket #77) -----------------------------------------


def test_provider_dns_server_liefert_erste_ipv4_adresse() -> None:
    # Format wie real an einer 7590 verifiziert: kommagetrennte Mischliste
    # aus IPv6- und IPv4-Adressen unter WANPPPConnection1/X_GetDNSServers
    # (NICHT unter WANDSLLinkConfig1/GetAddonInfos, wie urspruenglich
    # vermutet -- siehe Docstring von provider_dns_server()).
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "X_GetDNSServers")] = {
        "NewDNSServers": (
            "2003:180:2:3000::53, 2003:180:2:4000::53,"
            " 217.237.150.205,217.237.149.142"
        ),
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.provider_dns_server() == "217.237.150.205"


def test_provider_dns_server_none_ohne_ipv4_adresse() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "X_GetDNSServers")] = {
        "NewDNSServers": "2003:180:2:3000::53, 2003:180:2:4000::53",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.provider_dns_server() is None


def test_provider_dns_server_none_ohne_feld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WANPPPConnection1", "X_GetDNSServers")] = {}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.provider_dns_server() is None


def test_provider_dns_server_none_ohne_action() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert zugriff.provider_dns_server() is None


# -- Online-Monitor (Durchsatz/QoS, Ticket #78) -------------------------------


def _online_monitor_antwort(anzahl_werte: int = 20) -> dict[str, str]:
    def reihe(basis: int) -> str:
        return ",".join(str(basis + i) for i in range(anzahl_werte))

    return {
        "Newds_current_bps": reihe(1000),
        "Newus_current_bps": reihe(2000),
        "Newprio_realtime_bps": reihe(10),
        "Newprio_high_bps": reihe(20),
        "Newprio_default_bps": reihe(30),
        "Newprio_low_bps": reihe(40),
    }


def test_online_monitor_parst_alle_sechs_felder() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[
        ("WANCommonInterfaceConfig1", "X_AVM-DE_GetOnlineMonitor")
    ] = _online_monitor_antwort()
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    ergebnis = zugriff.online_monitor()
    assert ergebnis is not None
    assert len(ergebnis["Newds_current_bps"]) == 20
    assert ergebnis["Newds_current_bps"][0] == 1000
    assert ergebnis["Newds_current_bps"][-1] == 1019
    assert ergebnis["Newprio_realtime_bps"][-1] == 29


def test_online_monitor_none_ohne_service() -> None:
    ohne_link_service = {
        schluessel: wert
        for schluessel, wert in DSL_ANTWORTEN.items()
        if schluessel[0] != "WANCommonInterfaceConfig1"
    }
    zugriff = FritzboxZugriff(
        FakeVerbindung(
            ohne_link_service,
            services=["WANPPPConnection1", "WANDSLInterfaceConfig1"],
        )
    )
    assert "WANCommonInterfaceConfig1" not in zugriff._verbindung.services
    assert zugriff.online_monitor() is None


def test_online_monitor_none_ohne_action() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "WANCommonInterfaceConfig1" in zugriff._verbindung.services
    assert zugriff.online_monitor() is None


def test_online_monitor_none_bei_fehlendem_feld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    unvollstaendig = _online_monitor_antwort()
    del unvollstaendig["Newprio_low_bps"]
    antworten[
        ("WANCommonInterfaceConfig1", "X_AVM-DE_GetOnlineMonitor")
    ] = unvollstaendig
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.online_monitor() is None


# -- WLAN-Statistik (2,4-GHz-Band, Ticket #82) --------------------------------


def test_wlan_statistik_parst_gesendete_und_empfangene_pakete() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WLANConfiguration1", "GetStatistics")] = {
        "NewTotalPacketsSent": 12345,
        "NewTotalPacketsReceived": 67890,
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    ergebnis = zugriff.wlan_statistik()
    assert ergebnis == {"pakete_gesendet": 12345, "pakete_empfangen": 67890}


def test_wlan_statistik_none_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "WLANConfiguration1" not in zugriff._verbindung.services
    assert zugriff.wlan_statistik() is None


def test_wlan_statistik_none_bei_fehlendem_feld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WLANConfiguration1", "GetStatistics")] = {
        "NewTotalPacketsSent": 12345,
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wlan_statistik() is None


# -- WLAN-Kanal (Ticket #85) ---------------------------------------------------


def test_wlan_kanal_liest_new_channel_feld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WLANConfiguration1", "GetChannelInfo")] = {
        "NewChannel": 6,
        "NewPossibleChannels": "1,2,3,4,5,6,7,8,9,10,11,12,13",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wlan_kanal() == 6


def test_wlan_kanal_none_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "WLANConfiguration1" not in zugriff._verbindung.services
    assert zugriff.wlan_kanal() is None


def test_wlan_kanal_none_bei_fehlendem_feld() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WLANConfiguration1", "GetChannelInfo")] = {}
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wlan_kanal() is None


def test_wlan_kanal_5ghz_liest_new_channel_feld() -> None:
    # Real an einer 7590 verifiziert: WLANConfiguration2 = 5-GHz-Band,
    # Kanaele im DFS-Bereich (36-140).
    antworten = dict(DSL_ANTWORTEN)
    antworten[("WLANConfiguration2", "GetChannelInfo")] = {
        "NewChannel": 44,
        "NewPossibleChannels": (
            "36,40,44,48,52,56,60,64,100,104,108,112,116,120,124,128,132,136,140"
        ),
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.wlan_kanal_5ghz() == 44


def test_wlan_kanal_5ghz_none_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "WLANConfiguration2" not in zugriff._verbindung.services
    assert zugriff.wlan_kanal_5ghz() is None


# -- Powerline-/Homeplug-Diagnose (Ticket #86) --------------------------------


def test_homeplug_geraete_liefert_anzahl() -> None:
    antworten = dict(DSL_ANTWORTEN)
    antworten[("X_AVM-DE_Homeplug1", "GetNumberOfDeviceEntries")] = {
        "NewNumberOfEntries": 2,
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.homeplug_geraete() == 2


def test_homeplug_geraete_null_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert "X_AVM-DE_Homeplug1" not in zugriff._verbindung.services
    assert zugriff.homeplug_geraete() == 0


def test_homeplug_geraete_null_bei_keinen_geraeten() -> None:
    # Realer Normalfall (verifiziert an einer 7590 ohne Powerline-Adapter).
    antworten = dict(DSL_ANTWORTEN)
    antworten[("X_AVM-DE_Homeplug1", "GetNumberOfDeviceEntries")] = {
        "NewNumberOfEntries": 0,
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    assert zugriff.homeplug_geraete() == 0


def test_homeplug_geraet_details_liefert_metadaten() -> None:
    # Format wie per TR-064-Action-Introspektion an einer 7590 verifiziert
    # -- KEINE Datenrate, nur Geraete-Metadaten.
    antworten = dict(DSL_ANTWORTEN)
    antworten[("X_AVM-DE_Homeplug1", "GetGenericDeviceEntry")] = {
        "NewMACAddress": "AA:BB:CC:DD:EE:FF",
        "NewActive": True,
        "NewName": "FRITZ!Powerline 546E",
        "NewModel": "FRITZ!Powerline 546E",
        "NewUpdateAvailable": False,
        "NewUpdateSuccessful": "Unknown",
    }
    zugriff = FritzboxZugriff(FakeVerbindung(antworten))
    details = zugriff.homeplug_geraet_details(0)
    assert details["NewActive"] is True
    assert details["NewName"] == "FRITZ!Powerline 546E"


def test_homeplug_geraet_details_leer_ohne_service() -> None:
    zugriff = FritzboxZugriff(FakeVerbindung(DSL_ANTWORTEN))
    assert zugriff.homeplug_geraet_details(0) == {}
