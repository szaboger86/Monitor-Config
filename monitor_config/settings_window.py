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

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QGuiApplication, QIcon
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QInputDialog,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .config import LOG_FILE_PATH
from .log_utils import log
from .mpv_config import (
    CHOICES as MPV_CHOICES,
    MPV_LOG_PATH,
    apply_choice as apply_mpv_choice,
    apply_log as apply_mpv_log,
    current_choice as current_mpv_choice,
    current_log as current_mpv_log,
)
from .dialog_style import RadioChoice
from .layouts import DIRECTIONS
from .settings import (
    MPV_OUTPUT,
    TV_DIRECTION,
    RESTART_PLASMASHELL_AFTER_APPLY,
    SETTINGS_PATH,
    USE_SOUNDBAR,
    add_location,
    delete_location,
    get_active_location,
    get_setting,
    list_locations,
    rename_location,
    set_active_location,
    set_setting,
)
from .version_info import APP_NAME, APP_VERSION, DESKTOP_FILE_NAME


class SettingsWindow(QMainWindow):
    """
    Kétpaneles elrendezés: bal oldalt a menüpontok (kategóriák), jobb oldalt
    a kiválasztott kategória oldala. Új kategória: egy `_build_..._page()`
    metódus + egy `_add_page()` hívás az __init__-ben.
    """

    # Az aktív profil megváltozott (új név a paraméter) — a főablak ebből frissíti a feliratát.
    location_changed = Signal(str)

    def __init__(self, log_file=None, parent=None):
        super().__init__(parent)
        self.log_file = log_file
        self._location_labels: list[QLabel] = []
        self._migrate_mpv_output()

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
        self._add_page("Profilok", "go-home", self._build_locations_page())
        self._add_page("Módváltás", "video-display", self._build_profile_switch_page())
        self._add_page("Hang", "audio-speakers", self._build_audio_page())
        self._add_page("Elrendezés", "preferences-desktop-display", self._build_layout_page())
        self._add_page("Naplózás", "text-x-log", self._build_logging_page())
        self.menu.setCurrentRow(1)
        self.layout_window = None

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

    def _location_label(self) -> QLabel:
        lbl = QLabel()
        lbl.setObjectName("hint")
        lbl.setWordWrap(True)
        self._location_labels.append(lbl)
        self._refresh_location_labels()
        return lbl

    def _refresh_location_labels(self):
        text = f"Az aktív profilra vonatkozik: <b>{get_active_location()}</b>"
        for lbl in self._location_labels:
            lbl.setText(text)

    def _migrate_mpv_output(self):
        """Régi mpv.conf-blokk átvétele az aktív profil beállításába (egyszeri)."""
        try:
            if not get_setting(MPV_OUTPUT) and current_mpv_choice():
                set_setting(MPV_OUTPUT, current_mpv_choice())
        except OSError:
            pass

    def _build_locations_page(self) -> QWidget:
        page, lay = self._new_page("Profilok")

        info = QLabel(
            "Minden profilnak külön beállításai vannak (pl. Soundbar keresése, "
            "mpv hangkimenet). Az aktív profil beállításai érvényesek a Laptop / "
            "Film módokra. A kijelzők elrendezése is profilonként külön mentődik "
            "(Elrendezés oldal), és bármelyik profil bármelyik TV-vel kipróbálható."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        self.loc_list = QListWidget()
        self.loc_list.setObjectName("menu")
        self.loc_list.setMaximumHeight(150)
        self.loc_list.itemDoubleClicked.connect(lambda _i: self._activate_location())
        lay.addWidget(self.loc_list)

        row = QHBoxLayout()
        for text, slot in (
            ("Aktívvá tesz", self._activate_location),
            ("Új…", self._new_location),
            ("Átnevezés…", self._rename_location),
            ("Törlés", self._delete_location),
        ):
            b = QPushButton(text)
            b.clicked.connect(slot)
            row.addWidget(b)
        row.addStretch(1)
        lay.addLayout(row)

        hint = QLabel(
            "Az „Új…” az aktív profil beállításait másolja. A profil "
            "váltásakor az mpv hangkimenete is átáll az új profil szerint."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        self._refresh_location_list()
        return page

    def _refresh_location_list(self, select: str | None = None):
        active = get_active_location()
        self.loc_list.clear()
        for name in list_locations():
            item = QListWidgetItem(f"{name}  (aktív)" if name == active else name)
            item.setData(Qt.ItemDataRole.UserRole, name)
            if name == active:
                f = item.font()
                f.setBold(True)
                item.setFont(f)
            self.loc_list.addItem(item)
            if name == (select or active):
                self.loc_list.setCurrentItem(item)

    def _selected_location(self) -> str | None:
        item = self.loc_list.currentItem()
        return item.data(Qt.ItemDataRole.UserRole) if item else None

    def _location_error(self, e: Exception):
        log(self.log_file, f"[SETTINGS] profil művelet sikertelen: {e!r}")
        QMessageBox.warning(self, "Profilok", str(e))

    def _activate_location(self):
        name = self._selected_location()
        if not name or name == get_active_location():
            return
        try:
            set_active_location(name)
            apply_mpv_choice(get_setting(MPV_OUTPUT) or "")
        except (OSError, ValueError) as e:
            self._location_error(e)
            return
        log(self.log_file, f"[SETTINGS] aktív profil: {name}")
        self._reload_location_widgets()
        self.location_changed.emit(name)

    def _new_location(self):
        name, ok = QInputDialog.getText(self, "Új profil", "A profil neve:")
        if not ok or not name.strip():
            return
        try:
            add_location(name)
        except (OSError, ValueError) as e:
            self._location_error(e)
            return
        log(self.log_file, f"[SETTINGS] új profil: {name.strip()}")
        self._refresh_location_list(select=name.strip())

    def _rename_location(self):
        old = self._selected_location()
        if not old:
            return
        new, ok = QInputDialog.getText(self, "Profil átnevezése", "Az új név:", text=old)
        if not ok or not new.strip() or new.strip() == old:
            return
        was_active = old == get_active_location()
        try:
            rename_location(old, new)
        except (OSError, ValueError) as e:
            self._location_error(e)
            return
        log(self.log_file, f"[SETTINGS] profil átnevezve: {old} -> {new.strip()}")
        self._refresh_location_list(select=new.strip())
        self._refresh_location_labels()
        if was_active:
            self.location_changed.emit(new.strip())

    def _delete_location(self):
        name = self._selected_location()
        if not name:
            return
        if QMessageBox.question(
            self, "Profil törlése", f"Biztosan törlöd a(z) „{name}” profilt és a beállításait?"
        ) != QMessageBox.StandardButton.Yes:
            return
        was_active = name == get_active_location()
        try:
            delete_location(name)
            if was_active:
                apply_mpv_choice(get_setting(MPV_OUTPUT) or "")
        except (OSError, ValueError) as e:
            self._location_error(e)
            return
        log(self.log_file, f"[SETTINGS] profil törölve: {name}")
        self._refresh_location_list()
        if was_active:
            self._reload_location_widgets()
            self.location_changed.emit(get_active_location())

    def _reload_location_widgets(self):
        """Az aktív profil értékeinek újratöltése a profil-függő vezérlőkbe."""
        self._refresh_location_list()
        self._refresh_location_labels()
        self.cb_soundbar.blockSignals(True)
        self.cb_soundbar.setChecked(bool(get_setting(USE_SOUNDBAR)))
        self.cb_soundbar.blockSignals(False)
        self.combo_mpv.blockSignals(True)
        self.combo_mpv.setCurrentIndex(max(0, self.combo_mpv.findData(get_setting(MPV_OUTPUT) or "")))
        self.combo_mpv.blockSignals(False)
        self.combo_direction.blockSignals(True)
        self.combo_direction.setCurrentIndex(
            max(0, self.combo_direction.findData(get_setting(TV_DIRECTION) or "auto"))
        )
        self.combo_direction.blockSignals(False)

    def _build_profile_switch_page(self) -> QWidget:
        page, lay = self._new_page("Módváltás")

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

        self.cb_soundbar = QCheckBox("Soundbar keresése (külön kimenetként)")
        self.cb_soundbar.setChecked(bool(get_setting(USE_SOUNDBAR)))
        self.cb_soundbar.toggled.connect(self._on_soundbar_toggled)
        lay.addSpacing(8)
        lay.addWidget(self.cb_soundbar)

        sb_hint = QLabel(
            "Kikapcsolva a program csak a laptoppal és egy TV-vel számol: a "
            "külső kijelző a TV, Film módban a hang a TV HDMI-kimenetére megy. "
            "Bekapcsolva a régi felállás él (laptop + TV + Soundbar)."
        )
        sb_hint.setObjectName("hint")
        sb_hint.setWordWrap(True)
        lay.addWidget(sb_hint)
        lay.addWidget(self._location_label())
        return page

    def _build_audio_page(self) -> QWidget:
        page, lay = self._new_page("Hangkimenet")

        info = QLabel(
            "Az mpv lejátszó hangja közvetlenül az ALSA-n megy, ezért nem követi "
            "a profilváltáskor beállított alapértelmezett hangkimenetet. Itt "
            "adhatod meg, hova menjen az mpv hangja."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        self.combo_mpv = RadioChoice()
        self.combo_mpv.addItem("Nem módosít (az mpv.conf szerint)", "")
        for key, (name, _lines) in MPV_CHOICES.items():
            self.combo_mpv.addItem(name, key)
        self.combo_mpv.setCurrentIndex(max(0, self.combo_mpv.findData(get_setting(MPV_OUTPUT) or "")))
        self.combo_mpv.currentIndexChanged.connect(self._on_mpv_changed)
        lay.addSpacing(6)
        lay.addWidget(QLabel("mpv kimenete:"))
        lay.addWidget(self.combo_mpv)
        lay.addWidget(self._location_label())

        hint = QLabel(
            "A beállítás az újonnan indított mpv-ktől él. A program egy jelölt "
            "blokkot ír az mpv.conf végére, a fájl többi sorát nem módosítja; "
            "„Nem módosít” választással a blokk törlődik. Az első módosítás előtt "
            "mentés készül: mpv.conf.monitor-config.bak. A Dolby/DTS továbbküldés "
            "(passthrough) csak a Soundbar és a TV kimenetnél működik."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    def _on_mpv_changed(self, _index: int):
        key = self.combo_mpv.currentData() or ""
        try:
            set_setting(MPV_OUTPUT, key)
            apply_mpv_choice(key)
            log(self.log_file, f"[SETTINGS] mpv hangkimenet={key!r}")
        except (OSError, ValueError) as e:
            log(self.log_file, f"[SETTINGS] mpv.conf írása sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)

    def _build_logging_page(self) -> QWidget:
        page, lay = self._new_page("Naplózás")

        info = QLabel(
            f"A Monitor-Config naplója:<br><code>{LOG_FILE_PATH}</code>"
        )
        info.setWordWrap(True)
        info.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(info)

        enabled, verbose = current_mpv_log()
        self.cb_mpv_log = QCheckBox("mpv napló mentése fájlba")
        self.cb_mpv_log.setChecked(enabled)
        self.cb_mpv_verbose = QCheckBox("Részletes hangnapló (hangkimenet, passthrough)")
        self.cb_mpv_verbose.setChecked(verbose)
        self.cb_mpv_verbose.setEnabled(enabled)
        self.cb_mpv_log.toggled.connect(self._on_mpv_log_changed)
        self.cb_mpv_verbose.toggled.connect(self._on_mpv_log_changed)
        lay.addSpacing(8)
        lay.addWidget(self.cb_mpv_log)
        lay.addWidget(self.cb_mpv_verbose)

        hint = QLabel(
            f"Az mpv konzolkimenete ide kerül: <code>{MPV_LOG_PATH}</code>. "
            "Minden indításkor felülíródik, a legutóbbi lejátszás naplója marad "
            "benne. Az újonnan indított mpv-kre hat. Hasznos pl. akkor, ha a "
            "soundbar PCM-re esik vissza passthrough helyett. A beállítás az "
            "mpv.conf végén lévő jelölt blokkba kerül."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        hint.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        lay.addWidget(hint)
        return page

    def _on_mpv_log_changed(self, _checked: bool = False):
        enabled = self.cb_mpv_log.isChecked()
        verbose = self.cb_mpv_verbose.isChecked()
        self.cb_mpv_verbose.setEnabled(enabled)
        try:
            apply_mpv_log(enabled, verbose)
            log(self.log_file, f"[SETTINGS] mpv napló={enabled} részletes={verbose}")
        except OSError as e:
            log(self.log_file, f"[SETTINGS] mpv.conf írása sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)

    def _build_layout_page(self) -> QWidget:
        page, lay = self._new_page("Kijelzők elrendezése")

        info = QLabel(
            "Itt adhatod meg, hogyan helyezkedjen el a laptop és a TV egymáshoz "
            "képest Film / sorozat módban."
        )
        info.setWordWrap(True)
        lay.addWidget(info)

        self.combo_direction = RadioChoice()
        self.combo_direction.addItem("Automatikus (mentett elrendezés, ennek híján felül)", "auto")
        for key, name in DIRECTIONS.items():
            self.combo_direction.addItem(f"A TV a laptop {name.lower()}", key)
        self.combo_direction.setCurrentIndex(
            max(0, self.combo_direction.findData(get_setting(TV_DIRECTION) or "auto"))
        )
        self.combo_direction.currentIndexChanged.connect(self._on_direction_changed)
        lay.addSpacing(6)
        lay.addWidget(QLabel("A TV helye a laptophoz képest:"))
        lay.addWidget(self.combo_direction)
        lay.addWidget(self._location_label())

        dir_hint = QLabel(
            "Rögzített irány esetén az elhelyezés bármelyik TV-vel ugyanaz, így a "
            "profilok bárhol kipróbálhatók. A húzós szerkesztő csak az "
            "„Automatikus” beállításnál számít."
        )
        dir_hint.setObjectName("hint")
        dir_hint.setWordWrap(True)
        lay.addWidget(dir_hint)
        lay.addSpacing(10)

        btn = QPushButton("Kijelzők elrendezése…")
        btn.clicked.connect(self._open_layout_window)
        row = QHBoxLayout()
        row.addWidget(btn)
        row.addStretch(1)
        lay.addLayout(row)

        hint = QLabel("A TV-nek csatlakoztatva kell lennie a szerkesztéshez.")
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        lay.addWidget(hint)
        return page

    def _on_direction_changed(self, _index: int):
        key = self.combo_direction.currentData() or "auto"
        try:
            set_setting(TV_DIRECTION, key)
            log(self.log_file, f"[SETTINGS] tv_direction={key!r}")
        except OSError as e:
            log(self.log_file, f"[SETTINGS] mentés sikertelen: {e!r}")
            self.statusBar().showMessage(f"Mentés sikertelen: {e}", 6000)

    def _open_layout_window(self):
        from .layout_window import LayoutWindow

        if self.layout_window is None:
            self.layout_window = LayoutWindow(self.log_file, parent=self)
        else:
            self.layout_window.reload()
        self.layout_window.show()
        self.layout_window.raise_()
        self.layout_window.activateWindow()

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

    def _on_soundbar_toggled(self, checked: bool):
        try:
            set_setting(USE_SOUNDBAR, checked)
            log(self.log_file, f"[SETTINGS] {USE_SOUNDBAR}={checked}")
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
QRadioButton { spacing: 8px; padding: 3px 0; }
""".replace("@ICONS@", (Path(__file__).resolve().parent / "assets" / "icons").as_posix())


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
