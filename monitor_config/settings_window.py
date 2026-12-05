# -*- coding: utf-8 -*-
"""
Beállítások ablak — a főablak fogaskerék gombjával, vagy önállóan a
`monitor-config --settings` kapcsolóval (pl. a Kijelző váltó plasmoidból)
nyitható.

A változások azonnal mentődnek (settings.py), külön Mentés gomb nincs.
"""

from __future__ import annotations

import sys

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .config import LOG_FILE_PATH
from .log_utils import log
from .settings import RESTART_PLASMASHELL_AFTER_APPLY, SETTINGS_PATH, get_setting, set_setting
from .version_info import APP_NAME, APP_VERSION, DESKTOP_FILE_NAME


class SettingsWindow(QMainWindow):
    """
    Kétpaneles elrendezés: bal oldalt a menüpontok (kategóriák), jobb oldalt
    a kiválasztott kategória oldala. Új kategória: egy `_build_..._page()`
    metódus + egy `_add_page()` hívás az __init__-ben.
    """

    def __init__(self, log_file=None, parent=None):
        super().__init__(parent)
        self.log_file = log_file

        self.setWindowTitle("Beállítások")
        self.setWindowIcon(QIcon.fromTheme("configure"))
        self.setMinimumSize(680, 380)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(12)

        title = QLabel("Beállítások")
        title.setObjectName("windowTitle")
        root.addWidget(title)

        # -- Bal: menüpontok, jobb: oldalak ---------------------------------- #
        body = QHBoxLayout()
        body.setSpacing(12)

        self.menu = QListWidget()
        self.menu.setObjectName("menu")
        self.menu.setFixedWidth(170)
        self.menu.setIconSize(QSize(18, 18))
        self.pages = QStackedWidget()
        self.menu.currentRowChanged.connect(self.pages.setCurrentIndex)

        body.addWidget(self.menu)
        body.addWidget(self.pages, 1)
        root.addLayout(body, 1)

        self._add_page("Általános", "preferences-system", self._build_general_page())
        self._add_page("Profilváltás", "video-display", self._build_profile_switch_page())
        self.menu.setCurrentRow(1)

        # -- Bezárás --------------------------------------------------------- #
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Bezárás")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        self.setStyleSheet(QSS)

    # ----------------------------------------------------------------- #
    # Oldalak
    # ----------------------------------------------------------------- #

    def _add_page(self, name: str, icon_name: str, page: QWidget):
        QListWidgetItem(QIcon.fromTheme(icon_name), name, self.menu)
        self.pages.addWidget(page)

    @staticmethod
    def _new_page(section_title: str) -> tuple[QWidget, QVBoxLayout]:
        """Üres oldal egy fehér kártyával; a kártya layoutját adja vissza."""
        page = QWidget()
        page_lay = QVBoxLayout(page)
        page_lay.setContentsMargins(0, 0, 0, 0)

        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(14, 12, 14, 12)
        card_lay.setSpacing(6)

        section = QLabel(section_title)
        section.setObjectName("sectionTitle")
        card_lay.addWidget(section)

        page_lay.addWidget(card)
        page_lay.addStretch(1)
        return page, card_lay

    def _build_general_page(self) -> QWidget:
        page, lay = self._new_page("Általános")

        info = QLabel(
            f"<b>{APP_NAME}</b> {APP_VERSION}<br><br>"
            f"Beállítások fájl:<br><code>{SETTINGS_PATH}</code><br><br>"
            f"Napló:<br><code>{LOG_FILE_PATH}</code>"
        )
        info.setWordWrap(True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(info)

        hint = QLabel("A változások azonnal mentődnek, külön Mentés gomb nincs.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    def _build_profile_switch_page(self) -> QWidget:
        page, lay = self._new_page("Profilváltás")

        self.cb_restart = QCheckBox("Plasmashell újraindítása profilváltás után")
        self.cb_restart.setChecked(bool(get_setting(RESTART_PLASMASHELL_AFTER_APPLY)))
        self.cb_restart.toggled.connect(self._on_restart_toggled)
        lay.addWidget(self.cb_restart)

        hint = QLabel(
            "Az asztal-konténer hibája ellen van (fekete asztal, eltűnt ikonok a "
            "kijelzők átrendezése után). Kikapcsolva a váltás gyorsabb és a panel "
            "nem villan, de ha az asztal mégis beragad, az „Asztal helyreállítása” "
            "gomb kézzel is újraindítja."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    # ----------------------------------------------------------------- #
    # Mentés
    # ----------------------------------------------------------------- #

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
QListWidget#menu { background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
                   padding: 6px; outline: 0; }
QListWidget#menu::item { padding: 7px 8px; border-radius: 6px; }
QListWidget#menu::item:hover    { background: #f5f8fc; }
QListWidget#menu::item:selected { background: #e8f0fe; color: #2563eb; }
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
    QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)  # Wayland: címsor-ikon
    logf = log_open()
    w = SettingsWindow(logf)
    w.show()
    rc = app.exec()
    logf.close()
    sys.exit(rc)
