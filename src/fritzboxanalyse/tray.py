"""Tray-Zustandslogik, Hauptfenster und pystray-Anbindung
(Docs/KONZEPT.md §6.2, §5.4, §6.3; Ticket #47).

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
-- derselbe Trennungsansatz wie bei :func:`delta_knopf_gedrueckt`.
"""

import logging
import time
import tkinter as tk
import webbrowser
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from enum import StrEnum
from pathlib import Path
from typing import Final

import pystray
from PIL import Image, ImageDraw

from fritzboxanalyse.bericht import erzeuge_bericht, schreibe_bericht
from fritzboxanalyse.korrelation import korrelieren
from fritzboxanalyse.speicher import EreignisTyp, Messung, Sitzung, Speicher

__all__ = [
    "AMPEL_AKTUALISIERUNG_MS",
    "AUFFAELLIGKEIT_FENSTER_S",
    "BERICHT_ZEITRAUM_TAGE",
    "MESSUNG_QUELLEN_METRIKEN",
    "Ampel",
    "HauptFenster",
    "TrayIcon",
    "TrayZustand",
    "bericht_erstellen",
    "delta_knopf_gedrueckt",
]

logger = logging.getLogger(__name__)

AUFFAELLIGKEIT_FENSTER_S = 300.0
"""Ein Ereignis faerbt die Ampel fuer diese Dauer gelb (5 Minuten)."""

NICHT_ERREICHBAR_SCHWELLE_S = 600.0
"""FritzBox laenger als diese Dauer unerreichbar -> grau (KONZEPT.md §6.2)."""


class Ampel(StrEnum):
    """Tray-Icon-Farbe."""

    GRUEN = "gruen"
    GELB = "gelb"
    GRAU = "grau"


@dataclass(slots=True)
class TrayZustand:
    """Reine Zustandslogik fuer das Tray-Icon; ohne GUI-Abhaengigkeit testbar.

    ``jetzt`` ist injizierbar (Standard: :func:`time.monotonic`), damit
    Tests ohne echtes Warten auskommen.
    """

    jetzt: Callable[[], float] = field(default=time.monotonic)
    _letzte_auffaelligkeit: float | None = field(default=None, init=False)
    _letzter_erfolgreicher_poll: float | None = field(default=None, init=False)

    def poll_erfolgreich(self) -> None:
        """Meldet einen erfolgreichen FritzBox-Poll (Erreichbarkeit)."""
        self._letzter_erfolgreicher_poll = self.jetzt()

    def ereignis_gemeldet(self, typ: EreignisTyp) -> None:
        """Meldet ein waehrend des Betriebs erkanntes Ereignis."""
        del typ  # aktuell wird jedes Ereignis gleich behandelt (gelb)
        self._letzte_auffaelligkeit = self.jetzt()

    @property
    def ampel(self) -> Ampel:
        """Aktuelle Ampelfarbe nach den Regeln aus KONZEPT.md §6.2."""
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


def delta_knopf_gedrueckt(db_pfad: Path) -> None:
    """Schreibt ein manuelles Delta-Ereignis (KONZEPT.md §5.4)."""
    with Speicher(db_pfad) as speicher:
        speicher.ereignis_schreiben(EreignisTyp.DELTA_MANUELL)
    logger.info("Delta-Knopf gedrueckt: delta_manuell gespeichert")


BERICHT_ZEITRAUM_TAGE: Final[int] = 30
"""Auswertungszeitraum fuer den Bericht-Knopf (Ticket #31).

KONZEPT.md §6.3 laesst "gesamter Bestand oder letzte 30 Tage" offen.
Entscheidung: letzte 30 Tage. Begruendung: ein Spielabend-Auswertungs-
zeitraum ist naturgemaess kurzlebig (KONZEPT.md §1: "pro Abend"), waehrend
der gesamte Bestand nach Monaten Betrieb zehntausende Messwerte *und*
Dutzende Spielsitzungen umfassen wuerde -- das macht den SVG-Zeitstrahl
(KONZEPT.md §6.3) unlesbar gestaucht, obwohl bericht.py fuer einzelne
Messreihen bereits eine Statistik-Zusammenfassung ab 200 Zeilen vorsieht
(``_ROHDATEN_ZEILEN_MAX``). 30 Tage deckt mehrere Spielabende ab (genug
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


def _auswertungszeitraum(jetzt: datetime | None = None) -> tuple[str, str]:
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
) -> Path:
    """Erzeugt den Leitungsbericht aus dem Datenbestand und schreibt ihn.

    Reine Fachlogik ohne GUI-Abhaengigkeit (KONZEPT.md §6.3, Ticket #31):
    liest Ereignisse/Sitzungen/Messungen der letzten
    :data:`BERICHT_ZEITRAUM_TAGE` Tage, korreliert sie (``korrelieren``)
    und erzeugt/schreibt den HTML-Bericht (``erzeuge_bericht``/
    ``schreibe_bericht``). Liefert den vollen Pfad der geschriebenen Datei.

    Oeffentliche IP wird bewusst **nicht** gesetzt: sie kaeme nur aus einem
    frischen TR-064-Live-Abruf (siehe ``fritzbox.py``), den dieser
    Datenbestand-basierte Knopf nicht besitzt -- das ist aus dem
    Ticket-#31-Scope ("Datenabruf, Berichtserzeugung, Pfadbestimmung")
    bewusst ausgeklammert, da eine Live-FritzBox-Verbindung eine eigene
    Fehlerbehandlung braeuchte und im Ticket nicht gefordert ist.
    """
    von_ts, bis_ts = _auswertungszeitraum(jetzt)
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
    sitzungen = [s for s in alle_sitzungen if _sitzung_im_zeitraum(s, von_ts, bis_ts)]
    verdikt = korrelieren(ereignisse)
    delta_typen = {EreignisTyp.DELTA_MANUELL, EreignisTyp.DELTA_VERDACHT}
    leitungs_ereignisse = [e for e in ereignisse if e.typ not in delta_typen]
    inhalt = erzeuge_bericht(
        verdikt,
        sitzungen,
        messungen,
        leitungs_ereignisse=leitungs_ereignisse,
    )
    # schreibe_bericht() legt das Zielverzeichnis nicht selbst an (siehe
    # bericht.py) -- unter %USERPROFILE%\Desktop ist das im Normalfall
    # irrelevant (existiert immer), aber fuer Robustheit (z. B. bei per
    # Registry/OneDrive umgeleitetem oder fehlendem Desktop-Ordner) hier
    # sicherstellen, statt den Bericht-Knopf daran scheitern zu lassen.
    ziel_verzeichnis.mkdir(parents=True, exist_ok=True)
    pfad = schreibe_bericht(inhalt, ziel_verzeichnis)
    logger.info("Bericht-Knopf: Bericht erstellt (%s)", pfad)
    return pfad


def _bericht_knopf_gedrueckt(
    db_pfad: Path,
    ziel_verzeichnis: Callable[[], Path] = Path.home,
    oeffnen: Callable[[str], bool] = webbrowser.open,
) -> None:
    """GUI-Anbindung des Bericht-Knopfs: erzeugt den Bericht und oeffnet ihn.

    ``ziel_verzeichnis`` liefert das Zielverzeichnis (Standard: Desktop
    unter ``Path.home() / "Desktop"``, KONZEPT.md §6.3); ``oeffnen`` ist
    ``webbrowser.open`` (injizierbar fuer Tests). Fehler werden geloggt,
    nicht propagiert -- ein Bericht-Fehler darf das Statusfenster nicht
    zum Absturz bringen (gleiches Prinzip wie bei den Monitor-Hooks).
    """
    try:
        desktop = ziel_verzeichnis() / "Desktop"
        pfad = bericht_erstellen(db_pfad, desktop)
        if not oeffnen(pfad.as_uri()):
            logger.warning("Bericht erstellt (%s), aber kein Browser geoeffnet.", pfad)
    except Exception:
        logger.exception("Bericht-Erstellung fehlgeschlagen")


_AMPEL_FARBEN: Final[dict[Ampel, tuple[int, int, int]]] = {
    Ampel.GRUEN: (46, 160, 67),
    Ampel.GELB: (219, 171, 9),
    Ampel.GRAU: (128, 128, 128),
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
        self._icon = pystray.Icon(
            "fritzboxanalyse",
            icon=_icon_bild(zustand.ampel),
            title="LeitungsWaechter",
            menu=pystray.Menu(
                pystray.MenuItem("Status", self._statusfenster_oeffnen, default=True),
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

    def _statusfenster_oeffnen(self) -> None:
        fenster = tk.Tk()
        fenster.title("LeitungsWaechter — Status")
        tk.Label(
            fenster, text=self._zustand.status_satz(), wraplength=320, padx=16, pady=12
        ).pack()
        tk.Button(
            fenster,
            text="Delta-Fehler jetzt!",
            command=lambda: delta_knopf_gedrueckt(self._db_pfad),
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
        fenster.mainloop()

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


class HauptFenster:
    """Dauerhaftes tkinter-Hauptfenster -- primaere Bedienoberflaeche seit
    Ticket #47 (KONZEPT.md §6.2, Akzeptanzkriterien (a)+(b)).

    Ersetzt :meth:`TrayIcon._statusfenster_oeffnen` als Ort von Ampel-
    Status, Delta-Knopf und Bericht-Knopf -- nicht nur kurzzeitig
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
    """

    def __init__(
        self,
        zustand: TrayZustand,
        db_pfad: Path,
        bei_beenden: Callable[[], None] | None = None,
    ) -> None:
        """``bei_beenden`` wird beim Schliessen aufgerufen (z. B. Monitor/
        Tray-Icon stoppen), bevor das Fenster tatsaechlich zerstoert wird."""
        self._zustand = zustand
        self._db_pfad = db_pfad
        self._bei_beenden = bei_beenden
        self._fenster = tk.Tk()
        self._fenster.title("LeitungsWaechter")
        self._fenster.protocol("WM_DELETE_WINDOW", self._beenden)
        rahmen = tk.Frame(self._fenster, padx=20, pady=16)
        rahmen.pack()
        self._status_label = tk.Label(
            rahmen, text=self._zustand.status_satz(), wraplength=320, padx=0, pady=12
        )
        self._status_label.pack()
        tk.Button(
            rahmen,
            text="Delta-Fehler jetzt!",
            command=lambda: delta_knopf_gedrueckt(self._db_pfad),
            bg="#c62828",
            fg="white",
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        tk.Button(
            rahmen,
            text="Bericht erstellen",
            command=lambda: _bericht_knopf_gedrueckt(self._db_pfad),
            padx=12,
            pady=8,
        ).pack(pady=(0, 12))
        tk.Button(
            rahmen, text="Beenden", command=self._beenden, padx=12, pady=4
        ).pack()
        self._aktualisieren_periodisch()

    def ausfuehren(self) -> None:
        """Startet den blockierenden tkinter-Loop (bis 'Beenden'/Fenster-X)."""
        self._fenster.mainloop()

    def _aktualisieren_periodisch(self) -> None:
        """Aktualisiert den Ampel-Satz und plant den naechsten Aufruf erneut.

        Schliesst die in Ticket #47 (Punkt 5) benannte Luecke: bisher
        wurde ``TrayZustand``/Ampel nirgends periodisch neu gezeichnet.
        ``tkinter.after()`` ist der uebliche, non-blocking Mechanismus
        dafuer (laeuft im selben Thread wie ``mainloop()``, keine
        Thread-Synchronisation noetig).
        """
        self._status_label.config(text=self._zustand.status_satz())
        self._fenster.after(AMPEL_AKTUALISIERUNG_MS, self._aktualisieren_periodisch)

    def _beenden(self) -> None:
        if self._bei_beenden is not None:
            try:
                self._bei_beenden()
            except Exception:
                logger.exception("Aufraeumen beim Beenden fehlgeschlagen (ignoriert).")
        self._fenster.destroy()
