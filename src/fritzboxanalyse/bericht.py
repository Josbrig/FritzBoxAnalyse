"""HTML/SVG-Bericht (Docs/KONZEPT.md §6.3).

``erzeuge_bericht`` ist reine Funktion (kein IO): nimmt Verdikt und
Rohdaten entgegen, liefert einen vollständigen HTML-String. Das
Dateischreiben (Desktop, Dateiname `Leitungsbericht_JJJJ-MM-TT.html`) ist
bewusst eine dünne, separate Funktion, damit die Erzeugung ohne
Dateisystemzugriff testbar bleibt. Das eigentliche Verdrahten mit dem
Tray-Knopf, Schreiben auf den Desktop und Öffnen im Standardbrowser ist
Ticket #31 vorbehalten (siehe dortige Akzeptanzkriterien).

Aufbau (KONZEPT.md v2.11 §6.3): Gesamt-Verdikt in Alltagssprache,
ueberwachter Gesamtzeitraum als Text (Ticket #118: "von ... bis ...",
ohne einzelne Ueberwachungsluecken zu benennen), Zeitstrahl als SVG
(markierter Nutzungszeitraum als Balken; bewertete Leitungs-Ereignisse
als quadratische Marker — ereignisgetrieben seit Ticket #98, eigenständig
ohne jeden Marker; Störungs-Marker als eigene dreieckige Annotations-Reihe
darüber, Ticket #100 — rein visueller Hinweis OHNE Einfluss auf
Ampel/Klartext), Tabelle der Einzel-Verdikte, einklappbarer
Rohdaten-Anhang.
Große Messreihen (beobachtet: >58000 Ping-Messwerte an einem Tag) werden
im Anhang als Statistik (Min/Max/Median/Mittelwert) statt als volle
Tabelle dargestellt, sonst wäre der Bericht als Datei unbrauchbar groß.

Sicherheit (KONZEPT.md §4, kritisch — der Bericht wird per Messenger
weitergegeben): die öffentliche IP erscheint nur mit maskiertem letzten
Oktett; Passwörter/Sitzungs-IDs erscheinen in keiner Rohdaten-Ansicht,
da sie in der Datenbank ohnehin nie gespeichert werden (siehe
``speicher.py``, ``konfig.py``).
"""

import html
import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from fritzboxanalyse.korrelation import (
    KORRELATIONSFENSTER_S,
    Ampel,
    EinzelVerdikt,
    GesamtVerdikt,
)
from fritzboxanalyse.monitor import FRITZBOX_POLL_INTERVALL_S
from fritzboxanalyse.speicher import Ereignis, EreignisTyp, Messung, Sitzung

__all__ = [
    "KI_KENNZEICHNUNG_HINWEIS",
    "KI_KENNZEICHNUNG_META_TAGS",
    "RECHTLICHER_HINWEIS",
    "ZEITZONEN_HINWEIS",
    "erzeuge_bericht",
    "maskiere_ip",
    "schreibe_bericht",
    "ueberwachungsluecken_finden",
]

logger = logging.getLogger(__name__)

KI_KENNZEICHNUNG_HINWEIS = (
    "KI-generiert: Dieses Programm inklusive dieses Berichts wurde von "
    "einem KI-Agenten (Claude Code, Anthropic) erstellt. Kennzeichnung im "
    "Sinne der EU-Transparenzpflicht (Verordnung (EU) 2024/1689, Artikel "
    "50). Inhaltliche Verantwortung: Joerg Simbrig."
)
"""Zentral definierter KI-Kennzeichnungstext (Ticket #140, EPIC #127) --
analog zu ZEITZONEN_HINWEIS hier statt in tray.py definiert, um den
bestehenden Import ``tray.py -> bericht.py`` nicht zirkulaer zu machen.
Bei diesem Projekt ist die KI-Generierung nicht nur eine Pflichtangabe,
sondern der Kernzweck selbst (autonome KI-Agent-Projektfuehrung als
Demonstrationsgegenstand, siehe EPIC #127) -- deshalb bewusst sichtbar
platziert (Berichtskopf, Hauptfenster), nicht im Footer versteckt, wie
von der zugrunde liegenden Regel gefordert (Docs/Regelwerk/
uebergreifend-aus-dokuwiki/ki_kennzeichnung_eu_ai_act.md: "ausdruecklich
nicht klein im Footer versteckt, nicht vage")."""

KI_KENNZEICHNUNG_META_TAGS = (
    '<meta name="ai-generated" content="true">\n'
    '<meta name="generator" content="KI / AI - Claude Code (Anthropic) '
    '(EU 2024/1689 Art. 50)">'
)
"""Maschinenlesbare Ergaenzung zu KI_KENNZEICHNUNG_HINWEIS (Art. 50 Abs. 2
-- synthetische Inhalte muessen zusaetzlich maschinenlesbar sein), fuer
den ``<head>``-Bereich der generierten HTML-Berichte."""

ZEITZONEN_HINWEIS = "Zeitangaben sind Lokalzeit."

RECHTLICHER_HINWEIS = (
    "Hinweis zur Einordnung: Dieser Bericht ist eine Eigendokumentation, "
    "erstellt mit Bordmitteln (TR-064-Abfragen der FritzBox, "
    "Ping-Laufzeiten, Windows-Systemwerte). Er ist kein eichrechtlich, "
    "behoerdlich oder gerichtlich anerkanntes Messergebnis und ersetzt "
    "weder eine Messung durch den Anbieter noch ein "
    "Sachverstaendigengutachten. Die Aussagen beschreiben, was die "
    "genutzten Messquellen im angegebenen Zeitraum hergaben; "
    "Ueberwachungsluecken sind im Bericht ausgewiesen. Bereitstellung "
    "ohne Gewaehr (Apache License 2.0, Abschnitt 7 und 8)."
)
"""Rechtliche Einordnung im erzeugten Bericht (Ticket #165).

Bewusst am ENDE des Berichts, nicht im Kopf: der Bericht wird laut
KONZEPT.md §1 gerade dazu erstellt, gegenueber Dritten (Provider,
Mitspieler) zu belegen, dass die eigene Seite in Ordnung war -- ein
Disclaimer im Kopf wuerde diese Kernaussage entwerten, bevor sie gelesen
wird. Er muss aber MITGEHEN, wenn der Bericht weitergereicht wird, damit
beim Empfaenger keine ueberzogene Erwartung entsteht (z. B. "amtlich
gemessen"). Der KI-Kennzeichnungshinweis bleibt davon unberuehrt oben
stehen -- dort ist die sichtbare Platzierung ausdrueckliche Vorgabe
(Docs/Regelwerk/uebergreifend-aus-dokuwiki/ki_kennzeichnung_eu_ai_act.md).
"""
"""Einmaliger Hinweistext im Statusfenster (tray.py) UND im Bericht-Kopf
(Ticket #83) -- hier statt in tray.py definiert, um den bestehenden
Import ``tray.py -> bericht.py`` nicht zirkulaer zu machen. ALLE
Nutzer-sichtbaren Zeitangaben (Live-Ereignisliste, "seit HH:MM",
Zeitstrahl-Achse/Beschriftung, Rohdaten-Anhang, "Erzeugt am") zeigen die
lokale Systemzeit, nicht die intern durchgehend genutzte UTC (Ticket #119:
die frueheren UTC-Ausnahmen -- Rohdaten-Anhang und "Erzeugt am" -- wurden
entfernt, da eine verbliebene UTC-Anzeige im Tool selbst schon einmal zu
einer Fehleinschaetzung beim Nutzer gefuehrt hatte). Ein einzelner Hinweis
hier statt eines "(Lokalzeit)"-Zusatzes an jeder einzelnen Zeile --
Ueberladung vermeiden. Die interne Speicherung (SQLite, ``speicher.py``)
bleibt bewusst UTC -- das betrifft nur die Anzeige, nicht die
Datenhaltung."""

_IP_MUSTER = re.compile(r"^(\d{1,3}\.\d{1,3}\.\d{1,3})\.(\d{1,3})$")

_AMPEL_FARBEN: dict[Ampel, str] = {
    Ampel.ROT: "#c62828",
    Ampel.GELB: "#dbab09",
    Ampel.GRUEN: "#2e7d32",
}


def maskiere_ip(ip: str) -> str:
    """Kürzt eine IPv4-Adresse: letztes Oktett wird durch ``xxx`` ersetzt.

    Nicht erkennbare Eingaben (z. B. IPv6, leer) werden unverändert
    durchgereicht — der Bericht darf nie durch eine Maskierungs-Panne
    eine falsche, aber plausibel aussehende IP zeigen.
    """
    treffer = _IP_MUSTER.match(ip.strip())
    if treffer is None:
        return ip
    return f"{treffer.group(1)}.xxx"


UEBERWACHUNGSLUECKE_SCHWELLE_S = 2 * FRITZBOX_POLL_INTERVALL_S
"""Ab diesem Abstand zwischen zwei ``poll_erfolg``-Messungen gilt der
Zwischenraum als Ueberwachungsluecke (Ticket #52/#56). Faktor 2 statt exakt
``FRITZBOX_POLL_INTERVALL_S``, damit ein einzelner, betriebstypisch leicht
verzoegerter Poll (Scheduling-Jitter, kurzzeitige Systemlast) nicht bereits
als Luecke gemeldet wird -- erst ein tatsaechlich ausgebliebener Poll
(mindestens ein komplettes Intervall zusaetzlich) zaehlt."""


def ueberwachungsluecken_finden(
    poll_erfolg_messungen: list[Messung],
    schwelle_s: float = UEBERWACHUNGSLUECKE_SCHWELLE_S,
) -> list[tuple[datetime, datetime]]:
    """Findet Zeitfenster ohne ``poll_erfolg``-Messwert (Ueberwachungsluecken).

    Reine Funktion (kein IO), analog zum Rest dieses Moduls. Erwartet
    chronologisch sortierte Messungen (wie ``Speicher.messungen_lesen``
    liefert, ``ORDER BY ts``) -- sortiert defensiv trotzdem selbst, da eine
    falsche Reihenfolge sonst stillschweigend falsche Luecken erzeugen
    wuerde, statt sichtbar zu scheitern.

    Liefert eine Liste von (Beginn, Ende)-Zeitpunkten je Luecke. Weniger als
    zwei Messungen ergeben per Definition keine erkennbare Luecke (es gibt
    nichts, wogegen ein Abstand gemessen werden koennte) -- das ist bewusst
    kein Fehlerfall (z. B. ganz am Anfang der Ueberwachung), sondern liefert
    einfach eine leere Liste.
    """
    if len(poll_erfolg_messungen) < 2:
        return []
    sortiert = sorted(poll_erfolg_messungen, key=lambda m: m.ts)
    luecken: list[tuple[datetime, datetime]] = []
    for vorher, nachher in zip(sortiert, sortiert[1:], strict=False):
        start = _als_datetime(vorher.ts)
        ende = _als_datetime(nachher.ts)
        if (ende - start).total_seconds() > schwelle_s:
            luecken.append((start, ende))
    return luecken


_ZEITSTRAHL_KOPFZEILE_HOEHE = 14
"""Platz (SVG-Einheiten) fuer die Start-/End-Zeitstempel-Beschriftung
oberhalb der Ereignis-Reihen (Ticket #141) -- vorher stand diese Zeile
bei y=14, genau im Bereich der Leitungs-Ereignis-Reihe (y=7 bis y=17,
Zaehler-Text bei y=16) und der Stoerungs-Marker-Reihe darunter. Bei
dichten Ereignisfolgen (mehrere Cluster-Marker nahe dem linken/rechten
Rand) ueberlappte die Zeitstempel-Beschriftung dadurch sichtbar mit den
weissen Cluster-Zaehler-Ziffern -- real an einem Produktivbericht
reproduziert (Screenshot Joerg, 2026-07-27) und per Headless-Browser-
Screenshot bestaetigt. Fix: alle Ereignis-Reihen werden um diesen Wert
nach unten verschoben, die Zeitstempel-Zeile bekommt eine eigene,
kollisionsfreie Zone ganz oben."""

_ZEITSTRAHL_HOEHE = 170 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_BALKEN_Y = 30 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_LEITUNG_Y = 12 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_MARKER_Y = 21 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_ACHSE_Y = 70 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_QUALITAET_Y = 100 + _ZEITSTRAHL_KOPFZEILE_HOEHE
_ZEITSTRAHL_QUALITAET_HOEHE = 40

_MARKER_FARBE = "#546e7a"
"""Eigene Farbe fuer Stoerungs-Marker (Ticket #100, KONZEPT.md §5.4/§6.3):
neutrales Blaugrau, bewusst optisch abgesetzt von den bewerteten
Leitungs-Ereignissen (_LEITUNGSEREIGNIS_FARBE = #6a1b9a, Violett) und den
Vorfall-Verdikten (_AMPEL_FARBEN, Rot/Gelb/Gruen) -- Marker sind seit
v2.11 ein reiner visueller Hinweis ohne Einfluss auf Ampel/Klartext und
duerfen deshalb weder wie ein Befund noch wie ein Leitungs-Ereignis
aussehen."""

# Mindestabstand (SVG-Einheiten) einer Stundenmarke vom rechten Rand, ab dem
# sie ausgelassen wird -- verhindert eine Ueberlappung mit der rechtsbuendigen
# Enddatum-Beschriftung (Ticket #51: beide waren am 21.07.2026 im generierten
# Bericht ineinander verschachtelt sichtbar, da "TT.MM.JJJJ HH:MM" bei
# text-anchor="end" mehr Breite braucht als der uebliche Stundenmarken-Abstand).
_STUNDENMARKE_RAND_ABSTAND = 90

_LEITUNGSEREIGNIS_FARBE = "#6a1b9a"
_LEITUNGSEREIGNIS_BESCHRIFTUNG: dict[str, str] = {
    "reconnect": "Reconnect",
    "resync": "Resync",
    "fehlerburst": "Fehler-Burst",
    "ping_verlust_wan": "Ping-Verlust (Internet)",
    "ping_verlust_lan": "Ping-Verlust (Heimnetz)",
    "latenzspitze": "Latenzspitze",
}

_MARKER_BESCHRIFTUNG: dict[str, str] = {
    "stoerung_manuell": "Störung vom Nutzer markiert",
    "stoerung_vermutet": "Automatischer Störungsverdacht",
}
"""Ticket #100 -- Stoerungs-Marker sind seit KONZEPT.md v2.11 §5.4 ein
rein visueller Hinweis, kein Befund; die Beschriftung formuliert das
entsprechend zurueckhaltend ("markiert"/"Verdacht"), nicht wie ein
bestaetigtes Ereignis."""


_ZEITSTRAHL_MARKEN_ZIEL_ANZAHL = 12
"""Angestrebte Anzahl Achsenmarken, unabhaengig von der Zeitraumlaenge
(Ticket #60). Vorher erzeugte ``_stundenmarken`` fuer JEDE volle Stunde im
gesamten Zeitraum eine Marke -- bei einem einzelnen kurzen Zeitraum (2-4h) noch
lesbar (6-8 Marken), bei einem realistischen Mehrwochen-Zeitraum
(BERICHT_ZEITRAUM_TAGE=30) aber katastrophal: mit realistischen Testdaten
(14 Nutzungszeitraeume ueber 15 Tage) real reproduziert und lokal (ohne externe
Uebertragung) im generierten SVG-Markup verifiziert -- 283 <text>-Elemente
auf 760px Breite (~2,3px Abstand), ein unleserlicher "Brei"
(Nutzerbeschreibung)."""

_MARKEN_INTERVALLE: list[tuple[timedelta, str]] = [
    (timedelta(minutes=15), "%H:%M"),
    (timedelta(minutes=30), "%H:%M"),
    (timedelta(hours=1), "%H:%M"),
    (timedelta(hours=2), "%H:%M"),
    (timedelta(hours=3), "%H:%M"),
    (timedelta(hours=6), "%H:%M"),
    (timedelta(hours=12), "%H:%M"),
    (timedelta(days=1), "%d.%m."),
    (timedelta(days=2), "%d.%m."),
    (timedelta(days=7), "%d.%m."),
    (timedelta(days=14), "%d.%m."),
    (timedelta(days=30), "%d.%m."),
    (timedelta(days=90), "%d.%m."),
    (timedelta(days=365), "%d.%m.%Y"),
]
"""Kandidaten-Intervalle fuer Achsenmarken, aufsteigend sortiert -- das
kleinste Intervall, das bei der jeweiligen Zeitraumlaenge nicht mehr als
``_ZEITSTRAHL_MARKEN_ZIEL_ANZAHL`` Marken erzeugt, wird gewaehlt. Tages-/
Wochenintervalle zeigen Datum statt Uhrzeit (Akzeptanzkriterium: bei langen
Zeitraeumen ist der Wochentag/das Datum die relevante Information, nicht
die Uhrzeit)."""


def _marken_intervall_waehlen(spanne: timedelta) -> tuple[timedelta, str]:
    """Waehlt das kleinste Intervall aus :data:`_MARKEN_INTERVALLE`, das
    hoechstens :data:`_ZEITSTRAHL_MARKEN_ZIEL_ANZAHL` Marken erzeugt.

    ``-1`` als Sicherheitsabstand: die reine Division ``spanne / intervall``
    ignoriert, dass die erste Marke auf den naechsten "runden" Zeitpunkt
    (volle Stunde/Mitternacht) aufgerundet wird -- dadurch kann real eine
    Marke mehr entstehen, als die Division vermuten laesst (per Test
    verifiziert, Ticket #60).
    """
    for intervall, format_str in _MARKEN_INTERVALLE:
        anzahl = spanne / intervall
        if anzahl <= _ZEITSTRAHL_MARKEN_ZIEL_ANZAHL - 1:
            return intervall, format_str
    return _MARKEN_INTERVALLE[-1]


def _achsenmarken(start: datetime, ende: datetime) -> list[tuple[datetime, str]]:
    """Achsenmarken mit adaptivem Intervall (Ticket #60) -- liefert
    (Zeitpunkt, formatierter Text)-Paare statt nur Zeitpunkte, da lange
    Zeitraeume Datum statt Uhrzeit brauchen (siehe
    :data:`_MARKEN_INTERVALLE`)."""
    spanne = ende - start
    intervall, format_str = _marken_intervall_waehlen(spanne)
    if intervall >= timedelta(days=1):
        erste = datetime(start.year, start.month, start.day, tzinfo=start.tzinfo)
        if erste < start:
            erste += timedelta(days=1)
    else:
        sekunden = int(intervall.total_seconds())
        erste_ts = int(start.timestamp())
        aufgerundet = ((erste_ts + sekunden - 1) // sekunden) * sekunden
        erste = datetime.fromtimestamp(aufgerundet, tz=start.tzinfo)
    marken: list[tuple[datetime, str]] = []
    aktuell = erste
    while aktuell <= ende:
        # Der Zeitpunkt selbst (marken[i][0]) bleibt UTC -- er wird vom
        # Aufrufer NUR fuer die X-Positionsberechnung auf dem Zeitstrahl
        # verwendet (x_dt(), dieselbe Zeitbasis wie start/ende). Nur der
        # ANGEZEIGTE Text wird lokal formatiert (Ticket #83).
        marken.append((aktuell, aktuell.astimezone().strftime(format_str)))
        aktuell += intervall
    return marken


_MARKER_CLUSTER_ABSTAND = 6.0
"""Mindestabstand (SVG-Einheiten) zwischen zwei Leitungsereignis-Markern,
unterhalb dessen sie zu einem Sammel-Marker zusammengefasst werden (Ticket
#60) -- entspricht der Marker-Breite selbst (6px), sodass sich unmittelbar
angrenzende/ueberlappende Marker zusammenfassen, klar getrennte aber nicht."""


def _ereignisse_clustern(
    ereignisse: list[Ereignis],
    x: Callable[[str], float],
    beschriftung: Callable[[Ereignis], str],
) -> list[tuple[float, int, list[str]]]:
    """Gruppiert dicht beieinanderliegende Ereignisse zu Clustern.

    Reine Funktion (GUI-/SVG-frei testbar). Liefert
    (x-Position, Anzahl, Beschriftungen)-Tupel, sortiert nach x-Position.
    Ereignisse werden nacheinander (chronologisch, wie sie hereinkommen)
    durchlaufen; faellt die naechste x-Position innerhalb von
    :data:`_MARKER_CLUSTER_ABSTAND` der vorherigen, wird sie demselben
    Cluster zugeschlagen -- dieselbe Grundidee wie
    :func:`ueberwachungsluecken_finden`, hier auf raeumliche statt
    zeitliche Naehe angewendet.

    Verallgemeinert aus der urspruenglich leitungsereignis-spezifischen
    Funktion (Ticket #100): dieselbe Clustering-Logik wird jetzt auch fuer
    die Stoerungs-Marker-Reihe verwendet, um Code-Duplikation zu
    vermeiden -- der Beschriftungs-Callback macht sie fuer beide
    Ereigniskategorien wiederverwendbar.
    """
    if not ereignisse:
        return []
    positionen = sorted(
        ((x(e.ts), beschriftung(e)) for e in ereignisse),
        key=lambda paar: paar[0],
    )
    cluster: list[tuple[float, int, list[str]]] = []
    cluster_start_x, erste_beschriftung = positionen[0]
    cluster_xe = [cluster_start_x]
    cluster_beschriftungen = [erste_beschriftung]
    for xp, beschriftung_text in positionen[1:]:
        if xp - cluster_xe[-1] <= _MARKER_CLUSTER_ABSTAND:
            cluster_xe.append(xp)
            cluster_beschriftungen.append(beschriftung_text)
        else:
            mitte = sum(cluster_xe) / len(cluster_xe)
            cluster.append((mitte, len(cluster_xe), cluster_beschriftungen))
            cluster_xe = [xp]
            cluster_beschriftungen = [beschriftung_text]
    mitte = sum(cluster_xe) / len(cluster_xe)
    cluster.append((mitte, len(cluster_xe), cluster_beschriftungen))
    return cluster


def _leitungsereignisse_clustern(
    leitungs_ereignisse: list[Ereignis], x: Callable[[str], float]
) -> list[tuple[float, int, list[str]]]:
    return _ereignisse_clustern(
        leitungs_ereignisse,
        x,
        lambda e: _LEITUNGSEREIGNIS_BESCHRIFTUNG.get(e.typ.value, e.typ.value),
    )


def _korrelationsfenster_bereiche(
    einzelverdikte: tuple[EinzelVerdikt, ...],
    x_dt: Callable[[datetime], float],
    breite: int,
) -> list[tuple[float, float, str]]:
    """Ermittelt (x1, x2, Farbe)-Bereiche fuer die Korrelationsfenster-
    Hervorhebung auffaelliger (ROT/GELB) Vorfall-Verdikte (Ticket #63).

    Reine Funktion (GUI-/SVG-frei testbar). Das Fenster ist
    ``KORRELATIONSFENSTER_S`` (KONZEPT.md §5.5) vor und nach dem
    Vorfall-Zeitpunkt -- exakt der Bereich, in dem ``korrelation.py`` nach
    einem ausschlaggebenden Leitungs-Ereignis sucht. GRUEN-Verdikte
    (unauffaellig) liefern bewusst keinen Bereich.
    """
    bereiche: list[tuple[float, float, str]] = []
    for v in einzelverdikte:
        if v.ampel == Ampel.GRUEN:
            continue
        vorfall_zeit = _als_datetime(v.vorfall_ts)
        fenster_start = vorfall_zeit - timedelta(seconds=KORRELATIONSFENSTER_S)
        fenster_ende = vorfall_zeit + timedelta(seconds=KORRELATIONSFENSTER_S)
        x1 = max(x_dt(fenster_start), 10.0)
        x2 = min(x_dt(fenster_ende), float(breite - 10))
        if x2 <= x1:
            continue
        bereiche.append((x1, x2, _AMPEL_FARBEN[v.ampel]))
    return bereiche


def _zeitstrahl_svg(
    sitzungen: list[Sitzung],
    verdikt: GesamtVerdikt,
    leitungs_ereignisse: list[Ereignis],
    ueberwachungsluecken: list[tuple[datetime, datetime]] | None = None,
    qualitaet_messungen: list[Messung] | None = None,
) -> str:
    ueberwachungsluecken = ueberwachungsluecken or []
    qualitaet_messungen = qualitaet_messungen or []
    if (
        not sitzungen
        and not ueberwachungsluecken
        and not qualitaet_messungen
        and not leitungs_ereignisse
        and not verdikt.marker
    ):
        return "<p>Keine markierten Nutzungszeitraeume im Auswertungszeitraum.</p>"
    zeiten = [_als_datetime(s.start) for s in sitzungen] + [
        _als_datetime(s.ende) for s in sitzungen if s.ende
    ]
    zeiten += [_als_datetime(v.vorfall_ts) for v in verdikt.einzelverdikte]
    zeiten += [_als_datetime(e.ts) for e in leitungs_ereignisse]
    zeiten += [_als_datetime(ma.ts) for ma in verdikt.marker]
    zeiten += [beginn for beginn, _ in ueberwachungsluecken]
    zeiten += [ende for _, ende in ueberwachungsluecken]
    zeiten += [_als_datetime(m.ts) for m in qualitaet_messungen]
    start = min(zeiten)
    ende = max(zeiten)
    spanne_s = max((ende - start).total_seconds(), 1.0)
    breite = 760

    def x(ts: str) -> float:
        anteil = (_als_datetime(ts) - start).total_seconds() / spanne_s
        return 10 + anteil * (breite - 20)

    def x_dt(zeitpunkt: datetime) -> float:
        anteil = (zeitpunkt - start).total_seconds() / spanne_s
        return 10 + anteil * (breite - 20)

    teile = [
        f'<svg viewBox="0 0 {breite} {_ZEITSTRAHL_HOEHE}"'
        f' xmlns="http://www.w3.org/2000/svg" font-family="sans-serif"'
        f' font-size="11">'
    ]
    # Korrelationsfenster-Hervorhebung fuer auffaellige (ROT/GELB) Vorfall-
    # Verdikte (Ticket #63): macht die Kernaussage des Projekts (KONZEPT.md
    # §1 -- fiel die Leitung GENAU IN DIESEM MOMENT aus?) auf einen Blick
    # sichtbar, indem das ±KORRELATIONSFENSTER_S-Fenster als dezenter
    # Hintergrundbereich erscheint. Als unterste Ebene gezeichnet (vor
    # Sitzungsbalken/Markern), damit nichts ueberdeckt wird. GRUEN-Verdikte
    # bekommen bewusst KEINE Hervorhebung -- dort gab es keine Korrelation
    # zu zeigen (Problembericht-Prinzip, Ticket #64: Ruhe zuruecknehmen).
    for x1, x2, farbe in _korrelationsfenster_bereiche(
        verdikt.einzelverdikte, x_dt, breite
    ):
        teile.append(
            f'<rect x="{x1:.1f}" y="{_ZEITSTRAHL_KOPFZEILE_HOEHE}"'
            f' width="{x2 - x1:.1f}"'
            f' height="{_ZEITSTRAHL_ACHSE_Y - _ZEITSTRAHL_KOPFZEILE_HOEHE}"'
            f' fill="{farbe}" opacity="0.12" />'
        )
    for sitzung in sitzungen:
        x1 = x(sitzung.start)
        x2 = x(sitzung.ende) if sitzung.ende else breite - 10
        teile.append(
            f'<rect x="{x1:.1f}" y="{_ZEITSTRAHL_BALKEN_Y}"'
            f' width="{max(x2 - x1, 2):.1f}" height="20" fill="#90caf9" />'
        )
    for verdikt_einzel in verdikt.einzelverdikte:
        farbe = _AMPEL_FARBEN[verdikt_einzel.ampel]
        xp = x(verdikt_einzel.vorfall_ts)
        titel = html.escape(verdikt_einzel.bezeichnung)
        # Visuelle Abstufung (Ticket #63, Problembericht-Prinzip): GRUEN
        # (unauffaellig, in der Tabelle bereits verdichtet, Ticket #64)
        # wird kleiner/dezenter dargestellt als ROT/GELB (Problem-Verdikte),
        # damit die auffaelligen Marker im Zeitstrahl sofort ins Auge fallen.
        radius = 5 if verdikt_einzel.ampel != Ampel.GRUEN else 3
        deckkraft = "1" if verdikt_einzel.ampel != Ampel.GRUEN else "0.5"
        teile.append(
            f'<circle cx="{xp:.1f}" cy="{_ZEITSTRAHL_BALKEN_Y}" r="{radius}"'
            f' fill="{farbe}" opacity="{deckkraft}"><title>{titel}</title></circle>'
        )
    # Leitungs-Ereignisse als eigene Marker-Reihe oberhalb der
    # Vorfall-Verdikt-Kreise (KONZEPT.md §6.3) -- alle Leitungs-Ereignisse
    # werden gezeigt, unabhaengig davon, welche davon zu einem Einzel-
    # Verdikt gebuendelt wurden (Ticket #98), damit der Leser die gesamte
    # Leitungshistorie sieht. Dicht beieinanderliegende Ereignisse werden
    # geclustert (Ticket #60):
    # bei einem Mehrwochen-Zeitraum liegen mehrere Ereignisse eines Abends
    # oft auf denselben/benachbarte Pixel und wuerden sonst ununterscheidbar
    # uebereinander liegen.
    for xp, anzahl, beschriftungen in _leitungsereignisse_clustern(
        leitungs_ereignisse, x
    ):
        if anzahl == 1:
            titel = html.escape(beschriftungen[0])
            teile.append(
                f'<rect x="{xp - 3:.1f}" y="{_ZEITSTRAHL_LEITUNG_Y - 3}"'
                f' width="6" height="6" fill="{_LEITUNGSEREIGNIS_FARBE}">'
                f"<title>{titel}</title></rect>"
            )
        else:
            titel = html.escape(f"{anzahl} Ereignisse: " + ", ".join(beschriftungen))
            teile.append(
                f'<rect x="{xp - 5:.1f}" y="{_ZEITSTRAHL_LEITUNG_Y - 5}"'
                f' width="10" height="10" fill="{_LEITUNGSEREIGNIS_FARBE}"'
                f' stroke="white" stroke-width="1">'
                f"<title>{titel}</title></rect>"
            )
            teile.append(
                f'<text x="{xp:.1f}" y="{_ZEITSTRAHL_LEITUNG_Y + 4}"'
                f' text-anchor="middle" fill="white" font-size="8">{anzahl}</text>'
            )
    # Stoerungs-Marker als eigene Reihe zwischen Leitungs-Ereignissen und
    # Vorfall-Verdikten (Ticket #100, KONZEPT.md v2.11 §5.4/§6.3): rein
    # visueller Hinweis "hier vermutet ein Mensch/das Tool automatisch eine
    # Stoerung" -- OHNE Einfluss auf die darunter liegenden Verdikte. Ein
    # Dreieck statt Kreis/Quadrat haelt die Form bewusst von den bewerteten
    # Reihen optisch getrennt, damit der Marker nicht mit einem Befund
    # verwechselt wird. Dieselbe Clustering-Logik wie bei den
    # Leitungs-Ereignissen (Ticket #60).
    for xp, anzahl, beschriftungen in _ereignisse_clustern(
        list(verdikt.marker),
        x,
        lambda e: _MARKER_BESCHRIFTUNG.get(e.typ.value, e.typ.value),
    ):
        if anzahl == 1:
            titel = html.escape(beschriftungen[0])
            teile.append(
                f'<polygon points="{xp:.1f},{_ZEITSTRAHL_MARKER_Y - 4}'
                f" {xp - 4:.1f},{_ZEITSTRAHL_MARKER_Y + 3}"
                f' {xp + 4:.1f},{_ZEITSTRAHL_MARKER_Y + 3}"'
                f' fill="{_MARKER_FARBE}"><title>{titel}</title></polygon>'
            )
        else:
            titel = html.escape(f"{anzahl} Markierungen: " + ", ".join(beschriftungen))
            teile.append(
                f'<polygon points="{xp:.1f},{_ZEITSTRAHL_MARKER_Y - 6}'
                f" {xp - 6:.1f},{_ZEITSTRAHL_MARKER_Y + 4}"
                f' {xp + 6:.1f},{_ZEITSTRAHL_MARKER_Y + 4}"'
                f' fill="{_MARKER_FARBE}" stroke="white" stroke-width="1">'
                f"<title>{titel}</title></polygon>"
            )
            teile.append(
                f'<text x="{xp:.1f}" y="{_ZEITSTRAHL_MARKER_Y + 3}"'
                f' text-anchor="middle" fill="white" font-size="8">{anzahl}</text>'
            )
    # Ueberwachungsluecken erscheinen seit Ticket #118 NICHT mehr als eigene
    # Balken-Reihe (einzelne Luecken sollen laut Nutzervorgabe nicht mehr
    # zeitlich benannt werden) -- ``ueberwachungsluecken`` fliesst weiterhin
    # nur in die Zeitspannen-Berechnung oben ein, damit der Zeitstrahl den
    # vollen ueberwachten Zeitraum abdeckt, auch wenn eine Luecke am Rand
    # liegt. Der ueberwachte Gesamtzeitraum steht stattdessen als Text im
    # Berichtskopf (``_ueberwachter_zeitraum_text``).
    # Zeitachse: Grundlinie plus adaptiv beschriftete Marken, damit der
    # Zeitstrahl ohne Blick in die Tabelle lesbar ist (Nutzer-Feedback) --
    # Intervall passt sich der Zeitraumlaenge an (Ticket #60), sonst
    # entstehen bei mehrwoechigen Zeitraeumen hunderte ueberlappende Marken.
    teile.append(
        f'<line x1="10" y1="{_ZEITSTRAHL_ACHSE_Y}" x2="{breite - 10}"'
        f' y2="{_ZEITSTRAHL_ACHSE_Y}" stroke="#999" />'
    )
    # Marken nahe am rechten Rand ausgelassen (Mindestabstand
    # `_STUNDENMARKE_RAND_ABSTAND`), da sie sonst mit der rechtsbuendigen
    # Enddatum-Beschriftung ueberlappen (Ticket #51).
    fuer_marken_breite = breite - _STUNDENMARKE_RAND_ABSTAND
    for marke, beschriftung_roh in _achsenmarken(start, ende):
        xm = x_dt(marke)
        if xm > fuer_marken_breite:
            continue
        beschriftung = html.escape(beschriftung_roh)
        teile.append(
            f'<line x1="{xm:.1f}" y1="{_ZEITSTRAHL_ACHSE_Y - 4}"'
            f' x2="{xm:.1f}" y2="{_ZEITSTRAHL_ACHSE_Y + 4}" stroke="#999" />'
        )
        teile.append(
            f'<text x="{xm:.1f}" y="{_ZEITSTRAHL_ACHSE_Y + 16}"'
            f' text-anchor="middle" fill="#555">{beschriftung}</text>'
        )
    teile.append(
        f'<text x="10" y="{_ZEITSTRAHL_KOPFZEILE_HOEHE - 4}" fill="#555">'
        f"{html.escape(start.astimezone().strftime('%d.%m.%Y %H:%M'))}</text>"
    )
    teile.append(
        f'<text x="{breite - 10}" y="{_ZEITSTRAHL_KOPFZEILE_HOEHE - 4}"'
        f' text-anchor="end" fill="#555">'
        f"{html.escape(ende.astimezone().strftime('%d.%m.%Y %H:%M'))}</text>"
    )
    if qualitaet_messungen:
        teile.append(_qualitaetsgraph_svg(qualitaet_messungen, x, breite))
    teile.append("</svg>")
    return "".join(teile)


_QUALITAET_SCHWELLE_GELB_FAKTOR = 1.5
_QUALITAET_SCHWELLE_ROT_FAKTOR = 3.0
"""Grobe, medianbasierte Schwellwerte fuer den Qualitaets-Hintergrundstreifen
(Ticket #63): RTT > 1,5x Median gilt als "mittel" (gelb), > 3x Median als
"schlecht" (rot). Bewusst relativ zum eigenen Median statt absoluter
Millisekunden-Grenzwerte -- eine Leitung mit durchgehend 40ms hat einen
anderen "normalen" Bereich als eine mit 5ms, ein fester Schwellwert waere
fuer die eine zu streng, fuer die andere bedeutungslos."""


def _qualitaet_farbe(wert: float, median: float) -> str:
    """Ampelfarbe fuer einen RTT-Wert relativ zum Median (Ticket #63)."""
    if median <= 0:
        return _AMPEL_FARBEN[Ampel.GRUEN]
    verhaeltnis = wert / median
    if verhaeltnis > _QUALITAET_SCHWELLE_ROT_FAKTOR:
        return _AMPEL_FARBEN[Ampel.ROT]
    if verhaeltnis > _QUALITAET_SCHWELLE_GELB_FAKTOR:
        return _AMPEL_FARBEN[Ampel.GELB]
    return _AMPEL_FARBEN[Ampel.GRUEN]


def _qualitaetsgraph_svg(
    qualitaet_messungen: list[Messung], x: Callable[[str], float], breite: int
) -> str:
    """RTT-Verlauf als Linie unterhalb des Zeitstrahls (Ergaenzung Jörg
    2026-07-21 zu Ticket #52/#56): macht die Verbindungsqualitaet ueber die
    Zeit sichtbar, nicht nur einzelne Ereignis-Marker. Nutzt dieselbe
    x-Projektion wie der Rest des Zeitstrahls, damit beide Reihen exakt
    untereinander ausgerichtet sind.

    Seit Ticket #63 zusaetzlich ein farbcodierter Hintergrundstreifen (ein
    Segment je Messwert, medianbasiert gruen/gelb/rot eingefaerbt) -- auf
    einen Blick erfassbar "hier war es durchgehend schlecht", ohne der
    duennen Linie im Detail folgen zu muessen (Problembericht-Prinzip).

    Seit Ticket #154 (EPIC #151): Y-Achse hatte bisher nur den Titel mit
    der Einheit ("...Ping-Laufzeit, ms"), aber keine Skala -- ein Leser
    konnte die Linienhoehe nicht auf einen konkreten ms-Wert beziehen.
    Minimal-/Maximalwert werden deshalb zusaetzlich an den beiden Enden der
    Y-Achse eingeblendet.

    Seit Ticket #158: die Achse ist gegenlaeufig zur ueblichen Lesart
    aufgebaut (``y()`` unten: hoehere RTT = schlechtere Qualitaet = weiter
    UNTEN, "oben ist gut") -- am obersten Punkt steht deshalb der
    LANGSAMSTE, nicht der schnellste Wert. Eine nackte Zahl ("87 ms") ohne
    Bezeichnung liess das missverstehen (Joergs Nutzerfeedback 2026-07-28:
    "welcher wert der oberste wert ... darstellt" war aus dem Bericht
    allein nicht zu beantworten). Die Beschriftung nennt deshalb explizit
    "langsamste"/"schnellste" statt nur der Zahl.
    """
    sortiert = sorted(qualitaet_messungen, key=lambda m: m.ts)
    werte = [m.wert for m in sortiert]
    minimum = min(werte)
    maximum = max(werte)
    spanne = max(maximum - minimum, 1.0)
    sortierte_werte = sorted(werte)
    mitte = len(sortierte_werte) // 2
    median = (
        sortierte_werte[mitte]
        if len(sortierte_werte) % 2 == 1
        else (sortierte_werte[mitte - 1] + sortierte_werte[mitte]) / 2
    )

    def y(wert: float) -> float:
        anteil = (wert - minimum) / spanne
        # Hoehere RTT = schlechtere Qualitaet = weiter UNTEN im Graph
        # (uebliche Lesart "oben ist gut"), daher (1 - anteil).
        return _ZEITSTRAHL_QUALITAET_Y + (1 - anteil) * _ZEITSTRAHL_QUALITAET_HOEHE

    teile = [
        f'<text x="10" y="{_ZEITSTRAHL_QUALITAET_Y - 4}" fill="#555">'
        f"Verbindungsqualitaet (Ping-Laufzeit, ms)</text>",
        f'<text x="10" y="{y(maximum) + 3:.1f}" fill="#999" font-size="9">'
        f"langsamste: {maximum:.0f} ms</text>",
        f'<text x="10" y="{y(minimum) + 3:.1f}" fill="#999" font-size="9">'
        f"schnellste: {minimum:.0f} ms</text>",
    ]
    # Jedes Segment (zwischen zwei aufeinanderfolgenden Messungen) wird nach
    # dem RTT-Wert am linken Rand (Beginn des Segments) eingefaerbt -- der
    # Messwert gilt bis zur naechsten Messung als repraesentativ fuer diesen
    # Abschnitt, analog zu einer Treppenfunktion/step-Interpolation.
    for vorher, nachher in zip(sortiert, sortiert[1:], strict=False):
        x1 = x(vorher.ts)
        x2 = x(nachher.ts)
        farbe = _qualitaet_farbe(vorher.wert, median)
        teile.append(
            f'<rect x="{x1:.1f}" y="{_ZEITSTRAHL_QUALITAET_Y - 2}"'
            f' width="{max(x2 - x1, 1):.1f}"'
            f' height="{_ZEITSTRAHL_QUALITAET_HOEHE + 4}" fill="{farbe}"'
            f' opacity="0.15" />'
        )
    teile.append(
        f'<line x1="10" y1="{_ZEITSTRAHL_QUALITAET_Y}"'
        f' x2="{breite - 10}" y2="{_ZEITSTRAHL_QUALITAET_Y}" stroke="#ddd" />'
    )
    punkte = " ".join(f"{x(m.ts):.1f},{y(m.wert):.1f}" for m in sortiert)
    teile.append(
        f'<polyline points="{punkte}" fill="none" stroke="#1565c0"'
        f' stroke-width="1.5" />'
    )
    return "".join(teile)


def _kennzahlen_zeile(
    verdikt: GesamtVerdikt,
    leitungs_ereignisse: list[Ereignis],
) -> str:
    """Kurze Kennzahlen-Zeile ueber dem Zeitstrahl (Ticket #63, Punkt 4):
    fasst zusammen, was im dargestellten Zeitraum zaehlt, bevor der Leser
    sich durch Zeitstrahl/Tabelle im Detail arbeitet -- Problembericht-
    Prinzip, konsequent auf den ganzen Bericht angewendet (Ticket #64:
    "Positivzustand nicht im Detail, nur in dem Sinne, dass Uebersicht
    entsteht"). Seit Ticket #118 ohne Ueberwachungsluecken-Angabe --
    einzelne Luecken werden nicht mehr genannt, der ueberwachte
    Gesamtzeitraum steht stattdessen im Berichtskopf
    (``_ueberwachter_zeitraum_text``).
    """
    reconnects = sum(
        1 for e in leitungs_ereignisse if e.typ == EreignisTyp.RECONNECT
    )
    resyncs = sum(1 for e in leitungs_ereignisse if e.typ == EreignisTyp.RESYNC)
    problem_verdikte = sum(
        1 for v in verdikt.einzelverdikte if v.ampel != Ampel.GRUEN
    )
    teile = [
        f"{reconnects} Reconnect(s)",
        f"{resyncs} Resync(s)",
        f"{problem_verdikte} Problem-Verdikt(e)",
    ]
    return f'<p class="kennzahlen">{html.escape(" · ".join(teile))}</p>'


def _als_datetime(ts: str) -> datetime:
    wert = datetime.fromisoformat(ts)
    return wert if wert.tzinfo is not None else wert.replace(tzinfo=UTC)


_DETAIL_BESCHRIFTUNG: dict[str, str] = {
    "grund": "Grund",
    "uptime_vorher_s": "Uptime vorher (s)",
    "uptime_nachher_s": "Uptime nachher (s)",
    "ip_wechsel": "IP-Wechsel",
    "down_vorher_kbps": "Downstream vorher (kbit/s)",
    "down_nachher_kbps": "Downstream nachher (kbit/s)",
    "up_vorher_kbps": "Upstream vorher (kbit/s)",
    "up_nachher_kbps": "Upstream nachher (kbit/s)",
    "crc_delta": "CRC-Fehler (Anstieg)",
    "crc_stand": "CRC-Fehler (Zählerstand)",
    "crc_vorher": "CRC-Fehler vorher",
    "crc_nachher": "CRC-Fehler nachher",
    "ziel": "Ping-Ziel",
    "verluste_in_folge": "Verlorene Pings in Folge",
    "rtt_ms": "Laufzeit (ms)",
    "median_ms": "üblicher Wert (ms)",
}


def _ereignis_details_text(ereignis: Ereignis | None) -> str:
    """Formatiert die Rohdetails eines Ereignisses laienverständlich
    beschriftet — für den versierten Leser des Berichts (KONZEPT.md §2)."""
    if ereignis is None or not ereignis.details:
        return "–"
    teile = [
        f"{_DETAIL_BESCHRIFTUNG.get(schluessel, schluessel)}: {wert}"
        for schluessel, wert in ereignis.details.items()
    ]
    return f"{ereignis.typ.value} – " + ", ".join(teile)


_VERDIKT_SAMMELN_MINDESTANZAHL = 2
"""Ab dieser Anzahl gleichlautender GRUEN-Einzelverdikte werden sie in
der Verdikt-Tabelle zu einer Sammelzeile zusammengefasst statt einzeln
aufgelistet (Ticket #64, Problembericht-Prinzip: "Zeitraeume ohne
nennenswerte Stoerung zusammenfassen, Stoerungen detailliert darstellen").
Bei genau einem gruenen Verdikt bietet eine Sammelzeile keinen Vorteil
gegenueber der normalen Zeile -- der Schwellwert verhindert unnoetige
Sonderbehandlung des trivialen Falls."""


def _verdikt_zeile(v: EinzelVerdikt) -> str:
    # Ticket #119: vorfall_ts (intern UTC) wird auf Lokalzeit umgerechnet
    # angezeigt, wie alle anderen nutzersichtbaren Zeitangaben.
    zeitpunkt = _als_datetime(v.vorfall_ts).astimezone().strftime(
        "%d.%m.%Y %H:%M:%S"
    )
    return (
        f"<tr><td>{html.escape(zeitpunkt)}</td>"
        f'<td style="color:{_AMPEL_FARBEN[v.ampel]}">{html.escape(v.bezeichnung)}</td>'
        f"<td>{html.escape(v.klartext)}</td>"
        f"<td>{html.escape(_ereignis_details_text(v.ausschlaggebend))}</td></tr>"
    )


def _verdikt_tabelle(verdikt: GesamtVerdikt) -> str:
    """Baut die Einzel-Verdikt-Tabelle im Problembericht-Prinzip (Ticket
    #64): ROT/GELB-Verdikte (tatsaechliche Auffaelligkeiten) bleiben
    einzeln mit vollen Details sichtbar -- genau dort soll der Bericht
    detailliert sein (KONZEPT.md §1: die Kernfrage ist Problemdiagnose).
    GRUEN-Verdikte ("Leitung war stabil") werden ab
    :data:`_VERDIKT_SAMMELN_MINDESTANZAHL` zu einer einzigen Sammelzeile
    zusammengefasst -- der Leser braucht fuer unauffaellige Perioden keine
    Zeile pro Ereignis, nur den Beleg, dass ueberwacht wurde und nichts
    Nennenswertes vorlag.

    Reihenfolge (G10-Selbstreview): auffaellige Zeilen stehen immer VOR der
    gruenen Sammelzeile, unabhaengig von der chronologischen Reihenfolge im
    Auswertungszeitraum -- bewusst so, im Sinne des Problembericht-Prinzips
    ("Probleme zuerst sichtbar"), nicht ein Uebersehen der Zeitreihenfolge.

    Diese Zusammenfassung ist strikt vom ueberwachten Gesamtzeitraum
    (:func:`_ueberwachter_zeitraum_text`, Ticket #52/#56/#118) getrennt und
    darf damit nicht verwechselt werden: "GRUEN" bedeutet "ueberwacht UND
    unauffaellig" -- der ueberwachte Zeitraum sagt nur, WANN ueberhaupt
    gemessen wurde, nicht ob es dabei Auffaelligkeiten gab.
    """
    if not verdikt.einzelverdikte:
        return "<p>Keine Vorfälle im Auswertungszeitraum aufgezeichnet.</p>"
    gruene = [v for v in verdikt.einzelverdikte if v.ampel == Ampel.GRUEN]
    auffaellige = [v for v in verdikt.einzelverdikte if v.ampel != Ampel.GRUEN]
    zeilen = "".join(_verdikt_zeile(v) for v in auffaellige)
    if len(gruene) >= _VERDIKT_SAMMELN_MINDESTANZAHL:
        # Ticket #119: Lokalzeit statt roher UTC-Zeitstempel.
        zeitpunkte = ", ".join(
            html.escape(
                _als_datetime(v.vorfall_ts).astimezone().strftime("%d.%m.%Y %H:%M:%S")
            )
            for v in gruene
        )
        zeilen += (
            f'<tr><td colspan="4" style="color:{_AMPEL_FARBEN[Ampel.GRUEN]}">'
            f"{len(gruene)}× Leitung war stabil (unauffällig) — Zeitpunkte:"
            f" {zeitpunkte}</td></tr>"
        )
    else:
        zeilen += "".join(_verdikt_zeile(v) for v in gruene)
    return (
        "<table><thead><tr><th>Zeitpunkt</th><th>Verdikt</th>"
        "<th>Erklärung</th><th>Details (für Fortgeschrittene)</th>"
        f"</tr></thead><tbody>{zeilen}</tbody></table>"
    )


_ROHDATEN_ZEILEN_MAX = 200
"""Ab dieser Zeilenzahl wird eine Metrik als Statistik statt als volle
Tabelle dargestellt — bei Ping-/Sync-Messungen alle 2-10s ueber Stunden
kommen sonst zehntausende Zeilen zusammen (real beobachtet: 58613
rtt_ms-Messwerte an einem Tag), was den Bericht unbrauchbar macht."""


def _messung_statistik(metrik: str, werte: list[Messung]) -> str:
    zahlen = sorted(m.wert for m in werte)
    n = len(zahlen)
    minimum = zahlen[0]
    maximum = zahlen[-1]
    mitte = n // 2
    median = (
        zahlen[mitte]
        if n % 2 == 1
        else (zahlen[mitte - 1] + zahlen[mitte]) / 2
    )
    mittelwert = sum(zahlen) / n
    # Ticket #119: Rohdaten-Anhang zeigt seit hier durchgehend Lokalzeit,
    # keine UTC-Ausnahme mehr (frueher Ticket #83) -- Speicherung in der
    # Datenbank bleibt UTC, nur die Anzeige wird umgerechnet.
    von = _als_datetime(werte[0].ts).astimezone().strftime("%d.%m.%Y %H:%M:%S")
    bis = _als_datetime(werte[-1].ts).astimezone().strftime("%d.%m.%Y %H:%M:%S")
    return (
        f"<h3>{html.escape(metrik)}</h3>"
        f"<p>{n} Messwerte von {html.escape(von)} bis"
        f" {html.escape(bis)}. Minimum: {minimum:g}, Maximum:"
        f" {maximum:g}, Median: {median:g}, Mittelwert: {mittelwert:.1f}.</p>"
    )


def _messung_tabelle(metrik: str, werte: list[Messung]) -> str:
    # Ticket #119: Lokalzeit statt des rohen UTC-ISO-Zeitstempels.
    zeilen = "".join(
        f"<tr><td>"
        f"{html.escape(_als_datetime(m.ts).astimezone().strftime('%d.%m.%Y %H:%M:%S'))}"
        f"</td><td>{m.wert}</td></tr>"
        for m in werte
    )
    return (
        f"<h3>{html.escape(metrik)}</h3>"
        f"<table><thead><tr><th>Zeitpunkt</th><th>Wert</th></tr></thead>"
        f"<tbody>{zeilen}</tbody></table>"
    )


def _rohdaten_anhang(messungen: dict[str, list[Messung]]) -> str:
    abschnitte = []
    for metrik, werte in messungen.items():
        if not werte:
            continue
        if len(werte) > _ROHDATEN_ZEILEN_MAX:
            abschnitte.append(_messung_statistik(metrik, werte))
        else:
            abschnitte.append(_messung_tabelle(metrik, werte))
    inhalt = "".join(abschnitte) or "<p>Keine Rohdaten vorhanden.</p>"
    return (
        f"<details><summary>Rohdaten (für Fortgeschrittene)</summary>"
        f"{inhalt}</details>"
    )


def _ueberwachter_zeitraum_text(
    poll_erfolg_messungen: list[Messung],
) -> str:
    """Textabschnitt mit dem tatsaechlich ueberwachten Gesamtzeitraum.

    Ersetzt seit Ticket #118 die fruehere Einzelaufzaehlung von
    Ueberwachungsluecken (Zeitpunkt + Minutenangabe je Luecke) -- die
    fuehrte bei kurzen Luecken zu einer verwirrenden "ca. 0 Minuten"-
    Angabe und war fuer den Nutzer ohnehin nicht die eigentlich relevante
    Information. Relevant ist stattdessen schlicht: in welchem Zeitraum
    wurde ueberhaupt gemessen (von...bis...) -- einzelne Luecken bleiben
    unerwaehnt.

    Leere Messreihe liefert einen leeren String (kein Abschnitt), analog
    zum bisherigen Verhalten bei "keine Luecken".
    """
    if not poll_erfolg_messungen:
        return ""
    zeitpunkte = [_als_datetime(m.ts) for m in poll_erfolg_messungen]
    start = min(zeitpunkte)
    ende = max(zeitpunkte)
    return (
        "<p>Überwacht wurde von"
        f" {html.escape(start.astimezone().strftime('%d.%m.%Y %H:%M'))} bis"
        f" {html.escape(ende.astimezone().strftime('%d.%m.%Y %H:%M'))}.</p>"
    )


def _gesamt_verdikt_text(verdikt: GesamtVerdikt) -> str:
    """Mindestens zwei Saetze Alltagssprache (KONZEPT.md §6.3): der
    Kernverdikt-Klartext (kann selbst schon mehrsaetzig sein) gefolgt von
    einem zusaetzlichen Satz, der ihn in die Gesamtzahl der aufgezeichneten
    Vorfaelle einordnet. Seit Ticket #98 entstehen Vorfaelle direkt aus
    Leitungs-Ereignissen, nicht mehr aus Stoerungs-Markern -- der Text
    unten spricht daher bewusst nicht mehr von "markieren"."""
    if verdikt.mehrheitsbild is None:
        return (
            "Es wurden keine Vorfaelle aufgezeichnet — die Leitung war im"
            " Auswertungszeitraum durchgehend stabil, sofern die"
            " Ueberwachung lief."
        )
    passendes = next(
        (v for v in verdikt.einzelverdikte if v.ampel == verdikt.mehrheitsbild),
        verdikt.einzelverdikte[0],
    )
    anzahl = len(verdikt.einzelverdikte)
    anzahl_mehrheit = sum(
        1 for v in verdikt.einzelverdikte if v.ampel == verdikt.mehrheitsbild
    )
    einheit = "Vorfall" if anzahl == 1 else "Vorfaelle"
    einordnung = (
        f"Das betrifft {anzahl_mehrheit} von {anzahl} aufgezeichneten"
        f" {einheit} in diesem Zeitraum."
    )
    return f"{passendes.klartext} {einordnung}"


_KABEL_HINWEIS_TEXT = (
    "Kabelanschluss erkannt — detaillierte Leitungssignalwerte"
    " (Störabstand, Dämpfung) sind bei Kabelanschlüssen über die"
    " Standardschnittstelle nicht auslesbar. Diese Diagnose stützt sich"
    " bei Kabelanschlüssen auf WAN-Status und Ping-Messung."
)
"""Hinweistext bei Kabel-Anschluss (Ticket #89) -- DOCSIS-Signalwerte sind
ueber TR-064 praktisch nicht erreichbar (dokumentierte Sackgasse, siehe
Docs/KONZEPT_Diagnose-Umsetzung_Stufe-D.md Abschnitt 2). Ohne diesen
Hinweis wuerde "wenig Leitungsdetail" faelschlich als "Leitung ok"
erscheinen (Problembericht-Prinzip)."""


def _kabel_anschluss_erkannt(messungen: dict[str, list[Messung]]) -> bool:
    """Erkennt einen Kabel-Anschluss INDIREKT aus dem Rohdaten-Bestand
    (Ticket #89) -- zum Zeitpunkt der Bericht-Erzeugung besteht KEINE
    aktive TR-064-Verbindung mehr (``bericht_erstellen()`` arbeitet rein
    aus der Datenbank), ``FritzboxZugriff.hat_dsl`` ist daher hier nicht
    verfuegbar und wird nicht extra mitgespeichert.

    Stattdessen: ``monitor.py::_messwerte_speichern`` schreibt
    ``rate_down_kbps`` NUR, wenn ``messwerte.dsl.rate_down_kbps`` nicht
    ``None`` ist -- bei einer reinen Kabel-Box (kein DSL-Service) bleibt
    dieses Feld immer ``None``, es wird also NIE ein ``rate_down_kbps``-
    Messwert geschrieben. Liegen also regulaere ``fritzbox``-Messwerte vor
    (``uptime_s`` als verlaesslicher Beleg dafuer, dass ueberhaupt
    gemessen wurde) OHNE jemals einen ``rate_down_kbps``-Wert, ist das ein
    Kabel-Anschluss. Ohne jegliche ``fritzbox``-Messwerte (z. B. ganz neue
    Installation) wird bewusst NICHT auf Kabel geschlossen -- dafuer fehlt
    die Vergleichsgrundlage.
    """
    return "uptime_s" in messungen and "rate_down_kbps" not in messungen


_LOOKING_GLASS_HINWEIS_TEXT = (
    "Die Tiefenanalyse deutet auf einen möglichen Verlust jenseits der"
    " eigenen Leitung hin. Zur weiteren Prüfung kann ein öffentlicher"
    " Looking-Glass-Dienst genutzt werden (z. B. Suche nach 'looking"
    " glass' + Name des Internetanbieters)."
)
"""Hinweistext bei Backbone-Verdacht (Ticket #91) -- BEWUSST kein
konkreter externer Link/Dienst-Name fest verdrahtet (das waere eine
Empfehlung fuer einen spezifischen Dritt-Anbieter ohne vorherige
Nutzerfreigabe) und BEWUSST kein automatischer externer Abruf -- die
Pruefung wird an den menschlichen (versierten) Leser des Berichts
delegiert (Docs/KONZEPT_Verbindungsdiagnose_Methodenkatalog.md
Abschnitt 6.6)."""


def _backbone_verdacht_erkannt(leitungs_ereignisse: list[Ereignis]) -> bool:
    """Erkennt einen Backbone-Verdacht (Ticket #91) aus dem Ergebnis der
    Pathping-Tiefenanalyse (Ticket B.6/#80): ein
    ``EreignisTyp.TIEFENANALYSE_ERGEBNIS``-Ereignis mit
    ``details["verlust_bis_ziel"] is True`` (durchgaengiger Verlust bis
    zum Endziel, siehe ``monitor.py::_pathping_analyse`` -- ein Verlust
    an einem blossen Zwischenhop zaehlt dort bewusst NICHT als Befund,
    daher genuegt hier eine reine Vorhandenspruefung ohne weitere
    Interpretation des ``hops_gesamt``-Werts).
    """
    return any(
        e.typ is EreignisTyp.TIEFENANALYSE_ERGEBNIS
        and e.details.get("verlust_bis_ziel") is True
        for e in leitungs_ereignisse
    )


def _zeitstrahl_legende(
    hat_sitzungen: bool,
    hat_einzelverdikte: bool,
    hat_leitungs_ereignisse: bool,
    hat_marker: bool,
    hat_qualitaet: bool,
) -> str:
    """Sichtbare, permanente Legende fuer den Zeitstrahl (Ticket #61).

    Vorher gab es fuer die Marker/Balken/Linien im Zeitstrahl nur SVG-
    ``<title>``-Tooltips -- die sind in einem als Datei per Messenger
    verschickten, offline geoeffneten HTML-Bericht (KONZEPT.md §6.3) oft
    nicht auffindbar (kein Mouseover auf einem Smartphone, und selbst am
    Desktop nicht offensichtlich, dass die Marker ueberhaupt interaktiv
    sind). Nutzerfeedback 2026-07-22: "was bedeutet was... alles zur Zeit
    nicht ersichtlich."

    Dynamisch statt statisch: nur Symbole, die im aktuellen Bericht auch
    tatsaechlich vorkommen, werden aufgelistet (z. B. keine Luecken-Zeile,
    wenn keine Ueberwachungsluecken vorlagen) -- ein vollstaendiger Katalog
    aller theoretisch moeglichen Faelle waere fuer den Regelfall (grosses
    gruenes Verdikt, keine Auffaelligkeiten) unnoetig lang.
    """
    eintraege: list[str] = []
    if hat_sitzungen:
        eintraege.append(
            '<span style="display:inline-block;width:14px;height:14px;'
            'background:#90caf9;vertical-align:middle;margin-right:4px;">'
            "</span>Markierter Nutzungszeitraum"
        )
    if hat_einzelverdikte:
        # Seit Ticket #98 entsteht nie mehr ein gruenes Einzelverdikt (jedes
        # Cluster enthaelt per Aufbau mindestens einen auffaelligen Treffer)
        # -- die Legende nennt deshalb nur noch gelb/rot.
        eintraege.append(
            '<span style="display:inline-block;width:12px;height:12px;'
            "border-radius:50%;background:#dbab09;vertical-align:middle;"
            'margin-right:4px;"></span>Vorfall-Verdikt: gelb = Auffälligkeit, '
            '<span style="display:inline-block;width:12px;height:12px;'
            "border-radius:50%;background:#c62828;vertical-align:middle;"
            'margin-left:4px;"></span>rot = Leitung/Provider-Problem'
        )
    if hat_leitungs_ereignisse:
        eintraege.append(
            '<span style="display:inline-block;width:12px;height:12px;'
            f'background:{_LEITUNGSEREIGNIS_FARBE};vertical-align:middle;'
            'margin-right:4px;"></span>Leitungs-Ereignis (Reconnect/Resync/'
            "Fehler-Burst/Ping-Verlust/Latenzspitze) — Zahl im Marker: "
            "mehrere Ereignisse dicht beieinander"
        )
    if hat_marker:
        # Ticket #100: rein visueller Hinweis, bewusst NICHT als Befund
        # formuliert -- "markiert"/"Verdacht" statt "Stoerung".
        eintraege.append(
            '<span style="display:inline-block;width:0;height:0;'
            f"border-left:6px solid transparent;border-right:6px solid"
            f' transparent;border-bottom:9px solid {_MARKER_FARBE};'
            'vertical-align:middle;margin-right:4px;"></span>'
            "Störungs-Marker (vom Nutzer gesetzt oder automatisch) —"
            " reiner Hinweis, ohne Einfluss auf das Verdikt"
        )
    if hat_qualitaet:
        eintraege.append(
            '<span style="display:inline-block;width:14px;height:3px;'
            'background:#1565c0;vertical-align:middle;margin-right:4px;">'
            "</span>Verbindungsqualität (Ping-Laufzeit zur FritzBox) —"
            " Zahlen an der Achse: langsamste (oben) / schnellste (unten)"
            " gemessene Antwortzeit"
        )
        # Ticket #154 (EPIC #151): der farbige Hintergrundstreifen unter der
        # Linie war bisher nirgends erklaert -- ohne diesen Zusatz sah ein
        # Leser nur einen Farbwechsel im Hintergrund, ohne zu wissen, dass
        # er sich relativ zum eigenen Median dieses Berichts bezieht (siehe
        # _qualitaet_farbe-Docstring), nicht auf feste ms-Grenzwerte.
        eintraege.append(
            '<span style="display:inline-block;width:14px;height:10px;'
            f'background:{_AMPEL_FARBEN[Ampel.GELB]};opacity:0.3;'
            'vertical-align:middle;margin-right:4px;"></span>gelb /'
            f' <span style="display:inline-block;width:14px;height:10px;'
            f'background:{_AMPEL_FARBEN[Ampel.ROT]};opacity:0.3;'
            'vertical-align:middle;margin-right:4px;margin-left:4px;">'
            "</span>rot hinterlegt: deutlich langsamer als der eigene"
            " Median dieses Zeitraums (nicht absolut, sondern"
            " leitungsindividuell)"
        )
    if not eintraege:
        return ""
    punkte = "".join(f"<li>{e}</li>" for e in eintraege)
    return f'<ul style="list-style:none;padding-left:0;font-size:0.9em;">{punkte}</ul>'


def erzeuge_bericht(
    verdikt: GesamtVerdikt,
    sitzungen: list[Sitzung],
    messungen: dict[str, list[Messung]],
    leitungs_ereignisse: list[Ereignis] | None = None,
    oeffentliche_ip: str | None = None,
    erzeugt_am: str | None = None,
    poll_erfolg_messungen: list[Messung] | None = None,
    qualitaet_messungen: list[Messung] | None = None,
) -> str:
    """Baut den vollständigen HTML-Bericht als String (kein IO).

    ``leitungs_ereignisse`` sind alle Leitungs-Ereignisse (Reconnect,
    Resync, Fehler-Burst, Ping-Verlust, Latenzspitze) im Auswertungs-
    zeitraum; sie erscheinen im Zeitstrahl als eigene Marker-Reihe
    (KONZEPT.md §6.3), unabhaengig davon, welche davon zu einem
    Einzel-Verdikt gebuendelt wurden (Ticket #98). Stoerungs-Marker
    (``stoerung_manuell``/``stoerung_vermutet``) kommen ueber
    ``verdikt.marker`` (Ticket #100) und erscheinen als eigene, dritte
    Reihe -- rein visueller Hinweis, OHNE Einfluss auf
    ``verdikt.einzelverdikte``.

    ``poll_erfolg_messungen`` (Ticket #52/#56) sind die Herzschlag-
    Messwerte aus ``monitor.py`` (Ticket #54) -- daraus wird der
    tatsaechlich ueberwachte Gesamtzeitraum ermittelt (Ticket #118: "von
    ... bis ...", ohne einzelne Luecken zu benennen) und in die
    Zeitstrahl-Zeitspanne einbezogen, damit ein gruenes Gesamt-Verdikt
    nicht faelschlich als "durchgehend ueberwacht" verstanden werden kann.
    ``qualitaet_messungen`` (Ergaenzung Jörg 2026-07-21) sind RTT-Messungen
    (z. B. ``ping:fritz.box``), die als Verlaufslinie parallel zum
    Zeitstrahl dargestellt werden. Beide optional (``None``/leer bedeutet:
    entsprechender Bereich wird ausgelassen).
    """
    leitungs_ereignisse = leitungs_ereignisse or []
    poll_erfolg_messungen = poll_erfolg_messungen or []
    qualitaet_messungen = qualitaet_messungen or []
    ueberwachungsluecken = ueberwachungsluecken_finden(poll_erfolg_messungen)
    erzeugt_am = erzeugt_am or datetime.now(UTC).isoformat(timespec="seconds")
    # Ticket #119: "Erzeugt am" zeigt Lokalzeit -- erzeugt_am ist intern
    # weiterhin ein UTC-ISO-Zeitstempel (Parametervertrag unveraendert),
    # nur die Anzeige wird umgerechnet.
    erzeugt_am_lokal = _als_datetime(erzeugt_am).astimezone().strftime(
        "%d.%m.%Y %H:%M:%S"
    )
    ip_zeile = ""
    if oeffentliche_ip:
        maskiert = html.escape(maskiere_ip(oeffentliche_ip))
        ip_zeile = f"<p>Öffentliche IP zum Erzeugungszeitpunkt: {maskiert}</p>"
    empfehlung_zeile = ""
    if verdikt.handlungsempfehlung:
        empfehlung_text = html.escape(verdikt.handlungsempfehlung)
        empfehlung_zeile = f"<h2>Empfehlung</h2><p>{empfehlung_text}</p>"
    kabel_hinweis_zeile = ""
    if _kabel_anschluss_erkannt(messungen):
        kabel_hinweis_zeile = f"<p>{html.escape(_KABEL_HINWEIS_TEXT)}</p>"
    looking_glass_hinweis_zeile = ""
    if _backbone_verdacht_erkannt(leitungs_ereignisse):
        looking_glass_hinweis_zeile = (
            f"<p>{html.escape(_LOOKING_GLASS_HINWEIS_TEXT)}</p>"
        )
    zeitraum_zeile = _ueberwachter_zeitraum_text(poll_erfolg_messungen)
    legende = _zeitstrahl_legende(
        hat_sitzungen=bool(sitzungen),
        hat_einzelverdikte=bool(verdikt.einzelverdikte),
        hat_leitungs_ereignisse=bool(leitungs_ereignisse),
        hat_marker=bool(verdikt.marker),
        hat_qualitaet=bool(qualitaet_messungen),
    )
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
<meta charset="utf-8">
<title>Leitungsbericht</title>
{KI_KENNZEICHNUNG_META_TAGS}
<style>
body {{ font-family: sans-serif; max-width: 800px; margin: 2em auto; color: #222; }}
h1 {{ font-size: 1.4em; }}
table {{ border-collapse: collapse; width: 100%; margin: 1em 0; }}
td, th {{ border: 1px solid #ccc; padding: 4px 8px; text-align: left; }}
details {{ margin-top: 2em; }}
.kennzahlen {{ color: #555; font-size: 0.9em; margin: 0.3em 0 0.8em; }}
.ki-hinweis {{ background: #eef4ff; border: 1px solid #b8d0f0; border-radius: 4px;
  padding: 0.6em 0.9em; font-size: 0.9em; margin-bottom: 1em; }}
.rechtlicher-hinweis {{ color: #555; font-size: 0.85em; margin-top: 2.5em;
  padding-top: 0.8em; border-top: 1px solid #ddd; }}
</style>
</head>
<body>
<div class="ki-hinweis">{html.escape(KI_KENNZEICHNUNG_HINWEIS)}</div>
<h1>Leitungsbericht</h1>
<p>Erzeugt am {html.escape(erzeugt_am_lokal)}</p>
<p class="kennzahlen">{html.escape(ZEITZONEN_HINWEIS)}</p>
{ip_zeile}
{zeitraum_zeile}
<h2>Gesamt-Verdikt</h2>
<p>{html.escape(_gesamt_verdikt_text(verdikt))}</p>
{kabel_hinweis_zeile}
{looking_glass_hinweis_zeile}
<h2>Zeitstrahl</h2>
{_kennzahlen_zeile(verdikt, leitungs_ereignisse)}
{_zeitstrahl_svg(
    sitzungen, verdikt, leitungs_ereignisse, ueberwachungsluecken, qualitaet_messungen
)}
{legende}
<h2>Einzel-Verdikte</h2>
{_verdikt_tabelle(verdikt)}
{empfehlung_zeile}
{_rohdaten_anhang(messungen)}
<p class="rechtlicher-hinweis">{html.escape(RECHTLICHER_HINWEIS)}</p>
</body>
</html>
"""


def schreibe_bericht(
    inhalt: str, ziel_verzeichnis: Path, jetzt: datetime | None = None
) -> Path:
    """Schreibt den Bericht als Datei; liefert den vollen Pfad.

    ``jetzt`` bestimmt das Datum im Dateinamen (Default: aktueller
    Zeitpunkt) -- injizierbar fuer deterministische Tests (Ticket #53:
    vorher fest ``datetime.now()``, dadurch schlug der zugehoerige Test
    bei jedem Systemdatumswechsel fehl, unabhaengig vom sonst bereits
    injizierbaren ``jetzt``-Parameter in ``tray.py::bericht_erstellen``).
    """
    zeitpunkt = jetzt or datetime.now()
    dateiname = f"Leitungsbericht_{zeitpunkt.strftime('%Y-%m-%d')}.html"
    ziel_pfad = ziel_verzeichnis / dateiname
    ziel_pfad.write_text(inhalt, encoding="utf-8")
    logger.info("Bericht geschrieben: %s", ziel_pfad)
    return ziel_pfad
