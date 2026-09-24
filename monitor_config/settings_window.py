# -*- coding: utf-8 -*-
"""
Beállítások ablak — a főablak fogaskerék gombjával, vagy önállóan a
`monitor-config --settings` kapcsolóval (pl. a Kijelző váltó plasmoidból)
nyitható.

A változások azonnal mentődnek (settings.py), külön Mentés gomb nincs.
"""

from __future__ import annotations

import sys

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .log_utils import log
from .settings import RESTART_PLASMASHELL_AFTER_APPLY, get_setting, set_setting


class SettingsWindow(QMainWindow):
    def __init__(self, log_file=None, parent=None):
        super().__init__(parent)
        self.log_file = log_file

        self.setWindowTitle("Beállítások")
        self.setWindowIcon(QIcon.fromTheme("configure"))
        self.setMinimumWidth(520)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(12)

        title = QLabel("Beállítások")
        title.setObjectName("windowTitle")
        root.addWidget(title)

        # -- Profilváltás ---------------------------------------------------- #
        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(14, 12, 14, 12)
        card_lay.setSpacing(6)

        section = QLabel("Profilváltás")
        section.setObjectName("sectionTitle")
        card_lay.addWidget(section)

        self.cb_restart = QCheckBox("Plasmashell újraindítása profilváltás után")
        self.cb_restart.setChecked(bool(get_setting(RESTART_PLASMASHELL_AFTER_APPLY)))
        self.cb_restart.toggled.connect(self._on_restart_toggled)
        card_lay.addWidget(self.cb_restart)

        hint = QLabel(
            "Az asztal-konténer hibája ellen van (fekete asztal, eltűnt ikonok a "
            "kijelzők átrendezése után). Kikapcsolva a váltás gyorsabb és a panel "
            "nem villan, de ha az asztal mégis beragad, az „Asztal helyreállítása” "
            "gomb kézzel is újraindítja."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        card_lay.addWidget(hint)

        root.addWidget(card)
        root.addStretch(1)

        # -- Bezárás --------------------------------------------------------- #
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Bezárás")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        self.setStyleSheet(QSS)

    def _on_restart_toggled(self, checked: bool):
        try:
            set_setting(RESTART_PLASMASHELL_AFTER_APPLY, checked)
            log(self.log_file, f"[SETTINGS] {RESTART_PLASMASHELL_AFTER_APPLY}={checked}")
        except OSError as e:
            log(self.log_file, f"[SETTINGS] mentés sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)


QSS = """
QWidget          { background: #eef0f2; color: #1b1e24;
                   font-family: "Noto Sans"; font-size: 12.5px; }
QLabel#windowTitle  { font-size: 15px; font-weight: 600; }
QFrame#card      { background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px; }
QFrame#card QWidget { background: transparent; }
QLabel#sectionTitle { font-weight: 600; }
QLabel#hint      { color: #6b7280; font-size: 11px; }
QPushButton {
    background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 7px 16px;
}
QPushButton:hover   { background: #f5f8fc; border-color: #b9c4d4; }
QPushButton:pressed { background: #e8ecf0; }
"""


def main():
    """Önálló indítás (`monitor-config --settings`)."""
    from .log_utils import log_open

    app = QApplication(sys.argv)
    logf = log_open()
    w = SettingsWindow(logf)
    w.show()
    rc = app.exec()
    logf.close()
    sys.exit(rc)
