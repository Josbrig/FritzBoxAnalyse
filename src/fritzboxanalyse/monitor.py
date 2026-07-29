"""Poll-Schleifen der Konsolenversion (Docs/KONZEPT.md §5, Meilenstein 1).

Zwei durchgehende Threads (FritzBox-Poll 10 s, Ping-Monitor 2 s, drei Ziele)
plus ein optionaler dritter Thread fuer den Anwendungs-Marker (30 s, nur
aktiv, wenn der Modus ungleich AUS ist -- Ticket #109,
:class:`~fritzboxanalyse.konfig.AnwendungsMarkerModus`). Jeder Thread
haelt seine eigene SQLite-Verbindung (WAL-Modus erlaubt parallele
Schreiber); beendet wird ueber ein gemeinsames Stop-Event.

Ping laeuft ueber ``ping.exe`` (keine Adminrechte noetig, §5.2). Das
Parsing ist lokalisierungsfest: eine gueltige Echo-Antwort wird am
``TTL=``-Feld erkannt (identisch in deutscher und englischer Ausgabe),
die RTT ueber ``=``/``<`` vor ``ms``.
"""

import ctypes
import ctypes.wintypes
import functools
import json
import logging
import os
import re
import socket
import subprocess  # noqa: S404 - ping.exe/tasklist mit festen Argumentlisten
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

from fritzboxanalyse.ereignisse import (
    FritzboxEreignisPruefer,
    PingEreignisPruefer,
    ist_stoerungsverdacht,
)
from fritzboxanalyse.fritzbox import (
    FritzboxMesswerte,
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import AnwendungsMarkerModus, Konfiguration
from fritzboxanalyse.speicher import EreignisTyp, Speicher

__all__ = [
    "FRITZBOX_POLL_INTERVALL_S",
    "dekodiere_konsolenausgabe",
    "LOG_POLL_INTERVALL_S",
    "PING_INTERVALL_S",
    "ANWENDUNG_POLL_INTERVALL_S",
    "ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS",
    "ZEITABGLEICH_INTERVALL_S",
    "ZEITABWEICHUNG_SCHWELLWERT_S",
    "Monitor",
    "parse_ping_ausgabe",
    "parse_ping_ausgabe_v6",
    "prozess_hat_aktive_netzwerkverbindung",
    "prozess_laeuft_in_tasklist",
    "vordergrund_prozess_ermitteln",
    "vordergrund_prozess_pid_und_name",
]

logger = logging.getLogger(__name__)

FRITZBOX_POLL_INTERVALL_S = 10.0
PING_INTERVALL_S = 2.0
ANWENDUNG_POLL_INTERVALL_S = 30.0
ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS: Final[int] = 2
"""Anzahl aufeinanderfolgender AUTOMATISCH-Polls (Ticket #116), die ein
NEU erkanntes Programm (oder "kein Programm erkannt") bestaetigen muss,
bevor die Sitzung tatsaechlich wechselt/endet -- ein einzelner kurzer
Fokuswechsel (z. B. kurz auf die Taskleiste klicken) darf keine Sitzung
beenden/eroeffnen. Als Anzahl Polls statt Sekunden gefuehrt: bei
ANWENDUNG_POLL_INTERVALL_S=30s ergibt das eine Toleranz von bis zu 60s,
ohne eine zweite Zeitkonstante parallel pflegen zu muessen -- die
Toleranzdauer ergibt sich automatisch aus beiden Werten zusammen."""
LOG_POLL_INTERVALL_S = 60.0
"""Das FritzBox-Ereignisprotokoll aendert sich selten -- 60s reichen
(Ticket #71)."""
SYSTEM_POLL_INTERVALL_S = 30.0
"""Takt fuer alle PC-seitigen Windows-Diagnosemetriken (Ticket #72) --
langsamer als der 10s-FritzBox-Poll, da diese Werte sich seltener aendern
und der Aufruf externer Kommandos (PowerShell) teurer ist als ein
TR-064-Abruf."""
WINDOWS_EVENT_POLL_INTERVALL_S = 120.0
"""Windows-Netzwerkereignisse werden seltener abgefragt als die uebrigen
System-Metriken (Ticket #76) -- ``Get-WinEvent`` ist der teuerste Aufruf
im System-Poll-Kanal, ein Ereignis-Log aendert sich zudem nicht im
Sekundentakt."""
TIEFENANALYSE_RATE_LIMIT_S = 600.0
"""Hoechstens eine ereignisgetriggerte Tiefenanalyse alle 10 Minuten
(Ticket #79) -- verhindert Ueberlastung bei gehaeuften Stoerungsverdachts-
Faellen (eine Tiefenanalyse wie Pathping kann selbst Minuten dauern)."""
ZEITABGLEICH_INTERVALL_S = 3600.0
"""Periodischer Abgleich lokale PC-Uhr vs. FritzBox-Zeit (Ticket #144,
Konzeptentscheidung Joerg 2026-07-29: periodisch statt nur einmalig beim
Programmstart, damit auch eine WAEHREND des Betriebs aus dem Takt
geratende PC-Uhr erkannt wird). Stuendlich reicht: eine Uhrenabweichung
entsteht nicht innerhalb von Sekunden/Minuten."""
ZEITABWEICHUNG_SCHWELLWERT_S = 60.0
"""Ab dieser Abweichung (Ticket #144, Vorschlag aus dem Ticket-Text
uebernommen) gilt die PC-Uhr als auffaellig genug fuer einen Warnhinweis --
kleinere Abweichungen (z. B. durch TR-064-Aufrufdauer selbst) sind normales
Rauschen, kein Befund."""
_PING_TIMEOUT_MS = 1800

_WLAN_AKTIV_SCHWELLE = 20
"""Mindest-Delta an WLAN-Paketen (gesendet+empfangen) pro 10s-Poll, ab dem
ein vorheriger Durchlauf als "aktive Uebertragung" gilt (Ticket #82) --
bewusst konservativ (nicht 1 oder 2), damit vereinzelte Hintergrund-Pakete
(z. B. Broadcast/ARP) keinen falschen "Rueckgang" auf dem naechsten Poll
ausloesen koennen."""

_RTT_MUSTER = re.compile(r"[=<]\s*(\d+)\s*ms", re.IGNORECASE)


def _system32(programm: str) -> str:
    """Voller Pfad eines System32-Programms (S607: kein Partial-Path)."""
    wurzel = os.environ.get("SYSTEMROOT", r"C:\Windows")
    return str(Path(wurzel) / "System32" / programm)


def dekodiere_konsolenausgabe(roh: bytes | None) -> str:
    """Dekodiert Konsolenprogramm-Ausgabe OEM-tolerant.

    Windows-Konsolenprogramme (ping.exe, tasklist.exe) liefern die
    OEM-Codepage (z. B. cp850: ``ue`` = 0x81), nicht ANSI cp1252 —
    ``text=True`` stuerzte deshalb im Reallauf ab (Ticket #21). Die
    Auswertung braucht nur ASCII-Anteile (``TTL=``, Ziffern, ``ms``),
    daher ist ``errors="replace"`` verlustfrei fuer unseren Zweck.
    """
    if not roh:
        return ""
    try:
        return roh.decode("oem", errors="replace")
    except LookupError:  # Nicht-Windows (Tests/CI): oem-Codec fehlt
        return roh.decode("utf-8", errors="replace")


def parse_ping_ausgabe(ausgabe: str) -> float | None:
    """Extrahiert die RTT (ms) aus einer ``ping.exe``-Ausgabe.

    ``None`` bedeutet: keine gueltige Echo-Antwort. Wichtig: Windows-``ping``
    liefert auch bei "Zielhost nicht erreichbar" Exit-Code 0 - massgeblich
    ist deshalb ausschliesslich das ``TTL=``-Feld der Antwortzeile.
    """
    for zeile in ausgabe.splitlines():
        if "TTL=" in zeile.upper():
            treffer = _RTT_MUSTER.search(zeile)
            if treffer:
                return float(treffer.group(1))
    return None


def _ping_einmal(ziel: str) -> float | None:
    """Fuehrt einen einzelnen Ping aus; ``None`` = verloren/fehlgeschlagen."""
    try:
        ergebnis = subprocess.run(  # noqa: S603 - feste Argumentliste, shell=False
            [_system32("ping.exe"), "-n", "1", "-w", str(_PING_TIMEOUT_MS), ziel],
            capture_output=True,
            timeout=_PING_TIMEOUT_MS / 1000 + 3,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_ping_ausgabe(dekodiere_konsolenausgabe(ergebnis.stdout))


def parse_ping_ausgabe_v6(ausgabe: str) -> float | None:
    """Extrahiert die RTT (ms) aus einer IPv6-``ping.exe -6``-Ausgabe
    (Ticket #84) -- EIGENSTAENDIGE Funktion, ``parse_ping_ausgabe()`` ist
    NICHT wiederverwendbar: live auf einem Windows-Testrechner verifiziert,
    dass IPv6-Antwortzeilen unter Windows KEIN ``TTL=``-Feld enthalten (nur
    ``Antwort von <adresse>: Zeit=Xms`` bzw. ``Zeit<1ms`` bei sehr
    kurzer Laufzeit) -- das bisherige Gueltigkeitskriterium ``"TTL=" in
    zeile.upper()`` wuerde bei IPv6 IMMER ``None`` liefern, selbst bei
    einer erfolgreichen Antwort.

    Stattdessen: das Vorhandensein eines ``Zeit=``/``Zeit<``-RTT-Werts
    selbst ist das Gueltigkeitskriterium -- Fehlerzeilen ("Allgemeiner
    Fehler.", "Zielhost nicht erreichbar") enthalten nie ein solches
    Muster (ebenfalls live verifiziert), daher genuegt ein direkter
    Treffer von ``_RTT_MUSTER`` auf irgendeiner Zeile.
    """
    for zeile in ausgabe.splitlines():
        treffer = _RTT_MUSTER.search(zeile)
        if treffer:
            return float(treffer.group(1))
    return None


_PING_V6_REFERENZZIEL = "2606:4700:4700::1111"
"""Cloudflare IPv6-Referenzziel (Ticket #84), analog zum bestehenden
IPv4-Referenzziel ``1.1.1.1``."""


def _ping_einmal_v6(ziel_v6: str) -> float | None:
    """Fuehrt einen einzelnen IPv6-Ping aus (Ticket #84); ``None`` =
    verloren/fehlgeschlagen ODER kein IPv6 verfuegbar (beides nicht
    unterscheidbar allein aus dieser Funktion -- reicht fuer die reine
    Datenerhebung dieses Tickets).
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - feste Argumentliste, shell=False
            [
                _system32("ping.exe"),
                "-6",
                "-n",
                "1",
                "-w",
                str(_PING_TIMEOUT_MS),
                ziel_v6,
            ],
            capture_output=True,
            timeout=_PING_TIMEOUT_MS / 1000 + 3,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return parse_ping_ausgabe_v6(dekodiere_konsolenausgabe(ergebnis.stdout))


def prozess_laeuft_in_tasklist(csv_ausgabe: str, prozessname: str) -> bool:
    """Prueft eine ``tasklist /FO CSV``-Ausgabe auf einen Prozessnamen."""
    gesucht = prozessname.lower()
    return any(
        zeile.lstrip().startswith('"') and gesucht in zeile.lower()
        for zeile in csv_ausgabe.splitlines()
    )


def _anwendung_laeuft(prozessname: str) -> bool:
    try:
        ergebnis = subprocess.run(  # noqa: S603 - feste Argumentliste, shell=False
            [
                _system32("tasklist.exe"),
                "/FI",
                f"IMAGENAME eq {prozessname}",
                "/FO",
                "CSV",
                "/NH",
            ],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        logger.warning("tasklist nicht ausfuehrbar - Anwendungs-Marker blind")
        return False
    return prozess_laeuft_in_tasklist(
        dekodiere_konsolenausgabe(ergebnis.stdout), prozessname
    )


_PROCESS_QUERY_LIMITED_INFORMATION: Final[int] = 0x1000


def vordergrund_prozess_ermitteln(eigene_pid: int | None = None) -> str | None:
    """Ermittelt den Prozessnamen des aktuellen Vordergrundfensters
    (Ticket #115/EPIC #108) -- Grundlage fuer die automatische
    Anwendungs-Marker-Erkennung (zusammengefuehrt mit der Netzwerklast in
    Ticket #116).

    Technik (verifiziert real auf einem Windows-11-Testrechner): ``GetForeground
    Window`` liefert das Fensterhandle, ``GetWindowThreadProcessId`` die
    zugehoerige Prozess-ID, ``OpenProcess``/``QueryFullProcessImageNameW``
    den vollen Pfad -- alles ueber ``ctypes`` (Python-Standardbibliothek,
    keine neue Abhaengigkeit, gleiches Muster wie die Zwischenablage in
    Ticket #112).

    Liefert ``None`` bei jedem Fehlerfall (kein Vordergrundfenster, z. B.
    Desktop im Fokus; Zugriff verweigert; Prozess bereits beendet) --
    kein Absturz, der Aufrufer behandelt das wie "keine Erkennung
    moeglich", nicht wie ein hartes Fehlersignal.

    ``eigene_pid`` (Default: ``os.getpid()``) schliesst das EIGENE
    Programm von der Erkennung aus: FritzboxAnalyse ueberwacht sich nicht
    selbst als "Nutzungszeitraum", wenn zufaellig sein eigenes Fenster
    (z. B. das Statusfenster) im Vordergrund steht. PID-Vergleich statt
    Namensvergleich, da der Prozessname je nach Startform (python.exe in
    der Entwicklungsumgebung vs. FritzboxAnalyse.exe im Nuitka-Build)
    unterschiedlich ist, die eigene PID aber immer eindeutig feststeht.
    """
    ergebnis = vordergrund_prozess_pid_und_name(eigene_pid)
    return None if ergebnis is None else ergebnis[1]


def vordergrund_prozess_pid_und_name(
    eigene_pid: int | None = None,
) -> tuple[int, str] | None:
    """Wie :func:`vordergrund_prozess_ermitteln`, liefert zusaetzlich die
    Prozess-ID (Ticket #116: fuer die Zusammenfuehrung mit
    :func:`prozess_hat_aktive_netzwerkverbindung` noetig, das eine PID
    erwartet, nicht nur einen Namen). Eigene Funktion statt die Signatur
    von :func:`vordergrund_prozess_ermitteln` zu aendern -- deren API ist
    bereits Ticket #115 gemergt und von der Statusanzeige (#113)
    unabhaengig genutzt, eine Signaturaenderung dort waere ein
    unnoetig breiterer Eingriff."""
    eigene_pid = eigene_pid if eigene_pid is not None else os.getpid()
    user32 = ctypes.windll.user32
    kernel32 = ctypes.windll.kernel32

    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = ctypes.wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    if pid.value == 0 or pid.value == eigene_pid:
        return None
    handle = kernel32.OpenProcess(
        _PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value
    )
    if not handle:
        return None
    try:
        puffer = ctypes.create_unicode_buffer(260)
        groesse = ctypes.wintypes.DWORD(260)
        erfolg = kernel32.QueryFullProcessImageNameW(
            handle, 0, puffer, ctypes.byref(groesse)
        )
        if not erfolg:
            return None
        return (pid.value, Path(puffer.value).name)
    finally:
        kernel32.CloseHandle(handle)


def _neue_logzeilen(
    aktuelle: list[str], letzte_bekannte: str | None
) -> list[str]:
    """Ermittelt die seit ``letzte_bekannte`` neu hinzugekommenen Zeilen des
    FritzBox-Ereignisprotokolls (Ticket #71).

    Reine Funktion (GUI-/IO-frei testbar). ``aktuelle`` ist neueste-zuerst
    (wie ``DeviceInfo1/GetDeviceLog`` real liefert -- an einer 7590
    verifiziert). Vergleicht gegen die zuletzt bekannte Zeile SELBST, nicht
    gegen eine Laenge/Anzahl -- Marker-Vergleich analog zum etablierten
    Muster in ``tray.py::_neue_ereignisse_seit`` (dort behob das einen
    echten Bug, MR !37: ein reiner Laengenvergleich fror die Liste ein,
    sobald eine feste Obergrenze erreicht war). Das FritzBox-Log hat zwar
    keine bekannte Obergrenze, aber derselbe Fehlerklasse (alte Zeilen
    fallen irgendwann aus dem von der Box gefuehrten Log heraus) gilt auch
    hier -- ein Laengenvergleich waere ebenso fragil.
    """
    if not aktuelle:
        return []
    if letzte_bekannte is None:
        return aktuelle
    try:
        position = aktuelle.index(letzte_bekannte)
    except ValueError:
        # Zuletzt bekannte Zeile ist aus dem Log herausgefallen (mehr neue
        # Zeilen seit dem letzten Poll, als die Box vorhaelt) -- alles
        # als neu behandeln statt stillschweigend Zeilen zu verlieren.
        return aktuelle
    return aktuelle[:position]


def _nic_discards_lesen() -> tuple[float, float] | None:
    """Liest die Discard-Zaehler der ersten Netzwerkkarte per PowerShell
    (Ticket #72) -- schliesst den PC als Fehlerquelle aus/ein, unabhaengig
    von der FritzBox/Leitung. Format real auf dem Windows-Testrechner verifiziert:
    ``Get-NetAdapterStatistics | Select-Object -First 1
    ReceivedDiscardedPackets,OutboundDiscardedPackets | ConvertTo-Json``
    liefert ``{"ReceivedDiscardedPackets": 0, "OutboundDiscardedPackets": 0}``.

    ``None`` bei Fehler/Timeout/keinem Adapter -- gleiches defensives Muster
    wie :func:`_ping_einmal`.
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [
                _system32(r"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile",
                "-Command",
                "Get-NetAdapterStatistics | Select-Object -First 1"
                " ReceivedDiscardedPackets,OutboundDiscardedPackets"
                " | ConvertTo-Json",
            ],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout).strip()
    if not ausgabe:
        return None
    try:
        daten = json.loads(ausgabe)
    except json.JSONDecodeError:
        return None
    if not isinstance(daten, dict):
        return None
    empfangen = daten.get("ReceivedDiscardedPackets")
    gesendet = daten.get("OutboundDiscardedPackets")
    if empfangen is None or gesendet is None:
        return None
    try:
        return (float(empfangen), float(gesendet))
    except (TypeError, ValueError):
        return None


def prozess_hat_aktive_netzwerkverbindung(pid: int) -> bool | None:
    """Prueft, ob der Prozess ``pid`` gerade eine aufgebaute
    TCP-Verbindung haelt (Ticket #114/EPIC #108).

    MACHBARKEITSBEFUND (2026-07-26, siehe Ticket-Notiz fuer die
    vollstaendige Recherche): eine echte, netzwerkspezifische Bytes/s-Last
    pro Prozess ist ueber Windows-Bordmittel NICHT zuverlaessig
    ermittelbar --
    - ``Get-Counter``-Performance-Counter (Process-Objekt) sind nicht auf
      jedem System verfuegbar (Perflib kann eingeschraenkt/deaktiviert
      sein).
    - ``Win32_PerfFormattedData_PerfProc_Process`` (WMI) liefert nur
      GESAMT-I/O (Datei + Netzwerk + Pipes zusammen), nicht trennbar nach
      Netzwerkanteil -- ein disklastiger, aber netzwerkinaktiver Prozess
      wuerde faelschlich als "netzwerklastig" erkannt.

    Entscheidung (Ruecksprache Joerg, 2026-07-26): statt einer verfaelscht
    hohen Naeherung wird nur die reine VORHANDENSEIN-Frage beantwortet
    ("hat dieser Prozess ueberhaupt eine aktive Verbindung?") ueber
    ``Get-NetTCPConnection`` -- garantiert netzwerkspezifisch, aber ohne
    Rangfolge/Lastmass. Fuer die automatische Erkennung (Ticket #116)
    ausreichend, wenn kombiniert mit dem Vordergrundfenster-Kriterium
    (Ticket #115): das im Vordergrund stehende Programm MIT einer aktiven
    Netzwerkverbindung ist ein hinreichend belastbares Signal, auch ohne
    Rangfolge unter mehreren netzwerkaktiven Prozessen.

    Liefert ``None`` bei Fehler/Timeout (PowerShell nicht ausfuehrbar,
    unerwartete Ausgabe) -- der Aufrufer behandelt das wie "nicht
    feststellbar", nicht wie "keine Verbindung".
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [
                _system32(r"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile",
                "-Command",
                "(Get-NetTCPConnection -State Established"
                f" -OwningProcess {pid} -ErrorAction SilentlyContinue"
                " | Measure-Object).Count",
            ],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout).strip()
    if not ausgabe:
        return None
    try:
        return int(ausgabe) > 0
    except ValueError:
        return None


def _automatisch_erkanntes_programm(eigene_pid: int | None = None) -> str | None:
    """Kombiniert Vordergrundfenster (Ticket #115) und Netzwerkverbindungs-
    Vorhandensein (Ticket #114) zu EINEM Erkennungsergebnis (Ticket #116).

    Liefert den Prozessnamen, wenn das Vordergrundfenster-Programm
    UEBERHAUPT eine aktive TCP-Verbindung haelt, sonst ``None`` -- bewusst
    konservativ (kein automatischer Marker bei Unklarheit/Nichttreffer,
    Gebot "Fakten"). ``None`` auch wenn kein Vordergrundfenster ermittelbar
    ist oder die Netzwerkverbindungspruefung fehlschlaegt (``None`` von
    :func:`prozess_hat_aktive_netzwerkverbindung` -- "nicht feststellbar"
    wird hier wie "keine Verbindung" behandelt, da fuer einen AUTOMATISCH
    gesetzten Marker positive Evidenz noetig ist, nicht nur das Fehlen
    eines Gegenbeweises).
    """
    vordergrund = vordergrund_prozess_pid_und_name(eigene_pid)
    if vordergrund is None:
        return None
    pid, name = vordergrund
    if not prozess_hat_aktive_netzwerkverbindung(pid):
        return None
    return name


_WLAN_SIGNAL_MUSTER = re.compile(r"signal.*?:\s*(\d+)\s*%", re.IGNORECASE)
"""Lokalisierungsfest: das Feld heisst sowohl in deutscher als auch in
englischer Windows-Lokalisierung "Signal" (real recherchiert, das Wort wird
nicht uebersetzt) -- das Muster sucht bewusst nach der Kombination
":"-Zahl-"%" in einer "signal"-Zeile statt auf ein festes Spaltenformat zu
vertrauen (die Feldbreite/Einrueckung schwankt je nach Windows-Version)."""


def _wlan_signal_lesen() -> int | None:
    """Liest die WLAN-Signalstaerke des PCs in Prozent (Ticket #73) --
    trennt ein Funkproblem am Mess-PC von einem Leitungsproblem. ``None``
    ist der ERWARTETE Normalfall bei einer LAN-Verbindung (kein aktives
    WLAN-Interface, real auf dem Windows-Testrechner verifiziert: ``netsh wlan show
    interfaces`` meldet dann "Im System ist keine Drahtlosschnittstelle
    vorhanden.") -- dafuer wird bewusst NICHT geloggt, das waere Dauer-
    Log-Spam auf jedem LAN-verbundenen System.
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [_system32("netsh.exe"), "wlan", "show", "interfaces"],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout)
    treffer = _WLAN_SIGNAL_MUSTER.search(ausgabe)
    if treffer is None:
        return None
    return int(treffer.group(1))


_TCP_RETRANSMIT_MUSTER = re.compile(
    r"(?:neu.bertragene segmente|segments retransmitted)\D*(\d+)", re.IGNORECASE
)
"""Lokalisierungsfest fuer DE ("Neuuebertragene Segmente") und EN ("Segments
Retransmitted"). WICHTIG (real auf einem Windows-Testrechner verifiziert): die deutsche
Ausgabe enthaelt ZUSAETZLICH eine Zeile "Neuuebertragene Erstsynchronisier-
ungen" -- das Muster verlangt bewusst explizit das Wort "segmente"/
"segments" direkt danach, um diese zweite, andersartige Zeile NICHT
zu treffen. ``.`` statt literalem ``ü`` deckt beide moeglichen
Kodierungen (cp850 vs. utf-8) der Windows-Konsolenausgabe ab."""


def _tcp_retransmits_lesen() -> int | None:
    """Liest die kumulative Anzahl neu uebertragener TCP-Segmente
    (Ticket #75) -- Summenindikator fuer Paketverlust irgendwo auf dem
    Pfad (noch nicht lokalisiert, aber ein Fruehwarnsignal), ohne aktiv
    Last zu erzeugen. ``None`` bei Fehler/Timeout/unerwartetem Format.
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [_system32("netsh.exe"), "interface", "ipv4", "show", "tcpstats"],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout)
    treffer = _TCP_RETRANSMIT_MUSTER.search(ausgabe)
    if treffer is None:
        return None
    return int(treffer.group(1))


_PATHPING_STATISTIK_ZEILE_MUSTER = re.compile(
    r"^\s*(\d+)\s+(?:\d+\s*ms|-+)\s+(\d+)/\s*\d+\s*=\s*(\d+)%", re.MULTILINE
)
"""Erfasst die Statistikzeilen (Hop-Nummer, Zeit-ODER-'---', dann die
ERSTE Verlust-Angabe = "Quelle zum Abs." kumulativ bis zu diesem Knoten).
Rein numerisch/Interpunktion, daher lokalisierungsunabhaengig (DE
"Quelle zum Abs." / EN "Source to Here" haben identisches Zahlenformat,
real auf dem Windows-Testrechner fuer DE verifiziert). Erfasst bewusst NICHT Hop 0 (der
eigene PC, ohne Zeit-/Verlustangabe in gleicher Form) -- die Trefferzahl
entspricht damit direkt der Anzahl echter Netzwerk-Hops bis zum Ziel."""


def _pathping_analyse(ziel: str) -> dict[str, str | int | float]:
    """Fuehrt ``pathping -n -q 10 <ziel>`` aus und lokalisiert grob, AB
    WELCHEM Hop Verlust auftritt (Ticket #80) -- trennt Heimnetz von
    erstem Provider-Router von Backbone.

    Reduzierte Sondenzahl ``-q 10`` (statt Standard 100): eine volle
    ``pathping``-Messung kann mehrere Minuten dauern (100 Sonden je Hop),
    was fuer eine ereignisgetriggerte Tiefenanalyse zu lang waere --
    bewusster Kompromiss Genauigkeit/Dauer.

    Parst die Ausgabe NICHT vollstaendig, nur zwei grobe Werte:
    ``hops_gesamt`` (Anzahl der Statistikzeilen = Anzahl echter
    Netzwerk-Hops bis zum Ziel, der eigene PC/Hop 0 zaehlt nicht mit) und
    ``verlust_bis_ziel`` (zeigt der LETZTE/hoechste Hop -- das Ziel selbst
    -- in der "Quelle zum Abs."-Spalte eine Verlustrate > 0%?).

    **WICHTIG -- Interpretationsregel (Methodenkatalog):** Verlust an
    einem MITTLEREN Hop ist haeufig nur ICMP-Ratenbegrenzung dieses
    Routers, KEIN echtes Problem (real auf dem Windows-Testrechner beobachtet: Hop 2/3
    zeigten durchgaengig 100% Verlust, obwohl Hop 6/7 -- das eigentliche
    Ziel -- 0% Verlust zeigte). NUR ``verlust_bis_ziel`` (durchgaengiger
    Verlust bis zum Endziel) gilt als Befund -- ein Verlust an einem
    Zwischenhop allein darf von spaeterer Auswertung (Bericht-Integration)
    NICHT als Alarm gewertet werden.

    Gibt ``{"fehler": "..."}`` bei Timeout/Fehler/unerwartetem Format.
    """
    try:
        ergebnis = subprocess.run(  # noqa: S603 - fester Programmpfad, shell=False
            [_system32("pathping.exe"), "-n", "-q", "10", ziel],
            capture_output=True,
            timeout=120,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired) as fehler:
        return {"fehler": f"{type(fehler).__name__}: {fehler}"}
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout)
    statistik_treffer = _PATHPING_STATISTIK_ZEILE_MUSTER.findall(ausgabe)
    if not statistik_treffer:
        return {"fehler": "Keine Statistikzeilen in der pathping-Ausgabe erkannt"}
    letzter_hop = max(statistik_treffer, key=lambda t: int(t[0]))
    verlust_prozent = int(letzter_hop[2])
    return {
        "hops_gesamt": len(statistik_treffer),
        "verlust_bis_ziel": verlust_prozent > 0,
    }


def _tcp_port_erreichbar(
    host: str, port: int, timeout_s: float = 5.0
) -> bool | None:
    """Reiner TCP-Connect-Versuch gegen ``host:port`` (Ticket #81) --
    unterscheidet "Zielhost pingbar, aber Dienst dahinter tot" (server-
    seitiges Problem) von einem echten Netzwerkausfall. Bewusst ohne
    subprocess: ``socket.create_connection`` genuegt fuer einen reinen
    Connect-Test aus der Python-Standardbibliothek.

    ``True``/``False`` bei einem eindeutigen Ergebnis (Verbindung
    erfolgreich bzw. abgelehnt/Timeout), ``None`` bei unerwartetem Fehler
    (z. B. unaufloesbarer Hostname). Schliesst die Verbindung sofort
    wieder (``with``-Block).
    """
    try:
        with socket.create_connection((host, port), timeout=timeout_s):
            return True
    except TimeoutError:
        return False
    except OSError as fehler:
        # ConnectionRefusedError (Port zu, kein Dienst dahinter) ist eine
        # OSError-Unterklasse und zaehlt als eindeutiges False; alles
        # andere (z. B. unaufloesbarer Hostname, gaddrinfo-Fehler) ist ein
        # unerwarteter Fehler -- None statt einer irrefuehrenden
        # Falschaussage ueber die Port-Erreichbarkeit.
        if isinstance(fehler, ConnectionRefusedError):
            return False
        logger.warning(
            "TCP-Port-Erreichbarkeitspruefung %s:%s unerwartet fehlgeschlagen: %s",
            host,
            port,
            fehler,
        )
        return None


_STUN_SERVER_HOST: Final[str] = "stun.l.google.com"
_STUN_SERVER_PORT: Final[int] = 19302
"""Oeffentlicher STUN-Server fuer die NAT-Typ-Erkennung (Ticket #107).
Freigabe Joerg 2026-07-26 (Ticket #92): etablierter, kostenloser
oeffentlicher Server. EXTERNE DATENUEBERTRAGUNG -- siehe
:func:`_stun_bindung_abfragen` Docstring fuer den genauen Umfang."""

_STUN_MAGIC_COOKIE: Final[int] = 0x2112A442
"""RFC 5389 §6: fester Wert, identifiziert eine STUN-Nachricht."""

_STUN_BINDING_REQUEST: Final[bytes] = b"\x00\x01"
_STUN_BINDING_SUCCESS_RESPONSE: Final[bytes] = b"\x01\x01"
_STUN_ATTR_XOR_MAPPED_ADDRESS: Final[int] = 0x0020
_STUN_ATTR_MAPPED_ADDRESS: Final[int] = 0x0001


def _stun_bindung_abfragen(
    server_host: str = _STUN_SERVER_HOST,
    server_port: int = _STUN_SERVER_PORT,
    timeout_s: float = 5.0,
) -> dict[str, str | int | float]:
    """Fragt einen STUN-Server (RFC 5389 Binding Request/Response) nach der
    vom Server aus sichtbaren oeffentlichen IP:Port-Kombination des
    Absenders (Ticket #107) -- Beleg der zweiten Kern-Hypothese des
    Projekts (KONZEPT.md §1: Abriss auf NAT-Ebene statt Leitung).

    **EXTERNE DATENUEBERTRAGUNG (Freigabe Joerg 2026-07-26, Ticket #92):**
    Sendet EIN UDP-Paket (das STUN-Binding-Request-Protokollpaket, siehe
    RFC 5389, ca. 20 Byte) an ``server_host:server_port``. Uebertragen wird
    AUSSCHLIESSLICH dieses Protokollpaket -- keine Nutzdaten, keine
    FritzBox-Zugangsdaten, keine Messdaten des Tools. Die Antwort enthaelt
    nur die vom Server aus sichtbare oeffentliche IP:Port-Kombination des
    Absenders (identisch zu dem, was bei jeder normalen Internetverbindung
    ohnehin sichtbar wird). Wird NUR bei einem konkreten Verdachtsfall
    ausgeloest (ueber den Tiefenanalyse-Mechanismus, Ticket #79), nicht im
    Dauerbetrieb -- zusaetzlich rate-begrenzt durch
    :data:`TIEFENANALYSE_RATE_LIMIT_S`.

    Reines UDP, keine externe Bibliothek (RFC-5389-Binding-Request ist ein
    einzelnes, festes 20-Byte-Paket -- eine STUN-Bibliothek waere fuer
    diesen minimalen Anwendungsfall unverhaeltnismaessig).

    Gibt ``{"nat_oeffentliche_ip": "...", "nat_oeffentlicher_port": ...}``
    bei Erfolg, ``{"fehler": "..."}`` bei Timeout/Verbindungsfehler/
    unerwartetem Antwortformat. Liefert bewusst keinen fertigen
    "NAT-Typ"-Namen (Full Cone/Symmetric/...) -- das erfordert mehrere
    Anfragen von unterschiedlichen lokalen Ports/an unterschiedliche
    Server (RFC 5780) und ist ausdruecklich NICHT Scope dieses Tickets
    (Ticket-Text: "kann die zweite Kern-Hypothese... belegen", nicht
    "bestimmt exakt den NAT-Typ"); die ermittelte oeffentliche IP:Port
    dient dem versierten Leser des Berichts als Rohdatum zum Abgleich mit
    der vom eigenen Router gemeldeten Adresse.
    """
    transaktions_id = os.urandom(12)
    anfrage = (
        _STUN_BINDING_REQUEST
        + b"\x00\x00"  # Message Length: 0 (keine Attribute in der Anfrage)
        + _STUN_MAGIC_COOKIE.to_bytes(4, "big")
        + transaktions_id
    )
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp:
            udp.settimeout(timeout_s)
            udp.sendto(anfrage, (server_host, server_port))
            antwort, _ = udp.recvfrom(548)  # RFC 5389 §7.1: max. UDP-Groesse
    except (OSError, TimeoutError) as fehler:
        return {"fehler": f"{type(fehler).__name__}: {fehler}"}

    if len(antwort) < 20:
        return {"fehler": "STUN-Antwort kuerzer als der Nachrichten-Header"}
    if antwort[0:2] != _STUN_BINDING_SUCCESS_RESPONSE:
        return {"fehler": "Keine STUN-Binding-Success-Response erhalten"}
    if antwort[4:8] != _STUN_MAGIC_COOKIE.to_bytes(4, "big"):
        return {"fehler": "STUN-Antwort ohne gueltiges Magic Cookie"}
    if antwort[8:20] != transaktions_id:
        return {"fehler": "STUN-Antwort mit abweichender Transaktions-ID"}

    ergebnis = _stun_attribute_auswerten(antwort, transaktions_id)
    if ergebnis is None:
        return {"fehler": "Keine (XOR-)MAPPED-ADDRESS-Attribut in der Antwort"}
    ip, port = ergebnis
    return {"nat_oeffentliche_ip": ip, "nat_oeffentlicher_port": port}


def _stun_attribute_auswerten(
    antwort: bytes, transaktions_id: bytes
) -> tuple[str, int] | None:
    """Durchsucht die STUN-Attribute einer Binding-Success-Response nach
    ``XOR-MAPPED-ADDRESS`` (bevorzugt, RFC 5389) bzw. ``MAPPED-ADDRESS``
    (Fallback fuer aeltere/RFC-3489-Server) und dekodiert IP:Port.

    Nur IPv4 (Family ``0x01``) wird ausgewertet -- IPv6-STUN-Antworten
    (Family ``0x02``) liefern ``None``, kein Crash; die aktuelle
    Ping-Monitor-Diagnose (Ticket #84) behandelt IPv4/IPv6 ohnehin
    getrennt, ein gemischter Rueckgabetyp waere hier inkonsistent.
    """
    position = 20  # Header-Laenge
    xor_treffer: tuple[str, int] | None = None
    mapped_treffer: tuple[str, int] | None = None
    while position + 4 <= len(antwort):
        attr_typ = int.from_bytes(antwort[position : position + 2], "big")
        attr_laenge = int.from_bytes(antwort[position + 2 : position + 4], "big")
        wert_start = position + 4
        wert_ende = wert_start + attr_laenge
        if wert_ende > len(antwort):
            break
        wert = antwort[wert_start:wert_ende]
        if attr_typ == _STUN_ATTR_XOR_MAPPED_ADDRESS and len(wert) >= 8:
            xor_treffer = _xor_mapped_address_dekodieren(wert, transaktions_id)
        elif attr_typ == _STUN_ATTR_MAPPED_ADDRESS and len(wert) >= 8:
            mapped_treffer = _mapped_address_dekodieren(wert)
        # Attribute sind auf 4-Byte-Grenzen aufgefuellt (RFC 5389 §15).
        position = wert_ende + (-attr_laenge % 4)
    return xor_treffer or mapped_treffer


def _mapped_address_dekodieren(wert: bytes) -> tuple[str, int] | None:
    if wert[1] != 0x01:  # nur IPv4 (Family 0x01)
        return None
    port = int.from_bytes(wert[2:4], "big")
    ip = ".".join(str(b) for b in wert[4:8])
    return ip, port


def _xor_mapped_address_dekodieren(
    wert: bytes, transaktions_id: bytes
) -> tuple[str, int] | None:
    """RFC 5389 §15.2: Port und Adresse sind mit dem Magic Cookie (Port)
    bzw. Magic Cookie + Transaktions-ID (Adresse) XOR-verknuepft, um
    Middleboxen zu taeuschen, die faelschlich IP-Adressen im Payload
    umschreiben."""
    if wert[1] != 0x01:  # nur IPv4 (Family 0x01)
        return None
    cookie = _STUN_MAGIC_COOKIE.to_bytes(4, "big")
    port = int.from_bytes(wert[2:4], "big") ^ int.from_bytes(cookie[0:2], "big")
    xor_schluessel = cookie + transaktions_id
    ip_bytes = bytes(b ^ k for b, k in zip(wert[4:8], xor_schluessel[0:4], strict=True))
    ip = ".".join(str(b) for b in ip_bytes)
    return ip, port


def _pathping_und_port_analyse(
    pathping_ziel: str, diagnose_zielhost: str, diagnose_zielport: int | None
) -> dict[str, str | int | float]:
    """Kombinierte Tiefenanalyse bei ``PING_VERLUST_WAN`` (Ticket #81,
    erweitert um STUN in Ticket #107): fuehrt IMMER die Pathping-Hop-
    Lokalisierung (Ticket #80) und die STUN-Bindungsabfrage (Ticket #107)
    aus und ERGAENZT sie -- nur falls ``diagnose_zielhost``/
    ``diagnose_zielport`` konfiguriert sind -- um die TCP-Port-
    Erreichbarkeitspruefung des eigentlichen Zielservers. Ohne
    konfigurierten Zielhost wird dieser Zweig ersatzlos uebersprungen
    (kein Fehler) -- Host/Port sind optional, viele Installationen haben
    keinen einzelnen "Zielserver".

    Ergebnisfelder der Pathping-Analyse werden unveraendert durchgereicht;
    STUN-Ergebnisfelder werden mit dem Praefix ``stun_`` versehen, um
    Schluesselkollisionen mit den Pathping-Feldern auszuschliessen
    (beide Analysen liefern derzeit disjunkte Schluessel, das Praefix
    macht die Herkunft im Bericht trotzdem beim Lesen sofort erkennbar).
    Bei konfiguriertem Zielhost kommt zusaetzlich
    ``port_erreichbar: "true"/"false"/"unbekannt"`` hinzu (als String, da
    das Ergebnis-Dict auch ``None`` als moegliches Analyseergebnis
    abbilden muss, aber nur ``str | int | float`` erlaubt ist).
    """
    ergebnis = _pathping_analyse(pathping_ziel)
    stun_ergebnis = _stun_bindung_abfragen()
    for schluessel, wert in stun_ergebnis.items():
        ergebnis[f"stun_{schluessel}"] = wert
    if not diagnose_zielhost or diagnose_zielport is None:
        return ergebnis
    erreichbar = _tcp_port_erreichbar(diagnose_zielhost, diagnose_zielport)
    ergebnis["port_erreichbar"] = (
        "unbekannt" if erreichbar is None else str(erreichbar).lower()
    )
    return ergebnis


def _windows_netzwerk_events_lesen(
    seit_record_id: int,
) -> list[tuple[int, str]]:
    """Liest Windows-Netzwerkereignisse mit ``RecordId`` > ``seit_record_id``
    (Ticket #76) -- unabhaengige Zweitquelle: "hat Windows selbst einen
    Link-Verlust zur exakt gleichen Zeit gesehen?" (CLAUDE.md-Regel:
    angezeigten Zustand gegen echte Systemrealitaet verifizieren).

    Dedupliziert ueber ``RecordId`` statt ueber einen Zeitstempel (Ticket
    #95): ``Get-WinEvent -FilterHashtable @{StartTime=...}`` liefert bei
    ueberlappenden Fenstern denselben Log-Eintrag erneut, wenn er auf die
    Startsekunde des naechsten Polls faellt. ``RecordId`` ist im Windows-
    Ereignisprotokoll pro Log strikt monoton und eindeutig, ein Nachlade-
    Fenster anhand der zuletzt gesehenen ``RecordId`` ist daher exakt statt
    naeherungsweise. Ein zusaetzlicher Zeitfilter (letzte 24 h) begrenzt
    die Abfragekosten beim allerersten Poll (``seit_record_id == 0``), ohne
    fuer die Deduplizierung selbst massgeblich zu sein.

    Real auf dem Windows-Testrechner verifiziert: ``Get-WinEvent`` wirft bei KEINEM
    Treffer im Zeitraum eine terminierende Exception (auch mit try/catch
    IM PowerShell-Kommando bleibt der Prozess-Exit-Code non-zero) -- das
    ist der NORMALFALL (kein Netzwerkereignis in der Abfragespanne), kein
    Fehler. Deshalb wird hier bewusst NUR ``stdout`` ausgewertet, der
    Exit-Code wird ignoriert (``check=False``); ``stderr`` wird nicht
    geprueft, da PowerShell Fehlertexte darin auch bei harmlosen "keine
    Treffer"-Faellen schreiben kann.
    """
    vor_24h = (datetime.now(UTC) - timedelta(hours=24)).strftime(
        "%Y-%m-%dT%H:%M:%S"
    )
    kommando = (
        "try { Get-WinEvent -FilterHashtable @{LogName="
        "'Microsoft-Windows-NetworkProfile/Operational'; StartTime="
        f"'{vor_24h}'}} -ErrorAction Stop |"
        f" Where-Object {{ $_.RecordId -gt {seit_record_id} }} |"
        " Select-Object RecordId, Message | ConvertTo-Json -Compress }"
        " catch {}"
    )
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [
                _system32(r"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile",
                "-Command",
                kommando,
            ],
            capture_output=True,
            timeout=20,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return []
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout).strip()
    if not ausgabe:
        return []
    try:
        rohdaten = json.loads(ausgabe)
    except json.JSONDecodeError:
        logger.warning(
            "Windows-Ereignisprotokoll-Ausgabe nicht als JSON parsbar"
        )
        return []
    if isinstance(rohdaten, dict):
        rohdaten = [rohdaten]
    events: list[tuple[int, str]] = []
    for eintrag in rohdaten:
        if not isinstance(eintrag, dict):
            continue
        record_id = eintrag.get("RecordId")
        text = eintrag.get("Message")
        if not isinstance(record_id, int) or not isinstance(text, str):
            continue
        if not text.strip():
            continue
        events.append((record_id, text))
    return events


def _nic_energiesparen_aktiv() -> bool | None:
    """Liest (rein lesend, KEIN Eingriff), ob die Netzwerkkarte des Mess-PCs
    per NDIS Selective Suspend in einen Energiesparmodus gehen darf
    (Ticket #87) -- ein moeglicher Grund fuer einen "Abriss zu Beginn"
    (Karte war im Sparmodus, wacht verzoegert auf).

    ``"Enabled"`` -> ``True``, ``"Disabled"`` -> ``False``, alles andere
    (leere Ausgabe, Fehler, kein Adapter) -> ``None``. WICHTIG (real auf
    dem Windows-Testrechner verifiziert): ``AllowComputerToTurnOffDevice``
    liefert bei JEDEM getesteten Adapter (Bluetooth, virtuelle Adapter,
    aber auch dem tatsaechlich genutzten WLAN-Adapter) einen LEEREN/
    ``$null``-Wert -- weder "Enabled" noch "Disabled". Das ist auf einem
    Windows-Testrechner der reale, haeufigste Fall (kein Bug), keine
    Sonderbehandlung noetig: eine leere
    Zeile fuehrt bereits ueber den regulaeren Codepfad zu ``None``.
    """
    kommando = (
        "Get-NetAdapterPowerManagement | Select-Object -First 1"
        " -ExpandProperty AllowComputerToTurnOffDevice"
    )
    try:
        ergebnis = subprocess.run(  # noqa: S603 - festes Kommando, shell=False
            [
                _system32(r"WindowsPowerShell\v1.0\powershell.exe"),
                "-NoProfile",
                "-Command",
                kommando,
            ],
            capture_output=True,
            timeout=15,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    ausgabe = dekodiere_konsolenausgabe(ergebnis.stdout).strip()
    if ausgabe == "Enabled":
        return True
    if ausgabe == "Disabled":
        return False
    return None


_DNS_TESTHOSTNAME = "www.example.com"
"""Fest konfigurierter Testname fuer die DNS-Aufloesungszeit-Messung
(Ticket #77) -- bewusst KEINE Nutzereingabe, damit ``nslookup`` niemals mit
von aussen beeinflussbaren Argumenten aufgerufen wird."""

_DNS_REFERENZ_RESOLVER = "1.1.1.1"
"""Fester Referenz-Resolver (Ticket #77) -- unabhaengig vom Provider, um
"Provider-DNS lahmt" von "Namensaufloesung generell gestoert" zu trennen."""


def _dns_aufloesungszeit_ms(hostname: str, resolver_ip: str) -> float | None:
    """Misst die Laufzeit von ``nslookup <hostname> <resolver_ip>`` in
    Millisekunden (Ticket #77) -- die Zeitmessung erfolgt bewusst extern
    per ``time.monotonic()`` um den Prozessaufruf herum, NICHT durch Parsen
    der ``nslookup``-Textausgabe (die enthaelt keine Zeitangabe und ist
    zudem lokalisierungsabhaengig -- fragiler als eine reine Laufzeitmessung).
    ``None`` bei Timeout/Fehler.
    """
    start = time.monotonic()
    try:
        subprocess.run(  # noqa: S603 - fester Programmpfad, shell=False
            [_system32("nslookup.exe"), hostname, resolver_ip],
            capture_output=True,
            timeout=10,
            check=False,
            creationflags=subprocess.CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    return (time.monotonic() - start) * 1000.0


def _tiefenanalyse_platzhalter() -> dict[str, str | int | float]:
    """Platzhalter-Analysefunktion fuer das Tiefenanalyse-Grundgeruest
    (Ticket #79) -- die ECHTEN Analysemethoden (Pathping etc.) sind eigene
    Folge-Tickets (B.6/B.7), die :meth:`Monitor._tiefenanalyse_ausloesen`
    nur mit ihrer eigenen Analysefunktion aufrufen.
    """
    return {"status": "ausgeloest"}


@dataclass(slots=True)
class _SitzungsZustand:
    """Threadsicher geteilter Zustand 'laeuft gerade ein markierter Zeitraum?'."""

    lock: threading.Lock
    sitzung_id: int | None = None
    erkannter_prozessname: str | None = None
    """Im Modus AUTOMATISCH (Ticket #116) der aktuell erkannte Programmname
    (Anzeigename aus dem Vordergrundfenster), waehrend eine Sitzung aktiv
    ist -- ``None`` im Modus MANUELL/AUS oder wenn AUTOMATISCH gerade
    nichts erkennt. Grundlage fuer die Statusanzeige (Ticket #113)."""

    @property
    def aktiv(self) -> bool:
        with self.lock:
            return self.sitzung_id is not None


class Monitor:
    """Orchestriert die drei Poll-Threads der Konsolenversion.

    ``bei_poll_erfolg``/``bei_ereignis`` sind optionale Beobachter-Hooks
    (z. B. fuer die Tray-Ampellogik, Ticket #17) — der Monitor kennt seine
    Beobachter nicht direkt, um einen Zirkelimport mit ``tray.py`` zu
    vermeiden. Ausnahmen aus den Hooks werden nur geloggt, nie propagiert:
    ein GUI-Fehler darf die Messung nicht stoppen.
    """

    __slots__ = (
        "_bei_ereignis",
        "_bei_poll_erfolg",
        "_konfiguration",
        "_letzte_tiefenanalyse",
        "_sitzung",
        "_stop",
        "_threads",
        "_tiefenanalyse_lock",
        "_zugriff",
    )

    def __init__(
        self,
        konfiguration: Konfiguration,
        zugriff: FritzboxZugriff,
        bei_poll_erfolg: Callable[[], None] | None = None,
        bei_ereignis: Callable[[EreignisTyp], None] | None = None,
    ) -> None:
        self._konfiguration = konfiguration
        self._zugriff = zugriff
        self._bei_poll_erfolg = bei_poll_erfolg
        self._bei_ereignis = bei_ereignis
        self._stop = threading.Event()
        self._sitzung = _SitzungsZustand(lock=threading.Lock())
        self._threads: list[threading.Thread] = []
        self._tiefenanalyse_lock = threading.Lock()
        self._letzte_tiefenanalyse: datetime | None = None

    # -- Lebenszyklus ------------------------------------------------------

    def starten(self) -> None:
        """Startet alle Poll-Threads (nicht blockierend)."""
        # Schema einmalig im Hauptthread anlegen, damit die parallel
        # startenden Threads keine Erststart-Sperrkollision erleben (#21).
        with Speicher(self._konfiguration.db_pfad):
            pass
        self._threads = [
            threading.Thread(
                target=self._fritzbox_schleife, name="fritzbox", daemon=True
            ),
            threading.Thread(target=self._ping_schleife, name="ping", daemon=True),
            threading.Thread(
                target=self._log_schleife, name="fritzboxlog", daemon=True
            ),
            threading.Thread(
                target=self._system_schleife, name="system", daemon=True
            ),
            threading.Thread(
                target=self._zeitabgleich_schleife, name="zeitabgleich", daemon=True
            ),
        ]
        # Anwendungs-Marker (§5.3, Modus seit Ticket #109) ist optional: im
        # Modus AUS entfaellt der Thread ersatzlos, die durchgehende
        # Leitungsueberwachung (FritzBox/Ping) ist davon unberuehrt.
        marker_modus = self._konfiguration.anwendungs_marker_modus
        if marker_modus != AnwendungsMarkerModus.AUS:
            self._threads.append(
                threading.Thread(
                    target=self._anwendungs_schleife,
                    name="anwendungsmarker",
                    daemon=True,
                )
            )
        for thread in self._threads:
            thread.start()
        logger.info(
            "Monitor gestartet (FritzBox %s s, Ping %s s, Anwendungs-Marker: %s)",
            FRITZBOX_POLL_INTERVALL_S,
            PING_INTERVALL_S,
            marker_modus.value,
        )

    def stoppen(self) -> None:
        """Stoppt alle Threads und wartet auf deren Ende."""
        self._stop.set()
        for thread in self._threads:
            thread.join(timeout=10)
        logger.info("Monitor gestoppt")

    def anwendungs_marker_status(self) -> bool:
        """Ob gerade ein Anwendungs-Marker-Zeitraum aktiv ist (Ticket
        #113/#116).

        Threadsicher, liest nur den bereits vom Anwendungs-Marker-Thread
        gepflegten Zustand (:class:`_SitzungsZustand`) -- kein zusaetzlicher
        ``tasklist``-Aufruf aus der GUI heraus noetig (der laeuft ohnehin
        schon alle :data:`ANWENDUNG_POLL_INTERVALL_S` im Hintergrund-
        Thread). Gilt fuer MANUELL und AUTOMATISCH gleichermassen; Modus
        AUS liefert immer ``False``, da dort keine Sitzung gefuehrt wird.
        """
        return self._sitzung.aktiv

    def anwendungs_marker_automatisch_erkannt(self) -> str | None:
        """Im Modus AUTOMATISCH (Ticket #116) der aktuell erkannte
        Prozessname, sonst ``None``. Threadsicher, liest nur den bereits
        gepflegten Zustand -- kein zusaetzlicher Erkennungs-Aufruf aus der
        GUI heraus."""
        with self._sitzung.lock:
            return self._sitzung.erkannter_prozessname

    def laufen_bis_abbruch(self) -> None:
        """Blockiert bis Ctrl+C, stoppt dann sauber.

        Prueft dabei fortlaufend (Ticket #67), ob alle gestarteten Threads
        noch leben -- zweite Verteidigungslinie zusaetzlich zur robusten
        Exception-Behandlung in den Schleifen selbst (Ticket #66): sollte
        ein Thread trotzdem haengen bleiben (z. B. Deadlock, blockierender
        Syscall), wird das wenigstens laut geloggt, statt lautlos
        unbemerkt zu bleiben.
        """
        gemeldete_tote_threads: set[str] = set()
        try:
            while not self._stop.is_set():
                self.tote_threads_melden(gemeldete_tote_threads)
                time.sleep(0.5)
        except KeyboardInterrupt:
            logger.info("Abbruch durch Benutzer")
        finally:
            self.stoppen()

    def tote_threads_melden(self, bereits_gemeldet: set[str]) -> set[str]:
        """Meldet jeden gestarteten Thread, der nicht mehr laeuft, genau
        einmal (``bereits_gemeldet`` verhindert Log-Spam bei jedem
        0.5s-Tick, solange der Thread tot bleibt).

        Gibt die Namen der in DIESEM Aufruf NEU als tot erkannten Threads
        zurueck (Ticket #65) -- damit kann ein Aufrufer (z. B. die GUI)
        gezielt auf den Tod eines bestimmten Threads reagieren (etwa
        ``"fritzbox"``: Totalausfall der Kernueberwachung), ohne den
        Log-Text parsen zu muessen.
        """
        neu_tot: set[str] = set()
        for thread in self._threads:
            if not thread.is_alive() and thread.name not in bereits_gemeldet:
                logger.error(
                    "Thread '%s' ist unerwartet beendet -- Ueberwachung"
                    " dieses Bereichs faellt aus, bis das Programm neu"
                    " gestartet wird.",
                    thread.name,
                )
                bereits_gemeldet.add(thread.name)
                neu_tot.add(thread.name)
        return neu_tot

    # -- Gemeinsame Helfer -------------------------------------------------

    def _ereignis_speichern(
        self,
        speicher: Speicher,
        typ: EreignisTyp,
        details: dict[str, str | int | float],
    ) -> None:
        speicher.ereignis_schreiben(typ, details)
        logger.warning("EREIGNIS %s: %s", typ.value, details)
        self._hook_aufrufen(self._bei_ereignis, typ)
        # Automatischer Stoerungsverdacht: entsteht durchgehend, unabhaengig
        # von einem markierten Nutzungszeitraum -- die Leitungsueberwachung
        # ist die Primaerfunktion (Docs/KONZEPT.md §5.4). Der optionale
        # Anwendungs-Marker (§5.3) dient nur der Kontext-Hervorhebung im
        # Bericht, nicht mehr als Voraussetzung fuer den Verdacht.
        if ist_stoerungsverdacht(typ):
            speicher.ereignis_schreiben(
                EreignisTyp.STOERUNG_VERMUTET, {"ausloeser": typ.value}
            )
            logger.warning("STOERUNGSVERDACHT (Ausloeser: %s)", typ.value)
            self._hook_aufrufen(self._bei_ereignis, EreignisTyp.STOERUNG_VERMUTET)
            # Ereignisgetriggerte Tiefenanalyse (Ticket #79/#80/#81): NUR
            # bei einem konkreten Stoerungsverdacht, nicht dauerhaft.
            # PING_VERLUST_WAN (Verdacht auf ein Provider-Netz-Problem)
            # loest die konkrete Pathping-Hop-Lokalisierung (Ticket #80)
            # UND -- falls konfiguriert -- die TCP-Port-Erreichbarkeits-
            # pruefung des Zielservers (Ticket #81) aus; beide ergaenzen
            # sich im selben Verdachtsfall ("Leitung tot" vs. "Leitung ok,
            # aber Dienst dahinter tot"). Alle anderen Ausloeser nutzen
            # weiterhin den generischen Platzhalter.
            grund = f"stoerung_vermutet (Ausloeser: {typ.value})"
            if (
                typ is EreignisTyp.PING_VERLUST_WAN
                and self._konfiguration.ping_ziele_wan
            ):
                pathping_ziel = self._konfiguration.ping_ziele_wan[0]
                self._tiefenanalyse_ausloesen(
                    grund,
                    functools.partial(
                        _pathping_und_port_analyse,
                        pathping_ziel,
                        self._konfiguration.diagnose_zielhost,
                        self._konfiguration.diagnose_zielport,
                    ),
                )
            else:
                self._tiefenanalyse_ausloesen(grund, _tiefenanalyse_platzhalter)

    def _tiefenanalyse_ausloesen(
        self,
        grund: str,
        analyse: Callable[[], dict[str, str | int | float]],
    ) -> None:
        """Fuehrt ``analyse`` in einem neuen, kurzlebigen Thread aus und
        speichert das Ergebnis als :attr:`EreignisTyp.TIEFENANALYSE_ERGEBNIS`
        (Ticket #79) -- NICHT im aufrufenden Poll-Thread, da eine
        Tiefenanalyse (z. B. Pathping) Minuten dauern kann und die 10s-Polls
        nicht blockieren darf.

        Rate-begrenzt auf hoechstens eine Ausloesung pro
        :data:`TIEFENANALYSE_RATE_LIMIT_S`, threadsicher (mehrere Poll-
        Threads koennen ``_ereignis_speichern`` parallel aufrufen).
        """
        jetzt = datetime.now(UTC)
        with self._tiefenanalyse_lock:
            if self._letzte_tiefenanalyse is not None and (
                jetzt - self._letzte_tiefenanalyse
            ).total_seconds() < TIEFENANALYSE_RATE_LIMIT_S:
                return
            self._letzte_tiefenanalyse = jetzt

        def _thread_funktion() -> None:
            try:
                ergebnis = analyse()
            except Exception:
                logger.exception("Tiefenanalyse fehlgeschlagen (Grund: %s)", grund)
                return
            try:
                # _ereignis_speichern() ist hier gefahrlos wiederverwendbar:
                # TIEFENANALYSE_ERGEBNIS ist NICHT in STOERUNGSVERDACHT_TYPEN
                # enthalten, kann also keine rekursive Ausloese-Kette
                # anstossen.
                with Speicher(self._konfiguration.db_pfad) as speicher:
                    self._ereignis_speichern(
                        speicher,
                        EreignisTyp.TIEFENANALYSE_ERGEBNIS,
                        {"grund": grund, **ergebnis},
                    )
            except Exception:
                logger.exception(
                    "Tiefenanalyse-Ergebnis konnte nicht gespeichert werden"
                    " (Grund: %s)",
                    grund,
                )

        threading.Thread(
            target=_thread_funktion, name="tiefenanalyse", daemon=True
        ).start()

    @staticmethod
    def _hook_aufrufen(
        hook: Callable[[EreignisTyp], None] | None, wert: EreignisTyp
    ) -> None:
        if hook is None:
            return
        try:
            hook(wert)
        except Exception:
            logger.exception("Beobachter-Hook fehlgeschlagen (ignoriert)")

    def _poll_erfolg_hook_aufrufen(self) -> None:
        if self._bei_poll_erfolg is None:
            return
        try:
            self._bei_poll_erfolg()
        except Exception:
            logger.exception("Beobachter-Hook fehlgeschlagen (ignoriert)")

    def _warten(self, intervall: float) -> bool:
        """Wartet bis zum naechsten Poll; ``True`` = weiterlaufen."""
        return not self._stop.wait(intervall)

    def _dslite_status_einmalig_speichern(self, speicher: Speicher) -> None:
        """Fragt den DS-Lite/CG-NAT-Status einmalig beim Threadstart ab
        (Ticket #70) -- er aendert sich praktisch nie waehrend der Laufzeit,
        anders als die uebrigen, im 10s-Takt gepollten Werte. Fehler werden
        nur geloggt: ein fehlgeschlagener DS-Lite-Abruf darf den Start der
        eigentlichen Ueberwachungsschleife nicht verhindern."""
        try:
            aktiv = self._zugriff.dslite_aktiv()
        except Exception:
            logger.exception("DS-Lite-Statusabfrage fehlgeschlagen (ignoriert)")
            return
        if aktiv is None:
            return
        speicher.messung_schreiben("fritzbox", "dslite_aktiv", 1.0 if aktiv else 0.0)

    # -- Thread-Schleifen --------------------------------------------------

    def _fritzbox_schleife(self) -> None:
        # "poll_erfolg" (1.0/0.0) wird bei JEDEM Durchlauf geschrieben, auch
        # im except-Zweig -- Herzschlag-Beleg dafuer, dass ueberhaupt
        # ueberwacht wurde. Ohne ihn ist eine 10-minuetige Stoerung von einer
        # 10-stuendigen Monitor-Downtime nicht unterscheidbar, da die
        # bisherigen Messwerte/Ereignisse nur bei Erfolg bzw. bei einer
        # erkannten Zustandsaenderung anfallen (Ticket #54).
        pruefer = FritzboxEreignisPruefer()
        wlan_pakete_vorher: int | None = None
        wlan_delta_vorher: int | None = None
        with Speicher(self._konfiguration.db_pfad) as speicher:
            self._dslite_status_einmalig_speichern(speicher)
            while self._warten(FRITZBOX_POLL_INTERVALL_S):
                try:
                    messwerte = self._zugriff.messwerte()
                except FritzboxRechteFehlt as fehler:
                    # Dauerhaftes Konfigurationsproblem — deutlich melden,
                    # nicht als voruebergehende Stoerung verschleiern.
                    logger.error("%s Bitte Benutzerrecht pruefen.", fehler)
                    speicher.messung_schreiben("fritzbox", "poll_erfolg", 0.0)
                    continue
                except FritzboxNichtErreichbar as fehler:
                    logger.warning("FritzBox-Poll fehlgeschlagen: %s", fehler)
                    speicher.messung_schreiben("fritzbox", "poll_erfolg", 0.0)
                    continue
                except Exception:
                    # Bewusst breit (Ticket #65/#66): ein sterbender Poll-
                    # Thread ist der schwerste denkbare Fehler dieses Tools
                    # (die Kernueberwachung faellt komplett aus, siehe
                    # Vorfall 2026-07-22). Jede sonst unbehandelte Exception
                    # (z. B. ein roher Verbindungsfehler unterhalb der
                    # fritzconnection-Abstraktion) darf den Thread nicht
                    # beenden -- stattdessen wie ein Fehlschlag behandeln
                    # und mit vollem Traceback loggen, damit die
                    # eigentliche Ursache spaeter analysierbar bleibt.
                    logger.exception("FritzBox-Poll unerwartet fehlgeschlagen")
                    speicher.messung_schreiben("fritzbox", "poll_erfolg", 0.0)
                    continue
                self._poll_erfolg_hook_aufrufen()
                speicher.messung_schreiben("fritzbox", "poll_erfolg", 1.0)
                self._messwerte_speichern(speicher, messwerte)
                for ereignis in pruefer.pruefe(messwerte):
                    # Ticket #143: ein einzelnes fehlgeschlagenes Ereignis
                    # (z. B. kurzzeitiger SQLite-Lock "database is locked"
                    # bei mehreren gleichzeitigen Ereignissen desselben
                    # Polls, real beobachtet: ein Neustart erzeugt bis zu
                    # fuenf Ereignisse in derselben Sekunde) darf die
                    # NACHFOLGENDEN Ereignisse derselben pruefe()-Liste
                    # nicht verschlucken -- vorher brach eine unbehandelte
                    # Exception in _ereignis_speichern() die gesamte
                    # for-Schleife ab, wodurch das Live-Log (In-Memory,
                    # kein DB-Abgleich waehrend der laufenden Session)
                    # spaetere Ereignisse nie erhielt, obwohl fruehere
                    # Ereignisse desselben Polls bereits korrekt in der
                    # Datenbank UND im Live-Log ankamen.
                    try:
                        self._ereignis_speichern(
                            speicher, ereignis.typ, ereignis.details
                        )
                    except Exception:
                        logger.exception(
                            "Ereignis %s konnte nicht verarbeitet werden"
                            " (uebersprungen, weitere Ereignisse dieses"
                            " Polls werden trotzdem verarbeitet).",
                            ereignis.typ.value,
                        )
                # Eigenstaendig behandelt (Ticket #73-Muster): ein Fehler
                # beim Online-Monitor-Abruf darf den Hauptpoll (der bereits
                # erfolgreich war) nicht nachtraeglich als Fehlschlag
                # erscheinen lassen.
                try:
                    self._online_monitor_speichern(speicher)
                except Exception:
                    logger.exception("Online-Monitor-Abruf fehlgeschlagen")
                # Eigenstaendig behandelt (Ticket #73-Muster): ein Fehler
                # beim WLAN-Statistik-Abruf darf den Hauptpoll nicht
                # nachtraeglich als Fehlschlag erscheinen lassen.
                try:
                    wlan_pakete_vorher, wlan_delta_vorher = (
                        self._wlan_statistik_speichern(
                            speicher, wlan_pakete_vorher, wlan_delta_vorher
                        )
                    )
                except Exception:
                    logger.exception("WLAN-Statistik-Abruf fehlgeschlagen")
                # Eigenstaendig behandelt (Ticket #73-Muster): ein Fehler
                # beim Homeplug-Abruf darf den Hauptpoll nicht nachtraeglich
                # als Fehlschlag erscheinen lassen.
                try:
                    self._homeplug_speichern(speicher)
                except Exception:
                    logger.exception("Homeplug-Abruf fehlgeschlagen")

    def _homeplug_speichern(self, speicher: Speicher) -> None:
        """Bedingte Powerline-/Homeplug-Diagnose (Ticket #86) -- aktiviert
        sich selbst nur, wenn tatsaechlich Adapter im Einsatz sind (kein
        Fehlalarm bei Installationen ohne Powerline): bei 0 gemeldeten
        Geraeten wird dieser Zweig komplett uebersprungen, still, ohne
        Log-Eintrag oder Messwert (haeufigster Fall).

        WICHTIG (real an einer 7590 verifiziert, siehe FritzboxZugriff.
        homeplug_geraet_details()-Docstring): ``GetGenericDeviceEntry``
        liefert KEINE Datenrate, entgegen der urspruenglichen Ticket-
        Annahme -- ein Ruecksprache-Ticket klaert den weiteren Umgang mit
        diesem Ziel. Bis dahin wird ersatzweise der einzige tatsaechlich
        verfuegbare Zustandsindikator gespeichert: ``NewActive`` (0.0/1.0)
        als ``metrik="homeplug_aktiv_geraet_{index}"`` -- zeigt zumindest,
        ob ein Adapter ueberhaupt noch als verbunden gemeldet wird.
        """
        anzahl = self._zugriff.homeplug_geraete()
        if anzahl <= 0:
            return
        for index in range(anzahl):
            details = self._zugriff.homeplug_geraet_details(index)
            aktiv = details.get("NewActive")
            if aktiv is None:
                continue
            wert = 1.0 if str(aktiv).lower() in ("true", "1") else 0.0
            speicher.messung_schreiben(
                "fritzbox", f"homeplug_aktiv_geraet_{index}", wert
            )

    def _wlan_statistik_speichern(
        self,
        speicher: Speicher,
        pakete_vorher: int | None,
        delta_vorher: int | None,
    ) -> tuple[int | None, int | None]:
        """Speichert das WLAN-Paket-Delta (2,4-GHz-Band, Ticket #82) --
        ergaenzt die PC-seitige WLAN-Sicht (Ticket A.7) um die
        Gegenseite: Fehler auf BEIDEN Seiten bestaetigen ein Funkproblem.

        Kombiniert gesendete+empfangene Pakete zu EINEM Verkehrsindikator
        (das Schema kennt nur eine ``wlan_pakete_delta``-Metrik). Meldet
        den Messwert NUR bei einem signifikanten Rueckgang der Paketrate
        (aktuelles Delta faellt auf < 10% des vorherigen Deltas, WAEHREND
        vorher tatsaechlich aktive Uebertragung lief) -- bewusst
        konservativ gewaehlt: eine WLAN-Verbindung ist oft minutenlang
        idle (kein Client aktiv), das ist KEIN Funkproblem und darf nicht
        bei jedem Poll faelschlich als Rueckgang gemeldet werden. Nur der
        UEBERGANG von aktiver Uebertragung zu (nahezu) Stillstand ist ein
        moeglicher Befund.

        Gibt das neue ``(pakete_gesamt, delta)``-Paar fuer den naechsten
        Aufruf zurueck.
        """
        statistik = self._zugriff.wlan_statistik()
        if statistik is None:
            return pakete_vorher, delta_vorher
        pakete_jetzt = statistik["pakete_gesendet"] + statistik["pakete_empfangen"]
        if pakete_vorher is None or pakete_jetzt < pakete_vorher:
            # Erster Durchlauf oder Zaehler-Ruecksprung (Geraete-Neustart)
            # -- kein sinnvolles Delta bildbar.
            return pakete_jetzt, None
        delta_jetzt = pakete_jetzt - pakete_vorher
        if (
            delta_vorher is not None
            and delta_vorher >= _WLAN_AKTIV_SCHWELLE
            and delta_jetzt < delta_vorher // 10
        ):
            speicher.messung_schreiben(
                "fritzbox", "wlan_pakete_delta", float(delta_jetzt)
            )
        return pakete_jetzt, delta_jetzt

    def _online_monitor_speichern(self, speicher: Speicher) -> None:
        """Speichert nur den jeweils LETZTEN (aktuellsten) Wert jeder
        Online-Monitor-Zeitreihe (Ticket #78) -- alle 20 Sekundenwerte pro
        Feld und Poll zu speichern waere eine Datenexplosion. Bewusst nur
        die drei aussagekraeftigsten Felder fuer den Anfang (Durchsatz
        down/up, QoS-Klasse "Echtzeit"); prio_high/default/low koennen bei
        Bedarf in einem Folge-Ticket ergaenzt werden.
        """
        online_monitor = self._zugriff.online_monitor()
        if online_monitor is None:
            return
        werte: list[tuple[str, str]] = [
            ("durchsatz_down_bps", "Newds_current_bps"),
            ("durchsatz_up_bps", "Newus_current_bps"),
            ("prio_realtime_bps", "Newprio_realtime_bps"),
        ]
        for metrik, feld in werte:
            zeitreihe = online_monitor.get(feld)
            if zeitreihe:
                speicher.messung_schreiben(
                    "fritzbox", metrik, float(zeitreihe[-1])
                )

    @staticmethod
    def _messwerte_speichern(
        speicher: Speicher, messwerte: FritzboxMesswerte
    ) -> None:
        werte: list[tuple[str, float | None]] = [
            ("uptime_s", None if messwerte.wan.uptime_s is None
             else float(messwerte.wan.uptime_s)),
            ("crc_gesamt", None if messwerte.fehler.crc is None
             else float(messwerte.fehler.crc)),
            ("fec_gesamt", None if messwerte.fehler.fec is None
             else float(messwerte.fehler.fec)),
            ("rate_down_kbps", None if messwerte.dsl.rate_down_kbps is None
             else float(messwerte.dsl.rate_down_kbps)),
            ("rate_up_kbps", None if messwerte.dsl.rate_up_kbps is None
             else float(messwerte.dsl.rate_up_kbps)),
            # SNR-Marge/Daempfung/Sendeleistung (Ticket #68): die FritzBox
            # liefert diese Werte in Zehntel-dB/dBm (real an einer 7590
            # verifiziert), hier auf die echte dB/dBm-Zahl skaliert -- der
            # gespeicherte Messwert ist bereits die direkt lesbare Groesse
            # (z. B. 21.0 statt 210).
            ("snr_marge_down_db", None if messwerte.dsl.snr_marge_down_zehntel_db
             is None else messwerte.dsl.snr_marge_down_zehntel_db / 10.0),
            ("snr_marge_up_db", None if messwerte.dsl.snr_marge_up_zehntel_db
             is None else messwerte.dsl.snr_marge_up_zehntel_db / 10.0),
            ("daempfung_down_db", None if messwerte.dsl.daempfung_down_zehntel_db
             is None else messwerte.dsl.daempfung_down_zehntel_db / 10.0),
            ("daempfung_up_db", None if messwerte.dsl.daempfung_up_zehntel_db
             is None else messwerte.dsl.daempfung_up_zehntel_db / 10.0),
            ("sendeleistung_down_dbm",
             None if messwerte.dsl.sendeleistung_down_zehntel_dbm is None
             else messwerte.dsl.sendeleistung_down_zehntel_dbm / 10.0),
            ("sendeleistung_up_dbm",
             None if messwerte.dsl.sendeleistung_up_zehntel_dbm is None
             else messwerte.dsl.sendeleistung_up_zehntel_dbm / 10.0),
            ("max_rate_down_kbps", None if messwerte.dsl.max_rate_down_kbps is None
             else float(messwerte.dsl.max_rate_down_kbps)),
            ("max_rate_up_kbps", None if messwerte.dsl.max_rate_up_kbps is None
             else float(messwerte.dsl.max_rate_up_kbps)),
            # Geraete-Uptime (Ticket #74): bei JEDEM Poll erhoben (nicht nur
            # einmalig wie dslite_aktiv), damit ein Ruecksprung zeitnah
            # erkannt wird -- unterscheidet Geraete-Reboot von WAN-Reconnect.
            ("geraete_uptime_s", None if messwerte.geraete_uptime_s is None
             else float(messwerte.geraete_uptime_s)),
        ]
        for metrik, wert in werte:
            if wert is not None:
                speicher.messung_schreiben("fritzbox", metrik, wert)

    def _ping_schleife(self) -> None:
        lan_ziel = self._konfiguration.fritzbox_adresse
        ziele = (lan_ziel, *self._konfiguration.ping_ziele_wan)
        pruefer = PingEreignisPruefer(lan_ziel=lan_ziel)
        with Speicher(self._konfiguration.db_pfad) as speicher:
            while self._warten(PING_INTERVALL_S):
                for ziel in ziele:
                    rtt = _ping_einmal(ziel)
                    if rtt is not None:
                        speicher.messung_schreiben(f"ping:{ziel}", "rtt_ms", rtt)
                    for ereignis in pruefer.pruefe(ziel, time.monotonic(), rtt):
                        self._ereignis_speichern(
                            speicher, ereignis.typ, ereignis.details
                        )

    def _anwendungs_schleife(self) -> None:
        modus = self._konfiguration.anwendungs_marker_modus
        if modus == AnwendungsMarkerModus.AUTOMATISCH:
            self._anwendungs_schleife_automatisch()
            return
        prozessname = self._konfiguration.anwendungs_prozessname
        with Speicher(self._konfiguration.db_pfad) as speicher:
            while self._warten(ANWENDUNG_POLL_INTERVALL_S):
                laeuft = _anwendung_laeuft(prozessname)
                with self._sitzung.lock:
                    aktiv = self._sitzung.sitzung_id is not None
                    if laeuft and not aktiv:
                        self._sitzung.sitzung_id = speicher.sitzung_starten()
                        logger.info(
                            "Anwendungs-Nutzungszeitraum gestartet (%s)", prozessname
                        )
                    elif not laeuft and aktiv and self._sitzung.sitzung_id:
                        speicher.sitzung_beenden(self._sitzung.sitzung_id)
                        self._sitzung.sitzung_id = None
                        logger.info("Anwendungs-Nutzungszeitraum beendet")

    def _anwendungs_schleife_automatisch(
        self, eigene_pid: int | None = None
    ) -> None:
        """Automatische Anwendungs-Marker-Erkennung (Ticket #116, EPIC
        #108): kombiniert Vordergrundfenster (Ticket #115) und
        Netzwerkverbindungs-Vorhandensein (Ticket #114).

        Kriterium (nach Ruecksprache Joerg 2026-07-26, siehe Ticket-Notiz
        #114): Ticket #116 ging urspruenglich von "Prozess mit hoechster
        Netzwerklast IDENTISCH mit Vordergrund" aus -- eine Rangfolge
        unter mehreren Prozessen gibt es aber nicht mehr (#114-Befund:
        keine echte Bytes/s-Last pro Prozess zuverlaessig ermittelbar).
        Stattdessen EIN Kriterium: das Programm im Vordergrund hat
        UEBERHAUPT eine aktive Netzwerkverbindung. Kein Treffer (z. B.
        Hintergrund-Download waehrend im Vordergrund ein netzwerkloser
        Texteditor steht) -> kein automatischer Marker, bewusst
        konservativ (Gebot "Fakten").

        Hysterese (:data:`ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS`): ein neu
        erkanntes (oder wegfallendes) Programm muss so viele Polls in
        Folge bestaetigt werden, bevor die Sitzung tatsaechlich wechselt --
        ein kurzer Fokuswechsel (z. B. Taskleiste antippen) darf keine
        Sitzung beenden/eroeffnen.
        """
        with Speicher(self._konfiguration.db_pfad) as speicher:
            bestaetigt: str | None = None
            kandidat: str | None = None
            kandidat_zaehler = 0
            while self._warten(ANWENDUNG_POLL_INTERVALL_S):
                erkannt = _automatisch_erkanntes_programm(eigene_pid)
                if erkannt == kandidat:
                    kandidat_zaehler += 1
                else:
                    kandidat = erkannt
                    kandidat_zaehler = 1
                if (
                    kandidat_zaehler < ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS
                    or kandidat == bestaetigt
                ):
                    continue
                # Hysterese erfuellt UND tatsaechlich ein Wechsel gegenueber
                # dem zuletzt bestaetigten Zustand.
                with self._sitzung.lock:
                    if self._sitzung.sitzung_id is not None:
                        speicher.sitzung_beenden(self._sitzung.sitzung_id)
                        self._sitzung.sitzung_id = None
                        logger.info(
                            "Anwendungs-Nutzungszeitraum (automatisch) beendet (%s)",
                            bestaetigt,
                        )
                    if kandidat is not None:
                        self._sitzung.sitzung_id = speicher.sitzung_starten()
                        logger.info(
                            "Anwendungs-Nutzungszeitraum (automatisch) gestartet (%s)",
                            kandidat,
                        )
                    self._sitzung.erkannter_prozessname = kandidat
                bestaetigt = kandidat

    def _log_schleife(self) -> None:
        """Liest periodisch das FritzBox-Ereignisprotokoll und speichert
        neue Zeilen als eigene Ereignisse (Ticket #71) -- autoritative
        Zweitquelle, immer aktiv (nicht optional wie der Anwendungs-Marker),
        da das Log Kernfunktionalitaet ist, kein Zusatzfeature.

        Datenschutz: Log-Zeilen koennen IP-Adressen/IPv6-Praefixe enthalten
        (real beobachtet). Rohtext wird unveraendert in der lokalen DB
        gespeichert (KONZEPT.md §2 Punkt 6 "alle Daten bleiben lokal") --
        die Maskierung fuer die Bericht-Anzeige ist ein separates, spaeteres
        Ticket (noch nicht Teil dieser Aenderung).
        """
        letzte_bekannte_zeile: str | None = None
        with Speicher(self._konfiguration.db_pfad) as speicher:
            while self._warten(LOG_POLL_INTERVALL_S):
                try:
                    aktuelle_zeilen = self._zugriff.ereignisprotokoll()
                except Exception:
                    # Robust wie die uebrigen Poll-Schleifen (Ticket #66):
                    # ein fehlgeschlagener Log-Abruf darf diesen Thread
                    # nicht beenden.
                    logger.exception("FritzBox-Ereignisprotokoll-Abruf fehlgeschlagen")
                    continue
                neue_zeilen = _neue_logzeilen(aktuelle_zeilen, letzte_bekannte_zeile)
                # Aelteste zuerst speichern, damit die Reihenfolge in der DB
                # der zeitlichen Reihenfolge entspricht (aktuelle_zeilen ist
                # neueste-zuerst, neue_zeilen daher ebenfalls). Der Marker
                # wird bewusst ERST NACH erfolgreichem Speichern aller neuen
                # Zeilen aktualisiert: schlaegt ``ereignis_schreiben`` mitten
                # in der Schleife fehl (z. B. DB-Fehler, wird vom aeusseren
                # except-Zweig aufgefangen), bleibt der alte Marker bestehen
                # -- der naechste Poll versucht dieselben Zeilen erneut,
                # statt sie durch einen vorzeitig vorgerueckten Marker
                # stillschweigend zu verlieren.
                for zeile in reversed(neue_zeilen):
                    speicher.ereignis_schreiben(
                        EreignisTyp.LOG_ZEILE, {"text": zeile}
                    )
                if aktuelle_zeilen:
                    letzte_bekannte_zeile = aktuelle_zeilen[0]

    def _system_schleife(self) -> None:
        """PC-seitige Windows-Diagnosemetriken (Ticket #72) -- Architektur-
        Weiche fuer alle folgenden Windows-seitigen Diagnosemethoden (Stufe
        B/C nutzen denselben Thread/Kanal). Immer aktiv, unabhaengig von der
        FritzBox-Erreichbarkeit: schliesst den PC als Fehlerquelle aus.
        """
        rx_vorher: float | None = None
        tx_vorher: float | None = None
        retransmits_vorher: int | None = None
        letzter_event_poll = datetime.now(UTC)
        letzte_event_record_id = 0
        try:
            provider_dns = self._zugriff.provider_dns_server()
        except Exception:
            logger.exception("Provider-DNS-Server-Abruf fehlgeschlagen")
            provider_dns = None
        with Speicher(self._konfiguration.db_pfad) as speicher:
            # Einmalig beim Threadstart (Ticket #87) -- die Einstellung
            # aendert sich praktisch nie waehrend der Laufzeit, ein
            # wiederholter Poll waere unnoetiger PowerShell-Overhead.
            try:
                energiesparen = _nic_energiesparen_aktiv()
            except Exception:
                logger.exception("NIC-Energiesparen-Abruf fehlgeschlagen")
                energiesparen = None
            if energiesparen is not None:
                speicher.messung_schreiben(
                    "system",
                    "nic_energiesparen_aktiv",
                    1.0 if energiesparen else 0.0,
                )
            while self._warten(SYSTEM_POLL_INTERVALL_S):
                # Jede Metrik unabhaengig voneinander abfragen -- ein Fehler
                # bei einer (z. B. NIC-Discards) darf die andere (z. B.
                # WLAN-Signal) nicht mit blockieren (Ticket #73).
                try:
                    discards = _nic_discards_lesen()
                except Exception:
                    logger.exception("NIC-Discard-Abruf fehlgeschlagen")
                    discards = None
                if discards is not None:
                    rx_jetzt, tx_jetzt = discards
                    if rx_vorher is not None and rx_jetzt > rx_vorher:
                        speicher.messung_schreiben(
                            "system", "nic_rx_discards_delta", rx_jetzt - rx_vorher
                        )
                    if tx_vorher is not None and tx_jetzt > tx_vorher:
                        speicher.messung_schreiben(
                            "system", "nic_tx_discards_delta", tx_jetzt - tx_vorher
                        )
                    rx_vorher, tx_vorher = rx_jetzt, tx_jetzt

                try:
                    wlan_signal = _wlan_signal_lesen()
                except Exception:
                    logger.exception("WLAN-Signal-Abruf fehlgeschlagen")
                    wlan_signal = None
                if wlan_signal is not None:
                    speicher.messung_schreiben(
                        "system", "wlan_signal_pct", float(wlan_signal)
                    )

                try:
                    retransmits_jetzt = _tcp_retransmits_lesen()
                except Exception:
                    logger.exception("TCP-Retransmit-Abruf fehlgeschlagen")
                    retransmits_jetzt = None
                if retransmits_jetzt is not None:
                    if (
                        retransmits_vorher is not None
                        and retransmits_jetzt > retransmits_vorher
                    ):
                        speicher.messung_schreiben(
                            "system",
                            "tcp_retransmits_delta",
                            float(retransmits_jetzt - retransmits_vorher),
                        )
                    retransmits_vorher = retransmits_jetzt

                jetzt_utc = datetime.now(UTC)
                if (
                    jetzt_utc - letzter_event_poll
                ).total_seconds() >= WINDOWS_EVENT_POLL_INTERVALL_S:
                    try:
                        events = _windows_netzwerk_events_lesen(
                            letzte_event_record_id
                        )
                    except Exception:
                        logger.exception(
                            "Windows-Ereignisprotokoll-Abruf fehlgeschlagen"
                        )
                        events = []
                    for record_id, text in events:
                        speicher.ereignis_schreiben(
                            EreignisTyp.WINDOWS_NETZWERK_EVENT, {"text": text}
                        )
                        letzte_event_record_id = max(
                            letzte_event_record_id, record_id
                        )
                    letzter_event_poll = jetzt_utc

                if provider_dns is not None:
                    try:
                        provider_ms = _dns_aufloesungszeit_ms(
                            _DNS_TESTHOSTNAME, provider_dns
                        )
                    except Exception:
                        logger.exception(
                            "DNS-Aufloesungszeit-Abruf (Provider) fehlgeschlagen"
                        )
                        provider_ms = None
                    if provider_ms is not None:
                        speicher.messung_schreiben(
                            "system", "dns_aufloesung_provider_ms", provider_ms
                        )

                try:
                    referenz_ms = _dns_aufloesungszeit_ms(
                        _DNS_TESTHOSTNAME, _DNS_REFERENZ_RESOLVER
                    )
                except Exception:
                    logger.exception(
                        "DNS-Aufloesungszeit-Abruf (Referenz) fehlgeschlagen"
                    )
                    referenz_ms = None
                if referenz_ms is not None:
                    speicher.messung_schreiben(
                        "system", "dns_aufloesung_referenz_ms", referenz_ms
                    )

                # IPv6-vs-IPv4-Reachability-Vergleich (Ticket #84): erklaert
                # Verzoegerungen/Abbrueche GENAU BEIM Verbindungsaufbau, die
                # durch halb funktionierendes IPv6 entstehen (RFC 6555 Happy
                # Eyeballs) -- reine Datenerhebung, keine Ereignis-Ableitung
                # in diesem Ticket (Divergenz-Interpretation folgt als
                # eigenes Auswertungs-/Bericht-Ticket). Der IPv4-Ping gegen
                # dasselbe Referenzziel (1.1.1.1) laeuft bereits alle 2s in
                # _ping_schleife (quelle="ping:1.1.1.1") -- diese zusaetzliche
                # Messung hier (quelle="system", 30s-Takt) ist bewusst so vom
                # Ticket vorgegeben: beide Werte sollen im SELBEN Poll-Zyklus
                # (derselbe Kanal wie ping_v6_ms) direkt vergleichbar sein,
                # ohne quellenuebergreifend ueber Zeitstempel korrelieren zu
                # muessen.
                try:
                    ping_v4_ms = _ping_einmal(_DNS_REFERENZ_RESOLVER)
                except Exception:
                    logger.exception("Referenz-Ping (IPv4) fehlgeschlagen")
                    ping_v4_ms = None
                if ping_v4_ms is not None:
                    speicher.messung_schreiben("system", "ping_v4_ms", ping_v4_ms)

                try:
                    ping_v6_ms = _ping_einmal_v6(_PING_V6_REFERENZZIEL)
                except Exception:
                    logger.exception("Referenz-Ping (IPv6) fehlgeschlagen")
                    ping_v6_ms = None
                if ping_v6_ms is not None:
                    speicher.messung_schreiben("system", "ping_v6_ms", ping_v6_ms)
                    speicher.messung_schreiben("system", "ping_v6_verlust", 0.0)
                else:
                    speicher.messung_schreiben("system", "ping_v6_verlust", 1.0)

    def _zeitabgleich_schleife(self) -> None:
        """Periodischer Abgleich lokale PC-Uhr vs. FritzBox-Zeit via TR-064
        (Ticket #144).

        Konzeptentscheidung Joerg (2026-07-29): reiner Warnhinweis bei
        erkannter Abweichung (Ereignis :attr:`EreignisTyp.ZEITABWEICHUNG_
        ERKANNT`) -- KEINE automatische Korrektur der angezeigten Zeit, die
        angezeigte Zeit bleibt PC-Uhr-basiert (konsistent mit dem rein
        lesenden Grundsatz des Tools). Periodisch statt nur einmalig beim
        Programmstart, damit auch eine waehrend des Betriebs aus dem Takt
        geratende PC-Uhr erkannt wird.

        Fehlt der Time-Service (aeltere FritzOS-Version) oder ist die
        FritzBox gerade nicht erreichbar, wird das nur geloggt -- ein
        fehlgeschlagener Zeitabgleich darf die eigentliche
        Leitungsueberwachung nicht beeintraechtigen (gleiches Prinzip wie
        bei allen anderen Metriken in diesem Modul).
        """
        with Speicher(self._konfiguration.db_pfad) as speicher:
            while self._warten(ZEITABGLEICH_INTERVALL_S):
                try:
                    fritzbox_zeit = self._zugriff.fritzbox_zeit()
                except Exception:
                    logger.exception("FritzBox-Zeitabfrage fehlgeschlagen")
                    continue
                if fritzbox_zeit is None:
                    continue
                pc_zeit = datetime.now(fritzbox_zeit.tzinfo)
                abweichung_s = (pc_zeit - fritzbox_zeit).total_seconds()
                if abs(abweichung_s) < ZEITABWEICHUNG_SCHWELLWERT_S:
                    continue
                logger.warning(
                    "Zeitabweichung PC-Uhr vs. FritzBox: %.1fs (PC=%s,"
                    " FritzBox=%s)",
                    abweichung_s,
                    pc_zeit.isoformat(timespec="seconds"),
                    fritzbox_zeit.isoformat(timespec="seconds"),
                )
                self._ereignis_speichern(
                    speicher,
                    EreignisTyp.ZEITABWEICHUNG_ERKANNT,
                    {"abweichung_s": round(abweichung_s, 1)},
                )
