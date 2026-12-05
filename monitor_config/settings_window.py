# -*- coding: utf-8 -*-
"""
Beállítások ablak — a főablak fogaskerék gombjával, vagy önállóan a
`monitor-config --settings` kapcsolóval (pl. a Kijelző váltó plasmoidból)
nyitható.

A változások azonnal mentődnek (settings.py), külön Mentés gomb nincs.
"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .config import LOG_FILE_PATH
from .edp_blank import EDP_BLANK_CONF, get_idle_threshold, restart_service_if_running, set_idle_threshold
from .log_utils import log
from .settings import RESTART_PLASMASHELL_AFTER_APPLY, SETTINGS_PATH, THEME_MODE, get_setting, set_setting
from .theme import THEME_AUTO, THEME_DARK, THEME_LIGHT, apply_theme, init_theme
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
        self._add_page("Laptop kijelző", "computer-laptop", self._build_edp_blank_page())
        self._add_page("Megjelenés", "preferences-desktop-theme", self._build_appearance_page())
        self.menu.setCurrentRow(1)

        # -- Bezárás --------------------------------------------------------- #
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Bezárás")
        close_btn.clicked.connect(self.close)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)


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

    def _build_appearance_page(self) -> QWidget:
        page, lay = self._new_page("Megjelenés")

        caption = QLabel("Téma")
        caption.setObjectName("sectionTitle")
        lay.addWidget(caption)

        self.theme_group = QButtonGroup(self)
        current = get_setting(THEME_MODE)
        for mode, text in (
            (THEME_AUTO, "Automatikus (a rendszer színsémáját követi)"),
            (THEME_LIGHT, "Világos"),
            (THEME_DARK, "Sötét"),
        ):
            radio = QRadioButton(text)
            radio.setChecked(current == mode)
            radio.toggled.connect(
                lambda checked, m=mode: checked and self._on_theme_changed(m)
            )
            self.theme_group.addButton(radio)
            lay.addWidget(radio)

        hint = QLabel(
            "A program a KDE Breeze stílusát használja. Az „Automatikus” mód a "
            "KDE aktuális színsémáját követi; a választás azonnal érvényes."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    def _on_theme_changed(self, mode: str):
        try:
            set_setting(THEME_MODE, mode)
            log(self.log_file, f"[SETTINGS] {THEME_MODE}={mode}")
        except OSError as e:
            log(self.log_file, f"[SETTINGS] mentés sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)
        apply_theme(QApplication.instance(), mode)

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

    def _build_edp_blank_page(self) -> QWidget:
        page, lay = self._new_page("Automatikus elsötétítés")

        row = QHBoxLayout()
        row.addWidget(QLabel("Elsötétítés ennyi tétlenség után:"))
        self.sb_idle = QSpinBox()
        self.sb_idle.setRange(1, 60)
        self.sb_idle.setSuffix(" perc")
        # A conf másodpercben tárol; a mező percben mutatja (felfelé kerekítve).
        self.sb_idle.setValue(max(1, min(60, -(-get_idle_threshold() // 60))))
        row.addWidget(self.sb_idle)
        row.addStretch(1)
        lay.addLayout(row)

        # Léptetés közben ne induljon újra minden kattintásra a szolgáltatás:
        # az utolsó változás után kis késleltetéssel mentünk.
        self._idle_save_timer = QTimer(self)
        self._idle_save_timer.setSingleShot(True)
        self._idle_save_timer.setInterval(800)
        self._idle_save_timer.timeout.connect(self._save_idle_threshold)
        self.sb_idle.valueChanged.connect(lambda _v: self._idle_save_timer.start())

        hint = QLabel(
            "Ennyi idő billentyű- és egértétlenség után a laptop kijelzőjének "
            "háttérvilágítása kialszik, bármilyen mozdulatra visszaáll. Az "
            "elsötétítést a panel-widget kapcsolója kapcsolja be/ki; ha éppen fut, "
            "az új idő azonnal érvényes.<br><br>"
            f"Beállítás fájl: <code>{EDP_BLANK_CONF}</code>"
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(hint)
        return page

    # ----------------------------------------------------------------- #
    # Mentés
    # ----------------------------------------------------------------- #

    def _save_idle_threshold(self):
        seconds = self.sb_idle.value() * 60
        try:
            set_idle_threshold(seconds)
            restarted = restart_service_if_running()
            log(self.log_file, f"[SETTINGS] edp-blank IDLE_THRESHOLD={seconds} (szolgáltatás újraindítva: {restarted})")
            self.statusBar().showMessage(
                f"Mentve: {self.sb_idle.value()} perc"
                + (" — az elsötétítés újraindult az új idővel." if restarted else "."),
                4000,
            )
        except OSError as e:
            log(self.log_file, f"[SETTINGS] edp-blank mentés sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)

    def closeEvent(self, event):
        # Bezáráskor a még függő (késleltetett) mentést is végrehajtjuk.
        if self._idle_save_timer.isActive():
            self._idle_save_timer.stop()
            self._save_idle_threshold()
        super().closeEvent(event)

    def _on_restart_toggled(self, checked: bool):
        try:
            set_setting(RESTART_PLASMASHELL_AFTER_APPLY, checked)
            log(self.log_file, f"[SETTINGS] {RESTART_PLASMASHELL_AFTER_APPLY}={checked}")
        except OSError as e:
            log(self.log_file, f"[SETTINGS] mentés sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)




def main():
    """Önálló indítás (`monitor-config --settings`)."""
    from .log_utils import log_open

    app = QApplication(sys.argv)
    QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)  # Wayland: címsor-ikon
    init_theme(app)
    logf = log_open()
    w = SettingsWindow(logf)
    w.show()
    rc = app.exec()
    logf.close()
    sys.exit(rc)
