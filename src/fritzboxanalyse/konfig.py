"""Konfiguration: INI in %LOCALAPPDATA%\\FritzboxAnalyse + keyring-Anbindung.

Das FritzBox-Passwort liegt ausschliesslich im Windows Credential Manager
(Dienst ``fritzboxanalyse``), niemals in der INI, in Logs oder in der
Datenbank (Docs/KONZEPT.md §4).
"""

import configparser
import logging
import os
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

import keyring
import keyring.errors

__all__ = [
    "KEYRING_DIENST",
    "AnwendungsMarkerModus",
    "Konfiguration",
    "KonfigFehler",
    "anwendungs_marker_speichern",
    "benutzer_speichern",
    "konfiguration_laden",
    "passwort_lesen",
    "passwort_loeschen",
    "passwort_speichern",
    "pfad_zu_prozessname",
    "zugangsdaten_bekannt",
]

logger = logging.getLogger(__name__)

KEYRING_DIENST = "fritzboxanalyse"

_STANDARD_ADRESSE = "fritz.box"
_FALLBACK_ADRESSE = "192.168.178.1"
_STANDARD_ANWENDUNGSPROZESS = ""
"""Leer = kein manuell konfiguriertes Programm (Docs/KONZEPT.md §5.3); die
Leitungsueberwachung laeuft davon unabhaengig durchgehend. Nur im Modus
MANUELL relevant -- siehe :class:`AnwendungsMarkerModus`."""
_STANDARD_PING_ZIELE = ("1.1.1.1", "9.9.9.9")


class AnwendungsMarkerModus(StrEnum):
    """Die drei Betriebsarten des Anwendungs-Markers (Ticket #109/EPIC #108).

    AUS: kein Marker, Standardzustand (bisheriges alleiniges Verhalten).
    MANUELL: der Nutzer hat ein Programm fest hinterlegt
    (``Konfiguration.anwendungs_prozessname``), Auswahl per Pfad-Dialog/
    Drag&Drop/Zwischenablage (Folge-Tickets #110-#112).
    AUTOMATISCH: das Programm mit der hoechsten Netzwerklast im
    Vordergrundfenster wird selbsttaetig erkannt (Folge-Tickets #114-#116)
    -- an dieser Stelle nur als Modus vorbereitet, die eigentliche
    Erkennungslogik folgt in den genannten Tickets.
    """

    AUS = "aus"
    MANUELL = "manuell"
    AUTOMATISCH = "automatisch"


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
    anwendungs_marker_modus: AnwendungsMarkerModus = AnwendungsMarkerModus.AUS

    @property
    def db_pfad(self) -> Path:
        """Pfad der SQLite-Datenbank."""
        return self.datenverzeichnis / "daten.sqlite"


def pfad_zu_prozessname(pfad: str) -> str:
    """Leitet den fuer die tasklist-basierte Erkennung noetigen
    Prozessnamen aus einem vollen Dateipfad ab (Ticket #110/EPIC #108).

    ``monitor.py::_anwendung_laeuft`` filtert ``tasklist`` ueber
    ``IMAGENAME eq <prozessname>`` -- das erwartet NUR den Dateinamen
    (z. B. ``Spiel.exe``), ein voller Pfad wuerde dort nie einen Treffer
    liefern. Diese Funktion ist die zentrale, von allen drei manuellen
    Auswahlwegen (Pfad-Dialog #110, Drag&Drop #111, Zwischenablage #112)
    gemeinsam genutzte Ableitung, damit die Umwandlung nur an einer Stelle
    gepflegt wird.

    Reine String-/Pfad-Operation ohne Dateisystemzugriff (``Path(...).name``
    prueft nicht, ob die Datei existiert) -- der Aufrufer entscheidet
    selbst, ob/wie er die Existenz vorab prueft.
    """
    return Path(pfad).name


def _standard_datenverzeichnis() -> Path:
    basis = os.environ.get("LOCALAPPDATA")
    if not basis:
        raise KonfigFehler(
            "Umgebungsvariable LOCALAPPDATA fehlt - kein Windows-Profil?"
        )
    return Path(basis) / "FritzboxAnalyse"


def _anwendungs_marker_modus_lesen(
    anwendung: configparser.SectionProxy, prozessname: str
) -> AnwendungsMarkerModus:
    """Liest den Marker-Modus, mit Migrationspfad fuer alte INI-Bestaende.

    Aeltere Installationen (vor Ticket #109) kennen kein ``modus``-Feld,
    nur ``prozessname``. Migration: leerer Prozessname -> AUS (bisheriges
    Default-Verhalten), nicht-leerer Prozessname -> MANUELL (der Marker war
    bereits aktiv, das Verhalten soll sich beim Umstieg nicht stillschweigend
    aendern). Ein unbekannter/defekter Wert im ``modus``-Feld faellt
    ebenfalls auf diese Migrationslogik zurueck statt hart zu scheitern.
    """
    roh = anwendung.get("modus", "").strip()
    if roh:
        try:
            return AnwendungsMarkerModus(roh)
        except ValueError:
            logger.warning(
                "Unbekannter Anwendungs-Marker-Modus %r in der INI -"
                " falle auf Migrationslogik zurueck.",
                roh,
            )
    return (
        AnwendungsMarkerModus.MANUELL
        if prozessname
        else AnwendungsMarkerModus.AUS
    )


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
    prozessname = anwendung.get("prozessname", _STANDARD_ANWENDUNGSPROZESS)
    modus = _anwendungs_marker_modus_lesen(anwendung, prozessname)
    konfiguration = Konfiguration(
        fritzbox_adresse=fritz.get("adresse", _STANDARD_ADRESSE),
        fritzbox_fallback_adresse=fritz.get(
            "fallback_adresse", _FALLBACK_ADRESSE
        ),
        fritzbox_benutzer=fritz.get("benutzer", ""),
        anwendungs_prozessname=prozessname,
        ping_ziele_wan=_STANDARD_PING_ZIELE,
        datenverzeichnis=verzeichnis,
        diagnose_zielhost=diagnose.get("zielhost", ""),
        diagnose_zielport=zielport,
        anwendungs_marker_modus=modus,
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
    parser["anwendung"] = {
        "prozessname": konfiguration.anwendungs_prozessname,
        "modus": konfiguration.anwendungs_marker_modus.value,
    }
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


def anwendungs_marker_speichern(
    datenverzeichnis: Path,
    modus: AnwendungsMarkerModus,
    prozessname: str = "",
) -> None:
    """Schreibt Modus und Prozessname des Anwendungs-Markers in die INI
    (Ticket #110/EPIC #108), analog zu :func:`benutzer_speichern`.

    ``prozessname`` bleibt bei den Modi AUS/AUTOMATISCH ungenutzt (Default
    leer) -- der Aufrufer entscheidet, ob ein vorhandener manueller Wert
    beim Umschalten auf einen anderen Modus erhalten bleiben soll (dann
    den bisherigen Wert explizit mitgeben) oder geloescht wird.
    """
    ini_pfad = datenverzeichnis / "konfig.ini"
    parser = configparser.ConfigParser()
    if ini_pfad.is_file():
        try:
            parser.read(ini_pfad, encoding="utf-8")
        except configparser.Error as fehler:
            raise KonfigFehler(f"INI {ini_pfad} ist defekt: {fehler}") from fehler
    if "anwendung" not in parser:
        parser["anwendung"] = {}
    parser["anwendung"]["prozessname"] = prozessname
    parser["anwendung"]["modus"] = modus.value
    try:
        ini_pfad.parent.mkdir(parents=True, exist_ok=True)
        with ini_pfad.open("w", encoding="utf-8") as datei:
            parser.write(datei)
    except OSError as fehler:
        raise KonfigFehler(
            f"INI {ini_pfad} kann nicht geschrieben werden: {fehler}"
        ) from fehler
    logger.info("Anwendungs-Marker gespeichert: Modus=%s", modus.value)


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
