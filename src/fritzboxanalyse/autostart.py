"""Autostart mit Windows via HKCU-Run-Eintrag (Docs/KONZEPT.md §3.1, §6.1).

``HKEY_CURRENT_USER`` statt ``HKEY_LOCAL_MACHINE``: schreibbar ohne
Adminrecht, wirkt nur fuer den aktuellen Benutzer (KONZEPT.md-Vorgabe).
Der Registry-Zugriff selbst laeuft ueber ein injizierbares Protocol
(:class:`RegistryZugriff`), damit die Logik ohne echten Windows-
Registry-Zugriff testbar ist — ``winreg`` existiert nur unter Windows.
"""

import logging
import sys
from typing import Protocol

__all__ = [
    "AUTOSTART_WERT_NAME", "aktivieren", "deaktivieren", "ist_aktiv"]

logger = logging.getLogger(__name__)

AUTOSTART_WERT_NAME = "FritzboxAnalyse"
_RUN_SCHLUESSEL = r"Software\Microsoft\Windows\CurrentVersion\Run"


class RegistryZugriff(Protocol):
    """Minimale Schnittstelle zum HKCU-Run-Schluessel (fuer Tests injizierbar)."""

    def lesen(self, wert_name: str) -> str | None:
        """Liest einen Wert; ``None`` wenn nicht vorhanden."""
        ...  # pragma: no cover

    def schreiben(self, wert_name: str, kommando: str) -> None:
        """Setzt/ueberschreibt einen Wert."""
        ...  # pragma: no cover

    def loeschen(self, wert_name: str) -> None:
        """Entfernt einen Wert; kein Fehler, wenn er nicht existiert."""
        ...  # pragma: no cover


class _WinregZugriff:
    """Echter HKCU-Run-Zugriff via ``winreg`` (nur unter Windows importierbar)."""

    def lesen(self, wert_name: str) -> str | None:
        import winreg

        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, _RUN_SCHLUESSEL) as key:
                wert, _typ = winreg.QueryValueEx(key, wert_name)
                return str(wert)
        except FileNotFoundError:
            return None

    def schreiben(self, wert_name: str, kommando: str) -> None:
        import winreg

        with winreg.CreateKeyEx(
            winreg.HKEY_CURRENT_USER, _RUN_SCHLUESSEL, access=winreg.KEY_WRITE
        ) as key:
            winreg.SetValueEx(key, wert_name, 0, winreg.REG_SZ, kommando)

    def loeschen(self, wert_name: str) -> None:
        import winreg

        try:
            with winreg.OpenKey(
                winreg.HKEY_CURRENT_USER, _RUN_SCHLUESSEL, access=winreg.KEY_WRITE
            ) as key:
                winreg.DeleteValue(key, wert_name)
        except FileNotFoundError:
            pass


def _standard_zugriff() -> RegistryZugriff:
    return _WinregZugriff()


def _programmkommando() -> str:
    """Kommando fuer den Run-Eintrag — funktioniert im Quellcode wie im
    Nuitka-Binary (python-Regelwerk §18.5: ``sys.executable``, kein
    ``__file__``-Pfad-Raten).

    ``__compiled__`` ist ein Modul-Attribut, das Nuitka nur in
    ``globals()`` setzt — ``dir()`` ohne Argument liefert innerhalb einer
    Funktion den lokalen Namensraum, nicht den Modulnamensraum, und faende
    ``__compiled__`` dort nie (real gegen einen Nuitka-Testbuild verifiziert
    2026-07-20 im Rahmen von Ticket #32: der urspruengliche ``dir()``-Check
    schlug im kompilierten Binary fehl und fiel still auf den
    Quellcode-Zweig zurueck). Deshalb ``globals()`` statt ``dir()``.
    """
    if getattr(sys, "frozen", False) or "__compiled__" in globals():
        return f'"{sys.executable}"'
    return f'"{sys.executable}" -m fritzboxanalyse'


def aktivieren(zugriff: RegistryZugriff | None = None) -> None:
    """Traegt den Autostart-Eintrag ein (kein Adminrecht noetig, HKCU)."""
    (zugriff or _standard_zugriff()).schreiben(
        AUTOSTART_WERT_NAME, _programmkommando()
    )
    logger.info("Autostart aktiviert (%s)", AUTOSTART_WERT_NAME)


def deaktivieren(zugriff: RegistryZugriff | None = None) -> None:
    """Entfernt den Autostart-Eintrag; kein Fehler, wenn er nicht existiert."""
    (zugriff or _standard_zugriff()).loeschen(AUTOSTART_WERT_NAME)
    logger.info("Autostart deaktiviert (%s)", AUTOSTART_WERT_NAME)


def ist_aktiv(zugriff: RegistryZugriff | None = None) -> bool:
    """Ob aktuell ein Autostart-Eintrag existiert."""
    return (zugriff or _standard_zugriff()).lesen(AUTOSTART_WERT_NAME) is not None


def anwenden(gewuenscht: bool, zugriff: RegistryZugriff | None = None) -> None:
    """Setzt den Autostart-Zustand auf ``gewuenscht`` (idempotent)."""
    aufgeloester_zugriff = zugriff or _standard_zugriff()
    if gewuenscht:
        aktivieren(aufgeloester_zugriff)
    else:
        deaktivieren(aufgeloester_zugriff)
