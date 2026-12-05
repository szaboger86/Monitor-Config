# -*- coding: utf-8 -*-
"""
Közös megjelenés: KDE Breeze stílus + Automatikus / Világos / Sötét téma.

Az ablakok nem rajzolják maguk a gombokat, görgetősávot stb. — azt a Breeze
stílus teszi, a rendszer (vagy a választott téma) színeivel. Itt csak a saját,
névvel ellátott elemek (kártya, csempe, állapotsor …) kapnak egy kis stíluslapot,
amelynek a színeit a paletta határozza meg, így világos és sötét témában is
jól néznek ki.

  Automatikus — a KDE aktuális színsémáját követi (nem írjuk felül a palettát)
  Világos     — Breeze Light színek
  Sötét       — Breeze Dark színek
"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication, QStyleFactory

from .settings import THEME_MODE, get_setting

THEME_AUTO = "auto"
THEME_LIGHT = "light"
THEME_DARK = "dark"
THEME_MODES = (THEME_AUTO, THEME_LIGHT, THEME_DARK)

# Breeze jelzőszínek (positive / negative / neutral) — mindkét témán jól olvashatók.
_OK = "#27ae60"
_ERROR = "#da4453"
_WARN = "#f67400"

_system_palette: QPalette | None = None   # az indításkori (rendszer) paletta
_palette_forced = False                    # felülírtuk-e már a palettát
_applying = False                          # védelem a rekurzió ellen
_watcher: "_PaletteWatcher | None" = None


# --------------------------------------------------------------------------- #
# Színek
# --------------------------------------------------------------------------- #

def _mix(a: QColor, b: QColor, t: float) -> QColor:
    """a és b keveréke: t=0 → a, t=1 → b."""
    return QColor(
        round(a.red() * (1 - t) + b.red() * t),
        round(a.green() * (1 - t) + b.green() * t),
        round(a.blue() * (1 - t) + b.blue() * t),
    )


def _breeze_palette(dark: bool) -> QPalette:
    if dark:
        window, window_text = QColor(49, 54, 59), QColor(239, 240, 241)
        base, alt_base, text = QColor(35, 38, 39), QColor(49, 54, 59), QColor(252, 252, 252)
        tooltip_base, link = QColor(49, 54, 59), QColor(29, 153, 243)
    else:
        window, window_text = QColor(239, 240, 241), QColor(35, 38, 39)
        base, alt_base, text = QColor(252, 252, 252), QColor(247, 247, 247), QColor(35, 38, 39)
        tooltip_base, link = QColor(247, 247, 247), QColor(41, 128, 185)
    highlight = QColor(61, 174, 233)

    p = QPalette()
    p.setColor(QPalette.ColorRole.Window, window)
    p.setColor(QPalette.ColorRole.WindowText, window_text)
    p.setColor(QPalette.ColorRole.Base, base)
    p.setColor(QPalette.ColorRole.AlternateBase, alt_base)
    p.setColor(QPalette.ColorRole.Text, text)
    p.setColor(QPalette.ColorRole.Button, window)
    p.setColor(QPalette.ColorRole.ButtonText, window_text)
    p.setColor(QPalette.ColorRole.BrightText, QColor(255, 255, 255))
    p.setColor(QPalette.ColorRole.ToolTipBase, tooltip_base)
    p.setColor(QPalette.ColorRole.ToolTipText, window_text)
    p.setColor(QPalette.ColorRole.Highlight, highlight)
    p.setColor(QPalette.ColorRole.HighlightedText, QColor(252, 252, 252))
    p.setColor(QPalette.ColorRole.Link, link)
    p.setColor(QPalette.ColorRole.LinkVisited, QColor(127, 140, 141))
    p.setColor(QPalette.ColorRole.PlaceholderText, _mix(text, base, 0.5))
    p.setColor(QPalette.ColorRole.Light, window.lighter(150))
    p.setColor(QPalette.ColorRole.Midlight, window.lighter(120))
    p.setColor(QPalette.ColorRole.Mid, window.darker(135))
    p.setColor(QPalette.ColorRole.Dark, window.darker(170))
    p.setColor(QPalette.ColorRole.Shadow, QColor(0, 0, 0))

    disabled = _mix(window_text, window, 0.55)
    for role in (QPalette.ColorRole.WindowText, QPalette.ColorRole.Text,
                 QPalette.ColorRole.ButtonText):
        p.setColor(QPalette.ColorGroup.Disabled, role, disabled)
    return p


def status_color(name: str) -> str:
    """Szöveg-szín HTML-hez a jelenlegi témában: accent / ok / error / warn / muted."""
    pal = QApplication.palette()
    if name == "accent":
        return pal.color(QPalette.ColorRole.Highlight).name()
    if name == "ok":
        return _OK
    if name == "error":
        return _ERROR
    if name == "warn":
        return _WARN
    return _mix(pal.color(QPalette.ColorRole.WindowText),
                pal.color(QPalette.ColorRole.Window), 0.42).name()


# --------------------------------------------------------------------------- #
# Stíluslap (csak a saját, névvel ellátott elemekhez)
# --------------------------------------------------------------------------- #

_QSS_TEMPLATE = """
QLabel#windowTitle  { font-size: 15px; font-weight: 600; }
QLabel#originTag    { color: @muted@; font-size: 10.5px; }
QLabel#sectionTitle { font-weight: 600; }
QLabel#hint, QLabel#mutedLabel { color: @muted@; font-size: 11px; }

QFrame#card, QFrame#statusBar {
    background: @card@; border: 1px solid @border@; border-radius: 6px;
}
QLabel#statusDot { color: @ok@; font-size: 10px; padding-right: 4px; }

QFrame#tile { background: @card@; border: 1.5px solid @border@; border-radius: 8px; }
QFrame#tile:hover { border-color: @hover@; }
QFrame#tile:disabled { background: @window@; border-color: @soft@; }
QFrame#tile:disabled QLabel#tileTitle, QFrame#tile:disabled QLabel#tileSub { color: @disabled@; }
QFrame#tile[active="true"] { border-color: @accent@; background: @accent_bg@; }
QLabel#tileTitle { font-size: 13.5px; font-weight: 600; }
QFrame#tile[active="true"] QLabel#tileTitle { color: @accent@; }
QLabel#tileSub   { font-size: 11px; color: @muted@; }

QFrame#divider { background: @border@; max-height: 1px; border: none; }

QListWidget#menu { background: @card@; border: 1px solid @border@; border-radius: 6px;
                   padding: 4px; outline: 0; }
QListWidget#menu::item { padding: 7px 8px; border-radius: 4px; }
QListWidget#menu::item:hover    { background: @item_hover@; }
QListWidget#menu::item:selected { background: @accent@; color: @on_accent@; }

QFrame#busyPanel { background: @warn_bg@; border: 1px solid @warn_border@; border-radius: 6px; }
QPushButton#dangerButton { color: @error@; }

QTextEdit#logOutput { background: @card@; border: 1px solid @border@; border-radius: 6px;
                      padding: 8px; }

QScrollArea#pageScroll, QScrollArea#pageScroll > QWidget > QWidget { background: transparent; }
QLabel#gridHead  { padding: 4px 0 6px 0; border-bottom: 1px solid @border@; }
QLabel#gridLabel { color: @muted@; padding: 6px 0; border-bottom: 1px solid @soft@; }
QLabel#gridCell  { padding: 6px 0; border-bottom: 1px solid @soft@; }
"""


def build_qss(pal: QPalette) -> str:
    window = pal.color(QPalette.ColorRole.Window)
    text = pal.color(QPalette.ColorRole.WindowText)
    base = pal.color(QPalette.ColorRole.Base)
    accent = pal.color(QPalette.ColorRole.Highlight)
    border = _mix(window, text, 0.18)
    tokens = {
        "@window@": window,
        "@card@": base,
        "@border@": border,
        "@soft@": _mix(window, text, 0.09),
        "@muted@": QColor(status_color("muted")),
        "@disabled@": pal.color(QPalette.ColorGroup.Disabled, QPalette.ColorRole.WindowText),
        "@accent@": accent,
        "@on_accent@": pal.color(QPalette.ColorRole.HighlightedText),
        "@accent_bg@": _mix(base, accent, 0.16),
        "@hover@": _mix(border, accent, 0.55),
        "@item_hover@": _mix(base, text, 0.07),
        "@ok@": QColor(_OK),
        "@error@": QColor(_ERROR),
        "@warn_bg@": _mix(base, QColor(_WARN), 0.14),
        "@warn_border@": _mix(base, QColor(_WARN), 0.55),
    }
    qss = _QSS_TEMPLATE
    for key, color in tokens.items():
        qss = qss.replace(key, color.name())
    return qss


# --------------------------------------------------------------------------- #
# Alkalmazás
# --------------------------------------------------------------------------- #

class _PaletteWatcher(QObject):
    """Ha a rendszer színsémája (Automatikus módban) megváltozik, a
    stíluslap színeit is újraszámoljuk."""

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Type.ApplicationPaletteChange and not _applying:
            _refresh_qss(QApplication.instance())
        return False


def _refresh_qss(app) -> None:
    global _applying
    _applying = True
    try:
        app.setStyleSheet(build_qss(app.palette()))
    finally:
        _applying = False


def apply_theme(app, mode: str) -> None:
    """Beállítja a Breeze stílust és a témát (auto / light / dark), élőben is."""
    global _system_palette, _palette_forced, _watcher, _applying
    if _system_palette is None:
        _system_palette = QPalette(app.palette())
    if mode not in THEME_MODES:
        mode = THEME_AUTO

    _applying = True
    try:
        if "Breeze" in QStyleFactory.keys() and app.style().objectName().lower() != "breeze":
            app.setStyle("Breeze")
        if mode == THEME_AUTO:
            if _palette_forced:
                app.setPalette(_system_palette)
                _palette_forced = False
        else:
            app.setPalette(_breeze_palette(mode == THEME_DARK))
            _palette_forced = True
    finally:
        _applying = False

    _refresh_qss(app)
    if _watcher is None:
        _watcher = _PaletteWatcher(app)
        app.installEventFilter(_watcher)


def init_theme(app) -> None:
    """Indításkor: a mentett témamód alkalmazása."""
    apply_theme(app, get_setting(THEME_MODE))
