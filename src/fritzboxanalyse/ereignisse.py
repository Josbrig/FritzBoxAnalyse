"""Ableitungslogik: aus Messwerten werden Ereignisse (Docs/KONZEPT.md §5).

Alle Schwellwerte des Projekts liegen zentral in diesem Modul. Die Pruefer
sind zustandsbehaftet (Vergleich mit dem vorherigen Poll) und arbeiten mit
Kantenerkennung: ein andauernder Fehlerzustand feuert genau einmal, nicht
bei jedem Poll erneut.

Dokumentierte Entscheidung: Das Schema (§7) kennt keinen eigenen
"Ausfall"-Typ; ein physischer Link-Down wird daher als ``resync`` mit
``grund="link_down"`` abgebildet.
"""

import statistics
from dataclasses import dataclass, field
from typing import Final

from fritzboxanalyse.fritzbox import FritzboxMesswerte
from fritzboxanalyse.speicher import EreignisTyp

__all__ = [
    "CRC_BURST_SCHWELLE",
    "LATENZ_FAKTOR",
    "LATENZ_MEDIAN_FENSTER_S",
    "LATENZ_MIN_STICHPROBEN",
    "PING_VERLUST_SCHWELLE",
    "SNR_MARGE_KRITISCH_DB",
    "STOERUNGSVERDACHT_TYPEN",
    "ZAEHLER_RUECKSPRUNG_MAX",
    "AbgeleitetesEreignis",
    "FritzboxEreignisPruefer",
    "PingEreignisPruefer",
    "ist_stoerungsverdacht",
]

# -- Zentrale Schwellwerte (Docs/KONZEPT.md §5.1/§5.2; Nachjustierung in M5) --

CRC_BURST_SCHWELLE: Final[int] = 50
"""CRC-Fehlerzuwachs pro 10-s-Poll, ab dem ein Fehler-Burst gemeldet wird."""

ZAEHLER_RUECKSPRUNG_MAX: Final[int] = 10
"""Bis zu diesem Zaehlerstand gilt ein Ruecksprung als 'auf ~0' (Resync-Indiz)."""

PING_VERLUST_SCHWELLE: Final[int] = 3
"""Verlorene Pings in Folge je Ziel, ab denen ein Verlust-Fenster beginnt."""

LATENZ_FAKTOR: Final[float] = 4.0
"""RTT oberhalb von Faktor x gleitendem Median gilt als Latenzspitze."""

LATENZ_MEDIAN_FENSTER_S: Final[float] = 300.0
"""Fensterbreite des gleitenden Medians in Sekunden (5 Minuten)."""

LATENZ_MIN_STICHPROBEN: Final[int] = 10
"""Mindestanzahl RTT-Stichproben, bevor Latenzspitzen bewertet werden."""

SNR_MARGE_KRITISCH_DB: Final[float] = 6.0
"""Unterhalb dieser Marge droht laut DSL-Praxis ein Resync (Ticket #69)."""

STOERUNGSVERDACHT_TYPEN: Final[frozenset[EreignisTyp]] = frozenset(
    {
        EreignisTyp.RECONNECT,
        EreignisTyp.RESYNC,
        EreignisTyp.FEHLERBURST,
        EreignisTyp.PING_VERLUST_WAN,
        EreignisTyp.PING_VERLUST_LAN,
    }
)
"""Ereignistypen, die einen automatischen Stoerungsverdacht ausloesen
(Docs/KONZEPT.md §5.5, "jedes Leitungs-Ereignis erzeugt fuer sich einen
bewerteten Vorfall-Abschnitt" -- Ticket #97: RESYNC und FEHLERBURST fehlten
urspruenglich, obwohl beide in §5.5 eigene Verdikt-Zeilen besitzen; ein
Resync/Fehler-Burst ohne begleitenden Reconnect erschien dadurch nie in der
Verdikt-Tabelle des Berichts."""


@dataclass(frozen=True, slots=True)
class AbgeleitetesEreignis:
    """Ein erkanntes Ereignis samt Detail-Daten fuer das Journal."""

    typ: EreignisTyp
    details: dict[str, str | int | float]


def ist_stoerungsverdacht(typ: EreignisTyp) -> bool:
    """Ob dieser Ereignistyp einen automatischen Stoerungsverdacht ausloest."""
    return typ in STOERUNGSVERDACHT_TYPEN


@dataclass(slots=True)
class FritzboxEreignisPruefer:
    """Erkennt Reconnect/Resync/Fehler-Burst aus TR-064-Schnappschuessen.

    Der erste Schnappschuss dient nur der Initialisierung und erzeugt nie
    Ereignisse.
    """

    _vorher: FritzboxMesswerte | None = None

    def pruefe(self, jetzt: FritzboxMesswerte) -> list[AbgeleitetesEreignis]:
        """Vergleicht mit dem vorherigen Poll und liefert neue Ereignisse."""
        vorher, self._vorher = self._vorher, jetzt
        if vorher is None:
            return []
        ereignisse: list[AbgeleitetesEreignis] = []
        ereignisse.extend(self._pruefe_reconnect(vorher, jetzt))
        ereignisse.extend(self._pruefe_resync(vorher, jetzt))
        ereignisse.extend(self._pruefe_fehlerburst(vorher, jetzt))
        ereignisse.extend(self._pruefe_snr_einbruch(vorher, jetzt))
        ereignisse.extend(self._pruefe_geraet_neustart(vorher, jetzt))
        ereignisse.extend(self._pruefe_wlan_kanalwechsel(vorher, jetzt))
        return ereignisse

    @staticmethod
    def _pruefe_reconnect(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        details: dict[str, str | int | float] = {}
        if (
            vorher.wan.uptime_s is not None
            and jetzt.wan.uptime_s is not None
            and jetzt.wan.uptime_s < vorher.wan.uptime_s
        ):
            details["grund"] = "uptime_ruecksprung"
            details["uptime_vorher_s"] = vorher.wan.uptime_s
            details["uptime_nachher_s"] = jetzt.wan.uptime_s
        if (
            vorher.wan.externe_ip is not None
            and jetzt.wan.externe_ip is not None
            and vorher.wan.externe_ip != jetzt.wan.externe_ip
        ):
            if "grund" in details:
                details["ip_wechsel"] = "bestaetigt"
            else:
                details["grund"] = "ip_wechsel"
        if not details:
            return []
        return [AbgeleitetesEreignis(EreignisTyp.RECONNECT, details)]

    @staticmethod
    def _pruefe_resync(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        ereignisse: list[AbgeleitetesEreignis] = []
        if (
            vorher.dsl.status_up is True
            and jetzt.dsl.status_up is False
        ):
            ereignisse.append(
                AbgeleitetesEreignis(
                    EreignisTyp.RESYNC, {"grund": "dsl_status_down"}
                )
            )
        raten_vorher = (vorher.dsl.rate_down_kbps, vorher.dsl.rate_up_kbps)
        raten_jetzt = (jetzt.dsl.rate_down_kbps, jetzt.dsl.rate_up_kbps)
        if (
            None not in raten_vorher
            and None not in raten_jetzt
            and raten_vorher != raten_jetzt
        ):
            ereignisse.append(
                AbgeleitetesEreignis(
                    EreignisTyp.RESYNC,
                    {
                        "grund": "ratenaenderung",
                        "down_vorher_kbps": raten_vorher[0] or 0,
                        "down_nachher_kbps": raten_jetzt[0] or 0,
                        "up_vorher_kbps": raten_vorher[1] or 0,
                        "up_nachher_kbps": raten_jetzt[1] or 0,
                    },
                )
            )
        if vorher.link_up is True and jetzt.link_up is False:
            # Schema kennt keinen Ausfall-Typ; Link-Down als Resync abbilden.
            ereignisse.append(
                AbgeleitetesEreignis(EreignisTyp.RESYNC, {"grund": "link_down"})
            )
        return ereignisse

    @staticmethod
    def _pruefe_fehlerburst(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        ereignisse: list[AbgeleitetesEreignis] = []
        crc_vorher, crc_jetzt = vorher.fehler.crc, jetzt.fehler.crc
        if crc_vorher is None or crc_jetzt is None:
            return ereignisse
        delta = crc_jetzt - crc_vorher
        if delta > CRC_BURST_SCHWELLE:
            ereignisse.append(
                AbgeleitetesEreignis(
                    EreignisTyp.FEHLERBURST,
                    {"crc_delta": delta, "crc_stand": crc_jetzt},
                )
            )
        elif delta < 0 and crc_jetzt <= ZAEHLER_RUECKSPRUNG_MAX:
            ereignisse.append(
                AbgeleitetesEreignis(
                    EreignisTyp.RESYNC,
                    {
                        "grund": "zaehler_ruecksprung",
                        "crc_vorher": crc_vorher,
                        "crc_nachher": crc_jetzt,
                    },
                )
            )
        return ereignisse

    @staticmethod
    def _pruefe_snr_einbruch(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        """Meldet einen SNR-Marge-Einbruch nur beim UEBERGANG (Kantenerkennung,
        siehe Moduldocstring) -- eine durchgehend niedrige Marge feuert nicht
        bei jedem Poll erneut, sondern nur einmal beim Unterschreiten der
        Schwelle (Ticket #69)."""
        ereignisse: list[AbgeleitetesEreignis] = []
        schwelle_zehntel = SNR_MARGE_KRITISCH_DB * 10
        for seite, vorher_wert, jetzt_wert in (
            ("down", vorher.dsl.snr_marge_down_zehntel_db,
             jetzt.dsl.snr_marge_down_zehntel_db),
            ("up", vorher.dsl.snr_marge_up_zehntel_db,
             jetzt.dsl.snr_marge_up_zehntel_db),
        ):
            if vorher_wert is None or jetzt_wert is None:
                continue
            if vorher_wert >= schwelle_zehntel and jetzt_wert < schwelle_zehntel:
                ereignisse.append(
                    AbgeleitetesEreignis(
                        EreignisTyp.SNR_EINBRUCH,
                        {"seite": seite, "marge_db": jetzt_wert / 10.0},
                    )
                )
        return ereignisse

    @staticmethod
    def _pruefe_geraet_neustart(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        """Erkennt einen tatsaechlichen FritzBox-Reboot (Ticket #74) --
        bewusst als EIGENER Ereignistyp, nicht als RECONNECT wiederverwendet:
        ein reiner PPP-Reconnect laesst die Geraete-Uptime unveraendert
        weiterlaufen, waehrend nur die WAN-Uptime zurueckspringt. Springt
        dagegen die GERAETE-Uptime selbst zurueck, ist das ein Beleg fuer
        einen echten Neustart (Stromausfall, manueller Reset) -- eine
        staerkere Aussage als der bisherige RECONNECT."""
        if (
            vorher.geraete_uptime_s is not None
            and jetzt.geraete_uptime_s is not None
            and jetzt.geraete_uptime_s < vorher.geraete_uptime_s
        ):
            return [
                AbgeleitetesEreignis(
                    EreignisTyp.GERAET_NEUSTART,
                    {
                        "uptime_vorher_s": vorher.geraete_uptime_s,
                        "uptime_nachher_s": jetzt.geraete_uptime_s,
                    },
                )
            ]
        return []

    @staticmethod
    def _pruefe_wlan_kanalwechsel(
        vorher: FritzboxMesswerte, jetzt: FritzboxMesswerte
    ) -> list[AbgeleitetesEreignis]:
        """Erkennt einen WLAN-Kanalwechsel auf BEIDEN Baendern (Ticket #85)
        -- typischerweise durch DFS-Radarerkennung ausgeloest (betrifft
        AUSSCHLIESSLICH das 5-GHz-Band, real an einer 7590 verifiziert:
        Kanaele 36-140), trennt Clients 10-90 Sekunden und tritt scheinbar
        zufaellig auf; ohne diese Erkennung wuerde das faelschlich als
        Leitungsabriss gedeutet. Ein Kanalwechsel im 2,4-GHz-Band wird
        ebenfalls erfasst (details["band"] unterscheidet), hat aber
        i. d. R. eine andere Ursache (manuelle Aenderung, Auto-Channel-
        Optimierung) als DFS.

        Bewusst jeder Wechsel (auch ein Ruecksprung auf einen frueheren
        Kanal), nicht nur ein Anstieg -- anders als z. B. beim Geraete-
        Neustart gibt es hier keine "erwartete Richtung" der Aenderung."""
        ereignisse: list[AbgeleitetesEreignis] = []
        for band, kanal_vorher, kanal_jetzt in (
            ("2.4GHz", vorher.wlan_kanal, jetzt.wlan_kanal),
            ("5GHz", vorher.wlan_kanal_5ghz, jetzt.wlan_kanal_5ghz),
        ):
            if (
                kanal_vorher is not None
                and kanal_jetzt is not None
                and kanal_vorher != kanal_jetzt
            ):
                ereignisse.append(
                    AbgeleitetesEreignis(
                        EreignisTyp.WLAN_KANALWECHSEL,
                        {
                            "band": band,
                            "kanal_vorher": kanal_vorher,
                            "kanal_nachher": kanal_jetzt,
                        },
                    )
                )
        return ereignisse


@dataclass(slots=True)
class _ZielZustand:
    verluste_in_folge: int = 0
    verlust_gemeldet: bool = False
    rtt_verlauf: list[tuple[float, float]] = field(default_factory=list)
    letzte_war_spitze: bool = False


@dataclass(slots=True)
class PingEreignisPruefer:
    """Erkennt Paketverlust-Fenster und Latenzspitzen je Ping-Ziel.

    ``lan_ziel`` markiert das Heimnetz-Ziel (FritzBox selbst); alle anderen
    Ziele gelten als WAN-Referenzen (Docs/KONZEPT.md §5.2).
    """

    lan_ziel: str
    _ziele: dict[str, _ZielZustand] = field(default_factory=dict)

    def _zustand(self, ziel: str) -> _ZielZustand:
        return self._ziele.setdefault(ziel, _ZielZustand())

    def _verlust_typ(self, ziel: str) -> EreignisTyp:
        if ziel == self.lan_ziel:
            return EreignisTyp.PING_VERLUST_LAN
        return EreignisTyp.PING_VERLUST_WAN

    def pruefe(
        self, ziel: str, zeit_s: float, rtt_ms: float | None
    ) -> list[AbgeleitetesEreignis]:
        """Bewertet ein Ping-Ergebnis (``rtt_ms=None`` = Ping verloren)."""
        zustand = self._zustand(ziel)
        if rtt_ms is None:
            return self._pruefe_verlust(ziel, zustand)
        return self._pruefe_antwort(ziel, zustand, zeit_s, rtt_ms)

    def _pruefe_verlust(
        self, ziel: str, zustand: _ZielZustand
    ) -> list[AbgeleitetesEreignis]:
        zustand.verluste_in_folge += 1
        zustand.letzte_war_spitze = False
        if (
            zustand.verluste_in_folge >= PING_VERLUST_SCHWELLE
            and not zustand.verlust_gemeldet
        ):
            zustand.verlust_gemeldet = True
            return [
                AbgeleitetesEreignis(
                    self._verlust_typ(ziel),
                    {"ziel": ziel, "verluste_in_folge": zustand.verluste_in_folge},
                )
            ]
        return []

    def _pruefe_antwort(
        self, ziel: str, zustand: _ZielZustand, zeit_s: float, rtt_ms: float
    ) -> list[AbgeleitetesEreignis]:
        zustand.verluste_in_folge = 0
        zustand.verlust_gemeldet = False
        verlauf = zustand.rtt_verlauf
        grenze = zeit_s - LATENZ_MEDIAN_FENSTER_S
        verlauf[:] = [(t, r) for t, r in verlauf if t >= grenze]
        ereignisse: list[AbgeleitetesEreignis] = []
        if len(verlauf) >= LATENZ_MIN_STICHPROBEN:
            median = statistics.median(r for _, r in verlauf)
            ist_spitze = rtt_ms > LATENZ_FAKTOR * median
            if ist_spitze and not zustand.letzte_war_spitze:
                ereignisse.append(
                    AbgeleitetesEreignis(
                        EreignisTyp.LATENZSPITZE,
                        {
                            "ziel": ziel,
                            "rtt_ms": rtt_ms,
                            "median_ms": median,
                        },
                    )
                )
            zustand.letzte_war_spitze = ist_spitze
        # Spitzen fliessen nicht in den Median ein, sonst hebt sich die
        # Referenz bei anhaltender Stoerung selbst an.
        if not zustand.letzte_war_spitze:
            verlauf.append((zeit_s, rtt_ms))
        return ereignisse
