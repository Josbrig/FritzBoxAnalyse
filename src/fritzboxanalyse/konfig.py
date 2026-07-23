"""Konfiguration: INI in %LOCALAPPDATA%\\FritzboxAnalyse + keyring-Anbindung.

Das FritzBox-Passwort liegt ausschliesslich im Windows Credential Manager
(Dienst ``fritzboxanalyse``), niemals in der INI, in Logs oder in der
Datenbank (Docs/KONZEPT.md §4).
"""

import configparser
import logging
import os
from dataclasses import dataclass
from pathlib import Path

import keyring
import keyring.errors

__all__ = [
    "KEYRING_DIENST",
    "Konfiguration",
    "KonfigFehler",
    "benutzer_speichern",
    "konfiguration_laden",
    "passwort_lesen",
    "passwort_loeschen",
    "passwort_speichern",
    "zugangsdaten_bekannt",
]

logger = logging.getLogger(__name__)

KEYRING_DIENST = "fritzboxanalyse"

_STANDARD_ADRESSE = "fritz.box"
_FALLBACK_ADRESSE = "192.168.178.1"
_STANDARD_ANWENDUNGSPROZESS = ""
"""Leer = kein Anwendungs-Marker (Docs/KONZEPT.md §5.3) aktiv; die
Leitungsueberwachung laeuft davon unabhaengig durchgehend. Der Nutzer kann
optional einen Prozessnamen eintragen, um Nutzungszeitraeume im Bericht
hervorzuheben."""
_STANDARD_PING_ZIELE = ("1.1.1.1", "9.9.9.9")


class KonfigFehler(Exception):
    """Konfigurationsdatei oder Credential-Store nicht nutzbar."""


@dataclass(frozen=True, slots=True)
class Konfiguration:
    """Vollstaendige Laufzeitkonfiguration der Konsolenversion."""

    fritzbox_adresse: str
    fritzbox_fallback_adresse: str
    fritzbox_benutzer: str
    anwendungs_prozessname: str
    ping_ziele_wan: tuple[str, ...]
    datenverzeichnis: Path
    diagnose_zielhost: str = ""
    diagnose_zielport: int | None = None

    @property
    def db_pfad(self) -> Path:
        """Pfad der SQLite-Datenbank."""
        return self.datenverzeichnis / "daten.sqlite"


def _standard_datenverzeichnis() -> Path:
    basis = os.environ.get("LOCALAPPDATA")
    if not basis:
        raise KonfigFehler(
            "Umgebungsvariable LOCALAPPDATA fehlt - kein Windows-Profil?"
        )
    return Path(basis) / "FritzboxAnalyse"


def konfiguration_laden(datenverzeichnis: Path | None = None) -> Konfiguration:
    """Laedt die INI (legt sie mit Standardwerten an, falls sie fehlt)."""
    verzeichnis = datenverzeichnis or _standard_datenverzeichnis()
    ini_pfad = verzeichnis / "konfig.ini"
    parser = configparser.ConfigParser()
    if ini_pfad.is_file():
        try:
            parser.read(ini_pfad, encoding="utf-8")
        except configparser.Error as fehler:
            raise KonfigFehler(f"INI {ini_pfad} ist defekt: {fehler}") from fehler
    if "fritzbox" not in parser:
        parser["fritzbox"] = {}
    # "anwendung" ist die aktuelle Sektion fuer den optionalen Anwendungs-
    # Marker (§5.3); "spiel" ist der Name aus aelteren Installationen und
    # wird zum Lesen weiterhin akzeptiert (Abwaertskompatibilitaet).
    anwendungs_sektion = "anwendung" if "anwendung" in parser else "spiel"
    if anwendungs_sektion not in parser:
        parser[anwendungs_sektion] = {}
    if "diagnose" not in parser:
        parser["diagnose"] = {}
    fritz = parser["fritzbox"]
    anwendung = parser[anwendungs_sektion]
    diagnose = parser["diagnose"]
    zielport_roh = diagnose.get("zielport", "")
    zielport = int(zielport_roh) if zielport_roh.strip().isdigit() else None
    konfiguration = Konfiguration(
        fritzbox_adresse=fritz.get("adresse", _STANDARD_ADRESSE),
        fritzbox_fallback_adresse=fritz.get(
            "fallback_adresse", _FALLBACK_ADRESSE
        ),
        fritzbox_benutzer=fritz.get("benutzer", ""),
        anwendungs_prozessname=anwendung.get(
            "prozessname", _STANDARD_ANWENDUNGSPROZESS
        ),
        ping_ziele_wan=_STANDARD_PING_ZIELE,
        datenverzeichnis=verzeichnis,
        diagnose_zielhost=diagnose.get("zielhost", ""),
        diagnose_zielport=zielport,
    )
    if not ini_pfad.is_file():
        _ini_schreiben(ini_pfad, konfiguration)
    return konfiguration


def _ini_schreiben(ini_pfad: Path, konfiguration: Konfiguration) -> None:
    parser = configparser.ConfigParser()
    parser["fritzbox"] = {
        "adresse": konfiguration.fritzbox_adresse,
        "fallback_adresse": konfiguration.fritzbox_fallback_adresse,
        "benutzer": konfiguration.fritzbox_benutzer,
    }
    parser["anwendung"] = {"prozessname": konfiguration.anwendungs_prozessname}
    parser["diagnose"] = {
        "zielhost": konfiguration.diagnose_zielhost,
        "zielport": (
            "" if konfiguration.diagnose_zielport is None
            else str(konfiguration.diagnose_zielport)
        ),
    }
    try:
        ini_pfad.parent.mkdir(parents=True, exist_ok=True)
        with ini_pfad.open("w", encoding="utf-8") as datei:
            parser.write(datei)
    except OSError as fehler:
        raise KonfigFehler(
            f"INI {ini_pfad} kann nicht geschrieben werden: {fehler}"
        ) from fehler
    logger.info("Standard-Konfiguration angelegt: %s", ini_pfad)


def benutzer_speichern(datenverzeichnis: Path, benutzer: str) -> None:
    """Schreibt den FritzBox-Benutzernamen in die INI (Passwort nie!)."""
    ini_pfad = datenverzeichnis / "konfig.ini"
    parser = configparser.ConfigParser()
    if ini_pfad.is_file():
        try:
            parser.read(ini_pfad, encoding="utf-8")
        except configparser.Error as fehler:
            raise KonfigFehler(f"INI {ini_pfad} ist defekt: {fehler}") from fehler
    if "fritzbox" not in parser:
        parser["fritzbox"] = {}
    parser["fritzbox"]["benutzer"] = benutzer
    try:
        ini_pfad.parent.mkdir(parents=True, exist_ok=True)
        with ini_pfad.open("w", encoding="utf-8") as datei:
            parser.write(datei)
    except OSError as fehler:
        raise KonfigFehler(
            f"INI {ini_pfad} kann nicht geschrieben werden: {fehler}"
        ) from fehler


def passwort_lesen(benutzer: str) -> str | None:
    """Liest das FritzBox-Passwort aus dem Windows Credential Manager."""
    try:
        return keyring.get_password(KEYRING_DIENST, benutzer or "standard")
    except keyring.errors.KeyringError as fehler:
        raise KonfigFehler(
            f"Credential Manager nicht verfuegbar: {type(fehler).__name__}"
        ) from fehler


def zugangsdaten_bekannt(konfiguration: Konfiguration) -> bool:
    """Ob fuer den konfigurierten Benutzer bereits ein Passwort hinterlegt ist.

    Gemeinsame Kernpruefung fuer Konsolen-Anmeldefluss (``__main__.py``)
    und GUI-Einstiegspunkt (``gui.py``, Ticket #44) -- entscheidet dort
    ueber "direkt einloggen" vs. "Zugangsdaten-Dialog/Assistent zeigen",
    ohne die Pruefung ``passwort_lesen(...) is not None`` an zwei Stellen
    zu pflegen (Lessons-Learned "Kernfunktions-Wiederverwendung statt
    Duplikation", Docs/KONZEPT_Projektorganisation_Redmine_GitLab_KI-Agent.md
    Abschnitt 0a). Prueft nur auf Vorhandensein, nicht auf Gueltigkeit --
    ein abgelehntes Passwort wird weiterhin erst beim tatsaechlichen
    Verbindungsversuch erkannt.
    """
    return passwort_lesen(konfiguration.fritzbox_benutzer) is not None


def passwort_speichern(benutzer: str, passwort: str) -> None:
    """Legt das FritzBox-Passwort im Windows Credential Manager ab."""
    if not passwort:
        raise KonfigFehler("Leeres Passwort wird nicht gespeichert.")
    try:
        keyring.set_password(KEYRING_DIENST, benutzer or "standard", passwort)
    except keyring.errors.KeyringError as fehler:
        raise KonfigFehler(
            f"Credential Manager nicht beschreibbar: {type(fehler).__name__}"
        ) from fehler
    logger.info("Passwort im Credential Manager abgelegt (Dienst %s)", KEYRING_DIENST)


def passwort_loeschen(benutzer: str) -> None:
    """Entfernt ein gespeichertes Passwort; fehlender Eintrag ist kein Fehler."""
    try:
        keyring.delete_password(KEYRING_DIENST, benutzer or "standard")
    except keyring.errors.PasswordDeleteError:
        logger.debug("Kein Keyring-Eintrag fuer diesen Benutzer vorhanden.")
    except keyring.errors.KeyringError as fehler:
        raise KonfigFehler(
            f"Credential Manager nicht nutzbar: {type(fehler).__name__}"
        ) from fehler
