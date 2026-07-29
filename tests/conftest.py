"""Projektweite pytest-Fixtures (Ticket #179).

Stellt eine einzige, session-weite ``tk.Tk()``-Root bereit, damit GUI-Tests
``tk.Toplevel(tk_session_root)`` statt eigener ``tk.Tk()``-Instanzen
verwenden koennen. Hintergrund: mehrere ``tk.Tk()``-Instanzen im selben
Prozess (auch mit ``destroy()`` dazwischen) sind ein dokumentiertes
CPython/Tcl-Problem -- die Tcl-Bibliotheksinitialisierung ist nicht
vollstaendig reentrant, was sporadisch zu ``TclError`` wie "invalid command
name tcl_findLibrary" fuehrt (siehe z. B. matplotlib/matplotlib#29119,
astral-sh/python-build-standalone#939/#913). Siehe auch Ticket #178
(TrayIcon nutzt aus demselben Grund die HauptFenster-Root statt einer
eigenen ``tk.Tk()``-Instanz).
"""

import tkinter as tk
from collections.abc import Generator

import pytest


@pytest.fixture(scope="session")
def tk_session_root() -> Generator[tk.Tk, None, None]:
    """Einzige ``tk.Tk()``-Root fuer die gesamte Testsession.

    ``withdraw()`` haelt sie unsichtbar -- sie dient nur als Tcl-
    Interpreter-Anker fuer ``tk.Toplevel(tk_session_root)`` in einzelnen
    Tests, nie selbst als sichtbares Fenster. Wird genau einmal am Ende
    der Session zerstoert.
    """
    root = tk.Tk()
    root.withdraw()
    yield root
    root.destroy()
