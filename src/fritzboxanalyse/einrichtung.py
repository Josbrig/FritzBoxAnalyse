"""Einrichtungsassistent: Zustandslogik (Docs/KONZEPT.md §6.1, Ticket #16).

Drei Schritte — Begrüßung, FritzBox verbinden, Fertig — als reine,
GUI-freie Zustandsmaschine (:class:`AssistentZustand`), damit sie ohne
tkinter testbar ist. Die Verbindungsprüfung nutzt dieselbe Kernfunktion
wie der Konsolen-Anmeldefluss (:func:`fritzboxanalyse.fritzbox.verbinden_mit_fallback`),
damit Live-Test-Logik nicht doppelt gepflegt wird.

Der eigentliche tkinter-Wizard (:class:`EinrichtungsFenster`) verdrahtet
diese Zustandsmaschine nur mit drei Seiten; er enthält selbst keine
Entscheidungslogik.
"""

import logging
import sys
import tkinter as tk
from dataclasses import dataclass, field
from enum import StrEnum, auto
from pathlib import Path

from fritzboxanalyse.autostart import anwenden
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
    verbinden_mit_fallback,
)
from fritzboxanalyse.konfig import (
    KonfigFehler,
    Konfiguration,
    benutzer_speichern,
    passwort_speichern,
)

__all__ = [
    "AssistentSeite",
    "AssistentZustand",
    "EinrichtungsFenster",
    "VerbindungsErgebnis",
    "standard_screenshots_dir",
]

logger = logging.getLogger(__name__)


def standard_screenshots_dir() -> Path:
    """Verzeichnis der Fehlschlag-Hilfe-Screenshots.

    Funktioniert im Quellcode wie im Nuitka-Onefile-Binary (python-Regelwerk
    §18.5, dasselbe ``sys.executable``-Muster wie
    :func:`fritzboxanalyse.autostart._programmkommando`, real gegen einen
    Nuitka-Testbuild verifiziert 2026-07-20 im Rahmen von Ticket #32): Im
    ``--onefile``-Binary wird die .exe zur Laufzeit in ein temporaeres
    Verzeichnis entpackt, und sowohl ``sys.executable`` als auch
    ``__file__`` zeigen dann auf dieses Extraktionsverzeichnis (nicht auf
    den urspruenglichen Installationsort der .exe) -- ueber
    ``--include-data-dir`` eingebettete Dateien landen ebenfalls dort. Die
    Screenshots werden im Build (``build/nuitka_build.ps1``) daher als
    Unterverzeichnis ``screenshots`` neben den Modul-Code eingebettet.

    ``globals()`` statt ``dir()`` fuer den ``__compiled__``-Check: ``dir()``
    ohne Argument liefert innerhalb einer Funktion den lokalen, nicht den
    Modul-Namensraum, und faende das von Nuitka gesetzte Modulattribut nie
    (real verifiziert, siehe dieselbe Korrektur in ``autostart.py``).
    """
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        return Path(sys.executable).resolve().parent / "screenshots"
    return Path(__file__).resolve().parent.parent.parent / "Docs" / "screenshots"


class AssistentSeite(StrEnum):
    """Die drei Schritte aus KONZEPT.md §6.1."""

    BEGRUESSUNG = auto()
    VERBINDUNG = auto()
    FERTIG = auto()


@dataclass(frozen=True, slots=True)
class VerbindungsErgebnis:
    """Ergebnis eines Live-Tests — Erfolg oder eine von drei Fehlerarten."""

    erfolgreich: bool
    fehlertext: str | None = None
    zeigt_bebilderte_hilfe: bool = False


@dataclass(slots=True)
class AssistentZustand:
    """Reine Seiten- und Validierungslogik des Assistenten.

    ``konfiguration`` liefert Adresse/Fallback; das Ergebnis eines
    erfolgreichen Tests wird zwischengespeichert, damit die Fertig-Seite
    ohne erneuten Netzzugriff auf ``speichern()`` zugreifen kann.
    """

    konfiguration: Konfiguration
    seite: AssistentSeite = field(default=AssistentSeite.BEGRUESSUNG)
    autostart_gewuenscht: bool = True
    _geprueft_benutzer: str | None = field(default=None, init=False)
    _geprueft_passwort: str | None = field(default=None, init=False)
    _zugriff: FritzboxZugriff | None = field(default=None, init=False)

    def weiter_von_begruessung(self) -> None:
        """Wechselt von der Begruessungsseite zur Verbindungs-Eingabeseite."""
        self.seite = AssistentSeite.VERBINDUNG

    def verbindung_testen(self, benutzer: str, passwort: str) -> VerbindungsErgebnis:
        """Live-Test gegen die FritzBox; merkt sich bei Erfolg nichts Neues
        an Zugangsdaten, bis :meth:`speichern` explizit aufgerufen wird."""
        if not passwort:
            return VerbindungsErgebnis(False, "Bitte ein Passwort eingeben.")
        try:
            zugriff = verbinden_mit_fallback(
                self.konfiguration.fritzbox_adresse,
                self.konfiguration.fritzbox_fallback_adresse,
                benutzer,
                passwort,
            )
        except FritzboxZugangVerweigert:
            return VerbindungsErgebnis(
                False,
                "Benutzername oder Passwort wurden abgelehnt.",
                zeigt_bebilderte_hilfe=True,
            )
        except FritzboxRechteFehlt:
            return VerbindungsErgebnis(
                False,
                "Dieser Benutzer darf die FritzBox-Einstellungen nicht"
                " lesen. Bitte das Recht 'FRITZ!Box Einstellungen' pruefen.",
                zeigt_bebilderte_hilfe=True,
            )
        except FritzboxNichtErreichbar:
            return VerbindungsErgebnis(
                False,
                "Die FritzBox wurde nicht gefunden. Ist der Anwendungs-"
                "zugriff in der FritzBox erlaubt?",
                zeigt_bebilderte_hilfe=True,
            )
        self._geprueft_benutzer = benutzer
        self._geprueft_passwort = passwort
        self._zugriff = zugriff
        return VerbindungsErgebnis(True)

    def weiter_von_verbindung(self) -> None:
        """Nur zulaessig, wenn zuvor ein erfolgreicher Test lief."""
        if self._zugriff is None:
            raise KonfigFehler(
                "Kein erfolgreicher Verbindungstest - Assistent kann nicht"
                " fortfahren."
            )
        self.speichern()
        self.seite = AssistentSeite.FERTIG

    def speichern(self) -> None:
        """Schreibt die zuletzt erfolgreich getesteten Zugangsdaten."""
        if self._geprueft_benutzer is None or self._geprueft_passwort is None:
            raise KonfigFehler("Nichts zu speichern - kein Test durchgefuehrt.")
        passwort_speichern(self._geprueft_benutzer, self._geprueft_passwort)
        benutzer_speichern(
            self.konfiguration.datenverzeichnis, self._geprueft_benutzer
        )
        logger.info("Zugangsdaten aus dem Assistenten gespeichert.")

    def abschliessen(self) -> None:
        """Wendet die Autostart-Entscheidung von der Fertig-Seite an.

        Getrennt von :meth:`speichern` (Zugangsdaten), weil die
        Autostart-Checkbox erst auf der Fertig-Seite gesetzt wird, also
        nach dem automatischen ``speichern()``-Aufruf beim Seitenwechsel.
        """
        anwenden(self.autostart_gewuenscht)

    @property
    def hat_dsl(self) -> bool | None:
        """DSL-Modus des zuletzt getesteten Zugriffs, sonst ``None``."""
        return None if self._zugriff is None else self._zugriff.hat_dsl


class EinrichtungsFenster:
    """Duenner tkinter-Wizard um :class:`AssistentZustand`.

    Bewusst ungetestet (GUI-Loop) — die Entscheidungslogik liegt
    vollstaendig in :class:`AssistentZustand` und ist dort getestet.
    """

    def __init__(
        self, konfiguration: Konfiguration, screenshots_dir: Path
    ) -> None:
        self._zustand = AssistentZustand(konfiguration)
        self._screenshots_dir = screenshots_dir
        self._fenster = tk.Tk()
        self._fenster.title("LeitungsWaechter einrichten")
        self._inhalt = tk.Frame(self._fenster, padx=20, pady=16)
        self._inhalt.pack()
        self._seite_zeichnen()

    def ausfuehren(self) -> None:
        """Startet die tkinter-Ereignisschleife (blockiert bis Fensterschluss)."""
        self._fenster.mainloop()

    def _seite_zeichnen(self) -> None:
        for kind in self._inhalt.winfo_children():
            kind.destroy()
        match self._zustand.seite:
            case AssistentSeite.BEGRUESSUNG:
                self._begruessung_zeichnen()
            case AssistentSeite.VERBINDUNG:
                self._verbindung_zeichnen()
            case AssistentSeite.FERTIG:
                self._fertig_zeichnen()

    def _begruessung_zeichnen(self) -> None:
        tk.Label(
            self._inhalt,
            wraplength=360,
            justify="left",
            text=(
                "LeitungsWaechter beobachtet deine Internetverbindung"
                " durchgehend und findet heraus, woran Verbindungsprobleme"
                " liegen und wo sie entstehen."
            ),
        ).pack(pady=(0, 16))
        tk.Button(self._inhalt, text="Los geht's", command=self._weiter).pack()

    def _weiter(self) -> None:
        self._zustand.weiter_von_begruessung()
        self._seite_zeichnen()

    def _verbindung_zeichnen(self) -> None:
        tk.Label(self._inhalt, text="Verbindung zu deiner FritzBox").pack()
        benutzer_feld = tk.Entry(self._inhalt)
        tk.Label(self._inhalt, text="Benutzername (optional)").pack()
        benutzer_feld.pack()
        passwort_feld = tk.Entry(self._inhalt, show="*")
        tk.Label(self._inhalt, text="Passwort").pack()
        passwort_feld.pack()
        status_label = tk.Label(self._inhalt, wraplength=360, fg="#c62828")
        status_label.pack(pady=(8, 0))
        hilfe_rahmen = tk.Frame(self._inhalt)
        hilfe_rahmen.pack()

        def testen() -> None:
            ergebnis = self._zustand.verbindung_testen(
                benutzer_feld.get(), passwort_feld.get()
            )
            for kind in hilfe_rahmen.winfo_children():
                kind.destroy()
            if ergebnis.erfolgreich:
                status_label.config(text="Verbunden!", fg="#2e7d32")
                weiter_knopf.config(state="normal")
                return
            status_label.config(text=ergebnis.fehlertext or "", fg="#c62828")
            weiter_knopf.config(state="disabled")
            if ergebnis.zeigt_bebilderte_hilfe:
                self._bebilderte_hilfe_zeichnen(hilfe_rahmen)

        tk.Button(self._inhalt, text="Verbindung testen", command=testen).pack(
            pady=(8, 0)
        )
        weiter_knopf = tk.Button(
            self._inhalt, text="Weiter", state="disabled", command=self._weiter
        )
        weiter_knopf.pack(pady=(8, 0))

    def _bebilderte_hilfe_zeichnen(self, rahmen: tk.Frame) -> None:
        tk.Label(
            rahmen,
            wraplength=360,
            justify="left",
            text=(
                "Pruefe in der FritzBox-Oberflaeche: Heimnetz -> Netzwerk"
                " -> Netzwerkeinstellungen -> 'Zugriff fuer Apps"
                " erlauben', und System -> FRITZ!Box-Benutzer, ob dein"
                " Benutzer das Recht 'FRITZ!Box Einstellungen' hat."
            ),
        ).pack(pady=(4, 0))
        for datei in ("zugriff-fuer-apps.png", "benutzerrechte.png"):
            pfad = self._screenshots_dir / datei
            if not pfad.is_file():
                continue
            bild = tk.PhotoImage(file=str(pfad))
            label = tk.Label(rahmen, image=bild)
            label.image = bild  # type: ignore[attr-defined]  # Referenz halten
            label.pack(pady=(4, 0))

    def _fertig_zeichnen(self) -> None:
        tk.Label(
            self._inhalt,
            wraplength=360,
            justify="left",
            text=(
                "Fertig! Unten rechts findest du das Tray-Symbol. Wenn"
                " der Fehler kommt: aufs Symbol klicken, dann auf den"
                " grossen Knopf. Mehr musst du nie tun."
            ),
        ).pack(pady=(0, 12))
        autostart_var = tk.BooleanVar(value=self._zustand.autostart_gewuenscht)

        def autostart_geaendert() -> None:
            self._zustand.autostart_gewuenscht = autostart_var.get()

        tk.Checkbutton(
            self._inhalt,
            text="Mit Windows starten",
            variable=autostart_var,
            command=autostart_geaendert,
        ).pack()
        tk.Button(self._inhalt, text="Schliessen", command=self._abschliessen).pack(
            pady=(12, 0)
        )

    def _abschliessen(self) -> None:
        self._zustand.abschliessen()
        self._fenster.destroy()
