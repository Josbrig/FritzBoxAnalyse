"""Korrelation und Verdikt (Docs/KONZEPT.md §5.5).

Reine Logik ohne IO: nimmt Vorfall-Marker und Leitungs-Ereignisse
entgegen (Typen aus :mod:`fritzboxanalyse.speicher`), liefert je
Vorfall-Marker ein :class:`EinzelVerdikt` und aggregiert alle zu einem
:class:`GesamtVerdikt`.

**Implementierungsentscheidung** (im Konzept nicht explizit
spezifiziert): Treffen im ±120-s-Fenster mehrere Befundarten gleichzeitig
zu, entscheidet die Reihenfolge der Tabelle in §5.5 — Resync/Reconnect vor
Fehler-Burst vor Ping-Verlust-WAN vor Ping-Verlust-LAN.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Final

from fritzboxanalyse.speicher import Ereignis, EreignisTyp, Messung

__all__ = [
    "HANDLUNGSEMPFEHLUNG_SCHWELLE",
    "KORRELATIONSFENSTER_S",
    "TREIBER_AUSSETZER_FENSTER_S",
    "Ampel",
    "EinzelVerdikt",
    "GesamtVerdikt",
    "korrelieren",
    "treiber_aussetzer_korrelieren",
]

KORRELATIONSFENSTER_S: Final[float] = 120.0
"""Zeitfenster um einen Vorfall-Marker, in dem Leitungs-Ereignisse zaehlen."""

HANDLUNGSEMPFEHLUNG_SCHWELLE: Final[int] = 3
"""Ab so vielen gleichlautenden Einzel-Verdikten gibt es eine konkrete
Handlungsempfehlung (KONZEPT.md §5.5)."""

_STOERUNGS_TYPEN: Final[frozenset[EreignisTyp]] = frozenset(
    {EreignisTyp.STOERUNG_MANUELL, EreignisTyp.STOERUNG_VERMUTET}
)


class Ampel(StrEnum):
    """Verdikt-Farbe nach KONZEPT.md §5.5."""

    ROT = "rot"
    GELB = "gelb"
    GRUEN = "gruen"


@dataclass(frozen=True, slots=True)
class EinzelVerdikt:
    """Verdikt für einen einzelnen Vorfall-Marker.

    ``ausschlaggebend`` ist das Leitungs-Ereignis, das die Einstufung
    bestimmt hat (``None`` bei „Leitung war stabil" — dort gibt es
    keins). Transportiert dessen Rohdetails (z. B. Uptime-Vorher/Nachher
    bei einem Reconnect) für den versierten Leser des Berichts.
    """

    vorfall_ts: str
    ampel: Ampel
    bezeichnung: str
    klartext: str
    ausschlaggebend: Ereignis | None = None


@dataclass(frozen=True, slots=True)
class GesamtVerdikt:
    """Aggregation aller Einzel-Verdikte eines Auswertungszeitraums."""

    einzelverdikte: tuple[EinzelVerdikt, ...]
    mehrheitsbild: Ampel | None
    handlungsempfehlung: str | None


# Tabellenreihenfolge aus KONZEPT.md §5.5 = Prioritaet bei Mehrfachtreffern.
_REGEL_NACH_SCHLUESSEL: Final[dict[str, tuple[Ampel, str, str]]] = {
    "leitung_provider": (
        Ampel.ROT,
        "Leitung/Provider",
        "Deine Internetverbindung ist genau in diesem Moment abgerissen."
        " Das ist ein Fall für deinen Internetanbieter.",
    ),
    "leitung_grenzwertig": (
        Ampel.GELB,
        "Leitung grenzwertig",
        "Die Leitung hatte Übertragungsfehler, brach aber nicht ganz ab.",
    ),
    "provider_netz": (
        Ampel.GELB,
        "Provider-Netz",
        "Deine FritzBox war erreichbar, das Internet dahinter kurz nicht.",
    ),
    "heimnetz": (
        Ampel.GELB,
        "Heimnetz",
        "Dein PC hat kurz die FritzBox nicht erreicht – WLAN/Kabel im"
        " Haus prüfen.",
    ),
    "leitung_stabil": (
        Ampel.GRUEN,
        "Leitung war stabil",
        "Die Verbindung war zu diesem Zeitpunkt nachweislich in Ordnung."
        " Die Ursache liegt außerhalb der eigenen Leitung (NAT oder"
        " Gegenstelle) – dieser Bericht belegt das gegenüber Dritten.",
    ),
}


def _als_datetime(ts: str) -> datetime:
    wert = datetime.fromisoformat(ts)
    return wert if wert.tzinfo is not None else wert.replace(tzinfo=UTC)


def _im_fenster(vorfall_ts: datetime, ereignis_ts: str) -> bool:
    abstand = abs((vorfall_ts - _als_datetime(ereignis_ts)).total_seconds())
    return abstand <= KORRELATIONSFENSTER_S


_TYPEN_JE_SCHLUESSEL: Final[dict[str, frozenset[EreignisTyp]]] = {
    "leitung_provider": frozenset({EreignisTyp.RESYNC, EreignisTyp.RECONNECT}),
    "leitung_grenzwertig": frozenset({EreignisTyp.FEHLERBURST}),
    "provider_netz": frozenset({EreignisTyp.PING_VERLUST_WAN}),
    "heimnetz": frozenset({EreignisTyp.PING_VERLUST_LAN}),
}


def _zeitabstand_s(vorfall_zeit: datetime, ereignis: Ereignis) -> float:
    return abs((vorfall_zeit - _als_datetime(ereignis.ts)).total_seconds())


def _naechstes(
    vorfall_zeit: datetime, kandidaten: list[Ereignis]
) -> Ereignis | None:
    """Das zeitlich naechste Ereignis zum Vorfall-Zeitpunkt (fuer die
    Berichtsanzeige als 'ausschlaggebendes Ereignis')."""
    if not kandidaten:
        return None
    return min(kandidaten, key=lambda e: _zeitabstand_s(vorfall_zeit, e))


_SCHLUESSEL_PRIORITAET: Final[tuple[str, ...]] = (
    "leitung_provider",
    "leitung_grenzwertig",
    "provider_netz",
    "heimnetz",
)


def _einzelverdikt(
    vorfall_ts: str, vorfall_zeit: datetime, fenster: list[Ereignis]
) -> EinzelVerdikt:
    typen = {e.typ for e in fenster}
    for schluessel in _SCHLUESSEL_PRIORITAET:
        if typen & _TYPEN_JE_SCHLUESSEL[schluessel]:
            break
    else:
        schluessel = "leitung_stabil"
    ampel, bezeichnung, klartext = _REGEL_NACH_SCHLUESSEL[schluessel]
    passende_typen = _TYPEN_JE_SCHLUESSEL.get(schluessel, frozenset())
    kandidaten = [e for e in fenster if e.typ in passende_typen]
    ausschlaggebend = _naechstes(vorfall_zeit, kandidaten)
    return EinzelVerdikt(
        vorfall_ts=vorfall_ts,
        ampel=ampel,
        bezeichnung=bezeichnung,
        klartext=klartext,
        ausschlaggebend=ausschlaggebend,
    )


def korrelieren(ereignisse: list[Ereignis]) -> GesamtVerdikt:
    """Bildet Einzel- und Gesamt-Verdikt aus einer gemeinsamen Ereignisliste.

    ``ereignisse`` enthält sowohl Vorfall-Marker als auch Leitungs-Ereignisse
    (typischerweise das Ergebnis von
    ``Speicher.ereignisse_lesen`` für einen Auswertungszeitraum).
    """
    stoerungs_marker = [e for e in ereignisse if e.typ in _STOERUNGS_TYPEN]
    leitungs_ereignisse = [e for e in ereignisse if e.typ not in _STOERUNGS_TYPEN]

    einzelverdikte: list[EinzelVerdikt] = []
    for marker in sorted(stoerungs_marker, key=lambda e: e.ts):
        vorfall_zeit = _als_datetime(marker.ts)
        fenster = [
            e for e in leitungs_ereignisse if _im_fenster(vorfall_zeit, e.ts)
        ]
        einzelverdikte.append(_einzelverdikt(marker.ts, vorfall_zeit, fenster))

    mehrheitsbild = _mehrheitsbild(einzelverdikte)
    handlungsempfehlung = _handlungsempfehlung(einzelverdikte, leitungs_ereignisse)
    return GesamtVerdikt(
        einzelverdikte=tuple(einzelverdikte),
        mehrheitsbild=mehrheitsbild,
        handlungsempfehlung=handlungsempfehlung,
    )


def _mehrheitsbild(einzelverdikte: list[EinzelVerdikt]) -> Ampel | None:
    if not einzelverdikte:
        return None
    zaehler: dict[Ampel, int] = {}
    for v in einzelverdikte:
        zaehler[v.ampel] = zaehler.get(v.ampel, 0) + 1
    return max(zaehler, key=lambda a: zaehler[a])


_INTERLEAVING_HINWEIS_TEXT = (
    "Die Störabstandsmarge der Leitung war zeitweise grenzwertig niedrig."
    " Empfehlung: beim Provider eine höhere Fehlerkorrektur (Interleaving)"
    " für mehr Stabilität anfragen — das kostet etwas Latenz, verringert"
    " aber Aussetzer."
)
"""Handlungsempfehlung bei nachgewiesenem SNR-Einbruch (Ticket #90) --
richtet sich an den MENSCHEN (Anfrage beim Provider), das Tool selbst
aendert nie die FritzBox-Konfiguration (Leitplanke "reiner Lesezugriff",
KONZEPT.md §3.2)."""


def _handlungsempfehlung(
    einzelverdikte: list[EinzelVerdikt], leitungs_ereignisse: list[Ereignis]
) -> str | None:
    """Ermittelt die Handlungsempfehlung -- ``leitungs_ereignisse`` (Ticket
    #90) sind ALLE Leitungs-Ereignisse im Auswertungszeitraum (nicht nur
    die je Einzelverdikt "ausschlaggebenden"), da ``EreignisTyp.
    SNR_EINBRUCH`` in keinem der bestehenden ``_TYPEN_JE_SCHLUESSEL``-
    Schluessel vorkommt und deshalb nie als ``EinzelVerdikt.
    ausschlaggebend`` ausgewaehlt wuerde -- ohne den vollstaendigen
    Ereignisbestand koennte ein SNR-Einbruch hier nie erkannt werden,
    selbst wenn er tatsaechlich vorlag.

    Der Interleaving-Hinweis ist bewusst ADDITIV: er kann zusaetzlich zur
    regulaeren, haeufigkeitsbasierten Empfehlung erscheinen (beide
    Ursachen -- Leitungsproblem UND grenzwertige SNR-Marge -- koennen
    gleichzeitig zutreffen und sind fuer den Leser unabhaengig
    interessant), nicht als Ersatz dafuer.
    """
    empfehlung = _regulaere_handlungsempfehlung(einzelverdikte)
    if any(e.typ is EreignisTyp.SNR_EINBRUCH for e in leitungs_ereignisse):
        if empfehlung is None:
            return _INTERLEAVING_HINWEIS_TEXT
        return f"{empfehlung} {_INTERLEAVING_HINWEIS_TEXT}"
    return empfehlung


def _regulaere_handlungsempfehlung(einzelverdikte: list[EinzelVerdikt]) -> str | None:
    zaehler: dict[str, int] = {}
    for v in einzelverdikte:
        zaehler[v.bezeichnung] = zaehler.get(v.bezeichnung, 0) + 1
    haeufigste = max(zaehler.items(), key=lambda kv: kv[1], default=None)
    if haeufigste is None or haeufigste[1] < HANDLUNGSEMPFEHLUNG_SCHWELLE:
        return None
    bezeichnung, anzahl = haeufigste
    if bezeichnung in ("Leitung/Provider", "Leitung grenzwertig"):
        return (
            f"{anzahl}× deutete die Messung auf ein Leitungsproblem hin."
            " Empfehlung: Störungsmeldung beim Internetanbieter mit den"
            " gesammelten Ereigniszeiten einreichen."
        )
    if bezeichnung == "Leitung war stabil":
        return (
            f"{anzahl}× war die Leitung zum Zeitpunkt des Fehlers stabil."
            " Empfehlung: NAT-Typ, UPnP/Portfreigaben prüfen, ggf."
            " Dual-Stack beim Anbieter beantragen."
        )
    return None


TREIBER_AUSSETZER_FENSTER_S: Final[float] = 30.0
"""Zeitfenster, innerhalb dessen ein Windows-Netzwerkereignis und ein
NIC-Discard-Anstieg als DASSELBE Ereignis gelten (Ticket #88) -- deutlich
enger als ``KORRELATIONSFENSTER_S`` (120s), da hier beide Signale
Symptome desselben technischen Vorgangs sind (z. B. ein Treiber-Reset
loest sowohl das Windows-Event als auch verworfene Pakete quasi
gleichzeitig aus), nicht wie bei ``korrelieren()`` ein Vorfall-Marker,
der zeitversetzt zum eigentlichen Ereignis gesetzt werden kann."""

_NIC_DISCARD_METRIKEN: Final[frozenset[str]] = frozenset(
    {"nic_rx_discards_delta", "nic_tx_discards_delta"}
)


def treiber_aussetzer_korrelieren(
    ereignisse: list[Ereignis], messungen: list[Messung]
) -> list[dict[str, str | float]]:
    """Fuehrt Windows-Netzwerkereignisse (Ticket B.2/#76) und NIC-Discard-
    Anstiege (Ticket A.6/#72) zusammen (Ticket #88) -- reine
    Interpretationsschicht, KEIN neuer Poll: sind beide Signale INNERHALB
    von :data:`TREIBER_AUSSETZER_FENSTER_S` gleichzeitig auffaellig, ist
    das ein starkes Indiz fuer eine Treiber-/Firmware-Ursache statt eines
    Leitungsproblems -- beide Quellen liegen komplett auf der PC-Seite,
    ein reines Leitungsproblem wuerde keinen NIC-Discard-Anstieg auf dem
    Mess-PC selbst ausloesen.

    ``ereignisse`` enthaelt (typischerweise das Ergebnis von
    ``Speicher.ereignisse_lesen``) auch andere Ereignistypen -- nur
    ``EreignisTyp.WINDOWS_NETZWERK_EVENT`` wird beruecksichtigt.
    ``messungen`` enthaelt (typischerweise das Ergebnis von
    ``Speicher.messungen_lesen``) auch andere Metriken -- nur
    ``nic_rx_discards_delta``/``nic_tx_discards_delta`` werden
    beruecksichtigt (das Delta-Speichermuster aus Ticket #72 schreibt
    ohnehin nur bei einem tatsaechlichen Anstieg einen Messwert, jeder
    vorhandene Messwert ist damit bereits eine "Spitze").

    Gibt eine Liste von Fundstellen zurueck (kein Ersatz fuer die
    Bericht-Integration, die ist ein separates, spaeteres Ticket), je
    Fundstelle mit Zeitstempeln und Delta-Wert beider Quellen.
    """
    windows_events = [
        e for e in ereignisse if e.typ is EreignisTyp.WINDOWS_NETZWERK_EVENT
    ]
    nic_spitzen = [m for m in messungen if m.metrik in _NIC_DISCARD_METRIKEN]

    funde: list[dict[str, str | float]] = []
    for event in windows_events:
        event_zeit = _als_datetime(event.ts)
        for spitze in nic_spitzen:
            abstand = abs(
                (event_zeit - _als_datetime(spitze.ts)).total_seconds()
            )
            if abstand <= TREIBER_AUSSETZER_FENSTER_S:
                funde.append(
                    {
                        "windows_event_ts": event.ts,
                        "nic_discard_ts": spitze.ts,
                        "nic_discard_metrik": spitze.metrik,
                        "nic_discard_wert": spitze.wert,
                        "abstand_s": abstand,
                    }
                )
    return funde
