"""Tray-Zustandslogik, Hauptfenster und pystray-Anbindung
(Docs/KONZEPT.md §6.2, §5.4, §6.3; Ticket #47, #48).

Die Ampel-Logik (:class:`TrayZustand`) ist bewusst frei von GUI-
Abhaengigkeiten und dadurch ohne Mocks testbar. :class:`HauptFenster`
(Ticket #47) verdrahtet sie mit einem dauerhaften tkinter-Fenster -- der
primaeren, immer vorhandenen Bedienoberflaeche (KONZEPT.md §6.2). Die
duenne pystray-Bindung (:class:`TrayIcon`) bleibt bestehen, wird aber zu
einer optionalen Zusatzfunktion (siehe deren Klassendocstring).

Ebenso ist die Bericht-Erstellung (Ticket #31, KONZEPT.md §6.3) in eine
reine Fachlogik-Funktion (:func:`bericht_erstellen`, liest Speicher +
korreliert + erzeugt HTML + schreibt Datei) und eine duenne GUI-Anbindung
(:func:`_bericht_knopf_gedrueckt`, oeffnet zusaetzlich den Browser) geteilt
-- derselbe Trennungsansatz wie bei :func:`stoerung_markieren`.

**Einloggen-Knopf (Ticket #48):** :class:`LoginZustand` ist die GUI-freie
Entscheidungslogik des Re-Login-Dialogs (Auswahl gespeichertes Passwort vs.
neue Eingabe, Live-Test vor dem Speichern) -- analog zu
:class:`fritzboxanalyse.einrichtung.AssistentZustand`, aber bewusst als
eigene, schlankere Klasse statt Wiederverwendung von ``AssistentZustand``
selbst: der Ersteinrichtungs-Assistent ist ein mehrseitiger Wizard
(Begruessung/Verbindung/Fertig, KONZEPT.md §6.1) mit Autostart-Checkbox und
Deaktivierung des "Weiter"-Knopfs bis zum ersten Erfolg -- fuer ein
Re-Login mitten im Betrieb (schon verbunden, nur neu/anders anmelden) ist
davon nur der Verbindungstest-Schritt relevant. Eine eigene, kleinere
Klasse vermeidet, ``AssistentZustand`` um Re-Login-Sonderfaelle zu
erweitern, die fuer die Ersteinrichtung sinnlos waeren (z. B. "gespeichertes
Passwort verwenden" gibt es dort nicht, weil beim ersten Start per
Definition noch keins existiert). Die zugrundeliegende Fachlogik
(``verbinden_mit_fallback``, ``passwort_speichern``, ``passwort_lesen``,
``zugangsdaten_bekannt``) wird unveraendert wiederverwendet, nicht
dupliziert. :class:`LoginDialog` ist die duenne tkinter-Huelle dazu, analog
:class:`~fritzboxanalyse.einrichtung.EinrichtungsFenster`.
"""

import logging
import time
import tkinter as tk
import webbrowser
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from tkinter import filedialog, messagebox
from typing import Final

import pystray
from PIL import Image, ImageDraw

from fritzboxanalyse.bericht import (
    _LEITUNGSEREIGNIS_FARBE,  # noqa: PLC2701
    KI_KENNZEICHNUNG_HINWEIS,
    ZEITZONEN_HINWEIS,
    erzeuge_bericht,
    schreibe_bericht,
)
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxVerbinder,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
    verbinden_mit_fallback,
)
from fritzboxanalyse.konfig import (
    AnwendungsMarkerModus,
    Konfiguration,
    anwendungs_marker_speichern,
    konfiguration_laden,
    passwort_lesen,
    pfad_zu_prozessname,
)
from fritzboxanalyse.korrelation import korrelieren
from fritzboxanalyse.speicher import EreignisTyp, Messung, Sitzung, Speicher
from fritzboxanalyse.statusbericht import (
    StatusberichtDaten,
    erzeuge_statusbericht,
    schreibe_statusbericht,
)

__all__ = [
    "AMPEL_AKTUALISIERUNG_MS",
    "AUFFAELLIGKEIT_FENSTER_S",
    "BERICHT_ZEITRAUM_TAGE",
    "MESSUNG_QUELLEN_METRIKEN",
    "Ampel",
    "HILFE_TEXT",
    "HauptFenster",
    "HilfeDialog",
    "LoginDialog",
    "LoginErgebnis",
    "LoginZustand",
    "TrayIcon",
    "TrayZustand",
    "anwendungs_marker_pfad_uebernehmen",
    "anwendungs_marker_statustext",
    "anwendungs_marker_umschalten",
    "bericht_erstellen",
    "statusbericht_erstellen",
    "stoerung_markieren",
]

logger = logging.getLogger(__name__)

AUFFAELLIGKEIT_FENSTER_S = 300.0
"""Ein Ereignis faerbt die Ampel fuer diese Dauer gelb (5 Minuten)."""

NICHT_ERREICHBAR_SCHWELLE_S = 600.0
"""FritzBox laenger als diese Dauer unerreichbar -> grau (KONZEPT.md §6.2)."""


class Ampel(StrEnum):
    """Tray-Icon-/Live-Status-Farbe (Programmlaufzeit-Zustand).

    Namensgleich, aber INHALTLICH UNABHAENGIG von ``korrelation.py::Ampel``
    (Verdikt-Farbe fuer einzelne, im Nachhinein bewertete Vorfaelle im
    Bericht, KONZEPT.md §5.5) -- unterschiedliche Module, unterschiedlicher
    Zweck (Live-Zustand vs. rueckblickende Vorfall-Bewertung), zufaellig
    gleicher Klassenname. Nicht verwechseln, nicht zusammenfuehren.
    """

    GRUEN = "gruen"
    GELB = "gelb"
    GRAU = "grau"
    ROT = "rot"
    """Der FritzBox-Poll-Thread selbst ist gestorben (Ticket #65) -- ein
    PROGRAMMFEHLER, kein Leitungsproblem. Muss unmissverstaendlich von
    GRAU (Leitung/FritzBox laenger nicht erreichbar, Programm laeuft
    normal weiter) unterschieden werden: GRAU behebt sich von selbst,
    sobald die FritzBox wieder da ist, ROT nicht -- ein Neustart des
    Programms ist noetig."""


EREIGNISLISTE_MAX: Final[int] = 50
"""Obergrenze der in :class:`TrayZustand` gehaltenen juengsten Ereignisse
(Ticket #50, Akzeptanzkriterium (e)). 50 Eintraege decken bei den
haeufigsten Ereignisarten (Ping-Verlust, Latenzspitze, KONZEPT.md §5.2) auch
realistisch mehrere Stunden Dauerbetrieb ab, ohne dass der
Speicherverbrauch bei einem dauerhaft laufenden Hintergrundprogramm
(KONZEPT.md: Autostart mit Windows) unbegrenzt waechst -- eine `deque` mit
`maxlen` verwirft aeltere Eintraege automatisch, kein manuelles Trimmen
noetig."""

_EREIGNIS_ALLTAGSTEXT: dict[EreignisTyp, str] = {
    EreignisTyp.RECONNECT: "Verbindung neu aufgebaut",
    EreignisTyp.RESYNC: "Leitung neu synchronisiert",
    EreignisTyp.FEHLERBURST: "Übertragungsfehler auf der Leitung",
    EreignisTyp.PING_VERLUST_WAN: "Kurz keine Verbindung zum Internet",
    EreignisTyp.PING_VERLUST_LAN: "Kurz keine Verbindung zur FritzBox",
    EreignisTyp.LATENZSPITZE: "Kurzzeitig langsame Verbindung",
    EreignisTyp.STOERUNG_MANUELL: "Stoerung manuell gemeldet",
    EreignisTyp.STOERUNG_VERMUTET: "Moeglicher Stoerungsfall erkannt",
    EreignisTyp.SNR_EINBRUCH: "Stoerabstand der Leitung eingebrochen",
    EreignisTyp.LOG_ZEILE: "Neuer Eintrag im FritzBox-Ereignisprotokoll",
    EreignisTyp.GERAET_NEUSTART: "FritzBox wurde neu gestartet",
    EreignisTyp.WINDOWS_NETZWERK_EVENT: "Windows meldet ein Netzwerkereignis",
    EreignisTyp.TIEFENANALYSE_ERGEBNIS: "Automatische Tiefenanalyse durchgefuehrt",
    EreignisTyp.WLAN_KANALWECHSEL: "WLAN-Kanal wurde gewechselt",
    EreignisTyp.ZEITABWEICHUNG_ERKANNT: "PC-Uhr weicht von der FritzBox-Zeit ab",
}
"""Alltagssprachliche Uebersetzung fuer die Live-Ereignisliste im
Hauptfenster (Ticket #50, Akzeptanzkriterium (d)) -- angelehnt an
``bericht.py::_LEITUNGSEREIGNIS_BESCHRIFTUNG``, aber bewusst nicht
dieselben Texte: der Bericht richtet sich an den "versierten Leser"
(KONZEPT.md §2, z. B. "Fehler-Burst"), waehrend diese Liste direkt vom
Laien im laufenden Betrieb gelesen wird und daher vollstaendige,
alltagssprachliche Saetze braucht (analog ``TrayZustand.status_satz()``)."""


_STOERUNGS_EREIGNIS_TYPEN = frozenset(
    {EreignisTyp.STOERUNG_MANUELL, EreignisTyp.STOERUNG_VERMUTET}
)

_LIVE_LOG_AUSGESCHLOSSENE_TYPEN = frozenset({EreignisTyp.LATENZSPITZE})
"""Ereignistypen, die zwar weiterhin in der Datenbank/im HTML-Bericht
aufgezeichnet werden, aber NICHT in der Live-Ereignisliste des
Hauptfensters erscheinen (Ticket #160, EPIC #159).

LATENZSPITZE wird rein relativ zum eigenen gleitenden 5-Minuten-Median
ausgeloest (ereignisse.py::_pruefe_antwort) -- ohne jede Aussage, OB die
Verzoegerung an normaler eigener Netzwerkauslastung, der FritzBox, dem
Provider oder dem Internet insgesamt liegt. Als Einzelmeldung
("Kurzzeitig langsame Verbindung") suggerierte das eine Aussagekraft,
die die Messmethode fachlich nicht liefern kann (Nutzerfeedback Joerg
2026-07-28), und flutete durch die haeufige Ausloesung bei schwankender
Auslastung das begrenzte Live-Log (EREIGNISLISTE_MAX), sodass
wichtigere Ereignisse (Reconnect/Resync/Ping-Verlust) verdraengt wurden.
Ersatzdarstellung: kontinuierlicher Live-Ping-Graph (Ticket #161)."""

_MINI_ZEITSTRAHL_STOERUNG_FARBE = "#c62828"
"""Farbe fuer Stoerungs-Marker im Mini-Zeitstrahl (Ticket #62) --
dieselbe Rot-Farbe wie das ROT-Ampel-Verdikt in bericht.py, damit sie sich
im schnellen Statusfenster-Ueberblick deutlich von den
Leitungsereignis-Markern (_LEITUNGSEREIGNIS_FARBE, lila) abheben. Rein
optische Hervorhebung im Mini-Zeitstrahl -- unabhaengig davon, dass
Stoerungs-Marker seit KONZEPT.md v2.11 §5.4 keinen Einfluss mehr auf die
Verdikt-Berechnung selbst haben (Ticket #98/#100, siehe korrelation.py/
bericht.py)."""


def _mini_zeitstrahl_farbe(typ: EreignisTyp) -> str:
    """Marker-Farbe fuer den Mini-Zeitstrahl (Ticket #62), konsistent mit
    den in bericht.py (Ticket #60/#61) etablierten Farben."""
    if typ in _STOERUNGS_EREIGNIS_TYPEN:
        return _MINI_ZEITSTRAHL_STOERUNG_FARBE
    return _LEITUNGSEREIGNIS_FARBE


def _mini_zeitstrahl_marker(
    ereignisse: list["EreignisEintrag"],
    jetzt: datetime,
    fenster_minuten: int,
) -> list[tuple[float, "EreignisEintrag"]]:
    """Ermittelt (x-Anteil, Eintrag)-Paare fuer Ereignisse innerhalb des
    letzten ``fenster_minuten``-Zeitfensters (Ticket #62).

    Reine Funktion (GUI-frei testbar), eigenstaendig von
    ``bericht.py::_zeitstrahl_svg`` (dort bleibt der volle, historische
    Zeitstrahl unveraendert, siehe Ticket-Text "kein Ersatz"). ``x-Anteil``
    ist 0.0 (Fensteranfang, vor ``fenster_minuten``) bis 1.0 (jetzt) --
    Ereignisse ausserhalb des Fensters werden weggelassen.
    """
    fenster_start = jetzt - timedelta(minutes=fenster_minuten)
    # max(..., 1.0) analog zum etablierten Muster in bericht.py::_zeitstrahl_svg
    # (spanne_s) -- schuetzt gegen Division durch Null bei fenster_minuten=0,
    # ein theoretischer Randfall (die einzige Aufrufstelle nutzt die feste
    # Konstante MINI_ZEITSTRAHL_FENSTER_MINUTEN=30), aber die Funktion ist
    # eine oeffentliche, eigenstaendig testbare Signatur.
    fenster_s = max(fenster_minuten * 60, 1.0)
    marker: list[tuple[float, EreignisEintrag]] = []
    for eintrag in ereignisse:
        if eintrag.zeitpunkt < fenster_start or eintrag.zeitpunkt > jetzt:
            continue
        anteil = (eintrag.zeitpunkt - fenster_start).total_seconds() / fenster_s
        marker.append((anteil, eintrag))
    return marker


@dataclass(frozen=True, slots=True)
class EreignisEintrag:
    """Ein einzelner Eintrag der Live-Ereignisliste (Ticket #50).

    ``sequenz`` (Ticket #105) ist eine monoton steigende, pro
    ``TrayZustand``-Instanz eindeutige Nummer -- OHNE sie waeren zwei
    Eintraege mit identischem ``(zeitpunkt, typ)`` (real beobachtet:
    mehrere ``stoerung_vermutet`` binnen derselben Sekunde bei einem
    DSL-Resync) nicht unterscheidbar. ``_neue_ereignisse_seit()`` verliess
    sich vorher auf ``list.index()``, das bei solchen Duplikaten den
    FALSCHEN (weil ersten von vorn gefundenen) Eintrag traf und dadurch
    tatsaechlich neue Ereignisse aus der Live-Anzeige verschluckte."""

    zeitpunkt: datetime
    typ: EreignisTyp
    sequenz: int = 0

    def alltagstext(self) -> str:
        """Uhrzeit + alltagssprachliche Beschreibung, z. B. ``"14:32 —
        Verbindung neu aufgebaut"``.

        Zeigt die LOKALE Uhrzeit (Ticket #83) -- ``self.zeitpunkt`` ist
        intern durchgehend UTC (``TrayZustand.wanduhr``), eine rohe
        ``strftime`` darauf haette ohne Umrechnung faelschlich die
        UTC-Stunde als Lokalzeit dargestellt (real so beim Vorfall vom
        2026-07-22 aufgetreten, siehe Ticket #65: 12:12 UTC wurde als
        "12:12" angezeigt, obwohl lokal 14:12 war). Kein "(Lokalzeit)"-
        Zusatz an jeder einzelnen Zeile -- der Hinweis steht einmalig im
        Statusfenster (siehe ``ZEITZONEN_HINWEIS``)."""
        beschreibung = _EREIGNIS_ALLTAGSTEXT.get(self.typ, self.typ.value)
        return f"{self.zeitpunkt.astimezone().strftime('%H:%M')} — {beschreibung}"


def _live_log_relevant(eintraege: list[EreignisEintrag]) -> list[EreignisEintrag]:
    """Filtert Ereignistypen heraus, die nicht in der Live-Ereignisliste
    erscheinen sollen (siehe :data:`_LIVE_LOG_AUSGESCHLOSSENE_TYPEN`).

    Reine Funktion (GUI-frei testbar) -- bewusst getrennt von
    :func:`_zeilen_mit_datumstrennzeilen`, die als reine Formatierfunktion
    kein Live-Log-spezifisches Wissen ueber AUSGESCHLOSSENE Typen haben
    soll (z. B. wird dieselbe Funktion nicht fuer den HTML-Bericht
    gebraucht, der LATENZSPITZE weiterhin unveraendert zeigt)."""
    return [e for e in eintraege if e.typ not in _LIVE_LOG_AUSGESCHLOSSENE_TYPEN]


def _neue_ereignisse_seit(
    aktuelle: list[EreignisEintrag], letzter_bekannter: EreignisEintrag | None
) -> list[EreignisEintrag]:
    """Ermittelt die seit ``letzter_bekannter`` neu hinzugekommenen Eintraege.

    Reine Funktion (GUI-frei testbar), ausgelagert aus
    ``HauptFenster._ereignisliste_aktualisieren`` (Ticket #50). ``aktuelle``
    ist neueste-zuerst (wie :attr:`TrayZustand.juengste_ereignisse`
    liefert). Vergleicht gegen die ``sequenz`` des zuletzt bekannten
    Eintrags, nicht gegen eine Anzahl (G10-Selbstreview MR !37, echter Bug
    in der ersten Fassung): sobald :data:`EREIGNISLISTE_MAX` erreicht ist,
    faellt bei jedem neuen Ereignis ein altes aus der zugrundeliegenden
    ``deque`` heraus -- die Gesamtlaenge von ``juengste_ereignisse`` bleibt
    dann konstant, obwohl tatsaechlich ein neues Ereignis dazukam. Ein
    reiner Laengenvergleich haette die Liste ab diesem Punkt fuer immer
    eingefroren.

    **Sequenznummer statt Werte-Vergleich (Ticket #105):** Die fruehere
    Fassung suchte ``letzter_bekannter`` per ``list.index()`` -- das
    vergleicht ``EreignisEintrag`` nach WERT (``zeitpunkt``, ``typ``).
    Treten binnen kurzer Zeit mehrere Ereignisse desselben Typs zum
    exakt gleichen Zeitpunkt auf (real beobachtet: mehrere
    ``stoerung_vermutet`` binnen derselben Sekunde bei einem echten
    DSL-Resync, siehe Bericht_2026-07-25_Funktionstest-DSL-Resync.md),
    fand ``index()`` den FALSCHEN (naemlich den ersten von vorn
    gefundenen, waehrend ``aktuelle`` neueste-zuerst sortiert ist)
    identisch aussehenden Eintrag und verschluckte dadurch alle
    dazwischenliegenden tatsaechlich neuen Ereignisse aus der Live-
    Anzeige -- der Mini-Zeitstrahl war davon NICHT betroffen, da er bei
    jedem Tick komplett neu gezeichnet wird statt inkrementell zu
    vergleichen.
    """
    if not aktuelle:
        return []
    if letzter_bekannter is None:
        return aktuelle
    neue = [e for e in aktuelle if e.sequenz > letzter_bekannter.sequenz]
    if len(neue) == len(aktuelle):
        # letzter_bekannter kommt in aktuelle gar nicht mehr vor (mehr als
        # EREIGNISLISTE_MAX neue Ereignisse seit dem letzten Tick, oder er
        # ist aus der deque herausgefallen) -- alle aktuellen Eintraege
        # sind dann neu gegenueber dem, was die GUI zuletzt gesehen hat.
        return aktuelle
    return neue


def _zeilen_mit_datumstrennzeilen(
    neue_eintraege: list[EreignisEintrag],
    naechstes_bekanntes_datum: date | None,
) -> list[str]:
    """Baut die in ``tk.Listbox``-Einfuegereihenfolge (aeltester zuerst,
    passend zu ``insert(0, ...)``) sortierten Anzeigezeilen fuer
    ``neue_eintraege``, samt Datumstrennzeilen bei jedem Tageswechsel
    (Ticket #57).

    Reine Funktion (GUI-frei testbar), von beiden Aufrufern
    (``_ereignisliste_befuellen``/``_ereignisliste_aktualisieren``)
    gemeinsam genutzt.

    ``neue_eintraege`` ist neueste-zuerst (wie ``juengste_ereignisse``/
    ``_neue_ereignisse_seit`` liefern). ``naechstes_bekanntes_datum`` ist
    das Datum des in der Listbox direkt darueber bereits vorhandenen
    Eintrags (``None`` bei einer leeren Liste, z. B. beim allerersten
    Aufruf) -- noetig, damit auch der Uebergang vom neuesten neuen Eintrag
    zum aeltesten bereits angezeigten Eintrag eine Trennzeile bekommt, falls
    sich dort das Datum aendert.

    **Entscheidung Trennzeile statt Datum je Eintrag** (Ticket #57,
    Nutzerfeedback 2026-07-22: "nicht klar erkennbar, ob Sortierung falsch
    ist oder Eintraege ueber mehrere Tage gehen"): ein Datum bei jeder Zeile
    ("22.07.2026 14:32 — ...") waere im ueblichen Fall (ueberwiegend
    gleiches Datum) unnoetig unruhig zu lesen -- eine Trennzeile nur beim
    tatsaechlichen Wechsel zeigt die Information dort, wo sie gebraucht
    wird (gleiches Prinzip wie Tagesueberschriften in Chat-/Log-
    Oberflaechen).
    """
    if not neue_eintraege:
        return []
    # Chronologisch aufsteigend durchgehen (aeltester zuerst), damit die
    # Trennzeile VOR dem ersten Eintrag eines neuen Tages eingefuegt wird --
    # das entspricht der Reihenfolge, in der insert(0, ...) die Zeilen von
    # unten nach oben in die Listbox schreibt.
    aufsteigend = list(reversed(neue_eintraege))
    zeilen: list[str] = []
    vorheriges_datum: date | None = None
    for eintrag in aufsteigend:
        # Lokales Datum (Ticket #83) -- konsistent mit der lokalen Uhrzeit
        # in alltagstext(), sonst koennte ein Ereignis kurz nach Mitternacht
        # lokal (aber noch am Vortag in UTC) an der falschen Datumszeile
        # einsortiert erscheinen.
        aktuelles_datum = eintrag.zeitpunkt.astimezone().date()
        if vorheriges_datum is not None and aktuelles_datum != vorheriges_datum:
            zeilen.append(_datumstrennzeile(aktuelles_datum))
        zeilen.append(eintrag.alltagstext())
        vorheriges_datum = aktuelles_datum
    if (
        naechstes_bekanntes_datum is not None
        and vorheriges_datum is not None
        and naechstes_bekanntes_datum != vorheriges_datum
    ):
        zeilen.append(_datumstrennzeile(naechstes_bekanntes_datum))
    return zeilen


def _datumstrennzeile(datum: date) -> str:
    return f"— {datum.strftime('%d.%m.%Y')} —"


@dataclass(slots=True)
class TrayZustand:
    """Reine Zustandslogik fuer das Tray-Icon; ohne GUI-Abhaengigkeit testbar.

    ``jetzt`` ist injizierbar (Standard: :func:`time.monotonic`), damit
    Tests ohne echtes Warten auskommen. ``wanduhr`` ist getrennt injizierbar
    (Standard: ``lambda: datetime.now(UTC)``) -- ``time.monotonic()`` liefert
    bewusst keine Wanduhrzeit (nur eine monotone Sekundenzahl fuer
    Intervall-/Schwellwertvergleiche, unempfindlich gegen Systemuhr-
    Verstellung), fuer die Anzeige "seit HH:MM" (Ticket #55) wird aber eine
    echte Uhrzeit gebraucht -- daher zwei getrennte Zeitquellen statt eine
    fuer beide Zwecke zu ueberladen.
    """

    jetzt: Callable[[], float] = field(default=time.monotonic)
    wanduhr: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    _letzte_auffaelligkeit: float | None = field(default=None, init=False)
    _letzter_erfolgreicher_poll: float | None = field(default=None, init=False)
    _letzter_erfolgreicher_poll_wanduhr: datetime | None = field(
        default=None, init=False
    )
    _ereignisse: deque[EreignisEintrag] = field(
        default_factory=lambda: deque(maxlen=EREIGNISLISTE_MAX), init=False
    )
    _naechste_ereignis_sequenz: int = field(default=0, init=False)
    _poll_thread_tot: bool = field(default=False, init=False)

    def poll_erfolgreich(self) -> None:
        """Meldet einen erfolgreichen FritzBox-Poll (Erreichbarkeit)."""
        self._letzter_erfolgreicher_poll = self.jetzt()
        self._letzter_erfolgreicher_poll_wanduhr = self.wanduhr()

    def poll_thread_tot_gemeldet(self) -> None:
        """Meldet, dass der FritzBox-Poll-Thread selbst gestorben ist
        (Ticket #65) -- ein PROGRAMMFEHLER (der Watchdog aus Ticket #67,
        ``Monitor.tote_threads_melden``, hat das erkannt), kein blosses
        Leitungsproblem. Endgueltig fuer die Laufzeit dieses
        ``TrayZustand``: es gibt keinen Weg zurueck ausser einem
        Programmneustart, daher kein Gegenstueck-Reset-Aufruf noetig.
        """
        self._poll_thread_tot = True

    def ereignis_gemeldet(self, typ: EreignisTyp) -> None:
        """Meldet ein waehrend des Betriebs erkanntes Ereignis.

        Haelt den Ereignistyp seit Ticket #50 zusaetzlich in einer
        begrenzten Liste (:attr:`juengste_ereignisse`) fest -- vorher
        wurde ``typ`` bewusst verworfen (``del typ``), da nur die
        Ampellogik ihn brauchte. Fuer die Live-Ereignisliste im
        Hauptfenster wird er jetzt zusaetzlich gebraucht.
        """
        self._letzte_auffaelligkeit = self.jetzt()
        self._ereignisse.appendleft(
            EreignisEintrag(self.wanduhr(), typ, self._naechste_ereignis_sequenz)
        )
        self._naechste_ereignis_sequenz += 1

    @property
    def juengste_ereignisse(self) -> list[EreignisEintrag]:
        """Bis zu :data:`EREIGNISLISTE_MAX` juengste Ereignisse, neueste zuerst."""
        return list(self._ereignisse)

    @property
    def ampel(self) -> Ampel:
        """Aktuelle Ampelfarbe nach den Regeln aus KONZEPT.md §6.2."""
        if self._poll_thread_tot:
            return Ampel.ROT
        if self._nicht_erreichbar_seit() is not None and (
            self._nicht_erreichbar_seit() or 0.0
        ) >= NICHT_ERREICHBAR_SCHWELLE_S:
            return Ampel.GRAU
        if (
            self._letzte_auffaelligkeit is not None
            and self.jetzt() - self._letzte_auffaelligkeit < AUFFAELLIGKEIT_FENSTER_S
        ):
            return Ampel.GELB
        return Ampel.GRUEN

    def _nicht_erreichbar_seit(self) -> float | None:
        if self._letzter_erfolgreicher_poll is None:
            return None
        return self.jetzt() - self._letzter_erfolgreicher_poll

    @property
    def dauerhaft_nicht_erreichbar(self) -> bool:
        """``True`` genau dann, wenn der dezente Hinweis (§6.2) faellig ist."""
        return self.ampel is Ampel.GRAU

    def status_satz(self) -> str:
        """Ein Satz Alltagssprache fuer das Statusfenster (KONZEPT.md §6.2)."""
        match self.ampel:
            case Ampel.GRUEN:
                return "Alles gut, deine Verbindung wird beobachtet."
            case Ampel.GELB:
                return "Kurz eine Auffaelligkeit auf der Leitung - wird beobachtet."
            case Ampel.GRAU:
                return "Deine FritzBox ist seit laengerem nicht erreichbar."
            case Ampel.ROT:
                # Ticket #65: bewusst UNMISSVERSTAENDLICH und von GRAU
                # (reines Leitungsproblem) unterscheidbar -- das ist ein
                # Programmfehler, kein "wird beobachtet"/"nicht erreichbar".
                return (
                    "FritzBox-Ueberwachung ausgefallen (Programmfehler) -"
                    " bitte das Programm neu starten."
                )

    def ueberwachung_unterbrochen_seit_text(self) -> str | None:
        """``"seit HH:MM"`` seit dem letzten erfolgreichen Poll, oder ``None``.

        Liefert nur einen Text, waehrend :attr:`dauerhaft_nicht_erreichbar`
        gilt (Ticket #55) -- Grundlage fuer den Warnzusatz im "Verbunden
        als"-Label, das bisher (vor #55) nie auf den Live-Ueberwachungs-
        zustand reagierte, selbst wenn die Ampel schon laengst grau war.
        """
        if not self.dauerhaft_nicht_erreichbar:
            return None
        if self._letzter_erfolgreicher_poll_wanduhr is None:
            return "seit Programmstart"
        # Lokale Uhrzeit (Ticket #83), siehe EreignisEintrag.alltagstext().
        return (
            "seit "
            f"{self._letzter_erfolgreicher_poll_wanduhr.astimezone().strftime('%H:%M')}"
        )


def stoerung_markieren(db_pfad: Path) -> None:
    """Schreibt einen manuellen Stoerungs-Marker (KONZEPT.md §5.4)."""
    with Speicher(db_pfad) as speicher:
        speicher.ereignis_schreiben(EreignisTyp.STOERUNG_MANUELL)
    logger.info("Stoerungs-Marker gedrueckt: stoerung_manuell gespeichert")


BERICHT_ZEITRAUM_TAGE: Final[int] = 30
"""Auswertungszeitraum fuer den Bericht-Knopf (Ticket #31).

KONZEPT.md §6.3 laesst "gesamter Bestand oder letzte 30 Tage" offen.
Entscheidung: letzte 30 Tage. Begruendung: ein typischer Auswertungs-
zeitraum ist naturgemaess kurzlebig, waehrend der gesamte Bestand nach
Monaten Betrieb zehntausende Messwerte *und* zahlreiche markierte
Nutzungszeitraeume umfassen wuerde -- das macht den SVG-Zeitstrahl
(KONZEPT.md §6.3) unlesbar gestaucht, obwohl bericht.py fuer einzelne
Messreihen bereits eine Statistik-Zusammenfassung ab 200 Zeilen vorsieht
(``_ROHDATEN_ZEILEN_MAX``). 30 Tage deckt genug Auswertungszeitraeume ab (genug
fuer das Mehrheitsbild ab 3 Ereignissen, KONZEPT.md §5.5) und bleibt dabei
mit realen Bestandsdaten (Ticket #30: 77818 Messwerte an anderthalb Tagen)
in einer Groessenordnung, die der Statistik-Fallback zuverlaessig auffaengt.
"""

MESSUNG_QUELLEN_METRIKEN: Final[tuple[tuple[str, str], ...]] = (
    ("fritzbox", "uptime_s"),
    ("fritzbox", "crc_gesamt"),
    ("fritzbox", "fec_gesamt"),
    ("fritzbox", "rate_down_kbps"),
    ("fritzbox", "rate_up_kbps"),
    ("ping:fritz.box", "rtt_ms"),
    ("ping:1.1.1.1", "rtt_ms"),
    ("ping:9.9.9.9", "rtt_ms"),
)
"""Bekannte (quelle, metrik)-Paare aus monitor.py (``_messwerte_speichern``,
``_ping_schleife``) bzw. konfig.py (``_STANDARD_PING_ZIELE``).

``Speicher.messungen_lesen`` filtert nur nach ``metrik``, nicht nach
``quelle`` -- ``rtt_ms`` wird aber fuer drei verschiedene Ping-Ziele
geschrieben (FritzBox selbst + zwei WAN-Referenzen, KONZEPT.md §5.2). Ohne
Aufschluesselung nach Quelle wuerden alle drei Ziele im Rohdaten-Anhang
unter einer gemeinsamen "rtt_ms"-Ueberschrift vermischt. Die Liste ist
bewusst statisch (kein ``SELECT DISTINCT``-Interface in speicher.py) --
neue Metriken/Ziele erfordern eine bewusste Erweiterung hier, nicht ein
stilles Miterfassen unbekannter Quellen.
"""


def _auswertungszeitraum(
    jetzt: datetime | None = None,
    zeitraum: tuple[datetime, datetime] | None = None,
) -> tuple[str, str]:
    """Liefert (von, bis) als ISO-Strings fuer den Bericht.

    ``zeitraum`` (Ticket #59) ueberschreibt bei Angabe das bisherige
    Standardverhalten (letzte :data:`BERICHT_ZEITRAUM_TAGE` Tage bis
    ``jetzt``) vollstaendig -- Erweiterung statt Duplikation, wie im
    Ticket verlangt: derselbe Rueckgabetyp, dieselbe einzige Stelle, an
    der der Auswertungszeitraum fuer ``bericht_erstellen()`` entschieden
    wird.
    """
    if zeitraum is not None:
        von, bis = zeitraum
        return von.isoformat(timespec="seconds"), bis.isoformat(timespec="seconds")
    ende = jetzt or datetime.now(UTC)
    beginn = ende - timedelta(days=BERICHT_ZEITRAUM_TAGE)
    return (
        beginn.isoformat(timespec="seconds"),
        ende.isoformat(timespec="seconds"),
    )


def _sitzung_im_zeitraum(sitzung: Sitzung, von_ts: str, bis_ts: str) -> bool:
    """Eine Sitzung gehoert in den Bericht, wenn sie den Zeitraum ueberlappt."""
    if sitzung.ende is not None and sitzung.ende < von_ts:
        return False
    return sitzung.start <= bis_ts


def bericht_erstellen(
    db_pfad: Path,
    ziel_verzeichnis: Path,
    jetzt: datetime | None = None,
    zeitraum: tuple[datetime, datetime] | None = None,
) -> Path:
    """Erzeugt den Leitungsbericht aus dem Datenbestand und schreibt ihn.

    Reine Fachlogik ohne GUI-Abhaengigkeit (KONZEPT.md §6.3, Ticket #31):
    liest Ereignisse/Sitzungen/Messungen der letzten
    :data:`BERICHT_ZEITRAUM_TAGE` Tage, korreliert sie (``korrelieren``)
    und erzeugt/schreibt den HTML-Bericht (``erzeuge_bericht``/
    ``schreibe_bericht``). Liefert den vollen Pfad der geschriebenen Datei.

    ``zeitraum`` (Ticket #59) laesst den Standard-Auswertungszeitraum
    (letzte :data:`BERICHT_ZEITRAUM_TAGE` Tage) explizit ueberschreiben --
    siehe :func:`_auswertungszeitraum`.

    Oeffentliche IP wird bewusst **nicht** gesetzt: sie kaeme nur aus einem
    frischen TR-064-Live-Abruf (siehe ``fritzbox.py``), den dieser
    Datenbestand-basierte Knopf nicht besitzt -- das ist aus dem
    Ticket-#31-Scope ("Datenabruf, Berichtserzeugung, Pfadbestimmung")
    bewusst ausgeklammert, da eine Live-FritzBox-Verbindung eine eigene
    Fehlerbehandlung braeuchte und im Ticket nicht gefordert ist.
    """
    von_ts, bis_ts = _auswertungszeitraum(jetzt, zeitraum)
    with Speicher(db_pfad) as speicher:
        ereignisse = speicher.ereignisse_lesen(von_ts, bis_ts)
        alle_sitzungen = speicher.sitzungen_lesen()
        messungen: dict[str, list[Messung]] = {}
        for quelle, metrik in MESSUNG_QUELLEN_METRIKEN:
            werte = speicher.messungen_lesen(metrik, von_ts, bis_ts)
            werte = [w for w in werte if w.quelle == quelle]
            if not werte:
                continue
            label = metrik if quelle == "fritzbox" else f"{metrik} ({quelle})"
            messungen[label] = werte
        # poll_erfolg (Ticket #54) absichtlich NICHT ueber
        # MESSUNG_QUELLEN_METRIKEN gelesen -- diese Liste speist den
        # Rohdaten-ANHANG (fuer Fortgeschrittene), waehrend poll_erfolg fuer
        # die Ueberwachungsluecken-Erkennung (Ticket #52/#56) gebraucht
        # wird, einen eigenen, nicht dafuer vorgesehenen Zweck. Eigene,
        # separate Abfrage haelt beide Verwendungen sauber getrennt.
        poll_erfolg_messungen = [
            w
            for w in speicher.messungen_lesen("poll_erfolg", von_ts, bis_ts)
            if w.quelle == "fritzbox"
        ]
        qualitaet_messungen = [
            w
            for w in speicher.messungen_lesen("rtt_ms", von_ts, bis_ts)
            if w.quelle == "ping:fritz.box"
        ]
    sitzungen = [s for s in alle_sitzungen if _sitzung_im_zeitraum(s, von_ts, bis_ts)]
    verdikt = korrelieren(ereignisse)
    stoerungs_typen = {EreignisTyp.STOERUNG_MANUELL, EreignisTyp.STOERUNG_VERMUTET}
    leitungs_ereignisse = [e for e in ereignisse if e.typ not in stoerungs_typen]
    inhalt = erzeuge_bericht(
        verdikt,
        sitzungen,
        messungen,
        leitungs_ereignisse=leitungs_ereignisse,
        poll_erfolg_messungen=poll_erfolg_messungen,
        qualitaet_messungen=qualitaet_messungen,
    )
    # schreibe_bericht() legt das Zielverzeichnis nicht selbst an (siehe
    # bericht.py) -- unter %USERPROFILE%\Desktop ist das im Normalfall
    # irrelevant (existiert immer), aber fuer Robustheit (z. B. bei per
    # Registry/OneDrive umgeleitetem oder fehlendem Desktop-Ordner) hier
    # sicherstellen, statt den Bericht-Knopf daran scheitern zu lassen.
    ziel_verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = schreibe_bericht(inhalt, ziel_verzeichnis, jetzt=jetzt)
    logger.info("Bericht-Knopf: Bericht erstellt (%s)", pfad)
    return pfad


def statusbericht_erstellen(
    db_pfad: Path,
    ziel_verzeichnis: Path,
    jetzt: datetime | None = None,
) -> Path:
    """Erzeugt den ereignisunabhaengigen Status-/Qualitaetsbericht (Ticket
    #125, EPIC #120) -- eigener Bedienweg NEBEN :func:`bericht_erstellen`,
    liest denselben Auswertungszeitraum (letzte
    :data:`BERICHT_ZEITRAUM_TAGE` Tage) aus derselben Datenbank.

    ``data_path`` (Latenzpfad Fast/Interleaved) wird bewusst nicht befuellt
    -- der Wert wird zwar live per TR-064 gelesen (``fritzbox.py``), aber
    NICHT in der Datenbank gespeichert (kein ``messung_schreiben``-Aufruf
    dafuer in ``monitor.py``); dieser Datenbestand-basierte Bericht hat
    wie ``bericht_erstellen`` keine eigene Live-Verbindung. ``statusbericht.py``
    zeigt in diesem Fall bereits korrekt "nicht bekannt" an.
    """
    von_ts, bis_ts = _auswertungszeitraum(jetzt)
    with Speicher(db_pfad) as speicher:
        def _letzter_wert(metrik: str) -> float | None:
            werte = [
                w
                for w in speicher.messungen_lesen(metrik, von_ts, bis_ts)
                if w.quelle == "fritzbox"
            ]
            return werte[-1].wert if werte else None

        crc_werte = [
            w
            for w in speicher.messungen_lesen("crc_gesamt", von_ts, bis_ts)
            if w.quelle == "fritzbox"
        ]
        fec_werte = [
            w
            for w in speicher.messungen_lesen("fec_gesamt", von_ts, bis_ts)
            if w.quelle == "fritzbox"
        ]
        daten = StatusberichtDaten(
            snr_marge_down_db=_letzter_wert("snr_marge_down_db"),
            snr_marge_up_db=_letzter_wert("snr_marge_up_db"),
            rate_down_kbps=_letzter_wert("rate_down_kbps"),
            max_rate_down_kbps=_letzter_wert("max_rate_down_kbps"),
            rate_up_kbps=_letzter_wert("rate_up_kbps"),
            max_rate_up_kbps=_letzter_wert("max_rate_up_kbps"),
            data_path=None,
            crc_werte=crc_werte,
            fec_werte=fec_werte,
            von_ts=von_ts,
            bis_ts=bis_ts,
        )
    inhalt = erzeuge_statusbericht(daten)
    ziel_verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = schreibe_statusbericht(inhalt, ziel_verzeichnis, jetzt=jetzt)
    logger.info("Statusbericht-Knopf: Bericht erstellt (%s)", pfad)
    return pfad


def _bericht_knopf_gedrueckt(
    db_pfad: Path,
    ziel_verzeichnis: Callable[[], Path] = Path.home,
    oeffnen: Callable[[str], bool] = webbrowser.open,
    zeitraum: tuple[datetime, datetime] | None = None,
) -> None:
    """GUI-Anbindung des Bericht-Knopfs: erzeugt den Bericht und oeffnet ihn.

    ``ziel_verzeichnis`` liefert das Zielverzeichnis (Standard: Desktop
    unter ``Path.home() / "Desktop"``, KONZEPT.md §6.3); ``oeffnen`` ist
    ``webbrowser.open`` (injizierbar fuer Tests). ``zeitraum`` (Ticket #59)
    reicht einen vom Nutzer gewaehlten Auswertungszeitraum durch, ``None``
    (Standard) belaesst das bisherige Verhalten (letzte
    :data:`BERICHT_ZEITRAUM_TAGE` Tage). Fehler werden geloggt, nicht
    propagiert -- ein Bericht-Fehler darf das Statusfenster nicht zum
    Absturz bringen (gleiches Prinzip wie bei den Monitor-Hooks).
    """
    try:
        desktop = ziel_verzeichnis() / "Desktop"
        pfad = bericht_erstellen(db_pfad, desktop, zeitraum=zeitraum)
        if not oeffnen(pfad.as_uri()):
            logger.warning("Bericht erstellt (%s), aber kein Browser geoeffnet.", pfad)
    except Exception:
        logger.exception("Bericht-Erstellung fehlgeschlagen")


def _statusbericht_knopf_gedrueckt(
    db_pfad: Path,
    ziel_verzeichnis: Callable[[], Path] = Path.home,
    oeffnen: Callable[[str], bool] = webbrowser.open,
) -> None:
    """GUI-Anbindung des Statusbericht-Knopfs (Ticket #125): erzeugt den
    ereignisunabhaengigen Status-/Qualitaetsbericht und oeffnet ihn.

    Eigener, vom Stoerungsbericht-Knopf (:func:`_bericht_knopf_gedrueckt`)
    GETRENNTER Bedienweg -- der Nutzer waehlt bewusst zwischen "akuter
    Stoerungsbericht" und "praeventiver Statusbericht" (EPIC #120,
    Kernanforderung: jederzeit abrufbar, unabhaengig von einem
    Stoerungsverdacht). Fehler werden geloggt, nicht propagiert, analog zu
    :func:`_bericht_knopf_gedrueckt`.
    """
    try:
        desktop = ziel_verzeichnis() / "Desktop"
        pfad = statusbericht_erstellen(db_pfad, desktop)
        if not oeffnen(pfad.as_uri()):
            logger.warning(
                "Statusbericht erstellt (%s), aber kein Browser geoeffnet.", pfad
            )
    except Exception:
        logger.exception("Statusbericht-Erstellung fehlgeschlagen")


def anwendungs_marker_statustext(
    konfiguration: Konfiguration,
    laeuft: bool | None,
    automatisch_erkannt: str | None = None,
) -> str:
    """Baut den Statusanzeige-Text (Ticket #113, Akzeptanzkriterium a) --
    reine Funktion, ohne GUI/Datenbankzugriff, dadurch ohne Mocks testbar.

    Modus AUS: neutraler Text ohne Programmnamen. Modus MANUELL:
    konfiguriertes Programm + "laeuft"/"laeuft nicht"-Status, falls
    ``laeuft`` bekannt ist (``None`` -- z. B. kein Monitor angebunden --
    blendet den Live-Status aus). Modus AUTOMATISCH (Ticket #116):
    ``automatisch_erkannt`` ist der aktuell erkannte Prozessname (``None``
    = gerade kein Programm erkannt, z. B. Vordergrundprogramm ohne aktive
    Netzwerkverbindung).
    """
    modus = konfiguration.anwendungs_marker_modus
    if modus == AnwendungsMarkerModus.AUS:
        return "Anwendungs-Marker: aus"
    if modus == AnwendungsMarkerModus.AUTOMATISCH:
        if automatisch_erkannt:
            return f"Anwendungs-Marker: automatisch erkannt ({automatisch_erkannt})"
        return "Anwendungs-Marker: automatisch (aktuell kein Programm erkannt)"
    prozessname = konfiguration.anwendungs_prozessname or "(kein Programm gewaehlt)"
    text = f"Anwendungs-Marker: {prozessname}"
    if laeuft is not None:
        text += " (laeuft gerade)" if laeuft else " (laeuft gerade nicht)"
    return text


@dataclass(frozen=True, slots=True)
class _AnwendungsMarkerUmschaltErgebnis:
    """Ergebnis von :func:`anwendungs_marker_umschalten` (Ticket #113)."""

    kein_ziel_dialog_oeffnen: bool


def anwendungs_marker_umschalten(
    datenverzeichnis: Path, einschalten: bool
) -> _AnwendungsMarkerUmschaltErgebnis:
    """Schaltet den Anwendungs-Marker ein/aus (Ticket #113,
    Akzeptanzkriterium b) -- reine Speicherlogik, ohne GUI-Abhaengigkeit,
    dadurch ohne echtes Fenster/Mocks testbar.

    Ausschalten: Modus wechselt auf AUS, der Prozessname bleibt in der INI
    ERHALTEN (nicht geloescht) -- ein spaeteres Wiedereinschalten
    funktioniert dadurch ohne erneuten Dateidialog.

    Einschalten OHNE zuvor gewaehltes Programm: kein Speichervorgang: die
    Rueckgabe signalisiert ``kein_ziel_dialog_oeffnen=True``, der Aufrufer
    (GUI) oeffnet dann den Pfad-Dialog, statt einen wirkungslosen "aktiv,
    aber ohne Ziel"-Zustand zu speichern.
    """
    konfiguration = konfiguration_laden(datenverzeichnis)
    if not einschalten:
        # Prozessname bewusst erhalten (nicht Default ""), siehe Docstring.
        anwendungs_marker_speichern(
            datenverzeichnis,
            AnwendungsMarkerModus.AUS,
            konfiguration.anwendungs_prozessname,
        )
        return _AnwendungsMarkerUmschaltErgebnis(kein_ziel_dialog_oeffnen=False)
    if not konfiguration.anwendungs_prozessname:
        return _AnwendungsMarkerUmschaltErgebnis(kein_ziel_dialog_oeffnen=True)
    anwendungs_marker_speichern(
        datenverzeichnis,
        AnwendungsMarkerModus.MANUELL,
        konfiguration.anwendungs_prozessname,
    )
    return _AnwendungsMarkerUmschaltErgebnis(kein_ziel_dialog_oeffnen=False)


def anwendungs_marker_pfad_uebernehmen(datenverzeichnis: Path, pfad: str) -> str:
    """Uebernimmt einen vom Nutzer ausgewaehlten Programmpfad als manuellen
    Anwendungs-Marker (Ticket #110/EPIC #108) -- reine Speicherlogik ohne
    Dateidialog-Abhaengigkeit, dadurch ohne GUI/Mocks testbar.

    Leitet aus dem vollen Pfad den fuer die tasklist-Erkennung noetigen
    Prozessnamen ab (:func:`~fritzboxanalyse.konfig.pfad_zu_prozessname`),
    speichert Modus MANUELL + Prozessname in der INI und liefert den
    abgeleiteten Prozessnamen zurueck (fuer eine GUI-Rueckmeldung an den
    Nutzer, z. B. in der Statusanzeige aus Ticket #113).

    ``pfad`` leer oder nur Whitespace: kein Speichervorgang (Nutzer hat den
    Dialog abgebrochen, dann liefert ``filedialog.askopenfilename`` einen
    leeren String) -- liefert in diesem Fall einen leeren String zurueck,
    OHNE die bestehende Konfiguration zu veraendern.
    """
    if not pfad.strip():
        return ""
    prozessname = pfad_zu_prozessname(pfad)
    anwendungs_marker_speichern(
        datenverzeichnis, AnwendungsMarkerModus.MANUELL, prozessname
    )
    return prozessname


def _anwendungs_marker_pfad_dialog(
    datenverzeichnis: Path,
    dialog: Callable[..., str] = filedialog.askopenfilename,
) -> str:
    """GUI-Anbindung des Pfad-Dialogs (Ticket #110): oeffnet den
    Datei-Auswahl-Dialog (gefiltert auf .exe) und uebernimmt die Auswahl.

    ``dialog`` ist injizierbar fuer Tests (echter ``askopenfilename``
    oeffnet ein modales Windows-Fenster, im Unit-Test nicht sinnvoll).
    Liefert den abgeleiteten Prozessnamen zurueck (leer bei Abbruch).
    """
    pfad = dialog(
        title="Programm auswaehlen",
        filetypes=[("Programme", "*.exe"), ("Alle Dateien", "*.*")],
    )
    return anwendungs_marker_pfad_uebernehmen(datenverzeichnis, pfad)


def _zwischenablage_dateipfad_lesen() -> str:
    """Liest einen Dateipfad aus der Windows-Zwischenablage (Ticket #112).

    Deckt zwei Faelle ab:
    1. Im Explorer kopierte Datei(en) (Format ``CF_HDROP``) -- liefert nur
       die ERSTE Datei, falls mehrere kopiert wurden.
    2. Als Text kopierter Pfad-String (z. B. manuell aus der Adresszeile
       kopiert) -- liefert den Text unveraendert; ob er ein gueltiger,
       existierender Pfad ist, prueft der Aufrufer.

    Liefert einen leeren String, wenn die Zwischenablage leer ist oder
    weder CF_HDROP noch Text enthaelt -- kein Absturz.

    Reiner ``ctypes``-Zugriff (Python-Standardbibliothek), keine neue
    Abhaengigkeit -- im Unterschied zu Drag&Drop (Ticket #111, dort als
    nicht sinnvoll umsetzbar befundet: CF_HDROP-Zwischenablage-Zugriff ist
    ein einzelner, synchroner API-Aufruf, waehrend Drag&Drop einen
    dauerhaften Hook in die tkinter-Fenster-Nachrichtenschleife
    (``WM_DROPFILES``) braeuchte -- deutlich fragiler).
    """
    import ctypes

    cf_hdrop = 15
    cf_unicodetext = 13
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32
    shell32 = ctypes.windll.shell32

    # GetClipboardData liefert einen Handle (HANDLE, also zeigergross).
    # Ohne explizites restype=c_void_p nimmt ctypes den Default c_int
    # (32 Bit, signed) an und schneidet 64-Bit-Handles verstuemmelt ab --
    # GlobalLock erhaelt dann einen falschen Wert und liefert NULL, obwohl
    # die Zwischenablage den gewuenschten Inhalt tatsaechlich enthaelt
    # (Ticket #156, real reproduziert: HGLOBAL-Handle 0x177325f0078 wurde
    # auf einen ungueltigen 32-Bit-Wert abgeschnitten).
    user32.GetClipboardData.restype = ctypes.c_void_p
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [ctypes.c_void_p]
    kernel32.GlobalUnlock.argtypes = [ctypes.c_void_p]

    if not user32.OpenClipboard(None):
        return ""
    try:
        handle = user32.GetClipboardData(cf_hdrop)
        if handle:
            anzahl = shell32.DragQueryFileW(handle, 0xFFFFFFFF, None, 0)
            if anzahl > 0:
                puffer = ctypes.create_unicode_buffer(260)
                shell32.DragQueryFileW(handle, 0, puffer, 260)
                return puffer.value
        handle = user32.GetClipboardData(cf_unicodetext)
        if handle:
            zeiger = kernel32.GlobalLock(handle)
            if zeiger:
                try:
                    return ctypes.wstring_at(zeiger).strip()
                finally:
                    kernel32.GlobalUnlock(handle)
        return ""
    finally:
        user32.CloseClipboard()


def _anwendungs_marker_zwischenablage_einfuegen(
    datenverzeichnis: Path,
    lesen: Callable[[], str] = _zwischenablage_dateipfad_lesen,
) -> str:
    """GUI-Anbindung des Zwischenablage-Einfuegens (Ticket #112).

    ``lesen`` ist injizierbar fuer Tests (echter Zwischenablage-Zugriff
    haengt vom Systemzustand ab, im Unit-Test nicht deterministisch).
    Liefert den abgeleiteten Prozessnamen zurueck (leer bei leerer/
    ungueltiger Zwischenablage).
    """
    pfad = lesen()
    return anwendungs_marker_pfad_uebernehmen(datenverzeichnis, pfad)


class BerichtZeitraumModus(StrEnum):
    """Die vier waehlbaren Zeitraum-Modi fuer den Bericht (Ticket #59)."""

    LETZTE_30_TAGE = "letzte_30_tage"
    VON_BIS_JETZT = "von_bis_jetzt"
    VON_BIS_DATUM = "von_bis_datum"
    SEIT_PROGRAMMSTART = "seit_programmstart"


@dataclass(slots=True)
class BerichtZeitraumZustand:
    """GUI-freie Validierungslogik des Zeitraum-Dialogs (Ticket #59).

    Analog zu :class:`LoginZustand` (Ticket #48): reine Entscheidungslogik
    ohne tkinter-Abhaengigkeit, dadurch ohne Mocks testbar. ``jetzt`` und
    ``programmstart`` sind injizierbar fuer deterministische Tests.
    """

    jetzt: Callable[[], datetime] = field(default=lambda: datetime.now(UTC))
    programmstart: datetime | None = None

    def zeitraum_ermitteln(
        self,
        modus: BerichtZeitraumModus,
        von_text: str = "",
        bis_text: str = "",
    ) -> tuple[datetime, datetime] | None:
        """Liefert (von, bis) fuer den gewaehlten Modus, oder ``None`` bei
        ``LETZTE_30_TAGE`` (dann nutzt ``bericht_erstellen`` seinen
        Standardzeitraum unveraendert -- kein Grund, das hier zu
        duplizieren). Wirft :class:`BerichtZeitraumFehler` bei ungueltiger
        Eingabe oder wenn "seit Programmstart" ohne bekannten Startzeit-
        punkt gewaehlt wird.
        """
        jetzt = self.jetzt()
        match modus:
            case BerichtZeitraumModus.LETZTE_30_TAGE:
                return None
            case BerichtZeitraumModus.SEIT_PROGRAMMSTART:
                if self.programmstart is None:
                    raise BerichtZeitraumFehler(
                        "Der Programmstart-Zeitpunkt ist nicht bekannt."
                    )
                return (self.programmstart, jetzt)
            case BerichtZeitraumModus.VON_BIS_JETZT:
                von = _datum_parsen(von_text)
                return (von, jetzt)
            case BerichtZeitraumModus.VON_BIS_DATUM:
                von = _datum_parsen(von_text)
                bis = _datum_parsen(bis_text)
                if bis < von:
                    raise BerichtZeitraumFehler(
                        "Das Enddatum darf nicht vor dem Startdatum liegen."
                    )
                return (von, bis)


class BerichtZeitraumFehler(Exception):
    """Ungueltige Zeitraum-Eingabe (Ticket #59) -- Text ist fuer den
    Laien-Nutzer verstaendlich, keine technischen Details."""


def _datum_parsen(text: str) -> datetime:
    """Parst ``TT.MM.JJJJ`` als LOKALE Mitternacht, liefert das
    entsprechende UTC-``datetime`` (Ticket #145).

    Bewusst kein Kalender-Widget (tkinter hat keins eingebaut, ein
    Fremdpaket waere fuer dieses kleine Feature Overkill, KONZEPT.md §4
    "keine weiteren Laufzeitabhaengigkeiten") -- stattdessen einfache
    Texteingabe mit klarer Fehlermeldung statt Absturz bei falschem
    Format.

    Die Eingabe wird als Mitternacht in der lokalen (Windows-System-)
    Zeitzone interpretiert, nicht als UTC-Mitternacht -- sonst verschiebt
    sich der gefilterte Zeitraum waehrend der Sommerzeit um 2h (Winter 1h)
    gegenueber der Nutzereingabe (real geprueft, Ticket #143-Nebenfund).
    ``time.mktime`` wertet das eingegebene Datum DST-bewusst fuer GENAU
    dieses Datum aus (nicht fuer den Aufrufzeitpunkt) -- ein einfaches
    ``.replace(tzinfo=datetime.now().astimezone().tzinfo)`` waere hier
    falsch, weil es das AKTUELLE Offset auf ein beliebiges anderes Datum
    anwenden wuerde (z. B. im Sommer eingegebenes Winterdatum faelschlich
    mit Sommerzeit-Offset).
    """
    text = text.strip()
    try:
        naiv = datetime.strptime(text, "%d.%m.%Y")
    except ValueError as fehler:
        raise BerichtZeitraumFehler(
            f'"{text}" ist kein gueltiges Datum. Bitte im Format TT.MM.JJJJ'
            " eingeben, z. B. 01.07.2026."
        ) from fehler
    epoch_sekunden = time.mktime(naiv.timetuple())
    return datetime.fromtimestamp(epoch_sekunden, tz=UTC)


_AMPEL_FARBEN: Final[dict[Ampel, tuple[int, int, int]]] = {
    Ampel.GRUEN: (46, 160, 67),
    Ampel.GELB: (219, 171, 9),
    Ampel.GRAU: (128, 128, 128),
    # Ticket #65: kraeftiges Rot, deutlich von GELB/GRAU unterscheidbar --
    # Programmfehler (toter Poll-Thread), nicht nur ein Leitungsproblem.
    Ampel.ROT: (200, 35, 35),
}
_ICON_GROESSE = 64


def _icon_bild(farbe: Ampel) -> Image.Image:
    """Erzeugt ein einfaches rundes Tray-Icon in der Ampelfarbe."""
    bild = Image.new("RGBA", (_ICON_GROESSE, _ICON_GROESSE), (0, 0, 0, 0))
    zeichner = ImageDraw.Draw(bild)
    rand = 4
    zeichner.ellipse(
        (rand, rand, _ICON_GROESSE - rand, _ICON_GROESSE - rand),
        fill=_AMPEL_FARBEN[farbe],
    )
    return bild


class TrayIcon:
    """Duenne pystray-Bindung um :class:`TrayZustand` -- seit Ticket #47
    eine OPTIONALE Zusatzfunktion, keine Bedienvoraussetzung mehr.

    Bewusst ungetestet (GUI-Loop) — die dahinterliegende Logik ist es via
    :class:`TrayZustand`. Diese Klasse verdrahtet nur Icon und Menue; kein
    eigenes Verhalten, das ueber Weiterreichen hinausgeht.

    **Architekturentscheidung Ticket #47 (begruendet):** Vor diesem Ticket
    lief der pystray-Loop (``Icon.run()``) blockierend im Hauptthread, mit
    tkinter-Fenstern nur kurzzeitig sequenziell dazwischen (siehe gui.py-
    Moduldocstring vor #47, "kein Parallelbetrieb noetig"). Jetzt muss das
    tkinter-Hauptfenster (:class:`HauptFenster`) dauerhaft und primaer im
    Hauptthread laufen -- ein echter Parallelbetrieb beider GUI-Loops ist
    also erforderlich. Recherche im venv-Quellcode
    (``.venv/Lib/site-packages/pystray/_win32.py``, Methode
    ``Icon._run_detached``) zeigt: unter Windows startet
    ``Icon.run_detached()`` schlicht einen **eigenen Hintergrund-Thread**
    mit eigenem verstecktem Fenster (``_create_window``) und eigener
    ``GetMessage``-Nachrichtenschleife (``_mainloop``) -- vollstaendig
    unabhaengig vom Thread, der tkinter's ``mainloop()`` ausfuehrt. Anders
    als bei macOS (wo ``run_detached`` laut pystray-Doku eine
    ``NSApplication``-Instanz der aufrufenden Bibliothek braucht, um sich in
    deren Loop einzuklinken) ist unter Windows **keine gegenseitige
    Nachrichtenpumpen-Integration noetig** -- zwei komplett getrennte
    native Message-Loops in zwei Threads sind auf Win32 ein normaler,
    unterstuetzter Zustand. Deshalb: ``run_detached()`` statt ``run()``.

    **Fehlertoleranz (Akzeptanzkriterium (c)/(d)):** ``Shell_NotifyIcon``
    kann unter Windows lautlos fehlschlagen (Ticket #34, Bericht
    ``Docs/Bericht_2026-07-20_Tray-Icon-Systembefund.md``) -- der
    Ruckgabewert wird von pystray selbst nirgends geprueft
    (``_win32.py::Icon._message``), daher gibt es **keine zuverlaessige
    Moeglichkeit von aussen**, diesen konkreten Fehlschlag synchron zu
    erkennen (kein Exception, kein Fehlercode -- reine Win32-Eigenheit
    dieses Rechners, siehe Bericht). ``versuchen_zu_starten()`` faengt
    trotzdem alles ab, was *ueberhaupt* abfangbar ist (Exceptions aus
    ``run_detached()``/dem Setup-Thread, z. B. fehlende ``PIL``-
    Ressourcen), loggt das Ergebnis und wirft nie -- der Aufrufer
    (``gui.py::main()``) braucht daher keinerlei Fallback-Logik.
    """

    def __init__(self, zustand: TrayZustand, db_pfad: Path) -> None:
        self._zustand = zustand
        self._db_pfad = db_pfad
        self._gestartet = False
        self._im_hauptthread_ausfuehren: Callable[[Callable[[], None]], None] | None = (
            None
        )
        self._hauptthread_root: tk.Misc | None = None
        self._icon = pystray.Icon(
            "fritzboxanalyse",
            icon=_icon_bild(zustand.ampel),
            title="LeitungsWaechter",
            menu=pystray.Menu(
                pystray.MenuItem("Status", self._statusfenster_oeffnen, default=True),
                pystray.MenuItem("Hilfe", self._hilfe_oeffnen),
                pystray.MenuItem("Beenden", self._beenden),
            ),
        )

    def aktualisieren(self) -> None:
        """Aktualisiert Icon-Farbe/Titel; regelmaessig aus dem GUI-Loop aufrufen.

        Ohne Wirkung, solange das Icon nicht erfolgreich gestartet wurde
        (``versuchen_zu_starten()`` nie aufgerufen oder fehlgeschlagen) --
        ein Zugriff auf ein nie erzeugtes Icon-Handle waere hier ein
        Programmierfehler, keine erwartbare Laufzeitsituation.
        """
        if not self._gestartet:
            return
        self._icon.icon = _icon_bild(self._zustand.ampel)
        self._icon.title = f"LeitungsWaechter — {self._zustand.status_satz()}"

    def versuchen_zu_starten(self) -> bool:
        """Startet den Tray-Icon-Loop in einem eigenen Thread (fehlertolerant).

        Liefert ``True``, wenn der Start ohne Exception durchlief (das
        Icon selbst kann trotzdem unsichtbar bleiben, siehe Klassendoc-
        string -- dieser Rueckgabewert ist also kein Sichtbarkeits-Beweis,
        nur ein Hinweis, ob der Versuch technisch angelaufen ist). Bei
        einer Exception wird sie geloggt (Akzeptanzkriterium (d)) und
        ``False`` geliefert -- der Programmablauf (Hauptfenster, Monitor)
        wird dadurch nie gestoert.
        """
        try:
            self._icon.run_detached()
            self._gestartet = True
            logger.info(
                "Tray-Icon-Start versucht (run_detached). Hinweis: ein"
                " lautloser Shell_NotifyIcon-Fehlschlag (Ticket #34) ist"
                " von hier aus nicht erkennbar -- das Hauptfenster bleibt"
                " so oder so die primaere Bedienoberflaeche."
            )
        except Exception:
            logger.exception(
                "Tray-Icon konnte nicht gestartet werden - wird ignoriert,"
                " das Hauptfenster bleibt die primaere Bedienoberflaeche."
            )
            return False
        return True

    def stoppen(self) -> None:
        """Stoppt den Tray-Icon-Loop, falls er lief; sonst wirkungslos."""
        if not self._gestartet:
            return
        try:
            self._icon.stop()
        except Exception:
            logger.exception("Tray-Icon-Stopp fehlgeschlagen (ignoriert).")

    def hauptthread_verdrahten(
        self,
        root: tk.Misc,
        im_hauptthread_ausfuehren: Callable[[Callable[[], None]], None],
    ) -> None:
        """Verbindet dieses Tray-Icon nachtraeglich mit der bereits
        laufenden ``HauptFenster``-Tk-Root (Ticket #178).

        **Warum nachtraeglich statt im Konstruktor:** ``gui.py`` erzeugt
        ``TrayIcon`` bereits vor ``HauptFenster`` (Architekturentscheidung
        Ticket #47 aendert daran nichts) -- zum Zeitpunkt der
        ``TrayIcon``-Konstruktion existiert also noch keine Tk-Root, die
        injiziert werden koennte.

        **Warum das noetig ist:** ``_statusfenster_oeffnen``/
        ``_hilfe_oeffnen`` sind pystray-Menu-Callbacks, die im eigenen
        pystray-``run_detached()``-Hintergrundthread laufen (siehe
        Klassendocstring, Architekturentscheidung Ticket #47) -- NICHT im
        tkinter-Hauptthread, in dem ``HauptFenster.mainloop()`` laeuft.
        Direkter ``tk``-Zugriff aus einem fremden Thread ist bei tkinter
        grundsaetzlich nicht sicher unterstuetzt. Vor Ticket #178 umging
        das jede Methode, indem sie eine eigene ``tk.Tk()``-Instanz mit
        eigenem ``mainloop()`` im pystray-Thread aufmachte -- das
        vermeidet zwar den Thread-Konflikt, erzeugt aber einen zweiten,
        parallelen Tcl-Interpreter im selben Prozess. Genau das ist ein
        dokumentiertes CPython/Tcl-Problem (sporadische ``TclError`` wie
        "invalid command name tcl_findLibrary", siehe z. B.
        matplotlib/matplotlib#29119, astral-sh/python-build-standalone#939) --
        die Tcl-Bibliotheksinitialisierung ist nicht vollstaendig
        reentrant.

        ``im_hauptthread_ausfuehren`` delegiert die eigentliche
        Fenstererzeugung sicher in den Tk-Hauptthread (ueblicherweise
        ``lambda fn: root.after(0, fn)``, analog zum bereits etablierten
        ``after()``-Muster in ``HauptFenster._aktualisieren_periodisch``).
        Erst danach wird ``tk.Toplevel(root)`` statt ``tk.Tk()`` verwendet
        -- ein Toplevel haengt am bereits laufenden ``mainloop()`` der
        Root, braucht also keinen eigenen (im Unterschied zu den alten
        ``tk.Tk()``-Fenstern ruft keine der beiden Methoden mehr
        ``mainloop()`` selbst auf).

        Ohne Aufruf dieser Methode (z. B. in Tests, die ``TrayIcon``
        isoliert ohne echtes GUI instanziieren, siehe Klassendocstring
        "Bewusst ungetestet (GUI-Loop)") bleiben Status-/Hilfefenster
        wirkungslos -- ihre Menu-Eintraege bleiben im echten Betrieb aber
        immer verdrahtet, da ``gui.py`` diese Methode direkt nach der
        ``HauptFenster``-Konstruktion aufruft.
        """
        self._hauptthread_root = root
        self._im_hauptthread_ausfuehren = im_hauptthread_ausfuehren

    def _statusfenster_oeffnen(self) -> None:
        root = self._hauptthread_root
        ausfuehren = self._im_hauptthread_ausfuehren
        if ausfuehren is None or root is None:
            logger.warning(
                "Statusfenster angefordert, aber hauptthread_verdrahten() wurde"
                " nie aufgerufen -- ignoriert (siehe TrayIcon.hauptthread_verdrahten)."
            )
            return
        ausfuehren(lambda: self._statusfenster_im_hauptthread_erzeugen(root))

    def _statusfenster_im_hauptthread_erzeugen(self, root: tk.Misc) -> None:
        fenster = tk.Toplevel(root)
        fenster.title("LeitungsWaechter — Status")
        tk.Label(
            fenster, text=self._zustand.status_satz(), wraplength=320, padx=16, pady=12
        ).pack()
        tk.Button(
            fenster,
            text="Stoerung jetzt markieren",
            command=lambda: stoerung_markieren(self._db_pfad),
            bg="#c62828",
            fg="white",
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        tk.Button(
            fenster,
            text="Bericht erstellen",
            command=lambda: _bericht_knopf_gedrueckt(self._db_pfad),
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))

    def _hilfe_oeffnen(self) -> None:
        """Eigenstaendiges Hilfefenster (Ticket #26, seit Ticket #178 als
        ``tk.Toplevel`` der ``HauptFenster``-Root statt eigener ``tk.Tk()``
        -- siehe :meth:`hauptthread_verdrahten` fuer die Begruendung)."""
        root = self._hauptthread_root
        ausfuehren = self._im_hauptthread_ausfuehren
        if ausfuehren is None or root is None:
            logger.warning(
                "Hilfefenster angefordert, aber hauptthread_verdrahten() wurde"
                " nie aufgerufen -- ignoriert (siehe TrayIcon.hauptthread_verdrahten)."
            )
            return
        ausfuehren(lambda: self._hilfefenster_im_hauptthread_erzeugen(root))

    def _hilfefenster_im_hauptthread_erzeugen(self, root: tk.Misc) -> None:
        fenster = tk.Toplevel(root)
        fenster.title("Hilfe")
        rahmen = tk.Frame(fenster, padx=20, pady=16)
        rahmen.pack()
        tk.Label(rahmen, text=HILFE_TEXT, wraplength=380, justify="left").pack()
        tk.Button(rahmen, text="Schliessen", command=fenster.destroy).pack(
            pady=(12, 0)
        )

    def _beenden(self) -> None:
        self.stoppen()


AMPEL_AKTUALISIERUNG_MS: Final[int] = 5_000
"""Intervall der periodischen Ampel-Aktualisierung im Hauptfenster (Ticket
#47). Deckt dieselbe Luecke, die ``TrayIcon.aktualisieren()`` schon vor
diesem Ticket per Docstring verlangte ("regelmaessig aus dem GUI-Loop
aufrufen"), aber nirgends aufgerufen wurde -- siehe Ticket-Text #47 Punkt 5.
5 s ist deutlich kuerzer als das kuerzeste Ampel-relevante Zeitfenster
(FritzBox-Poll alle 10 s, KONZEPT.md §5.1) und damit responsiv genug, ohne
``tkinter``s Event-Loop messbar zu belasten.
"""

EREIGNISLISTE_INITIAL_ZEITRAUM_STUNDEN: Final[int] = 24
"""Zeitraum fuer die initiale Befuellung der Live-Ereignisliste beim
Fensterstart (Ticket #50, Akzeptanzkriterium (b)) -- deckt einen typischen
Nutzungszeitraum samt Vorlauf ab, ohne bei einem dauerhaft laufenden
Hintergrundprogramm unbegrenzt viele Altdaten zu laden."""

MINI_ZEITSTRAHL_FENSTER_MINUTEN: Final[int] = 30
"""Zeitfenster des kompakten Live-Zeitstrahls im Hauptfenster (Ticket #62)
-- deutlich kuerzer als die Ereignisliste (24h) oder der volle Bericht
(Tage/Wochen): der Nutzer soll auf einen Blick sehen "ist gerade/kuerzlich
etwas passiert", nicht die volle Historie (dafuer existieren bereits die
Ereignisliste und der Bericht-Knopf)."""

_MINI_ZEITSTRAHL_HOEHE: Final[int] = 24

LIVE_PING_GRAPH_FENSTER_MINUTEN: Final[int] = 30
"""Zeitfenster des Live-Ping-Graphen im Hauptfenster (Ticket #161, EPIC
#159) -- dieselbe Fensterbreite wie der Mini-Zeitstrahl
(:data:`MINI_ZEITSTRAHL_FENSTER_MINUTEN`), damit beide Elemente exakt
denselben Zeitraum zeigen und der Nutzer sie gedanklich uebereinanderlegen
kann. Ersetzt die entfernte LATENZSPITZE-Einzelmeldung (Ticket #160) durch
eine kontinuierliche Darstellung, die keine Ursachenaussage suggeriert,
die die Messmethode nicht liefern kann."""

_LIVE_PING_GRAPH_HOEHE: Final[int] = 40
"""Etwas hoeher als der Mini-Zeitstrahl (:data:`_MINI_ZEITSTRAHL_HOEHE`),
da hier zusaetzlich eine Y-Achsen-Beschriftung (schnellste/langsamste,
analog Ticket #158) Platz braucht."""

_LIVE_PING_GRAPH_QUELLE: Final[str] = "ping:fritz.box"
"""Dieselbe Messquelle wie der Qualitaetsgraph im HTML-Bericht
(``tray.py::bericht_erstellen``, ``quelle == "ping:fritz.box"``) --
RTT-Messung gegen die FritzBox selbst, nicht gegen ein WAN-Ziel, damit
Live-Graph und Bericht-Graph dieselbe Groesse beschreiben."""


def _live_ping_graph_punkte(
    messungen: list[Messung],
    jetzt: datetime,
    fenster_minuten: int,
) -> list[tuple[float, float]]:
    """Ermittelt (x-Anteil, RTT-ms)-Paare fuer Messungen innerhalb des
    letzten ``fenster_minuten``-Zeitfensters (Ticket #161, EPIC #159).

    Reine Funktion (GUI-frei testbar), analog zu
    :func:`_mini_zeitstrahl_marker` -- ``x-Anteil`` ist 0.0
    (Fensteranfang) bis 1.0 (jetzt). Messungen ausserhalb des Fensters
    werden weggelassen. Chronologisch sortiert, damit der Aufrufer direkt
    eine ``polyline`` daraus bauen kann, ohne selbst noch sortieren zu
    muessen.
    """
    fenster_start = jetzt - timedelta(minutes=fenster_minuten)
    fenster_s = max(fenster_minuten * 60, 1.0)
    punkte: list[tuple[float, float]] = []
    for messung in messungen:
        zeitpunkt = datetime.fromisoformat(messung.ts)
        if zeitpunkt < fenster_start or zeitpunkt > jetzt:
            continue
        anteil = (zeitpunkt - fenster_start).total_seconds() / fenster_s
        punkte.append((anteil, messung.wert))
    punkte.sort(key=lambda p: p[0])
    return punkte


@dataclass(frozen=True, slots=True)
class LoginErgebnis:
    """Ergebnis eines Login-Versuchs -- Erfolg (mit Zugriff) oder Fehlertext.

    Struktur bewusst analog zu
    :class:`fritzboxanalyse.einrichtung.VerbindungsErgebnis` (dasselbe
    Vokabular fuer Aufrufer, die beide kennen), aber mit dem verbundenen
    ``FritzboxZugriff`` im Erfolgsfall, da :class:`HauptFenster` ihn fuer
    den Monitor-Neustart braucht (anders als der Assistent, der nach dem
    Test nur speichert).
    """

    erfolgreich: bool
    benutzer: str | None = None
    zugriff: FritzboxZugriff | None = None
    fehlertext: str | None = None


@dataclass(slots=True)
class LoginZustand:
    """GUI-freie Logik des Re-Login-Dialogs (Ticket #48, Akzeptanzkriterium (c)).

    Zwei Wege, beide mit echtem Live-Test VOR dem Speichern (wie
    ``AssistentZustand.verbindung_testen``):

    - :meth:`mit_gespeichertem_passwort` -- fuer den Fall, dass der
      Benutzername gleich bleibt, aber die vorherige Verbindung
      fehlgeschlagen war (z. B. FritzBox war kurz nicht erreichbar).
      Speichert nichts neu (das Passwort liegt ja schon im Credential
      Manager).
    - :meth:`mit_neuen_zugangsdaten` -- Benutzername+Passwort frei
      eingebbar; bei Erfolg wird sofort gespeichert (``passwort_speichern``/
      ``benutzer_speichern``), analog zum Assistenten und zum
      Konsolen-Anmeldefluss (``__main__.py::zugangsdaten_dialog``) --
      dieselbe Kernidee "nur live getestete Zugangsdaten werden
      gespeichert", nicht dieselbe Klasse (siehe Moduldocstring fuer die
      Begruendung, warum kein direktes ``AssistentZustand``-Reuse).

    Wirft nie -- jeder Fehlerpfad (leeres Passwort, kein gespeichertes
    Passwort vorhanden, alle drei FritzBox-Fehlerarten) liefert ein
    :class:`LoginErgebnis` mit ``erfolgreich=False`` und einem fuer den
    Nutzer verstaendlichen Text ohne Zugangsdaten darin (Sicherheitsvorgabe
    CLAUDE.md/KONZEPT.md §4).
    """

    konfiguration: Konfiguration
    verbinder: FritzboxVerbinder = FritzboxZugriff.verbinden
    passwort_lesen_fn: Callable[[str], str | None] = passwort_lesen

    def mit_gespeichertem_passwort(self) -> LoginErgebnis:
        """Loggt mit dem aktuell im Credential Manager hinterlegten Passwort ein."""
        benutzer = self.konfiguration.fritzbox_benutzer
        passwort = self.passwort_lesen_fn(benutzer)
        if not passwort:
            return LoginErgebnis(
                False,
                fehlertext="Fuer diesen Benutzer ist kein Passwort gespeichert -"
                " bitte neue Zugangsdaten eingeben.",
            )
        return self._testen(benutzer, passwort)

    def mit_neuen_zugangsdaten(self, benutzer: str, passwort: str) -> LoginErgebnis:
        """Testet neue Zugangsdaten live und speichert sie nur bei Erfolg."""
        if not passwort:
            return LoginErgebnis(False, fehlertext="Bitte ein Passwort eingeben.")
        ergebnis = self._testen(benutzer, passwort)
        if ergebnis.erfolgreich:
            # Lokaler Import (statt Modulebene) vermeidet einen Zirkelimport
            # mit konfig.py, das umgekehrt nichts aus tray.py braucht --
            # passwort_speichern/benutzer_speichern werden nur hier im
            # Erfolgsfall gebraucht, alle anderen Aufrufer dieses Moduls
            # brauchen sie nicht.
            from fritzboxanalyse.konfig import benutzer_speichern, passwort_speichern

            passwort_speichern(benutzer, passwort)
            benutzer_speichern(self.konfiguration.datenverzeichnis, benutzer)
            logger.info("Login-Dialog: neue Zugangsdaten gespeichert (Benutzer %s)",
                        benutzer)
        return ergebnis

    def _testen(self, benutzer: str, passwort: str) -> LoginErgebnis:
        try:
            zugriff = verbinden_mit_fallback(
                self.konfiguration.fritzbox_adresse,
                self.konfiguration.fritzbox_fallback_adresse,
                benutzer,
                passwort,
                self.verbinder,
            )
        except FritzboxZugangVerweigert:
            return LoginErgebnis(
                False, fehlertext="Benutzername oder Passwort wurden abgelehnt."
            )
        except FritzboxRechteFehlt:
            return LoginErgebnis(
                False,
                fehlertext="Dieser Benutzer darf die FritzBox-Einstellungen"
                " nicht lesen. Bitte das Recht 'FRITZ!Box Einstellungen'"
                " pruefen.",
            )
        except FritzboxNichtErreichbar:
            return LoginErgebnis(
                False,
                fehlertext="Die FritzBox wurde nicht gefunden. Ist der"
                " Anwendungszugriff in der FritzBox erlaubt?",
            )
        return LoginErgebnis(True, benutzer=benutzer, zugriff=zugriff)


class LoginDialog:
    """Duenner tkinter-Dialog um :class:`LoginZustand` (Ticket #48,
    Akzeptanzkriterien (b)+(c)).

    Modales Toplevel-Fenster mit echter Auswahl zwischen "gespeichertes
    Passwort verwenden" und "neue Zugangsdaten eingeben" -- als zwei
    getrennte Knoepfe statt Radiobutton+Bestaetigen, weil beide Wege
    unterschiedliche Eingabefelder brauchen (keiner bzw. Benutzer+Passwort)
    und ein Radiobutton hier nur einen zusaetzlichen Klick ohne Zusatznutzen
    waere. Bewusst ungetestet (GUI-Loop) wie
    :class:`~fritzboxanalyse.einrichtung.EinrichtungsFenster` -- die
    Entscheidungslogik liegt vollstaendig in :class:`LoginZustand` und ist
    dort getestet.

    ``bei_erfolg`` wird mit dem :class:`LoginErgebnis` aufgerufen, sobald
    ein Login-Versuch gelingt; der Dialog schliesst sich danach selbst.
    Fehlschlaege bleiben im Dialog sichtbar (Fehlermeldung im Fenster,
    Akzeptanzkriterium (e)) und schliessen ihn nicht -- der Nutzer kann
    direkt einen weiteren Versuch starten, ohne den Knopf im Hauptfenster
    erneut zu klicken.
    """

    def __init__(
        self,
        elternfenster: tk.Tk | tk.Toplevel,
        zustand: LoginZustand,
        bei_erfolg: Callable[[LoginErgebnis], None],
    ) -> None:
        self._zustand = zustand
        self._bei_erfolg = bei_erfolg
        self._fenster = tk.Toplevel(elternfenster)
        self._fenster.title("Neu einloggen")
        self._fenster.transient(elternfenster)
        self._fenster.grab_set()
        rahmen = tk.Frame(self._fenster, padx=20, pady=16)
        rahmen.pack()
        aktueller_benutzer = zustand.konfiguration.fritzbox_benutzer or "(Standard)"
        tk.Label(
            rahmen, text=f"Aktueller Benutzer: {aktueller_benutzer}"
        ).pack(pady=(0, 8))
        self._status_label = tk.Label(rahmen, wraplength=320, fg="#c62828")
        self._status_label.pack(pady=(0, 8))
        tk.Button(
            rahmen,
            text="Mit gespeichertem Passwort einloggen",
            command=self._gespeichertes_passwort_versuchen,
        ).pack(fill="x", pady=(0, 12))
        tk.Label(rahmen, text="Oder neue Zugangsdaten eingeben:").pack()
        tk.Label(rahmen, text="Benutzername (optional)").pack()
        self._benutzer_feld = tk.Entry(rahmen)
        self._benutzer_feld.insert(0, zustand.konfiguration.fritzbox_benutzer)
        self._benutzer_feld.pack()
        tk.Label(rahmen, text="Passwort").pack()
        self._passwort_feld = tk.Entry(rahmen, show="*")
        self._passwort_feld.pack()
        tk.Button(
            rahmen,
            text="Mit neuen Zugangsdaten einloggen",
            command=self._neue_zugangsdaten_versuchen,
        ).pack(pady=(8, 0))
        tk.Button(rahmen, text="Abbrechen", command=self._fenster.destroy).pack(
            pady=(12, 0)
        )

    def _gespeichertes_passwort_versuchen(self) -> None:
        self._auswerten(self._zustand.mit_gespeichertem_passwort())

    def _neue_zugangsdaten_versuchen(self) -> None:
        ergebnis = self._zustand.mit_neuen_zugangsdaten(
            self._benutzer_feld.get(), self._passwort_feld.get()
        )
        self._auswerten(ergebnis)

    def _auswerten(self, ergebnis: LoginErgebnis) -> None:
        if ergebnis.erfolgreich:
            self._fenster.destroy()
            self._bei_erfolg(ergebnis)
            return
        self._status_label.config(text=ergebnis.fehlertext or "")


class BerichtZeitraumDialog:
    """Duenner tkinter-Dialog um :class:`BerichtZeitraumZustand` (Ticket
    #59) -- oeffnet sich vor der eigentlichen Berichtserstellung und laesst
    den Nutzer zwischen den vier Zeitraum-Modi waehlen.

    Modales Toplevel-Fenster mit Radiobuttons (echte Auswahl zwischen sich
    gegenseitig ausschliessenden Modi, anders als beim Login-Dialog mit
    seinen zwei unabhaengigen Wegen) plus zwei optionalen Datumsfeldern.
    Bewusst ungetestet (GUI-Loop) wie :class:`LoginDialog` -- die
    Entscheidungs-/Validierungslogik liegt vollstaendig in
    :class:`BerichtZeitraumZustand` und ist dort getestet.

    ``bei_bestaetigung`` wird mit dem ermittelten Zeitraum (oder ``None``
    fuer den 30-Tage-Standard) aufgerufen, sobald die Eingabe gueltig war;
    der Dialog schliesst sich danach selbst. Ungueltige Eingaben bleiben im
    Dialog sichtbar (Fehlermeldung), analog zum Login-Dialog.
    """

    def __init__(
        self,
        elternfenster: tk.Tk | tk.Toplevel,
        zustand: BerichtZeitraumZustand,
        bei_bestaetigung: Callable[[tuple[datetime, datetime] | None], None],
    ) -> None:
        self._zustand = zustand
        self._bei_bestaetigung = bei_bestaetigung
        self._fenster = tk.Toplevel(elternfenster)
        self._fenster.title("Bericht erstellen")
        self._fenster.transient(elternfenster)
        self._fenster.grab_set()
        rahmen = tk.Frame(self._fenster, padx=20, pady=16)
        rahmen.pack()
        tk.Label(rahmen, text="Zeitraum fuer den Bericht:").pack(anchor="w")
        self._modus_var = tk.StringVar(value=BerichtZeitraumModus.LETZTE_30_TAGE.value)
        for modus, text in (
            (BerichtZeitraumModus.LETZTE_30_TAGE, "Letzte 30 Tage"),
            (BerichtZeitraumModus.VON_BIS_JETZT, "Von Datum bis jetzt"),
            (BerichtZeitraumModus.VON_BIS_DATUM, "Von Datum bis Datum"),
            (BerichtZeitraumModus.SEIT_PROGRAMMSTART, "Seit Programmstart bis jetzt"),
        ):
            tk.Radiobutton(
                rahmen,
                text=text,
                variable=self._modus_var,
                value=modus.value,
            ).pack(anchor="w")
        tk.Label(rahmen, text="Von (TT.MM.JJJJ):").pack(anchor="w", pady=(8, 0))
        self._von_feld = tk.Entry(rahmen)
        self._von_feld.pack(fill="x")
        tk.Label(rahmen, text="Bis (TT.MM.JJJJ, nur bei 'bis Datum'):").pack(
            anchor="w"
        )
        self._bis_feld = tk.Entry(rahmen)
        self._bis_feld.pack(fill="x")
        self._status_label = tk.Label(rahmen, wraplength=320, fg="#c62828")
        self._status_label.pack(pady=(8, 0))
        tk.Button(
            rahmen, text="Bericht erstellen", command=self._bestaetigen
        ).pack(pady=(12, 0))
        tk.Button(rahmen, text="Abbrechen", command=self._fenster.destroy).pack(
            pady=(4, 0)
        )

    def _bestaetigen(self) -> None:
        modus = BerichtZeitraumModus(self._modus_var.get())
        try:
            zeitraum = self._zustand.zeitraum_ermitteln(
                modus, self._von_feld.get(), self._bis_feld.get()
            )
        except BerichtZeitraumFehler as fehler:
            self._status_label.config(text=str(fehler))
            return
        self._fenster.destroy()
        self._bei_bestaetigung(zeitraum)


HILFE_TEXT = (
    "Was macht dieses Programm?\n"
    "Es beobachtet deine Internetverbindung durchgehend und merkt sich,"
    " wann und wo genau ein Problem auftrat -- damit du im Streitfall"
    " zeigen kannst: \"Bei mir ist alles in Ordnung, sieh bei deinem"
    " System nach.\"\n\n"
    "Was bedeutet die Ampelfarbe?\n"
    "Gruen: alles in Ordnung. Gelb: gerade eine Auffaelligkeit. Grau:"
    " die FritzBox ist gerade nicht erreichbar (die Messung ist dann"
    " blind, kein Grund zur Sorge, wenn es kurz ist). Rot: die"
    " Ueberwachung selbst ist ausgefallen (ein Fehler im Programm, nicht"
    " in deiner Leitung) -- bitte das Programm neu starten.\n\n"
    "Was mache ich, wenn mir ein Problem auffaellt?\n"
    "Auf den roten Knopf \"Stoerung jetzt markieren\" druecken. Das ist"
    " optional -- das Programm erkennt die meisten Probleme auch von"
    " selbst -- hilft aber, den genauen Zeitpunkt festzuhalten.\n\n"
    "Wie lese ich den Bericht?\n"
    "Oben steht in ein bis zwei Saetzen das Ergebnis: lag es an deiner"
    " eigenen Leitung/deinem Heimnetz, oder lag es ausserhalb? Darunter"
    " zeigt eine Zeitleiste, wann was passiert ist. Den Bericht kannst"
    " du als Datei weitergeben, z. B. an deinen Internetanbieter.\n\n"
    "Was tut das Programm mit meinen Daten?\n"
    "Alles bleibt auf deinem eigenen Rechner -- keine Cloud, kein Konto,"
    " keine Telemetrie. Die FritzBox wird nur ausgelesen, nie veraendert."
)
"""Laienverstaendlicher Hilfetext ohne Fachvokabular (Ticket #26,
KONZEPT.md §2/§6) -- als Modulkonstante statt in :class:`HilfeDialog`
eingebettet, damit derselbe Text testbar ist, ohne ein tkinter-Fenster
zu instanziieren."""


class HilfeDialog:
    """Statisches Hilfefenster fuer den Laien (Ticket #26) -- ohne eigene
    Zustandslogik, da der Inhalt (:data:`HILFE_TEXT`) fest ist und keine
    Nutzereingabe verarbeitet wird. Erreichbar aus dem Hauptfenster UND
    dem Tray-Menue (Ticket #34: das Tray-Icon ist auf manchen Systemen
    nicht sichtbar, das Hauptfenster ist aber nicht zwingend offen, wenn
    der Nutzer nur ueber das Tray interagiert -- beide Wege bleiben
    deshalb bewusst erhalten statt nur einen zu waehlen)."""

    def __init__(self, elternfenster: tk.Tk | tk.Toplevel) -> None:
        self._fenster = tk.Toplevel(elternfenster)
        self._fenster.title("Hilfe")
        self._fenster.transient(elternfenster)
        self._fenster.grab_set()
        rahmen = tk.Frame(self._fenster, padx=20, pady=16)
        rahmen.pack()
        tk.Label(
            rahmen, text=HILFE_TEXT, wraplength=380, justify="left"
        ).pack()
        tk.Button(rahmen, text="Schliessen", command=self._fenster.destroy).pack(
            pady=(12, 0)
        )


class HauptFenster:
    """Dauerhaftes tkinter-Hauptfenster -- primaere Bedienoberflaeche seit
    Ticket #47 (KONZEPT.md §6.2, Akzeptanzkriterien (a)+(b)).

    Ersetzt :meth:`TrayIcon._statusfenster_oeffnen` als Ort von Ampel-
    Status, Stoerungs-Marker und Bericht-Knopf -- nicht nur kurzzeitig
    on-demand, sondern von Programmstart bis zum expliziten "Beenden".
    Wiederverwendet dieselbe :class:`TrayZustand`-Fachlogik wie bisher
    (keine Duplikation der Ampel-/Knopf-Logik).

    **UX-Entscheidung "Beenden" vs. "X" (Ticket-Vorgabe, fuer Laien nicht
    verwirrend):** Das Fenster-"X" (``WM_DELETE_WINDOW``) beendet das
    Programm genauso wie der explizite "Beenden"-Knopf -- kein
    "Minimieren-statt-Schliessen"-Sonderverhalten, das ein Laie ohne
    Erklaerung falsch deuten koennte ("ich hab doch X gedrueckt, warum
    laeuft das noch?"). Wer das Fenster nur aus dem Weg raeumen will, nutzt
    das normale Windows-Minimieren-Symbol -- das Fenster bleibt dann ganz
    regulaer ueber die Taskleiste/Alt-Tab erreichbar (Akzeptanzkriterium
    (a)), ohne dass diese Klasse dafuer eigene Logik braucht.

    **Einloggen-Knopf (Ticket #48, Architekturentscheidung):**
    ``HauptFenster`` kennt weder ``Monitor`` noch dessen Konstruktion --
    das bliebe sonst doppelt gepflegt (schon in ``gui.py::
    _hauptfenster_mit_monitor_zeigen``) und wuerde einen Importpfad
    ``tray.py -> monitor.py`` erzwingen, den es bisher bewusst nicht gibt
    (``monitor.py`` kennt ``tray.py`` nur ueber die generischen Hook-
    Callbacks, siehe ``Monitor``-Klassendocstring "um einen Zirkelimport zu
    vermeiden"). Stattdessen bekommt ``HauptFenster`` einen einzigen
    injizierbaren Callback ``bei_erfolgreichem_login``: Er wird NACH einem
    erfolgreichen Live-Test (also nachdem ``LoginZustand`` bereits die neue
    ``FritzboxZugriff``-Verbindung aufgebaut und geprueft hat) mit
    (Benutzername, ``FritzboxZugriff``) aufgerufen und liefert den neuen
    ``TrayZustand`` zurueck, den das Hauptfenster ab sofort anzeigt. Die
    eigentliche Umschaltung (alten Monitor stoppen, neuen ``Monitor`` mit
    neuem ``TrayZustand`` starten -- siehe Klassendocstring-Abschnitt
    "TrayZustand-Handling" fuer die Begruendung, warum ein NEUER TrayZustand
    entsteht statt der alte weiterverwendet zu werden) bleibt vollstaendig
    in ``gui.py``, dem bestehenden Ort der Monitor-Orchestrierung. Diese
    Trennung haelt ``HauptFenster`` bei seiner bisherigen Rolle (reine
    GUI-Verdrahtung von ``TrayZustand``/``Speicher``-Fachlogik) und macht
    den neuen Codepfad ohne echtes tkinter/TR-064 testbar (Fake-Callback).

    **TrayZustand-Handling bei Neu-Login (Ticket #48, Punkt 5):** Bei
    erfolgreichem Login mit ANDEREN Zugangsdaten wird ein NEUER
    ``TrayZustand`` erzeugt (nicht der bestehende weiterverwendet).
    Begruendung: Die Ampel-Historie (``_letzte_auffaelligkeit``,
    ``_letzter_erfolgreicher_poll``) gehoert fachlich zur bisherigen
    Verbindung/Session -- nach einem Zugangsdatenwechsel (z. B. anderer
    FritzBox-Benutzer, ggf. sogar anderes Geraet ueber die Fallback-Adresse)
    waere eine "gelb wegen einer Auffaelligkeit von VOR dem Login-Wechsel"-
    Anzeige irrefuehrend. Bei ``mit_gespeichertem_passwort()`` (Punkt 3a
    des Tickets, selber Benutzer, nur erneuter Verbindungsversuch) ist ein
    Zustandsreset ebenfalls unschaedlich (kein Informationsverlust, der dem
    Nutzer fehlen wuerde) und wird aus Konsistenzgruenden identisch
    behandelt -- eine Sonderunterscheidung "nur bei echtem Benutzerwechsel
    zuruecksetzen" haette keinen Mehrwert, aber mehr Faelle zu testen.
    """

    def __init__(
        self,
        zustand: TrayZustand,
        db_pfad: Path,
        konfiguration: Konfiguration | None = None,
        bei_erfolgreichem_login: (
            Callable[[str, FritzboxZugriff], TrayZustand] | None
        ) = None,
        bei_beenden: Callable[[], None] | None = None,
        bei_reset_angefordert: Callable[[], TrayZustand] | None = None,
        programmstart: datetime | None = None,
        bei_periodischem_tick: Callable[[], None] | None = None,
        anwendungs_marker_laeuft: Callable[[], bool] | None = None,
        anwendungs_marker_automatisch_erkannt: Callable[[], str | None] | None = None,
        tk_root: tk.Misc | None = None,
    ) -> None:
        """``konfiguration``/``bei_erfolgreichem_login`` aktivieren den
        Einloggen-Knopf (Ticket #48) -- ohne sie (Standard ``None``) bleibt
        er ausgeblendet, z. B. fuer Tests, die nur die Ampel-/Stoerungs-/
        Bericht-Logik pruefen wollen, ohne eine ``Konfiguration`` zu bauen.
        ``bei_beenden`` wird beim Schliessen aufgerufen (z. B. Monitor/
        Tray-Icon stoppen), bevor das Fenster tatsaechlich zerstoert wird.

        ``bei_reset_angefordert`` aktiviert den Reset-Knopf (Ticket #58,
        analog ``bei_erfolgreichem_login``): ``HauptFenster`` kennt
        ``Monitor`` bewusst nicht direkt (Architekturentscheidung Ticket
        #48), daher wird der eigentliche Stopp-Reset-Neustart-Ablauf ueber
        diesen injizierten Callback in ``gui.py`` erledigt -- diese Klasse
        zeigt nur den Bestaetigungsdialog und ruft den Callback danach auf.
        Ohne ``bei_reset_angefordert`` (Standard ``None``) bleibt der Knopf
        ausgeblendet, z. B. fuer Tests ohne Monitor-Anbindung.

        ``programmstart`` (Ticket #59) ist der Zeitpunkt, zu dem der
        GUI-Prozess gestartet wurde (von ``gui.py`` vor ``monitor.starten()``
        gesetzt) -- Grundlage fuer den Bericht-Zeitraum-Modus "seit
        Programmstart". Bewusst der Prozessstart, nicht der Start des
        aktuellen Monitor-Laufs: bei einem Login-Wechsel (#48) oder
        Datenbank-Reset (#58) wird dieser Wert nicht zurueckgesetzt, da
        "seit ich das Programm heute gestartet habe" die fuer den
        Laien-Nutzer naheliegendere Bedeutung ist.

        ``bei_periodischem_tick`` (Ticket #67): wird bei jedem Durchlauf von
        ``_aktualisieren_periodisch`` mit aufgerufen, bevor das Fenster sich
        erneut plant. Dient dem GUI-seitigen Anschluss des Monitor-
        Watchdogs (``Monitor.tote_threads_melden``, siehe ``gui.py``) --
        ``HauptFenster`` kennt ``Monitor`` weiterhin bewusst nicht direkt
        (gleiche Begruendung wie ``bei_reset_angefordert``), sondern ruft
        nur den injizierten Callback auf. Ohne diesen Hook liefe der
        Watchdog nur in der Konsolenversion (``laufen_bis_abbruch``), nicht
        aber im GUI-Betrieb, der die tkinter-``mainloop`` blockierend nutzt
        und ``laufen_bis_abbruch`` daher nie erreicht.

        ``anwendungs_marker_laeuft`` (Ticket #113): liefert, ob GERADE ein
        Anwendungs-Marker-Zeitraum aktiv ist (``Monitor.
        anwendungs_marker_status()``, gleiche Architekturbegruendung wie
        ``bei_periodischem_tick`` -- ``HauptFenster`` fragt nur den
        injizierten Callback ab, kennt ``Monitor`` nicht direkt). Ohne
        diesen Hook (Standard ``None``, z. B. in Tests ohne Monitor-
        Anbindung) zeigt die Statusanzeige den konfigurierten Modus/
        Prozessnamen weiterhin an, aber ohne live "laeuft/laeuft nicht"-
        Information.

        ``anwendungs_marker_automatisch_erkannt`` (Ticket #116): liefert im
        Modus AUTOMATISCH den aktuell erkannten Prozessnamen (``Monitor.
        _sitzung.erkannter_prozessname``, gleiche Architekturbegruendung
        wie ``anwendungs_marker_laeuft``). Ohne diesen Hook zeigt die
        Statusanzeige im Automatik-Modus nur "kein Programm erkannt".

        ``tk_root`` (Ticket #179, ausschliesslich fuer Tests gedacht): ohne
        Angabe (Standard ``None``, so laeuft der echte Programmbetrieb
        immer) erzeugt diese Klasse wie bisher eine eigene ``tk.Tk()``-
        Instanz. Wird eine Root uebergeben, entsteht stattdessen ein
        ``tk.Toplevel(tk_root)`` -- damit koennen Tests eine einzige,
        session-weite Tk-Root wiederverwenden statt pro Test einen neuen
        Tcl-Interpreter zu erzeugen (mehrere ``tk.Tk()``-Instanzen im
        selben Prozess sind ein dokumentiertes CPython/Tcl-Korruptions-
        risiko, siehe ``TrayIcon.hauptthread_verdrahten``-Docstring
        Ticket #178 sowie Ticket #179).
        """
        self._zustand = zustand
        self._db_pfad = db_pfad
        self._konfiguration = konfiguration
        self._bei_erfolgreichem_login = bei_erfolgreichem_login
        self._bei_beenden = bei_beenden
        self._bei_reset_angefordert = bei_reset_angefordert
        self._programmstart = programmstart
        self._bei_periodischem_tick = bei_periodischem_tick
        self._anwendungs_marker_laeuft = anwendungs_marker_laeuft
        self._anwendungs_marker_automatisch_erkannt = (
            anwendungs_marker_automatisch_erkannt
        )
        self._fenster: tk.Tk | tk.Toplevel = (
            tk.Toplevel(tk_root) if tk_root is not None else tk.Tk()
        )
        self._fenster.title("LeitungsWaechter")
        self._fenster.protocol("WM_DELETE_WINDOW", self._beenden)
        rahmen = tk.Frame(self._fenster, padx=20, pady=16)
        rahmen.pack()
        # Sichtbar oben im Fenster (nicht als Footer-Fussnote) --
        # Ticket #140/EPIC #127, siehe KI_KENNZEICHNUNG_HINWEIS-Docstring.
        tk.Label(
            rahmen,
            text=KI_KENNZEICHNUNG_HINWEIS,
            wraplength=320,
            justify="left",
            bg="#eef4ff",
            padx=8,
            pady=6,
            font=("TkDefaultFont", 8),
        ).pack(fill="x", pady=(0, 10))
        self._status_label = tk.Label(
            rahmen, text=self._zustand.status_satz(), wraplength=320, padx=0, pady=12
        )
        self._status_label.pack()
        self._benutzer_label = tk.Label(rahmen, text=self._benutzer_text(), fg="#555")
        self._benutzer_label.pack(pady=(0, 12))
        if konfiguration is not None and bei_erfolgreichem_login is not None:
            tk.Button(
                rahmen,
                text="Einloggen...",
                command=self._login_dialog_oeffnen,
                padx=12,
                pady=4,
            ).pack(pady=(0, 12))
        self._mini_zeitstrahl = self._mini_zeitstrahl_erstellen(rahmen)
        self._mini_zeitstrahl_zeichnen()
        self._live_ping_graph = self._live_ping_graph_erstellen(rahmen)
        self._live_ping_graph_zeichnen()
        self._ereignisliste = self._ereignisliste_erstellen(rahmen)
        # Getrennt von der Datenbank-Befuellung: TrayZustand.juengste_ereignisse
        # (In-Memory seit Programmstart) beginnt hier immer leer, unabhaengig
        # davon, was aus der Datenbank initial angezeigt wird -- der Marker
        # verhindert, dass _ereignisliste_aktualisieren() beim ersten
        # periodischen Tick etwas doppelt einfuegt.
        self._ereignisliste_letzter_bekannter: EreignisEintrag | None = None
        self._ereignisliste_befuellen()
        tk.Label(
            rahmen,
            text=ZEITZONEN_HINWEIS,
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(pady=(0, 8))
        tk.Button(
            rahmen,
            text="Stoerung jetzt markieren",
            command=lambda: stoerung_markieren(self._db_pfad),
            bg="#c62828",
            fg="white",
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        tk.Button(
            rahmen,
            text="Bericht erstellen...",
            command=self._berichtzeitraum_dialog_oeffnen,
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        tk.Button(
            rahmen,
            text="Status- und Qualitaetsbericht erstellen",
            command=self._statusbericht_erstellen,
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        self._anwendungs_marker_aktiv_var = tk.BooleanVar(
            value=self._anwendungs_marker_modus() != AnwendungsMarkerModus.AUS
        )
        tk.Checkbutton(
            rahmen,
            text="Anwendungs-Marker aktiv (nur Zeitraum-Hervorhebung im"
            " Bericht -- die Leitungsueberwachung laeuft immer weiter)",
            variable=self._anwendungs_marker_aktiv_var,
            command=self._anwendungs_marker_umgeschaltet,
            wraplength=320,
            justify="left",
        ).pack(pady=(4, 0), anchor="w")
        self._anwendungs_marker_status_label = tk.Label(
            rahmen, text=self._anwendungs_marker_status_text(), fg="#555"
        )
        self._anwendungs_marker_status_label.pack(pady=(0, 8))
        tk.Button(
            rahmen,
            text="Anwendungs-Marker: Programm auswaehlen...",
            command=self._anwendungs_marker_pfad_waehlen,
            padx=12,
            pady=4,
        ).pack(pady=(0, 12))
        tk.Button(
            rahmen,
            text="Anwendungs-Marker: Aus Zwischenablage einfuegen",
            command=self._anwendungs_marker_aus_zwischenablage,
            padx=12,
            pady=4,
        ).pack(pady=(0, 12))
        if bei_reset_angefordert is not None:
            tk.Button(
                rahmen,
                text="Datenbank zuruecksetzen...",
                command=self._reset_anfordern,
                padx=12,
                pady=4,
            ).pack(pady=(0, 12))
        tk.Button(
            rahmen, text="Hilfe", command=self._hilfe_oeffnen, padx=12, pady=4
        ).pack(pady=(0, 4))
        tk.Button(
            rahmen, text="Beenden", command=self._beenden, padx=12, pady=4
        ).pack()
        self._aktualisieren_periodisch()

    def _hilfe_oeffnen(self) -> None:
        HilfeDialog(self._fenster)

    def tray_verdrahten(self, tray: TrayIcon) -> None:
        """Verbindet ein :class:`TrayIcon` mit dieser bereits erzeugten
        Tk-Root (Ticket #178) -- kapselt :meth:`TrayIcon.hauptthread_verdrahten`,
        damit ``gui.py`` nicht selbst auf das private ``self._fenster``
        zugreifen muss. ``gui.py`` erzeugt ``TrayIcon`` vor ``HauptFenster``
        (siehe ``TrayIcon``-Klassendocstring), daher kann diese Verdrahtung
        erst hier, nach der ``HauptFenster``-Konstruktion, erfolgen."""
        tray.hauptthread_verdrahten(self._fenster, self._im_hauptthread_ausfuehren)

    def _im_hauptthread_ausfuehren(self, fn: Callable[[], None]) -> None:
        """``tk.Misc.after()`` liefert eine After-ID (``str``) zurueck --
        :meth:`TrayIcon.hauptthread_verdrahten` erwartet einen Callback
        ohne Rueckgabewert, daher dieser schmale Wrapper statt direkter
        Weitergabe von ``self._fenster.after``."""
        self._fenster.after(0, fn)

    def ausfuehren(self) -> None:
        """Startet den blockierenden tkinter-Loop (bis 'Beenden'/Fenster-X)."""
        self._fenster.mainloop()

    def _ereignisliste_erstellen(self, rahmen: tk.Frame) -> tk.Listbox:
        """Baut das scrollbare Live-Ereignis-Log (Ticket #50, Akzeptanzkriterium
        (a)) -- positioniert zwischen Einloggen-Knopf und Stoerungs-Marker-Knopf
        (bzw. direkt unter dem Benutzer-Label ohne Einloggen-Knopf, was sich
        hier automatisch aus der Aufrufreihenfolge in ``__init__`` ergibt).

        Die Sortierrichtung (neueste Eintraege oben, Ticket #50/#57) ist ohne
        Beschriftung aus der Liste allein nicht erkennbar (Befund EPIC #151,
        ausgeloest durch ein Missverstaendnis bei Ticket #150) -- daher ein
        Titel-Label direkt ueber der Liste, statt die Sortierrichtung nur
        implizit im Verhalten stecken zu lassen."""
        tk.Label(
            rahmen,
            text="Letzte Ereignisse (neueste zuerst, oben)",
            fg="#555",
        ).pack(pady=(4, 0), anchor="w")
        listen_rahmen = tk.Frame(rahmen)
        listen_rahmen.pack(pady=(0, 12), fill="both")
        scrollbar = tk.Scrollbar(listen_rahmen)
        scrollbar.pack(side="right", fill="y")
        listbox = tk.Listbox(
            listen_rahmen,
            height=6,
            width=42,
            yscrollcommand=scrollbar.set,
        )
        listbox.pack(side="left", fill="both", expand=True)
        scrollbar.config(command=listbox.yview)
        return listbox

    def _ereignisliste_befuellen(self) -> None:
        """Initiale Befuellung aus der Datenbank (Akzeptanzkriterium (b)).

        Zeitraum letzte 24h: deckt einen typischen Nutzungszeitraum samt
        Vorlauf ab, ohne bei einem dauerhaft im Hintergrund laufenden
        Programm (Autostart mit Windows, KONZEPT.md §3.1) unbegrenzt viele
        Eintraege auf einmal zu laden.
        """
        bis = self._zustand.wanduhr()
        von = bis - timedelta(hours=EREIGNISLISTE_INITIAL_ZEITRAUM_STUNDEN)
        try:
            with Speicher(self._db_pfad) as speicher:
                ereignisse = speicher.ereignisse_lesen(
                    von.isoformat(timespec="seconds"), bis.isoformat(timespec="seconds")
                )
        except Exception:
            logger.exception(
                "Live-Ereignisliste: initiale Befuellung aus der Datenbank"
                " fehlgeschlagen (ignoriert, Liste startet leer)."
            )
            return
        # Neueste zuerst, wie juengste_ereignisse es auch liefert -- Liste
        # kommt bereits chronologisch aufsteigend aus der DB. sequenz zaehlt
        # hier nur INNERHALB dieser einmaligen Anzeige hoch (Ticket #105) --
        # dieser Pfad vergleicht nie gegen TrayZustand._naechste_ereignis_
        # sequenz, da _ereignisliste_letzter_bekannter erst beim naechsten
        # periodischen Tick gesetzt wird, nicht hier.
        neueste_zuerst = [
            EreignisEintrag(datetime.fromisoformat(e.ts), e.typ, i)
            for i, e in enumerate(reversed(ereignisse))
        ]
        # naechstes_bekanntes_datum=None: die Listbox ist an dieser Stelle
        # noch leer, es gibt also keinen bereits vorhandenen Eintrag, gegen
        # dessen Datum der aelteste neue Eintrag verglichen werden muesste.
        zeilen = _zeilen_mit_datumstrennzeilen(
            _live_log_relevant(neueste_zuerst), None
        )
        # Ticket #157 (G10-Fund): _zeilen_mit_datumstrennzeilen() liefert
        # laut eigenem Docstring die Zeilen bereits FERTIG in
        # insert(0, ...)-Reihenfolge -- ein zusaetzliches reversed() hier
        # kehrte die Sortierung ein zweites Mal um und zeigte bei mehreren
        # gleichzeitig neuen Eintraegen faelschlich die AELTESTEN oben statt
        # der NEUESTEN (bei genau einem Eintrag fiel das nicht auf).
        for zeile in zeilen:
            self._ereignisliste.insert(0, zeile)

    def _ereignisliste_aktualisieren(self) -> None:
        """Fuegt seit dem letzten Aufruf neu gemeldete Ereignisse oben ein
        (Akzeptanzkriterium (c)) -- haengt nur die tatsaechlich neuen
        Eintraege an, statt die Liste bei jedem Tick komplett neu
        aufzubauen, damit eine laufende Scroll-Position des Nutzers nicht
        bei jeder Aktualisierung verloren geht.
        """
        aktuelle = self._zustand.juengste_ereignisse
        neue_eintraege = _neue_ereignisse_seit(
            aktuelle, self._ereignisliste_letzter_bekannter
        )
        if not neue_eintraege:
            return
        naechstes_bekanntes_datum = (
            self._ereignisliste_letzter_bekannter.zeitpunkt.astimezone().date()
            if self._ereignisliste_letzter_bekannter is not None
            else None
        )
        # Ticket #160: die Sequenznummer-Fortschreibung unten
        # (self._ereignisliste_letzter_bekannter = aktuelle[0]) bezieht sich
        # bewusst auf die UNGEFILTERTE Liste -- nur die Zeilenerzeugung wird
        # gefiltert. Wuerde stattdessen der gefilterte letzte Eintrag als
        # Wasserzeichen gesetzt, wuerde eine dazwischenliegende
        # ausgeschlossene LATENZSPITZE beim naechsten Tick faelschlich
        # erneut als "neu" erkannt.
        zeilen = _zeilen_mit_datumstrennzeilen(
            _live_log_relevant(neue_eintraege), naechstes_bekanntes_datum
        )
        # Ticket #157: siehe Kommentar in _ereignisliste_befuellen() --
        # dasselbe zusaetzliche reversed() kehrte hier bei mehreren
        # gleichzeitig neuen Ereignissen (z.B. Reconnect + mehrere Resyncs
        # im selben Poll) die Reihenfolge faelschlich um.
        for zeile in zeilen:
            self._ereignisliste.insert(0, zeile)
        self._ereignisliste_letzter_bekannter = aktuelle[0]

    def _mini_zeitstrahl_erstellen(self, rahmen: tk.Frame) -> tk.Canvas:
        """Baut den kompakten Live-Zeitstrahl (Ticket #62) -- zeigt die
        letzten :data:`MINI_ZEITSTRAHL_FENSTER_MINUTEN` Minuten als
        schmalen Streifen zwischen Benutzer-Label und Ereignisliste.

        ``tk.Canvas`` statt SVG: tkinter hat kein natives SVG-Rendering,
        Canvas ist der uebliche Weg fuer sowas in reinem tkinter (kein
        zusaetzliches Paket noetig, KONZEPT.md §4 "keine weiteren
        Laufzeitabhaengigkeiten"). Wird komplett neu gezeichnet statt
        Canvas-Items zu aktualisieren -- bei der geringen Elementzahl
        dieses kleinen Widgets unproblematisch, deutlich einfacher als
        Diff-Logik.

        Weder Zeitspanne noch Farbbedeutung der Punkte waren bisher im
        Fenster selbst erkennbar (Befund EPIC #151/Ticket #153) -- die
        Farblegende existierte nur im separaten HTML-Bericht
        (``bericht.py::_zeitstrahl_legende``, Ticket #61). Zeitachsen-Zeile
        und kompakte Legende ergaenzen dasselbe Muster hier, statt eine neue
        Loesung zu erfinden.
        """
        zeitachsen_rahmen = tk.Frame(rahmen)
        zeitachsen_rahmen.pack(fill="x")
        tk.Label(
            zeitachsen_rahmen,
            text=f"vor {MINI_ZEITSTRAHL_FENSTER_MINUTEN} Min",
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(side="left")
        tk.Label(
            zeitachsen_rahmen,
            text="jetzt",
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(side="right")
        canvas = tk.Canvas(
            rahmen,
            width=320,
            height=_MINI_ZEITSTRAHL_HOEHE,
            bg="white",
            highlightthickness=1,
            highlightbackground="#ccc",
        )
        canvas.pack()
        legende_rahmen = tk.Frame(rahmen)
        legende_rahmen.pack(pady=(2, 12), anchor="w")
        for farbe, text in (
            (_LEITUNGSEREIGNIS_FARBE, "Leitungs-Ereignis"),
            (_MINI_ZEITSTRAHL_STOERUNG_FARBE, "Störungs-Marker"),
        ):
            punkt = tk.Canvas(
                legende_rahmen, width=12, height=12, highlightthickness=0
            )
            punkt.create_oval(2, 2, 10, 10, fill=farbe, outline="")
            punkt.pack(side="left", padx=(4, 2))
            tk.Label(
                legende_rahmen, text=text, fg="#666", font=("TkDefaultFont", 8)
            ).pack(side="left", padx=(0, 8))
        return canvas

    def _mini_zeitstrahl_zeichnen(self) -> None:
        """Zeichnet den Mini-Zeitstrahl komplett neu (Ticket #62)."""
        self._mini_zeitstrahl.delete("all")
        breite = int(self._mini_zeitstrahl.cget("width"))
        mitte_y = _MINI_ZEITSTRAHL_HOEHE // 2
        self._mini_zeitstrahl.create_line(
            4, mitte_y, breite - 4, mitte_y, fill="#999"
        )
        jetzt = self._zustand.wanduhr()
        marker = _mini_zeitstrahl_marker(
            self._zustand.juengste_ereignisse,
            jetzt,
            MINI_ZEITSTRAHL_FENSTER_MINUTEN,
        )
        for anteil, eintrag in marker:
            x = 4 + anteil * (breite - 8)
            farbe = _mini_zeitstrahl_farbe(eintrag.typ)
            radius = 5 if eintrag.typ in _STOERUNGS_EREIGNIS_TYPEN else 3
            self._mini_zeitstrahl.create_oval(
                x - radius,
                mitte_y - radius,
                x + radius,
                mitte_y + radius,
                fill=farbe,
                outline="",
            )

    def _live_ping_graph_erstellen(self, rahmen: tk.Frame) -> tk.Canvas:
        """Baut den kontinuierlichen Live-Ping-Graph (Ticket #161, EPIC
        #159) -- ersetzt die entfernte LATENZSPITZE-Einzelmeldung (Ticket
        #160) durch eine Darstellung, die keine Ursachenaussage
        suggeriert, die die Messmethode nicht liefern kann (Nutzerfeedback
        Joerg 2026-07-28: "ist es die normale auslastung im eigenen
        netzwerk? Oder schwaechelt der provider? ... Wenn es nur eine
        normale auslastung ist reicht ein live-ping-graph aus, ist sogar
        besser").

        Zeitachsen- und Y-Achsen-Beschriftung von Anfang an vorhanden
        (Lehre aus EPIC #151/Ticket #153/#158, wo beides erst nachtraeglich
        ergaenzt werden musste)."""
        zeitachsen_rahmen = tk.Frame(rahmen)
        zeitachsen_rahmen.pack(fill="x")
        tk.Label(
            zeitachsen_rahmen,
            text=f"vor {LIVE_PING_GRAPH_FENSTER_MINUTEN} Min",
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(side="left")
        tk.Label(
            zeitachsen_rahmen,
            text="jetzt",
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(side="right")
        tk.Label(
            rahmen,
            text="Antwortzeit zur FritzBox (Ping, ms)",
            fg="#888",
            font=("TkDefaultFont", 8),
        ).pack(anchor="w")
        canvas = tk.Canvas(
            rahmen,
            width=320,
            height=_LIVE_PING_GRAPH_HOEHE,
            bg="white",
            highlightthickness=1,
            highlightbackground="#ccc",
        )
        canvas.pack()
        # Ticket #162: die Min/Max-Beschriftung stand zunaechst IM Canvas
        # (create_text) -- dort konnte die RTT-Linie je nach Datenlage
        # exakt durch den Text verlaufen und ihn ueberdecken (Joergs
        # Screenshot 2026-07-28). Eigenes Label UNTERHALB des Canvas, analog
        # zur bereits so geloesten Zeitachsen-Beschriftung oben, schliesst
        # eine Ueberlappung durch die Zeichenflaeche strukturell aus.
        self._live_ping_graph_werte_label = tk.Label(
            rahmen, fg="#999", font=("TkDefaultFont", 8)
        )
        self._live_ping_graph_werte_label.pack(pady=(0, 12), anchor="e")
        return canvas

    def _live_ping_graph_zeichnen(self) -> None:
        """Zeichnet den Live-Ping-Graph komplett neu (Ticket #161), analog
        zu :meth:`_mini_zeitstrahl_zeichnen` -- liest die juengsten
        RTT-Messungen direkt aus der Datenbank, da ``TrayZustand`` (anders
        als bei Ereignissen) keine In-Memory-Historie einzelner Messwerte
        haelt (jeder Ping-Wert wird von ``monitor.py::_ping_schleife``
        sofort in die Datenbank geschrieben, nicht zusaetzlich im Prozess
        gepuffert)."""
        self._live_ping_graph.delete("all")
        breite = int(self._live_ping_graph.cget("width"))
        jetzt = self._zustand.wanduhr()
        fenster_start = jetzt - timedelta(minutes=LIVE_PING_GRAPH_FENSTER_MINUTEN)
        try:
            with Speicher(self._db_pfad) as speicher:
                messungen = [
                    m
                    for m in speicher.messungen_lesen(
                        "rtt_ms",
                        fenster_start.isoformat(timespec="seconds"),
                        jetzt.isoformat(timespec="seconds"),
                    )
                    if m.quelle == _LIVE_PING_GRAPH_QUELLE
                ]
        except Exception:
            logger.exception(
                "Live-Ping-Graph: Messwerte konnten nicht aus der Datenbank"
                " gelesen werden (ignoriert, Graph bleibt leer)."
            )
            return
        punkte = _live_ping_graph_punkte(
            messungen, jetzt, LIVE_PING_GRAPH_FENSTER_MINUTEN
        )
        if not punkte:
            self._live_ping_graph_werte_label.config(text="")
            return
        werte = [wert for _, wert in punkte]
        minimum = min(werte)
        maximum = max(werte)
        spanne = max(maximum - minimum, 1.0)

        def y(wert: float) -> float:
            anteil = (wert - minimum) / spanne
            # Hoehere RTT = schlechtere Qualitaet = weiter UNTEN (uebliche
            # Lesart "oben ist gut"), konsistent mit bericht.py::
            # _qualitaetsgraph_svg -- siehe dortige y()-Funktion und
            # Ticket #158 (Achsenbeschriftung muss die Richtung eindeutig
            # benennen, nicht nur nackte Zahlen zeigen).
            return 4 + (1 - anteil) * (_LIVE_PING_GRAPH_HOEHE - 8)

        # Ticket #162: als Label UNTER dem Canvas statt als create_text IM
        # Canvas (siehe Kommentar in _live_ping_graph_erstellen) -- kann
        # dadurch nie von der RTT-Linie ueberdeckt werden.
        self._live_ping_graph_werte_label.config(
            text=f"langsamste: {maximum:.0f} ms · schnellste: {minimum:.0f} ms"
        )
        koordinaten = [
            koordinate
            for anteil, wert in punkte
            for koordinate in (4 + anteil * (breite - 8), y(wert))
        ]
        if len(punkte) == 1:
            x, ypos = koordinaten
            self._live_ping_graph.create_oval(
                x - 2, ypos - 2, x + 2, ypos + 2, fill="#1565c0", outline=""
            )
        else:
            self._live_ping_graph.create_line(
                *koordinaten, fill="#1565c0", width=1.5
            )

    def _benutzer_text(self) -> str:
        """Text fuer das Benutzer-Label (Akzeptanzkriterium (a)).

        Reagiert seit Ticket #55 auf den Live-Ueberwachungszustand: bleiben
        erfolgreiche Polls ueber die Schwelle (§6.2, ``NICHT_ERREICHBAR_
        SCHWELLE_S``) aus, wird das statt eines dauerhaft unveraenderten
        "Verbunden als: X" um einen Warnzusatz ergaenzt -- vorher zeigte
        dieses Label immer denselben Text, selbst wenn die Ueberwachung
        laengst nicht mehr aktiv war (Nutzerfeedback 2026-07-21: "es stand
        die ganze Zeit Verbunden als ..., das laesst mich vermuten/sicher
        sein, dass ueberwacht wurde" -- ohne belastbaren Beleg dafuer).
        """
        if self._konfiguration is None:
            return ""
        benutzer = self._konfiguration.fritzbox_benutzer
        text = f"Verbunden als: {benutzer or '(Standardbenutzer)'}"
        unterbrochen_seit = self._zustand.ueberwachung_unterbrochen_seit_text()
        if unterbrochen_seit is not None:
            text += f" -- Ueberwachung unterbrochen ({unterbrochen_seit})"
        return text

    def _login_dialog_oeffnen(self) -> None:
        """Oeffnet den Re-Login-Dialog (Akzeptanzkriterium (b))."""
        if self._konfiguration is None or self._bei_erfolgreichem_login is None:
            return  # pragma: no cover - durch Button-Erzeugung ausgeschlossen
        LoginDialog(
            self._fenster,
            LoginZustand(self._konfiguration),
            bei_erfolg=self._login_erfolgreich,
        )

    def _login_erfolgreich(self, ergebnis: LoginErgebnis) -> None:
        """Reihenfolge-kritisch (Ticket #48 Punkt 6): ``LoginZustand`` hat die
        neue Verbindung bereits erfolgreich aufgebaut und geprueft, BEVOR
        diese Methode ueberhaupt aufgerufen wird -- das Umschalten
        (``bei_erfolgreichem_login``, stoppt in ``gui.py`` den alten
        Monitor und startet den neuen) geschieht deshalb erst, nachdem der
        neue Zugriff feststeht. Bei einem fehlgeschlagenen Versuch bleibt
        der Dialog offen und diese Methode wird nie aufgerufen (siehe
        ``LoginDialog._auswerten``) -- der alte Monitor/Zustand bleibt so
        unangetastet (Akzeptanzkriterium (e)).
        """
        if (
            self._konfiguration is None
            or self._bei_erfolgreichem_login is None
            or ergebnis.benutzer is None
            or ergebnis.zugriff is None
        ):
            return  # pragma: no cover - durch _login_dialog_oeffnen ausgeschlossen
        try:
            neuer_zustand = self._bei_erfolgreichem_login(
                ergebnis.benutzer, ergebnis.zugriff
            )
        except Exception:
            logger.exception(
                "Umschalten auf neue Zugangsdaten fehlgeschlagen -"
                " Programmzustand kann inkonsistent sein."
            )
            messagebox.showerror(
                "Einloggen fehlgeschlagen",
                "Die neue Verbindung wurde hergestellt, aber die Umschaltung"
                " des Hintergrund-Monitors ist fehlgeschlagen. Bitte das"
                " Programm neu starten.",
            )
            return
        self._zustand = neuer_zustand
        # fritzbox_benutzer stammt aus der frisch neu geladenen Konfiguration
        # (gui.py laedt sie nach dem Speichern neu, siehe dortige
        # Begruendung), nicht aus dem alten self._konfiguration-Objekt --
        # Konfiguration ist ein frozen dataclass, "aktualisieren" bedeutet
        # hier bewusst: komplett ersetzen, nicht mutieren.
        self._konfiguration = Konfiguration(
            fritzbox_adresse=self._konfiguration.fritzbox_adresse,
            fritzbox_fallback_adresse=self._konfiguration.fritzbox_fallback_adresse,
            fritzbox_benutzer=ergebnis.benutzer,
            anwendungs_prozessname=self._konfiguration.anwendungs_prozessname,
            ping_ziele_wan=self._konfiguration.ping_ziele_wan,
            datenverzeichnis=self._konfiguration.datenverzeichnis,
            diagnose_zielhost=self._konfiguration.diagnose_zielhost,
            diagnose_zielport=self._konfiguration.diagnose_zielport,
            anwendungs_marker_modus=self._konfiguration.anwendungs_marker_modus,
        )
        self._benutzer_label.config(text=self._benutzer_text())
        self._status_label.config(text=self._zustand.status_satz())
        logger.info("Login-Knopf: erfolgreich auf Benutzer %s umgeschaltet.",
                    ergebnis.benutzer)

    def _berichtzeitraum_dialog_oeffnen(self) -> None:
        """Oeffnet den Zeitraum-Dialog vor der Berichtserstellung (Ticket #59)."""
        BerichtZeitraumDialog(
            self._fenster,
            BerichtZeitraumZustand(programmstart=self._programmstart),
            bei_bestaetigung=self._berichtzeitraum_bestaetigt,
        )

    def _berichtzeitraum_bestaetigt(
        self, zeitraum: tuple[datetime, datetime] | None
    ) -> None:
        """Erstellt den Bericht mit dem im Dialog gewaehlten Zeitraum."""
        _bericht_knopf_gedrueckt(self._db_pfad, zeitraum=zeitraum)

    def _statusbericht_erstellen(self) -> None:
        """Erstellt den ereignisunabhaengigen Status-/Qualitaetsbericht
        (Ticket #125) -- kein eigener Zeitraum-Dialog (im Unterschied zum
        Stoerungsbericht), nutzt immer den Standard-Auswertungszeitraum,
        da eine praeventive Grundqualitaets-Einschaetzung keinen vom
        Nutzer gewaehlten Zeitfenster-Fokus braucht."""
        _statusbericht_knopf_gedrueckt(self._db_pfad)

    def _anwendungs_marker_pfad_waehlen(self) -> None:
        """Oeffnet den Datei-Auswahl-Dialog fuer den manuellen
        Anwendungs-Marker (Ticket #110) und speichert die Auswahl.

        Nutzt ``self._db_pfad.parent`` als Datenverzeichnis statt
        ``self._konfiguration.datenverzeichnis`` -- der Anwendungs-Marker
        ist unabhaengig vom FritzBox-Login nutzbar, ``self._konfiguration``
        kann ``None`` sein (kein Login), ``self._db_pfad`` ist dagegen
        immer gesetzt.
        """
        prozessname = _anwendungs_marker_pfad_dialog(self._db_pfad.parent)
        if prozessname:
            messagebox.showinfo(
                "Anwendungs-Marker",
                f"Wird ab jetzt ueberwacht: {prozessname}",
            )
        self._anwendungs_marker_anzeige_aktualisieren()

    def _anwendungs_marker_aus_zwischenablage(self) -> None:
        """Uebernimmt einen Dateipfad aus der Zwischenablage als manuellen
        Anwendungs-Marker (Ticket #112). Leere/ungueltige Zwischenablage
        wird per Rueckmeldung an den Nutzer klar kommuniziert, statt
        stillschweigend nichts zu tun."""
        prozessname = _anwendungs_marker_zwischenablage_einfuegen(
            self._db_pfad.parent
        )
        if prozessname:
            messagebox.showinfo(
                "Anwendungs-Marker",
                f"Wird ab jetzt ueberwacht: {prozessname}",
            )
        else:
            messagebox.showwarning(
                "Anwendungs-Marker",
                "In der Zwischenablage wurde kein gueltiger Dateipfad"
                " gefunden.",
            )
        self._anwendungs_marker_anzeige_aktualisieren()

    def _anwendungs_marker_modus(self) -> AnwendungsMarkerModus:
        """Liest den aktuellen Anwendungs-Marker-Modus frisch aus der INI
        (Ticket #113) -- NICHT aus ``self._konfiguration`` (kann ``None``
        sein bzw. wird durch die Pfad-Dialog-/Zwischenablage-Buttons
        veraendert, ohne dass ``self._konfiguration`` selbst mit-
        aktualisiert wird -- diese Felder betreffen nur FritzBox-
        Zugangsdaten, siehe Login-Wechsel-Handling)."""
        return konfiguration_laden(self._db_pfad.parent).anwendungs_marker_modus

    def _anwendungs_marker_status_text(self) -> str:
        """Baut den Statusanzeige-Text (Ticket #113/#116, Akzeptanzkriterium a/e)."""
        konfiguration = konfiguration_laden(self._db_pfad.parent)
        laeuft = (
            self._anwendungs_marker_laeuft()
            if self._anwendungs_marker_laeuft is not None
            else None
        )
        automatisch_erkannt = (
            self._anwendungs_marker_automatisch_erkannt()
            if self._anwendungs_marker_automatisch_erkannt is not None
            else None
        )
        return anwendungs_marker_statustext(konfiguration, laeuft, automatisch_erkannt)

    def _anwendungs_marker_anzeige_aktualisieren(self) -> None:
        """Zeichnet Statuslabel und Ein/Aus-Schalter aus dem aktuellen
        INI-Stand neu (Ticket #113) -- aufgerufen nach jeder Aenderung
        (Pfad-Dialog, Zwischenablage, Checkbutton) sowie periodisch."""
        self._anwendungs_marker_status_label.config(
            text=self._anwendungs_marker_status_text()
        )
        self._anwendungs_marker_aktiv_var.set(
            self._anwendungs_marker_modus() != AnwendungsMarkerModus.AUS
        )

    def _anwendungs_marker_umgeschaltet(self) -> None:
        """Checkbutton-Callback (Ticket #113, Akzeptanzkriterium b):
        schaltet den Anwendungs-Marker komplett aus bzw. auf den zuletzt
        manuell gewaehlten Prozessnamen zurueck. Aenderung wird sofort in
        der INI persistiert, analog zu den bestehenden Konfigurations-
        aenderungen (Pfad-Dialog/Zwischenablage) in dieser Klasse.

        Kein Ziel gewaehlt und Nutzer versucht einzuschalten: Checkbutton
        wird zurueckgesetzt, stattdessen der Pfad-Dialog geoeffnet
        (:func:`anwendungs_marker_umschalten` signalisiert das ueber die
        Rueckgabe ``kein_ziel_dialog_oeffnen``).
        """
        ergebnis = anwendungs_marker_umschalten(
            self._db_pfad.parent, self._anwendungs_marker_aktiv_var.get()
        )
        if ergebnis.kein_ziel_dialog_oeffnen:
            self._anwendungs_marker_aktiv_var.set(False)
            self._anwendungs_marker_pfad_waehlen()
            return
        self._anwendungs_marker_anzeige_aktualisieren()

    def _aktualisieren_periodisch(self) -> None:
        """Aktualisiert Ampel-Satz, Benutzer-Label und Ereignisliste, plant
        sich selbst erneut.

        Schliesst die in Ticket #47 (Punkt 5) benannte Luecke: bisher
        wurde ``TrayZustand``/Ampel nirgends periodisch neu gezeichnet.
        ``tkinter.after()`` ist der uebliche, non-blocking Mechanismus
        dafuer (laeuft im selben Thread wie ``mainloop()``, keine
        Thread-Synchronisation noetig). Seit Ticket #55 wird hier zusaetzlich
        ``_benutzer_label`` aktualisiert -- ohne das wuerde der neue
        Warnzusatz aus ``_benutzer_text()`` nie automatisch erscheinen,
        sondern nur zufaellig bei einer anderen Aktion (z. B. Login-Wechsel).
        Seit Ticket #50 zusaetzlich die Live-Ereignisliste (Akzeptanz-
        kriterium (c): neue Ereignisse erscheinen automatisch, ohne dass
        der Nutzer etwas tun muss). Seit Ticket #62 zusaetzlich der
        kompakte Mini-Zeitstrahl -- komplett neu gezeichnet statt wie die
        Ereignisliste inkrementell aktualisiert, da das Zeitfenster
        (:data:`MINI_ZEITSTRAHL_FENSTER_MINUTEN`) selbst mit der Zeit
        wandert: auch ohne neue Ereignisse muss ein Marker, der aus dem
        30-Minuten-Fenster herauslaeuft, wieder verschwinden.
        """
        self._status_label.config(text=self._zustand.status_satz())
        self._benutzer_label.config(text=self._benutzer_text())
        self._ereignisliste_aktualisieren()
        self._mini_zeitstrahl_zeichnen()
        self._live_ping_graph_zeichnen()
        self._anwendungs_marker_anzeige_aktualisieren()
        if self._bei_periodischem_tick is not None:
            try:
                self._bei_periodischem_tick()
            except Exception:
                logger.exception("Periodischer Tick-Hook fehlgeschlagen (ignoriert)")
        self._fenster.after(AMPEL_AKTUALISIERUNG_MS, self._aktualisieren_periodisch)

    def _beenden(self) -> None:
        if self._bei_beenden is not None:
            try:
                self._bei_beenden()
            except Exception:
                logger.exception("Aufraeumen beim Beenden fehlgeschlagen (ignoriert).")
        self._fenster.destroy()

    def _reset_anfordern(self) -> None:
        """Bestaetigungsdialog + Ausloesen des Resets (Ticket #58).

        Unumkehrbarer Datenverlust -- Sicherheitsabfrage ist zwingend
        (Grundsatz "nichts uebersteuern ohne Bestaetigung" gilt auch fuer
        destruktive Nutzeraktionen im eigenen Programm, nicht nur fuer
        Agenten-Aktionen). Bei Bestaetigung: der eigentliche Stopp-Reset-
        Neustart-Ablauf liegt im injizierten Callback (siehe ``__init__``-
        Docstring); diese Methode uebernimmt danach nur den neuen
        ``TrayZustand`` und leert die Live-Ereignisliste (die sonst
        weiterhin alte, jetzt geloeschte Ereignisse zeigen wuerde).
        """
        if self._bei_reset_angefordert is None:
            return  # pragma: no cover - durch Button-Erzeugung ausgeschlossen
        bestaetigt = messagebox.askyesno(
            "Datenbank zuruecksetzen",
            "Alle bisher aufgezeichneten Messungen, Ereignisse und"
            " markierten Nutzungszeitraeume werden unwiderruflich geloescht.\n\n"
            "Wirklich fortfahren?",
            icon="warning",
        )
        if not bestaetigt:
            return
        try:
            neuer_zustand = self._bei_reset_angefordert()
        except Exception:
            logger.exception("Datenbank-Reset fehlgeschlagen.")
            messagebox.showerror(
                "Reset fehlgeschlagen",
                "Die Datenbank konnte nicht zurueckgesetzt werden. Bitte"
                " das Programm neu starten und es erneut versuchen.",
            )
            return
        self._zustand = neuer_zustand
        self._ereignisliste.delete(0, "end")
        self._ereignisliste_letzter_bekannter = None
        self._status_label.config(text=self._zustand.status_satz())
        logger.info("Reset-Knopf: Datenbank erfolgreich zurueckgesetzt.")
