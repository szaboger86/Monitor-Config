# -*- coding: utf-8 -*-
"""
A kisebb párbeszédablakok (Tippek, Névjegy) közös stílusa — a főablak
Breeze-közeli, kék akcentes megjelenésével egyező színekkel.
"""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QButtonGroup, QRadioButton, QVBoxLayout, QWidget


class RadioChoice(QWidget):
    """
    Választógombos lista, a QComboBox helyett (hasonló felülettel: addItem,
    findData, setCurrentIndex, currentData, currentIndexChanged).

    A QComboBox legördülő popupja Breeze/Wayland alatt áttetsző, és a QSS
    nem tudja átlátszatlanná tenni (a mögötte lévő szöveg átütött rajta).
    Kevés lehetőségnél a választógomb úgyis átláthatóbb.
    """

    currentIndexChanged = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(4)
        self._group = QButtonGroup(self)
        self._data: list = []
        self._group.idToggled.connect(self._on_toggled)

    def addItem(self, text: str, data=None):
        btn = QRadioButton(text)
        index = len(self._data)
        self._data.append(data)
        self._group.addButton(btn, index)
        self._lay.addWidget(btn)

    def findData(self, data) -> int:
        try:
            return self._data.index(data)
        except ValueError:
            return -1

    def count(self) -> int:
        return len(self._data)

    def currentIndex(self) -> int:
        return self._group.checkedId()

    def currentData(self):
        i = self.currentIndex()
        return self._data[i] if 0 <= i < len(self._data) else None

    def setCurrentIndex(self, index: int):
        btn = self._group.button(index)
        if btn is not None:
            btn.setChecked(True)

    def _on_toggled(self, index: int, checked: bool):
        if checked:
            self.currentIndexChanged.emit(index)


DIALOG_QSS = """
QDialog, QWidget   { background: #eef0f2; color: #1b1e24;
                     font-family: "Noto Sans"; font-size: 12.5px; }

QRadioButton { spacing: 8px; padding: 3px 0; }

QListWidget, QTextBrowser {
    background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 6px;
}
QListWidget { outline: none; }
QListWidget::item { padding: 8px 6px; border-radius: 6px; }
QListWidget::item:hover    { background: #f5f8fc; }
QListWidget::item:selected { background: #e8f0fe; color: #2563eb; }

QSplitter::handle { background: transparent; }

QPushButton {
    background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 8px 16px;
}
QPushButton:hover   { background: #f5f8fc; border-color: #b9c4d4; }
QPushButton:pressed { background: #e8ecf0; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: #c3cad3; border-radius: 4px; min-height: 30px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
"""
