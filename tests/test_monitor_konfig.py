"""Tests fuer Ping-/Tasklist-Parsing und Konfiguration (ohne Netz/Keyring)."""

from pathlib import Path

import pytest

from fritzboxanalyse import konfig
from fritzboxanalyse.konfig import (
    AnwendungsMarkerModus,
    KonfigFehler,
    anwendungs_marker_speichern,
    konfiguration_laden,
    pfad_zu_prozessname,
)
from fritzboxanalyse.monitor import (
    parse_ping_ausgabe,
    prozess_laeuft_in_tasklist,
)

PING_DE_OK = """
Ping wird ausgefuehrt fuer 1.1.1.1 mit 32 Bytes Daten:
Antwort von 1.1.1.1: Bytes=32 Zeit=14ms TTL=57

Ping-Statistik fuer 1.1.1.1:
    Pakete: Gesendet = 1, Empfangen = 1, Verloren = 0
"""

PING_DE_UNTER_1MS = "Antwort von 192.168.178.1: Bytes=32 Zeit<1ms TTL=64\n"

PING_EN_OK = "Reply from 9.9.9.9: bytes=32 time=23ms TTL=58\n"

PING_DE_UNERREICHBAR = """
Ping wird ausgefuehrt fuer 10.0.0.1 mit 32 Bytes Daten:
Antwort von 192.168.178.20: Zielhost nicht erreichbar.
"""

PING_DE_TIMEOUT = "Zeitueberschreitung der Anforderung.\n"

TASKLIST_MIT_PROZESS = '"Beispielanwendung.exe","4711","Console","1","2.096.128 K"\n'
TASKLIST_LEER_DE = (
    "INFO: Es werden keine Aufgaben mit den angegebenen Kriterien ausgefuehrt.\n"
)


def test_ping_deutsch_mit_rtt() -> None:
    assert parse_ping_ausgabe(PING_DE_OK) == 14.0


def test_ping_deutsch_unter_1ms() -> None:
    assert parse_ping_ausgabe(PING_DE_UNTER_1MS) == 1.0


def test_ping_englisch() -> None:
    assert parse_ping_ausgabe(PING_EN_OK) == 23.0


def test_ping_zielhost_nicht_erreichbar_ist_verlust() -> None:
    # Exit-Code waere 0 - massgeblich ist das fehlende TTL=.
    assert parse_ping_ausgabe(PING_DE_UNERREICHBAR) is None


def test_ping_timeout_ist_verlust() -> None:
    assert parse_ping_ausgabe(PING_DE_TIMEOUT) is None


def test_tasklist_findet_prozess() -> None:
    assert prozess_laeuft_in_tasklist(TASKLIST_MIT_PROZESS, "Beispielanwendung.exe")


def test_tasklist_gross_klein_egal() -> None:
    assert prozess_laeuft_in_tasklist(TASKLIST_MIT_PROZESS, "BEISPIELANWENDUNG.exe")


def test_tasklist_leer_ist_kein_prozess() -> None:
    assert not prozess_laeuft_in_tasklist(TASKLIST_LEER_DE, "Beispielanwendung.exe")


def test_konfiguration_legt_standard_ini_an(tmp_path: Path) -> None:
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert (tmp_path / "konfig.ini").is_file()
    assert k.fritzbox_adresse == "fritz.box"
    assert k.fritzbox_fallback_adresse == "192.168.178.1"
    # Kein Anwendungs-Marker (§5.3) vorausgewaehlt -- die Leitungs-
    # ueberwachung ist die Primaerfunktion, unabhaengig von einer Anwendung.
    assert k.anwendungs_prozessname == ""
    assert k.db_pfad == tmp_path / "daten.sqlite"


def test_konfiguration_liest_vorhandene_ini(tmp_path: Path) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = 192.168.10.1\nbenutzer = messuser\n"
        "[anwendung]\nprozessname = Anders.exe\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.fritzbox_adresse == "192.168.10.1"
    assert k.fritzbox_benutzer == "messuser"
    assert k.anwendungs_prozessname == "Anders.exe"


def test_konfiguration_liest_alte_spiel_sektion_abwaertskompatibel(
    tmp_path: Path,
) -> None:
    # Aeltere Installationen kennen noch die Sektion "spiel" statt
    # "anwendung" -- muss weiterhin gelesen werden koennen.
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = 192.168.10.1\n"
        "[spiel]\nprozessname = Altbestand.exe\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_prozessname == "Altbestand.exe"


# -- Anwendungs-Marker-Modus (Ticket #109) -----------------------------------


def test_konfiguration_default_modus_ist_aus(tmp_path: Path) -> None:
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS


def test_konfiguration_liest_expliziten_modus(tmp_path: Path) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\n"
        "[anwendung]\nprozessname = Spiel.exe\nmodus = manuell\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Spiel.exe"


def test_konfiguration_liest_modus_automatisch(tmp_path: Path) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\n"
        "[anwendung]\nmodus = automatisch\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUTOMATISCH


def test_konfiguration_migriert_alten_bestand_mit_prozessname_zu_manuell(
    tmp_path: Path,
) -> None:
    # Aeltere INI (vor Ticket #109) kennt kein modus-Feld -- ein bereits
    # aktiver Prozessname muss weiterhin als aktiver Marker gelten, das
    # Verhalten darf sich beim Umstieg nicht stillschweigend aendern.
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\n"
        "[anwendung]\nprozessname = Altbestand.exe\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Altbestand.exe"


def test_konfiguration_migriert_alten_bestand_ohne_prozessname_zu_aus(
    tmp_path: Path,
) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\n[anwendung]\nprozessname = \n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS


def test_konfiguration_unbekannter_modus_faellt_auf_migrationslogik_zurueck(
    tmp_path: Path,
) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\n"
        "[anwendung]\nprozessname = X.exe\nmodus = quatsch\n",
        encoding="utf-8",
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    # Kein Absturz, kein stiller Datenverlust: faellt auf denselben Pfad
    # wie ein fehlendes modus-Feld zurueck.
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL


def test_konfiguration_modus_roundtrip_ueber_neu_schreiben(tmp_path: Path) -> None:
    # Erstanlage (kein modus-Feld vorhanden) schreibt den Default-Modus
    # explizit in die neu erzeugte INI.
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS
    inhalt = (tmp_path / "konfig.ini").read_text(encoding="utf-8")
    assert "modus = aus" in inhalt


# -- Pfad-zu-Prozessname und anwendungs_marker_speichern (Ticket #110) -------


def test_pfad_zu_prozessname_extrahiert_dateinamen() -> None:
    assert pfad_zu_prozessname(r"C:\Spiele\Beispielspiel.exe") == "Beispielspiel.exe"


def test_pfad_zu_prozessname_mit_bereits_reinem_namen() -> None:
    assert pfad_zu_prozessname("notepad.exe") == "notepad.exe"


def test_pfad_zu_prozessname_mit_leerzeichen_im_pfad() -> None:
    pfad = r"C:\Program Files\Firma XY\Anwendung Name.exe"
    assert pfad_zu_prozessname(pfad) == "Anwendung Name.exe"


def test_anwendungs_marker_speichern_neue_ini(tmp_path: Path) -> None:
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Spiel.exe"
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.MANUELL
    assert k.anwendungs_prozessname == "Spiel.exe"


def test_anwendungs_marker_speichern_ueberschreibt_bestehenden_wert(
    tmp_path: Path,
) -> None:
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Erstes.exe"
    )
    anwendungs_marker_speichern(
        tmp_path, AnwendungsMarkerModus.MANUELL, "Zweites.exe"
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.anwendungs_prozessname == "Zweites.exe"


def test_anwendungs_marker_speichern_laesst_fritzbox_sektion_unberuehrt(
    tmp_path: Path,
) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = 192.168.10.1\nbenutzer = messuser\n",
        encoding="utf-8",
    )
    anwendungs_marker_speichern(tmp_path, AnwendungsMarkerModus.AUS)
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert k.fritzbox_adresse == "192.168.10.1"
    assert k.fritzbox_benutzer == "messuser"
    assert k.anwendungs_marker_modus == AnwendungsMarkerModus.AUS


def test_defekte_ini_meldet_konfigfehler(tmp_path: Path) -> None:
    (tmp_path / "konfig.ini").write_text("[fritzbox\nkaputt", encoding="utf-8")
    with pytest.raises(KonfigFehler, match="defekt"):
        konfiguration_laden(datenverzeichnis=tmp_path)


def test_passwort_roundtrip_mit_fake_keyring(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ablage: dict[tuple[str, str], str] = {}
    monkeypatch.setattr(
        konfig.keyring,
        "set_password",
        lambda dienst, nutzer, pw: ablage.__setitem__((dienst, nutzer), pw),
    )
    monkeypatch.setattr(
        konfig.keyring,
        "get_password",
        lambda dienst, nutzer: ablage.get((dienst, nutzer)),
    )
    konfig.passwort_speichern("messuser", "geheim")
    assert konfig.passwort_lesen("messuser") == "geheim"
    assert ("fritzboxanalyse", "messuser") in ablage


def test_leeres_passwort_wird_abgelehnt() -> None:
    with pytest.raises(KonfigFehler, match="Leeres Passwort"):
        konfig.passwort_speichern("messuser", "")


def test_zugangsdaten_bekannt_ohne_passwort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(konfig.keyring, "get_password", lambda dienst, nutzer: None)
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert konfig.zugangsdaten_bekannt(k) is False


def test_zugangsdaten_bekannt_mit_passwort(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        konfig.keyring, "get_password", lambda dienst, nutzer: "geheim"
    )
    k = konfiguration_laden(datenverzeichnis=tmp_path)
    assert konfig.zugangsdaten_bekannt(k) is True


# -- Regressionstests Reallauf-Abstuerze (Ticket #21) ------------------------


def test_dekodiere_oem_cp850_bytes_ohne_absturz() -> None:
    from fritzboxanalyse.monitor import dekodiere_konsolenausgabe

    # cp850: 0x81 = ue ("Zeit\x81berschreitung") - stuerzte mit cp1252 ab.
    roh = b"Zeit\x81berschreitung der Anforderung.\r\n"
    text = dekodiere_konsolenausgabe(roh)
    assert "berschreitung" in text


def test_dekodiere_none_und_leer() -> None:
    from fritzboxanalyse.monitor import dekodiere_konsolenausgabe, parse_ping_ausgabe

    assert dekodiere_konsolenausgabe(None) == ""
    assert dekodiere_konsolenausgabe(b"") == ""
    assert parse_ping_ausgabe(dekodiere_konsolenausgabe(None)) is None


def test_dekodierte_antwortzeile_bleibt_parsebar() -> None:
    from fritzboxanalyse.monitor import dekodiere_konsolenausgabe, parse_ping_ausgabe

    roh = "Antwort von 1.1.1.1: Bytes=32 Zeit=14ms TTL=57\r\n".encode("cp850")
    assert parse_ping_ausgabe(dekodiere_konsolenausgabe(roh)) == 14.0


def test_paralleles_oeffnen_derselben_db(tmp_path: Path) -> None:
    import threading

    from fritzboxanalyse.speicher import Speicher

    pfad = tmp_path / "daten.sqlite"
    fehler: list[Exception] = []

    def arbeiter(n: int) -> None:
        try:
            with Speicher(pfad) as sp:
                for i in range(20):
                    sp.messung_schreiben(f"t{n}", "wert", float(i))
        except Exception as exc:  # noqa: BLE001 - Testsammlung aller Fehler
            fehler.append(exc)

    threads = [threading.Thread(target=arbeiter, args=(n,)) for n in range(3)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=30)
    assert fehler == []
    with Speicher(pfad) as sp:
        werte = sp.messungen_lesen("wert", "0", "9999")
    assert len(werte) == 60
