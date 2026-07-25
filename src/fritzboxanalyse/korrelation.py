"""Korrelation und Verdikt (Docs/KONZEPT.md §5.5).

Reine Logik ohne IO: nimmt Leitungs-Ereignisse und Vorfall-Marker entgegen
(Typen aus :mod:`fritzboxanalyse.speicher`) und liefert ein
:class:`GesamtVerdikt`.

**Ereignisgetrieben statt markergetrieben (Ticket #98, KONZEPT.md v2.11
§5.4/§5.5):** Die Bewertung geht von den Leitungs-Ereignissen selbst aus,
nicht mehr von Stoerungs-Markern. Jedes Leitungs-Ereignis, das keinem
bereits gebildeten Vorfall zuzuordnen ist, eroeffnet einen neuen Vorfall;
alle weiteren Leitungs-Ereignisse innerhalb von ``KORRELATIONSFENSTER_S``
um den Vorfall-Beginn gehoeren demselben Vorfall an (Buendelung -- ein
Ausfall soll nicht als mehrere separate Vorfaelle erscheinen, nur weil er
z. B. gleichzeitig einen Reconnect UND einen Ping-Verlust ausloest;
Vorgabe Joerg, 2026-07-25). Stoerungs-Marker (manuell wie automatisch)
fliessen NICHT mehr in Ampel oder Klartext ein -- sie werden separat
zurueckgegeben und dienen im Bericht (Ticket #100) nur als visuelle
Annotation.

Ereignisfreie Zeit erzeugt keine Vorfaelle und keine kuenstliche
Abschnittsbildung (KONZEPT.md §5.5) -- ein vollstaendig ereignisfreier
Auswertungszeitraum liefert eine leere ``einzelverdikte``-Tupel; die
Gesamtaussage "keine Auffaelligkeit" ist Sache der Berichtsschicht.

**Implementierungsentscheidung** (im Konzept nicht explizit
spezifiziert): Treffen innerhalb eines Vorfalls mehrere Befundarten
gleichzeitig zu, entscheidet die Reihenfolge der Tabelle in §5.5 —
Resync/Reconnect vor Fehler-Burst vor Ping-Verlust-WAN vor
Ping-Verlust-LAN.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from typing import Final

from fritzboxanalyse.speicher import Ereignis, EreignisTyp, Messung

__all__ = [
    "HANDLUNGSEMPFEHLUNG_SCHWELLE",
    "KORRELATIONSFENSTER_S",
    "RECONNECT_BESTAETIGUNG_TOLERANZ_S",
    "TREIBER_AUSSETZER_FENSTER_S",
    "Ampel",
    "EinzelVerdikt",
    "GesamtVerdikt",
    "korrelieren",
    "treiber_aussetzer_korrelieren",
]

KORRELATIONSFENSTER_S: Final[float] = 120.0
"""Maximaler Abstand zwischen zwei aufeinanderfolgenden Leitungs-
Ereignissen, damit sie noch demselben Vorfall zugerechnet werden (Ticket
#98). Vor v2.11: Zeitfenster um einen Vorfall-Marker."""

HANDLUNGSEMPFEHLUNG_SCHWELLE: Final[int] = 3
"""Ab so vielen gleichlautenden Einzel-Verdikten gibt es eine konkrete
Handlungsempfehlung (KONZEPT.md §5.5)."""

RECONNECT_BESTAETIGUNG_TOLERANZ_S: Final[float] = 10.0
"""Toleranz um den aus der FritzBox-Uptime zurueckgerechneten Abriss-
zeitpunkt, innerhalb derer ein Ping-Verlust als DEMSELBEN Ausfall
zugeordnet gilt (Ticket #99, KONZEPT.md §5.5 "Zuordnung Ping-Verlust ↔
bestaetigter Reconnect").

Bewusst KEIN gerätespezifisch kalibrierter Zeitschwellwert (waere von
FritzBox-Modell/Anschlussart/FritzOS-Version abhaengig und am
Zielanschluss ungueltig) -- entspricht stattdessen dem bekannten,
konstanten FritzBox-Poll-Intervall (``FRITZBOX_POLL_INTERVALL_S`` in
``monitor.py``, aktuell 10s): der Reconnect wird fruehestens beim
naechsten Poll bemerkt, ein Ping-Verlust kann also bis zu einem
Poll-Intervall VOR dem gemeldeten Reconnect-Zeitpunkt liegen und trotzdem
zu demselben, bereits laufenden Ausfall gehoeren. ``korrelation.py``
importiert die Konstante bewusst nicht aus ``monitor.py`` (keine IO-
Abhaengigkeit in der reinen Verdikt-Logik), daher als eigener Wert
gefuehrt -- bei einer Aenderung von ``FRITZBOX_POLL_INTERVALL_S`` ist
dieser Wert mitzuziehen."""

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
    """Verdikt für einen einzelnen, aus Leitungs-Ereignissen gebildeten
    Vorfall (Ticket #98 -- vor v2.11 war ``vorfall_ts`` ein Marker-
    Zeitstempel, jetzt der Zeitpunkt des ersten Ereignisses im Vorfall).

    ``ausschlaggebend`` ist das Leitungs-Ereignis, das die Einstufung
    bestimmt hat. Transportiert dessen Rohdetails (z. B. Uptime-Vorher/
    Nachher bei einem Reconnect) für den versierten Leser des Berichts.
    """

    vorfall_ts: str
    ampel: Ampel
    bezeichnung: str
    klartext: str
    ausschlaggebend: Ereignis | None = None


@dataclass(frozen=True, slots=True)
class GesamtVerdikt:
    """Aggregation aller Einzel-Verdikte eines Auswertungszeitraums.

    ``marker`` sind die Stoerungs-Marker (manuell/automatisch) des
    Zeitraums -- rein informativ fuer die Berichtsschicht (Ticket #100,
    visuelle Annotation), OHNE Einfluss auf ``einzelverdikte``,
    ``mehrheitsbild`` oder ``handlungsempfehlung``.
    """

    einzelverdikte: tuple[EinzelVerdikt, ...]
    mehrheitsbild: Ampel | None
    handlungsempfehlung: str | None
    marker: tuple[Ereignis, ...] = ()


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
"""Seit Ticket #98 erzeugt ``_einzelverdikt()`` den Schluessel
``"leitung_stabil"`` nicht mehr (jedes Cluster enthaelt per Aufbau
mindestens einen Treffer). Der Eintrag bleibt als Textbaustein fuer die
Gesamtaussage bei vollstaendig ereignisfreiem Zeitraum erhalten
(KONZEPT.md §5.5, Berichtsschicht -- Ticket #100)."""


def _als_datetime(ts: str) -> datetime:
    wert = datetime.fromisoformat(ts)
    return wert if wert.tzinfo is not None else wert.replace(tzinfo=UTC)


_TYPEN_JE_SCHLUESSEL: Final[dict[str, frozenset[EreignisTyp]]] = {
    "leitung_provider": frozenset({EreignisTyp.RESYNC, EreignisTyp.RECONNECT}),
    "leitung_grenzwertig": frozenset({EreignisTyp.FEHLERBURST}),
    "provider_netz": frozenset({EreignisTyp.PING_VERLUST_WAN}),
    "heimnetz": frozenset({EreignisTyp.PING_VERLUST_LAN}),
}

_ALLE_VORFALL_TYPEN: Final[frozenset[EreignisTyp]] = frozenset(
    typ for typen in _TYPEN_JE_SCHLUESSEL.values() for typ in typen
)


def _vorfall_cluster_bilden(
    leitungs_ereignisse: list[Ereignis],
) -> list[list[Ereignis]]:
    """Buendelt zeitlich nahe Leitungs-Ereignisse zu Vorfaellen (Ticket #98).

    Nur Ereignistypen aus :data:`_TYPEN_JE_SCHLUESSEL` eroeffnen oder
    erweitern einen Vorfall (z. B. SNR_EINBRUCH tut das nicht -- dafuer
    gibt es die separate Handlungsempfehlungs-Logik in
    :func:`_handlungsempfehlung`). Sortiert nach Zeit; ein Ereignis
    gehoert zum offenen Cluster, wenn es innerhalb von
    ``KORRELATIONSFENSTER_S`` nach dessen ZULETZT hinzugefuegtem Ereignis
    liegt (gleitendes Fenster, kein Fenster nur um den Cluster-Beginn --
    sonst koennte ein laenger andauernder Ausfall mit mehreren Nachbeben
    kuenstlich in mehrere Vorfaelle zerfallen).
    """
    relevante = sorted(
        (e for e in leitungs_ereignisse if e.typ in _ALLE_VORFALL_TYPEN),
        key=lambda e: e.ts,
    )
    cluster: list[list[Ereignis]] = []
    for ereignis in relevante:
        if cluster:
            letztes = _als_datetime(cluster[-1][-1].ts)
            abstand = (_als_datetime(ereignis.ts) - letztes).total_seconds()
            if abstand <= KORRELATIONSFENSTER_S:
                cluster[-1].append(ereignis)
                continue
        cluster.append([ereignis])
    return cluster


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

_PING_VERLUST_SCHLUESSEL: Final[frozenset[str]] = frozenset(
    {"provider_netz", "heimnetz"}
)

_VERDACHT_ANHANG: Final[str] = (
    " Eine Bestätigung durch die FritzBox selbst (Reconnect) liegt zu"
    " diesem Zeitpunkt nicht vor."
)


def _uptime_abriss_zeitpunkt(reconnect: Ereignis) -> datetime | None:
    """Rechnet den tatsaechlichen Verbindungsabriss aus der von der
    FritzBox gemeldeten Uptime zurueck (Ticket #99, KONZEPT.md §5.5):
    ``abriss_zeitpunkt = poll_zeitpunkt - uptime_nachher_s``.

    Liefert ``None``, wenn kein ``uptime_nachher_s`` vorliegt --
    ``_pruefe_reconnect()`` (ereignisse.py) setzt dieses Detail NUR beim
    Uptime-Ruecksprung, nicht bei einem allein per IP-Wechsel erkannten
    Reconnect. In diesem Fall ist keine Rueckrechnung moeglich (Fallback,
    KONZEPT.md §5.5)."""
    uptime_nachher_s = reconnect.details.get("uptime_nachher_s")
    if not isinstance(uptime_nachher_s, int | float):
        return None
    poll_zeitpunkt = _als_datetime(reconnect.ts)
    return poll_zeitpunkt - timedelta(seconds=uptime_nachher_s)


def _reconnect_bestaetigt_ping_verlust(
    ping_verlust_zeit: datetime, cluster: list[Ereignis]
) -> bool:
    """Prueft, ob ein Ping-Verlust zeitlich demselben Ausfall zuzuordnen
    ist wie ein RECONNECT im selben Cluster (Ticket #99) -- ueber den aus
    der FritzBox-Uptime zurueckgerechneten Abrisszeitpunkt, NICHT ueber
    einen kalibrierten Zeitschwellwert (KONZEPT.md §5.5). Ein RESYNC ohne
    zugehoerigen RECONNECT liefert keine Uptime und kann daher nie
    bestaetigen -- das ist der dokumentierte Fallback-Fall."""
    for ereignis in cluster:
        if ereignis.typ is not EreignisTyp.RECONNECT:
            continue
        abriss = _uptime_abriss_zeitpunkt(ereignis)
        if abriss is None:
            continue
        abstand = abs((ping_verlust_zeit - abriss).total_seconds())
        if abstand <= RECONNECT_BESTAETIGUNG_TOLERANZ_S:
            return True
    return False


def _einzelverdikt(cluster: list[Ereignis]) -> EinzelVerdikt:
    """Bildet das Verdikt fuer einen bereits gebuendelten Vorfall (Ticket
    #98). ``cluster`` ist nach Zeit sortiert und enthaelt mindestens ein
    Ereignis aus :data:`_ALLE_VORFALL_TYPEN`; ``vorfall_ts`` ist der
    Zeitpunkt des ersten Ereignisses im Cluster.

    Kausalitaetspruefung (Ticket #99): Ein Ping-Verlust bekommt den harten
    "leitung_provider"-Text nur, wenn ein RECONNECT im Cluster ihn ueber
    die zurueckgerechnete Uptime zeitlich bestaetigt -- nicht bereits
    deshalb, weil irgendein RESYNC/RECONNECT (auch ohne Uptime-Bezug oder
    zeitlich entfernt) im selben 120s-Cluster liegt. Ohne Bestaetigung
    bleibt es beim vorsichtigeren "(Verdacht)"-Text, selbst wenn ein
    Resync/Reconnect im Cluster vorhanden ist."""
    typen = {e.typ for e in cluster}
    for schluessel in _SCHLUESSEL_PRIORITAET:
        if typen & _TYPEN_JE_SCHLUESSEL[schluessel]:
            break
    else:  # pragma: no cover - cluster enthaelt laut Aufbau immer >=1 Treffer
        schluessel = "leitung_stabil"

    ping_kandidaten = [
        e
        for e in cluster
        if e.typ in (EreignisTyp.PING_VERLUST_WAN, EreignisTyp.PING_VERLUST_LAN)
    ]
    if schluessel == "leitung_provider" and ping_kandidaten:
        # Cluster enthaelt sowohl Resync/Reconnect ALS AUCH Ping-Verlust --
        # nur bei zeitlich bestaetigtem Zusammenhang hart bleiben, sonst
        # auf den Ping-Verlust-Befund zurueckfallen ("(Verdacht)"-Text).
        bestaetigt = any(
            _reconnect_bestaetigt_ping_verlust(_als_datetime(pv.ts), cluster)
            for pv in ping_kandidaten
        )
        if not bestaetigt:
            schluessel = (
                "provider_netz"
                if any(
                    e.typ is EreignisTyp.PING_VERLUST_WAN for e in ping_kandidaten
                )
                else "heimnetz"
            )

    ampel, bezeichnung, klartext = _REGEL_NACH_SCHLUESSEL[schluessel]
    if schluessel in _PING_VERLUST_SCHLUESSEL:
        klartext = f"{klartext}{_VERDACHT_ANHANG}"
        bezeichnung = f"{bezeichnung} (Verdacht)"
    passende_typen = _TYPEN_JE_SCHLUESSEL.get(schluessel, frozenset())
    vorfall_zeit = _als_datetime(cluster[0].ts)
    kandidaten = [e for e in cluster if e.typ in passende_typen]
    ausschlaggebend = _naechstes(vorfall_zeit, kandidaten)
    return EinzelVerdikt(
        vorfall_ts=cluster[0].ts,
        ampel=ampel,
        bezeichnung=bezeichnung,
        klartext=klartext,
        ausschlaggebend=ausschlaggebend,
    )


def korrelieren(ereignisse: list[Ereignis]) -> GesamtVerdikt:
    """Bildet Einzel- und Gesamt-Verdikt aus einer gemeinsamen Ereignisliste
    (Ticket #98, KONZEPT.md v2.11 §5.5) -- ereignisgetrieben: jeder aus
    zeitlich nahen Leitungs-Ereignissen gebuendelte Vorfall (siehe
    :func:`_vorfall_cluster_bilden`) erzeugt genau ein :class:`EinzelVerdikt`.
    Stoerungs-Marker beeinflussen das NICHT mehr, werden aber separat als
    ``GesamtVerdikt.marker`` zurueckgegeben (Annotation, Ticket #100).

    ``ereignisse`` enthält sowohl Vorfall-Marker als auch Leitungs-Ereignisse
    (typischerweise das Ergebnis von
    ``Speicher.ereignisse_lesen`` für einen Auswertungszeitraum).
    """
    marker = tuple(
        sorted((e for e in ereignisse if e.typ in _STOERUNGS_TYPEN), key=lambda e: e.ts)
    )
    leitungs_ereignisse = [e for e in ereignisse if e.typ not in _STOERUNGS_TYPEN]

    cluster = _vorfall_cluster_bilden(leitungs_ereignisse)
    einzelverdikte = [_einzelverdikt(c) for c in cluster]

    mehrheitsbild = _mehrheitsbild(einzelverdikte)
    handlungsempfehlung = _handlungsempfehlung(einzelverdikte, leitungs_ereignisse)
    return GesamtVerdikt(
        einzelverdikte=tuple(einzelverdikte),
        mehrheitsbild=mehrheitsbild,
        handlungsempfehlung=handlungsempfehlung,
        marker=marker,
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
