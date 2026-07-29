"""SQLite-Schicht: Messwerte, Ereignisse und markierte Nutzungszeitraeume.

Schema nach Docs/KONZEPT.md §7. Alle Zeitstempel sind ISO-8601-Strings in
UTC (``YYYY-MM-DDTHH:MM:SS+00:00``); die Umrechnung in Lokalzeit ist Sache
der Bericht-Schicht. Zugriff ausschliesslich ueber :class:`Speicher` als
Context-Manager; alle Queries sind parametrisiert.
"""

import json
import logging
import sqlite3
import threading
from dataclasses import dataclass
from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from types import TracebackType

__all__ = [
    "Ereignis",
    "EreignisTyp",
    "Messung",
    "Sitzung",
    "Speicher",
    "SpeicherFehler",
    "datenbank_zuruecksetzen",
    "ereignistyp_aus_str",
]

logger = logging.getLogger(__name__)

_INIT_LOCK = threading.Lock()

_SCHEMA = """
CREATE TABLE IF NOT EXISTS messung (
    id      INTEGER PRIMARY KEY,
    ts      TEXT NOT NULL,
    quelle  TEXT NOT NULL,
    metrik  TEXT NOT NULL,
    wert    REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_messung_ts ON messung (ts);
CREATE TABLE IF NOT EXISTS ereignis (
    id           INTEGER PRIMARY KEY,
    ts           TEXT NOT NULL,
    typ          TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);
CREATE INDEX IF NOT EXISTS idx_ereignis_ts ON ereignis (ts);
CREATE TABLE IF NOT EXISTS sitzung (
    id    INTEGER PRIMARY KEY,
    start TEXT NOT NULL,
    ende  TEXT
);
"""


class SpeicherFehler(Exception):
    """Fehler der SQLite-Schicht (Datei, Schema, ungueltige Daten)."""


class EreignisTyp(StrEnum):
    """Ereignistypen nach Docs/KONZEPT.md §7."""

    RECONNECT = "reconnect"
    RESYNC = "resync"
    FEHLERBURST = "fehlerburst"
    PING_VERLUST_WAN = "ping_verlust_wan"
    PING_VERLUST_LAN = "ping_verlust_lan"
    LATENZSPITZE = "latenzspitze"
    # Vom Nutzer manuell markierter bzw. automatisch vermuteter Vorfall
    # (ein beobachtetes Verbindungsproblem, das gegen die Leitungs-Ereignisse
    # korreliert wird -- Docs/KONZEPT.md §5.4/§5.5).
    STOERUNG_MANUELL = "stoerung_manuell"
    STOERUNG_VERMUTET = "stoerung_vermutet"
    # SNR-Marge faellt unter einen kritischen Schwellwert (Ticket #69) --
    # direkter physikalischer Beleg der Projekt-Kernhypothese (KONZEPT.md
    # §1: "grenzwertiger Stoerabstand").
    SNR_EINBRUCH = "snr_einbruch"
    # Neue Zeile im FritzBox-eigenen Ereignisprotokoll (Ticket #71) --
    # autoritative Zweitquelle, Rohtext in details["text"].
    LOG_ZEILE = "log_zeile"
    # Geraete-Uptime-Ruecksprung (Ticket #74) -- unterscheidet einen
    # tatsaechlichen FritzBox-Reboot von einem reinen WAN-Reconnect
    # (EreignisTyp.RECONNECT), die sonst nicht unterscheidbar waeren.
    GERAET_NEUSTART = "geraet_neustart"
    # Windows-Netzwerkereignis (Ticket #76) -- unabhaengige Zweitquelle,
    # Rohtext in details["text"].
    WINDOWS_NETZWERK_EVENT = "windows_netzwerk_event"
    # Ergebnis einer ereignisgetriggerten Tiefenanalyse (Ticket #79) --
    # noch generischer Platzhalter-Typ; die konkreten Analysemethoden
    # (Pathping etc.) folgen in eigenen Folge-Tickets (B.6/B.7) und
    # schreiben ihr Ergebnis unter demselben Typ.
    TIEFENANALYSE_ERGEBNIS = "tiefenanalyse_ergebnis"
    # WLAN-Kanalwechsel (Ticket #85) -- typischerweise DFS-Radarerkennung,
    # trennt Clients 10-90s und wird sonst faelschlich als Leitungsabriss
    # gedeutet. Details {"kanal_vorher": ..., "kanal_nachher": ...}.
    WLAN_KANALWECHSEL = "wlan_kanalwechsel"
    # Abweichung zwischen lokaler PC-Uhr und FritzBox-Zeit (via TR-064)
    # erkannt (Ticket #144) -- reiner Warnhinweis, keine automatische
    # Korrektur der angezeigten Zeit. Details {"abweichung_s": ...}.
    ZEITABWEICHUNG_ERKANNT = "zeitabweichung_erkannt"


# Historische Typ-Strings aus aelteren Aufzeichnungen -> aktueller Enum-Wert.
# Sichert, dass bereits gespeicherte Vorfaelle nach der Umbenennung weiterhin
# als gleichwertig eingelesen und ausgewertet werden (nur Lesen; geschrieben
# wird ausschliesslich der aktuelle Wert).
_TYP_ALIASE: dict[str, EreignisTyp] = {
    "delta_manuell": EreignisTyp.STOERUNG_MANUELL,
    "delta_verdacht": EreignisTyp.STOERUNG_VERMUTET,
}


def ereignistyp_aus_str(roh: str) -> EreignisTyp:
    """Wandelt einen gespeicherten Typ-String in einen ``EreignisTyp``.

    Erkennt sowohl die aktuellen Werte als auch die abwaertskompatiblen
    historischen Aliasse (``delta_*``).
    """
    if roh in _TYP_ALIASE:
        return _TYP_ALIASE[roh]
    return EreignisTyp(roh)


def _jetzt_utc() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds")


@dataclass(frozen=True, slots=True)
class Messung:
    """Ein einzelner Messwert (z. B. RTT, CRC-Zaehler, Sync-Rate)."""

    ts: str
    quelle: str
    metrik: str
    wert: float


@dataclass(frozen=True, slots=True)
class Ereignis:
    """Ein abgeleitetes Ereignis (Reconnect, Resync, ...)."""

    ts: str
    typ: EreignisTyp
    details: dict[str, str | int | float]


@dataclass(frozen=True, slots=True)
class Sitzung:
    """Ein markierter Nutzungszeitraum (Start/Ende; Ende ``None`` = laeuft noch).

    Entsteht durch den optionalen Anwendungs-Marker (Docs/KONZEPT.md §5.3):
    laeuft der konfigurierte Prozess, wird sein Laufzeit-Intervall hier
    festgehalten, um zugehoerige Zeitraeume im Bericht hervorheben zu koennen.
    Die Leitungsueberwachung selbst ist davon unabhaengig.
    """

    id: int
    start: str
    ende: str | None


class Speicher:
    """SQLite-Zugriff; als Context-Manager verwenden.

    Beispiel::

        with Speicher(pfad) as sp:
            sp.messung_schreiben("fritzbox", "uptime_s", 1234.0)
    """

    __slots__ = ("_pfad", "_verbindung")

    def __init__(self, pfad: Path) -> None:
        self._pfad = pfad
        self._verbindung: sqlite3.Connection | None = None

    def __enter__(self) -> "Speicher":
        try:
            self._pfad.parent.mkdir(parents=True, exist_ok=True)
            # Initialisierung prozessweit serialisieren: der Wechsel auf
            # journal_mode=WAL respektiert den Busy-Handler nicht zuverlaessig
            # und lieferte beim parallelen Thread-Start "database is locked"
            # (Reallauf-Absturz 2026-07-18, Ticket #21). timeout=30 deckt
            # zusaetzlich Sperren im laufenden Betrieb ab.
            with _INIT_LOCK:
                self._verbindung = sqlite3.connect(self._pfad, timeout=30.0)
                self._verbindung.execute("PRAGMA busy_timeout=30000")
                self._verbindung.execute("PRAGMA journal_mode=WAL")
                self._verbindung.execute("PRAGMA foreign_keys=ON")
                self._verbindung.executescript(_SCHEMA)
                self._verbindung.commit()
        except (OSError, sqlite3.Error) as fehler:
            raise SpeicherFehler(
                f"Datenbank {self._pfad} kann nicht geoeffnet werden: {fehler}"
            ) from fehler
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        tb: TracebackType | None,
    ) -> None:
        if self._verbindung is not None:
            self._verbindung.close()
            self._verbindung = None

    @property
    def _db(self) -> sqlite3.Connection:
        if self._verbindung is None:
            raise SpeicherFehler("Speicher ist nicht geoeffnet (with-Block fehlt).")
        return self._verbindung

    # -- Messungen ---------------------------------------------------------

    def messung_schreiben(
        self, quelle: str, metrik: str, wert: float, ts: str | None = None
    ) -> None:
        """Schreibt einen Messwert; ``ts`` default: jetzt (UTC)."""
        self._db.execute(
            "INSERT INTO messung (ts, quelle, metrik, wert) VALUES (?, ?, ?, ?)",
            (ts or _jetzt_utc(), quelle, metrik, float(wert)),
        )
        self._db.commit()

    def messungen_lesen(
        self, metrik: str, von_ts: str, bis_ts: str
    ) -> list[Messung]:
        """Liest Messwerte einer Metrik im Zeitfenster [von, bis]."""
        zeilen = self._db.execute(
            "SELECT ts, quelle, metrik, wert FROM messung"
            " WHERE metrik = ? AND ts BETWEEN ? AND ? ORDER BY ts",
            (metrik, von_ts, bis_ts),
        ).fetchall()
        return [Messung(*zeile) for zeile in zeilen]

    # -- Ereignisse --------------------------------------------------------

    def ereignis_schreiben(
        self,
        typ: EreignisTyp,
        details: dict[str, str | int | float] | None = None,
        ts: str | None = None,
    ) -> None:
        """Schreibt ein Ereignis mit optionalen Detail-Daten."""
        self._db.execute(
            "INSERT INTO ereignis (ts, typ, details_json) VALUES (?, ?, ?)",
            (ts or _jetzt_utc(), typ.value, json.dumps(details or {})),
        )
        self._db.commit()
        logger.info("Ereignis %s gespeichert", typ.value)

    def ereignisse_lesen(self, von_ts: str, bis_ts: str) -> list[Ereignis]:
        """Liest alle Ereignisse im Zeitfenster [von, bis]."""
        zeilen = self._db.execute(
            "SELECT ts, typ, details_json FROM ereignis"
            " WHERE ts BETWEEN ? AND ? ORDER BY ts",
            (von_ts, bis_ts),
        ).fetchall()
        ergebnis: list[Ereignis] = []
        for ts, typ_rou, details_json in zeilen:
            try:
                typ = ereignistyp_aus_str(typ_rou)
                details = json.loads(details_json)
            except (ValueError, json.JSONDecodeError) as fehler:
                raise SpeicherFehler(
                    f"Korrupter Ereignis-Datensatz (ts={ts}): {fehler}"
                ) from fehler
            ergebnis.append(Ereignis(ts=ts, typ=typ, details=details))
        return ergebnis

    # -- Sitzungen ---------------------------------------------------------

    def sitzung_starten(self, ts: str | None = None) -> int:
        """Beginnt einen markierten Nutzungszeitraum, liefert dessen id."""
        cursor = self._db.execute(
            "INSERT INTO sitzung (start) VALUES (?)", (ts or _jetzt_utc(),)
        )
        self._db.commit()
        return int(cursor.lastrowid or 0)

    def sitzung_beenden(self, sitzung_id: int, ts: str | None = None) -> None:
        """Setzt das Ende einer Sitzung; unbekannte id ist ein Fehler."""
        cursor = self._db.execute(
            "UPDATE sitzung SET ende = ? WHERE id = ? AND ende IS NULL",
            (ts or _jetzt_utc(), sitzung_id),
        )
        self._db.commit()
        if cursor.rowcount != 1:
            raise SpeicherFehler(
                f"Sitzung {sitzung_id} existiert nicht oder ist bereits beendet."
            )

    def offene_sitzung(self) -> Sitzung | None:
        """Liefert die aktuell laufende Sitzung, falls vorhanden."""
        zeile = self._db.execute(
            "SELECT id, start, ende FROM sitzung WHERE ende IS NULL"
            " ORDER BY id DESC LIMIT 1"
        ).fetchone()
        return Sitzung(*zeile) if zeile else None

    def sitzungen_lesen(self) -> list[Sitzung]:
        """Liest alle Sitzungen (aelteste zuerst)."""
        zeilen = self._db.execute(
            "SELECT id, start, ende FROM sitzung ORDER BY id"
        ).fetchall()
        return [Sitzung(*zeile) for zeile in zeilen]


def datenbank_zuruecksetzen(pfad: Path) -> None:
    """Loescht die Datenbankdatei komplett samt WAL-Begleitdateien
    (Ticket #58, Reset-Knopf im Hauptfenster).

    Das Schema wird beim naechsten ``Speicher.__enter__()`` automatisch neu
    angelegt (``executescript(_SCHEMA)``) -- ein kompletter Reset statt
    selektivem ``DELETE FROM ...`` auf allen drei Tabellen ist einfacher und
    garantiert vollstaendig.

    **Aufrufer-Verantwortung:** Diese Funktion setzt voraus, dass keine
    ``Speicher``-Instanz gerade eine offene Verbindung zu ``pfad`` haelt
    (insbesondere: der ``Monitor`` mit seinen drei parallelen Poll-Threads
    muss vorher gestoppt sein) -- ein WAL-Modus-Datenbankdatei waehrend
    aktiver Schreib-Connections zu loeschen ist nicht sicher. Diese Funktion
    prueft das selbst nicht (kein zuverlaessiger Weg von hier aus), der
    Aufrufer (``gui.py``) ist dafuer verantwortlich.

    Fehlende Dateien sind kein Fehler (z. B. WAL/SHM existieren nur, wenn
    seit dem letzten sauberen Checkpoint geschrieben wurde).
    """
    kandidaten = (
        pfad,
        pfad.with_name(pfad.name + "-wal"),
        pfad.with_name(pfad.name + "-shm"),
    )
    for kandidat in kandidaten:
        kandidat.unlink(missing_ok=True)
    logger.info("Datenbank zurueckgesetzt: %s", pfad)
