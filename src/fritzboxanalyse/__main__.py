"""Konsoleneinstieg der Kern-Messung (Meilenstein 1, Docs/KONZEPT.md §8).

Anmeldefluss (Vorgabe Jörg 2026-07-18): Sind Zugangsdaten bekannt, loggt
sich das Programm einfach ein; sind sie unbekannt, fragt es interaktiv
danach, prueft sie live gegen die FritzBox und merkt sie sich erst dann —
das Passwort verschluesselt im Windows Credential Manager, den Benutzer in
der INI. ``--zugangsdaten-aendern`` erzwingt den Dialog und ersetzt die
gespeicherten Daten.

Der grafische Assistent (tkinter, Meilenstein 2) uebernimmt dieselbe Logik
spaeter mit Oberflaeche; Argument-Parsing hier ueber ``argparse`` (stdlib,
bewusst keine CLI-Zusatzabhaengigkeit fuer die Uebergangsoberflaeche).
"""

import argparse
import getpass
import logging
import sys
from collections.abc import Callable

from fritzboxanalyse import __version__
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import (
    KonfigFehler,
    Konfiguration,
    benutzer_speichern,
    konfiguration_laden,
    passwort_lesen,
    passwort_loeschen,
    passwort_speichern,
)
from fritzboxanalyse.monitor import Monitor

__all__ = ["main", "zugangsdaten_dialog"]

logger = logging.getLogger(__name__)

MAX_ANMELDEVERSUCHE = 3

Verbinder = Callable[[str, str | None, str], FritzboxZugriff]


def _argumente() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="fritzboxanalyse",
        description="LeitungsWaechter-Konsolenversion (Meilenstein 1)",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--zugangsdaten-aendern",
        action="store_true",
        help="Benutzer und Passwort neu abfragen und gespeicherte ersetzen",
    )
    return parser.parse_args()


def _standard_verbinder(
    adresse: str, benutzer: str | None, passwort: str
) -> FritzboxZugriff:
    return FritzboxZugriff.verbinden(adresse, benutzer, passwort)


def _verbinden_mit_fallback(
    konfiguration: Konfiguration,
    benutzer: str,
    passwort: str,
    verbinder: Verbinder,
) -> FritzboxZugriff:
    """Versucht Hauptadresse, dann Fallback. Zugangsdaten-Fehler sofort
    durchreichen (Adresswechsel behebt sie nicht)."""
    letzter_netzfehler: FritzboxNichtErreichbar | None = None
    for adresse in (
        konfiguration.fritzbox_adresse,
        konfiguration.fritzbox_fallback_adresse,
    ):
        try:
            return verbinder(adresse, benutzer or None, passwort)
        except (FritzboxZugangVerweigert, FritzboxRechteFehlt):
            raise
        except FritzboxNichtErreichbar as fehler:
            logger.warning("%s", fehler)
            letzter_netzfehler = fehler
    raise letzter_netzfehler or FritzboxNichtErreichbar("Keine Adresse erreichbar")


def zugangsdaten_dialog(
    konfiguration: Konfiguration,
    vorheriger_benutzer: str,
    verbinder: Verbinder = _standard_verbinder,
    eingabe: Callable[[str], str] = input,
    passwort_eingabe: Callable[[str], str] = getpass.getpass,
) -> tuple[str, str, FritzboxZugriff] | None:
    """Fragt Zugangsdaten ab und prueft sie live, bevor sie gespeichert werden.

    Liefert (benutzer, passwort, verbundenen Zugriff) oder ``None`` nach
    :data:`MAX_ANMELDEVERSUCHE` abgelehnten/unberechtigten Versuchen. Bei
    Netzproblemen (Box nicht erreichbar) wird nicht erneut gefragt — das
    ist kein Zugangsdaten-Problem.
    """
    for versuch in range(1, MAX_ANMELDEVERSUCHE + 1):
        try:
            benutzer = eingabe(
                f"FritzBox-Benutzername [{vorheriger_benutzer or 'leer lassen'}]: "
            ).strip()
            if not benutzer:
                benutzer = vorheriger_benutzer
            passwort = passwort_eingabe("FritzBox-Passwort (Eingabe unsichtbar): ")
        except (EOFError, KeyboardInterrupt):
            logger.error("Eingabe abgebrochen - keine Zugangsdaten erfasst.")
            return None
        if not passwort:
            logger.error("Leeres Passwort - bitte erneut.")
            continue
        try:
            zugriff = _verbinden_mit_fallback(
                konfiguration, benutzer, passwort, verbinder
            )
        except (FritzboxZugangVerweigert, FritzboxRechteFehlt) as fehler:
            logger.error(
                "%s (Versuch %d/%d)", fehler, versuch, MAX_ANMELDEVERSUCHE
            )
            continue
        return benutzer, passwort, zugriff
    return None


def _zugangsdaten_speichern(
    konfiguration: Konfiguration, alter_benutzer: str, benutzer: str, passwort: str
) -> None:
    if alter_benutzer and alter_benutzer != benutzer:
        passwort_loeschen(alter_benutzer)
    passwort_speichern(benutzer, passwort)
    benutzer_speichern(konfiguration.datenverzeichnis, benutzer)
    logger.info("Zugangsdaten gespeichert (Passwort nur im Credential Manager).")


def _anmelden(
    konfiguration: Konfiguration, aendern: bool
) -> FritzboxZugriff | None:
    """Setzt den Anmeldefluss um: bekannt -> einloggen, sonst Dialog."""
    benutzer = konfiguration.fritzbox_benutzer
    passwort = None if aendern else passwort_lesen(benutzer)
    if passwort:
        try:
            return _verbinden_mit_fallback(
                konfiguration, benutzer, passwort, _standard_verbinder
            )
        except FritzboxZugangVerweigert:
            logger.warning(
                "Gespeicherte Zugangsdaten wurden abgelehnt (Passwort auf der"
                " FritzBox geaendert?). Bitte neu eingeben."
            )
        except FritzboxRechteFehlt as fehler:
            logger.warning("%s Bitte anderen Benutzer eingeben.", fehler)
        except FritzboxNichtErreichbar:
            logger.error("Keine FritzBox erreichbar - Abbruch.")
            return None
    ergebnis = zugangsdaten_dialog(konfiguration, benutzer)
    if ergebnis is None:
        logger.error("Anmeldung ohne gueltige Zugangsdaten beendet.")
        return None
    neuer_benutzer, neues_passwort, zugriff = ergebnis
    _zugangsdaten_speichern(konfiguration, benutzer, neuer_benutzer, neues_passwort)
    return zugriff


def main() -> int:
    """Einstiegspunkt; liefert den Prozess-Exit-Code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    argumente = _argumente()
    try:
        konfiguration = konfiguration_laden()
        zugriff = _anmelden(konfiguration, argumente.zugangsdaten_aendern)
    except (KonfigFehler, FritzboxNichtErreichbar) as fehler:
        logger.error("%s", fehler)
        return 1
    if zugriff is None:
        return 2
    logger.info(
        "Verbunden. DSL-Modus: %s. Datenbank: %s",
        "ja" if zugriff.hat_dsl else "nein (reduzierter Modus)",
        konfiguration.db_pfad,
    )
    monitor = Monitor(konfiguration, zugriff)
    monitor.starten()
    monitor.laufen_bis_abbruch()
    return 0


if __name__ == "__main__":
    sys.exit(main())
