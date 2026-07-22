"""Tests des Anmeldeflusses (Dialog, Live-Test vor Speicherung, Aenderung)."""

from pathlib import Path

import pytest

from fritzboxanalyse import konfig
from fritzboxanalyse.__main__ import zugangsdaten_dialog
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import Konfiguration, benutzer_speichern


@pytest.fixture
def konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="alt-user",
        anwendungs_prozessname="Beispielanwendung.exe",
        ping_ziele_wan=("1.1.1.1", "9.9.9.9"),
        datenverzeichnis=tmp_path,
    )


class FakeZugriff:
    """Platzhalter fuer einen verbundenen FritzboxZugriff."""


def verbinder_ok(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
    return FakeZugriff()  # type: ignore[return-value]


def verbinder_ablehnend(
    adresse: str, benutzer: str | None, passwort: str
) -> FritzboxZugriff:
    raise FritzboxZugangVerweigert("abgelehnt")


def test_dialog_erfolg_beim_ersten_versuch(konfiguration: Konfiguration) -> None:
    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="alt-user",
        verbinder=verbinder_ok,
        eingabe=lambda _: "messuser",
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is not None
    benutzer, passwort, zugriff = ergebnis
    assert benutzer == "messuser"
    assert passwort == "geheim"
    assert isinstance(zugriff, FakeZugriff)


def test_dialog_leere_eingabe_behaelt_alten_benutzer(
    konfiguration: Konfiguration,
) -> None:
    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="alt-user",
        verbinder=verbinder_ok,
        eingabe=lambda _: "",
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is not None
    assert ergebnis[0] == "alt-user"


def test_dialog_bricht_nach_drei_ablehnungen_ab(
    konfiguration: Konfiguration,
) -> None:
    versuche: list[str] = []

    def passwort_eingabe(_: str) -> str:
        versuche.append("x")
        return "falsch"

    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder_ablehnend,
        eingabe=lambda _: "messuser",
        passwort_eingabe=passwort_eingabe,
    )
    assert ergebnis is None
    assert len(versuche) == 3


def test_dialog_auth_fehler_dann_erfolg(konfiguration: Konfiguration) -> None:
    zaehler = {"n": 0}

    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        zaehler["n"] += 1
        if zaehler["n"] == 1:
            raise FritzboxZugangVerweigert("abgelehnt")
        return FakeZugriff()  # type: ignore[return-value]

    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder,
        eingabe=lambda _: "messuser",
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is not None
    assert zaehler["n"] == 2


def test_dialog_rechtefehler_wird_wie_ablehnung_behandelt(
    konfiguration: Konfiguration,
) -> None:
    """Ticket #22: Benutzer ohne 'FRITZ!Box Einstellungen' darf nicht
    stillschweigend als gueltig durchgehen - der Dialog fragt erneut."""

    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        raise FritzboxRechteFehlt("dem Benutzer fehlt das Recht")

    versuche: list[str] = []

    def eingabe(_: str) -> str:
        versuche.append("x")
        return "messuser"

    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder,
        eingabe=eingabe,
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is None
    assert len(versuche) == 3


def test_dialog_rechtefehler_dann_erfolg(konfiguration: Konfiguration) -> None:
    zaehler = {"n": 0}

    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        zaehler["n"] += 1
        if zaehler["n"] == 1:
            raise FritzboxRechteFehlt("dem Benutzer fehlt das Recht")
        return FakeZugriff()  # type: ignore[return-value]

    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder,
        eingabe=lambda _: "messuser",
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is not None
    assert zaehler["n"] == 2


def test_dialog_netzfehler_fragt_nicht_erneut(
    konfiguration: Konfiguration,
) -> None:
    def verbinder(adresse: str, benutzer: str | None, passwort: str) -> FritzboxZugriff:
        raise FritzboxNichtErreichbar("kein Netz")

    with pytest.raises(FritzboxNichtErreichbar):
        zugangsdaten_dialog(
            konfiguration,
            vorheriger_benutzer="",
            verbinder=verbinder,
            eingabe=lambda _: "messuser",
            passwort_eingabe=lambda _: "geheim",
        )


def test_dialog_leeres_passwort_zaehlt_als_versuch(
    konfiguration: Konfiguration,
) -> None:
    passwoerter = iter(["", "geheim", "geheim"])
    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder_ok,
        eingabe=lambda _: "messuser",
        passwort_eingabe=lambda _: next(passwoerter),
    )
    assert ergebnis is not None


def test_dialog_eof_bricht_kontrolliert_ab(konfiguration: Konfiguration) -> None:
    def eingabe(_: str) -> str:
        raise EOFError

    ergebnis = zugangsdaten_dialog(
        konfiguration,
        vorheriger_benutzer="",
        verbinder=verbinder_ok,
        eingabe=eingabe,
        passwort_eingabe=lambda _: "geheim",
    )
    assert ergebnis is None


def test_benutzer_speichern_aktualisiert_ini(tmp_path: Path) -> None:
    (tmp_path / "konfig.ini").write_text(
        "[fritzbox]\nadresse = fritz.box\nbenutzer = alt\n", encoding="utf-8"
    )
    benutzer_speichern(tmp_path, "neu-user")
    inhalt = (tmp_path / "konfig.ini").read_text(encoding="utf-8")
    assert "benutzer = neu-user" in inhalt
    assert "adresse = fritz.box" in inhalt


def test_benutzer_speichern_legt_ini_neu_an(tmp_path: Path) -> None:
    benutzer_speichern(tmp_path, "frisch")
    assert "benutzer = frisch" in (tmp_path / "konfig.ini").read_text(
        encoding="utf-8"
    )


def test_passwort_loeschen_tolerant_und_geloescht(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    ablage: dict[tuple[str, str], str] = {("fritzboxanalyse", "messuser"): "pw"}

    def delete_password(dienst: str, nutzer: str) -> None:
        if (dienst, nutzer) not in ablage:
            raise konfig.keyring.errors.PasswordDeleteError("fehlt")
        del ablage[(dienst, nutzer)]

    monkeypatch.setattr(konfig.keyring, "delete_password", delete_password)
    konfig.passwort_loeschen("messuser")
    assert ablage == {}
    konfig.passwort_loeschen("messuser")  # zweiter Aufruf: kein Fehler
