"""Tests der Tray-Ampellogik (GUI-frei, injizierte Zeit), des Delta-Knopfs,
des Bericht-Knopfs (Ticket #31), der fehlertoleranten Tray-Icon-Bindung
(Ticket #47) und der GUI-freien Re-Login-Logik (Ticket #48)."""

import time
import tkinter as tk
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import (
    AnwendungsMarkerModus,
    Konfiguration,
    anwendungs_marker_speichern,
    konfiguration_laden,
)
from fritzboxanalyse.speicher import EreignisTyp, Messung, Speicher
from fritzboxanalyse.tray import (  # noqa: PLC2701 (Testzugriff auf Modul-Internes)
    AUFFAELLIGKEIT_FENSTER_S,
    EREIGNISLISTE_MAX,
    HILFE_TEXT,
    NICHT_ERREICHBAR_SCHWELLE_S,
    Ampel,
    BerichtZeitraumFehler,
    BerichtZeitraumModus,
    BerichtZeitraumZustand,
    EreignisEintrag,
    HauptFenster,
    LoginZustand,
    TrayIcon,
    TrayZustand,
    _anwendungs_marker_pfad_dialog,
    _anwendungs_marker_zwischenablage_einfuegen,
    _bericht_knopf_gedrueckt,
    _icon_bild,
    _live_log_relevant,
    _live_ping_graph_punkte,
    _mini_zeitstrahl_farbe,
    _mini_zeitstrahl_marker,
    _neue_ereignisse_seit,
    _statusbericht_knopf_gedrueckt,
    _zeilen_mit_datumstrennzeilen,
    _zwischenablage_dateipfad_lesen,
    anwendungs_marker_pfad_uebernehmen,
    anwendungs_marker_statustext,
    anwendungs_marker_umschalten,
    bericht_erstellen,
    statusbericht_erstellen,
    stoerung_markieren,
)


class Uhr:
    """Steuerbare Zeitquelle fuer deterministische Tests."""

    def __init__(self, start: float = 0.0) -> None:
        self.wert = start

    def __call__(self) -> float:
        return self.wert


def test_anfangszustand_ist_gruen() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    assert zustand.ampel is Ampel.GRUEN


def test_erreichbar_bleibt_gruen() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += 60
    zustand.poll_erfolgreich()
    assert zustand.ampel is Ampel.GRUEN


def test_ereignis_faerbt_gelb_und_klingt_ab() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
    assert zustand.ampel is Ampel.GELB
    uhr.wert += AUFFAELLIGKEIT_FENSTER_S - 1
    assert zustand.ampel is Ampel.GELB
    uhr.wert += 2
    assert zustand.ampel is Ampel.GRUEN


def test_lange_nicht_erreichbar_wird_grau() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.ampel is Ampel.GRAU
    assert zustand.dauerhaft_nicht_erreichbar is True


def test_kurz_nicht_erreichbar_bleibt_gruen() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S - 1
    assert zustand.ampel is Ampel.GRUEN


def test_grau_hat_vorrang_vor_gelb() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    zustand.ereignis_gemeldet(EreignisTyp.FEHLERBURST)
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.ampel is Ampel.GRAU


def test_ohne_poll_keine_graufaerbung() -> None:
    # KONZEPT.md 6.2: grau bedeutet "war erreichbar, ist es jetzt nicht
    # mehr" - vor dem allerersten Poll gibt es dafuer noch keine Grundlage.
    zustand = TrayZustand(jetzt=Uhr(start=99999.0))
    assert zustand.ampel is not Ampel.GRAU


def test_poll_thread_tot_faerbt_rot() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    zustand.poll_thread_tot_gemeldet()
    assert zustand.ampel is Ampel.ROT


def test_rot_hat_vorrang_vor_gruen() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    zustand.poll_thread_tot_gemeldet()
    assert zustand.ampel is Ampel.ROT


def test_rot_hat_vorrang_vor_grau() -> None:
    # Ticket #65: ein toter Poll-Thread ist ein PROGRAMMFEHLER und muss
    # dringlicher signalisiert werden als "laenger nicht erreichbar"
    # (reines Leitungsproblem, behebt sich von selbst).
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.ampel is Ampel.GRAU
    zustand.poll_thread_tot_gemeldet()
    assert zustand.ampel is Ampel.ROT


def test_status_satz_rot_ist_unmissverstaendlich_und_erwaehnt_neustart() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    zustand.poll_thread_tot_gemeldet()
    satz = zustand.status_satz()
    assert "programmfehler" in satz.lower()
    assert "neu" in satz.lower()
    # Muss sich klar von der (harmloseren) Grau-Formulierung unterscheiden:
    assert satz != "Deine FritzBox ist seit laengerem nicht erreichbar."


def test_hilfe_text_beantwortet_die_kernfragen_ohne_fachvokabular() -> None:
    """Ticket #26, Akzeptanzkriterium (a): ein Laie muss ohne Rueckfrage
    verstehen, was das Tool tut, wie der Bericht zu lesen ist und was er
    im Fehlerfall tun soll. Prueft die vier Kerninhalte aus KONZEPT.md
    §2/§6 sowie das Fehlen typischer Fachbegriffe, die dem Assistenten-
    Text (einrichtung.py) laut Konzept bewusst schon fehlen."""
    text_klein = HILFE_TEXT.lower()
    # (a) was das Tool tut
    assert "internetverbindung" in text_klein
    # (b) was die Ampelfarbe bedeutet
    assert "gruen" in text_klein
    assert "gelb" in text_klein
    # EPIC #151 / Ticket #155: Rot fehlte bisher, obwohl real verwendet
    # (TrayZustand.ampel -> Ampel.ROT bei totem Poll-Thread).
    assert "rot" in text_klein
    # (c) was im Fehlerfall zu tun ist
    assert "stoerung jetzt markieren" in text_klein
    # (d) Datenverbleib (KONZEPT.md §2 Punkt 6: keine Cloud/Konto/Telemetrie)
    assert "cloud" in text_klein
    assert "telemetrie" in text_klein
    # Kein Fachvokabular (KONZEPT.md §2 Punkt 2: "nicht 'TR-064-Endpunkt'")
    for fachbegriff in ("tr-064", "soap", "reconnect", "resync", "sqlite"):
        assert fachbegriff not in text_klein


def test_icon_bild_kennt_alle_ampelwerte() -> None:
    # G10-Regressionstest (Ticket #65): _AMPEL_FARBEN muss fuer JEDEN
    # Ampel-Wert einen Eintrag haben, sonst wirft _icon_bild() einen
    # KeyError -- real beim Hinzufuegen von Ampel.ROT zunaechst uebersehen
    # und im Selbstreview vor dem Commit gefunden.
    for wert in Ampel:
        bild = _icon_bild(wert)
        assert bild is not None


class SteuerbareWanduhr:
    """Steuerbare Wanduhr-Zeitquelle fuer deterministische Tests (Ticket #55)."""

    def __init__(self, start: datetime) -> None:
        self.wert = start

    def __call__(self) -> datetime:
        return self.wert


def test_ueberwachung_unterbrochen_seit_text_ohne_unterbrechung_ist_none() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    zustand.poll_erfolgreich()
    assert zustand.ueberwachung_unterbrochen_seit_text() is None


def test_ueberwachung_unterbrochen_seit_text_zeigt_lokale_uhrzeit() -> None:
    # Ticket #83: der Text zeigt die LOKALE Zeit (nicht die intern
    # gespeicherte UTC-Zeit) -- der erwartete Wert wird bewusst aus
    # derselben astimezone()-Umrechnung abgeleitet statt hartcodiert,
    # damit der Test unabhaengig von der Zeitzone der Testmaschine ist.
    uhr = Uhr()
    utc_zeitpunkt = datetime(2026, 7, 22, 14, 37, tzinfo=UTC)
    wanduhr = SteuerbareWanduhr(utc_zeitpunkt)
    zustand = TrayZustand(jetzt=uhr, wanduhr=wanduhr)
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert zustand.dauerhaft_nicht_erreichbar is True
    erwartet = f"seit {utc_zeitpunkt.astimezone().strftime('%H:%M')}"
    assert zustand.ueberwachung_unterbrochen_seit_text() == erwartet


def test_ueberwachung_unterbrochen_seit_text_ohne_je_erfolgreichen_poll() -> None:
    # Grauzustand wird laut test_ohne_poll_keine_graufaerbung nie erreicht,
    # solange nie ein poll_erfolgreich() aufgerufen wurde -- dieser Test
    # deckt trotzdem den Fallback-Text ab, falls sich die Ampel-Logik
    # kuenftig aendert und dieser Fall doch erreichbar wird (Robustheit
    # statt stiller Annahme).
    zustand = TrayZustand(jetzt=Uhr())
    assert zustand.ueberwachung_unterbrochen_seit_text() is None


# -- Live-Ereignisliste (Ticket #50) -----------------------------------------


def test_juengste_ereignisse_ist_anfangs_leer() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    assert zustand.juengste_ereignisse == []


def test_ereignis_gemeldet_erscheint_in_juengste_ereignisse() -> None:
    wanduhr = SteuerbareWanduhr(datetime(2026, 7, 22, 14, 30, tzinfo=UTC))
    zustand = TrayZustand(jetzt=Uhr(), wanduhr=wanduhr)
    zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
    eintraege = zustand.juengste_ereignisse
    assert len(eintraege) == 1
    assert eintraege[0].typ == EreignisTyp.RECONNECT
    assert eintraege[0].zeitpunkt == datetime(2026, 7, 22, 14, 30, tzinfo=UTC)


def test_juengste_ereignisse_neueste_zuerst() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
    zustand.ereignis_gemeldet(EreignisTyp.RESYNC)
    eintraege = zustand.juengste_ereignisse
    assert eintraege[0].typ == EreignisTyp.RESYNC
    assert eintraege[1].typ == EreignisTyp.RECONNECT


def test_juengste_ereignisse_ist_begrenzt() -> None:
    zustand = TrayZustand(jetzt=Uhr())
    for _ in range(EREIGNISLISTE_MAX + 10):
        zustand.ereignis_gemeldet(EreignisTyp.LATENZSPITZE)
    assert len(zustand.juengste_ereignisse) == EREIGNISLISTE_MAX


def test_ereignis_eintrag_alltagstext_ist_lesbar() -> None:
    # Ticket #83: alltagstext() zeigt die lokale Uhrzeit -- erwarteter Wert
    # bewusst per astimezone() abgeleitet statt hartcodiert (siehe Kommentar
    # bei test_ueberwachung_unterbrochen_seit_text_zeigt_lokale_uhrzeit...).
    utc_zeitpunkt = datetime(2026, 7, 22, 9, 5, tzinfo=UTC)
    wanduhr = SteuerbareWanduhr(utc_zeitpunkt)
    zustand = TrayZustand(jetzt=Uhr(), wanduhr=wanduhr)
    zustand.ereignis_gemeldet(EreignisTyp.LATENZSPITZE)
    text = zustand.juengste_ereignisse[0].alltagstext()
    assert utc_zeitpunkt.astimezone().strftime("%H:%M") in text
    assert "latenzspitze" not in text.lower()  # kein rohes Enum-Wort


def test_alle_ereignistypen_haben_alltagstext() -> None:
    # Jeder EreignisTyp muss eine Uebersetzung haben (Akzeptanzkriterium d)
    # -- ein fehlender Eintrag wuerde sonst still auf den technischen
    # Enum-Wert zurueckfallen (siehe EreignisEintrag.alltagstext()).
    zustand = TrayZustand(jetzt=Uhr())
    for typ in EreignisTyp:
        zustand.ereignis_gemeldet(typ)
    for eintrag in zustand.juengste_ereignisse:
        text = eintrag.alltagstext()
        assert eintrag.typ.value not in text.lower()


# -- _neue_ereignisse_seit (Ticket #50, Regressionstests nach G10-Fund) -----


def _eintrag(
    minute: int, typ: EreignisTyp = EreignisTyp.RECONNECT, sequenz: int | None = None
) -> EreignisEintrag:
    # sequenz folgt standardmaessig der Minute (Ticket #105: reale
    # TrayZustand-Sequenznummern sind monoton steigend mit der Meldereihen-
    # folge, hier also konsistent mit der zeitlichen Reihenfolge der Tests).
    return EreignisEintrag(
        datetime(2026, 7, 22, 10, minute, tzinfo=UTC),
        typ,
        sequenz if sequenz is not None else minute,
    )


def test_neue_ereignisse_seit_ohne_bekannten_liefert_alles() -> None:
    aktuelle = [_eintrag(2), _eintrag(1), _eintrag(0)]
    assert _neue_ereignisse_seit(aktuelle, None) == aktuelle


def test_neue_ereignisse_seit_leere_liste() -> None:
    assert _neue_ereignisse_seit([], None) == []
    assert _neue_ereignisse_seit([], _eintrag(0)) == []


def test_neue_ereignisse_seit_ohne_neue_ereignisse() -> None:
    letzter = _eintrag(1)
    aktuelle = [letzter, _eintrag(0)]
    assert _neue_ereignisse_seit(aktuelle, letzter) == []


def test_neue_ereignisse_seit_findet_neue_am_anfang() -> None:
    letzter = _eintrag(1)
    neu = _eintrag(2)
    aktuelle = [neu, letzter, _eintrag(0)]
    assert _neue_ereignisse_seit(aktuelle, letzter) == [neu]


def test_neue_ereignisse_seit_bekannter_herausgefallen_liefert_alles() -> None:
    # Regressionstest fuer den in MR !37 (G10-Selbstreview) gefundenen Bug:
    # ist der zuletzt bekannte Eintrag nicht mehr in der (laengenbegrenzten)
    # aktuellen Liste enthalten, muessen ALLE aktuellen Eintraege als neu
    # gelten -- ein reiner Laengenvergleich haette die Liste an dieser
    # Stelle fuer immer eingefroren, sobald EREIGNISLISTE_MAX erreicht ist.
    herausgefallen = _eintrag(0)
    aktuelle = [_eintrag(3), _eintrag(2), _eintrag(1)]
    assert _neue_ereignisse_seit(aktuelle, herausgefallen) == aktuelle


def test_neue_ereignisse_seit_identischer_letzter_bekannter_mehrfach() -> None:
    # Ticket #105, realer Vorfall (Bericht_2026-07-25_Funktionstest-DSL-
    # Resync.md): mehrere Ereignisse desselben Typs zum EXAKT gleichen
    # Zeitpunkt (moeglich bei schnell aufeinanderfolgenden TR-064-Befunden
    # im selben Poll). Die alte, werte-basierte list.index()-Suche fand in
    # diesem Fall den FALSCHEN (ersten von vorn gefundenen) Eintrag und
    # verschluckte alle dazwischenliegenden neuen Ereignisse komplett.
    zeitpunkt = datetime(2026, 7, 25, 16, 46, 32, tzinfo=UTC)
    letzter_bekannter = EreignisEintrag(
        zeitpunkt, EreignisTyp.STOERUNG_VERMUTET, sequenz=5
    )
    neu_resync = EreignisEintrag(zeitpunkt, EreignisTyp.RESYNC, sequenz=6)
    # Identisch (zeitpunkt, typ) zu letzter_bekannter, aber spaeter gemeldet:
    neu_identisch = EreignisEintrag(
        zeitpunkt, EreignisTyp.STOERUNG_VERMUTET, sequenz=7
    )
    aktuelle = [neu_identisch, neu_resync, letzter_bekannter]
    neue = _neue_ereignisse_seit(aktuelle, letzter_bekannter)
    assert neue == [neu_identisch, neu_resync]


def test_neue_ereignisse_seit_bleibt_korrekt_ueber_ereignislisten_max_hinaus() -> None:
    # End-zu-End-Nachbau des konkreten Bug-Szenarios: TrayZustand mit voller
    # deque (EREIGNISLISTE_MAX Eintraege), ein weiteres Ereignis faellt ein
    # altes heraus -- muss trotzdem als "neu" erkannt werden.
    zustand = TrayZustand(jetzt=Uhr())
    for _ in range(EREIGNISLISTE_MAX):
        zustand.ereignis_gemeldet(EreignisTyp.LATENZSPITZE)
    letzter_bekannter = zustand.juengste_ereignisse[0]
    zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
    aktuelle = zustand.juengste_ereignisse
    assert len(aktuelle) == EREIGNISLISTE_MAX  # Laenge bleibt konstant...
    neue = _neue_ereignisse_seit(aktuelle, letzter_bekannter)
    assert len(neue) >= 1  # ...aber es wird trotzdem als neu erkannt
    assert neue[0].typ == EreignisTyp.RECONNECT


# -- _live_log_relevant (Ticket #160, EPIC #159) -----------------------------


def test_live_log_relevant_filtert_latenzspitze() -> None:
    """LATENZSPITZE flutete das Live-Log ohne jede Ursachenaussage
    (Nutzerfeedback Joerg 2026-07-28) und verdraengte wichtigere
    Ereignisse -- bleibt aber in der Datenbank/im Bericht unveraendert
    bestehen, wird nur aus der Live-Ereignisliste herausgefiltert."""
    eintraege = [
        _eintrag_am(22, 12, 0, EreignisTyp.RECONNECT),
        _eintrag_am(22, 12, 1, EreignisTyp.LATENZSPITZE),
        _eintrag_am(22, 12, 2, EreignisTyp.RESYNC),
        _eintrag_am(22, 12, 3, EreignisTyp.LATENZSPITZE),
    ]
    gefiltert = _live_log_relevant(eintraege)
    assert [e.typ for e in gefiltert] == [EreignisTyp.RECONNECT, EreignisTyp.RESYNC]


def test_live_log_relevant_leere_liste() -> None:
    assert _live_log_relevant([]) == []


def test_live_log_relevant_laesst_andere_typen_unveraendert() -> None:
    eintraege = [_eintrag_am(22, 12, 0, EreignisTyp.GERAET_NEUSTART)]
    assert _live_log_relevant(eintraege) == eintraege


# -- _zeilen_mit_datumstrennzeilen (Ticket #57) ------------------------------


def test_datumstrennzeilen_leere_liste() -> None:
    assert _zeilen_mit_datumstrennzeilen([], None) == []


def _eintrag_am(
    tag: int, stunde: int, minute: int, typ: EreignisTyp = EreignisTyp.RECONNECT
) -> EreignisEintrag:
    return EreignisEintrag(datetime(2026, 7, tag, stunde, minute, tzinfo=UTC), typ)


def _lokal(tag: int, stunde: int, minute: int) -> datetime:
    """Wandelt einen UTC-Zeitpunkt (Ticket #83: Ausgabe zeigt Lokalzeit) in
    dieselbe lokale Darstellung um, die auch ``EreignisEintrag.alltagstext()``
    per ``astimezone()`` erzeugt -- Tests bleiben so unabhaengig von der
    Zeitzone der Testmaschine, statt Stundenwerte hartzucodieren."""
    return datetime(2026, 7, tag, stunde, minute, tzinfo=UTC).astimezone()


def test_datumstrennzeilen_gleicher_tag_keine_trennzeile() -> None:
    eintraege = [
        _eintrag_am(22, 14, 0, EreignisTyp.RECONNECT),
        _eintrag_am(22, 10, 0, EreignisTyp.RESYNC),
    ]
    zeilen = _zeilen_mit_datumstrennzeilen(eintraege, None)
    assert len(zeilen) == 2
    assert not any(z.startswith("—") for z in zeilen)


def test_datumstrennzeilen_wechsel_innerhalb_neuer_eintraege() -> None:
    # Ticket #83: Datumstrennzeilen richten sich nach dem LOKALEN Datum,
    # konsistent mit den lokalen Uhrzeiten in alltagstext() -- die
    # erwarteten Werte werden ueber _lokal() aus denselben UTC-Fixtures
    # abgeleitet, damit der Test unabhaengig von der Testmaschinen-
    # Zeitzone bleibt.
    eintraege = [
        _eintrag_am(22, 1, 0, EreignisTyp.RECONNECT),
        _eintrag_am(21, 23, 0, EreignisTyp.RESYNC),
    ]
    zeilen = _zeilen_mit_datumstrennzeilen(eintraege, None)
    aelterer_lokal = _lokal(21, 23, 0)
    neuerer_lokal = _lokal(22, 1, 0)
    erwartet = [
        f"{aelterer_lokal.strftime('%H:%M')} — Leitung neu synchronisiert",
    ]
    if aelterer_lokal.date() != neuerer_lokal.date():
        erwartet.append(f"— {neuerer_lokal.strftime('%d.%m.%Y')} —")
    erwartet.append(f"{neuerer_lokal.strftime('%H:%M')} — Verbindung neu aufgebaut")
    assert zeilen == erwartet


def test_datumstrennzeilen_wechsel_zu_bereits_bekanntem_datum() -> None:
    # Der neueste neue Eintrag liegt an einem anderen Tag als der bereits
    # in der Liste vorhandene (aeltere) Eintrag darunter -- auch dieser
    # Uebergang braucht eine Trennzeile.
    neue = [_eintrag_am(22, 0, 30, EreignisTyp.RECONNECT)]
    bekannter_utc = datetime(2026, 7, 21, 23, 0, tzinfo=UTC)
    bekanntes_datum = bekannter_utc.astimezone().date()
    zeilen = _zeilen_mit_datumstrennzeilen(neue, bekanntes_datum)
    neuer_lokal = _lokal(22, 0, 30)
    erwartet = [f"{neuer_lokal.strftime('%H:%M')} — Verbindung neu aufgebaut"]
    if neuer_lokal.date() != bekanntes_datum:
        erwartet.append(f"— {bekanntes_datum.strftime('%d.%m.%Y')} —")
    assert zeilen == erwartet


def test_datumstrennzeilen_kein_wechsel_zu_bekanntem_datum() -> None:
    neue = [_eintrag_am(22, 15, 0, EreignisTyp.RECONNECT)]
    bekannter_utc = datetime(2026, 7, 22, 8, 0, tzinfo=UTC)
    bekanntes_datum = bekannter_utc.astimezone().date()
    zeilen = _zeilen_mit_datumstrennzeilen(neue, bekanntes_datum)
    neuer_lokal = _lokal(22, 15, 0)
    assert neuer_lokal.date() == bekanntes_datum  # Testvoraussetzung
    assert zeilen == [f"{neuer_lokal.strftime('%H:%M')} — Verbindung neu aufgebaut"]


def test_datumstrennzeilen_mehrere_wechsel_hintereinander() -> None:
    eintraege = [
        _eintrag_am(23, 0, 5, EreignisTyp.RECONNECT),
        _eintrag_am(22, 23, 55, EreignisTyp.RESYNC),
        _eintrag_am(21, 12, 0, EreignisTyp.FEHLERBURST),
    ]
    zeilen = _zeilen_mit_datumstrennzeilen(eintraege, None)
    trennzeilen = [z for z in zeilen if z.startswith("—")]
    erwartete_daten = sorted(
        {_lokal(21, 12, 0).date(), _lokal(22, 23, 55).date(), _lokal(23, 0, 5).date()}
    )
    # Nur die Uebergaenge zwischen unterschiedlichen Tagen erzeugen eine
    # Trennzeile -- bei 3 chronologisch aufsteigenden, paarweise
    # unterschiedlichen Tagen sind das immer len(daten) - 1 Zeilen.
    assert len(trennzeilen) == len(erwartete_daten) - 1


def test_status_saetze_sind_alltagssprachlich() -> None:
    uhr = Uhr()
    zustand = TrayZustand(jetzt=uhr)
    assert "gut" in zustand.status_satz().lower()
    zustand.ereignis_gemeldet(EreignisTyp.RESYNC)
    assert "auffaelligkeit" in zustand.status_satz().lower()
    zustand.poll_erfolgreich()
    uhr.wert += NICHT_ERREICHBAR_SCHWELLE_S
    assert "nicht erreichbar" in zustand.status_satz().lower()


def test_delta_knopf_schreibt_stoerung_manuell(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    stoerung_markieren(db_pfad)
    with Speicher(db_pfad) as sp:
        ereignisse = sp.ereignisse_lesen(
            "2020-01-01T00:00:00+00:00", "2099-01-01T00:00:00+00:00"
        )
    assert [e.typ for e in ereignisse] == [EreignisTyp.STOERUNG_MANUELL]


# -- Bericht-Knopf (Ticket #31, KONZEPT.md §6.3) ----------------------------

_JETZT = datetime(2026, 7, 20, 12, 0, 0, tzinfo=UTC)


def _gefuellte_db(db_pfad: Path) -> None:
    """Legt einen realistischen Mini-Datenbestand fuer die Bericht-Tests an."""
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben(
            "fritzbox", "uptime_s", 100.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "ping:1.1.1.1", "rtt_ms", 20.0, ts="2026-07-20T10:00:05+00:00"
        )
        sp.messung_schreiben(
            "ping:9.9.9.9", "rtt_ms", 21.0, ts="2026-07-20T10:00:06+00:00"
        )
        sp.messung_schreiben(
            "ping:fritz.box", "rtt_ms", 1.0, ts="2026-07-20T10:00:07+00:00"
        )
        sp.ereignis_schreiben(
            EreignisTyp.RECONNECT,
            {"grund": "uptime_ruecksprung"},
            ts="2026-07-20T10:05:00+00:00",
        )
        sp.ereignis_schreiben(
            EreignisTyp.STOERUNG_MANUELL, ts="2026-07-20T10:05:30+00:00"
        )
        sitzung_id = sp.sitzung_starten(ts="2026-07-20T09:55:00+00:00")
        sp.sitzung_beenden(sitzung_id, ts="2026-07-20T10:30:00+00:00")


def test_bericht_erstellen_schreibt_datei_auf_desktop(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    ziel = tmp_path / "Desktop"
    pfad = bericht_erstellen(db_pfad, ziel, jetzt=_JETZT)
    assert pfad.is_file()
    assert pfad.parent == ziel
    assert pfad.name == "Leitungsbericht_2026-07-20.html"


def test_bericht_erstellen_enthaelt_verdikt_und_rohdaten(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "Leitung/Provider" in inhalt  # Reconnect im Korrelationsfenster
    assert "rtt_ms (ping:1.1.1.1)" in inhalt
    assert "rtt_ms (ping:9.9.9.9)" in inhalt
    assert "rtt_ms (ping:fritz.box)" in inhalt
    assert "uptime_s" in inhalt


def test_bericht_erstellen_enthaelt_zeitzonen_hinweis(tmp_path: Path) -> None:
    # Akzeptanzkriterium Ticket #83: der Bericht-Kopf enthaelt den
    # Zeitzonen-Hinweistext genau einmal.
    from fritzboxanalyse.bericht import ZEITZONEN_HINWEIS

    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert inhalt.count(ZEITZONEN_HINWEIS) == 1
    # Ticket #119: keine UTC-Ausnahme mehr im Bericht -- auch der
    # Rohdaten-Anhang zeigt inzwischen durchgehend Lokalzeit.
    assert "(UTC)" not in inhalt


def test_bericht_erstellen_trennt_ping_ziele_nicht_vermischt(tmp_path: Path) -> None:
    # Kernpunkt der (quelle, metrik)-Aufschluesselung: die drei rtt_ms-Werte
    # duerfen nicht unter einer gemeinsamen Ueberschrift landen.
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "<h3>rtt_ms</h3>" not in inhalt  # kein unaufgeschluesseltes "rtt_ms"
    assert inhalt.count("(ping:") == 3


def test_bericht_erstellen_ausserhalb_zeitraum_wird_nicht_beruecksichtigt(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(
            EreignisTyp.STOERUNG_MANUELL, ts="2026-01-01T00:00:00+00:00"
        )
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "keine Delta-Ereignisse" in inhalt or "Es wurden keine" in inhalt


def test_bericht_erstellen_ohne_daten_erzeugt_trotzdem_datei(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    assert pfad.is_file()


def test_bericht_erstellen_liest_ueberwachten_zeitraum_aus_poll_erfolg(
    tmp_path: Path,
) -> None:
    # Ticket #56/#118: poll_erfolg (Ticket #54) wird gelesen und der
    # ueberwachte Gesamtzeitraum wird im erzeugten Bericht ausgewiesen --
    # unabhaengig von den Metriken in MESSUNG_QUELLEN_METRIKEN (die den
    # Rohdaten-Anhang speisen, nicht die Zeitraum-Ermittlung). Seit Ticket
    # #118 wird KEIN eigener "Ueberwachungsluecken"-Abschnitt mehr erzeugt.
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben(
            "fritzbox", "poll_erfolg", 1.0, ts="2026-07-20T09:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "poll_erfolg", 1.0, ts="2026-07-20T11:00:00+00:00"
        )
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "Überwacht wurde von" in inhalt
    assert "Überwachungslücken" not in inhalt


def test_bericht_erstellen_liest_qualitaet_aus_ping_fritz_box(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben(
            "ping:fritz.box", "rtt_ms", 3.0, ts="2026-07-20T09:00:00+00:00"
        )
        sp.messung_schreiben(
            "ping:fritz.box", "rtt_ms", 4.0, ts="2026-07-20T09:00:10+00:00"
        )
    pfad = bericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "<polyline" in inhalt


class _FakeOeffner:
    """Faelscht ``webbrowser.open`` fuer den Bericht-Knopf-Callback."""

    def __init__(self, erfolg: bool = True) -> None:
        self.erfolg = erfolg
        self.aufgerufen_mit: list[str] = []

    def __call__(self, url: str) -> bool:
        self.aufgerufen_mit.append(url)
        return self.erfolg


def test_bericht_knopf_gedrueckt_erzeugt_datei_und_oeffnet_sie(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    oeffner = _FakeOeffner()
    _bericht_knopf_gedrueckt(
        db_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    desktop = tmp_path / "Desktop"
    dateien = list(desktop.glob("Leitungsbericht_*.html"))
    assert len(dateien) == 1
    assert len(oeffner.aufgerufen_mit) == 1
    assert oeffner.aufgerufen_mit[0].startswith("file:")
    assert dateien[0].name in oeffner.aufgerufen_mit[0]


def test_bericht_knopf_gedrueckt_browser_fehlschlag_wird_nur_geloggt(
    tmp_path: Path, caplog: object
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    oeffner = _FakeOeffner(erfolg=False)
    # Darf nicht werfen, obwohl der Browser angeblich nicht oeffnen konnte.
    _bericht_knopf_gedrueckt(
        db_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    assert len(oeffner.aufgerufen_mit) == 1


def test_bericht_knopf_gedrueckt_fehler_wird_nicht_propagiert(
    tmp_path: Path,
) -> None:
    # db_pfad zeigt auf ein Verzeichnis statt eine Datei -> Speicher-Fehler.
    kaputter_pfad = tmp_path  # ist ein Verzeichnis, kein gueltiger DB-Pfad
    oeffner = _FakeOeffner()
    # Darf keine Exception nach aussen durchreichen (GUI-Callback-Vertrag).
    _bericht_knopf_gedrueckt(
        kaputter_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    assert oeffner.aufgerufen_mit == []


# -- Statusbericht (Ticket #125, EPIC #120) ----------------------------------


def _gefuellte_statusbericht_db(db_pfad: Path) -> None:
    """Legt einen Mini-Datenbestand mit DSL-Kennwerten fuer die
    Statusbericht-Tests an (SNR-Marge, Sync-Rate, CRC/FEC -- Werte, die
    _gefuellte_db() nicht enthaelt)."""
    with Speicher(db_pfad) as sp:
        sp.messung_schreiben(
            "fritzbox", "snr_marge_down_db", 21.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "snr_marge_up_db", 20.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "rate_down_kbps", 63671.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "max_rate_down_kbps", 65000.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "rate_up_kbps", 23360.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "max_rate_up_kbps", 24000.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "crc_gesamt", 0.0, ts="2026-07-20T09:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "crc_gesamt", 10.0, ts="2026-07-20T10:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "fec_gesamt", 0.0, ts="2026-07-20T09:00:00+00:00"
        )
        sp.messung_schreiben(
            "fritzbox", "fec_gesamt", 5.0, ts="2026-07-20T10:00:00+00:00"
        )


def test_statusbericht_erstellen_schreibt_eigene_datei(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_statusbericht_db(db_pfad)
    ziel = tmp_path / "Desktop"
    pfad = statusbericht_erstellen(db_pfad, ziel, jetzt=_JETZT)
    assert pfad.is_file()
    assert pfad.parent == ziel
    assert pfad.name == "Statusbericht_2026-07-20.html"


def test_statusbericht_erstellen_enthaelt_kennwerte(tmp_path: Path) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_statusbericht_db(db_pfad)
    pfad = statusbericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    inhalt = pfad.read_text(encoding="utf-8")
    assert "21.0 dB" in inhalt
    assert "Status- und Qualitaetsbericht" in inhalt


def test_statusbericht_erstellen_ohne_daten_erzeugt_trotzdem_datei(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    pfad = statusbericht_erstellen(db_pfad, tmp_path / "Desktop", jetzt=_JETZT)
    assert pfad.is_file()
    inhalt = pfad.read_text(encoding="utf-8")
    assert "nicht verfuegbar" in inhalt


def test_statusbericht_erstellen_getrennter_dateiname_vom_stoerungsbericht(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_db(db_pfad)
    _gefuellte_statusbericht_db(db_pfad)
    ziel = tmp_path / "Desktop"
    stoerungsbericht_pfad = bericht_erstellen(db_pfad, ziel, jetzt=_JETZT)
    statusbericht_pfad = statusbericht_erstellen(db_pfad, ziel, jetzt=_JETZT)
    assert stoerungsbericht_pfad != statusbericht_pfad
    assert stoerungsbericht_pfad.is_file()
    assert statusbericht_pfad.is_file()


def test_statusbericht_knopf_gedrueckt_erzeugt_datei_und_oeffnet_sie(
    tmp_path: Path,
) -> None:
    db_pfad = tmp_path / "daten.sqlite"
    _gefuellte_statusbericht_db(db_pfad)
    oeffner = _FakeOeffner()
    _statusbericht_knopf_gedrueckt(
        db_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    desktop = tmp_path / "Desktop"
    dateien = list(desktop.glob("Statusbericht_*.html"))
    assert len(dateien) == 1
    assert len(oeffner.aufgerufen_mit) == 1
    assert dateien[0].name in oeffner.aufgerufen_mit[0]


def test_statusbericht_knopf_gedrueckt_fehler_wird_nicht_propagiert(
    tmp_path: Path,
) -> None:
    kaputter_pfad = tmp_path  # ist ein Verzeichnis, kein gueltiger DB-Pfad
    oeffner = _FakeOeffner()
    _statusbericht_knopf_gedrueckt(
        kaputter_pfad, ziel_verzeichnis=lambda: tmp_path, oeffnen=oeffner
    )
    assert oeffner.aufgerufen_mit == []


# -- Anwendungs-Marker: Pfad-Dialog (Ticket #110, EPIC #108) -----------------


def test_anwendungs_marker_pfad_uebernehmen_speichert_manuellen_modus(
    tmp_path: Path,
) -> None:
    prozessname = anwendungs_marker_pfad_uebernehmen(
        tmp_path, r"C:\Spiele\Beispielspiel.exe"
    )
    assert prozessname == "Beispielspiel.exe"
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Beispielspiel.exe"


def test_anwendungs_marker_pfad_uebernehmen_leerer_pfad_aendert_nichts(
    tmp_path: Path,
) -> None:
    # filedialog.askopenfilename liefert bei Abbruch einen leeren String.
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Vorher.exe"
    )
    ergebnis = anwendungs_marker_pfad_uebernehmen(tmp_path, "")
    assert ergebnis == ""
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_prozessname == "Vorher.exe"


def test_anwendungs_marker_pfad_dialog_uebernimmt_dialog_auswahl(
    tmp_path: Path,
) -> None:
    def _fake_dialog(**kwargs: object) -> str:
        assert kwargs["filetypes"] == [
            ("Programme", "*.exe"), ("Alle Dateien", "*.*")
        ]
        return r"C:\Programme\Notiz.exe"

    prozessname = _anwendungs_marker_pfad_dialog(tmp_path, dialog=_fake_dialog)
    assert prozessname == "Notiz.exe"
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_prozessname == "Notiz.exe"


def test_anwendungs_marker_pfad_dialog_abbruch_liefert_leeren_string(
    tmp_path: Path,
) -> None:
    prozessname = _anwendungs_marker_pfad_dialog(tmp_path, dialog=lambda **_: "")
    assert prozessname == ""


# -- Anwendungs-Marker: Zwischenablage (Ticket #112, EPIC #108) --------------


def test_anwendungs_marker_zwischenablage_einfuegen_uebernimmt_gelesenen_pfad(
    tmp_path: Path,
) -> None:
    ergebnis = _anwendungs_marker_zwischenablage_einfuegen(
        tmp_path, lesen=lambda: r"C:\Spiele\AusZwischenablage.exe"
    )
    assert ergebnis == "AusZwischenablage.exe"
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_prozessname == "AusZwischenablage.exe"


def test_anwendungs_marker_zwischenablage_einfuegen_leer_liefert_leeren_string(
    tmp_path: Path,
) -> None:
    ergebnis = _anwendungs_marker_zwischenablage_einfuegen(tmp_path, lesen=lambda: "")
    assert ergebnis == ""


def _system_clipboard_verfuegbar() -> bool:
    """Prueft, ob OpenClipboard in dieser Umgebung ueberhaupt gelingt.

    In manchen Sandbox-/Automatisierungs-Umgebungen ohne interaktive
    Desktop-Session mit funktionierendem Clipboard-Broker schlaegt JEDER
    OpenClipboard-Aufruf fehl (verifiziert: auch ueber .NET
    System.Windows.Forms.Clipboard, nicht spezifisch fuer diesen Code) --
    das ist ein Umgebungslimit, kein Befund ueber die Implementierung.
    Realtests, die auf einen funktionierenden System-Clipboard angewiesen
    sind, werden in diesem Fall uebersprungen statt faelschlich als
    Codefehler zu erscheinen.
    """
    import ctypes

    ok = bool(ctypes.windll.user32.OpenClipboard(None))
    if ok:
        ctypes.windll.user32.CloseClipboard()
    return ok


@pytest.mark.skipif(
    not _system_clipboard_verfuegbar(),
    reason="System-Zwischenablage in dieser Umgebung nicht verfuegbar",
)
def test_zwischenablage_dateipfad_lesen_text_format(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    # Realtest gegen die tatsaechliche System-Zwischenablage (Text-Pfad,
    # wie er entsteht, wenn ein Nutzer einen Pfad-String manuell kopiert)
    # -- tkinter schreibt/liest denselben Windows-Clipboard wie ctypes.
    # tk.Toplevel statt eigener tk.Tk()-Instanz (Ticket #179): clipboard_*
    # wirkt auf denselben zugrundeliegenden Tcl-Interpreter wie die Root.
    fenster = tk.Toplevel(tk_session_root)
    try:
        pfad_text = r"C:\Programme\ManuellKopiert.exe"
        fenster.clipboard_clear()
        fenster.clipboard_append(pfad_text)
        fenster.update()
        gelesen = _zwischenablage_dateipfad_lesen()
    finally:
        fenster.destroy()
    assert gelesen == pfad_text


@pytest.mark.skipif(
    not _system_clipboard_verfuegbar(),
    reason="System-Zwischenablage in dieser Umgebung nicht verfuegbar",
)
def test_zwischenablage_dateipfad_lesen_leer_liefert_leeren_string(
    tk_session_root: tk.Tk,
) -> None:
    # tkinters clipboard_clear() auf einer neuen Tk-Instanz leert real
    # nachweislich NICHT zuverlaessig einen von einer vorherigen (bereits
    # zerstoerten) Tk-Instanz gesetzten Systemzwischenablage-Inhalt --
    # Owner-Handle bleibt sonst gueltig und lesbar (Ticket #156, real
    # reproduziert bei Testreihenfolge nach
    # test_zwischenablage_dateipfad_lesen_text_format). Direktes
    # EmptyClipboard() ueber die Windows-API ist unabhaengig vom
    # tkinter-Ownership und real als zuverlaessig verifiziert.
    import ctypes

    user32 = ctypes.windll.user32
    user32.OpenClipboard(None)
    user32.EmptyClipboard()
    user32.CloseClipboard()

    # tk.Toplevel statt eigener tk.Tk()-Instanz (Ticket #179).
    fenster = tk.Toplevel(tk_session_root)
    try:
        fenster.clipboard_clear()
        fenster.update()
        gelesen = _zwischenablage_dateipfad_lesen()
    finally:
        fenster.destroy()
    assert gelesen == ""


def test_zwischenablage_dateipfad_lesen_openclipboard_fehlschlag_liefert_leer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Deterministischer Test der Fehlerbehandlung, unabhaengig vom
    # tatsaechlichen Systemzustand der Zwischenablage: OpenClipboard
    # liefert 0 (Fehlschlag) -> kein Absturz, leerer String.
    import ctypes

    monkeypatch.setattr(ctypes.windll.user32, "OpenClipboard", lambda _hwnd: 0)
    assert _zwischenablage_dateipfad_lesen() == ""


# -- Anwendungs-Marker: Statusanzeige und Ein/Aus-Schalter (Ticket #113) -----


def _konfig_mit_modus(
    tmp_path: Path,
    modus: AnwendungsMarkerModus,
    prozessname: str = "",
) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="",
        anwendungs_prozessname=prozessname,
        ping_ziele_wan=(),
        datenverzeichnis=tmp_path,
        anwendungs_marker_modus=modus,
    )


def test_anwendungs_marker_statustext_modus_aus(tmp_path: Path) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.AUS, "Spiel.exe")
    text = anwendungs_marker_statustext(k, laeuft=None)
    assert text == "Anwendungs-Marker: aus"
    assert "Spiel.exe" not in text


def test_anwendungs_marker_statustext_modus_automatisch_nichts_erkannt(
    tmp_path: Path,
) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.AUTOMATISCH)
    text = anwendungs_marker_statustext(k, laeuft=None)
    assert "automatisch" in text
    assert "kein Programm erkannt" in text


def test_anwendungs_marker_statustext_modus_automatisch_erkannt(
    tmp_path: Path,
) -> None:
    # Ticket #116: der automatisch erkannte Prozessname erscheint im Text.
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.AUTOMATISCH)
    text = anwendungs_marker_statustext(
        k, laeuft=None, automatisch_erkannt="Spiel.exe"
    )
    assert "Spiel.exe" in text
    assert "automatisch erkannt" in text


def test_anwendungs_marker_statustext_manuell_ohne_live_status(
    tmp_path: Path,
) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe")
    text = anwendungs_marker_statustext(k, laeuft=None)
    assert "Spiel.exe" in text
    assert "laeuft" not in text


def test_anwendungs_marker_statustext_manuell_laeuft(tmp_path: Path) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe")
    text = anwendungs_marker_statustext(k, laeuft=True)
    assert "Spiel.exe" in text
    assert "laeuft gerade)" in text
    assert "nicht" not in text


def test_anwendungs_marker_statustext_manuell_laeuft_nicht(tmp_path: Path) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe")
    text = anwendungs_marker_statustext(k, laeuft=False)
    assert "laeuft gerade nicht" in text


def test_anwendungs_marker_statustext_manuell_kein_programm_gewaehlt(
    tmp_path: Path,
) -> None:
    k = _konfig_mit_modus(tmp_path, AnwendungsMarkerModus.MANUELL, "")
    text = anwendungs_marker_statustext(k, laeuft=None)
    assert "kein Programm gewaehlt" in text


def test_anwendungs_marker_umschalten_ausschalten_behaelt_prozessnamen(
    tmp_path: Path,
) -> None:
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe"
    )
    ergebnis = anwendungs_marker_umschalten(tmp_path, einschalten=False)
    assert not ergebnis.kein_ziel_dialog_oeffnen
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS
    assert k.anwendungs_prozessname == "Spiel.exe"


def test_anwendungs_marker_umschalten_einschalten_mit_vorhandenem_ziel(
    tmp_path: Path,
) -> None:
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.AUS, "Spiel.exe"
    )
    ergebnis = anwendungs_marker_umschalten(tmp_path, einschalten=True)
    assert not ergebnis.kein_ziel_dialog_oeffnen
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Spiel.exe"


def test_anwendungs_marker_umschalten_einschalten_ohne_ziel_signalisiert_dialog(
    tmp_path: Path,
) -> None:
    # Regressionstest: dieser Fall fuehrte vor der Korrektur zu einem
    # blockierenden Dateidialog-Aufruf direkt aus der Umschaltlogik.
    ergebnis = anwendungs_marker_umschalten(tmp_path, einschalten=True)
    assert ergebnis.kein_ziel_dialog_oeffnen
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS


def test_anwendungs_marker_umschalten_aus_und_wieder_ein_rundtrip(
    tmp_path: Path,
) -> None:
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe"
    )
    anwendungs_marker_umschalten(tmp_path, einschalten=False)
    ergebnis = anwendungs_marker_umschalten(tmp_path, einschalten=True)
    assert not ergebnis.kein_ziel_dialog_oeffnen
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Spiel.exe"


# -- TrayIcon.versuchen_zu_starten()/stoppen() (Ticket #47) -----------------
#
# TrayIcon selbst ist laut Klassendocstring bewusst GUI-Loop-ungetestet
# (echtes pystray.Icon.run_detached() braucht eine echte Windows-Shell) --
# getestet wird hier ausschliesslich die Fehlertoleranz-Huelle
# (Akzeptanzkriterium (c)/(d)): Exceptions aus run_detached()/stop() duerfen
# nie durchschlagen, und aktualisieren()/stoppen() muessen wirkungslos
# bleiben, solange kein Start je gelang -- ueber ein injiziertes pystray-
# Icon-Fake, analog zum Fake-Verbindungsmuster aus Testkonzept 4.4 Stufe 2.


class _FakePystrayIconErfolg:
    """Simuliert ein pystray.Icon, dessen run_detached()/stop() gelingen."""

    def __init__(self) -> None:
        self.icon = None
        self.title = ""
        self.run_detached_aufrufe = 0
        self.stop_aufrufe = 0

    def run_detached(self) -> None:
        self.run_detached_aufrufe += 1

    def stop(self) -> None:
        self.stop_aufrufe += 1


class _FakePystrayIconFehlschlag:
    """Simuliert ein pystray.Icon, dessen run_detached() eine Exception wirft."""

    def run_detached(self) -> None:
        raise RuntimeError("Shell_NotifyIcon-Fehlschlag simuliert")


def _tray_icon_mit_fake(fake: object) -> TrayIcon:
    """Erzeugt ein TrayIcon und ersetzt sein pystray.Icon durch ``fake``.

    Der echte Konstruktor legt bereits ein ``pystray.Icon`` an (harmlos,
    erzeugt kein sichtbares Fenster) -- fuer die Tests wird nur die
    ``_icon``-Referenz danach ausgetauscht, damit run_detached()/stop()
    nie echten Windows-Code erreichen.
    """
    tray = TrayIcon(TrayZustand(), Path("unbenutzt.sqlite"))
    tray._icon = fake  # type: ignore[assignment]  # bewusster Testzugriff
    return tray


def test_versuchen_zu_starten_liefert_true_bei_erfolg() -> None:
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    assert tray.versuchen_zu_starten() is True


def test_versuchen_zu_starten_liefert_false_bei_exception(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tray = _tray_icon_mit_fake(_FakePystrayIconFehlschlag())
    with caplog.at_level("ERROR"):
        ergebnis = tray.versuchen_zu_starten()
    assert ergebnis is False
    assert "Tray-Icon konnte nicht gestartet werden" in caplog.text


def test_aktualisieren_ohne_erfolgreichen_start_ist_wirkungslos() -> None:
    fake = _FakePystrayIconFehlschlag()
    tray = _tray_icon_mit_fake(fake)
    tray.versuchen_zu_starten()  # schlaegt fehl, _gestartet bleibt False
    tray.aktualisieren()  # darf nicht auf fake.icon/.title zugreifen (fehlt)


def test_aktualisieren_nach_erfolgreichem_start_setzt_icon_und_titel() -> None:
    fake = _FakePystrayIconErfolg()
    tray = _tray_icon_mit_fake(fake)
    tray.versuchen_zu_starten()
    tray.aktualisieren()
    assert fake.icon is not None
    assert "LeitungsWaechter" in fake.title


def test_stoppen_ohne_erfolgreichen_start_ruft_kein_stop_auf() -> None:
    fake = _FakePystrayIconErfolg()
    tray = _tray_icon_mit_fake(fake)
    tray.stoppen()  # nie gestartet -> darf fake.stop() nicht aufrufen
    assert fake.stop_aufrufe == 0


def test_stoppen_nach_erfolgreichem_start_ruft_stop_auf() -> None:
    fake = _FakePystrayIconErfolg()
    tray = _tray_icon_mit_fake(fake)
    tray.versuchen_zu_starten()
    tray.stoppen()
    assert fake.stop_aufrufe == 1


def test_stoppen_faengt_exception_aus_stop_ab(
    caplog: pytest.LogCaptureFixture,
) -> None:
    class _FakeStopWirftFehler:
        def run_detached(self) -> None:
            pass

        def stop(self) -> None:
            raise RuntimeError("stop() simuliert fehlgeschlagen")

    tray = _tray_icon_mit_fake(_FakeStopWirftFehler())
    tray.versuchen_zu_starten()
    with caplog.at_level("ERROR"):
        tray.stoppen()  # darf nicht nach aussen werfen
    assert "Tray-Icon-Stopp fehlgeschlagen" in caplog.text


def test_statusfenster_oeffnen_ohne_verdrahtung_loggt_warnung_und_stuerzt_nicht(
    caplog: pytest.LogCaptureFixture,
) -> None:
    """Ticket #178: ohne hauptthread_verdrahten() (z. B. wenn dieser Test
    TrayIcon isoliert ohne HauptFenster instanziiert) darf der Menu-Callback
    nicht abstuerzen, sondern nur eine Warnung loggen."""
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    with caplog.at_level("WARNING"):
        tray._statusfenster_oeffnen()
    assert "hauptthread_verdrahten() wurde" in caplog.text


def test_hilfe_oeffnen_ohne_verdrahtung_loggt_warnung_und_stuerzt_nicht(
    caplog: pytest.LogCaptureFixture,
) -> None:
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    with caplog.at_level("WARNING"):
        tray._hilfe_oeffnen()
    assert "hauptthread_verdrahten() wurde" in caplog.text


def test_hauptthread_verdrahten_delegiert_statusfenster_ueber_ausfuehren_callback() -> (
    None
):
    """Ticket #178: nach hauptthread_verdrahten() muss der Menu-Callback die
    eigentliche Fenstererzeugung ueber den injizierten
    im_hauptthread_ausfuehren-Callback delegieren (Thread-Uebergabe), nicht
    mehr direkt im aufrufenden Thread ausfuehren."""
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    aufgerufene_funktionen: list[Callable[[], None]] = []
    fake_root = object()
    tray.hauptthread_verdrahten(
        fake_root,  # type: ignore[arg-type]  # echtes tk.Misc hier nicht noetig
        aufgerufene_funktionen.append,
    )
    tray._statusfenster_oeffnen()
    assert len(aufgerufene_funktionen) == 1


def test_hauptthread_verdrahten_delegiert_hilfefenster_ueber_ausfuehren_callback() -> (
    None
):
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    aufgerufene_funktionen: list[Callable[[], None]] = []
    fake_root = object()
    tray.hauptthread_verdrahten(
        fake_root,  # type: ignore[arg-type]  # echtes tk.Misc hier nicht noetig
        aufgerufene_funktionen.append,
    )
    tray._hilfe_oeffnen()
    assert len(aufgerufene_funktionen) == 1


def test_hauptfenster_tray_verdrahten_verbindet_root_mit_tray(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Ticket #178: HauptFenster.tray_verdrahten() muss TrayIcon tatsaechlich
    mit der eigenen Tk-Root verbinden -- Realtest gegen echtes tkinter, da
    die eigentliche Absicherung (kein zweiter Tcl-Interpreter mehr) nur mit
    einer echten Tk-Instanz pruefbar ist."""
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    fenster = HauptFenster(
        TrayZustand(), tmp_path / "daten.sqlite", tk_root=tk_session_root
    )
    try:
        fenster.tray_verdrahten(tray)
        assert tray._hauptthread_root is fenster._fenster
        assert tray._im_hauptthread_ausfuehren is not None
    finally:
        fenster._fenster.destroy()


def test_tray_statusfenster_oeffnet_echtes_toplevel_kein_zweiter_interpreter(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Ticket #178, Kern-Realtest gegen echtes tkinter (kein Fake): prueft,
    dass der Tray-Menu-Callback nach ``tray_verdrahten()`` tatsaechlich ein
    ``tk.Toplevel`` DER BESTEHENDEN Root erzeugt statt eines zweiten,
    eigenstaendigen ``tk.Tk()``-Interpreters. Bewusst OHNE echten zweiten
    Thread mit eigenem ``mainloop()`` (ein Versuch dazu erzeugte beim
    Test-Cleanup selbst das Cross-Thread-Tk-Artefakt "Calling Tcl from
    different apartment"/"main thread is not in main loop", das dieser Fix
    eigentlich vermeiden soll -- ein instabiler Testaufbau waere kein
    verlaesslicher Nachweis). ``root.after(0, ...)`` wird stattdessen
    synchron per ``update()`` im selben Thread abgearbeitet, das ist fuer
    die Kernaussage (Toplevel statt zweiter Tk-Interpreter, kein
    Fokus-Diebstahl gemaess G15) ausreichend -- die reine
    Thread-Uebergabe-Delegation selbst ist bereits durch
    ``test_hauptthread_verdrahten_delegiert_statusfenster_ueber_ausfuehren_callback``
    mit einem Fake-Callback abgedeckt."""
    tray = _tray_icon_mit_fake(_FakePystrayIconErfolg())
    fenster = HauptFenster(
        TrayZustand(), tmp_path / "daten.sqlite", tk_root=tk_session_root
    )
    try:
        fenster.tray_verdrahten(tray)
        tray._statusfenster_oeffnen()
        fenster._fenster.update()  # arbeitet den eingereihten after(0, ...) ab

        toplevels = [
            w for w in fenster._fenster.children.values() if isinstance(w, tk.Toplevel)
        ]
        assert len(toplevels) == 1, (
            f"Erwartet genau ein Toplevel-Statusfenster, gefunden: {toplevels}"
        )
        toplevels[0].destroy()
    finally:
        fenster._fenster.destroy()


# -- LoginZustand (Ticket #48, Einloggen-Knopf) ------------------------------
#
# Testkonzept 4.4 Stufe 1: reine Fachlogik, kein tkinter, kein echtes
# TR-064 -- der injizierbare ``verbinder`` (dieselbe Rolle wie
# ``FritzboxVerbinder`` bei ``verbinden_mit_fallback``/``AssistentZustand``)
# faengt sowohl den Erfolgsfall als auch alle drei Fehlerarten ab, analog zu
# test_einrichtung.py.


class _FakeZugriff:
    hat_dsl = True


def _fallback_ok(*_a: object, **_k: object) -> FritzboxZugriff:
    return _FakeZugriff()  # type: ignore[return-value]


def _fallback_scheitert(fehler: Exception) -> object:
    def verbinder(*_a: object, **_k: object) -> FritzboxZugriff:
        raise fehler

    return verbinder


@pytest.fixture
def login_konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="messuser",
        anwendungs_prozessname="Beispielanwendung.exe",
        ping_ziele_wan=("1.1.1.1", "9.9.9.9"),
        datenverzeichnis=tmp_path,
    )


def test_mit_gespeichertem_passwort_erfolgreich(
    login_konfiguration: Konfiguration,
) -> None:
    zustand = LoginZustand(
        login_konfiguration,
        verbinder=_fallback_ok,  # type: ignore[arg-type]
        passwort_lesen_fn=lambda benutzer: "geheim",
    )
    ergebnis = zustand.mit_gespeichertem_passwort()
    assert ergebnis.erfolgreich is True
    assert ergebnis.benutzer == "messuser"
    assert isinstance(ergebnis.zugriff, _FakeZugriff)


def test_mit_gespeichertem_passwort_ohne_eintrag_liefert_fehlertext(
    login_konfiguration: Konfiguration,
) -> None:
    zustand = LoginZustand(
        login_konfiguration,
        verbinder=_fallback_ok,  # type: ignore[arg-type]
        passwort_lesen_fn=lambda benutzer: None,
    )
    ergebnis = zustand.mit_gespeichertem_passwort()
    assert ergebnis.erfolgreich is False
    assert "kein Passwort gespeichert" in (ergebnis.fehlertext or "")


@pytest.mark.parametrize(
    ("fehler", "erwarteter_text"),
    [
        (FritzboxZugangVerweigert("abgelehnt"), "abgelehnt"),
        (FritzboxRechteFehlt("kein Recht"), "Einstellungen"),
        (FritzboxNichtErreichbar("kein Netz"), "nicht gefunden"),
    ],
)
def test_mit_gespeichertem_passwort_fehlerarten(
    login_konfiguration: Konfiguration, fehler: Exception, erwarteter_text: str
) -> None:
    zustand = LoginZustand(
        login_konfiguration,
        verbinder=_fallback_scheitert(fehler),  # type: ignore[arg-type]
        passwort_lesen_fn=lambda benutzer: "geheim",
    )
    ergebnis = zustand.mit_gespeichertem_passwort()
    assert ergebnis.erfolgreich is False
    assert erwarteter_text in (ergebnis.fehlertext or "")
    # Sicherheitsvorgabe (CLAUDE.md/KONZEPT.md §4): kein Passwort im Fehlertext.
    assert "geheim" not in (ergebnis.fehlertext or "")


def test_mit_neuen_zugangsdaten_leeres_passwort_ohne_netzzugriff(
    login_konfiguration: Konfiguration,
) -> None:
    aufrufe: list[str] = []

    def verbinder(*_a: object, **_k: object) -> FritzboxZugriff:
        aufrufe.append("aufgerufen")
        return _FakeZugriff()  # type: ignore[return-value]

    zustand = LoginZustand(login_konfiguration, verbinder=verbinder)  # type: ignore[arg-type]
    ergebnis = zustand.mit_neuen_zugangsdaten("user", "")
    assert ergebnis.erfolgreich is False
    assert "Passwort" in (ergebnis.fehlertext or "")
    assert aufrufe == []  # kein Netzzugriff bei leerem Passwort


def test_mit_neuen_zugangsdaten_erfolgreich_speichert(
    login_konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    gespeichert: dict[str, str] = {}
    monkeypatch.setattr(
        "fritzboxanalyse.konfig.passwort_speichern",
        lambda b, p: gespeichert.update(benutzer=b, passwort=p),
    )
    zustand = LoginZustand(login_konfiguration, verbinder=_fallback_ok)  # type: ignore[arg-type]
    ergebnis = zustand.mit_neuen_zugangsdaten("neuer_benutzer", "neuesgeheim")
    assert ergebnis.erfolgreich is True
    assert ergebnis.benutzer == "neuer_benutzer"
    assert gespeichert == {"benutzer": "neuer_benutzer", "passwort": "neuesgeheim"}
    inhalt = (login_konfiguration.datenverzeichnis / "konfig.ini").read_text(
        encoding="utf-8"
    )
    assert "benutzer = neuer_benutzer" in inhalt


@pytest.mark.parametrize(
    "fehler",
    [
        FritzboxZugangVerweigert("abgelehnt"),
        FritzboxRechteFehlt("kein Recht"),
        FritzboxNichtErreichbar("kein Netz"),
    ],
)
def test_mit_neuen_zugangsdaten_fehlerfall_speichert_nicht(
    login_konfiguration: Konfiguration,
    monkeypatch: pytest.MonkeyPatch,
    fehler: Exception,
) -> None:
    aufrufe: list[str] = []
    monkeypatch.setattr(
        "fritzboxanalyse.konfig.passwort_speichern",
        lambda b, p: aufrufe.append("gespeichert"),
    )
    zustand = LoginZustand(
        login_konfiguration, verbinder=_fallback_scheitert(fehler)  # type: ignore[arg-type]
    )
    ergebnis = zustand.mit_neuen_zugangsdaten("user", "falsch")
    assert ergebnis.erfolgreich is False
    assert aufrufe == []  # kein Speichern bei fehlgeschlagenem Live-Test
    # Konfig-Datei darf nicht durch benutzer_speichern() veraendert worden sein.
    ini_pfad = login_konfiguration.datenverzeichnis / "konfig.ini"
    assert not ini_pfad.is_file()


# -- BerichtZeitraumZustand (Ticket #59) --------------------------------------


def test_berichtzeitraum_letzte_30_tage_liefert_none() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    ergebnis = zustand.zeitraum_ermitteln(BerichtZeitraumModus.LETZTE_30_TAGE)
    assert ergebnis is None


def _lokale_mitternacht_als_utc(tag: int, monat: int, jahr: int) -> datetime:
    """Testhilfsfunktion: erwartete UTC-Zeit fuer lokale Mitternacht eines
    Datums, ueber denselben DST-bewussten Mechanismus wie ``_datum_parsen``
    selbst (``time.mktime``) -- portabel unabhaengig von der Zeitzone des
    Testrechners und vom aktuellen Testzeitpunkt (Ticket #145, Akzeptanz-
    kriterium b: Sommer- UND Winterzeit-Fall real pruefen, nicht nur die
    Zeitzone zum Testzeitpunkt)."""
    naiv = datetime(jahr, monat, tag)
    return datetime.fromtimestamp(time.mktime(naiv.timetuple()), tz=UTC)


def test_berichtzeitraum_von_bis_jetzt() -> None:
    zustand = BerichtZeitraumZustand(
        jetzt=lambda: datetime(2026, 7, 22, 10, 0, tzinfo=UTC)
    )
    von, bis = zustand.zeitraum_ermitteln(
        BerichtZeitraumModus.VON_BIS_JETZT, von_text="01.07.2026"
    )
    assert von == _lokale_mitternacht_als_utc(1, 7, 2026)
    assert bis == datetime(2026, 7, 22, 10, 0, tzinfo=UTC)


def test_berichtzeitraum_von_bis_datum() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    von, bis = zustand.zeitraum_ermitteln(
        BerichtZeitraumModus.VON_BIS_DATUM, von_text="01.07.2026", bis_text="15.07.2026"
    )
    assert von == _lokale_mitternacht_als_utc(1, 7, 2026)
    assert bis == _lokale_mitternacht_als_utc(15, 7, 2026)


def test_berichtzeitraum_datum_sommerzeit_und_winterzeit_beide_korrekt() -> None:
    # Ticket #145: reale Abweichung war UTC-Mitternacht statt LOKALER
    # Mitternacht -- ohne Fix waere von == datetime(2026, 1, 15, tzinfo=UTC)
    # bzw. datetime(2026, 7, 15, tzinfo=UTC) (der urspruengliche Bug).
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 12, 31, tzinfo=UTC))

    von_winter, _ = zustand.zeitraum_ermitteln(
        BerichtZeitraumModus.VON_BIS_JETZT, von_text="15.01.2026"
    )
    von_sommer, _ = zustand.zeitraum_ermitteln(
        BerichtZeitraumModus.VON_BIS_JETZT, von_text="15.07.2026"
    )

    assert von_winter == _lokale_mitternacht_als_utc(15, 1, 2026)
    assert von_sommer == _lokale_mitternacht_als_utc(15, 7, 2026)
    # Die beiden Offsets unterscheiden sich um genau 1h (MEZ vs. MESZ) --
    # waere der Bug noch vorhanden (stures UTC), waeren beide Werte gleich
    # (Mitternacht exakt), das haette diesen Unterschied nicht gezeigt.
    assert (von_winter - datetime(2026, 1, 15, tzinfo=UTC)) != (
        von_sommer - datetime(2026, 7, 15, tzinfo=UTC)
    )


def test_berichtzeitraum_von_bis_datum_ende_vor_anfang_ist_fehler() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    with pytest.raises(BerichtZeitraumFehler, match="Enddatum"):
        zustand.zeitraum_ermitteln(
            BerichtZeitraumModus.VON_BIS_DATUM,
            von_text="15.07.2026",
            bis_text="01.07.2026",
        )


def test_berichtzeitraum_seit_programmstart_ohne_wert_ist_fehler() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    with pytest.raises(BerichtZeitraumFehler, match="Programmstart"):
        zustand.zeitraum_ermitteln(BerichtZeitraumModus.SEIT_PROGRAMMSTART)


def test_berichtzeitraum_seit_programmstart() -> None:
    zustand = BerichtZeitraumZustand(
        jetzt=lambda: datetime(2026, 7, 22, 10, 0, tzinfo=UTC),
        programmstart=datetime(2026, 7, 22, 8, 0, tzinfo=UTC),
    )
    von, bis = zustand.zeitraum_ermitteln(BerichtZeitraumModus.SEIT_PROGRAMMSTART)
    assert von == datetime(2026, 7, 22, 8, 0, tzinfo=UTC)
    assert bis == datetime(2026, 7, 22, 10, 0, tzinfo=UTC)


def test_berichtzeitraum_ungueltiges_datumsformat_ist_fehler() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    with pytest.raises(BerichtZeitraumFehler, match="TT.MM.JJJJ"):
        zustand.zeitraum_ermitteln(
            BerichtZeitraumModus.VON_BIS_JETZT, von_text="22. Juli 2026"
        )


def test_berichtzeitraum_leeres_datumsfeld_ist_fehler() -> None:
    zustand = BerichtZeitraumZustand(jetzt=lambda: datetime(2026, 7, 22, tzinfo=UTC))
    with pytest.raises(BerichtZeitraumFehler):
        zustand.zeitraum_ermitteln(BerichtZeitraumModus.VON_BIS_JETZT, von_text="")


def test_bericht_erstellen_mit_explizitem_zeitraum_ignoriert_30_tage(
    tmp_path: Path,
) -> None:
    # Ereignis liegt ausserhalb der Standard-30-Tage, aber innerhalb des
    # explizit gewaehlten Zeitraums -- muss trotzdem erscheinen. Ein
    # Leitungs-Ereignis (statt eines Stoerungs-Markers, Ticket #98:
    # Marker allein erzeugen seit v2.11 kein Einzelverdikt mehr und
    # erscheinen nicht in der Verdikt-Tabelle) pruefte hier weiterhin
    # gezielt die Zeitraum-Filterung selbst.
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as sp:
        sp.ereignis_schreiben(
            EreignisTyp.RECONNECT, ts="2026-01-01T12:00:00+00:00"
        )
    zeitraum = (
        datetime(2025, 12, 1, tzinfo=UTC),
        datetime(2026, 2, 1, tzinfo=UTC),
    )
    pfad = bericht_erstellen(
        db_pfad,
        tmp_path / "Desktop",
        jetzt=_JETZT,
        zeitraum=zeitraum,
    )
    inhalt = pfad.read_text(encoding="utf-8")
    # Ticket #119: Zeitpunkt wird als Lokalzeit angezeigt, nicht als roher
    # UTC-ISO-String.
    erwartet = (
        datetime(2026, 1, 1, 12, 0, tzinfo=UTC)
        .astimezone()
        .strftime("%d.%m.%Y %H:%M:%S")
    )
    assert erwartet in inhalt


# -- Mini-Zeitstrahl (Ticket #62) ---------------------------------------------


def test_mini_zeitstrahl_marker_leere_liste() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    assert _mini_zeitstrahl_marker([], jetzt, fenster_minuten=30) == []


def test_mini_zeitstrahl_marker_innerhalb_fenster() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    eintrag = EreignisEintrag(jetzt - timedelta(minutes=15), EreignisTyp.RECONNECT)
    marker = _mini_zeitstrahl_marker([eintrag], jetzt, fenster_minuten=30)
    assert len(marker) == 1
    anteil, geliefert = marker[0]
    assert geliefert is eintrag
    assert 0.4 < anteil < 0.6  # 15 von 30 Minuten -> ungefaehr Mitte


def test_mini_zeitstrahl_marker_ausserhalb_fenster_wird_ausgelassen() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    zu_alt = EreignisEintrag(jetzt - timedelta(minutes=45), EreignisTyp.RECONNECT)
    marker = _mini_zeitstrahl_marker([zu_alt], jetzt, fenster_minuten=30)
    assert marker == []


def test_mini_zeitstrahl_marker_genau_am_fensteranfang() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    eintrag = EreignisEintrag(jetzt - timedelta(minutes=30), EreignisTyp.RECONNECT)
    marker = _mini_zeitstrahl_marker([eintrag], jetzt, fenster_minuten=30)
    assert len(marker) == 1
    assert marker[0][0] == pytest.approx(0.0)


def test_mini_zeitstrahl_marker_genau_jetzt() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    eintrag = EreignisEintrag(jetzt, EreignisTyp.RECONNECT)
    marker = _mini_zeitstrahl_marker([eintrag], jetzt, fenster_minuten=30)
    assert len(marker) == 1
    assert marker[0][0] == pytest.approx(1.0)


def test_mini_zeitstrahl_marker_mehrere_sortierbar() -> None:
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    eintraege = [
        EreignisEintrag(jetzt - timedelta(minutes=5), EreignisTyp.RECONNECT),
        EreignisEintrag(jetzt - timedelta(minutes=20), EreignisTyp.STOERUNG_MANUELL),
    ]
    marker = _mini_zeitstrahl_marker(eintraege, jetzt, fenster_minuten=30)
    assert len(marker) == 2


def test_mini_zeitstrahl_farbe_delta_ereignisse_rot() -> None:
    assert _mini_zeitstrahl_farbe(EreignisTyp.STOERUNG_MANUELL) == "#c62828"
    assert _mini_zeitstrahl_farbe(EreignisTyp.STOERUNG_VERMUTET) == "#c62828"


def test_mini_zeitstrahl_farbe_leitungsereignisse_lila() -> None:
    for typ in (
        EreignisTyp.RECONNECT,
        EreignisTyp.RESYNC,
        EreignisTyp.FEHLERBURST,
        EreignisTyp.PING_VERLUST_WAN,
        EreignisTyp.PING_VERLUST_LAN,
        EreignisTyp.LATENZSPITZE,
    ):
        assert _mini_zeitstrahl_farbe(typ) == "#6a1b9a"


def test_mini_zeitstrahl_marker_null_minuten_kein_absturz() -> None:
    # G10-Selbstreview-Fund: fenster_minuten=0 wuerde ohne Schutz eine
    # ZeroDivisionError werfen (theoretischer Randfall, die einzige
    # Aufrufstelle nutzt die feste Konstante MINI_ZEITSTRAHL_FENSTER_MINUTEN).
    jetzt = datetime(2026, 7, 22, 10, 30, tzinfo=UTC)
    eintrag = EreignisEintrag(jetzt, EreignisTyp.RECONNECT)
    marker = _mini_zeitstrahl_marker([eintrag], jetzt, fenster_minuten=0)
    assert len(marker) == 1


# -- _live_ping_graph_punkte (Ticket #161, EPIC #159) ------------------------


def test_live_ping_graph_punkte_filtert_ausserhalb_des_fensters() -> None:
    jetzt = datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
    messungen = [
        Messung(
            ts="2026-07-28T12:00:00+00:00", quelle="ping:fritz.box",
            metrik="rtt_ms", wert=5.0,
        ),
        Messung(
            ts="2026-07-28T11:00:00+00:00", quelle="ping:fritz.box",
            metrik="rtt_ms", wert=100.0,
        ),
    ]
    punkte = _live_ping_graph_punkte(messungen, jetzt, fenster_minuten=30)
    assert len(punkte) == 1
    assert punkte[0][1] == 5.0


def test_live_ping_graph_punkte_sortiert_chronologisch() -> None:
    jetzt = datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
    messungen = [
        Messung(
            ts="2026-07-28T12:20:00+00:00", quelle="ping:fritz.box",
            metrik="rtt_ms", wert=8.0,
        ),
        Messung(
            ts="2026-07-28T12:05:00+00:00", quelle="ping:fritz.box",
            metrik="rtt_ms", wert=5.0,
        ),
    ]
    punkte = _live_ping_graph_punkte(messungen, jetzt, fenster_minuten=30)
    assert [wert for _, wert in punkte] == [5.0, 8.0]
    assert punkte[0][0] < punkte[1][0]


def test_live_ping_graph_punkte_leere_liste() -> None:
    jetzt = datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
    assert _live_ping_graph_punkte([], jetzt, fenster_minuten=30) == []


def test_live_ping_graph_punkte_null_minuten_kein_absturz() -> None:
    # Analog zu test_mini_zeitstrahl_marker_null_minuten_kein_absturz --
    # derselbe theoretische Randfall, dieselbe Schutzmassnahme.
    jetzt = datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
    messung = Messung(
        ts=jetzt.isoformat(), quelle="ping:fritz.box", metrik="rtt_ms", wert=5.0
    )
    punkte = _live_ping_graph_punkte([messung], jetzt, fenster_minuten=0)
    assert len(punkte) == 1


def _alle_label_texte(widget: tk.Widget) -> list[str]:
    texte = []
    for kind in widget.winfo_children():
        if isinstance(kind, tk.Label):
            texte.append(str(kind.cget("text")))
        texte.extend(_alle_label_texte(kind))
    return texte


def test_ereignisliste_sortierrichtung_ist_im_fenster_beschriftet(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """EPIC #151 / Ticket #152: die Sortierrichtung der Live-Ereignisliste
    (neueste Eintraege oben, Ticket #50/#57) war bisher nirgends im Fenster
    selbst erkennbar -- Ausloeser war ein echtes Missverstaendnis zwischen
    Joerg und dem Agenten bei Ticket #150. Realtest (Testkonzept-Stufe 4,
    fokus-neutral): das Fenster wird instanziiert, aber nie in den
    Vordergrund geholt/mainloop() gestartet -- nur die Widget-Struktur wird
    geprueft, danach sofort zerstoert."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad):
        pass
    fenster = HauptFenster(TrayZustand(jetzt=Uhr()), db_pfad, tk_root=tk_session_root)
    try:
        texte = _alle_label_texte(fenster._fenster)
        assert any("neueste" in t.lower() for t in texte), (
            f"Kein Label erklaert die Sortierrichtung der Ereignisliste,"
            f" gefundene Label-Texte: {texte}"
        )
    finally:
        fenster._fenster.destroy()


def test_mini_zeitstrahl_hat_zeitachse_und_farblegende_im_fenster(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """EPIC #151 / Ticket #153: der Mini-Zeitstrahl zeigte weder das
    dargestellte Zeitfenster noch die Bedeutung der Punktfarben im Fenster
    selbst -- die Legende gab es bisher nur im separaten HTML-Bericht.
    Realtest (Testkonzept-Stufe 4, fokus-neutral, analog Ticket #152)."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad):
        pass
    fenster = HauptFenster(TrayZustand(jetzt=Uhr()), db_pfad, tk_root=tk_session_root)
    try:
        texte = _alle_label_texte(fenster._fenster)
        assert any("jetzt" in t.lower() for t in texte), (
            f"Keine Zeitachsen-Beschriftung gefunden, Label-Texte: {texte}"
        )
        assert any("min" in t.lower() for t in texte), (
            f"Keine Zeitfenster-Groesse gefunden, Label-Texte: {texte}"
        )
        assert any("leitungs-ereignis" in t.lower() for t in texte), (
            f"Keine Farblegende fuer Leitungs-Ereignisse gefunden,"
            f" Label-Texte: {texte}"
        )
        assert any("störungs-marker" in t.lower() for t in texte), (
            f"Keine Farblegende fuer Stoerungs-Marker gefunden,"
            f" Label-Texte: {texte}"
        )
    finally:
        fenster._fenster.destroy()


def test_ereignisliste_zeigt_bei_initialer_mehrfach_befuellung_neuestes_oben(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Ticket #157 (G10-Fund, entdeckt per Nutzer-Screenshot): ein
    zusaetzliches ``reversed(zeilen)`` in ``_ereignisliste_befuellen``/
    ``_ereignisliste_aktualisieren`` kehrte die von
    ``_zeilen_mit_datumstrennzeilen`` bereits fertig sortierten Zeilen ein
    zweites Mal um. Bei genau EINEM Eintrag fiel das nicht auf (Grund,
    warum die bisherigen Tests den Bug nicht fanden) -- erst bei MEHREREN
    gleichzeitig neuen Eintraegen (hier: initiale Befuellung aus der
    Datenbank mit drei Ereignissen) zeigte sich, dass das AELTESTE oben
    landete statt des NEUESTEN. Realtest gegen eine echte Datenbank mit
    echten Ereignissen, nicht nur gegen die reine Zeilen-Berechnung."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as speicher:
        speicher.ereignis_schreiben(
            EreignisTyp.RECONNECT, ts="2026-07-28T10:00:00+00:00"
        )
        speicher.ereignis_schreiben(
            EreignisTyp.RESYNC, ts="2026-07-28T11:00:00+00:00"
        )
        speicher.ereignis_schreiben(
            EreignisTyp.RECONNECT, ts="2026-07-28T12:00:00+00:00"
        )
    # wanduhr() ist von jetzt() (monotone Sekunden fuer Intervall-
    # vergleiche) unabhaengig und bestimmt das 24h-Ladefenster der
    # initialen Befuellung -- muss explizit auf einen Zeitpunkt nach den
    # Test-Ereignissen gesetzt werden, sonst fallen sie ausserhalb des
    # Zeitfensters und der Test wuerde am realen Kalenderdatum haengen.
    fenster = HauptFenster(
        TrayZustand(
            jetzt=Uhr(), wanduhr=lambda: datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
        ),
        db_pfad,
        tk_root=tk_session_root,
    )
    try:
        eintraege = list(fenster._ereignisliste.get(0, tk.END))
        zeilen_mit_zeit = [z for z in eintraege if not z.startswith("—")]
        assert len(zeilen_mit_zeit) == 3
        zeiten = [z.split(" — ")[0] for z in zeilen_mit_zeit]
        assert zeiten == sorted(zeiten, reverse=True), (
            f"Ereignisse sind nicht neueste-zuerst sortiert: {zeilen_mit_zeit}"
        )
    finally:
        fenster._fenster.destroy()


def test_ereignisliste_zeigt_keine_latenzspitze_bei_initialer_befuellung(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Ticket #160 (EPIC #159): LATENZSPITZE flutete das Live-Log ohne
    Ursachenaussage und verdraengte wichtigere Ereignisse. Realtest gegen
    eine echte Datenbank mit gemischten Ereignistypen -- LATENZSPITZE darf
    in der sichtbaren Liste nicht auftauchen, andere Typen schon."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as speicher:
        speicher.ereignis_schreiben(
            EreignisTyp.RECONNECT, ts="2026-07-28T10:00:00+00:00"
        )
        speicher.ereignis_schreiben(
            EreignisTyp.LATENZSPITZE, ts="2026-07-28T10:30:00+00:00"
        )
        speicher.ereignis_schreiben(
            EreignisTyp.RESYNC, ts="2026-07-28T11:00:00+00:00"
        )
    fenster = HauptFenster(
        TrayZustand(
            jetzt=Uhr(), wanduhr=lambda: datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
        ),
        db_pfad,
        tk_root=tk_session_root,
    )
    try:
        eintraege = list(fenster._ereignisliste.get(0, tk.END))
        zeilen_mit_zeit = [z for z in eintraege if not z.startswith("—")]
        assert len(zeilen_mit_zeit) == 2, (
            f"Erwartet 2 Eintraege (LATENZSPITZE gefiltert), gefunden:"
            f" {zeilen_mit_zeit}"
        )
        assert not any("langsame Verbindung" in z for z in zeilen_mit_zeit), (
            f"LATENZSPITZE-Meldung erscheint trotzdem im Live-Log:"
            f" {zeilen_mit_zeit}"
        )
    finally:
        fenster._fenster.destroy()


def test_ereignisliste_zeigt_keine_latenzspitze_bei_laufender_aktualisierung(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Wie oben, aber fuer den periodischen Aktualisierungspfad
    (_ereignisliste_aktualisieren) statt der initialen Befuellung -- beide
    Pfade nutzen denselben Filter, werden aber unabhaengig getestet, da
    sie unterschiedliche Datenquellen haben (DB vs. TrayZustand-Deque)."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad):
        pass
    zustand = TrayZustand(
        jetzt=Uhr(), wanduhr=lambda: datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
    )
    fenster = HauptFenster(zustand, db_pfad, tk_root=tk_session_root)
    try:
        zustand.ereignis_gemeldet(EreignisTyp.RECONNECT)
        zustand.ereignis_gemeldet(EreignisTyp.LATENZSPITZE)
        zustand.ereignis_gemeldet(EreignisTyp.RESYNC)
        fenster._ereignisliste_aktualisieren()
        eintraege = list(fenster._ereignisliste.get(0, tk.END))
        zeilen_mit_zeit = [z for z in eintraege if not z.startswith("—")]
        assert len(zeilen_mit_zeit) == 2
        assert not any("langsame Verbindung" in z for z in zeilen_mit_zeit)
    finally:
        fenster._fenster.destroy()


def test_live_ping_graph_hat_zeitachse_und_beschriftung_im_fenster(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Ticket #161 (EPIC #159): der Live-Ping-Graph ersetzt die entfernte
    LATENZSPITZE-Einzelmeldung (Ticket #160) durch eine kontinuierliche
    Darstellung. Realtest (Testkonzept-Stufe 4, fokus-neutral, analog
    Ticket #153) -- Zeitachse und Y-Achsen-Beschriftung muessen von
    Anfang an vorhanden sein (Lehre aus EPIC #151, wo beides erst
    nachtraeglich ergaenzt werden musste)."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad):
        pass
    fenster = HauptFenster(
        TrayZustand(
            jetzt=Uhr(), wanduhr=lambda: datetime(2026, 7, 28, 12, 30, tzinfo=UTC)
        ),
        db_pfad,
        tk_root=tk_session_root,
    )
    try:
        texte = _alle_label_texte(fenster._fenster)
        assert any("antwortzeit" in t.lower() for t in texte), (
            f"Kein Titel-Label fuer den Live-Ping-Graph gefunden,"
            f" Label-Texte: {texte}"
        )
        # Zwei "vor X Min"/"jetzt"-Paare erwartet: eines vom bestehenden
        # Mini-Zeitstrahl (Ticket #153), eines vom neuen Live-Ping-Graph.
        assert sum(1 for t in texte if t == "jetzt") == 2
    finally:
        fenster._fenster.destroy()


def test_live_ping_graph_zeigt_reale_messwerte_im_canvas(
    tmp_path: Path, tk_session_root: tk.Tk
) -> None:
    """Wie oben, aber prueft zusaetzlich, dass echte RTT-Messungen aus der
    Datenbank tatsaechlich als Achsenbeschriftung ankommen -- nicht nur,
    dass die statischen Labels existieren.

    Ticket #162 (Nutzerfeedback per Screenshot 2026-07-28): die Min/Max-
    Beschriftung stand zunaechst IM Canvas (create_text) und konnte von
    der RTT-Linie ueberdeckt werden -- sie steht jetzt als eigenes Label
    UNTERHALB des Canvas, das Canvas selbst enthaelt nur noch die reine
    Linie/den Punkt."""
    db_pfad = tmp_path / "daten.sqlite"
    with Speicher(db_pfad) as speicher:
        for i in range(12):
            speicher.messung_schreiben(
                "ping:fritz.box",
                "rtt_ms",
                5.0 + (i % 4) * 3,
                ts=f"2026-07-28T12:{i:02d}:00+00:00",
            )
    fenster = HauptFenster(
        TrayZustand(
            jetzt=Uhr(), wanduhr=lambda: datetime(2026, 7, 28, 12, 20, tzinfo=UTC)
        ),
        db_pfad,
        tk_root=tk_session_root,
    )
    try:
        label_text = fenster._live_ping_graph_werte_label.cget("text")
        assert "langsamste" in label_text, label_text
        assert "schnellste" in label_text, label_text
        canvas_typen = {
            fenster._live_ping_graph.type(item)
            for item in fenster._live_ping_graph.find_all()
        }
        assert "text" not in canvas_typen, (
            "Beschriftung liegt wieder im Canvas -- kann von der RTT-Linie"
            " ueberdeckt werden (Regression zu Ticket #162)"
        )
        assert "line" in canvas_typen, (
            "Keine Linie/kein Punkt fuer die RTT-Werte gezeichnet"
        )
    finally:
        fenster._fenster.destroy()
