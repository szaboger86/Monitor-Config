# -*- coding: utf-8 -*-
"""
Kérdőablak Film / sorozat módba váltáskor, ha egy program foglalja a HDMI
hangkimenetet (a logika: audio_guard.py).

A főablak a saját profilváltása után közvetlenül hívja (ask_film_holders);
a headless CLI (pl. a plasmoid) egy leválasztott
`monitor-config --film-audio-check` folyamatot indít, ami a main()-t futtatja.
"""

from __future__ import annotations

import html
import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox

from .audio_guard import (
    ANSWER_ALWAYS,
    ANSWER_CLOSE,
    ANSWER_KEEP,
    RESTORABLE_NAMES,
    run_film_check,
)
from .theme import init_theme
from .version_info import DESKTOP_FILE_NAME, get_window_title


def ask_film_holders(parent, holders: list[dict]) -> str:
    """Rákérdez a foglalók bezárására. Visszatér: ANSWER_CLOSE / ANSWER_ALWAYS / ANSWER_KEEP."""
    rows = "".join(
        f"<li><b>{html.escape(h['name'])}</b> → {html.escape(', '.join(h['sinks']))}</li>"
        for h in holders
    )
    restorable = any(h["name"].lower() in RESTORABLE_NAMES for h in holders)
    note = (
        "<br>Az EasyEffects Laptop módba váltáskor magától visszaindul."
        if restorable else ""
    )

    box = QMessageBox(parent)
    box.setWindowTitle(get_window_title())
    box.setIcon(QMessageBox.Icon.Warning)
    box.setText("<b>A HDMI hangkimenetet egy másik program foglalja.</b>")
    box.setInformativeText(
        f"<ul>{rows}</ul>"
        "Amíg ezek futnak, az mpv hang nélkül maradhat "
        "(„Device or resource busy”). Bezárjam őket?"
        f"{note}"
    )
    b_close = box.addButton("Bezárás", QMessageBox.ButtonRole.AcceptRole)
    b_always = box.addButton("Mindig zárd be", QMessageBox.ButtonRole.AcceptRole)
    b_keep = box.addButton("Hagyd", QMessageBox.ButtonRole.RejectRole)
    b_always.setToolTip(
        "Ezentúl Film / sorozat módba váltáskor kérdés nélkül bezárja őket. "
        "Visszaállítható: Beállítások → Hang."
    )
    box.setDefaultButton(b_close)
    box.setEscapeButton(b_keep)
    box.exec()

    clicked = box.clickedButton()
    if clicked is b_close:
        return ANSWER_CLOSE
    if clicked is b_always:
        return ANSWER_ALWAYS
    return ANSWER_KEEP


def main() -> int:
    """`monitor-config --film-audio-check`: a leválasztott háttér-ellenőrzés
    (vár, ellenőriz, és szükség esetén ablakban kérdez)."""
    from .log_utils import log, log_open
    from .notifications import init_notifications

    init_notifications()
    logf = log_open()
    try:
        log(logf, "[GUARD] --film-audio-check indult")
        app = None

        def ask(holders):
            nonlocal app
            app = QApplication(sys.argv)
            QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)
            init_theme(app)
            return ask_film_holders(None, holders)

        run_film_check(ask, logf)
        return 0
    finally:
        logf.close()
