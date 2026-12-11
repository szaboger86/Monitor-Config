# -*- coding: utf-8 -*-
"""
Közös kisebb vezérlők. A megjelenést (színek, keretek) a theme.py adja.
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
