"""Empfehlungstexte in Alltagssprache fuer den Status-/Qualitaetsbericht
(Ticket #123, EPIC #120).

Reine Textbausteine ohne IO: nimmt die Bewertungsergebnisse aus
``qualitaetsbewertung.py`` entgegen und liefert je Kennwert einen
laienverstaendlichen Text. Bewusst als eigenes Modul (nicht Teil von
``qualitaetsbewertung.py`` selbst) -- Bewertungslogik (Zahlen -> Stufe) und
Formulierung (Stufe -> Text) sind unabhaengig aenderbar, analog zur
bestehenden Trennung von ``korrelation.py`` (Verdikt-Logik) und
``bericht.py`` (Text-/HTML-Erzeugung).

**Verbindliche Abgrenzung (EPIC #120, Vorgabe Joerg 2026-07-26):** Diese
Texte duerfen NIEMALS eine konkrete FritzBox-Einstellungsaenderung
empfehlen oder anleiten (kein "stellen Sie X auf Y um", kein "aendern Sie
die Interleaving-/Stoersicherheit-Einstellung"). Das Tool bleibt strikt
lesend (Docs/SICHERHEIT_Was_das_Tool_mit_Ihrem_Netz_macht.md); eine
Konfigurationsaenderung ist laut Methodenkatalog §5.5 bewusst ausserhalb
des Diagnose-Scopes und eher Sache des Providers. Erlaubt ist
ausschliesslich: Einordnung des Befunds + ggf. der Hinweis, dass ein
Anruf/eine Meldung beim Internetanbieter mit den ermittelten Werten
helfen kann -- analog zur bestehenden Formulierung bei einem
Stoerungsverdikt ("ist ein Fall fuer Ihren Internetanbieter",
korrelation.py).

Sprachliche Abgrenzung zum bestehenden Stoerungsverdikt-Text
(``bericht.py::_gesamt_verdikt_text``): dieser Bericht ist PRAEVENTIV
(unabhaengig von einem akuten Vorfall), die Texte formulieren daher
bewusst nicht wie ein Befund ueber eine bereits eingetretene Stoerung,
sondern wie eine Einschaetzung des grundsaetzlichen Zustands.
"""

from fritzboxanalyse.qualitaetsbewertung import (
    DatenpfadBewertung,
    FehlerzaehlerTrendBewertung,
    Qualitaetsstufe,
    SnrMargeBewertung,
    SyncRateBewertung,
)

__all__ = [
    "datenpfad_empfehlungstext",
    "fehlerzaehler_trend_empfehlungstext",
    "snr_marge_empfehlungstext",
    "sync_rate_reserve_empfehlungstext",
]

_PROVIDER_HINWEIS = (
    " Falls sich daran dauerhaft nichts bessert, ist das typischerweise"
    " eine Angelegenheit Ihres Internetanbieters -- eine Meldung mit"
    " diesen Werten kann dort weiterhelfen."
)


def snr_marge_empfehlungstext(bewertung: SnrMargeBewertung, richtung: str) -> str:
    """Text zur Stoerabstand-Marge (``richtung``: z. B. "Downstream")."""
    wert_text = f"{bewertung.marge_db:.1f} dB"
    if bewertung.stufe == Qualitaetsstufe.GUT:
        return (
            f"Die Stoerabstand-Marge {richtung} liegt bei {wert_text} und"
            " damit in einem komfortablen Bereich -- die Leitung hat"
            " ausreichend Reserve gegen Stoerungen."
        )
    if bewertung.stufe == Qualitaetsstufe.GRENZWERTIG:
        return (
            f"Die Stoerabstand-Marge {richtung} liegt bei {wert_text} und"
            " damit im grenzwertigen Bereich -- die Leitung laeuft noch"
            " stabil, hat aber wenig Puffer gegen zusaetzliche"
            f" Stoerungen (z. B. durch Wetter oder Nachbarleitungen)."
            f"{_PROVIDER_HINWEIS}"
        )
    return (
        f"Die Stoerabstand-Marge {richtung} liegt bei {wert_text} und"
        " damit in einem kritischen Bereich -- hier ist eine erhoehte"
        f" Anfaelligkeit fuer Aussetzer/Resyncs zu erwarten.{_PROVIDER_HINWEIS}"
    )


def sync_rate_reserve_empfehlungstext(bewertung: SyncRateBewertung) -> str:
    """Text zur Sync-Rate-Reserve (Ausschoepfung der gemeldeten Kapazitaet)."""
    anteil_prozent = round(bewertung.anteil * 100)
    if bewertung.stufe == Qualitaetsstufe.GUT:
        return (
            "Die aktuelle Sync-Rate schoepft die von der Leitung als"
            f" moeglich gemeldete Kapazitaet zu {anteil_prozent}% aus --"
            " kein Hinweis auf eine ungenutzte Reserve."
        )
    text = (
        "Die aktuelle Sync-Rate liegt deutlich unter der von der Leitung"
        f" als moeglich gemeldeten Kapazitaet ({anteil_prozent}% davon"
        " ausgeschoepft). Das kann an der Leitung selbst liegen, es kann"
        " aber auch eine bewusste Drosselung durch den Provider sein --"
        " beides ist von hier aus nicht unterscheidbar."
    )
    if bewertung.stufe == Qualitaetsstufe.KRITISCH:
        text += _PROVIDER_HINWEIS
    return text


def fehlerzaehler_trend_empfehlungstext(
    bewertung: FehlerzaehlerTrendBewertung,
) -> str:
    """Text zum CRC-/FEC-Fehlerzaehler-Trend, inkl. FEC-Fruehwarnung."""
    if not bewertung.genug_daten:
        return (
            "Fuer eine verlaessliche Einschaetzung der Fehlerrate liegt"
            " noch nicht genug Aufzeichnungszeit vor."
        )
    crc_text = f"{bewertung.crc_rate_pro_stunde:.0f} CRC-Fehler pro Stunde"
    if bewertung.stufe == Qualitaetsstufe.GUT:
        text = f"Mit {crc_text} liegt die Fehlerrate im unauffaelligen Bereich."
        if bewertung.fec_fruehwarnung:
            text += (
                " Die (vom Modem automatisch korrigierten) FEC-Fehler"
                " nehmen allerdings bereits spuerbar zu -- das kann ein"
                " frueher Hinweis auf eine sich verschlechternde"
                " Leitungsqualitaet sein, auch wenn CRC-Fehler noch"
                " nicht betroffen sind."
            )
        return text
    if bewertung.stufe == Qualitaetsstufe.GRENZWERTIG:
        return (
            f"Mit {crc_text} liegt die Fehlerrate im grenzwertigen"
            f" Bereich.{_PROVIDER_HINWEIS}"
        )
    return (
        f"Mit {crc_text} liegt eine auffaellig hohe Fehlerrate vor."
        f"{_PROVIDER_HINWEIS}"
    )


def datenpfad_empfehlungstext(bewertung: DatenpfadBewertung) -> str:
    """Rein informativ, keine Ampel-Wertung (siehe DatenpfadBewertung)."""
    if bewertung.data_path is None:
        return "Der genutzte Latenzpfad (Fast/Interleaved) ist nicht bekannt."
    if bewertung.data_path.lower() == "fast":
        return (
            "Die Leitung nutzt den schnellen Latenzpfad (Fast Path) --"
            " geringere Latenz, aber ohne die zusaetzliche"
            " Fehlerkorrektur des Interleaved-Modus."
        )
    return (
        f"Die Leitung nutzt den Latenzpfad '{bewertung.data_path}' --"
        " bei Interleaving wird etwas Latenz gegen zusaetzliche"
        " Fehlerkorrektur eingetauscht. Das ist eine bewusste"
        " Provider-Einstellung, kein Qualitaetsmangel."
    )
