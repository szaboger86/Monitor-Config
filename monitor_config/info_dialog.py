# -*- coding: utf-8 -*-
"""
Információ ablak — a főablak címsorának „i” gombjával nyílik.

Kétpaneles elrendezés, mint a Beállítások ablaké (settings_window.py, közös
QSS): bal oldalt a fülek, jobb oldalt a kiválasztott fül kártyái. Új fül:
egy `_build_..._page()` metódus + egy `_add_page()` hívás az __init__-ben.
A Névjegy (verzió, program leírása) külön ablak: about.py.
"""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QScrollArea,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from .config import STATE_DIR
from .settings_window import QSS
from .version_info import APP_NAME, APP_VERSION, IS_PREVIEW, get_origin_label

# Az install_preview.sh írja a telepített Előzetes gyökerébe: "<ág> @ <commit>".
PREVIEW_SOURCE_FILE = Path(__file__).resolve().parent.parent / "PREVIEW_SOURCE"

# Stabil vs. Előzetes összevetés: (sor címe, Stabil, Előzetes) — rich text.
COMPARISON_ROWS = [
    ("Mire való", "napi használat", "új fejlesztések kipróbálása"),
    ("Honnan", "<code>.deb</code> csomag",
     "<code>Lenovo-ThinkPad-dev</code> ág pillanatképe"),
    ("Indítás", "menü: „Monitor Config”,<br><b>Super+P</b>, panel-widget",
     "menü / asztal:<br>„Monitor Config (Előzetes)”"),
    ("Program helye", "<code>/usr/share/monitor-config/</code>",
     "<code>~/.local/share/monitor-config-preview/</code>"),
    ("Napló", "<code>~/.local/state/monitor-config/</code>",
     "<code>~/.local/state/monitor-config-preview/</code>"),
]


def _preview_source() -> str | None:
    try:
        return PREVIEW_SOURCE_FILE.read_text(encoding="utf-8").strip() or None
    except OSError:
        return None


def _text(html: str, object_name: str | None = None) -> QLabel:
    lbl = QLabel(html)
    lbl.setWordWrap(True)
    lbl.setTextFormat(Qt.TextFormat.RichText)
    lbl.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    if object_name:
        lbl.setObjectName(object_name)
    return lbl


class InfoDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Információ – {APP_NAME}")
        self.setWindowIcon(QIcon.fromTheme("help-about"))
        self.setModal(True)
        self.setMinimumSize(720, 460)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(12)

        title = QLabel("Információ")
        title.setObjectName("windowTitle")
        root.addWidget(title)

        # -- Bal: fülek, jobb: oldalak --------------------------------------- #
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

        self._add_page("Általános", "help-about", self._build_general_page())
        self._add_page("Összehasonlítás", "view-split-left-right", self._build_comparison_page())
        self._add_page("Frissítés", "system-software-update", self._build_update_page())
        self.menu.setCurrentRow(0)

        # -- Bezárás --------------------------------------------------------- #
        bottom = QHBoxLayout()
        bottom.addStretch(1)
        close_btn = QPushButton("Bezárás")
        close_btn.clicked.connect(self.accept)
        bottom.addWidget(close_btn)
        root.addLayout(bottom)

        self.setStyleSheet(QSS + INFO_QSS)

    # ----------------------------------------------------------------- #
    # Oldalak
    # ----------------------------------------------------------------- #

    def _add_page(self, name: str, icon_name: str, page: QWidget):
        QListWidgetItem(QIcon.fromTheme(icon_name), name, self.menu)
        self.pages.addWidget(page)

    @staticmethod
    def _new_page() -> tuple[QWidget, QVBoxLayout]:
        """Görgethető üres oldal; a kártyák ennek a layoutjába kerülnek."""
        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setContentsMargins(0, 0, 4, 0)
        lay.setSpacing(12)

        scroll = QScrollArea()
        scroll.setObjectName("pageScroll")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.setWidget(content)
        return scroll, lay

    @staticmethod
    def _add_card(page_lay: QVBoxLayout, section_title: str) -> QVBoxLayout:
        """Fehér kártya címmel az oldalra; a kártya layoutját adja vissza."""
        card = QFrame()
        card.setObjectName("card")
        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(14, 12, 14, 12)
        card_lay.setSpacing(8)

        section = QLabel(section_title)
        section.setObjectName("sectionTitle")
        card_lay.addWidget(section)

        page_lay.addWidget(card)
        return card_lay

    def _build_general_page(self) -> QWidget:
        page, lay = self._new_page()
        card = self._add_card(lay, "Most fut")

        current = f"<b>{get_origin_label()}</b>, {APP_VERSION}"
        source = _preview_source() if IS_PREVIEW else None
        if source:
            current += f" (forrás: <code>{source}</code>)"
        card.addWidget(_text(current))
        card.addWidget(_text(f"Napló: <code>{STATE_DIR}</code>"))

        lay.addStretch(1)
        return page

    def _build_comparison_page(self) -> QWidget:
        page, lay = self._new_page()
        card = self._add_card(lay, "Stabil és Előzetes változat")

        grid = QGridLayout()
        grid.setHorizontalSpacing(16)
        grid.setVerticalSpacing(0)
        for col, head in ((1, "Stabil"), (2, "Előzetes")):
            grid.addWidget(_text(f"<b>{head}</b>", "gridHead"), 0, col)
        for row, (label, stable, preview) in enumerate(COMPARISON_ROWS, start=1):
            grid.addWidget(_text(label, "gridLabel"), row, 0, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(_text(stable, "gridCell"), row, 1, Qt.AlignmentFlag.AlignTop)
            grid.addWidget(_text(preview, "gridCell"), row, 2, Qt.AlignmentFlag.AlignTop)
        grid.setColumnStretch(1, 1)
        grid.setColumnStretch(2, 1)
        card.addLayout(grid)

        card.addWidget(_text(
            "A két változat egymástól függetlenül fut, egymás fájljaihoz nem "
            "nyúlnak. A kijelzőfelvétel és a beállítások "
            "(<code>~/.config/monitor-config/</code>) <b>közösek</b>, mert "
            "ugyanarra a gépre vonatkoznak.",
            "hint",
        ))

        lay.addStretch(1)
        return page

    def _build_update_page(self) -> QWidget:
        page, lay = self._new_page()

        card = self._add_card(lay, "Az Előzetes frissítése")
        card.addWidget(_text(
            "Az Előzetes egy <b>pillanatkép</b>: a telepítés pillanatában "
            "érvényes állapotot tartalmazza. A repóban végzett szerkesztés, "
            "commit vagy ágváltás <b>nem</b> hat rá magától. Frissítés:"
        ))
        card.addWidget(_text(
            "<ol style='margin-left:-20px'>"
            "<li>A változást commitold a <code>Lenovo-ThinkPad-dev</code> ágra "
            "(a commitolatlan módosítások nem kerülnek át).</li>"
            "<li>Futtasd újra a telepítőt a repó gyökeréből:<br>"
            "<code>packaging/preview/install_preview.sh</code></li>"
            "<li>Indítsd újra az Előzetest.</li>"
            "</ol>"
        ))
        card.addWidget(_text(
            "Más ágból / commitból: <code>install_preview.sh &lt;ág&gt;</code><br>"
            "Eltávolítás: <code>install_preview.sh --remove</code> (a napló megmarad).",
            "hint",
        ))

        card = self._add_card(lay, "A Stabil frissítése")
        card.addWidget(_text(
            "Ha az Előzetes beválik: a <code>Lenovo-ThinkPad-dev</code> ág átkerül "
            "a <code>Lenovo-ThinkPad-main</code> ágra, abból készül az új "
            "<code>.deb</code>, és annak telepítése frissíti a Stabil változatot "
            "(a Super+P-t és a panel-widgetet is)."
        ))

        lay.addStretch(1)
        return page


# A Beállítások ablak QSS-e mellé: görgetési terület + összevető rács.
INFO_QSS = """
QScrollArea#pageScroll, QScrollArea#pageScroll > QWidget > QWidget { background: transparent; }
QLabel#gridHead  { padding: 4px 0 6px 0; border-bottom: 1px solid #d7dbe0; }
QLabel#gridLabel { color: #6b7280; padding: 6px 0; border-bottom: 1px solid #eef0f2; }
QLabel#gridCell  { padding: 6px 0; border-bottom: 1px solid #eef0f2; }
"""
