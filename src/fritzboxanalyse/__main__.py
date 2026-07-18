"""Konsoleneinstieg der Kern-Messung (Meilenstein 1, Docs/KONZEPT.md §8).

Der grafische Assistent (tkinter) kommt in Meilenstein 2; bis dahin dient
diese Konsole der Verifikation der Messlogik. Argument-Parsing ueber
``argparse`` (stdlib) - bewusst keine zusaetzliche CLI-Abhaengigkeit fuer
eine Uebergangsoberflaeche, die in M2 durch die GUI ersetzt wird.
"""

import argparse
import getpass
import logging
import sys

from fritzboxanalyse import __version__
from fritzboxanalyse.fritzbox import FritzboxNichtErreichbar, FritzboxZugriff
from fritzboxanalyse.konfig import (
    KonfigFehler,
    konfiguration_laden,
    passwort_lesen,
    passwort_speichern,
)
from fritzboxanalyse.monitor import Monitor

__all__ = ["main"]

logger = logging.getLogger(__name__)


def _argumente() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="fritzboxanalyse",
        description="LeitungsWaechter-Konsolenversion (Meilenstein 1)",
    )
    parser.add_argument(
        "--version", action="version", version=f"%(prog)s {__version__}"
    )
    parser.add_argument(
        "--passwort-einrichten",
        action="store_true",
        help="FritzBox-Passwort abfragen und im Credential Manager ablegen",
    )
    parser.add_argument(
        "--benutzer",
        default=None,
        help="FritzBox-Benutzername (Standard: Wert aus konfig.ini)",
    )
    return parser.parse_args()


def _passwort_einrichten(benutzer: str) -> int:
    passwort = getpass.getpass("FritzBox-Passwort (Eingabe unsichtbar): ")
    try:
        passwort_speichern(benutzer, passwort)
    except KonfigFehler as fehler:
        logger.error("%s", fehler)
        return 1
    logger.info("Passwort gespeichert. Monitor kann jetzt gestartet werden.")
    return 0


def main() -> int:
    """Einstiegspunkt; liefert den Prozess-Exit-Code."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )
    argumente = _argumente()
    try:
        konfiguration = konfiguration_laden()
    except KonfigFehler as fehler:
        logger.error("Konfiguration: %s", fehler)
        return 1
    benutzer = (
        argumente.benutzer
        if argumente.benutzer is not None
        else konfiguration.fritzbox_benutzer
    )
    if argumente.passwort_einrichten:
        return _passwort_einrichten(benutzer)
    try:
        passwort = passwort_lesen(benutzer)
    except KonfigFehler as fehler:
        logger.error("%s", fehler)
        return 1
    if not passwort:
        logger.error(
            "Kein FritzBox-Passwort hinterlegt. Bitte einmalig ausfuehren:"
            " python -m fritzboxanalyse --passwort-einrichten"
        )
        return 1
    zugriff = None
    for adresse in (
        konfiguration.fritzbox_adresse,
        konfiguration.fritzbox_fallback_adresse,
    ):
        try:
            zugriff = FritzboxZugriff.verbinden(adresse, benutzer or None, passwort)
            break
        except FritzboxNichtErreichbar as fehler:
            logger.warning("%s", fehler)
    if zugriff is None:
        logger.error("Keine FritzBox erreichbar - Abbruch.")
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
