"""Tray-Zustandslogik und pystray-Anbindung (Docs/KONZEPT.md §6.2, §5.4).

Die Ampel-Logik (:class:`TrayZustand`) ist bewusst frei von GUI-
Abhaengigkeiten und dadurch ohne Mocks testbar. Die duenne pystray-Bindung
(:class:`TrayIcon`) verdrahtet sie nur mit Icon/Menue/Fenster.
"""

import logging
import time
import tkinter as tk
from collections.abc import Callable
from dataclasses import dataclass, field
from enum import StrEnum
from pathlib import Path
from typing import Final

import pystray
from PIL import Image, ImageDraw

from fritzboxanalyse.speicher import EreignisTyp, Speicher

__all__ = [
    "AUFFAELLIGKEIT_FENSTER_S",
    "NICHT_ERREICHBAR_SCHWELLE_S",
    "Ampel",
    "TrayIcon",
    "TrayZustand",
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
    """Duenne pystray/tkinter-Bindung um :class:`TrayZustand`.

    Bewusst ungetestet (GUI-Loop) — die dahinterliegende Logik ist es via
    :class:`TrayZustand`. Diese Klasse verdrahtet nur Icon, Menue und
    Statusfenster; kein eigenes Verhalten, das ueber Weiterreichen
    hinausgeht.
    """

    def __init__(self, zustand: TrayZustand, db_pfad: Path) -> None:
        self._zustand = zustand
        self._db_pfad = db_pfad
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
        """Aktualisiert Icon-Farbe/Titel; regelmaessig aus dem GUI-Loop aufrufen."""
        self._icon.icon = _icon_bild(self._zustand.ampel)
        self._icon.title = f"LeitungsWaechter — {self._zustand.status_satz()}"

    def ausfuehren(self) -> None:
        """Startet den blockierenden pystray-Loop (bis 'Beenden')."""
        self._icon.run()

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
            text="Bericht erstellen (folgt in Meilenstein 3)",
            state="disabled",
        ).pack(pady=(0, 12))
        fenster.mainloop()

    def _beenden(self) -> None:
        self._icon.stop()
