"""Tests der Assistenten-Zustandslogik (GUI-frei, Docs/KONZEPT.md §6.1)."""

from pathlib import Path

import pytest

from fritzboxanalyse.einrichtung import AssistentSeite, AssistentZustand
from fritzboxanalyse.fritzbox import (
    FritzboxNichtErreichbar,
    FritzboxRechteFehlt,
    FritzboxZugangVerweigert,
    FritzboxZugriff,
)
from fritzboxanalyse.konfig import KonfigFehler, Konfiguration


@pytest.fixture
def konfiguration(tmp_path: Path) -> Konfiguration:
    return Konfiguration(
        fritzbox_adresse="fritz.box",
        fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="",
        anwendungs_prozessname="Beispielanwendung.exe",
        ping_ziele_wan=("1.1.1.1", "9.9.9.9"),
        datenverzeichnis=tmp_path,
    )


class FakeZugriff:
    hat_dsl = True


def fallback_ok(*_a: object, **_k: object) -> FritzboxZugriff:
    """Ersatz fuer verbinden_mit_fallback (4-5 Argumente), nicht fuer den
    inneren FritzboxVerbinder (3 Argumente) - Signaturen sind verschieden."""
    return FakeZugriff()  # type: ignore[return-value]


def test_start_bei_begruessung() -> None:
    zustand = AssistentZustand(Konfiguration(
        fritzbox_adresse="fritz.box", fritzbox_fallback_adresse="192.168.178.1",
        fritzbox_benutzer="", anwendungs_prozessname="x", ping_ziele_wan=(),
        datenverzeichnis=Path(),
    ))
    assert zustand.seite is AssistentSeite.BEGRUESSUNG


def test_weiter_von_begruessung_zu_verbindung(konfiguration: Konfiguration) -> None:
    zustand = AssistentZustand(konfiguration)
    zustand.weiter_von_begruessung()
    assert zustand.seite is AssistentSeite.VERBINDUNG


def test_leeres_passwort_scheitert_ohne_netzzugriff(
    konfiguration: Konfiguration,
) -> None:
    zustand = AssistentZustand(konfiguration)
    ergebnis = zustand.verbindung_testen("user", "")
    assert ergebnis.erfolgreich is False
    assert "Passwort" in (ergebnis.fehlertext or "")
    assert ergebnis.zeigt_bebilderte_hilfe is False


def test_erfolgreicher_test_erlaubt_weiter(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", fallback_ok
    )
    zustand = AssistentZustand(konfiguration)
    ergebnis = zustand.verbindung_testen("user", "geheim")
    assert ergebnis.erfolgreich is True
    zustand.weiter_von_verbindung()
    assert zustand.seite is AssistentSeite.FERTIG


def test_zugangsverweigert_zeigt_bebilderte_hilfe(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    def scheitert(*_a: object, **_k: object) -> FritzboxZugriff:
        raise FritzboxZugangVerweigert("abgelehnt")

    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", scheitert
    )
    zustand = AssistentZustand(konfiguration)
    ergebnis = zustand.verbindung_testen("user", "falsch")
    assert ergebnis.erfolgreich is False
    assert ergebnis.zeigt_bebilderte_hilfe is True


def test_rechtefehler_zeigt_bebilderte_hilfe(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    def scheitert(*_a: object, **_k: object) -> FritzboxZugriff:
        raise FritzboxRechteFehlt("kein Recht")

    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", scheitert
    )
    zustand = AssistentZustand(konfiguration)
    ergebnis = zustand.verbindung_testen("user", "geheim")
    assert ergebnis.erfolgreich is False
    assert "Einstellungen" in (ergebnis.fehlertext or "")
    assert ergebnis.zeigt_bebilderte_hilfe is True


def test_nicht_erreichbar_zeigt_bebilderte_hilfe(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    def scheitert(*_a: object, **_k: object) -> FritzboxZugriff:
        raise FritzboxNichtErreichbar("kein Netz")

    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", scheitert
    )
    zustand = AssistentZustand(konfiguration)
    ergebnis = zustand.verbindung_testen("user", "geheim")
    assert ergebnis.erfolgreich is False
    assert ergebnis.zeigt_bebilderte_hilfe is True


def test_weiter_ohne_erfolgreichen_test_scheitert(
    konfiguration: Konfiguration,
) -> None:
    zustand = AssistentZustand(konfiguration)
    zustand.weiter_von_begruessung()
    with pytest.raises(KonfigFehler, match="Kein erfolgreicher Verbindungstest"):
        zustand.weiter_von_verbindung()


def test_speichern_ohne_test_scheitert(konfiguration: Konfiguration) -> None:
    zustand = AssistentZustand(konfiguration)
    with pytest.raises(KonfigFehler, match="Nichts zu speichern"):
        zustand.speichern()


def test_erfolgreicher_test_speichert_zugangsdaten(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", fallback_ok
    )
    gespeichert: dict[str, str] = {}
    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.passwort_speichern",
        lambda b, p: gespeichert.update(benutzer=b, passwort=p),
    )
    zustand = AssistentZustand(konfiguration)
    zustand.verbindung_testen("messuser", "geheim")
    zustand.weiter_von_verbindung()
    assert gespeichert == {"benutzer": "messuser", "passwort": "geheim"}
    inhalt = (konfiguration.datenverzeichnis / "konfig.ini").read_text(
        encoding="utf-8"
    )
    assert "benutzer = messuser" in inhalt


def test_autostart_standardmaessig_gewuenscht(konfiguration: Konfiguration) -> None:
    zustand = AssistentZustand(konfiguration)
    assert zustand.autostart_gewuenscht is True


def test_hat_dsl_none_ohne_test(konfiguration: Konfiguration) -> None:
    zustand = AssistentZustand(konfiguration)
    assert zustand.hat_dsl is None


def test_hat_dsl_nach_erfolgreichem_test(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.verbinden_mit_fallback", fallback_ok
    )
    zustand = AssistentZustand(konfiguration)
    zustand.verbindung_testen("user", "geheim")
    assert zustand.hat_dsl is True


def test_abschliessen_wendet_autostart_wunsch_an(
    konfiguration: Konfiguration, monkeypatch: pytest.MonkeyPatch
) -> None:
    aufrufe: list[bool] = []
    monkeypatch.setattr(
        "fritzboxanalyse.einrichtung.anwenden",
        lambda gewuenscht: aufrufe.append(gewuenscht),
    )
    zustand = AssistentZustand(konfiguration)
    zustand.autostart_gewuenscht = False
    zustand.abschliessen()
    assert aufrufe == [False]
