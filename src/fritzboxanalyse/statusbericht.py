"""Ereignisunabhaengiger Status- und Empfehlungsbericht (Ticket #124, EPIC #120).

Eigenstaendiger, zweiter Berichtstyp NEBEN dem bestehenden Stoerungsbericht
(``bericht.py``) -- bewusst nicht als Erweiterung des Stoerungsberichts,
sondern als eigene Datei/Funktion, damit beide Berichtsarten (akute
Stoerungsdiagnose vs. praeventive Grundqualitaets-Einschaetzung) klar
getrennt bleiben und sich nicht vermischen (KONZEPT.md §1 vs. die neue
Fragestellung "wie ist die Leitung grundsaetzlich einzuschaetzen").

``erzeuge_statusbericht`` ist reine Funktion (kein IO), analog zu
``bericht.py::erzeuge_bericht``: nimmt die zuletzt bekannten Kennwerte und
den Fehlerzaehler-Verlauf entgegen, wertet sie ueber ``qualitaetsbewertung.py``
und ``qualitaetsempfehlung.py`` aus und liefert einen vollstaendigen
HTML-String. Das Dateischreiben (``schreibe_statusbericht``) ist eine
duenne, separate Funktion.
"""

import html
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from fritzboxanalyse.bericht import KI_KENNZEICHNUNG_HINWEIS, KI_KENNZEICHNUNG_META_TAGS
from fritzboxanalyse.qualitaetsbewertung import (
    DatenpfadBewertung,
    FehlerzaehlerTrendBewertung,
    Qualitaetsstufe,
    SnrMargeBewertung,
    SyncRateBewertung,
    datenpfad_bewerten,
    fehlerzaehler_trend_bewerten,
    snr_marge_bewerten,
    sync_rate_reserve_bewerten,
)
from fritzboxanalyse.qualitaetsempfehlung import (
    datenpfad_empfehlungstext,
    fehlerzaehler_trend_empfehlungstext,
    snr_marge_empfehlungstext,
    sync_rate_reserve_empfehlungstext,
)
from fritzboxanalyse.speicher import Messung

__all__ = [
    "StatusberichtDaten",
    "erzeuge_statusbericht",
    "schreibe_statusbericht",
]

_AMPEL_FARBEN: dict[Qualitaetsstufe, str] = {
    Qualitaetsstufe.GUT: "#2e7d32",
    Qualitaetsstufe.GRENZWERTIG: "#dbab09",
    Qualitaetsstufe.KRITISCH: "#c62828",
}


@dataclass(frozen=True, slots=True)
class StatusberichtDaten:
    """Eingabedaten fuer :func:`erzeuge_statusbericht`.

    ``snr_marge_down_db``/``snr_marge_up_db``: letzter bekannter Messwert
    (``None`` = nicht verfuegbar, z. B. Kabel-Anschluss ohne DSL-Service).
    ``rate_*_kbps``/``max_rate_*_kbps``: letzte bekannte Sync-Rate bzw.
    Maximalrate je Richtung. ``data_path``: letzter bekannter Latenzpfad.
    ``crc_werte``/``fec_werte``: vollstaendige chronologische Zeitreihe
    (fuer die Trend-Berechnung, nicht nur der letzte Wert).
    """

    snr_marge_down_db: float | None
    snr_marge_up_db: float | None
    rate_down_kbps: float | None
    max_rate_down_kbps: float | None
    rate_up_kbps: float | None
    max_rate_up_kbps: float | None
    data_path: str | None
    crc_werte: list[Messung]
    fec_werte: list[Messung]
    von_ts: str
    bis_ts: str


def _ampel_span(stufe: Qualitaetsstufe, text: str) -> str:
    farbe = _AMPEL_FARBEN[stufe]
    return f'<span style="color:{farbe}">{html.escape(text)}</span>'


def _snr_marge_abschnitt(
    richtung: str, marge_db: float | None
) -> tuple[str, SnrMargeBewertung | None]:
    if marge_db is None:
        return (
            f"<p>Stoerabstand-Marge {html.escape(richtung)}: nicht verfuegbar"
            " (z. B. bei einem Kabel-Anschluss ohne DSL).</p>",
            None,
        )
    bewertung = snr_marge_bewerten(marge_db)
    text = snr_marge_empfehlungstext(bewertung, richtung)
    return f"<p>{_ampel_span(bewertung.stufe, text)}</p>", bewertung


def _sync_rate_abschnitt(
    richtung: str, rate_kbps: float | None, max_rate_kbps: float | None
) -> tuple[str, SyncRateBewertung | None]:
    if rate_kbps is None or max_rate_kbps is None:
        return (
            f"<p>Sync-Rate-Reserve {html.escape(richtung)}: nicht"
            " verfuegbar.</p>",
            None,
        )
    bewertung = sync_rate_reserve_bewerten(rate_kbps, max_rate_kbps)
    text = f"{richtung}: {sync_rate_reserve_empfehlungstext(bewertung)}"
    return f"<p>{_ampel_span(bewertung.stufe, text)}</p>", bewertung


def _fehlerzaehler_abschnitt(
    crc_werte: list[Messung], fec_werte: list[Messung]
) -> tuple[str, FehlerzaehlerTrendBewertung]:
    bewertung = fehlerzaehler_trend_bewerten(crc_werte, fec_werte)
    text = fehlerzaehler_trend_empfehlungstext(bewertung)
    if not bewertung.genug_daten:
        return f"<p>{html.escape(text)}</p>", bewertung
    return f"<p>{_ampel_span(bewertung.stufe, text)}</p>", bewertung


def _datenpfad_abschnitt(data_path: str | None) -> str:
    bewertung: DatenpfadBewertung = datenpfad_bewerten(data_path)
    text = datenpfad_empfehlungstext(bewertung)
    return f"<p>{html.escape(text)}</p>"


def erzeuge_statusbericht(
    daten: StatusberichtDaten, erzeugt_am: str | None = None
) -> str:
    """Baut den vollstaendigen HTML-Status-/Empfehlungsbericht als String.

    Reine Funktion (kein IO). ``erzeugt_am`` ist ein UTC-ISO-Zeitstempel
    (Default: jetzt), analog zu ``bericht.py::erzeuge_bericht`` -- Anzeige
    erfolgt als Lokalzeit (konsistent mit Ticket #119).
    """
    erzeugt_am = erzeugt_am or datetime.now(UTC).isoformat(timespec="seconds")
    erzeugt_am_lokal = (
        datetime.fromisoformat(erzeugt_am).astimezone().strftime("%d.%m.%Y %H:%M:%S")
    )
    von_lokal = (
        datetime.fromisoformat(daten.von_ts).astimezone().strftime("%d.%m.%Y %H:%M")
    )
    bis_lokal = (
        datetime.fromisoformat(daten.bis_ts).astimezone().strftime("%d.%m.%Y %H:%M")
    )

    snr_down_html, _ = _snr_marge_abschnitt("Downstream", daten.snr_marge_down_db)
    snr_up_html, _ = _snr_marge_abschnitt("Upstream", daten.snr_marge_up_db)
    sync_down_html, _ = _sync_rate_abschnitt(
        "Downstream", daten.rate_down_kbps, daten.max_rate_down_kbps
    )
    sync_up_html, _ = _sync_rate_abschnitt(
        "Upstream", daten.rate_up_kbps, daten.max_rate_up_kbps
    )
    fehler_html, _ = _fehlerzaehler_abschnitt(daten.crc_werte, daten.fec_werte)
    datenpfad_html = _datenpfad_abschnitt(daten.data_path)

    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Status- und Qualitaetsbericht</title>
{KI_KENNZEICHNUNG_META_TAGS}
<style>
body {{ font-family: sans-serif; max-width: 800px; margin: 2em auto; color: #222; }}
h1 {{ font-size: 1.4em; }}
h2 {{ font-size: 1.1em; margin-top: 1.5em; }}
.kennzahlen {{ color: #555; font-size: 0.9em; margin: 0.3em 0 0.8em; }}
.ki-hinweis {{ background: #eef4ff; border: 1px solid #b8d0f0; border-radius: 4px;
  padding: 0.6em 0.9em; font-size: 0.9em; margin-bottom: 1em; }}
</style>
</head>
<body>
<div class="ki-hinweis">{html.escape(KI_KENNZEICHNUNG_HINWEIS)}</div>
<h1>Status- und Qualitaetsbericht</h1>
<p class="kennzahlen">Praeventive Einschaetzung -- unabhaengig davon, ob
gerade eine Stoerung vorliegt. Fuer die Diagnose eines konkreten
Verbindungsproblems siehe den separaten Leitungsbericht.</p>
<p>Erzeugt am {html.escape(erzeugt_am_lokal)}</p>
<p>Ausgewertet wurde der Zeitraum von {html.escape(von_lokal)} bis
{html.escape(bis_lokal)}.</p>

<h2>Stoerabstand-Marge (SNR)</h2>
{snr_down_html}
{snr_up_html}

<h2>Sync-Rate-Reserve</h2>
{sync_down_html}
{sync_up_html}

<h2>Fehlerzaehler-Trend (CRC/FEC)</h2>
{fehler_html}

<h2>Latenzpfad</h2>
{datenpfad_html}
</body>
</html>
"""


def schreibe_statusbericht(
    inhalt: str, ziel_verzeichnis: Path, jetzt: datetime | None = None
) -> Path:
    """Schreibt den Statusbericht als Datei; liefert den vollen Pfad.

    Eigener Dateiname-Praefix (``Statusbericht_``, im Unterschied zu
    ``Leitungsbericht_`` in ``bericht.py::schreibe_bericht``) -- beide
    Berichtsarten koennen so nebeneinander im selben Zielverzeichnis
    existieren, ohne sich gegenseitig zu ueberschreiben.
    """
    zeitpunkt = jetzt or datetime.now()
    dateiname = f"Statusbericht_{zeitpunkt.strftime('%Y-%m-%d')}.html"
    ziel_pfad = ziel_verzeichnis / dateiname
    ziel_pfad.write_text(inhalt, encoding="utf-8")
    return ziel_pfad
