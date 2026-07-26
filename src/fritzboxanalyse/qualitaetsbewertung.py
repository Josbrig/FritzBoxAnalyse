"""Ereignisunabhaengige Grundqualitaets-Bewertung der DSL-Leitung (EPIC #120).

Reine Logik ohne IO, analog zu ``korrelation.py``: nimmt bereits vom Tool
gelesene TR-064-Kennwerte entgegen und liefert eine mehrstufige Bewertung
(:class:`Qualitaetsstufe`) je Kennwert. GETRENNT von der ereignisgetriebenen
Verdikt-Logik in ``korrelation.py`` -- diese Bewertung beantwortet nicht "ist
gerade ein Vorfall aufgetreten", sondern "wie ist die Leitung grundsaetzlich
einzuschaetzen, unabhaengig von akuten Stoerungen" (Ticket #121, Anlass:
Rueckfrage zu den FritzBox-Menuepunkten Uebersicht/DSL/Statistik,
2026-07-26).

Die Schwellwerte sind KEINE frei gewaehlten Zahlen, sondern an oeffentlich
dokumentierten DSL-Praxisrichtwerten orientiert (siehe
:data:`SNR_MARGE_KOMFORTABEL_DB`/:data:`SNR_MARGE_GRENZWERTIG_DB` fuer die
Quellenangabe) sowie an der bereits im Projekt vorhandenen
``SNR_MARGE_KRITISCH_DB`` (``ereignisse.py``, Ticket #69) als unterer
Ankerpunkt -- beide Module fuehren den Wert bewusst unabhaengig (wie bei
``RECONNECT_BESTAETIGUNG_TOLERANZ_S`` in ``korrelation.py`` bereits so
gehandhabt), um keine IO-/Import-Abhaengigkeit zwischen den Bewertungsarten
einzufuehren.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from typing import Final

from fritzboxanalyse.speicher import Messung

__all__ = [
    "CRC_RATE_GRENZWERTIG_PRO_STUNDE",
    "CRC_RATE_KOMFORTABEL_PRO_STUNDE",
    "SNR_MARGE_GRENZWERTIG_DB",
    "SNR_MARGE_KOMFORTABEL_DB",
    "SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL",
    "SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL",
    "DatenpfadBewertung",
    "FehlerzaehlerTrendBewertung",
    "Qualitaetsstufe",
    "SnrMargeBewertung",
    "SyncRateBewertung",
    "datenpfad_bewerten",
    "fehlerzaehler_trend_bewerten",
    "snr_marge_bewerten",
    "sync_rate_reserve_bewerten",
]


class Qualitaetsstufe(StrEnum):
    """Mehrstufige Bewertung eines Kennwerts, unabhaengig von Ereignissen."""

    GUT = "gut"
    GRENZWERTIG = "grenzwertig"
    KRITISCH = "kritisch"


SNR_MARGE_KOMFORTABEL_DB: Final[float] = 10.0
"""Ab dieser Stoerabstand-Marge gilt die Leitung als komfortabel stabil.

Quelle (recherchiert 2026-07-26, oeffentlich dokumentierte DSL-Praxis-
Richtwerte): 10-15 dB gelten allgemein als "sehr stabil", 7-9 dB als
"grenzwertig, aber meist stabil", unter 6 dB als "kritisch" (siehe
router-tipps.de/dsl-abbrueche-durch-stoerabstand-erkennen sowie die
VDSL-spezifische Einordnung in der O2-Community-Hilfe, die 6 dB als
untere Grenze und 5 dB als bereits "grenzwertig" nennt). Der hier
verwendete GUT-Schwellwert (10 dB) liegt bewusst konservativ am unteren
Rand des "sehr stabil"-Bereichs."""

SNR_MARGE_GRENZWERTIG_DB: Final[float] = 6.0
"""Unterhalb dieser Marge gilt die Leitung als kritisch -- identisch mit
``SNR_MARGE_KRITISCH_DB`` in ``ereignisse.py`` (Ticket #69), dort bereits
denselben Praxisrichtwerten entnommen. Bewusst als eigener Wert gefuehrt
(kein Import aus ``ereignisse.py``), analog zum Muster in
``korrelation.py`` (``RECONNECT_BESTAETIGUNG_TOLERANZ_S``) -- keine
IO-/Modul-Kopplung zwischen den unabhaengigen Bewertungsarten."""

SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL: Final[float] = 0.9
"""Ab diesem Anteil (aktuelle Rate / maximal moegliche Rate) gilt die
Reserve als komfortabel -- die Leitung schoepft die vom DSLAM als moeglich
gemeldete Kapazitaet weitgehend aus."""

SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL: Final[float] = 0.7
"""Unterhalb dieses Anteils gilt die Luecke zur Maximalrate als
auffaellig gross -- OHNE dass daraus bereits eine Ursache (Leitungsproblem
vs. bewusste Providerdrosselung) abgeleitet wird (Gebot "Fakten"; siehe
:func:`sync_rate_reserve_bewerten`-Text)."""


@dataclass(frozen=True, slots=True)
class SnrMargeBewertung:
    """Bewertung der Stoerabstand-Marge fuer eine Richtung (Down/Up)."""

    marge_db: float
    stufe: Qualitaetsstufe


def snr_marge_bewerten(marge_db: float) -> SnrMargeBewertung:
    """Bewertet eine einzelne SNR-Marge (Downstream ODER Upstream).

    Reine Funktion: der Aufrufer entscheidet, ob Downstream und Upstream
    getrennt oder nur die schlechtere Richtung ausgewiesen wird.
    """
    if marge_db >= SNR_MARGE_KOMFORTABEL_DB:
        stufe = Qualitaetsstufe.GUT
    elif marge_db >= SNR_MARGE_GRENZWERTIG_DB:
        stufe = Qualitaetsstufe.GRENZWERTIG
    else:
        stufe = Qualitaetsstufe.KRITISCH
    return SnrMargeBewertung(marge_db=marge_db, stufe=stufe)


@dataclass(frozen=True, slots=True)
class SyncRateBewertung:
    """Bewertung der Sync-Rate-Reserve (aktuelle Rate vs. Maximalrate)."""

    rate_kbps: float
    max_rate_kbps: float
    anteil: float
    stufe: Qualitaetsstufe


def sync_rate_reserve_bewerten(
    rate_kbps: float, max_rate_kbps: float
) -> SyncRateBewertung:
    """Bewertet den Abstand der aktuellen Sync-Rate zur Maximalrate.

    ``max_rate_kbps`` <= 0 liefert KRITISCH nicht sinnvoll bewertbar --
    in diesem (in der Praxis nicht erwarteten) Fall wird defensiv GUT
    zurueckgegeben, da keine Aussage ueber eine fehlende/ungueltige
    Referenzgroesse getroffen werden kann, ohne einen Fehlalarm zu
    riskieren (Gebot "Fakten": kein Befund ohne belastbare Datenlage).
    """
    if max_rate_kbps <= 0:
        return SyncRateBewertung(
            rate_kbps=rate_kbps,
            max_rate_kbps=max_rate_kbps,
            anteil=1.0,
            stufe=Qualitaetsstufe.GUT,
        )
    anteil = rate_kbps / max_rate_kbps
    if anteil >= SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL:
        stufe = Qualitaetsstufe.GUT
    elif anteil >= SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL:
        stufe = Qualitaetsstufe.GRENZWERTIG
    else:
        stufe = Qualitaetsstufe.KRITISCH
    return SyncRateBewertung(
        rate_kbps=rate_kbps,
        max_rate_kbps=max_rate_kbps,
        anteil=anteil,
        stufe=stufe,
    )


@dataclass(frozen=True, slots=True)
class DatenpfadBewertung:
    """Reine Information zum Latenzpfad (Fast/Interleaved) -- KEINE
    Ampel-Bewertung, da eine bewusste Provider-Einstellung, kein
    Qualitaetsmangel (Methodenkatalog §5.1)."""

    data_path: str | None


def datenpfad_bewerten(data_path: str | None) -> DatenpfadBewertung:
    """Liefert den Latenzpfad unveraendert als reine Information.

    Eigene Funktion (statt den Rohwert direkt durchzureichen) fuer
    Konsistenz mit den anderen Bewertungsfunktionen dieses Moduls und als
    fester Erweiterungspunkt, falls kuenftig doch eine Einordnung noetig
    wird -- aktuell bewusst ohne Stufe.
    """
    return DatenpfadBewertung(data_path=data_path)


CRC_RATE_KOMFORTABEL_PRO_STUNDE: Final[float] = 600.0
"""Bis zu dieser CRC-Fehlerrate pro Stunde gilt die Leitung als
unauffaellig. Quelle (recherchiert 2026-07-26, oeffentlich dokumentierte
DSL-Praxiserfahrung): eine verbreitete Faustregel nennt bis zu 600
CRC-Fehler/Stunde (bzw. 10/Minute, 150/Viertelstunde) als unproblematisch
(siehe ip-phone-forum.de/threads/dsl-fehlerwerte-normal). FEC-Fehler
werden bewusst NICHT in dieselbe Ampel-Bewertung einbezogen -- sie werden
vom Modem korrigiert und koennen laut Praxisberichten auch auf stabilen
Leitungen (v. a. waehrend hoher Auslastung) in vierstelliger Zahl pro
Minute auftreten, ohne ein Leitungsproblem anzuzeigen; FEC dient hier nur
als separat ausgewiesener Fruehwarn-Hinweis (Methodenkatalog §5.2: FEC
steigt oft VOR CRC), nicht als eigene Ampel-Stufe."""

CRC_RATE_GRENZWERTIG_PRO_STUNDE: Final[float] = 3000.0
"""Oberhalb dieser CRC-Fehlerrate pro Stunde (das Fuenffache des
komfortablen Richtwerts) gilt der Trend als kritisch."""


@dataclass(frozen=True, slots=True)
class FehlerzaehlerTrendBewertung:
    """Bewertung des CRC-/FEC-Fehlerzaehler-Verlaufs ueber einen Zeitraum.

    ``crc_rate_pro_stunde``/``fec_rate_pro_stunde`` sind die aus dem
    ersten und letzten Zaehlerstand abgeleiteten Raten (kumulative
    Zaehler, siehe :func:`fehlerzaehler_trend_bewerten`). ``stufe`` bewertet
    ausschliesslich CRC (siehe Konstanten-Docstrings); ``fec_fruehwarnung``
    ist ``True``, wenn FEC bereits deutlich steigt, CRC aber noch
    unauffaellig ist -- ein moeglicher Vorbote laut Methodenkatalog §5.2,
    OHNE dass daraus schon eine KRITISCH-Einstufung folgt.
    """

    crc_rate_pro_stunde: float
    fec_rate_pro_stunde: float
    stufe: Qualitaetsstufe
    fec_fruehwarnung: bool
    genug_daten: bool


def _als_datetime(ts: str) -> datetime:
    wert = datetime.fromisoformat(ts)
    return wert if wert.tzinfo is not None else wert.replace(tzinfo=UTC)


def _rate_pro_stunde(werte: list[Messung]) -> float:
    """Liefert die Zuwachsrate/Stunde aus dem ersten und letzten Messwert.

    ``werte`` muss chronologisch sortiert sein (wie ``Speicher.
    messungen_lesen`` liefert). Ein negativer Zuwachs (z. B. durch einen
    Zaehler-Ruecksprung bei einem Resync innerhalb des Zeitraums) wird auf
    0 begrenzt, statt eine physikalisch unsinnige negative Rate zu liefern
    -- ein Resync selbst wird bereits ereignisgetrieben erkannt
    (``ereignisse.py``), diese Trend-Bewertung darf ihn nicht doppelt und
    verzerrend als "sinkende Fehlerrate" ausweisen.
    """
    start = _als_datetime(werte[0].ts)
    ende = _als_datetime(werte[-1].ts)
    stunden = (ende - start).total_seconds() / 3600.0
    if stunden <= 0:
        return 0.0
    zuwachs = max(werte[-1].wert - werte[0].wert, 0.0)
    return zuwachs / stunden


def fehlerzaehler_trend_bewerten(
    crc_werte: list[Messung], fec_werte: list[Messung]
) -> FehlerzaehlerTrendBewertung:
    """Bewertet den CRC-/FEC-Fehlerverlauf ueber den Aufzeichnungszeitraum.

    Bei zu duenner Datenlage (weniger als zwei Messwerte je Reihe) liefert
    das Ergebnis ``genug_daten=False`` statt einer verzerrten Bewertung --
    ein kurzer Aufzeichnungszeitraum soll nicht faelschlich als
    "unauffaellig" oder "kritisch" erscheinen (Gebot "Fakten"). Der
    Aufrufer MUSS ``genug_daten`` pruefen, bevor ``stufe`` angezeigt wird.
    """
    if len(crc_werte) < 2 or len(fec_werte) < 2:
        return FehlerzaehlerTrendBewertung(
            crc_rate_pro_stunde=0.0,
            fec_rate_pro_stunde=0.0,
            stufe=Qualitaetsstufe.GUT,
            fec_fruehwarnung=False,
            genug_daten=False,
        )
    crc_rate = _rate_pro_stunde(crc_werte)
    fec_rate = _rate_pro_stunde(fec_werte)
    if crc_rate >= CRC_RATE_GRENZWERTIG_PRO_STUNDE:
        stufe = Qualitaetsstufe.KRITISCH
    elif crc_rate >= CRC_RATE_KOMFORTABEL_PRO_STUNDE:
        stufe = Qualitaetsstufe.GRENZWERTIG
    else:
        stufe = Qualitaetsstufe.GUT
    fruehwarnung = (
        stufe == Qualitaetsstufe.GUT
        and fec_rate >= CRC_RATE_KOMFORTABEL_PRO_STUNDE
    )
    return FehlerzaehlerTrendBewertung(
        crc_rate_pro_stunde=crc_rate,
        fec_rate_pro_stunde=fec_rate,
        stufe=stufe,
        fec_fruehwarnung=fruehwarnung,
        genug_daten=True,
    )
