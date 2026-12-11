# -*- coding: utf-8 -*-
"""
Tippek ablak — bal oldalt a témák listája, jobb oldalt a kiválasztott leírása.

A tippek HTML fájlok a monitor_config/tippek/ mappában. Új tipp: új .html
fájl a mappában (a fájlnév előtagja adja a sorrendet, pl. 06-valami.html);
az első <h1>Cím</h1> a lista felirata. A megjelenést a tippek/stilus.css adja.
Programozás nem kell hozzá.
"""

from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFrame, QListWidget, QListWidgetItem,
    QSplitter, QTextBrowser, QVBoxLayout,
)

from .dialog_style import DIALOG_QSS
from .version_info import APP_NAME

TIPS_DIR = Path(__file__).resolve().parent / "tippek"


def load_tips(directory: Path = TIPS_DIR) -> list[tuple[str, str]]:
    """(cím, html-szöveg) párok fájlnév szerinti sorrendben."""
    tips: list[tuple[str, str]] = []
    for path in sorted(directory.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        title = path.stem
        m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S | re.I)
        if m:
            title = re.sub(r"<[^>]+>", "", m.group(1)).strip()
        tips.append((title, text))
    return tips


class TipsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Tippek – {APP_NAME}")
        self.resize(860, 480)
        self.setStyleSheet(DIALOG_QSS)

        self.list = QListWidget(self)
        self.list.setMinimumWidth(270)
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self.view = QTextBrowser(self)
        self.view.setOpenExternalLinks(True)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        try:
            css = (TIPS_DIR / "stilus.css").read_text(encoding="utf-8")
            self.view.document().setDefaultStyleSheet(css)
        except OSError:
            pass

        self._tips = load_tips()
        for title, text in self._tips:
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, text)
            self.list.addItem(item)

        self.list.currentItemChanged.connect(self._show_current)
        if self._tips:
            self.list.setCurrentRow(0)
        else:
            self.view.setPlainText("Nincs tipp a(z) " + str(TIPS_DIR) + " mappában.")

        split = QSplitter(self)
        split.addWidget(self.list)
        split.addWidget(self.view)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)

        btns = QDialogButtonBox(QDialogButtonBox.StandardButton.Close, parent=self)
        btns.button(QDialogButtonBox.StandardButton.Close).setText("Bezárás")
        btns.rejected.connect(self.reject)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(14)
        lay.addWidget(split)
        lay.addWidget(btns)

    def _show_current(self, item, _prev=None):
        if item is not None:
            self.view.setHtml(item.data(Qt.ItemDataRole.UserRole))
