"""Tests fuer Monitor._fritzbox_schleife (Ticket #54: Herzschlag-Messwert).

Fake-Verbindungstest (Testkonzept 4.4, Stufe 2): ``Monitor`` erwartet nur ein
Objekt mit einer ``messwerte()``-Methode (Duck-Typing, siehe
``fritzbox.py::FritzboxZugriff``) -- ein minimales Fake genuegt, die volle
TR-064-Kette muss dafuer nicht nachgebaut werden.

**Timing-Robustheit (Ticket #50, G10-Nachtrag):** Eine fruehere Fassung
wartete mit einer festen Zeitspanne (``_stop.wait(timeout=0.15)``) darauf,
dass der erste Poll-Durchlauf abgeschlossen ist, bevor der Monitor gestoppt
wurde -- unter Systemlast (paralleler Testlauf, langsame Maschine) konnte
diese Frist knapp verpasst werden, was den Test sporadisch, nicht
deterministisch fehlschlagen liess (real beobachtet waehrend Ticket #50).
Ein Test, der manchmal gruen und manchmal rot ist, ist selbst ein Fehler --
"war wohl Timing" ist keine zulaessige Erklaerung fuer einen Fehlschlag.
``_auf_herzschlag_warten`` wartet stattdessen mit Polling auf das
tatsaechliche Ergebnis (den geschriebenen Datenbankeintrag) und schlaegt
nur fehl, wenn dieses Ergebnis innerhalb eines grosszuegigen Timeouts
wirklich ausbleibt -- deterministisch unabhaengig von Systemlast.
"""

import contextlib
import socket
import sqlite3
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fritzboxanalyse import monitor as monitor_modul
from fritzboxanalyse.fritzbox import (
    DslFehlerzaehler,
    DslZustand,
    FritzboxMesswerte,
    FritzboxNichtErreichbar,
    WanZustand,
)
from fritzboxanalyse.konfig import AnwendungsMarkerModus, Konfiguration
from fritzboxanalyse.korrelation import korrelieren
from fritzboxanalyse.monitor import (
    ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS,
    Monitor,
    _automatisch_erkanntes_programm,
    _dns_aufloesungszeit_ms,
    _neue_logzeilen,
    _nic_discards_lesen,
    _nic_energiesparen_aktiv,
    _pathping_analyse,
    _pathping_und_port_analyse,
    _ping_einmal_v6,
    _stun_bindung_abfragen,
    _tcp_port_erreichbar,
    _tcp_retransmits_lesen,
    _windows_netzwerk_events_lesen,
    _wlan_signal_lesen,
    parse_ping_ausgabe_v6,
    prozess_hat_aktive_netzwerkverbindung,
    vordergrund_prozess_ermitteln,
    vordergrund_prozess_pid_und_name,
)
from fritzboxanalyse.speicher import EreignisTyp, Speicher

_ERFOLGREICHE_MESSWERTE = FritzboxMesswerte(
    wan=WanZustand(verbunden=True, uptime_s=1000, externe_ip=None),
    dsl=DslZustand(status_up=None, rate_down_kbps=None, rate_up_kbps=None),
    fehler=DslFehlerzaehler(crc=None, fec=None),
    link_up=None,
)


class _FakeZugriffImmerErfolgreich:
    hat_dsl = False

    def messwerte(self) -> FritzboxMesswerte:
        return _ERFOLGREICHE_MESSWERTE

    def dslite_aktiv(self) -> bool | None:
        return None

    def ereignisprotokoll(self) -> list[str]:
        return []

    def provider_dns_server(self) -> str | None:
        return None

    def online_monitor(self) -> dict[str, list[int]] | None:
        return None

    def wlan_statistik(self) -> dict[str, int] | None:
        return None

    def homeplug_geraete(self) -> int:
        return 0

    def homeplug_geraet_details(self, index: int) -> dict:
        return {}


class _FakeZugriffImmerFehlschlag:
    hat_dsl = False

    def messwerte(self) -> FritzboxMesswerte:
        raise FritzboxNichtErreichbar("simulierter Testfehlschlag")

    def dslite_aktiv(self) -> bool | None:
        return None

    def ereignisprotokoll(self) -> list[str]:
        return []

    def provider_dns_server(self) -> str | None:
        return None

    def online_monitor(self) -> dict[str, list[int]] | None:
        return None

    def wlan_statistik(self) -> dict[str, int] | None:
        return None

    def homeplug_geraete(self) -> int:
        return 0

    def homeplug_geraet_details(self, index: int) -> dict:
        return {}


class _FakeZugriffUnerwarteteExceptionDannErfolg:
    """Wirft beim ersten Aufruf eine nicht spezifisch behandelte Exception,
    liefert danach normale Messwerte -- beweist, dass der Poll-Thread nach
    einer unerwarteten Exception weiterlaeuft statt zu sterben (Ticket #66)."""

    hat_dsl = False

    def __init__(self) -> None:
        self._aufrufe = 0

    def messwerte(self) -> FritzboxMesswerte:
        self._aufrufe += 1
        if self._aufrufe == 1:
            raise RuntimeError("unerwarteter, nicht spezifisch behandelter Fehler")
        return _ERFOLGREICHE_MESSWERTE

    def dslite_aktiv(self) -> bool | None:
        return None

    def ereignisprotokoll(self) -> list[str]:
        return []

    def provider_dns_server(self) -> str | None:
        return None

    def online_monitor(self) -> dict[str, list[int]] | None:
        return None

    def wlan_statistik(self) -> dict[str, int] | None:
        return None

    def homeplug_geraete(self) -> int:
        return 0

    def homeplug_geraet_details(self, index: int) -> dict:
        return {}


def _konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="Nichtvorhanden.exe",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.MANUELL,
    )


@pytest.fixture(autouse=True)
def _kurzes_poll_intervall(monkeypatch: pytest.MonkeyPatch) -> None:
    # FRITZBOX_POLL_INTERVALL_S ist normal 10s (Docs/KONZEPT.md §5.1) -- fuer
    # den Test drastisch verkuerzt, damit ein Durchlauf nicht 10s Realzeit
    # braucht. _fritzbox_schleife liest die Konstante als Modulattribut bei
    # jedem while-Durchlauf neu, daher wirkt das Patchen des Modulattributs.
    monkeypatch.setattr(monitor_modul, "FRITZBOX_POLL_INTERVALL_S", 0.05)


_WARTE_TIMEOUT_S = 5.0
"""Grosszuegiges Timeout fuer das Ergebnis-Polling unten -- deckt auch
langsame/ausgelastete Testmaschinen ab, ohne den Test selbst unnoetig lange
laufen zu lassen (ueblicher Fall: Ergebnis liegt nach wenigen Millisekunden
vor, siehe ``_WARTE_INTERVALL_S``)."""

_WARTE_INTERVALL_S = 0.01


def _einen_durchlauf_ausfuehren(monitor: Monitor, konfiguration: Konfiguration) -> None:
    """Laesst ``_fritzbox_schleife`` in einem Hintergrund-Thread laufen, bis
    mindestens ein ``poll_erfolg``-Eintrag tatsaechlich in der Datenbank
    steht, und stoppt den Monitor danach.

    Wartet per Ergebnis-Polling statt einer festen Zeitspanne (siehe
    Modul-Docstring) -- deterministisch unabhaengig davon, wie lange der
    erste Poll-Durchlauf unter aktueller Systemlast tatsaechlich braucht.
    """
    schleifen_thread = threading.Thread(
        target=monitor._fritzbox_schleife, daemon=True
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
            if any(w.quelle == "fritzbox" for w in werte):
                return
            time.sleep(_WARTE_INTERVALL_S)
        raise AssertionError(
            f"Kein poll_erfolg-Eintrag innerhalb von {_WARTE_TIMEOUT_S}s"
            " geschrieben -- echter Fehler, kein Timing-Problem des Tests"
            " (siehe Modul-Docstring)."
        )
    finally:
        monitor._stop.set()
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)


def test_messwerte_speichern_skaliert_snr_daempfung_power_auf_echte_db(
    tmp_path: Path,
) -> None:
    # Ticket #68: die FritzBox liefert SNR-Marge/Daempfung/Sendeleistung in
    # Zehntel-dB/dBm; der gespeicherte Messwert muss die direkt lesbare
    # dB/dBm-Zahl sein (Werte wie real an einer 7590 gemessen).
    messwerte = FritzboxMesswerte(
        wan=WanZustand(verbunden=True, uptime_s=1000, externe_ip=None),
        dsl=DslZustand(
            status_up=True,
            rate_down_kbps=63671,
            rate_up_kbps=23360,
            snr_marge_down_zehntel_db=210,
            snr_marge_up_zehntel_db=200,
            daempfung_down_zehntel_db=150,
            daempfung_up_zehntel_db=140,
            sendeleistung_down_zehntel_dbm=508,
            sendeleistung_up_zehntel_dbm=502,
            max_rate_down_kbps=103809,
            max_rate_up_kbps=45018,
            data_path="Fast",
        ),
        fehler=DslFehlerzaehler(crc=None, fec=None),
        link_up=None,
    )
    konfiguration = _konfiguration(tmp_path)
    with Speicher(konfiguration.db_pfad) as speicher:
        Monitor._messwerte_speichern(speicher, messwerte)  # noqa: SLF001
        gespeichert = {
            w.metrik: w.wert
            for w in speicher.messungen_lesen("snr_marge_down_db", "0", "9999")
        }
        gespeichert |= {
            w.metrik: w.wert
            for w in speicher.messungen_lesen("snr_marge_up_db", "0", "9999")
        }
        gespeichert |= {
            w.metrik: w.wert
            for w in speicher.messungen_lesen("daempfung_down_db", "0", "9999")
        }
        gespeichert |= {
            w.metrik: w.wert
            for w in speicher.messungen_lesen("sendeleistung_down_dbm", "0", "9999")
        }
        gespeichert |= {
            w.metrik: w.wert
            for w in speicher.messungen_lesen("max_rate_down_kbps", "0", "9999")
        }
    assert gespeichert["snr_marge_down_db"] == 21.0
    assert gespeichert["snr_marge_up_db"] == 20.0
    assert gespeichert["daempfung_down_db"] == 15.0
    assert gespeichert["sendeleistung_down_dbm"] == 50.8
    assert gespeichert["max_rate_down_kbps"] == 103809.0


def test_messwerte_speichern_ohne_snr_werte_schreibt_keine_leeren_messwerte(
    tmp_path: Path,
) -> None:
    # Kabel-Box/kein DSL-Service: die neuen Felder sind None -- es duerfen
    # keine Messwerte fuer sie geschrieben werden (bestehendes Muster:
    # None wird uebersprungen, kein Platzhalterwert erfunden).
    konfiguration = _konfiguration(tmp_path)
    with Speicher(konfiguration.db_pfad) as speicher:
        Monitor._messwerte_speichern(speicher, _ERFOLGREICHE_MESSWERTE)  # noqa: SLF001
        werte = speicher.messungen_lesen("snr_marge_down_db", "0", "9999")
    assert werte == []


class _FakeZugriffMitDslite:
    hat_dsl = False

    def __init__(self, dslite_wert: bool | None) -> None:
        self._dslite_wert = dslite_wert

    def messwerte(self) -> FritzboxMesswerte:
        return _ERFOLGREICHE_MESSWERTE

    def dslite_aktiv(self) -> bool | None:
        return self._dslite_wert

    def online_monitor(self) -> dict[str, list[int]] | None:
        return None

    def wlan_statistik(self) -> dict[str, int] | None:
        return None

    def homeplug_geraete(self) -> int:
        return 0

    def homeplug_geraet_details(self, index: int) -> dict:
        return {}


def test_dslite_status_wird_einmalig_beim_threadstart_gespeichert(
    tmp_path: Path,
) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitDslite(False))
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("dslite_aktiv", "0", "9999")
    assert len(werte) == 1
    assert werte[0].wert == 0.0


def test_dslite_status_none_schreibt_keinen_messwert(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitDslite(None))
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("dslite_aktiv", "0", "9999")
    assert werte == []


def test_dslite_status_fehler_verhindert_threadstart_nicht(
    tmp_path: Path,
) -> None:
    class _FakeZugriffDsliteWirftFehler(_FakeZugriffMitDslite):
        def dslite_aktiv(self) -> bool | None:
            raise RuntimeError("simulierter DS-Lite-Abfragefehler")

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffDsliteWirftFehler(True))
    # Kein Crash, regulaerer Poll-Betrieb laeuft trotzdem an:
    _einen_durchlauf_ausfuehren(monitor, konfiguration)
    with Speicher(konfiguration.db_pfad) as sp:
        poll_erfolg_werte = [
            w for w in sp.messungen_lesen("poll_erfolg", "0", "9999")
            if w.quelle == "fritzbox"
        ]
    assert len(poll_erfolg_werte) >= 1


def test_herzschlag_bei_erfolgreichem_poll(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
    poll_erfolg_werte = [w for w in werte if w.quelle == "fritzbox"]
    assert len(poll_erfolg_werte) >= 1
    assert poll_erfolg_werte[-1].wert == 1.0


def test_herzschlag_bei_fehlgeschlagenem_poll(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerFehlschlag())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
    poll_erfolg_werte = [w for w in werte if w.quelle == "fritzbox"]
    assert len(poll_erfolg_werte) >= 1
    assert poll_erfolg_werte[-1].wert == 0.0


def test_unerwartete_exception_beendet_thread_nicht(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Ticket #66: eine nicht spezifisch behandelte Exception (z. B. ein roher
    # Verbindungsfehler unterhalb der fritzconnection-Abstraktion) darf den
    # Poll-Thread nicht beenden -- der Vorfall vom 2026-07-22 (Ticket #65)
    # zeigte, dass ein sterbender Thread lautlos die gesamte Ueberwachung
    # ausser Kraft setzt.
    monkeypatch.setattr(monitor_modul, "FRITZBOX_POLL_INTERVALL_S", 0.02)
    konfiguration = _konfiguration(tmp_path)
    fake = _FakeZugriffUnerwarteteExceptionDannErfolg()
    monitor = Monitor(konfiguration, fake)

    schleifen_thread = threading.Thread(
        target=monitor._fritzbox_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        erfolg_nach_fehlschlag_gesehen = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                werte = sp.messungen_lesen("poll_erfolg", "0", "9999")
            poll_erfolg_werte = [w for w in werte if w.quelle == "fritzbox"]
            werte_liste = [w.wert for w in poll_erfolg_werte]
            if 0.0 in werte_liste and 1.0 in werte_liste:
                erfolg_nach_fehlschlag_gesehen = True
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert erfolg_nach_fehlschlag_gesehen, (
        "Nach der unerwarteten Exception (poll_erfolg=0.0) kam kein"
        " erfolgreicher Poll (poll_erfolg=1.0) mehr durch -- der Thread ist"
        " vermutlich gestorben statt weiterzulaufen."
    )
    # Der Fake muss tatsaechlich mehrfach aufgerufen worden sein (nicht nur
    # einmal vor dem Thread-Tod).
    assert fake._aufrufe >= 2  # noqa: SLF001


class _FakeZugriffMitReconnect:
    """Liefert beim zweiten Aufruf einen Uptime-Ruecksprung (Reconnect)."""

    hat_dsl = False

    def __init__(self) -> None:
        self._aufrufe = 0

    def messwerte(self) -> FritzboxMesswerte:
        self._aufrufe += 1
        uptime = 1000 if self._aufrufe == 1 else 10
        return FritzboxMesswerte(
            wan=WanZustand(verbunden=True, uptime_s=uptime, externe_ip=None),
            dsl=DslZustand(status_up=None, rate_down_kbps=None, rate_up_kbps=None),
            fehler=DslFehlerzaehler(crc=None, fec=None),
            link_up=None,
        )

    def dslite_aktiv(self) -> bool | None:
        return None

    def ereignisprotokoll(self) -> list[str]:
        return []

    def provider_dns_server(self) -> str | None:
        return None

    def online_monitor(self) -> dict[str, list[int]] | None:
        return None

    def wlan_statistik(self) -> dict[str, int] | None:
        return None

    def homeplug_geraete(self) -> int:
        return 0

    def homeplug_geraet_details(self, index: int) -> dict:
        return {}


class _FakeZugriffMitMehrerenGleichzeitigenEreignissen(_FakeZugriffMitReconnect):
    """Erzeugt beim zweiten Poll GLEICHZEITIG einen WAN-Uptime-Ruecksprung
    (Reconnect) UND einen Geraete-Uptime-Ruecksprung (Geraet-Neustart) --
    real reproduziert bei einem echten FritzBox-Neustart (Ticket #143,
    2026-07-28: ein Poll nach einem Neustart lieferte fuenf gleichzeitige
    Ereignisse: reconnect, drei resync, geraet_neustart)."""

    def messwerte(self) -> FritzboxMesswerte:
        basis = super().messwerte()
        geraete_uptime = 1000 if self._aufrufe == 1 else 10
        return FritzboxMesswerte(
            wan=basis.wan,
            dsl=basis.dsl,
            fehler=basis.fehler,
            link_up=basis.link_up,
            geraete_uptime_s=geraete_uptime,
        )


def test_ereignis_fehlschlag_blockiert_nicht_die_nachfolgenden_ereignisse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Regressionstest Ticket #143: real reproduziert (gemeinsamer Test mit
    Joerg am 2026-07-28) erschien ein Geraet-Neustart-Ereignis im
    Zeitstrahl-Diagramm und im HTML-Bericht (beide datenbankbasiert)
    korrekt, aber NICHT im textuellen Live-Ereignis-Log (In-Memory-Pfad
    ueber den bei_ereignis-Callback). Root Cause: eine unbehandelte
    Exception beim Speichern EINES von mehreren gleichzeitigen Ereignissen
    brach die gesamte Verarbeitungsschleife ab -- nachfolgende Ereignisse
    desselben Polls erreichten den Live-Log-Callback nie, obwohl sie
    (falls das fehlgeschlagene Ereignis nicht das erste in der Liste war)
    durchaus noch in die Datenbank geschrieben worden waeren.

    Dieser Test erzwingt genau diesen Fall: das ERSTE von mehreren
    gleichzeitigen Ereignissen (RECONNECT, da _pruefe_reconnect als erstes
    in FritzboxEreignisPruefer.pruefe() aufgerufen wird) schlaegt beim
    Speichern fehl -- das NACHFOLGENDE Ereignis (GERAET_NEUSTART) muss
    trotzdem den bei_ereignis-Callback erreichen.
    """
    monkeypatch.setattr(monitor_modul, "FRITZBOX_POLL_INTERVALL_S", 0.02)
    konfiguration = _konfiguration(tmp_path)

    urspruengliches_schreiben = Speicher.ereignis_schreiben
    fehlschlag_ausgeloest = False

    def _schreiben_erster_versuch_schlaegt_fehl(
        self: Speicher,
        typ: EreignisTyp,
        details: dict | None = None,
        ts: str | None = None,
    ) -> None:
        nonlocal fehlschlag_ausgeloest
        if typ == EreignisTyp.RECONNECT and not fehlschlag_ausgeloest:
            fehlschlag_ausgeloest = True
            raise sqlite3.OperationalError("database is locked")
        urspruengliches_schreiben(self, typ, details, ts)

    monkeypatch.setattr(
        Speicher, "ereignis_schreiben", _schreiben_erster_versuch_schlaegt_fehl
    )

    gemeldete_typen: list[EreignisTyp] = []
    monitor = Monitor(
        konfiguration,
        _FakeZugriffMitMehrerenGleichzeitigenEreignissen(),
        bei_ereignis=gemeldete_typen.append,
    )
    schleifen_thread = threading.Thread(
        target=monitor._fritzbox_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        while time.monotonic() < ablauf:
            if EreignisTyp.GERAET_NEUSTART in gemeldete_typen:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert fehlschlag_ausgeloest, "Test-Setup fehlerhaft: kein RECONNECT ausgeloest"
    assert EreignisTyp.GERAET_NEUSTART in gemeldete_typen, (
        "GERAET_NEUSTART erreichte den Live-Log-Callback nicht, obwohl das "
        "vorherige RECONNECT-Ereignis beim Speichern fehlschlug -- die "
        "Verarbeitungsschleife muss auch nach einem Fehlschlag mit den "
        "naechsten Ereignissen desselben Polls weitermachen."
    )
    # Auch in der Datenbank: das fehlgeschlagene RECONNECT wurde NICHT
    # gespeichert (erwartetes Verhalten, kein Teil dieses Bugs), aber
    # GERAET_NEUSTART sehr wohl.
    with Speicher(konfiguration.db_pfad) as speicher:
        ereignisse = speicher.ereignisse_lesen("0", "9999")
    assert any(e.typ == EreignisTyp.GERAET_NEUSTART for e in ereignisse)


def test_stoerungsverdacht_entsteht_auch_ohne_aktive_sitzung(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Vor der Neuausrichtung war der automatische Stoerungsverdacht an eine
    # aktive Sitzung (Anwendungs-Marker) gebunden. Die Leitungsueberwachung
    # ist jetzt die durchgehende Primaerfunktion (Docs/KONZEPT.md §5.4) --
    # ein Reconnect muss auch OHNE laufenden Anwendungs-Marker sofort einen
    # automatischen Verdacht (STOERUNG_VERMUTET) ausloesen.
    monkeypatch.setattr(monitor_modul, "FRITZBOX_POLL_INTERVALL_S", 0.02)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitReconnect())
    assert not monitor._sitzung.aktiv  # noqa: SLF001 - keine Sitzung gestartet

    schleifen_thread = threading.Thread(
        target=monitor._fritzbox_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                ereignisse = sp.ereignisse_lesen("0", "9999")
            if any(e.typ == EreignisTyp.STOERUNG_VERMUTET for e in ereignisse):
                gefunden = True
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)
    assert gefunden, "Kein STOERUNG_VERMUTET-Ereignis ohne aktive Sitzung entstanden"


def test_anwendungs_marker_thread_startet_nicht_im_modus_aus(
    tmp_path: Path,
) -> None:
    # Der Anwendungs-Marker (§5.3, Modus seit Ticket #109) ist optional: im
    # Modus AUS darf kein dritter Thread entstehen -- die durchgehende
    # Leitungsueberwachung (FritzBox/Ping) laeuft unabhaengig davon.
    ohne_anwendung = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUS,
    )
    monitor = Monitor(ohne_anwendung, _FakeZugriffImmerErfolgreich())
    try:
        monitor.starten()
        namen = {t.name for t in monitor._threads}  # noqa: SLF001
        assert namen == {"fritzbox", "ping", "fritzboxlog", "system", "zeitabgleich"}
    finally:
        monitor.stoppen()


def test_anwendungs_marker_thread_startet_im_modus_manuell(
    tmp_path: Path,
) -> None:
    mit_anwendung = _konfiguration(tmp_path)
    monitor = Monitor(mit_anwendung, _FakeZugriffImmerErfolgreich())
    try:
        monitor.starten()
        namen = {t.name for t in monitor._threads}  # noqa: SLF001
        assert namen == {
            "fritzbox", "ping", "fritzboxlog", "system", "zeitabgleich",
            "anwendungsmarker",
        }
    finally:
        monitor.stoppen()


def test_anwendungs_marker_status_widerspiegelt_sitzungszustand(
    tmp_path: Path,
) -> None:
    # Ticket #113: die GUI-Statusanzeige fragt anwendungs_marker_status()
    # ab -- muss den threadsicheren Sitzungszustand korrekt widerspiegeln,
    # ohne einen zusaetzlichen tasklist-Aufruf auszuloesen.
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    assert monitor.anwendungs_marker_status() is False
    monitor._sitzung.sitzung_id = 1  # noqa: SLF001
    assert monitor.anwendungs_marker_status() is True


def test_anwendungs_marker_thread_startet_im_modus_automatisch(
    tmp_path: Path,
) -> None:
    # Ticket #109/#116: der Modus AUTOMATISCH startet den echten
    # Erkennungs-Thread. In dieser Testumgebung liegt kein Vordergrund-
    # fenster mit passender Netzwerkverbindung vor (kein interaktiver
    # Desktop), daher bleibt die Sitzung erwartungsgemaess inaktiv --
    # dieser Test prueft nur den Thread-Start selbst, kein Absturz.
    automatisch = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUTOMATISCH,
    )
    monitor = Monitor(automatisch, _FakeZugriffImmerErfolgreich())
    try:
        monitor.starten()
        namen = {t.name for t in monitor._threads}  # noqa: SLF001
        assert namen == {
            "fritzbox", "ping", "fritzboxlog", "system", "zeitabgleich",
            "anwendungsmarker",
        }
        assert monitor._sitzung.sitzung_id is None  # noqa: SLF001
    finally:
        monitor.stoppen()


# -- Vordergrundfenster-Ermittlung (Ticket #115, EPIC #108) -----------------


class _FakeUser32:
    """Gemockte user32-Aufrufe fuer vordergrund_prozess_ermitteln()."""

    def __init__(self, hwnd: int, pid: int) -> None:
        self._hwnd = hwnd
        self._pid = pid

    def GetForegroundWindow(self) -> int:  # noqa: N802 - WinAPI-Name
        return self._hwnd

    def GetWindowThreadProcessId(self, hwnd: int, pid_out: object) -> int:  # noqa: N802
        pid_out._obj.value = self._pid  # type: ignore[attr-defined]
        return 1


class _FakeKernel32:
    """Gemockte kernel32-Aufrufe fuer vordergrund_prozess_ermitteln()."""

    def __init__(
        self, handle: int, bildpfad: str = r"C:\Spiele\Beispielspiel.exe"
    ) -> None:
        self._handle = handle
        self._bildpfad = bildpfad
        self.geschlossen_mit: list[int] = []

    def OpenProcess(self, zugriff: int, vererben: bool, pid: int) -> int:  # noqa: N802
        return self._handle

    def QueryFullProcessImageNameW(  # noqa: N802
        self, handle: int, flags: int, puffer: object, groesse: object
    ) -> int:
        if not self._handle:
            return 0
        puffer.value = self._bildpfad  # type: ignore[attr-defined]
        return 1

    def CloseHandle(self, handle: int) -> int:  # noqa: N802
        self.geschlossen_mit.append(handle)
        return 1


def test_vordergrund_prozess_ermitteln_liefert_dateinamen(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "user32", _FakeUser32(hwnd=42, pid=1234)
    )
    fake_kernel32 = _FakeKernel32(handle=99)
    monkeypatch.setattr(monitor_modul.ctypes.windll, "kernel32", fake_kernel32)
    ergebnis = vordergrund_prozess_ermitteln(eigene_pid=1)
    assert ergebnis == "Beispielspiel.exe"
    assert fake_kernel32.geschlossen_mit == [99]


def test_vordergrund_prozess_ermitteln_schliesst_eigenes_programm_aus(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "user32", _FakeUser32(hwnd=42, pid=1234)
    )
    ergebnis = vordergrund_prozess_ermitteln(eigene_pid=1234)
    assert ergebnis is None


def test_vordergrund_prozess_ermitteln_kein_vordergrundfenster(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "user32", _FakeUser32(hwnd=0, pid=0)
    )
    ergebnis = vordergrund_prozess_ermitteln(eigene_pid=1)
    assert ergebnis is None


def test_vordergrund_prozess_ermitteln_openprocess_fehlschlag(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "user32", _FakeUser32(hwnd=42, pid=1234)
    )
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "kernel32", _FakeKernel32(handle=0)
    )
    ergebnis = vordergrund_prozess_ermitteln(eigene_pid=1)
    assert ergebnis is None


def test_vordergrund_prozess_pid_und_name_liefert_beides(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "user32", _FakeUser32(hwnd=42, pid=1234)
    )
    monkeypatch.setattr(
        monitor_modul.ctypes.windll, "kernel32", _FakeKernel32(handle=99)
    )
    ergebnis = vordergrund_prozess_pid_und_name(eigene_pid=1)
    assert ergebnis == (1234, "Beispielspiel.exe")


# -- Automatische Erkennung: Zusammenfuehrung Fokus+Verbindung (Ticket #116) -


def test_automatisch_erkanntes_programm_bei_uebereinstimmung(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul,
        "vordergrund_prozess_pid_und_name",
        lambda eigene_pid=None: (1234, "Spiel.exe"),
    )
    monkeypatch.setattr(
        monitor_modul,
        "prozess_hat_aktive_netzwerkverbindung",
        lambda pid: True,
    )
    assert _automatisch_erkanntes_programm() == "Spiel.exe"


def test_automatisch_erkanntes_programm_ohne_netzwerkverbindung(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Vordergrundprogramm ohne aktive Verbindung -- bewusst konservativ,
    # kein automatischer Marker (Gebot "Fakten").
    monkeypatch.setattr(
        monitor_modul,
        "vordergrund_prozess_pid_und_name",
        lambda eigene_pid=None: (1234, "Texteditor.exe"),
    )
    monkeypatch.setattr(
        monitor_modul,
        "prozess_hat_aktive_netzwerkverbindung",
        lambda pid: False,
    )
    assert _automatisch_erkanntes_programm() is None


def test_automatisch_erkanntes_programm_kein_vordergrundfenster(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul, "vordergrund_prozess_pid_und_name", lambda eigene_pid=None: None
    )
    assert _automatisch_erkanntes_programm() is None


def test_automatisch_erkanntes_programm_verbindungspruefung_nicht_feststellbar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # None (nicht feststellbar) wird wie "keine Verbindung" behandelt --
    # positive Evidenz noetig, nicht nur Fehlen eines Gegenbeweises.
    monkeypatch.setattr(
        monitor_modul,
        "vordergrund_prozess_pid_und_name",
        lambda eigene_pid=None: (1234, "Spiel.exe"),
    )
    monkeypatch.setattr(
        monitor_modul, "prozess_hat_aktive_netzwerkverbindung", lambda pid: None
    )
    assert _automatisch_erkanntes_programm() is None


class _AutomatikErkennungsSequenz:
    """Liefert bei jedem Aufruf das naechste Element einer vorgegebenen
    Erkennungsfolge -- fuer die Hysterese-/Sitzungswechsel-Tests der
    kompletten Automatik-Schleife."""

    def __init__(self, folge: list[str | None]) -> None:
        self._folge = iter(folge)
        self._letztes: str | None = None

    def __call__(self, eigene_pid: int | None = None) -> str | None:
        with contextlib.suppress(StopIteration):
            self._letztes = next(self._folge)
        return self._letztes


def test_anwendungs_schleife_automatisch_startet_sitzung_nach_hysterese(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "ANWENDUNG_POLL_INTERVALL_S", 0.02)
    folge = _AutomatikErkennungsSequenz(
        ["Spiel.exe"] * (ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS + 2)
    )
    monkeypatch.setattr(monitor_modul, "_automatisch_erkanntes_programm", folge)
    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUTOMATISCH,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    schleifen_thread = threading.Thread(
        target=monitor._anwendungs_schleife_automatisch, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        while time.monotonic() < ablauf:
            if monitor.anwendungs_marker_status():
                break
            time.sleep(_WARTE_INTERVALL_S)
        assert monitor.anwendungs_marker_status() is True
        assert monitor.anwendungs_marker_automatisch_erkannt() == "Spiel.exe"
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)


def test_anwendungs_schleife_automatisch_kurzer_fokuswechsel_ohne_wirkung(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Akzeptanzkriterium (c): ein einzelner abweichender Poll (kuerzer als
    # die Hysterese-Schwelle) darf die Sitzung nicht beenden.
    monkeypatch.setattr(monitor_modul, "ANWENDUNG_POLL_INTERVALL_S", 0.02)
    folge = _AutomatikErkennungsSequenz(
        ["Spiel.exe"] * (ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS + 1)
        + [None]  # ein einzelner Ausreisser
        + ["Spiel.exe"] * 5
    )
    monkeypatch.setattr(monitor_modul, "_automatisch_erkanntes_programm", folge)
    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUTOMATISCH,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    schleifen_thread = threading.Thread(
        target=monitor._anwendungs_schleife_automatisch, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        while time.monotonic() < ablauf:
            if monitor.anwendungs_marker_status():
                break
            time.sleep(_WARTE_INTERVALL_S)
        # Sitzung einmal gestartet -- weiter warten, bis der Ausreisser
        # durchgelaufen sein sollte, dann pruefen, dass sie durchgehend
        # aktiv blieb (keine Zwischen-Beendigung durch den Einzel-Poll).
        time.sleep(0.3)
        assert monitor.anwendungs_marker_status() is True
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)


def test_anwendungs_schleife_automatisch_wechselt_sitzung_bei_programmwechsel(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Akzeptanzkriterium (b): Fokuswechsel zwischen zwei netzwerkaktiven
    # Programmen wird als Sitzungswechsel abgebildet.
    monkeypatch.setattr(monitor_modul, "ANWENDUNG_POLL_INTERVALL_S", 0.02)
    n = ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS
    folge = _AutomatikErkennungsSequenz(
        ["SpielA.exe"] * (n + 1) + ["SpielB.exe"] * (n + 3)
    )
    monkeypatch.setattr(monitor_modul, "_automatisch_erkanntes_programm", folge)
    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUTOMATISCH,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    schleifen_thread = threading.Thread(
        target=monitor._anwendungs_schleife_automatisch, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        letzter_erkannter = None
        while time.monotonic() < ablauf:
            letzter_erkannter = monitor.anwendungs_marker_automatisch_erkannt()
            if letzter_erkannter == "SpielB.exe":
                break
            time.sleep(_WARTE_INTERVALL_S)
        assert letzter_erkannter == "SpielB.exe"
        assert monitor.anwendungs_marker_status() is True
        with Speicher(konfiguration.db_pfad) as sp:
            sitzungen = sp.sitzungen_lesen()
        # Zwei abgeschlossene/laufende Sitzungen: eine fuer SpielA (beendet),
        # eine fuer SpielB (noch laufend).
        assert len(sitzungen) == 2
        assert sitzungen[0].ende is not None
        assert sitzungen[1].ende is None
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)


def test_anwendungs_schleife_automatisch_erzeugt_keine_leitungs_ereignisse(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Regressionstest Akzeptanzkriterium (d): der automatische
    # Anwendungs-Marker beeinflusst korrelation.py::korrelieren() nicht --
    # strukturell bereits dadurch garantiert, dass korrelieren() nur
    # list[Ereignis] entgegennimmt (keine Sitzungsdaten in der Signatur).
    # Dieser Test belegt zusaetzlich empirisch: die Automatik-Schleife
    # schreibt selbst KEIN einziges Ereignis, nur Sitzungen.
    monkeypatch.setattr(monitor_modul, "ANWENDUNG_POLL_INTERVALL_S", 0.02)
    folge = _AutomatikErkennungsSequenz(
        ["Spiel.exe"] * (ANWENDUNG_AUTOMATISCH_HYSTERESE_POLLS + 3)
    )
    monkeypatch.setattr(monitor_modul, "_automatisch_erkanntes_programm", folge)
    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="",
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=AnwendungsMarkerModus.AUTOMATISCH,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    schleifen_thread = threading.Thread(
        target=monitor._anwendungs_schleife_automatisch, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        while time.monotonic() < ablauf:
            if monitor.anwendungs_marker_status():
                break
            time.sleep(_WARTE_INTERVALL_S)
        assert monitor.anwendungs_marker_status() is True
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        assert ereignisse == []
        # korrelieren() auf der (leeren) Ereignisliste liefert ein leeres
        # Verdikt -- korrelieren() nimmt ohnehin nur list[Ereignis]
        # entgegen, Sitzungsdaten koennen strukturell keinen Einfluss
        # nehmen; dieser Test belegt zusaetzlich empirisch, dass gar keine
        # Ereignisse entstehen.
        verdikt = korrelieren(ereignisse)
        assert verdikt.einzelverdikte == ()
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)


def test_tote_threads_werden_einmalig_geloggt(
    tmp_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    # Ticket #67: zweite Verteidigungslinie -- ein Thread, der trotz
    # robuster Exception-Behandlung (Ticket #66) haengen bleibt oder
    # unerwartet endet, muss wenigstens laut gemeldet werden.
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    def sofort_beendeter_thread() -> None:
        return None

    toter_thread = threading.Thread(
        target=sofort_beendeter_thread, name="test-toter-thread"
    )
    toter_thread.start()
    toter_thread.join()
    assert not toter_thread.is_alive()

    monitor._threads = [toter_thread]  # noqa: SLF001

    with caplog.at_level("ERROR"):
        monitor.tote_threads_melden(set())  # noqa: SLF001

    treffer = [r for r in caplog.records if "test-toter-thread" in r.message]
    assert len(treffer) == 1
    assert "unerwartet beendet" in treffer[0].message


def test_tote_threads_werden_nicht_mehrfach_geloggt(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    def sofort_beendeter_thread() -> None:
        return None

    toter_thread = threading.Thread(
        target=sofort_beendeter_thread, name="test-toter-thread-2"
    )
    toter_thread.start()
    toter_thread.join()
    monitor._threads = [toter_thread]  # noqa: SLF001

    bereits_gemeldet: set[str] = set()
    monitor.tote_threads_melden(bereits_gemeldet)  # noqa: SLF001
    assert "test-toter-thread-2" in bereits_gemeldet

    # Zweiter Aufruf mit demselben Set darf nichts erneut auffangen muessen
    # (Log-Spam-Schutz) -- pruefbar am Set-Zustand: bleibt unveraendert.
    vor_zweitem_aufruf = set(bereits_gemeldet)
    monitor.tote_threads_melden(bereits_gemeldet)  # noqa: SLF001
    assert bereits_gemeldet == vor_zweitem_aufruf


def test_tote_threads_melden_gibt_neu_erkannte_namen_zurueck(
    tmp_path: Path,
) -> None:
    # Ticket #65: der Rueckgabewert erlaubt es Aufrufern (z. B. der GUI),
    # gezielt auf den Tod EINES bestimmten Threads (hier "fritzbox") zu
    # reagieren, ohne den Log-Text parsen zu muessen.
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    def sofort_beendeter_thread() -> None:
        return None

    toter_thread = threading.Thread(
        target=sofort_beendeter_thread, name="fritzbox"
    )
    toter_thread.start()
    toter_thread.join()
    monitor._threads = [toter_thread]  # noqa: SLF001

    bereits_gemeldet: set[str] = set()
    neu_tot = monitor.tote_threads_melden(bereits_gemeldet)  # noqa: SLF001
    assert neu_tot == {"fritzbox"}

    # Zweiter Aufruf: derselbe Thread ist bereits bekannt, daher NICHT
    # erneut in der Rueckgabe (nur wirklich NEU erkannte Namen).
    neu_tot_zweiter_aufruf = monitor.tote_threads_melden(  # noqa: SLF001
        bereits_gemeldet
    )
    assert neu_tot_zweiter_aufruf == set()


def test_lebender_thread_wird_nicht_gemeldet(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    stop_event = threading.Event()
    lebender_thread = threading.Thread(
        target=stop_event.wait, name="test-lebender-thread"
    )
    lebender_thread.start()
    try:
        monitor._threads = [lebender_thread]  # noqa: SLF001
        bereits_gemeldet: set[str] = set()
        monitor.tote_threads_melden(bereits_gemeldet)  # noqa: SLF001
        assert bereits_gemeldet == set()
    finally:
        stop_event.set()
        lebender_thread.join(timeout=5)


# -- FritzBox-Ereignisprotokoll (Ticket #71) ---------------------------------


def test_neue_logzeilen_ohne_bekannte_liefert_alles() -> None:
    aktuelle = ["Zeile 3", "Zeile 2", "Zeile 1"]
    assert _neue_logzeilen(aktuelle, None) == aktuelle


def test_neue_logzeilen_liefert_nur_neue() -> None:
    # neueste-zuerst, wie das reale FritzBox-Log
    aktuelle = ["Zeile 4 neu", "Zeile 3", "Zeile 2", "Zeile 1"]
    assert _neue_logzeilen(aktuelle, "Zeile 3") == ["Zeile 4 neu"]


def test_neue_logzeilen_ohne_neue_liefert_leer() -> None:
    aktuelle = ["Zeile 3", "Zeile 2", "Zeile 1"]
    assert _neue_logzeilen(aktuelle, "Zeile 3") == []


def test_neue_logzeilen_bekannte_herausgefallen_liefert_alles() -> None:
    # Die zuletzt bekannte Zeile ist nicht mehr im (begrenzten) Log der Box
    # enthalten -- alles als neu behandeln statt Zeilen zu verlieren.
    aktuelle = ["Zeile 9", "Zeile 8"]
    assert _neue_logzeilen(aktuelle, "Zeile 1 (laengst verschwunden)") == aktuelle


def test_neue_logzeilen_leeres_log() -> None:
    assert _neue_logzeilen([], "irgendwas") == []


class _FakeZugriffMitWachsendemLog:
    hat_dsl = False

    def __init__(self, log_versionen: list[list[str]]) -> None:
        self._log_versionen = log_versionen
        self._aufrufe = 0

    def messwerte(self) -> FritzboxMesswerte:
        return _ERFOLGREICHE_MESSWERTE

    def dslite_aktiv(self) -> bool | None:
        return None

    def ereignisprotokoll(self) -> list[str]:
        index = min(self._aufrufe, len(self._log_versionen) - 1)
        self._aufrufe += 1
        return self._log_versionen[index]


def test_log_schleife_speichert_nur_neue_zeile_keine_duplikate(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Akzeptanzkriterium Ticket #71: Fake liefert erst 3 Zeilen, dann
    # dieselben 3 plus 1 neue -- nur die neue Zeile darf gespeichert werden.
    monkeypatch.setattr(monitor_modul, "LOG_POLL_INTERVALL_S", 0.02)
    konfiguration = _konfiguration(tmp_path)
    log_alt = ["Zeile C", "Zeile B", "Zeile A"]
    log_neu = ["Zeile D neu", "Zeile C", "Zeile B", "Zeile A"]
    fake = _FakeZugriffMitWachsendemLog([log_alt, log_alt, log_neu, log_neu])
    monitor = Monitor(konfiguration, fake)

    schleifen_thread = threading.Thread(
        target=monitor._log_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        texte: list[str] = []
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                ereignisse = sp.ereignisse_lesen("0", "9999")
            log_ereignisse = [e for e in ereignisse if e.typ == EreignisTyp.LOG_ZEILE]
            texte = [str(e.details["text"]) for e in log_ereignisse]
            if "Zeile D neu" in texte:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    # Alle drei urspruenglichen Zeilen genau einmal, die neue Zeile genau
    # einmal -- keine Duplikate trotz mehrfachem Poll mit unveraendertem Log.
    assert sorted(texte) == sorted(["Zeile A", "Zeile B", "Zeile C", "Zeile D neu"])
    assert texte.count("Zeile A") == 1


def test_log_schleife_fehler_beendet_thread_nicht(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "LOG_POLL_INTERVALL_S", 0.02)

    class _FakeZugriffLogWirftDannErfolg:
        hat_dsl = False

        def __init__(self) -> None:
            self._aufrufe = 0

        def messwerte(self) -> FritzboxMesswerte:
            return _ERFOLGREICHE_MESSWERTE

        def dslite_aktiv(self) -> bool | None:
            return None

        def ereignisprotokoll(self) -> list[str]:
            self._aufrufe += 1
            if self._aufrufe == 1:
                raise RuntimeError("simulierter Log-Abfragefehler")
            return ["Zeile nach Fehler"]

    konfiguration = _konfiguration(tmp_path)
    fake = _FakeZugriffLogWirftDannErfolg()
    monitor = Monitor(konfiguration, fake)

    schleifen_thread = threading.Thread(
        target=monitor._log_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                ereignisse = sp.ereignisse_lesen("0", "9999")
            if any(
                e.typ == EreignisTyp.LOG_ZEILE
                and e.details.get("text") == "Zeile nach Fehler"
                for e in ereignisse
            ):
                gefunden = True
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert gefunden, "Log-Thread lief nach Fehler nicht weiter"


# -- System-Poll-Kanal: NIC-Discard-Zaehler (Ticket #72) ---------------------


class _FakeCompletedProcess:
    def __init__(self, stdout: bytes) -> None:
        self.stdout = stdout


def test_nic_discards_lesen_parst_json(monkeypatch: pytest.MonkeyPatch) -> None:
    # Format wie real auf dem Windows-Testrechner verifiziert
    # (Get-NetAdapterStatistics | ... | ConvertTo-Json).
    ausgabe = (
        b'{\r\n  "ReceivedDiscardedPackets":  3,\r\n'
        b'  "OutboundDiscardedPackets":  7\r\n}\r\n'
    )
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _nic_discards_lesen() == (3.0, 7.0)


def test_nic_discards_lesen_ohne_ausgabe_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b""),
    )
    assert _nic_discards_lesen() is None


def test_nic_discards_lesen_kaputtes_json_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"kein json"),
    )
    assert _nic_discards_lesen() is None


def test_nic_discards_lesen_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=15)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _nic_discards_lesen() is None


# -- Netzwerkverbindungs-Vorhandensein pro Prozess (Ticket #114) ------------


def test_prozess_hat_aktive_netzwerkverbindung_true(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"3\r\n"),
    )
    assert prozess_hat_aktive_netzwerkverbindung(1234) is True


def test_prozess_hat_aktive_netzwerkverbindung_false(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"0\r\n"),
    )
    assert prozess_hat_aktive_netzwerkverbindung(1234) is False


def test_prozess_hat_aktive_netzwerkverbindung_leere_ausgabe_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b""),
    )
    assert prozess_hat_aktive_netzwerkverbindung(1234) is None


def test_prozess_hat_aktive_netzwerkverbindung_unerwartete_ausgabe_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"Fehler: irgendwas"),
    )
    assert prozess_hat_aktive_netzwerkverbindung(1234) is None


def test_prozess_hat_aktive_netzwerkverbindung_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=15)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert prozess_hat_aktive_netzwerkverbindung(1234) is None


def test_prozess_hat_aktive_netzwerkverbindung_real_gegen_diesen_prozess() -> None:
    # Echter Systemtest (kein Mock): das eigene Test-Interpreter-Programm
    # hat garantiert keine aufgebaute TCP-Verbindung unter einer erfundenen
    # PID -- belegt, dass der reale PowerShell-Aufruf funktioniert und
    # False (nicht None/Fehler) fuer eine PID ohne Verbindungen liefert.
    assert prozess_hat_aktive_netzwerkverbindung(999999) is False


def test_system_schleife_speichert_delta_bei_anstieg(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Akzeptanzkriterium Ticket #72: zwei Durchlaeufe mit steigenden Werten
    # -> ein Messwert wird geschrieben (Delta-Bildung).
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    werte_folge = iter([(2.0, 5.0), (5.0, 9.0), (5.0, 9.0)])
    monkeypatch.setattr(
        monitor_modul, "_nic_discards_lesen", lambda: next(werte_folge, (5.0, 9.0))
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        rx_werte: list[float] = []
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                werte = sp.messungen_lesen("nic_rx_discards_delta", "0", "9999")
            rx_werte = [w.wert for w in werte]
            if rx_werte:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert rx_werte == [3.0]  # 5.0 - 2.0 aus dem zweiten Durchlauf


# -- WLAN-Signalqualitaet am PC (Ticket #73) ---------------------------------


def test_wlan_signal_lesen_deutsch(monkeypatch: pytest.MonkeyPatch) -> None:
    # Nachgebildet aus recherchierter realer netsh-Ausgabe (Signal wird in
    # deutscher wie englischer Lokalisierung nicht uebersetzt).
    ausgabe = (
        "\r\n    Name                   : WLAN\r\n"
        "    Beschreibung           : Intel(R) Wi-Fi 6\r\n"
        "    Status                 : Verbunden\r\n"
        "    SSID                   : Beispielnetz\r\n"
        "    Signal                 : 87%\r\n"
        "    Empfangsrate (MBit/s)  : 144,4\r\n"
    ).encode("cp850")
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _wlan_signal_lesen() == 87


def test_wlan_signal_lesen_englisch(monkeypatch: pytest.MonkeyPatch) -> None:
    ausgabe = (
        b"\r\n    Name                   : Wi-Fi\r\n"
        b"    State                  : connected\r\n"
        b"    SSID                   : ExampleNet\r\n"
        b"    Signal                 : 62%\r\n"
    )
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _wlan_signal_lesen() == 62


def test_wlan_signal_lesen_kein_interface_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Real auf dem Windows-Testrechner verifizierte Meldung ohne aktives
    # WLAN-Interface -- der erwartete NORMALFALL bei einer LAN-Verbindung,
    # kein Fehler.
    ausgabe = "Im System ist keine Drahtlosschnittstelle vorhanden.\r\n".encode(
        "cp850"
    )
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _wlan_signal_lesen() is None


def test_wlan_signal_lesen_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=15)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _wlan_signal_lesen() is None


def test_system_schleife_speichert_wlan_signal(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: 75)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        werte: list[float] = []
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                gefunden = sp.messungen_lesen("wlan_signal_pct", "0", "9999")
            werte = [w.wert for w in gefunden]
            if werte:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert werte and werte[0] == 75.0


def test_system_schleife_ohne_wlan_speichert_keinen_messwert(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    # Kurze Wartezeit, damit mindestens ein Durchlauf sicher passiert ist,
    # dann pruefen, dass NICHTS geschrieben wurde (kein positives Ergebnis
    # abzuwarten -- daher hier ausnahmsweise ein kurzes festes Intervall
    # plus deterministische Nachpruefung statt Ergebnis-Polling).
    time.sleep(0.15)
    monitor._stop.set()  # noqa: SLF001
    schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)
    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("wlan_signal_pct", "0", "9999")
    assert werte == []


# -- TCP-Retransmit-Statistik (Ticket #75) -----------------------------------


def test_tcp_retransmits_lesen_deutsch(monkeypatch: pytest.MonkeyPatch) -> None:
    # Reale Ausgabe (gekuerzt) von "netsh interface ipv4 show tcpstats" auf
    # dem Windows-Testrechner -- WICHTIG: enthaelt zusaetzlich eine "Erstsynchronisier-
    # ungen"-Zeile mit demselben Wortstamm "Neuuebertragene", die NICHT
    # getroffen werden darf.
    ausgabe = (
        "TCP-Statistik\r\n"
        "------------------------------------------------------\r\n"
        "Eingehende Segmente:                            44601841\r\n"
        "Ausgehende Segmente:                           53947385\r\n"
        "Neu\xfcbertragene Segmente:                 42230\r\n"
        "Eingehende Fehler:                              0\r\n"
        "Neu\xfcbertragene Erstsynchronisierungen:               3242\r\n"
    ).encode("cp850")
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _tcp_retransmits_lesen() == 42230


def test_tcp_retransmits_lesen_englisch(monkeypatch: pytest.MonkeyPatch) -> None:
    ausgabe = (
        b"TCP Statistics for IPv4\r\n"
        b"Active Opens                        = 100\r\n"
        b"Segments Retransmitted              = 39657\r\n"
        b"Segments Retransmitted (Fastopen)    = 0\r\n"
    )
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _tcp_retransmits_lesen() == 39657


def test_tcp_retransmits_lesen_ohne_treffer_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"unerwartete Ausgabe"),
    )
    assert _tcp_retransmits_lesen() is None


def test_tcp_retransmits_lesen_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=15)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _tcp_retransmits_lesen() is None


def test_system_schleife_speichert_tcp_retransmit_delta(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    werte_folge = iter([100, 130, 130])
    monkeypatch.setattr(
        monitor_modul, "_tcp_retransmits_lesen", lambda: next(werte_folge, 130)
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        werte: list[float] = []
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                gefunden = sp.messungen_lesen("tcp_retransmits_delta", "0", "9999")
            werte = [w.wert for w in gefunden]
            if werte:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert werte == [30.0]  # 130 - 100 aus dem zweiten Durchlauf


# -- Windows-Ereignisprotokoll als Zweitquelle (Ticket #76) ------------------


def test_windows_netzwerk_events_lesen_parst_json_mit_record_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ausgabe = (
        '[{"RecordId":101,"Message":"Netzwerkstatus\xe4nderung ausgel\xf6st"},'
        '{"RecordId":102,"Message":"Verbindung wiederhergestellt"}]'
    ).encode("cp850")
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    events = _windows_netzwerk_events_lesen(0)
    assert events == [
        (101, "Netzwerkstatus\xe4nderung ausgel\xf6st"),
        (102, "Verbindung wiederhergestellt"),
    ]


def test_windows_netzwerk_events_lesen_einzelnes_objekt_ohne_array(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # ConvertTo-Json liefert bei genau einem Treffer ein einzelnes Objekt
    # statt eines Arrays mit einem Element -- PowerShell-Eigenheit.
    ausgabe = b'{"RecordId":42,"Message":"Einzelereignis"}'
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(ausgabe),
    )
    assert _windows_netzwerk_events_lesen(0) == [(42, "Einzelereignis")]


def test_windows_netzwerk_events_lesen_dedupliziert_ueber_record_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Ticket #95: Get-WinEvent liefert bei ueberlappenden StartTime-Fenstern
    # denselben Eintrag erneut zurueck (hier simuliert, indem der Fake
    # bewusst auch RecordId 101 <= seit_record_id im Rueckgabewert enthaelt,
    # wie es ein zu grosszuegiger Zeitfilter tun wuerde). Der Aufrufer filtert
    # bereits per Where-Object im PowerShell-Kommando; dieser Test bindet nur
    # das Python-seitige Parsing ab, das Kommando selbst wird unten geprueft.
    ausgabe = b'[{"RecordId":103,"Message":"Neues Ereignis"}]'
    aufgerufenes_kommando: list[str] = []

    def fake_run(befehl, **kw):
        aufgerufenes_kommando.append(befehl[-1])
        return _FakeCompletedProcess(ausgabe)

    monkeypatch.setattr(monitor_modul.subprocess, "run", fake_run)
    events = _windows_netzwerk_events_lesen(102)
    assert events == [(103, "Neues Ereignis")]
    assert "-gt 102" in aufgerufenes_kommando[0]


def test_windows_netzwerk_events_lesen_ohne_treffer_liefert_leer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Real auf dem Windows-Testrechner verifiziert: Get-WinEvent liefert bei keinem
    # Treffer im Zeitraum LEERE stdout (der Exit-Code ist zwar non-zero,
    # wird aber bewusst ignoriert -- kein Fehler, das ist der Normalfall).
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b""),
    )
    assert _windows_netzwerk_events_lesen(0) == []


def test_windows_netzwerk_events_lesen_ungueltiges_json_liefert_leer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"kein-json"),
    )
    assert _windows_netzwerk_events_lesen(0) == []


def test_windows_netzwerk_events_lesen_timeout_liefert_leer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=20)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _windows_netzwerk_events_lesen(0) == []


def test_system_schleife_speichert_windows_events_nach_intervall(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    # Intervall auf 0 setzen, damit der zeitbasierte Trigger beim ersten
    # Durchlauf sofort greift (deterministisch, kein Warten auf 120s).
    monkeypatch.setattr(monitor_modul, "WINDOWS_EVENT_POLL_INTERVALL_S", 0.0)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_tcp_retransmits_lesen", lambda: None)
    monkeypatch.setattr(
        monitor_modul,
        "_windows_netzwerk_events_lesen",
        lambda seit_record_id: [(1, "Testereignis A")],
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                ereignisse = sp.ereignisse_lesen("0", "9999")
            if any(
                e.typ == EreignisTyp.WINDOWS_NETZWERK_EVENT
                and e.details.get("text") == "Testereignis A"
                for e in ereignisse
            ):
                gefunden = True
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert gefunden


# -- DNS-Aufloesungszeit gegen Provider-/Referenz-Resolver (Ticket #77) ------


def test_dns_aufloesungszeit_ms_misst_plausible_dauer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Reine Laufzeitmessung um subprocess.run herum -- die simulierte
    # Verzoegerung im Fake beweist, dass tatsaechlich time.monotonic()
    # gemessen wird und nicht z. B. immer 0.0 zurueckkommt.
    def _verzoegerter_lauf(*a, **kw):
        time.sleep(0.05)
        return _FakeCompletedProcess(b"")

    monkeypatch.setattr(monitor_modul.subprocess, "run", _verzoegerter_lauf)
    dauer_ms = _dns_aufloesungszeit_ms("www.example.com", "1.1.1.1")
    assert dauer_ms is not None
    assert dauer_ms >= 40.0


def test_dns_aufloesungszeit_ms_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=10)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _dns_aufloesungszeit_ms("www.example.com", "1.1.1.1") is None


def test_dns_aufloesungszeit_ms_oserror_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_oserror(*a, **kw):
        raise OSError("nslookup.exe nicht gefunden")

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_oserror)
    assert _dns_aufloesungszeit_ms("www.example.com", "1.1.1.1") is None


def test_system_schleife_speichert_dns_aufloesungszeiten(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "WINDOWS_EVENT_POLL_INTERVALL_S", 999.0)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_tcp_retransmits_lesen", lambda: None)
    monkeypatch.setattr(
        monitor_modul, "_windows_netzwerk_events_lesen", lambda seit: []
    )

    class _FakeZugriffMitProviderDns(_FakeZugriffImmerErfolgreich):
        def provider_dns_server(self) -> str | None:
            return "217.237.150.205"

    aufrufe: list[tuple[str, str]] = []

    def _fake_dns_aufloesungszeit_ms(hostname: str, resolver_ip: str) -> float:
        aufrufe.append((hostname, resolver_ip))
        return 12.5

    monkeypatch.setattr(
        monitor_modul, "_dns_aufloesungszeit_ms", _fake_dns_aufloesungszeit_ms
    )

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitProviderDns())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        provider_gefunden = False
        referenz_gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                provider_werte = sp.messungen_lesen(
                    "dns_aufloesung_provider_ms", "0", "9999"
                )
                referenz_werte = sp.messungen_lesen(
                    "dns_aufloesung_referenz_ms", "0", "9999"
                )
            provider_gefunden = any(w.wert == 12.5 for w in provider_werte)
            referenz_gefunden = any(w.wert == 12.5 for w in referenz_werte)
            if provider_gefunden and referenz_gefunden:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert provider_gefunden
    assert referenz_gefunden
    assert ("www.example.com", "217.237.150.205") in aufrufe
    assert ("www.example.com", "1.1.1.1") in aufrufe


# -- Online-Monitor Durchsatz/QoS (Ticket #78) -------------------------------


def test_fritzbox_schleife_speichert_nur_letzten_wert_je_zeitreihe(
    tmp_path: Path,
) -> None:
    class _FakeZugriffMitOnlineMonitor(_FakeZugriffImmerErfolgreich):
        def online_monitor(self) -> dict[str, list[int]] | None:
            return {
                "Newds_current_bps": [111, 222, 333],
                "Newus_current_bps": [444, 555, 666],
                "Newprio_realtime_bps": [7, 8, 9],
                "Newprio_high_bps": [0, 0, 0],
                "Newprio_default_bps": [1, 2, 3],
                "Newprio_low_bps": [4, 5, 6],
            }

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitOnlineMonitor())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        down = sp.messungen_lesen("durchsatz_down_bps", "0", "9999")
        up = sp.messungen_lesen("durchsatz_up_bps", "0", "9999")
        prio = sp.messungen_lesen("prio_realtime_bps", "0", "9999")

    assert len(down) == 1
    assert down[0].wert == 333.0
    assert len(up) == 1
    assert up[0].wert == 666.0
    assert len(prio) == 1
    assert prio[0].wert == 9.0


def test_fritzbox_schleife_online_monitor_none_speichert_nichts(
    tmp_path: Path,
) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        down = sp.messungen_lesen("durchsatz_down_bps", "0", "9999")
    assert down == []


def test_fritzbox_schleife_online_monitor_fehler_stoert_hauptpoll_nicht(
    tmp_path: Path,
) -> None:
    class _FakeZugriffOnlineMonitorWirftFehler(_FakeZugriffImmerErfolgreich):
        def online_monitor(self) -> dict[str, list[int]] | None:
            raise RuntimeError("simulierter Online-Monitor-Fehler")

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffOnlineMonitorWirftFehler())
    # Kein Crash, poll_erfolg wird trotzdem geschrieben:
    _einen_durchlauf_ausfuehren(monitor, konfiguration)
    with Speicher(konfiguration.db_pfad) as sp:
        poll_erfolg_werte = [
            w
            for w in sp.messungen_lesen("poll_erfolg", "0", "9999")
            if w.quelle == "fritzbox"
        ]
    assert any(w.wert == 1.0 for w in poll_erfolg_werte)


# -- Ereignisgetriggerte Tiefenanalyse (Ticket #79) --------------------------


def test_tiefenanalyse_ausloesen_fuehrt_analyse_in_eigenem_thread_aus(
    tmp_path: Path,
) -> None:
    haupt_thread_id = threading.get_ident()
    analyse_thread_id: list[int] = []

    def analyse() -> dict[str, str | int | float]:
        analyse_thread_id.append(threading.get_ident())
        return {"status": "ausgeloest", "wert": 42}

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    monitor._tiefenanalyse_ausloesen("test-grund", analyse)  # noqa: SLF001

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    gefunden = None
    while time.monotonic() < ablauf:
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        treffer = [
            e for e in ereignisse if e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS
        ]
        if treffer:
            gefunden = treffer[0]
            break
        time.sleep(_WARTE_INTERVALL_S)

    assert gefunden is not None
    assert gefunden.details["grund"] == "test-grund"
    assert gefunden.details["status"] == "ausgeloest"
    assert gefunden.details["wert"] == 42
    assert len(analyse_thread_id) == 1
    assert analyse_thread_id[0] != haupt_thread_id


def test_tiefenanalyse_ausloesen_exception_crasht_aufrufer_nicht(
    tmp_path: Path,
) -> None:
    def analyse_wirft_fehler() -> dict[str, str | int | float]:
        raise RuntimeError("simulierter Analysefehler")

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    # Kein Crash im aufrufenden (Haupt-)Thread:
    monitor._tiefenanalyse_ausloesen("fehler-grund", analyse_wirft_fehler)  # noqa: SLF001

    # Kein TIEFENANALYSE_ERGEBNIS-Ereignis, da die Analysefunktion scheiterte:
    time.sleep(0.2)
    with Speicher(konfiguration.db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen("0", "9999")
    assert not any(
        e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS for e in ereignisse
    )


def test_tiefenanalyse_ausloesen_ist_ratenbegrenzt(tmp_path: Path) -> None:
    aufrufe: list[int] = []

    def analyse() -> dict[str, str | int | float]:
        aufrufe.append(1)
        return {"status": "ausgeloest"}

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    monitor._tiefenanalyse_ausloesen("erster-grund", analyse)  # noqa: SLF001
    monitor._tiefenanalyse_ausloesen("zweiter-grund", analyse)  # noqa: SLF001

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    while time.monotonic() < ablauf and len(aufrufe) < 1:
        time.sleep(_WARTE_INTERVALL_S)
    # Kurze Zusatzwartezeit, damit ein faelschlich zweiter Aufruf Zeit haette,
    # sich ebenfalls zu melden, bevor wir final pruefen.
    time.sleep(0.2)

    assert len(aufrufe) == 1


def test_tiefenanalyse_ausloesen_nach_ablauf_der_sperrfrist_erneut_moeglich(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "TIEFENANALYSE_RATE_LIMIT_S", 0.0)
    aufrufe: list[int] = []

    def analyse() -> dict[str, str | int | float]:
        aufrufe.append(1)
        return {"status": "ausgeloest"}

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    monitor._tiefenanalyse_ausloesen("erster-grund", analyse)  # noqa: SLF001
    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    while time.monotonic() < ablauf and len(aufrufe) < 1:
        time.sleep(_WARTE_INTERVALL_S)
    assert len(aufrufe) == 1

    monitor._tiefenanalyse_ausloesen("zweiter-grund", analyse)  # noqa: SLF001
    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    while time.monotonic() < ablauf and len(aufrufe) < 2:
        time.sleep(_WARTE_INTERVALL_S)
    assert len(aufrufe) == 2


@pytest.mark.parametrize(
    "ausloese_typ",
    [EreignisTyp.RESYNC, EreignisTyp.FEHLERBURST],
)
def test_resync_und_fehlerburst_loesen_stoerungsverdacht_aus(
    tmp_path: Path, ausloese_typ: EreignisTyp
) -> None:
    # Ticket #97: RESYNC und FEHLERBURST fehlten urspruenglich in
    # STOERUNGSVERDACHT_TYPEN, obwohl beide in KONZEPT.md §5.5 eigene
    # Verdikt-Zeilen besitzen -- ein Resync/Fehler-Burst ohne begleitenden
    # Reconnect erzeugte dadurch nie einen Vorfall.
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    with Speicher(konfiguration.db_pfad) as speicher:
        monitor._ereignis_speichern(  # noqa: SLF001
            speicher, ausloese_typ, {}
        )
        ereignisse = speicher.ereignisse_lesen("0", "9999")
    typen = [e.typ for e in ereignisse]
    assert ausloese_typ in typen
    assert EreignisTyp.STOERUNG_VERMUTET in typen


def test_stoerungsverdacht_loest_tiefenanalyse_aus(tmp_path: Path) -> None:
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    with Speicher(konfiguration.db_pfad) as speicher:
        monitor._ereignis_speichern(  # noqa: SLF001
            speicher, EreignisTyp.PING_VERLUST_WAN, {}
        )

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    gefunden = False
    while time.monotonic() < ablauf:
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        if any(
            e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS for e in ereignisse
        ):
            gefunden = True
            break
        time.sleep(_WARTE_INTERVALL_S)
    assert gefunden


# -- Pathping-Tiefenanalyse (Ticket #80) --------------------------------------

_PATHPING_AUSGABE_OHNE_ZIELVERLUST = (
    "\r\n"
    'Routenverfolgung zu "8.8.8.8" ueber maximal 30 Hops\r\n'
    "\r\n"
    "  0  192.168.178.34 \r\n"
    "  1  192.168.178.1 \r\n"
    "  2  62.155.240.213 \r\n"
    "  3  217.5.80.198 \r\n"
    "  4  72.14.202.10 \r\n"
    "  5  142.250.237.61 \r\n"
    "  6  209.85.244.219 \r\n"
    "  7  8.8.8.8 \r\n"
    "\r\n"
    "Berechnung der Statistiken dauert ca. 7 Sekunden...\r\n"
    "            Quelle zum Abs.  Knoten/Verbindung\r\n"
    "Abs. Zeit   Verl./Ges.=   %  Verl./Ges.=   %  Adresse\r\n"
    "  0                                           192.168.178.34 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  1    0ms     0/   4 =  0%     0/   4 =  0%  192.168.178.1 \r\n"
    "                                0/   4 =  0%   |\r\n"
    # Mittlerer Hop mit 100% Verlust -- ICMP-Ratenbegrenzung, DARF NICHT
    # als verlust_bis_ziel gewertet werden (Kerninterpretationsregel des
    # Tickets, real auf dem Windows-Testrechner so beobachtet).
    "  2  ---       4/   4 =100%     4/   4 =100%  62.155.240.213 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  3  ---       4/   4 =100%     4/   4 =100%  217.5.80.198 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  4    8ms     0/   4 =  0%     0/   4 =  0%  72.14.202.10 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  5    7ms     0/   4 =  0%     0/   4 =  0%  142.250.237.61 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  6  ---       4/   4 =100%     4/   4 =100%  209.85.244.219 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  7   10ms     0/   4 =  0%     0/   4 =  0%  8.8.8.8 \r\n"
).encode("cp850")

_PATHPING_AUSGABE_MIT_ZIELVERLUST = (
    "\r\n"
    'Routenverfolgung zu "8.8.8.8" ueber maximal 30 Hops\r\n'
    "\r\n"
    "  0  192.168.178.34 \r\n"
    "  1  192.168.178.1 \r\n"
    "  2  8.8.8.8 \r\n"
    "\r\n"
    "Berechnung der Statistiken dauert ca. 3 Sekunden...\r\n"
    "            Quelle zum Abs.  Knoten/Verbindung\r\n"
    "Abs. Zeit   Verl./Ges.=   %  Verl./Ges.=   %  Adresse\r\n"
    "  0                                           192.168.178.34 \r\n"
    "                                0/   4 =  0%   |\r\n"
    "  1    0ms     0/   4 =  0%     0/   4 =  0%  192.168.178.1 \r\n"
    "                                4/   4 =100%   |\r\n"
    "  2  ---       4/   4 =100%     4/   4 =100%  8.8.8.8 \r\n"
).encode("cp850")


def test_pathping_analyse_erkennt_verlust_nur_an_mittlerem_hop_als_kein_befund(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(_PATHPING_AUSGABE_OHNE_ZIELVERLUST),
    )
    ergebnis = _pathping_analyse("8.8.8.8")
    assert ergebnis == {"hops_gesamt": 7, "verlust_bis_ziel": False}


def test_pathping_analyse_erkennt_durchgaengigen_verlust_bis_ziel(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(_PATHPING_AUSGABE_MIT_ZIELVERLUST),
    )
    ergebnis = _pathping_analyse("8.8.8.8")
    assert ergebnis == {"hops_gesamt": 2, "verlust_bis_ziel": True}


def test_pathping_analyse_timeout_liefert_fehlerfeld(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=120)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    ergebnis = _pathping_analyse("8.8.8.8")
    assert "fehler" in ergebnis


def test_pathping_analyse_unerwartete_ausgabe_liefert_fehlerfeld(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(
            b"Der Zielsystemname konnte nicht aufgeloest werden."
        ),
    )
    ergebnis = _pathping_analyse("nicht.aufloesbar.invalid")
    assert "fehler" in ergebnis


def test_ping_verlust_wan_loest_pathping_analyse_mit_erstem_ziel_aus(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufgerufene_ziele: list[str] = []

    def _fake_pathping_analyse(ziel: str) -> dict[str, str | int | float]:
        aufgerufene_ziele.append(ziel)
        return {"hops_gesamt": 3, "verlust_bis_ziel": False}

    monkeypatch.setattr(monitor_modul, "_pathping_analyse", _fake_pathping_analyse)
    # STUN-Abfrage (Ticket #107) mocken -- kein echter Netzwerkzugriff im
    # Unit-Test.
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )

    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="Nichtvorhanden.exe",
        ping_ziele_wan=("8.8.8.8", "1.1.1.1"),
        datenverzeichnis=tmp_path,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    with Speicher(konfiguration.db_pfad) as speicher:
        monitor._ereignis_speichern(  # noqa: SLF001
            speicher, EreignisTyp.PING_VERLUST_WAN, {}
        )

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    gefunden = None
    while time.monotonic() < ablauf:
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        treffer = [
            e for e in ereignisse if e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS
        ]
        if treffer:
            gefunden = treffer[0]
            break
        time.sleep(_WARTE_INTERVALL_S)

    assert gefunden is not None
    assert gefunden.details["hops_gesamt"] == 3
    assert aufgerufene_ziele == ["8.8.8.8"]


# -- TCP-Port-Reachability (Ticket #81) ---------------------------------------


def test_tcp_port_erreichbar_true_bei_lauschendem_socket() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.bind(("127.0.0.1", 0))
    server.listen(1)
    host, port = server.getsockname()
    try:
        annehmer_thread = threading.Thread(target=server.accept, daemon=True)
        annehmer_thread.start()
        assert _tcp_port_erreichbar(host, port, timeout_s=2.0) is True
    finally:
        server.close()


def test_tcp_port_erreichbar_false_bei_verweigerter_verbindung() -> None:
    # Ein kurzzeitig gebundener, aber NICHT lauschender Socket garantiert
    # ein "Connection refused" auf localhost -- robuster als ein fest
    # angenommener freier Port (koennte je nach System belegt sein).
    platzhalter = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    platzhalter.bind(("127.0.0.1", 0))
    host, port = platzhalter.getsockname()
    platzhalter.close()  # niemand lauscht mehr auf diesem Port
    assert _tcp_port_erreichbar(host, port, timeout_s=2.0) is False


def test_tcp_port_erreichbar_none_bei_unaufloesbarem_hostname() -> None:
    ergebnis = _tcp_port_erreichbar(
        "nicht.aufloesbar.invalid", 80, timeout_s=2.0
    )
    assert ergebnis is None


# -- STUN-NAT-Typ-Erkennung (Ticket #107) -------------------------------


def _stun_erfolgs_antwort(transaktions_id: bytes) -> bytes:
    """Baut eine gueltige STUN-Binding-Success-Response mit
    XOR-MAPPED-ADDRESS fuer 203.0.113.9:51000 -- Test-Hilfsfunktion,
    unabhaengig von der Produktionslogik konstruiert (keine Verwendung
    von _xor_mapped_address_dekodieren, damit der Test die Kodierung
    nicht gegen sich selbst prueft)."""
    cookie = 0x2112A442
    cookie_bytes = cookie.to_bytes(4, "big")
    ip_bytes = bytes([203, 0, 113, 9])
    port = 51000
    xor_port = (port ^ int.from_bytes(cookie_bytes[0:2], "big")).to_bytes(2, "big")
    xor_schluessel = cookie_bytes + transaktions_id
    xor_ip = bytes(b ^ k for b, k in zip(ip_bytes, xor_schluessel[0:4], strict=True))
    attribut_wert = b"\x00\x01" + xor_port + xor_ip
    attribut = (
        (0x0020).to_bytes(2, "big")
        + len(attribut_wert).to_bytes(2, "big")
        + attribut_wert
    )
    nachricht_ohne_header_laenge = len(attribut)
    return (
        b"\x01\x01"
        + nachricht_ohne_header_laenge.to_bytes(2, "big")
        + cookie_bytes
        + transaktions_id
        + attribut
    )


def test_stun_bindung_abfragen_erfolg_gegen_lokalen_server() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    host, port = server.getsockname()

    def _server_thread() -> None:
        anfrage, absender = server.recvfrom(64)
        transaktions_id = anfrage[8:20]
        server.sendto(_stun_erfolgs_antwort(transaktions_id), absender)

    thread = threading.Thread(target=_server_thread, daemon=True)
    thread.start()
    try:
        ergebnis = _stun_bindung_abfragen(host, port, timeout_s=3.0)
    finally:
        server.close()
    assert ergebnis == {
        "nat_oeffentliche_ip": "203.0.113.9",
        "nat_oeffentlicher_port": 51000,
    }


def test_stun_bindung_abfragen_timeout_liefert_fehlerfeld() -> None:
    # Kein Server lauscht auf diesem Port -- UDP hat kein "Connection
    # refused" wie TCP, daher testet dies den Timeout-Pfad direkt.
    platzhalter = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    platzhalter.bind(("127.0.0.1", 0))
    host, port = platzhalter.getsockname()
    platzhalter.close()
    ergebnis = _stun_bindung_abfragen(host, port, timeout_s=0.5)
    assert "fehler" in ergebnis


def test_stun_bindung_abfragen_unerwartete_antwort_liefert_fehlerfeld() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    host, port = server.getsockname()

    def _server_thread() -> None:
        _anfrage, absender = server.recvfrom(64)
        server.sendto(b"nicht-stun-konform", absender)

    thread = threading.Thread(target=_server_thread, daemon=True)
    thread.start()
    try:
        ergebnis = _stun_bindung_abfragen(host, port, timeout_s=3.0)
    finally:
        server.close()
    assert "fehler" in ergebnis
    assert "nat_oeffentliche_ip" not in ergebnis


def test_stun_bindung_abfragen_falsche_transaktions_id_liefert_fehlerfeld() -> None:
    server = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    server.bind(("127.0.0.1", 0))
    host, port = server.getsockname()

    def _server_thread() -> None:
        _anfrage, absender = server.recvfrom(64)
        # Antwort mit einer FALSCHEN (zufaelligen) Transaktions-ID, statt
        # die aus der Anfrage zu spiegeln -- muss abgelehnt werden, sonst
        # koennte eine Antwort auf eine andere/veraltete Anfrage
        # faelschlich akzeptiert werden.
        server.sendto(_stun_erfolgs_antwort(b"\x00" * 12), absender)

    thread = threading.Thread(target=_server_thread, daemon=True)
    thread.start()
    try:
        ergebnis = _stun_bindung_abfragen(host, port, timeout_s=3.0)
    finally:
        server.close()
    assert "fehler" in ergebnis


def test_pathping_und_port_analyse_ueberspringt_ohne_zielhost(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul,
        "_pathping_analyse",
        lambda ziel: {"hops_gesamt": 5, "verlust_bis_ziel": False},
    )
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )
    aufgerufen = []
    monkeypatch.setattr(
        monitor_modul,
        "_tcp_port_erreichbar",
        lambda *a, **kw: aufgerufen.append(1) or True,
    )
    ergebnis = _pathping_und_port_analyse("8.8.8.8", "", None)
    assert ergebnis == {
        "hops_gesamt": 5,
        "verlust_bis_ziel": False,
        "stun_fehler": "gemockt",
    }
    assert aufgerufen == []


def test_pathping_und_port_analyse_ergaenzt_port_erreichbar(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul,
        "_pathping_analyse",
        lambda ziel: {"hops_gesamt": 5, "verlust_bis_ziel": False},
    )
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )
    monkeypatch.setattr(
        monitor_modul, "_tcp_port_erreichbar", lambda host, port: False
    )
    ergebnis = _pathping_und_port_analyse("8.8.8.8", "example.com", 443)
    assert ergebnis["port_erreichbar"] == "false"
    assert ergebnis["hops_gesamt"] == 5


def test_pathping_und_port_analyse_unbekannt_bei_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul, "_pathping_analyse", lambda ziel: {"hops_gesamt": 1}
    )
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )
    monkeypatch.setattr(
        monitor_modul, "_tcp_port_erreichbar", lambda host, port: None
    )
    ergebnis = _pathping_und_port_analyse("8.8.8.8", "example.com", 443)
    assert ergebnis["port_erreichbar"] == "unbekannt"


def test_pathping_und_port_analyse_ergaenzt_stun_ergebnis_mit_praefix(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Akzeptanzkriterium (a): STUN-Erfolgsfall wird korrekt mit stun_-
    # Praefix in das Gesamtergebnis eingemischt.
    monkeypatch.setattr(
        monitor_modul, "_pathping_analyse", lambda ziel: {"hops_gesamt": 2}
    )
    monkeypatch.setattr(
        monitor_modul,
        "_stun_bindung_abfragen",
        lambda: {"nat_oeffentliche_ip": "203.0.113.7", "nat_oeffentlicher_port": 4500},
    )
    ergebnis = _pathping_und_port_analyse("8.8.8.8", "", None)
    assert ergebnis["stun_nat_oeffentliche_ip"] == "203.0.113.7"
    assert ergebnis["stun_nat_oeffentlicher_port"] == 4500
    assert ergebnis["hops_gesamt"] == 2


def test_ping_verlust_wan_ueberspringt_port_pruefung_ohne_konfigurierten_zielhost(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    port_aufrufe: list[tuple[str, int]] = []

    monkeypatch.setattr(
        monitor_modul,
        "_pathping_analyse",
        lambda ziel: {"hops_gesamt": 3, "verlust_bis_ziel": False},
    )
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )

    def _fake_tcp_port_erreichbar(host: str, port: int) -> bool | None:
        port_aufrufe.append((host, port))
        return True

    monkeypatch.setattr(
        monitor_modul, "_tcp_port_erreichbar", _fake_tcp_port_erreichbar
    )

    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="Nichtvorhanden.exe",
        ping_ziele_wan=("8.8.8.8",),
        datenverzeichnis=tmp_path,
        diagnose_zielhost="",
        diagnose_zielport=None,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    with Speicher(konfiguration.db_pfad) as speicher:
        monitor._ereignis_speichern(  # noqa: SLF001
            speicher, EreignisTyp.PING_VERLUST_WAN, {}
        )

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    gefunden = None
    while time.monotonic() < ablauf:
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        treffer = [
            e for e in ereignisse if e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS
        ]
        if treffer:
            gefunden = treffer[0]
            break
        time.sleep(_WARTE_INTERVALL_S)

    assert gefunden is not None
    assert "port_erreichbar" not in gefunden.details
    assert port_aufrufe == []


def test_ping_verlust_wan_mit_zielhost_ergaenzt_port_erreichbar(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        monitor_modul,
        "_pathping_analyse",
        lambda ziel: {"hops_gesamt": 3, "verlust_bis_ziel": False},
    )
    monkeypatch.setattr(
        monitor_modul, "_stun_bindung_abfragen", lambda: {"fehler": "gemockt"}
    )
    monkeypatch.setattr(
        monitor_modul, "_tcp_port_erreichbar", lambda host, port: False
    )

    konfiguration = Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="test",
        anwendungs_prozessname="Nichtvorhanden.exe",
        ping_ziele_wan=("8.8.8.8",),
        datenverzeichnis=tmp_path,
        diagnose_zielhost="example.com",
        diagnose_zielport=443,
    )
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())
    with Speicher(konfiguration.db_pfad) as speicher:
        monitor._ereignis_speichern(  # noqa: SLF001
            speicher, EreignisTyp.PING_VERLUST_WAN, {}
        )

    ablauf = time.monotonic() + _WARTE_TIMEOUT_S
    gefunden = None
    while time.monotonic() < ablauf:
        with Speicher(konfiguration.db_pfad) as sp:
            ereignisse = sp.ereignisse_lesen("0", "9999")
        treffer = [
            e for e in ereignisse if e.typ == EreignisTyp.TIEFENANALYSE_ERGEBNIS
        ]
        if treffer:
            gefunden = treffer[0]
            break
        time.sleep(_WARTE_INTERVALL_S)

    assert gefunden is not None
    assert gefunden.details["port_erreichbar"] == "false"


# -- WLAN-Paket-Delta (Ticket #82) --------------------------------------------


class _FakeZugriffMitWlanStatistik(_FakeZugriffImmerErfolgreich):
    def __init__(self, werte: list[dict[str, int] | None]) -> None:
        self._werte = list(werte)
        self._index = 0

    def wlan_statistik(self) -> dict[str, int] | None:
        wert = self._werte[min(self._index, len(self._werte) - 1)]
        self._index += 1
        return wert


def test_wlan_statistik_speichern_meldet_ruecksprung_von_aktiv_zu_ruhe(
    tmp_path: Path,
) -> None:
    # Erster Poll: Basiswert (kein Delta bildbar). Zweiter Poll: deutliches
    # Delta (aktive Uebertragung, weit ueber der Schwelle). Dritter Poll:
    # Delta faellt auf (nahezu) 0 -- genau der Uebergang, der laut Ticket
    # gemeldet werden soll.
    fake = _FakeZugriffMitWlanStatistik(
        [
            {"pakete_gesendet": 1000, "pakete_empfangen": 1000},
            {"pakete_gesendet": 2000, "pakete_empfangen": 2000},  # Delta 2000
            {"pakete_gesendet": 2001, "pakete_empfangen": 2001},  # Delta 2
        ]
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, fake)

    with Speicher(konfiguration.db_pfad) as speicher:
        pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
            speicher, None, None
        )
        assert delta is None  # erster Durchlauf: kein Delta bildbar
        pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
            speicher, pakete, delta
        )
        assert delta == 2000
        pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
            speicher, pakete, delta
        )
        assert delta == 2

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("wlan_pakete_delta", "0", "9999")
    assert len(werte) == 1
    assert werte[0].wert == 2.0


def test_wlan_statistik_speichern_meldet_nicht_bei_dauerhaft_idle(
    tmp_path: Path,
) -> None:
    # Kleine Deltas ueber mehrere Polls (z. B. gelegentliche Broadcast-
    # Pakete) duerfen NIEMALS als "Rueckgang" gemeldet werden -- es gab nie
    # eine aktive Uebertragung, von der man haette "zurueckfallen" koennen.
    fake = _FakeZugriffMitWlanStatistik(
        [
            {"pakete_gesendet": 1000, "pakete_empfangen": 1000},
            {"pakete_gesendet": 1002, "pakete_empfangen": 1002},
            {"pakete_gesendet": 1005, "pakete_empfangen": 1005},
            {"pakete_gesendet": 1006, "pakete_empfangen": 1006},
        ]
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, fake)

    with Speicher(konfiguration.db_pfad) as speicher:
        pakete, delta = None, None
        for _ in range(4):
            pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
                speicher, pakete, delta
            )

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("wlan_pakete_delta", "0", "9999")
    assert werte == []


def test_wlan_statistik_speichern_none_laesst_zustand_unveraendert(
    tmp_path: Path,
) -> None:
    fake = _FakeZugriffMitWlanStatistik([None])
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, fake)
    with Speicher(konfiguration.db_pfad) as speicher:
        pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
            speicher, 500, 100
        )
    assert pakete == 500
    assert delta == 100


def test_wlan_statistik_speichern_zaehler_ruecksprung_kein_delta(
    tmp_path: Path,
) -> None:
    # Geraete-Neustart: der kumulative Zaehler faellt zurueck -- kein
    # sinnvolles Delta bildbar, darf nicht als riesiger negativer Wert
    # interpretiert werden.
    fake = _FakeZugriffMitWlanStatistik(
        [{"pakete_gesendet": 10, "pakete_empfangen": 10}]
    )
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, fake)
    with Speicher(konfiguration.db_pfad) as speicher:
        pakete, delta = monitor._wlan_statistik_speichern(  # noqa: SLF001
            speicher, 100000, 5000
        )
    assert pakete == 20
    assert delta is None
    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("wlan_pakete_delta", "0", "9999")
    assert werte == []


# -- IPv6-vs-IPv4-Reachability-Vergleich (Ticket #84) -------------------------


def test_parse_ping_ausgabe_v6_erkennt_erfolgreiche_antwort() -> None:
    # Format wie real auf dem Windows-Testrechner verifiziert: IPv6-Antworten enthalten
    # KEIN TTL=-Feld (anders als IPv4) -- parse_ping_ausgabe() waere hier
    # blind, parse_ping_ausgabe_v6() ist deshalb eine eigenstaendige
    # Funktion.
    ausgabe = (
        "Ping wird ausgefuehrt fuer 2606:4700:4700::1111 mit 32 Bytes"
        " Daten:\r\n"
        "Antwort von 2606:4700:4700::1111: Zeit=14ms \r\n"
        "\r\n"
        "Ping-Statistik fuer 2606:4700:4700::1111:\r\n"
        "    Pakete: Gesendet = 1, Empfangen = 1, Verloren = 0\r\n"
        "    (0% Verlust),\r\n"
    )
    assert parse_ping_ausgabe_v6(ausgabe) == 14.0


def test_parse_ping_ausgabe_v6_erkennt_sehr_kurze_laufzeit() -> None:
    # Real verifiziert: bei <1ms zeigt Windows "Zeit<1ms" statt "Zeit=Xms".
    ausgabe = "Antwort von fe80::1%5: Zeit<1ms \r\n"
    assert parse_ping_ausgabe_v6(ausgabe) == 1.0


def test_parse_ping_ausgabe_v6_kein_ipv6_liefert_none() -> None:
    # Real verifiziert (Windows-Testrechner ohne globale IPv6-Konnektivitaet):
    # "PING: Fehler bei der Uebertragung. Allgemeiner Fehler." enthaelt
    # keinerlei Zeit=/Zeit<-Muster.
    ausgabe = (
        "Ping wird ausgefuehrt fuer 2606:4700:4700::1111 mit 32 Bytes"
        " Daten:\r\n"
        "PING: Fehler bei der Uebertragung. Allgemeiner Fehler. \r\n"
        "\r\n"
        "Ping-Statistik fuer 2606:4700:4700::1111:\r\n"
        "    Pakete: Gesendet = 1, Empfangen = 0, Verloren = 1\r\n"
        "    (100% Verlust),\r\n"
    )
    assert parse_ping_ausgabe_v6(ausgabe) is None


def test_parse_ping_ausgabe_v6_leere_ausgabe_liefert_none() -> None:
    assert parse_ping_ausgabe_v6("") is None


def test_ping_einmal_v6_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=2)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _ping_einmal_v6("2606:4700:4700::1111") is None


def test_ping_einmal_v6_ruft_ping_mit_dash6_auf(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    aufgerufene_kommandos: list[list[str]] = []

    def _fake_run(kommando, **kw):
        aufgerufene_kommandos.append(kommando)
        return _FakeCompletedProcess(b"Antwort von ::1: Zeit=1ms \r\n")

    monkeypatch.setattr(monitor_modul.subprocess, "run", _fake_run)
    ergebnis = _ping_einmal_v6("::1")
    assert ergebnis == 1.0
    assert "-6" in aufgerufene_kommandos[0]


def test_system_schleife_speichert_ping_v4_und_v6(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "WINDOWS_EVENT_POLL_INTERVALL_S", 999.0)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_tcp_retransmits_lesen", lambda: None)
    monkeypatch.setattr(
        monitor_modul, "_windows_netzwerk_events_lesen", lambda seit: []
    )
    monkeypatch.setattr(
        monitor_modul, "_dns_aufloesungszeit_ms", lambda hostname, resolver: None
    )
    monkeypatch.setattr(monitor_modul, "_ping_einmal", lambda ziel: 12.0)
    monkeypatch.setattr(monitor_modul, "_ping_einmal_v6", lambda ziel: None)

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        v4_gefunden = False
        v6_verlust_gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                v4_werte = sp.messungen_lesen("ping_v4_ms", "0", "9999")
                v6_verlust_werte = sp.messungen_lesen(
                    "ping_v6_verlust", "0", "9999"
                )
            v4_gefunden = any(w.wert == 12.0 for w in v4_werte)
            v6_verlust_gefunden = any(w.wert == 1.0 for w in v6_verlust_werte)
            if v4_gefunden and v6_verlust_gefunden:
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert v4_gefunden
    assert v6_verlust_gefunden
    with Speicher(konfiguration.db_pfad) as sp:
        v6_ms_werte = sp.messungen_lesen("ping_v6_ms", "0", "9999")
    assert v6_ms_werte == []  # kein Wert bei Verlust


# -- Powerline-/Homeplug-Diagnose (Ticket #86) --------------------------------


def test_fritzbox_schleife_ohne_homeplug_geraete_speichert_nichts(
    tmp_path: Path,
) -> None:
    class _FakeZugriffOhneHomeplug(_FakeZugriffImmerErfolgreich):
        def homeplug_geraete(self) -> int:
            return 0

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffOhneHomeplug())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("homeplug_aktiv_geraet_0", "0", "9999")
    assert werte == []


def test_fritzbox_schleife_mit_homeplug_geraet_speichert_messwert(
    tmp_path: Path,
) -> None:
    class _FakeZugriffMitHomeplug(_FakeZugriffImmerErfolgreich):
        def homeplug_geraete(self) -> int:
            return 1

        def homeplug_geraet_details(self, index: int) -> dict:
            return {"NewActive": True, "NewName": "FRITZ!Powerline 546E"}

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitHomeplug())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("homeplug_aktiv_geraet_0", "0", "9999")
    assert len(werte) == 1
    assert werte[0].wert == 1.0


def test_fritzbox_schleife_homeplug_inaktives_geraet_speichert_null(
    tmp_path: Path,
) -> None:
    class _FakeZugriffMitInaktivemHomeplug(_FakeZugriffImmerErfolgreich):
        def homeplug_geraete(self) -> int:
            return 1

        def homeplug_geraet_details(self, index: int) -> dict:
            return {"NewActive": False, "NewName": "FRITZ!Powerline 546E"}

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitInaktivemHomeplug())
    _einen_durchlauf_ausfuehren(monitor, konfiguration)

    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("homeplug_aktiv_geraet_0", "0", "9999")
    assert len(werte) == 1
    assert werte[0].wert == 0.0


def test_fritzbox_schleife_homeplug_fehler_stoert_hauptpoll_nicht(
    tmp_path: Path,
) -> None:
    class _FakeZugriffHomeplugWirftFehler(_FakeZugriffImmerErfolgreich):
        def homeplug_geraete(self) -> int:
            raise RuntimeError("simulierter Homeplug-Abfragefehler")

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffHomeplugWirftFehler())
    # Kein Crash, poll_erfolg wird trotzdem geschrieben:
    _einen_durchlauf_ausfuehren(monitor, konfiguration)
    with Speicher(konfiguration.db_pfad) as sp:
        poll_erfolg_werte = [
            w
            for w in sp.messungen_lesen("poll_erfolg", "0", "9999")
            if w.quelle == "fritzbox"
        ]
    assert any(w.wert == 1.0 for w in poll_erfolg_werte)


# -- NIC-Energiesparen (Selective Suspend, Ticket #87) ------------------------


def test_nic_energiesparen_aktiv_erkennt_enabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"Enabled\r\n"),
    )
    assert _nic_energiesparen_aktiv() is True


def test_nic_energiesparen_aktiv_erkennt_disabled(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b"Disabled\r\n"),
    )
    assert _nic_energiesparen_aktiv() is False


def test_nic_energiesparen_aktiv_leere_ausgabe_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Real auf dem Windows-Testrechner verifiziert: AllowComputerToTurnOffDevice liefert
    # bei praktisch jedem getesteten Adapter (inkl. dem tatsaechlich
    # genutzten WLAN-Adapter) eine leere Ausgabe -- kein Fehlerfall,
    # sondern der haeufigste reale Zustand.
    monkeypatch.setattr(
        monitor_modul.subprocess,
        "run",
        lambda *a, **kw: _FakeCompletedProcess(b""),
    )
    assert _nic_energiesparen_aktiv() is None


def test_nic_energiesparen_aktiv_timeout_liefert_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def wirft_timeout(*a, **kw):
        raise monitor_modul.subprocess.TimeoutExpired(cmd="x", timeout=15)

    monkeypatch.setattr(monitor_modul.subprocess, "run", wirft_timeout)
    assert _nic_energiesparen_aktiv() is None


def test_system_schleife_speichert_nic_energiesparen_einmalig_beim_start(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "SYSTEM_POLL_INTERVALL_S", 0.02)
    monkeypatch.setattr(monitor_modul, "WINDOWS_EVENT_POLL_INTERVALL_S", 999.0)
    monkeypatch.setattr(monitor_modul, "_nic_discards_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_wlan_signal_lesen", lambda: None)
    monkeypatch.setattr(monitor_modul, "_tcp_retransmits_lesen", lambda: None)
    monkeypatch.setattr(
        monitor_modul, "_windows_netzwerk_events_lesen", lambda seit: []
    )
    monkeypatch.setattr(
        monitor_modul, "_dns_aufloesungszeit_ms", lambda hostname, resolver: None
    )
    monkeypatch.setattr(monitor_modul, "_ping_einmal", lambda ziel: None)
    monkeypatch.setattr(monitor_modul, "_ping_einmal_v6", lambda ziel: None)

    aufrufe: list[int] = []

    def _fake_energiesparen() -> bool | None:
        aufrufe.append(1)
        return True

    monkeypatch.setattr(
        monitor_modul, "_nic_energiesparen_aktiv", _fake_energiesparen
    )

    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffImmerErfolgreich())

    schleifen_thread = threading.Thread(
        target=monitor._system_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        gefunden = False
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                werte = sp.messungen_lesen(
                    "nic_energiesparen_aktiv", "0", "9999"
                )
            gefunden = any(w.wert == 1.0 for w in werte)
            if gefunden:
                break
            time.sleep(_WARTE_INTERVALL_S)
        # Kurze Zusatzwartezeit: der Wert darf sich trotz mehrerer
        # Poll-Zyklen nicht mehrfach wiederholen (nur EINMALIG beim Start).
        time.sleep(0.1)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    assert gefunden
    assert len(aufrufe) == 1
    with Speicher(konfiguration.db_pfad) as sp:
        werte = sp.messungen_lesen("nic_energiesparen_aktiv", "0", "9999")
    assert len(werte) == 1


# -- Zeitabgleich PC-Uhr vs. FritzBox-Zeit (Ticket #144) ---------------------


class _FakeZugriffMitFritzboxZeit(_FakeZugriffImmerErfolgreich):
    """Liefert eine konfigurierbare, feste FritzBox-Zeit fuer den
    Zeitabgleich-Test -- die uebrigen Methoden erben von
    ``_FakeZugriffImmerErfolgreich``, da nur ``fritzbox_zeit()`` fuer diesen
    Test relevant ist."""

    def __init__(self, fritzbox_zeit: datetime | None) -> None:
        self._fritzbox_zeit = fritzbox_zeit

    def fritzbox_zeit(self) -> datetime | None:
        return self._fritzbox_zeit


def test_zeitabgleich_schleife_erkennt_grosse_abweichung(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "ZEITABGLEICH_INTERVALL_S", 0.02)
    # FritzBox-Zeit 5 Minuten in der Vergangenheit -- deutlich ueber dem
    # 60s-Schwellwert, muss ein ZEITABWEICHUNG_ERKANNT-Ereignis ausloesen.
    abweichende_zeit = datetime.now(UTC) - timedelta(minutes=5)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(
        konfiguration, _FakeZugriffMitFritzboxZeit(abweichende_zeit)
    )

    schleifen_thread = threading.Thread(
        target=monitor._zeitabgleich_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        ablauf = time.monotonic() + _WARTE_TIMEOUT_S
        gefunden = []
        while time.monotonic() < ablauf:
            with Speicher(konfiguration.db_pfad) as sp:
                gefunden = sp.ereignisse_lesen("0", "9999")
            if any(
                e.typ == EreignisTyp.ZEITABWEICHUNG_ERKANNT for e in gefunden
            ):
                break
            time.sleep(_WARTE_INTERVALL_S)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    treffer = [e for e in gefunden if e.typ == EreignisTyp.ZEITABWEICHUNG_ERKANNT]
    assert treffer, "Kein ZEITABWEICHUNG_ERKANNT-Ereignis trotz 5min Differenz"


def test_zeitabgleich_schleife_ignoriert_kleine_abweichung(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(monitor_modul, "ZEITABGLEICH_INTERVALL_S", 0.02)
    # Nur 5s Differenz -- deutlich unter dem 60s-Schwellwert, darf KEIN
    # Ereignis ausloesen (normales Rauschen, z.B. TR-064-Aufrufdauer selbst).
    geringe_abweichung = datetime.now(UTC) - timedelta(seconds=5)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(
        konfiguration, _FakeZugriffMitFritzboxZeit(geringe_abweichung)
    )

    schleifen_thread = threading.Thread(
        target=monitor._zeitabgleich_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        # Mehrere Poll-Zyklen abwarten (kein Erfolgsereignis zu pollen,
        # deshalb feste kurze Wartezeit statt Polling auf ein Ergebnis).
        time.sleep(0.2)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    with Speicher(konfiguration.db_pfad) as sp:
        gefunden = sp.ereignisse_lesen("0", "9999")
    treffer = [e for e in gefunden if e.typ == EreignisTyp.ZEITABWEICHUNG_ERKANNT]
    assert not treffer, "ZEITABWEICHUNG_ERKANNT faelschlich bei 5s Differenz"


def test_zeitabgleich_schleife_ohne_fritzbox_zeit_bleibt_ohne_ereignis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # fritzbox_zeit() liefert None (aeltere FritzOS-Version ohne
    # Time-Service) -- Schleife darf nicht abstuerzen, erzeugt kein Ereignis.
    monkeypatch.setattr(monitor_modul, "ZEITABGLEICH_INTERVALL_S", 0.02)
    konfiguration = _konfiguration(tmp_path)
    monitor = Monitor(konfiguration, _FakeZugriffMitFritzboxZeit(None))

    schleifen_thread = threading.Thread(
        target=monitor._zeitabgleich_schleife, daemon=True  # noqa: SLF001
    )
    schleifen_thread.start()
    try:
        time.sleep(0.2)
    finally:
        monitor._stop.set()  # noqa: SLF001
        schleifen_thread.join(timeout=_WARTE_TIMEOUT_S)

    with Speicher(konfiguration.db_pfad) as sp:
        gefunden = sp.ereignisse_lesen("0", "9999")
    assert not gefunden
