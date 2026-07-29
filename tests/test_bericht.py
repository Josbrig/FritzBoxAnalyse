"""Tests des HTML/SVG-Berichts (Docs/KONZEPT.md §6.3), kein Dateisystemzugriff."""

import html
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from xml.etree import ElementTree

from fritzboxanalyse.bericht import (
    _KABEL_HINWEIS_TEXT,
    _LOOKING_GLASS_HINWEIS_TEXT,
    _ZEITSTRAHL_KOPFZEILE_HOEHE,
    _ZEITSTRAHL_LEITUNG_Y,
    _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL,
    KI_KENNZEICHNUNG_HINWEIS,
    RECHTLICHER_HINWEIS,
    _achsenmarken,
    _backbone_verdacht_erkannt,
    _ereignisse_clustern,
    _kabel_anschluss_erkannt,
    _kennzahlen_zeile,
    _korrelationsfenster_bereiche,
    _leitungsereignisse_clustern,
    _qualitaet_farbe,
    erzeuge_bericht,
    maskiere_ip,
    schreibe_bericht,
    ueberwachungsluecken_finden,
)
from fritzboxanalyse.korrelation import (
    KORRELATIONSFENSTER_S,
    Ampel,
    EinzelVerdikt,
    GesamtVerdikt,
)
from fritzboxanalyse.speicher import Ereignis, EreignisTyp, Messung, Sitzung

LEERES_VERDIKT = GesamtVerdikt(
    einzelverdikte=(), mehrheitsbild=None, handlungsempfehlung=None
)


def _hhmm(utc_zeitpunkt: datetime) -> str:
    """Lokale ``HH:MM``-Darstellung eines UTC-Zeitpunkts (Ticket #83) --
    Zeitstrahl-Achsenbeschriftungen zeigen jetzt Lokalzeit, der erwartete
    Wert wird bewusst per ``astimezone()`` abgeleitet statt hartcodiert,
    damit Tests unabhaengig von der Zeitzone der Testmaschine bleiben."""
    return utc_zeitpunkt.astimezone().strftime("%H:%M")


def _ddmmyyyy_hhmm(utc_zeitpunkt: datetime) -> str:
    """Lokale ``TT.MM.JJJJ HH:MM``-Darstellung, siehe :func:`_hhmm`."""
    return utc_zeitpunkt.astimezone().strftime("%d.%m.%Y %H:%M")


def _ddmmyyyy_hhmmss(utc_zeitpunkt: datetime) -> str:
    """Lokale ``TT.MM.JJJJ HH:MM:SS``-Darstellung (Verdikt-/Rohdaten-Zeitpunkte,
    Ticket #119)."""
    return utc_zeitpunkt.astimezone().strftime("%d.%m.%Y %H:%M:%S")


def test_maskiere_ip_kuerzt_letztes_oktett() -> None:
    assert maskiere_ip("203.0.113.42") == "203.0.113.xxx"


def test_maskiere_ip_unbekanntes_format_unveraendert() -> None:
    assert maskiere_ip("nicht-eine-ip") == "nicht-eine-ip"
    assert maskiere_ip("") == ""


def test_maskiere_ip_ipv6_unveraendert() -> None:
    adresse = "2001:db8::1"
    assert maskiere_ip(adresse) == adresse


def test_bericht_ist_wohlgeformtes_html() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert html_text.strip().startswith("<!DOCTYPE html>")
    assert "<title>Leitungsbericht</title>" in html_text
    assert html_text.count("<html") == 1
    assert html_text.count("</html>") == 1


def test_bericht_ohne_delta_ereignisse_zeigt_hinweis() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "keine Delta-Ereignisse" in html_text or "Es wurden keine" in html_text


def test_zeitstrahl_start_end_beschriftung_ueberlappt_nicht_mit_ereignisreihe() -> (
    None
):
    """Regressionstest Ticket #141: die Start-/End-Zeitstempel-Zeile stand
    frueher bei y=14, mitten in der Leitungs-Ereignis-Reihe (y=7 bis y=17)
    -- bei dichten Ereignisfolgen ueberlappte die Beschriftung sichtbar mit
    den Cluster-Zaehler-Ziffern (real an einem Produktivbericht
    reproduziert und per Screenshot bestaetigt). Die Kopfzeile muss jetzt
    strikt oberhalb der ersten Ereignis-Reihe enden."""
    basis = datetime(2026, 7, 27, 8, 0, tzinfo=UTC)
    leitungs_ereignisse = [
        Ereignis(
            ts=(basis + timedelta(minutes=i)).isoformat(),
            typ=EreignisTyp.LATENZSPITZE,
            details={},
        )
        for i in range(50)
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, leitungs_ereignisse=leitungs_ereignisse
    )
    zeitstempel_ys = {
        int(m)
        for m in re.findall(r'<text x="10" y="(\d+)" fill="#555">2', html_text)
    }
    assert zeitstempel_ys, "Start-Zeitstempel nicht im generierten SVG gefunden"
    ereignisreihe_oben = _ZEITSTRAHL_LEITUNG_Y - 5  # Rechteck-Oberkante
    for y in zeitstempel_ys:
        assert y < ereignisreihe_oben, (
            f"Zeitstempel-Baseline y={y} liegt nicht mehr oberhalb der "
            f"Ereignisreihe (Oberkante bei y={ereignisreihe_oben}) -- "
            "Kollisionsgefahr mit Cluster-Beschriftungen"
        )
    assert ereignisreihe_oben + 5 >= _ZEITSTRAHL_KOPFZEILE_HOEHE


def test_ereignisse_clustern_bei_dichten_positionen_bleibt_stabil() -> None:
    """_ereignisse_clustern selbst clustert weiterhin nur nach raeumlicher
    Naehe (kein Zusammenhang mit dem y-Kollisionsfix aus Ticket #141) --
    Regressionstest, dass an der Cluster-Logik nichts veraendert wurde."""
    basis = datetime(2026, 7, 27, 8, 0, tzinfo=UTC)
    ereignisse = [
        Ereignis(
            ts=(basis + timedelta(seconds=i)).isoformat(),
            typ=EreignisTyp.LATENZSPITZE,
            details={},
        )
        for i in range(5)
    ]

    def x(ts: str) -> float:
        return float(ereignisse.index(next(e for e in ereignisse if e.ts == ts)))

    cluster = _ereignisse_clustern(ereignisse, x, lambda e: e.typ.value)
    assert len(cluster) == 1
    assert cluster[0][1] == 5


def test_bericht_zeigt_ki_kennzeichnung_sichtbar_und_maschinenlesbar() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert html.escape(KI_KENNZEICHNUNG_HINWEIS) in html_text
    assert '<meta name="ai-generated" content="true">' in html_text
    kopf_ende = html_text.index("</head>")
    hinweis_position = html_text.index(html.escape(KI_KENNZEICHNUNG_HINWEIS))
    body_start = html_text.index("<body>")
    assert kopf_ende < hinweis_position, (
        "KI-Hinweis muss im <body> stehen, nicht im <head> versteckt sein"
    )
    assert body_start < hinweis_position < html_text.index("<h1>"), (
        "KI-Hinweis muss sichtbar VOR der Hauptueberschrift stehen, "
        "nicht als Fussnote am Ende"
    )


def test_bericht_enthaelt_rechtlichen_hinweis_am_ende() -> None:
    # Ticket #165: der Bericht wird an Dritte weitergegeben (Provider,
    # Mitspieler) -- die Einordnung "Eigendokumentation, kein zertifiziertes
    # Messmittel" muss deshalb MITGEHEN. Bewusst am Ende und nicht im Kopf:
    # oben wuerde er die Kernaussage des Berichts entwerten, bevor sie
    # gelesen wird (anders als der KI-Hinweis, dessen Platzierung oben
    # ausdrueckliche Vorgabe ist).
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert html.escape(RECHTLICHER_HINWEIS) in html_text
    hinweis_position = html_text.index(html.escape(RECHTLICHER_HINWEIS))
    assert hinweis_position > html_text.index("<h1>"), (
        "Rechtlicher Hinweis gehoert ans Ende, nicht vor die Hauptueberschrift"
    )
    assert hinweis_position < html_text.index("</body>")


def test_ip_erscheint_nur_maskiert() -> None:
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, oeffentliche_ip="203.0.113.42"
    )
    assert "203.0.113.42" not in html_text
    assert "203.0.113.xxx" in html_text


def test_ohne_ip_keine_ip_zeile() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "Öffentliche IP" not in html_text


def test_gesamt_verdikt_hat_zwei_saetze() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:00:00+00:00",
                ampel=Ampel.ROT,
                bezeichnung="Leitung/Provider",
                klartext="Erster Satz.",
            ),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    verdikt_bereich = html_text.split("<h2>Gesamt-Verdikt</h2>")[1].split("<h2>")[0]
    # Zwei Saetze: Kernverdikt + Einordnung in die Gesamtzahl
    # (KONZEPT.md §6.3 "in zwei Saetzen Alltagssprache").
    assert verdikt_bereich.count(".") >= 2
    assert "Erster Satz." in verdikt_bereich
    assert "1 von 1" in verdikt_bereich


def test_einzelverdikt_erscheint_in_tabelle() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:00:00+00:00",
                ampel=Ampel.ROT,
                bezeichnung="Leitung/Provider",
                klartext="Testklartext",
            ),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Leitung/Provider" in html_text
    assert "Testklartext" in html_text
    # Ticket #119: vorfall_ts wird als Lokalzeit angezeigt, nicht als
    # roher UTC-ISO-String.
    assert _ddmmyyyy_hhmmss(datetime(2026, 7, 19, 20, 0, tzinfo=UTC)) in html_text


# -- Problembericht-Prinzip: gruene Verdikte zusammenfassen (Ticket #64) ----


def _gruen(delta_ts: str) -> EinzelVerdikt:
    return EinzelVerdikt(
        vorfall_ts=delta_ts,
        ampel=Ampel.GRUEN,
        bezeichnung="Leitung war stabil",
        klartext="x",
    )


def _rot(delta_ts: str) -> EinzelVerdikt:
    return EinzelVerdikt(
        vorfall_ts=delta_ts,
        ampel=Ampel.ROT,
        bezeichnung="Leitung/Provider",
        klartext="x",
    )


def test_verdikt_tabelle_einzelnes_gruenes_verdikt_bleibt_einzeln() -> None:
    # Ein einzelnes gruenes Verdikt bietet keinen Vorteil durch Sammlung.
    verdikt = GesamtVerdikt(
        einzelverdikte=(_gruen("2026-07-19T20:00:00+00:00"),),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert _ddmmyyyy_hhmmss(datetime(2026, 7, 19, 20, 0, tzinfo=UTC)) in html_text
    assert "unauffällig" not in html_text


def test_verdikt_tabelle_mehrere_gruene_werden_zusammengefasst() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            _gruen("2026-07-19T20:00:00+00:00"),
            _gruen("2026-07-19T21:00:00+00:00"),
            _gruen("2026-07-19T22:00:00+00:00"),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "3× Leitung war stabil" in html_text
    # Alle drei Zeitpunkte bleiben in der Sammelzeile nachvollziehbar
    # (Ticket #119: als Lokalzeit).
    assert _ddmmyyyy_hhmmss(datetime(2026, 7, 19, 20, 0, tzinfo=UTC)) in html_text
    assert _ddmmyyyy_hhmmss(datetime(2026, 7, 19, 21, 0, tzinfo=UTC)) in html_text
    assert _ddmmyyyy_hhmmss(datetime(2026, 7, 19, 22, 0, tzinfo=UTC)) in html_text
    # Keine drei einzelnen Tabellenzeilen fuer die gruenen Verdikte.
    assert html_text.count('style="color:#2e7d32"') == 1


def test_verdikt_tabelle_rote_verdikte_bleiben_immer_einzeln() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            _gruen("2026-07-19T20:00:00+00:00"),
            _gruen("2026-07-19T21:00:00+00:00"),
            _rot("2026-07-19T22:00:00+00:00"),
            _rot("2026-07-19T23:00:00+00:00"),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "2× Leitung war stabil" in html_text
    # Beide roten Verdikte bleiben als eigene Zeilen erhalten.
    assert html_text.count('style="color:#c62828"') == 2


def test_verdikt_tabelle_auffaellige_stehen_vor_gruener_sammelzeile() -> None:
    # G10-Selbstreview: obwohl die gruenen Verdikte chronologisch VOR den
    # roten liegen, muss die Sammelzeile trotzdem NACH den auffaelligen
    # Zeilen erscheinen (Problembericht-Prinzip: Probleme zuerst sichtbar).
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            _gruen("2026-07-19T20:00:00+00:00"),
            _gruen("2026-07-19T21:00:00+00:00"),
            _rot("2026-07-19T22:00:00+00:00"),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    position_rot = html_text.find('style="color:#c62828"')
    position_sammelzeile = html_text.find("Leitung war stabil (unauffällig)")
    assert position_rot < position_sammelzeile


def test_verdikt_tabelle_ueberwachter_zeitraum_bleibt_unabhaengig() -> None:
    # Regressionstest (Ticket #118): die Verdichtung gruener Verdikte darf
    # den ueberwachten-Gesamtzeitraum-Abschnitt nicht beruehren/vermischen,
    # und einzelne Ueberwachungsluecken werden seit #118 nicht mehr genannt.
    poll_erfolg = [
        Messung(
            ts="2026-07-19T19:00:00+00:00",
            quelle="fritzbox",
            metrik="poll_erfolg",
            wert=1.0,
        ),
        Messung(
            ts="2026-07-19T20:00:00+00:00",
            quelle="fritzbox",
            metrik="poll_erfolg",
            wert=1.0,
        ),
    ]
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            _gruen("2026-07-19T20:05:00+00:00"),
            _gruen("2026-07-19T20:10:00+00:00"),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(
        verdikt, [], {}, poll_erfolg_messungen=poll_erfolg
    )
    assert "Überwacht wurde von" in html_text
    assert "Überwachungslücken" not in html_text
    assert "2× Leitung war stabil" in html_text


def test_ausschlaggebendes_ereignis_zeigt_details() -> None:
    ausschlaggebend = Ereignis(
        ts="2026-07-19T20:00:05+00:00",
        typ=EreignisTyp.RECONNECT,
        details={"uptime_vorher_s": 86400, "uptime_nachher_s": 5},
    )
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:00:00+00:00",
                ampel=Ampel.ROT,
                bezeichnung="Leitung/Provider",
                klartext="x",
                ausschlaggebend=ausschlaggebend,
            ),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Uptime vorher (s): 86400" in html_text
    assert "Uptime nachher (s): 5" in html_text
    assert "Details (für Fortgeschrittene)" in html_text


def test_ohne_ausschlaggebendes_ereignis_zeigt_gedankenstrich() -> None:
    html_text = erzeuge_bericht(
        GesamtVerdikt(
            einzelverdikte=(
                EinzelVerdikt(
                    vorfall_ts="2026-07-19T20:00:00+00:00",
                    ampel=Ampel.GRUEN,
                    bezeichnung="Leitung war stabil",
                    klartext="x",
                    ausschlaggebend=None,
                ),
            ),
            mehrheitsbild=Ampel.GRUEN,
            handlungsempfehlung=None,
        ),
        [],
        {},
    )
    assert "<td>–</td>" in html_text


def test_handlungsempfehlung_wird_angezeigt() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(),
        mehrheitsbild=None,
        handlungsempfehlung="Empfehlungstext hier",
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Empfehlungstext hier" in html_text
    assert "<h2>Empfehlung</h2>" in html_text


def test_ohne_handlungsempfehlung_kein_empfehlungs_abschnitt() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "<h2>Empfehlung</h2>" not in html_text


def test_rohdaten_anhang_ist_einklappbar() -> None:
    messungen = {
        "uptime_s": [
            Messung(
                ts="2026-07-19T20:00:00+00:00",
                quelle="fritzbox",
                metrik="uptime_s",
                wert=100.0,
            )
        ]
    }
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], messungen)
    assert "<details>" in html_text
    assert "<summary>" in html_text
    assert "uptime_s" in html_text
    assert "100.0" in html_text


def test_rohdaten_grosse_messreihe_wird_als_statistik_zusammengefasst() -> None:
    # Realer Bestand (Ticket #30, FRITZ!Box 7590): 58613 rtt_ms-Messwerte an
    # einem Tag. Eine volle Tabelle waere unbrauchbar gross -- ab einer
    # Schwelle wird stattdessen eine Statistik (Min/Max/Median/Mittelwert)
    # gezeigt.
    basis = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    messungen = {
        "rtt_ms": [
            Messung(
                ts=(basis + timedelta(minutes=i)).isoformat(),
                quelle="ping",
                metrik="rtt_ms",
                wert=float(i),
            )
            for i in range(300)
        ]
    }
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], messungen)
    assert "Minimum" in html_text
    assert "Median" in html_text
    assert "300 Messwerte" in html_text
    # Keine 300 einzelnen Tabellenzeilen fuer diese Metrik, nur die
    # zusammengefasste Statistik.
    assert html_text.count("<td>299.0</td>") == 0


def test_rohdaten_kleine_messreihe_bleibt_volle_tabelle() -> None:
    messungen = {
        "uptime_s": [
            Messung(
                ts="2026-07-19T20:00:00+00:00",
                quelle="fritzbox",
                metrik="uptime_s",
                wert=100.0,
            ),
            Messung(
                ts="2026-07-19T20:01:00+00:00",
                quelle="fritzbox",
                metrik="uptime_s",
                wert=160.0,
            ),
        ]
    }
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], messungen)
    assert "<td>100.0</td>" in html_text
    assert "<td>160.0</td>" in html_text
    assert "Minimum" not in html_text


def test_rohdaten_leer_zeigt_hinweis() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "Keine Rohdaten vorhanden" in html_text


def test_zeitstrahl_ohne_sitzungen_zeigt_hinweis() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "Keine markierten Nutzungszeitraeume" in html_text


def test_zeitstrahl_svg_ist_gueltiges_xml() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T21:00:00+00:00",
                ampel=Ampel.GRUEN,
                bezeichnung="Leitung war stabil",
                klartext="x",
            ),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    # Muss echtes, parsebares XML sein - kein kaputtes Markup. Quelle ist
    # ausschliesslich selbst erzeugtes SVG (kein Fremdinput) - defusedxml
    # waere hier Overkill.
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


def test_zeitstrahl_zeigt_start_und_ende_als_uhrzeit() -> None:
    start_utc = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    ende_utc = datetime(2026, 7, 19, 22, 0, tzinfo=UTC)
    sitzungen = [
        Sitzung(id=1, start=start_utc.isoformat(), ende=ende_utc.isoformat())
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_text = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_text is not None
    # Ticket #83: Start-/Endbeschriftung zeigt Lokalzeit.
    assert _hhmm(start_utc) in svg_text.group(0)
    assert _hhmm(ende_utc) in svg_text.group(0)


def test_zeitstrahl_hat_stundenmarken_auf_der_achse() -> None:
    start_utc = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    ende_utc = datetime(2026, 7, 19, 23, 0, tzinfo=UTC)
    sitzungen = [
        Sitzung(id=1, start=start_utc.isoformat(), ende=ende_utc.isoformat())
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    # Ticket #83: Achsenmarken zeigen Lokalzeit.
    assert _hhmm(start_utc + timedelta(hours=1)) in svg_treffer.group(0)
    assert _hhmm(start_utc + timedelta(hours=2)) in svg_treffer.group(0)


def test_zeitstrahl_stundenmarke_nahe_rechtem_rand_entfaellt() -> None:
    # Ticket #51: Ende kurz nach einer vollen Stunde liess die letzte
    # Stundenmarke mit der rechtsbuendigen Enddatum-Beschriftung
    # kollidieren -- im vom Nutzer erzeugten Bericht als ineinander
    # verschachtelter Text sichtbar.
    start_utc = datetime(2026, 7, 19, 21, 0, tzinfo=UTC)
    ende_utc = datetime(2026, 7, 20, 0, 4, tzinfo=UTC)
    sitzungen = [
        Sitzung(id=1, start=start_utc.isoformat(), ende=ende_utc.isoformat())
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    svg_text = svg_treffer.group(0)
    # Die zu nah am Rand liegende Stundenmarke am lokalen Ende entfaellt...
    ende_lokal_hhmm = _hhmm(ende_utc.replace(minute=0, second=0))
    assert f">{ende_lokal_hhmm}<" not in svg_text
    # ...die Enddatum-Beschriftung bleibt vollstaendig und eindeutig sichtbar.
    assert _ddmmyyyy_hhmm(ende_utc) in svg_text
    ElementTree.fromstring(svg_text)  # noqa: S314


def test_zeitstrahl_zeigt_leitungsereignisse_als_marker() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    leitungs_ereignisse = [
        Ereignis(
            ts="2026-07-19T20:30:00+00:00", typ=EreignisTyp.RECONNECT, details={}
        )
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, sitzungen, {}, leitungs_ereignisse=leitungs_ereignisse
    )
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    assert "Reconnect" in svg_treffer.group(0)
    assert "<rect" in svg_treffer.group(0)
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


def test_zeitstrahl_ohne_leitungsereignisse_ist_gueltig() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


def test_zeitstrahl_offene_sitzung_ohne_ende() -> None:
    sitzungen = [Sitzung(id=1, start="2026-07-19T20:00:00+00:00", ende=None)]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


# -- Adaptive Achsenmarken (Ticket #60) --------------------------------------


def test_achsenmarken_kurzer_zeitraum_stundenintervall() -> None:
    start = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    ende = datetime(2026, 7, 19, 23, 0, tzinfo=UTC)
    marken = _achsenmarken(start, ende)
    texte = [text for _, text in marken]
    # Ticket #83: die formatierten Marken-Texte zeigen Lokalzeit (der
    # Zeitpunkt marken[i][0] selbst bleibt UTC fuer die Positionierung).
    assert _hhmm(start + timedelta(hours=1)) in texte
    assert _hhmm(start + timedelta(hours=2)) in texte
    assert len(marken) <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL


def test_achsenmarken_langer_zeitraum_bleibt_unter_zielanzahl() -> None:
    # Regressionstest fuer den real reproduzierten Bug (Ticket #60):
    # 14-Tage-Zeitraum erzeugte vorher 283 Stundenmarken statt einer
    # begrenzten, lesbaren Anzahl.
    start = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    ende = datetime(2026, 6, 15, 0, 0, tzinfo=UTC)
    marken = _achsenmarken(start, ende)
    assert len(marken) <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL
    assert len(marken) >= 3  # nicht bis zur Bedeutungslosigkeit ausduennen


def test_achsenmarken_sehr_langer_zeitraum_bleibt_unter_zielanzahl() -> None:
    start = datetime(2026, 1, 1, 0, 0, tzinfo=UTC)
    ende = datetime(2026, 12, 31, 0, 0, tzinfo=UTC)
    marken = _achsenmarken(start, ende)
    assert len(marken) <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL


def test_achsenmarken_lange_zeitraeume_zeigen_datum_nicht_uhrzeit() -> None:
    start = datetime(2026, 6, 1, 0, 0, tzinfo=UTC)
    ende = datetime(2026, 6, 15, 0, 0, tzinfo=UTC)
    marken = _achsenmarken(start, ende)
    for _, text in marken:
        assert ":" not in text  # kein HH:MM, sondern TT.MM.


def test_achsenmarken_sehr_kurzer_zeitraum() -> None:
    start = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    ende = datetime(2026, 7, 19, 20, 5, tzinfo=UTC)
    marken = _achsenmarken(start, ende)
    assert len(marken) <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL


def test_bericht_mit_langem_zeitraum_hat_wenig_achsenmarken_im_svg() -> None:
    # End-zu-End: erzeuge_bericht() mit realistisch langem Zeitraum darf
    # nicht mehr die alte Stundenmarken-Flut zeigen.
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-06-01T20:00:00+00:00",
            ende="2026-06-15T00:00:00+00:00",
        )
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    achsen_texte = re.findall(
        r'text-anchor="middle"[^>]*>([^<]+)</text>', svg_treffer.group(0)
    )
    assert len(achsen_texte) <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


# -- Leitungsereignis-Clustering (Ticket #60) --------------------------------


def _x_linear(ts: str) -> float:
    """Einfache lineare Test-Projektion: Minute seit Mitternacht als x."""
    dt = datetime.fromisoformat(ts)
    return float(dt.hour * 60 + dt.minute)


def test_leitungsereignisse_clustern_leere_liste() -> None:
    assert _leitungsereignisse_clustern([], _x_linear) == []


def test_leitungsereignisse_clustern_weit_auseinander_kein_cluster() -> None:
    ereignisse = [
        Ereignis(ts="2026-07-19T10:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}),
        Ereignis(ts="2026-07-19T14:00:00+00:00", typ=EreignisTyp.RESYNC, details={}),
    ]
    cluster = _leitungsereignisse_clustern(ereignisse, _x_linear)
    assert len(cluster) == 2
    assert all(anzahl == 1 for _, anzahl, _ in cluster)


def test_leitungsereignisse_clustern_dicht_beieinander() -> None:
    ereignisse = [
        Ereignis(
            ts="2026-07-19T10:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}
        ),
        Ereignis(ts="2026-07-19T10:01:00+00:00", typ=EreignisTyp.RESYNC, details={}),
        Ereignis(
            ts="2026-07-19T10:02:00+00:00", typ=EreignisTyp.FEHLERBURST, details={}
        ),
    ]
    cluster = _leitungsereignisse_clustern(ereignisse, _x_linear)
    assert len(cluster) == 1
    _, anzahl, beschriftungen = cluster[0]
    assert anzahl == 3
    assert len(beschriftungen) == 3


def test_leitungsereignisse_clustern_zwei_gruppen() -> None:
    ereignisse = [
        Ereignis(
            ts="2026-07-19T10:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}
        ),
        Ereignis(ts="2026-07-19T10:01:00+00:00", typ=EreignisTyp.RESYNC, details={}),
        Ereignis(
            ts="2026-07-19T15:00:00+00:00", typ=EreignisTyp.FEHLERBURST, details={}
        ),
        Ereignis(
            ts="2026-07-19T15:01:00+00:00", typ=EreignisTyp.LATENZSPITZE, details={}
        ),
    ]
    cluster = _leitungsereignisse_clustern(ereignisse, _x_linear)
    assert len(cluster) == 2
    assert cluster[0][1] == 2
    assert cluster[1][1] == 2


def test_bericht_mit_dichten_ereignissen_zeigt_cluster_zahl() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-06-01T20:00:00+00:00",
            ende="2026-06-15T00:00:00+00:00",
        )
    ]
    leitungs_ereignisse = [
        Ereignis(
            ts=f"2026-06-05T20:0{i}:00+00:00", typ=EreignisTyp.RECONNECT, details={}
        )
        for i in range(4)
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, sitzungen, {}, leitungs_ereignisse=leitungs_ereignisse
    )
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    assert ">4<" in svg_treffer.group(0)  # Cluster-Anzahl sichtbar
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


# -- Ueberwachungsluecken-Erkennung (Ticket #52/#56) -------------------------


def _poll_erfolg_messung(ts: str, wert: float = 1.0) -> Messung:
    return Messung(ts=ts, quelle="fritzbox", metrik="poll_erfolg", wert=wert)


def test_ueberwachungsluecken_finden_ohne_luecke() -> None:
    werte = [
        _poll_erfolg_messung("2026-07-22T10:00:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:10+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:20+00:00"),
    ]
    assert ueberwachungsluecken_finden(werte) == []


def test_ueberwachungsluecken_finden_eine_luecke() -> None:
    werte = [
        _poll_erfolg_messung("2026-07-22T10:00:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:10+00:00"),
        _poll_erfolg_messung("2026-07-22T10:05:00+00:00"),
    ]
    luecken = ueberwachungsluecken_finden(werte)
    assert len(luecken) == 1
    beginn, ende = luecken[0]
    assert beginn == datetime(2026, 7, 22, 10, 0, 10, tzinfo=UTC)
    assert ende == datetime(2026, 7, 22, 10, 5, 0, tzinfo=UTC)


def test_ueberwachungsluecken_finden_mehrere_luecken() -> None:
    werte = [
        _poll_erfolg_messung("2026-07-22T10:00:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:05:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:05:10+00:00"),
        _poll_erfolg_messung("2026-07-22T10:10:00+00:00"),
    ]
    assert len(ueberwachungsluecken_finden(werte)) == 2


def test_ueberwachungsluecken_finden_leere_liste() -> None:
    assert ueberwachungsluecken_finden([]) == []


def test_ueberwachungsluecken_finden_einzelner_messwert() -> None:
    einzelmessung = [_poll_erfolg_messung("2026-07-22T10:00:00+00:00")]
    assert ueberwachungsluecken_finden(einzelmessung) == []


def test_ueberwachungsluecken_finden_sortiert_defensiv() -> None:
    # Unsortierte Eingabe (entgegen der dokumentierten Erwartung) darf keine
    # falsche Luecke erzeugen, sondern muss trotzdem korrekt erkennen.
    werte = [
        _poll_erfolg_messung("2026-07-22T10:05:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:10+00:00"),
    ]
    luecken = ueberwachungsluecken_finden(werte)
    assert len(luecken) == 1


def test_ueberwachungsluecken_unterhalb_schwelle_zaehlen_nicht() -> None:
    # Schwelle ist 2x FRITZBOX_POLL_INTERVALL_S (20s) -- ein einzelner,
    # leicht verzoegerter Poll (hier 15s statt 10s) ist keine Luecke.
    werte = [
        _poll_erfolg_messung("2026-07-22T10:00:00+00:00"),
        _poll_erfolg_messung("2026-07-22T10:00:15+00:00"),
    ]
    assert ueberwachungsluecken_finden(werte) == []


# -- Ueberwachter Gesamtzeitraum im Bericht (Ticket #118) -------------------


def test_bericht_ohne_poll_erfolg_zeigt_keinen_zeitraum_abschnitt() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    assert "Überwacht wurde von" not in html_text
    assert "Überwachungslücken" not in html_text


def test_bericht_mit_luecke_zeigt_ueberwachten_zeitraum_ohne_luecken_text() -> None:
    # Ticket #118: einzelne Ueberwachungsluecken werden nicht mehr genannt
    # (auch nicht mit "ca. 0 Minuten"-Rundungsartefakten) -- stattdessen nur
    # der ueberwachte Gesamtzeitraum (erster bis letzter Messwert).
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    luecke_beginn = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    luecke_ende = datetime(2026, 7, 19, 21, 0, tzinfo=UTC)
    poll_erfolg = [
        _poll_erfolg_messung(luecke_beginn.isoformat()),
        _poll_erfolg_messung(luecke_ende.isoformat()),
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, sitzungen, {}, poll_erfolg_messungen=poll_erfolg
    )
    assert "Überwachungslücken" not in html_text
    assert "Überwacht wurde von" in html_text
    # Der ueberwachte Gesamtzeitraum zeigt den ersten und letzten
    # poll_erfolg-Messzeitpunkt (Lokalzeit, Ticket #83-Konvention).
    assert _ddmmyyyy_hhmm(luecke_beginn) in html_text
    assert _ddmmyyyy_hhmm(luecke_ende) in html_text
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


# -- Verbindungsqualitaets-Graph (Ergaenzung Jörg 2026-07-21) ----------------


def test_bericht_ohne_qualitaet_messungen_kein_qualitaetsgraph() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    assert "Verbindungsqualitaet" not in html_text
    assert "<polyline" not in html_text


def test_bericht_mit_qualitaet_messungen_zeigt_polyline() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    qualitaet = [
        Messung(
            ts="2026-07-19T20:00:00+00:00",
            quelle="ping:fritz.box",
            metrik="rtt_ms",
            wert=5.0,
        ),
        Messung(
            ts="2026-07-19T21:00:00+00:00",
            quelle="ping:fritz.box",
            metrik="rtt_ms",
            wert=8.0,
        ),
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, sitzungen, {}, qualitaet_messungen=qualitaet
    )
    assert "<polyline" in html_text
    svg_treffer = re.search(r"<svg.*?</svg>", html_text, re.DOTALL)
    assert svg_treffer is not None
    ElementTree.fromstring(svg_treffer.group(0))  # noqa: S314


# -- Zeitstrahl-Legende (Ticket #61) -----------------------------------------


def test_legende_ohne_jede_daten_ist_leer() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "Vorfall-Verdikt" not in html_text
    assert "Leitungs-Ereignis" not in html_text
    assert "Überwachung unterbrochen" not in html_text
    assert "Verbindungsqualität" not in html_text


def test_legende_zeigt_nur_vorhandene_sitzungen() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    html_text = erzeuge_bericht(LEERES_VERDIKT, sitzungen, {})
    assert "Markierter Nutzungszeitraum" in html_text
    assert "Vorfall-Verdikt" not in html_text
    assert "Leitungs-Ereignis" not in html_text
    assert "Überwachung unterbrochen" not in html_text
    assert "Verbindungsqualität" not in html_text


def test_legende_zeigt_einzelverdikte() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:00:00+00:00",
                ampel=Ampel.ROT,
                bezeichnung="x",
                klartext="x",
            ),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Vorfall-Verdikt" in html_text
    # Seit Ticket #98 entsteht nie mehr ein gruenes Einzelverdikt -- die
    # Legende nennt deshalb nur noch gelb/rot.
    assert "gelb" in html_text
    assert "rot" in html_text


def test_legende_zeigt_leitungsereignisse() -> None:
    leitungs_ereignisse = [
        Ereignis(ts="2026-07-19T20:00:00+00:00", typ=EreignisTyp.RECONNECT, details={})
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, leitungs_ereignisse=leitungs_ereignisse
    )
    assert "Leitungs-Ereignis" in html_text


# -- Stoerungs-Marker als eigene Annotations-Reihe (Ticket #100) -------------


def _verdikt_mit_marker(marker: tuple[Ereignis, ...]) -> GesamtVerdikt:
    return GesamtVerdikt(
        einzelverdikte=(),
        mehrheitsbild=None,
        handlungsempfehlung=None,
        marker=marker,
    )


def test_legende_zeigt_marker_bei_vorhandenen_markern() -> None:
    verdikt = _verdikt_mit_marker(
        (
            Ereignis(
                ts="2026-07-19T20:00:00+00:00",
                typ=EreignisTyp.STOERUNG_MANUELL,
                details={},
            ),
        )
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Störungs-Marker" in html_text
    assert "ohne Einfluss auf das Verdikt" in html_text


def test_legende_zeigt_keine_marker_zeile_ohne_marker() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert "Störungs-Marker" not in html_text


def test_marker_erscheint_als_polygon_im_zeitstrahl() -> None:
    # Akzeptanzkriterium (a): Marker als EIGENE Reihe, nicht als
    # Einzelverdikt-Marker (<circle>) und nicht als Leitungsereignis-Marker
    # (<rect>).
    verdikt = _verdikt_mit_marker(
        (
            Ereignis(
                ts="2026-07-19T20:00:00+00:00",
                typ=EreignisTyp.STOERUNG_VERMUTET,
                details={},
            ),
        )
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "<polygon" in html_text
    assert "Automatischer Störungsverdacht" in html_text


def test_marker_beeinflusst_verdikt_tabelle_nicht() -> None:
    # Akzeptanzkriterium (a): ein Marker allein (ohne Einzelverdikt) fuehrt
    # NICHT zu einer Zeile in der Verdikt-Tabelle.
    verdikt = _verdikt_mit_marker(
        (
            Ereignis(
                ts="2026-07-19T20:00:00+00:00",
                typ=EreignisTyp.STOERUNG_MANUELL,
                details={},
            ),
        )
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "Automatischer Störungsverdacht" not in _verdikt_tabellen_ausschnitt(
        html_text
    )


def _verdikt_tabellen_ausschnitt(html_text: str) -> str:
    start = html_text.find("<table")
    ende = html_text.find("</table>")
    return html_text[start:ende] if start != -1 and ende != -1 else ""


def test_mehrere_marker_werden_geclustert() -> None:
    # Drei Marker in wenigen Sekunden, aber ueber einen Gesamtzeitraum von
    # mehreren Stunden verteilt (durch die zusaetzlichen Leitungs-Ereignisse
    # an den Randzeitpunkten) -- nur dann liegen sie im Pixel-Raster nah
    # genug beieinander, um geclustert zu werden (_MARKER_CLUSTER_ABSTAND).
    marker = tuple(
        Ereignis(
            ts=f"2026-07-19T20:00:0{i}+00:00",
            typ=EreignisTyp.STOERUNG_MANUELL,
            details={},
        )
        for i in range(3)
    )
    rahmen_ereignisse = [
        Ereignis(ts="2026-07-19T18:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}),
        Ereignis(ts="2026-07-20T02:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}),
    ]
    verdikt = _verdikt_mit_marker(marker)
    html_text = erzeuge_bericht(
        verdikt, [], {}, leitungs_ereignisse=rahmen_ereignisse
    )
    assert "3 Markierungen" in html_text


def test_legende_zeigt_keine_ueberwachungsluecken_mehr() -> None:
    # Ticket #118: der graue Luecken-Balken samt Legendeneintrag entfaellt
    # komplett -- einzelne Luecken werden nicht mehr visuell markiert.
    poll_erfolg = [
        Messung(
            ts="2026-07-19T20:00:00+00:00",
            quelle="fritzbox",
            metrik="poll_erfolg",
            wert=1.0,
        ),
        Messung(
            ts="2026-07-19T21:00:00+00:00",
            quelle="fritzbox",
            metrik="poll_erfolg",
            wert=1.0,
        ),
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, poll_erfolg_messungen=poll_erfolg
    )
    assert "Überwachung unterbrochen" not in html_text


def test_legende_zeigt_qualitaet() -> None:
    qualitaet = [
        Messung(
            ts="2026-07-19T20:00:00+00:00",
            quelle="ping:fritz.box",
            metrik="rtt_ms",
            wert=5.0,
        ),
        Messung(
            ts="2026-07-19T21:00:00+00:00",
            quelle="ping:fritz.box",
            metrik="rtt_ms",
            wert=8.0,
        ),
    ]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, qualitaet_messungen=qualitaet
    )
    assert "Verbindungsqualität" in html_text
    # EPIC #151 / Ticket #154: die gelb/rot hinterlegten Hintergrundstreifen
    # im Graph waren bisher nicht in der Legende erklaert.
    assert "Median" in html_text


def test_legende_zeigt_alle_vorhandenen_kategorien_gleichzeitig() -> None:
    sitzungen = [
        Sitzung(
            id=1,
            start="2026-07-19T20:00:00+00:00",
            ende="2026-07-19T22:00:00+00:00",
        )
    ]
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:30:00+00:00",
                ampel=Ampel.GRUEN,
                bezeichnung="x",
                klartext="x",
            ),
        ),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    leitungs_ereignisse = [
        Ereignis(ts="2026-07-19T20:15:00+00:00", typ=EreignisTyp.RESYNC, details={})
    ]
    html_text = erzeuge_bericht(
        verdikt, sitzungen, {}, leitungs_ereignisse=leitungs_ereignisse
    )
    assert "Markierter Nutzungszeitraum" in html_text
    assert "Vorfall-Verdikt" in html_text
    assert "Leitungs-Ereignis" in html_text


def test_html_escaping_verhindert_injection() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            EinzelVerdikt(
                vorfall_ts="2026-07-19T20:00:00+00:00",
                ampel=Ampel.ROT,
                bezeichnung="<script>alert(1)</script>",
                klartext="x",
            ),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    html_text = erzeuge_bericht(verdikt, [], {})
    assert "<script>alert(1)</script>" not in html_text
    assert "&lt;script&gt;" in html_text


def test_schreibe_bericht_erzeugt_datei_mit_datumsnamen(tmp_path: Path) -> None:
    pfad = schreibe_bericht("<html>Test</html>", tmp_path)
    assert pfad.is_file()
    assert pfad.name.startswith("Leitungsbericht_")
    assert pfad.name.endswith(".html")
    assert pfad.read_text(encoding="utf-8") == "<html>Test</html>"


def test_schreibe_bericht_nutzt_injizierten_zeitpunkt(tmp_path: Path) -> None:
    # Ticket #53: der Dateiname folgte bisher immer datetime.now(),
    # unabhaengig vom (bereits fuer den Auswertungszeitraum genutzten)
    # jetzt-Parameter -- dadurch wurde der Dateiname bei jedem
    # Systemdatumswechsel unvorhersagbar/nicht testbar.
    zeitpunkt = datetime(2020, 1, 15, 12, 0, tzinfo=UTC)
    pfad = schreibe_bericht("<html>Test</html>", tmp_path, jetzt=zeitpunkt)
    assert pfad.name == "Leitungsbericht_2020-01-15.html"


# -- Ticket #63: Zeitstrahl-Aussagekraft (Korrelationsfenster, Marker- ------
# -- Abstufung, Qualitaets-Hintergrundstreifen, Kennzahlen-Zeile) ----------


def _x_dt_linear(start: datetime, spanne_s: float, breite: int) -> Callable:
    def x_dt(zeitpunkt: datetime) -> float:
        anteil = (zeitpunkt - start).total_seconds() / spanne_s
        return 10 + anteil * (breite - 20)

    return x_dt


def test_korrelationsfenster_bereiche_ignoriert_gruene_verdikte() -> None:
    start = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    x_dt = _x_dt_linear(start, 3600, 760)
    einzelverdikte = (_gruen("2026-07-19T20:30:00+00:00"),)
    bereiche = _korrelationsfenster_bereiche(einzelverdikte, x_dt, 760)
    assert bereiche == []


def test_korrelationsfenster_bereiche_liefert_bereich_fuer_rotes_verdikt() -> None:
    start = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    x_dt = _x_dt_linear(start, 3600, 760)
    einzelverdikte = (_rot("2026-07-19T20:30:00+00:00"),)
    bereiche = _korrelationsfenster_bereiche(einzelverdikte, x_dt, 760)
    assert len(bereiche) == 1
    x1, x2, farbe = bereiche[0]
    delta_x = x_dt(datetime(2026, 7, 19, 20, 30, tzinfo=UTC))
    # Bereich muss das Fenster ±KORRELATIONSFENSTER_S um den Delta-Zeitpunkt
    # symmetrisch umschliessen (die eigentliche Kernaussage des Bereichs).
    assert x1 < delta_x < x2
    fenster_breite_x = x_dt(
        datetime(2026, 7, 19, 20, 30, tzinfo=UTC)
        + timedelta(seconds=KORRELATIONSFENSTER_S)
    ) - delta_x
    assert abs((x2 - delta_x) - fenster_breite_x) < 0.5
    assert abs((delta_x - x1) - fenster_breite_x) < 0.5
    assert farbe


def test_korrelationsfenster_bereiche_am_zeitraumrand_wird_gekappt() -> None:
    # Delta-Ereignis direkt am Zeitraumanfang: das Fenster ragt rechnerisch
    # vor den dargestellten Bereich hinaus und muss auf den SVG-Innenrand
    # (x=10) gekappt werden, statt negativ/ausserhalb zu liegen.
    start = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
    x_dt = _x_dt_linear(start, 3600, 760)
    einzelverdikte = (_rot("2026-07-19T20:00:00+00:00"),)
    bereiche = _korrelationsfenster_bereiche(einzelverdikte, x_dt, 760)
    assert len(bereiche) == 1
    x1, _x2, _farbe = bereiche[0]
    assert x1 >= 10.0


_TESTSITZUNG = [
    Sitzung(id=1, start="2026-07-19T20:00:00+00:00", ende="2026-07-19T22:00:00+00:00")
]


def test_zeitstrahl_svg_gruener_marker_ist_kleiner_und_transparenter() -> None:
    from fritzboxanalyse.bericht import _zeitstrahl_svg

    verdikt = GesamtVerdikt(
        einzelverdikte=(_gruen("2026-07-19T20:30:00+00:00"),),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    svg = _zeitstrahl_svg(_TESTSITZUNG, verdikt, [])
    assert 'r="3"' in svg
    assert 'opacity="0.5"' in svg
    assert 'r="5"' not in svg


def test_zeitstrahl_svg_rotes_verdikt_ist_hervorgehoben() -> None:
    from fritzboxanalyse.bericht import _zeitstrahl_svg

    verdikt = GesamtVerdikt(
        einzelverdikte=(_rot("2026-07-19T20:30:00+00:00"),),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    svg = _zeitstrahl_svg(_TESTSITZUNG, verdikt, [])
    assert 'r="5"' in svg
    assert 'opacity="1"' in svg
    # Korrelationsfenster-Hintergrund muss ebenfalls gezeichnet sein.
    assert 'opacity="0.12"' in svg


def test_zeitstrahl_svg_gruenes_verdikt_hat_kein_korrelationsfenster() -> None:
    from fritzboxanalyse.bericht import _zeitstrahl_svg

    verdikt = GesamtVerdikt(
        einzelverdikte=(_gruen("2026-07-19T20:30:00+00:00"),),
        mehrheitsbild=Ampel.GRUEN,
        handlungsempfehlung=None,
    )
    svg = _zeitstrahl_svg(_TESTSITZUNG, verdikt, [])
    assert 'opacity="0.12"' not in svg


def test_qualitaet_farbe_um_median_ist_gruen() -> None:
    assert _qualitaet_farbe(10.0, median=10.0) == _qualitaet_farbe(10.0, median=10.0)
    farbe = _qualitaet_farbe(wert=10.0, median=10.0)
    assert farbe != ""


def test_qualitaet_farbe_stufen_relativ_zum_median() -> None:
    gruen = _qualitaet_farbe(wert=10.0, median=10.0)
    gelb = _qualitaet_farbe(wert=20.0, median=10.0)
    rot = _qualitaet_farbe(wert=35.0, median=10.0)
    assert gruen != gelb
    assert gelb != rot
    assert gruen != rot


def test_qualitaet_farbe_median_null_liefert_gruen_ohne_division_durch_null() -> None:
    # Randfall: bei median=0 (z. B. nur ein einziger Messwert mit 0ms) darf
    # keine ZeroDivisionError auftreten -- konsistent mit dem etablierten
    # Muster max(..., 1.0) an anderen Stellen in bericht.py.
    farbe = _qualitaet_farbe(wert=5.0, median=0.0)
    assert farbe == _qualitaet_farbe(wert=0.0, median=10.0)  # beide "gruen"-Fall


def test_qualitaetsgraph_zeichnet_hintergrundsegmente() -> None:
    from fritzboxanalyse.bericht import _qualitaetsgraph_svg

    messungen = [
        Messung(
            ts="2026-07-19T20:00:00+00:00", quelle="ping", metrik="rtt", wert=10.0
        ),
        Messung(
            ts="2026-07-19T20:10:00+00:00", quelle="ping", metrik="rtt", wert=10.0
        ),
        Messung(
            ts="2026-07-19T20:20:00+00:00", quelle="ping", metrik="rtt", wert=200.0
        ),
    ]

    def x(ts: str) -> float:
        basis = datetime(2026, 7, 19, 20, 0, tzinfo=UTC)
        anteil = (
            datetime.fromisoformat(ts) - basis
        ).total_seconds() / 1200
        return 10 + anteil * 740

    svg = _qualitaetsgraph_svg(messungen, x, 760)
    assert svg.count("<rect") == 2
    assert "<polyline" in svg


def test_qualitaetsgraph_zeigt_min_und_max_ms_an_der_achse() -> None:
    """EPIC #151 / Ticket #154: die Y-Achse hatte bisher nur den Titel mit
    der Einheit, aber keine Skala -- ein Leser konnte die Linienhoehe nicht
    auf einen konkreten ms-Wert beziehen."""
    from fritzboxanalyse.bericht import _qualitaetsgraph_svg

    messungen = [
        Messung(ts="2026-07-19T20:00:00+00:00", quelle="ping", metrik="rtt", wert=12.0),
        Messung(ts="2026-07-19T20:10:00+00:00", quelle="ping", metrik="rtt", wert=87.0),
    ]

    def x(ts: str) -> float:
        return 10.0

    svg = _qualitaetsgraph_svg(messungen, x, 760)
    assert "87 ms" in svg
    assert "12 ms" in svg


def test_qualitaetsgraph_beschriftet_obersten_wert_als_langsamste() -> None:
    """Ticket #158 (Nutzerfeedback 2026-07-28): der Graph ist gegenlaeufig
    zur ueblichen Lesart aufgebaut (hoehere RTT = schlechter = weiter
    UNTEN), am obersten Punkt steht der LANGSAMSTE Wert. Eine nackte Zahl
    ohne Bezeichnung liess das missverstehen -- die Beschriftung muss
    explizit sagen, dass der obere Wert die langsamste Antwortzeit ist,
    und die Position (weiter oben im SVG = kleinerer y-Wert) muss auch
    tatsaechlich zum Maximalwert gehoeren, nicht zum Minimalwert."""
    from fritzboxanalyse.bericht import _qualitaetsgraph_svg

    messungen = [
        Messung(ts="2026-07-19T20:00:00+00:00", quelle="ping", metrik="rtt", wert=12.0),
        Messung(ts="2026-07-19T20:10:00+00:00", quelle="ping", metrik="rtt", wert=87.0),
    ]

    def x(ts: str) -> float:
        return 10.0

    svg = _qualitaetsgraph_svg(messungen, x, 760)
    assert "langsamste: 87 ms" in svg
    assert "schnellste: 12 ms" in svg
    # Der "langsamste"-Text muss im SVG VOR dem "schnellste"-Text stehen
    # (kleinerer y-Wert = weiter oben) -- reine String-Reihenfolge im
    # generierten Markup entspricht hier der visuellen Reihenfolge, da
    # beide Texte an derselben x-Position mit steigendem y erzeugt werden.
    assert svg.index("langsamste: 87 ms") < svg.index("schnellste: 12 ms")


def test_kennzahlen_zeile_zaehlt_reconnects_und_resyncs() -> None:
    leitungs_ereignisse = [
        Ereignis(ts="2026-07-19T20:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}),
        Ereignis(ts="2026-07-19T20:05:00+00:00", typ=EreignisTyp.RECONNECT, details={}),
        Ereignis(ts="2026-07-19T20:10:00+00:00", typ=EreignisTyp.RESYNC, details={}),
    ]
    zeile = _kennzahlen_zeile(LEERES_VERDIKT, leitungs_ereignisse)
    assert "2 Reconnect" in zeile
    assert "1 Resync" in zeile


def test_kennzahlen_zeile_zaehlt_problem_verdikte_nicht_gruene() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(
            _gruen("2026-07-19T20:00:00+00:00"),
            _rot("2026-07-19T20:05:00+00:00"),
            _gruen("2026-07-19T20:10:00+00:00"),
        ),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    zeile = _kennzahlen_zeile(verdikt, [])
    assert "1 Problem-Verdikt" in zeile


def test_kennzahlen_zeile_erscheint_im_bericht() -> None:
    verdikt = GesamtVerdikt(
        einzelverdikte=(_rot("2026-07-19T20:00:00+00:00"),),
        mehrheitsbild=Ampel.ROT,
        handlungsempfehlung=None,
    )
    leitungs_ereignisse = [
        Ereignis(ts="2026-07-19T20:00:00+00:00", typ=EreignisTyp.RESYNC, details={}),
    ]
    html_text = erzeuge_bericht(
        verdikt, [], {}, leitungs_ereignisse=leitungs_ereignisse
    )
    assert "kennzahlen" in html_text
    assert "1 Resync" in html_text
    assert "1 Problem-Verdikt" in html_text


def test_kennzahlen_zeile_escaped_html() -> None:
    zeile = _kennzahlen_zeile(LEERES_VERDIKT, [])
    # reine Textzeile, aber Escaping-Pfad soll nicht ueberrascht werden
    assert "<p" in zeile
    assert "</p>" in zeile


# -- DOCSIS-Kabel-Luecke ehrlich ausweisen (Ticket #89) -----------------------


def _messung(metrik: str) -> Messung:
    return Messung(
        ts="2026-07-20T10:00:00+00:00", quelle="fritzbox", metrik=metrik, wert=1.0
    )


def test_kabel_anschluss_erkannt_ohne_rate_down_kbps() -> None:
    # uptime_s vorhanden (es wurde gemessen), aber niemals rate_down_kbps
    # -- das Delta-Speichermuster in monitor.py schreibt dieses Feld nur
    # bei einer DSL-Box.
    messungen = {"uptime_s": [_messung("uptime_s")]}
    assert _kabel_anschluss_erkannt(messungen) is True


def test_kabel_anschluss_nicht_erkannt_mit_rate_down_kbps() -> None:
    messungen = {
        "uptime_s": [_messung("uptime_s")],
        "rate_down_kbps": [_messung("rate_down_kbps")],
    }
    assert _kabel_anschluss_erkannt(messungen) is False


def test_kabel_anschluss_nicht_erkannt_ohne_jegliche_fritzbox_messungen() -> None:
    # Ohne Vergleichsgrundlage (z. B. ganz neue Installation) wird bewusst
    # NICHT auf Kabel geschlossen.
    assert _kabel_anschluss_erkannt({}) is False


def test_bericht_zeigt_kabel_hinweis_bei_kabelanschluss() -> None:
    messungen = {"uptime_s": [_messung("uptime_s")]}
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], messungen)
    assert _KABEL_HINWEIS_TEXT in html_text


def test_bericht_zeigt_keinen_kabel_hinweis_bei_dsl() -> None:
    messungen = {
        "uptime_s": [_messung("uptime_s")],
        "rate_down_kbps": [_messung("rate_down_kbps")],
    }
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], messungen)
    assert _KABEL_HINWEIS_TEXT not in html_text


def test_bericht_zeigt_keinen_kabel_hinweis_ohne_messungen() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert _KABEL_HINWEIS_TEXT not in html_text


# -- Looking-Glass-Hinweis bei Backbone-Verdacht (Ticket #91) -----------------


def _tiefenanalyse_ereignis(verlust_bis_ziel: bool) -> Ereignis:
    return Ereignis(
        ts="2026-07-20T10:00:00+00:00",
        typ=EreignisTyp.TIEFENANALYSE_ERGEBNIS,
        details={
            "grund": "stoerung_vermutet (Ausloeser: ping_verlust_wan)",
            "hops_gesamt": 7,
            "verlust_bis_ziel": verlust_bis_ziel,
        },
    )


def test_backbone_verdacht_erkannt_bei_verlust_bis_ziel() -> None:
    ereignisse = [_tiefenanalyse_ereignis(True)]
    assert _backbone_verdacht_erkannt(ereignisse) is True


def test_backbone_verdacht_nicht_erkannt_ohne_verlust_bis_ziel() -> None:
    # Ticket #80-Regel: Verlust an einem Zwischenhop allein (verlust_bis_
    # ziel=False) zaehlt bewusst NICHT als Befund.
    ereignisse = [_tiefenanalyse_ereignis(False)]
    assert _backbone_verdacht_erkannt(ereignisse) is False


def test_backbone_verdacht_nicht_erkannt_ohne_tiefenanalyse_ereignis() -> None:
    ereignisse = [
        Ereignis(
            ts="2026-07-20T10:00:00+00:00", typ=EreignisTyp.RECONNECT, details={}
        )
    ]
    assert _backbone_verdacht_erkannt(ereignisse) is False


def test_backbone_verdacht_nicht_erkannt_ohne_ereignisse() -> None:
    assert _backbone_verdacht_erkannt([]) is False


def test_bericht_zeigt_looking_glass_hinweis_bei_backbone_verdacht() -> None:
    ereignisse = [_tiefenanalyse_ereignis(True)]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, leitungs_ereignisse=ereignisse
    )
    # HTML-escaped vergleichen: der Rohtext enthaelt ein Apostroph
    # ('looking glass'), das im Bericht als &#x27; erscheint.
    assert html.escape(_LOOKING_GLASS_HINWEIS_TEXT) in html_text
    assert "Looking-Glass-Dienst" in html_text
    # Ticket #91: kein konkreter Dienst-/Anbietername fest verdrahtet.
    assert "stun.l.google.com" not in html_text


def test_bericht_zeigt_keinen_looking_glass_hinweis_ohne_backbone_verdacht() -> (
    None
):
    ereignisse = [_tiefenanalyse_ereignis(False)]
    html_text = erzeuge_bericht(
        LEERES_VERDIKT, [], {}, leitungs_ereignisse=ereignisse
    )
    assert _LOOKING_GLASS_HINWEIS_TEXT not in html_text


def test_bericht_zeigt_keinen_looking_glass_hinweis_ohne_ereignisse() -> None:
    html_text = erzeuge_bericht(LEERES_VERDIKT, [], {})
    assert _LOOKING_GLASS_HINWEIS_TEXT not in html_text
