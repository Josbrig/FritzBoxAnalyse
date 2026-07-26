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
from enum import StrEnum
from typing import Final

__all__ = [
    "SNR_MARGE_GRENZWERTIG_DB",
    "SNR_MARGE_KOMFORTABEL_DB",
    "SYNC_RATE_RESERVE_GRENZWERTIG_ANTEIL",
    "SYNC_RATE_RESERVE_KOMFORTABEL_ANTEIL",
    "DatenpfadBewertung",
    "Qualitaetsstufe",
    "SnrMargeBewertung",
    "SyncRateBewertung",
    "datenpfad_bewerten",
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
