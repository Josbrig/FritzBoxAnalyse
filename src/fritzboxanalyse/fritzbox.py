"""TR-064-Zugriff auf die FritzBox (rein lesend), Kapselung von fritzconnection.

Umsetzung von Docs/KONZEPT.md §5.1: WAN-Status/Uptime, externe IP,
DSL-Status/Sync-Raten, CRC/FEC-Fehlerzaehler, physischer Link-Status.
Kabel-FritzBoxen ohne DSL-Service werden erkannt und im reduzierten Modus
bedient (``hat_dsl == False``); fehlende Services/Actions fuehren nie zum
Absturz, sondern zu ``None``-Feldern.

Sicherheit: Passwoerter und Sitzungsdaten erscheinen in keiner Logzeile und
in keiner Fehlermeldung dieses Moduls.
"""

import ipaddress
import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any, Protocol

from fritzconnection import FritzConnection
from fritzconnection.core.exceptions import (
    FritzAuthorizationError,
    FritzConnectionException,
    FritzSecurityError,
)

__all__ = [
    "DslFehlerzaehler",
    "DslZustand",
    "FritzboxFehler",
    "FritzboxMesswerte",
    "FritzboxNichtErreichbar",
    "FritzboxRechteFehlt",
    "FritzboxVerbinder",
    "FritzboxZugangVerweigert",
    "FritzboxZugriff",
    "TR064Verbindung",
    "WanZustand",
    "verbinden_mit_fallback",
]

logger = logging.getLogger(__name__)

_WAN_SERVICES = ("WANPPPConnection1", "WANIPConnection1")
_DSL_SERVICE = "WANDSLInterfaceConfig1"
_LINK_SERVICE = "WANCommonInterfaceConfig1"
_COMMON_IFC_SERVICE = "WANCommonIFC1"
"""Eigener Service (nicht identisch mit ``_LINK_SERVICE``!) -- real an einer
FritzBox 7590 verifiziert: ``X_AVM_DE_GetDsliteStatus`` sitzt unter
``WANCommonIFC1``, waehrend ``GetCommonLinkProperties`` unter
``WANCommonInterfaceConfig1`` liegt (Ticket #70)."""
_DEVICE_INFO_SERVICE = "DeviceInfo1"
_WLAN_SERVICE_2GHZ = "WLANConfiguration1"
"""Es kann bis zu drei WLAN-Configs geben (WLANConfiguration1/2/3, je nach
Band/Gastnetz) -- fuer Ticket #82 (WLAN-Statistik) reicht das 2,4-GHz-Band
(WLANConfiguration1) als Ausgangspunkt; volle Mehrband-Unterstuetzung
(z. B. fuer die Statistik) bleibt ein moegliches Folge-Ticket."""
_WLAN_SERVICE_5GHZ = "WLANConfiguration2"
"""5-GHz-Band -- real an einer 7590 verifiziert (Kanaele 36-140, DFS-
Bereich). Fachlich relevant fuer Ticket #85 (WLAN-Kanalwechsel-Erkennung
"DFS-Zwangstrennung"): DFS-Radarerkennung betrifft AUSSCHLIESSLICH das
5-GHz-Band, ein Kanalwechsel im 2,4-GHz-Band hat i. d. R. eine andere
Ursache (manuelle Aenderung, Auto-Channel-Optimierung) -- die im Ticket-
Text vorgegebene alleinige Nutzung von WLANConfiguration1 haette den
eigentlichen DFS-Fall NICHT erfasst, deshalb bewusst zusaetzlich hier."""
_TIME_SERVICE = "Time1"
"""Real an einer 7590 verifiziert (Ticket #144): GetInfo liefert
``NewCurrentLocalTime`` als ISO-Zeitstempel MIT Zeitzonen-Offset (Beispiel-
Antwort: ``2026-07-29T09:21:36+02:00``), Aufrufdauer ~0.1s."""
_HOMEPLUG_SERVICE = "X_AVM-DE_Homeplug1"
"""Real an einer 7590 verifiziert (Ticket #86): existiert auch ohne
angeschlossene Powerline-Adapter (liefert dann NewNumberOfEntries=0).
WICHTIG: ``GetGenericDeviceEntry``/``GetSpecificDeviceEntry`` liefern
KEINE Datenrate (anders als vom Ticket-Text angenommen) -- nur
Geraete-Metadaten (``NewMACAddress``, ``NewActive``, ``NewName``,
``NewModel``, ``NewUpdateAvailable``, ``NewUpdateSuccessful``), real per
Introspektion der TR-064-Action-Argumente verifiziert. Ein Ruecksprache-
Ticket klaert den weiteren Umgang mit dem urspruenglichen Datenraten-
Ziel des Tickets."""


class FritzboxFehler(Exception):
    """Basisfehler des FritzBox-Zugriffs."""


class FritzboxNichtErreichbar(FritzboxFehler):
    """Die FritzBox ist (momentan) nicht erreichbar oder lehnt den Zugriff ab."""


class FritzboxZugangVerweigert(FritzboxFehler):
    """Benutzername/Passwort wurden von der FritzBox abgelehnt."""


class FritzboxRechteFehlt(FritzboxFehler):
    """Login ok, aber dem Benutzer fehlt das Recht 'FRITZ!Box Einstellungen'."""


class TR064Verbindung(Protocol):
    """Minimale Schnittstelle, die dieses Modul von fritzconnection braucht.

    Erlaubt Tests mit nachgebildeten SOAP-Antworten ohne Netzzugriff.
    """

    @property
    def services(self) -> dict[str, Any]:
        """Verfuegbare TR-064-Services (Name -> Service-Objekt)."""
        ...  # pragma: no cover

    def call_action(
        self, service_name: str, action_name: str, **kwargs: Any
    ) -> dict[str, Any]:
        """Fuehrt eine TR-064-Action aus und liefert deren Antwortfelder."""
        ...  # pragma: no cover


@dataclass(frozen=True, slots=True)
class WanZustand:
    """WAN-Verbindungsstatus nach GetStatusInfo/GetExternalIPAddress."""

    verbunden: bool | None
    uptime_s: int | None
    externe_ip: str | None


@dataclass(frozen=True, slots=True)
class DslZustand:
    """DSL-Status und Sync-Raten nach WANDSLInterfaceConfig GetInfo.

    Die Zehntel-dB/dBm-Felder (Ticket #68) liefern die Rohwerte GENAU wie
    von der FritzBox gemeldet -- real an einer 7590 verifiziert, z. B.
    ``NewDownstreamNoiseMargin=210`` fuer 21,0 dB. Bewusst UNSKALIERT hier:
    ``fritzbox.py`` liefert reine Rohdaten (bestehendes Modulmuster), die
    Umrechnung in echte dB-Werte geschieht beim Speichern der Messwerte
    (``monitor.py::_messwerte_speichern``).
    """

    status_up: bool | None
    rate_down_kbps: int | None
    rate_up_kbps: int | None
    snr_marge_down_zehntel_db: int | None = None
    snr_marge_up_zehntel_db: int | None = None
    daempfung_down_zehntel_db: int | None = None
    daempfung_up_zehntel_db: int | None = None
    sendeleistung_down_zehntel_dbm: int | None = None
    sendeleistung_up_zehntel_dbm: int | None = None
    max_rate_down_kbps: int | None = None
    max_rate_up_kbps: int | None = None
    data_path: str | None = None


@dataclass(frozen=True, slots=True)
class DslFehlerzaehler:
    """Kumulative CRC-/FEC-Fehlerzaehler nach GetStatisticsTotal."""

    crc: int | None
    fec: int | None


@dataclass(frozen=True, slots=True)
class FritzboxMesswerte:
    """Ein vollstaendiger Poll-Schnappschuss (Felder ``None`` = nicht verfuegbar)."""

    wan: WanZustand
    dsl: DslZustand
    fehler: DslFehlerzaehler
    link_up: bool | None
    geraete_uptime_s: int | None = None
    wlan_kanal: int | None = None
    wlan_kanal_5ghz: int | None = None


def _als_int(wert: Any) -> int | None:
    try:
        return int(wert)
    except (TypeError, ValueError):
        return None


class FritzboxZugriff:
    """Lesender TR-064-Zugriff mit defensiver Service-Erkennung.

    Die Verbindung wird injiziert (Tests) oder ueber :meth:`verbinden`
    aufgebaut (Betrieb).
    """

    __slots__ = ("_dsl_service", "_verbindung", "_wan_service")

    def __init__(self, verbindung: TR064Verbindung) -> None:
        self._verbindung = verbindung
        self._wan_service = self._erster_vorhandener(_WAN_SERVICES)
        self._dsl_service = (
            _DSL_SERVICE if _DSL_SERVICE in verbindung.services else None
        )
        if self._wan_service is None:
            raise FritzboxFehler(
                "Kein WAN-Service (WANPPPConnection1/WANIPConnection1) gefunden -"
                " ist das Geraet eine FritzBox mit aktiviertem Anwendungszugriff?"
            )
        logger.info(
            "TR-064 bereit: wan=%s, dsl=%s",
            self._wan_service,
            "ja" if self._dsl_service else "nein (Kabel-Modus)",
        )

    @classmethod
    def verbinden(
        cls,
        adresse: str,
        benutzer: str | None,
        passwort: str,
        timeout: float = 5.0,
    ) -> "FritzboxZugriff":
        """Baut die echte TR-064-Verbindung auf (Betriebspfad)."""
        try:
            verbindung = FritzConnection(
                address=adresse,
                user=benutzer,
                password=passwort,
                timeout=timeout,
            )
        except FritzAuthorizationError as fehler:
            # Bewusst ohne Detail-Weitergabe: keine Zugangsdaten in Meldungen.
            raise FritzboxZugangVerweigert(
                f"Die FritzBox unter {adresse} hat Benutzername/Passwort"
                " abgelehnt."
            ) from fehler
        except FritzSecurityError as fehler:
            raise FritzboxRechteFehlt(
                f"Anmeldung an {adresse} akzeptiert, aber dem Benutzer"
                f" '{benutzer or '(Standard)'}' fehlt das Recht"
                " 'FRITZ!Box Einstellungen' fuer TR-064-Abfragen."
            ) from fehler
        except FritzConnectionException as fehler:
            raise FritzboxNichtErreichbar(
                f"Keine TR-064-Verbindung zu {adresse}"
                f" (Netz oder Anwendungszugriff pruefen):"
                f" {type(fehler).__name__}"
            ) from fehler
        zugriff = cls(verbindung)
        zugriff._auth_pruefen(adresse, benutzer)
        return zugriff

    @property
    def hat_dsl(self) -> bool:
        """``True`` bei DSL-Box, ``False`` im Kabel-/reduzierten Modus."""
        return self._dsl_service is not None

    def _erster_vorhandener(self, kandidaten: tuple[str, ...]) -> str | None:
        return next(
            (s for s in kandidaten if s in self._verbindung.services), None
        )

    def _auth_pruefen(self, adresse: str, benutzer: str | None) -> None:
        """Echter authentifizierter Testabruf: taugen die Rechte fuer TR-064?

        Ohne diesen Test wuerden Zugangsdaten akzeptiert, die zwar den Login
        bestehen, aber an jeder geschuetzten Action scheitern (Ticket #22).
        """
        service = self._wan_service
        if service is None:  # pragma: no cover - im Konstruktor ausgeschlossen
            raise FritzboxFehler("Kein WAN-Service verfuegbar.")
        try:
            self._verbindung.call_action(service, "GetStatusInfo")
        except FritzSecurityError as fehler:
            raise FritzboxRechteFehlt(
                f"Anmeldung an {adresse} akzeptiert, aber dem Benutzer"
                f" '{benutzer or '(Standard)'}' fehlt das Recht"
                " 'FRITZ!Box Einstellungen' fuer TR-064-Abfragen."
            ) from fehler
        except FritzAuthorizationError as fehler:
            raise FritzboxZugangVerweigert(
                f"Die FritzBox unter {adresse} hat Benutzername/Passwort"
                " abgelehnt."
            ) from fehler

    def _action(
        self, service: str, action: str, **kwargs: Any
    ) -> dict[str, Any] | None:
        """Fuehrt eine Action aus; ``None`` bei fehlender Action.

        Verbindungsfehler werden als :class:`FritzboxNichtErreichbar`
        gemeldet, ein Rechtefehler als :class:`FritzboxRechteFehlt` — beides
        kann der Monitor unterscheiden und passend anzeigen.
        """
        try:
            return self._verbindung.call_action(service, action, **kwargs)
        except FritzSecurityError as fehler:
            raise FritzboxRechteFehlt(
                f"TR-064-Abruf {service}/{action} verweigert: dem Benutzer"
                " fehlt das Recht 'FRITZ!Box Einstellungen'."
            ) from fehler
        except FritzConnectionException as fehler:
            raise FritzboxNichtErreichbar(
                f"TR-064-Abruf {service}/{action} fehlgeschlagen:"
                f" {type(fehler).__name__}"
            ) from fehler
        except (AttributeError, KeyError):
            logger.warning("Action %s/%s nicht verfuegbar", service, action)
            return None

    # -- Einzelabfragen ----------------------------------------------------

    def wan_zustand(self) -> WanZustand:
        """WAN-Status, Uptime und externe IP (Felder einzeln defensiv)."""
        service = self._wan_service
        if service is None:  # pragma: no cover - im Konstruktor ausgeschlossen
            raise FritzboxFehler("Kein WAN-Service verfuegbar.")
        status = self._action(service, "GetStatusInfo")
        ip_antwort = self._action(service, "GetExternalIPAddress")
        verbunden: bool | None = None
        uptime: int | None = None
        if status is not None:
            roh_status = status.get("NewConnectionStatus")
            verbunden = None if roh_status is None else roh_status == "Connected"
            uptime = _als_int(status.get("NewUptime"))
        externe_ip = (
            None if ip_antwort is None else ip_antwort.get("NewExternalIPAddress")
        )
        return WanZustand(verbunden=verbunden, uptime_s=uptime, externe_ip=externe_ip)

    def dsl_zustand(self) -> DslZustand:
        """DSL-Status und Sync-Raten; im Kabel-Modus komplett ``None``."""
        if self._dsl_service is None:
            return DslZustand(status_up=None, rate_down_kbps=None, rate_up_kbps=None)
        info = self._action(self._dsl_service, "GetInfo")
        if info is None:
            return DslZustand(status_up=None, rate_down_kbps=None, rate_up_kbps=None)
        roh_status = info.get("NewStatus")
        return DslZustand(
            status_up=None if roh_status is None else roh_status == "Up",
            rate_down_kbps=_als_int(info.get("NewDownstreamCurrRate")),
            rate_up_kbps=_als_int(info.get("NewUpstreamCurrRate")),
            snr_marge_down_zehntel_db=_als_int(info.get("NewDownstreamNoiseMargin")),
            snr_marge_up_zehntel_db=_als_int(info.get("NewUpstreamNoiseMargin")),
            daempfung_down_zehntel_db=_als_int(info.get("NewDownstreamAttenuation")),
            daempfung_up_zehntel_db=_als_int(info.get("NewUpstreamAttenuation")),
            sendeleistung_down_zehntel_dbm=_als_int(info.get("NewDownstreamPower")),
            sendeleistung_up_zehntel_dbm=_als_int(info.get("NewUpstreamPower")),
            max_rate_down_kbps=_als_int(info.get("NewDownstreamMaxRate")),
            max_rate_up_kbps=_als_int(info.get("NewUpstreamMaxRate")),
            data_path=info.get("NewDataPath"),
        )

    def dsl_fehlerzaehler(self) -> DslFehlerzaehler:
        """Kumulative CRC-/FEC-Zaehler; im Kabel-Modus ``None``."""
        if self._dsl_service is None:
            return DslFehlerzaehler(crc=None, fec=None)
        werte = self._action(self._dsl_service, "GetStatisticsTotal")
        if werte is None:
            return DslFehlerzaehler(crc=None, fec=None)
        return DslFehlerzaehler(
            crc=_als_int(werte.get("NewCRCErrors")),
            fec=_als_int(werte.get("NewFECErrors")),
        )

    def link_up(self) -> bool | None:
        """Physischer Link-Status; ``None`` wenn nicht ermittelbar."""
        if _LINK_SERVICE not in self._verbindung.services:
            return None
        antwort = self._action(_LINK_SERVICE, "GetCommonLinkProperties")
        if antwort is None:
            return None
        roh = antwort.get("NewPhysicalLinkStatus")
        return None if roh is None else roh == "Up"

    def geraete_uptime_s(self) -> int | None:
        """Geraete-Uptime der FritzBox selbst (Ticket #74) -- unterscheidet
        einen Geraete-Reboot (Stromausfall, manueller Neustart) von einem
        reinen WAN-/PPP-Reconnect, die sonst beide nur als WAN-Uptime-
        Ruecksprung sichtbar waeren. Feldname ``NewUpTime`` (mit grossem T,
        ANDERER Feldname als das bereits genutzte ``NewUptime`` bei
        ``wan_zustand()``) real an einer 7590 verifiziert (siehe Docs/
        Bericht_2026-07-22_Ticketpruefung_M6-M9.md).
        """
        if _DEVICE_INFO_SERVICE not in self._verbindung.services:
            return None
        antwort = self._action(_DEVICE_INFO_SERVICE, "GetInfo")
        if antwort is None:
            return None
        return _als_int(antwort.get("NewUpTime"))

    def ereignisprotokoll(self) -> list[str]:
        """Das von der FritzBox selbst gefuehrte Ereignisprotokoll im
        Klartext (Ticket #71) -- autoritative Zweitquelle, die z. B. den
        Vorfall aus Ticket #65 (Poll-Thread stirbt) korrekt belegt haette,
        waehrend die eigene Messung blind war (real an einer 7590
        verifiziert, ``DeviceInfo1/GetDeviceLog``). ``[]`` bei fehlender
        Action -- Service-Existenz vorab geprueft (Muster wie
        :meth:`link_up`/:meth:`dslite_aktiv`).
        """
        if _DEVICE_INFO_SERVICE not in self._verbindung.services:
            return []
        antwort = self._action(_DEVICE_INFO_SERVICE, "GetDeviceLog")
        if antwort is None:
            return []
        roh = antwort.get("NewDeviceLog")
        if not roh:
            return []
        return [zeile for zeile in roh.splitlines() if zeile.strip()]

    def dslite_aktiv(self) -> bool | None:
        """Ob der Anschluss hinter DS-Lite/CG-NAT haengt (Ticket #70).

        ``None`` bei fehlendem Service (aeltere FritzOS-Version, Kabel-Box
        ohne diesen Service) -- Service-Existenz wird VORAB geprueft
        (gleiches Muster wie :meth:`link_up`), da ein fehlender Service bei
        ``fritzconnection`` eine ``FritzServiceError``/``FritzActionError``
        wirft (Subklassen von ``FritzConnectionException``), die ``_action``
        als :class:`FritzboxNichtErreichbar` hochreicht -- NICHT als
        ``None`` abgefangen wird (an der realen 7590 verifiziert, siehe
        Docs/Bericht_2026-07-22_Ticketpruefung_M6-M9.md).
        """
        if _COMMON_IFC_SERVICE not in self._verbindung.services:
            return None
        antwort = self._action(_COMMON_IFC_SERVICE, "X_AVM_DE_GetDsliteStatus")
        if antwort is None:
            return None
        roh = antwort.get("NewX_AVM_DE_DsliteStatus")
        if roh is None:
            return None
        if isinstance(roh, bool):
            return roh
        return str(roh).lower() == "true"

    def fritzbox_zeit(self) -> datetime | None:
        """Aktuelle Uhrzeit der FritzBox selbst via TR-064 (Ticket #144).

        Referenzzeitquelle fuer den Abgleich gegen die lokale PC-Uhr
        (``datetime.now(UTC)`` ist sonst im gesamten Programm die einzige
        Zeitquelle, ohne Pruefung gegen eine zuverlaessigere Referenz).
        ``None`` bei fehlendem Service (aeltere FritzOS-Version) oder wenn
        die Antwort keinen auswertbaren Zeitstempel enthaelt -- gleiches
        Muster wie :meth:`dslite_aktiv`/:meth:`provider_dns_server`.

        Real an einer 7590 verifiziert: ``NewCurrentLocalTime`` liefert
        bereits ein ISO-Format MIT Zeitzonen-Offset (z. B.
        ``2026-07-29T09:21:36+02:00``) -- ``datetime.fromisoformat``
        parst das direkt zu einem tz-aware ``datetime``, keine eigene
        Offset-Berechnung noetig.
        """
        if _TIME_SERVICE not in self._verbindung.services:
            return None
        antwort = self._action(_TIME_SERVICE, "GetInfo")
        if antwort is None:
            return None
        roh = antwort.get("NewCurrentLocalTime")
        if not roh:
            return None
        try:
            return datetime.fromisoformat(str(roh))
        except ValueError:
            logger.warning("FritzBox-Zeit nicht auswertbar: %r", roh)
            return None

    def provider_dns_server(self) -> str | None:
        """Erste IPv4-Adresse des vom Provider zugewiesenen DNS-Servers
        (Ticket #77) -- Referenzpunkt fuer die DNS-Aufloesungszeit-Messung
        im System-Poll-Kanal ("loest der Provider-Resolver selbst langsam
        auf, oder ist die Leitung weg?").

        Real an einer 7590 verifiziert: Weder ``WANDSLLinkConfig1`` noch
        ``WANIPConnection1`` bieten die vom Ticket/Konzept vermutete Action
        -- die tatsaechliche Action ist ``X_GetDNSServers`` unter dem
        WAN-Verbindungsservice (hier: ``WANPPPConnection1``, der bereits
        etablierte ``self._wan_service``), Feld ``NewDNSServers`` als
        kommagetrennte IPv4-/IPv6-Mischliste (z. B.
        ``"2003:180:2:3000::53, 217.237.150.205,217.237.149.142"``).
        ``nslookup`` (Ticket #77) erwartet eine einzelne Adresse, daher wird
        hier gezielt die erste IPv4-Adresse herausgesucht. ``None`` bei
        fehlendem Service/Feld oder wenn nur IPv6-Adressen vorliegen.
        """
        service = self._wan_service
        if service is None:  # pragma: no cover - im Konstruktor ausgeschlossen
            return None
        antwort = self._action(service, "X_GetDNSServers")
        if antwort is None:
            return None
        roh = antwort.get("NewDNSServers")
        if not roh:
            return None
        for eintrag in str(roh).split(","):
            adresse = eintrag.strip()
            try:
                ipaddress.IPv4Address(adresse)
            except ValueError:
                continue
            return adresse
        return None

    def online_monitor(self) -> dict[str, list[int]] | None:
        """Sekundengenaue Durchsatz-/QoS-Historie der letzten ~20s
        (Ticket #78) -- trennt "Leitung tot" von "Leitung ueberlastet":
        beides fuehlt sich fuer den Nutzer gleich an, hat aber
        gegensaetzliche Handlungsempfehlungen.

        Real an einer 7590 verifiziert: ``WANCommonInterfaceConfig1/
        X_AVM-DE_GetOnlineMonitor`` mit ``NewSyncGroupIndex=0`` liefert
        u. a. die Felder ``Newds_current_bps``/``Newus_current_bps``
        (Durchsatz) und ``Newprio_realtime_bps`` (QoS-Prioritaetsklasse
        "Echtzeit") als kommagetrennte 20-Werte-Strings. ``None`` bei
        fehlendem Service/Action.
        """
        if _LINK_SERVICE not in self._verbindung.services:
            return None
        antwort = self._action(
            _LINK_SERVICE, "X_AVM-DE_GetOnlineMonitor", NewSyncGroupIndex=0
        )
        if antwort is None:
            return None
        ergebnis: dict[str, list[int]] = {}
        for feld in (
            "Newds_current_bps",
            "Newus_current_bps",
            "Newprio_realtime_bps",
            "Newprio_high_bps",
            "Newprio_default_bps",
            "Newprio_low_bps",
        ):
            roh = antwort.get(feld)
            if not roh:
                return None
            try:
                ergebnis[feld] = [int(wert) for wert in str(roh).split(",")]
            except ValueError:
                return None
        return ergebnis

    def wlan_statistik(self) -> dict[str, int] | None:
        """Gesendete/empfangene WLAN-Pakete des 2,4-GHz-Bands (Ticket #82)
        -- ergaenzt die PC-seitige WLAN-Sicht (Ticket A.7) um die
        Gegenseite: Fehler auf BEIDEN Seiten bestaetigen ein Funkproblem.

        Real an einer 7590 verifiziert: ``WLANConfiguration1/
        GetStatistics`` liefert ``NewTotalPacketsSent``/
        ``NewTotalPacketsReceived`` als kumulative Zaehler. Es kann bis zu
        drei WLAN-Configs geben (Baender/Gastnetz) -- fuer dieses Ticket
        bewusst nur das 2,4-GHz-Band, Mehrband-Unterstuetzung ist ein
        moegliches Folge-Ticket. ``None`` bei fehlendem Service/Action.
        """
        if _WLAN_SERVICE_2GHZ not in self._verbindung.services:
            return None
        antwort = self._action(_WLAN_SERVICE_2GHZ, "GetStatistics")
        if antwort is None:
            return None
        gesendet = _als_int(antwort.get("NewTotalPacketsSent"))
        empfangen = _als_int(antwort.get("NewTotalPacketsReceived"))
        if gesendet is None or empfangen is None:
            return None
        return {"pakete_gesendet": gesendet, "pakete_empfangen": empfangen}

    def _wlan_kanal_fuer_service(self, service: str) -> int | None:
        if service not in self._verbindung.services:
            return None
        antwort = self._action(service, "GetChannelInfo")
        if antwort is None:
            return None
        return _als_int(antwort.get("NewChannel"))

    def wlan_kanal(self) -> int | None:
        """Aktueller WLAN-Kanal des 2,4-GHz-Bands (Ticket #85).

        Real an einer 7590 verifiziert: ``WLANConfiguration1/
        GetChannelInfo`` liefert ``NewChannel`` als Ganzzahl. ``None`` bei
        fehlendem Service/Action. Ein Kanalwechsel hier hat i. d. R. eine
        andere Ursache als DFS (manuelle Aenderung, Auto-Channel-
        Optimierung) -- fuer DFS-Radarerkennung siehe
        :meth:`wlan_kanal_5ghz`.
        """
        return self._wlan_kanal_fuer_service(_WLAN_SERVICE_2GHZ)

    def wlan_kanal_5ghz(self) -> int | None:
        """Aktueller WLAN-Kanal des 5-GHz-Bands (Ticket #85) -- ein
        Kanalwechsel HIER ist das eigentliche Ziel des Tickets ("DFS-
        Zwangstrennung"): DFS-Radarerkennung betrifft ausschliesslich das
        5-GHz-Band (Kanaele 36-140 an einer 7590, real verifiziert) und
        trennt Clients typischerweise 10-90 Sekunden, tritt dabei scheinbar
        zufaellig auf -- ohne diese Erkennung wuerde das faelschlich als
        Leitungsabriss gedeutet.

        ``None`` bei fehlendem Service/Action (z. B. reine 2,4-GHz-Boxen).
        """
        return self._wlan_kanal_fuer_service(_WLAN_SERVICE_5GHZ)

    def homeplug_geraete(self) -> int:
        """Anzahl angeschlossener Powerline-/Homeplug-Adapter (Ticket #86)
        -- aktiviert die weitere Powerline-Diagnose nur, wenn tatsaechlich
        Adapter im Einsatz sind (kein Fehlalarm bei Installationen ohne
        Powerline). ``0`` bei fehlendem Service/Action ODER wenn keine
        Geraete gemeldet werden -- beide Faelle sind fuer den Aufrufer
        gleichwertig ("kein Powerline aktiv").

        Real an einer 7590 verifiziert: der Service ``X_AVM-DE_Homeplug1``
        existiert auch ganz ohne angeschlossene Adapter (liefert dann
        ``NewNumberOfEntries=0``).
        """
        if _HOMEPLUG_SERVICE not in self._verbindung.services:
            return 0
        antwort = self._action(_HOMEPLUG_SERVICE, "GetNumberOfDeviceEntries")
        if antwort is None:
            return 0
        return _als_int(antwort.get("NewNumberOfEntries")) or 0

    def homeplug_geraet_details(self, index: int) -> dict[str, Any]:
        """Metadaten eines einzelnen Powerline-Adapters (Ticket #86) ueber
        ``X_AVM-DE_Homeplug1/GetGenericDeviceEntry``.

        WICHTIG (real an einer 7590 per Introspektion der TR-064-Action-
        Argumente verifiziert, da an dieser Box keine Adapter zum Live-
        Testen angeschlossen sind): die Action liefert KEINE Datenrate --
        entgegen der urspruenglichen Ticket-Annahme enthaelt die Antwort
        nur Geraete-Metadaten (``NewMACAddress``, ``NewActive``,
        ``NewName``, ``NewModel``, ``NewUpdateAvailable``,
        ``NewUpdateSuccessful``). Ein Ruecksprache-Ticket klaert den
        weiteren Umgang mit dem eigentlichen Datenraten-Ziel. Leeres Dict
        bei fehlendem Service/Action.
        """
        if _HOMEPLUG_SERVICE not in self._verbindung.services:
            return {}
        antwort = self._action(
            _HOMEPLUG_SERVICE, "GetGenericDeviceEntry", NewIndex=index
        )
        return antwort or {}

    def messwerte(self) -> FritzboxMesswerte:
        """Vollstaendiger Schnappschuss fuer einen Poll-Durchlauf."""
        return FritzboxMesswerte(
            wan=self.wan_zustand(),
            dsl=self.dsl_zustand(),
            fehler=self.dsl_fehlerzaehler(),
            link_up=self.link_up(),
            geraete_uptime_s=self.geraete_uptime_s(),
            wlan_kanal=self.wlan_kanal(),
            wlan_kanal_5ghz=self.wlan_kanal_5ghz(),
        )


FritzboxVerbinder = Callable[[str, str | None, str], FritzboxZugriff]
"""Signatur fuer injizierbare Verbindungsaufbauer (Tests, Assistent, CLI)."""


def verbinden_mit_fallback(
    adresse: str,
    fallback_adresse: str,
    benutzer: str,
    passwort: str,
    verbinder: FritzboxVerbinder = FritzboxZugriff.verbinden,
) -> FritzboxZugriff:
    """Versucht ``adresse``, dann ``fallback_adresse``.

    Zugangsdaten-/Rechtefehler werden sofort durchgereicht (ein
    Adresswechsel behebt sie nicht); nur bei Nichterreichbarkeit wird die
    Fallback-Adresse versucht. Gemeinsame Kernfunktion fuer den
    Konsolen-Anmeldefluss (``__main__.py``) und den Einrichtungsassistenten
    (``einrichtung.py``, Ticket #16), damit die Logik nicht doppelt
    gepflegt wird.
    """
    letzter_netzfehler: FritzboxNichtErreichbar | None = None
    for versuchsadresse in (adresse, fallback_adresse):
        try:
            return verbinder(versuchsadresse, benutzer or None, passwort)
        except (FritzboxZugangVerweigert, FritzboxRechteFehlt):
            raise
        except FritzboxNichtErreichbar as fehler:
            logger.warning("%s", fehler)
            letzter_netzfehler = fehler
    raise letzter_netzfehler or FritzboxNichtErreichbar("Keine Adresse erreichbar")
