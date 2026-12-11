# -*- coding: utf-8 -*-
"""
Tippek ablak — bal oldalt a témák listája, jobb oldalt a kiválasztott leírása.

A tippek gépenként külön, szerkeszthetők: a ~/.config/monitor-config/tippek/
mappában élnek (HTML fájlok). Első megnyitáskor a program a mellékelt
(monitor_config/tippek/) tippeket átmásolja oda; onnantól a helyi mappa az
érvényes, így a ThinkPaden és a LOQ-n más-más tippek lehetnek.

Az ablakban a „Szerkesztés” gombbal formázó eszköztáras szerkesztő nyílik
(félkövér, dőlt, cím, listák, kód, link). A mentés tiszta HTML-t ír
(<h1>, <p>, <b>, <i>, <ul>…), amit kézzel is lehet szerkeszteni. A tipp
címe az első <h1>; a fájlnév előtagja (01-, 02-…) adja a sorrendet.
A megjelenést a mellékelt tippek/stilus.css adja.
"""

from __future__ import annotations

import html
import re
import shutil
import unicodedata
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QAction, QColor, QFont, QTextBlockFormat, QTextCharFormat, QTextCursor, QTextListFormat
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QInputDialog, QListWidget, QListWidgetItem,
    QMessageBox, QPushButton, QSplitter, QStackedWidget, QTextBrowser,
    QTextEdit, QToolBar, QVBoxLayout, QWidget,
)

from .kscreen_input import CONFIG_DIR
from .version_info import APP_NAME

# A mellékelt (alapértelmezett) tippek és a stíluslap helye.
BUNDLED_TIPS_DIR = Path(__file__).resolve().parent / "tippek"
# A gépenként szerkeszthető tippek helye.
USER_TIPS_DIR = CONFIG_DIR / "tippek"

HEADING_SCALE = {1: 1.55, 2: 1.25}


# --------------------------------------------------------------------- #
# Tippek betöltése / mentése (Qt-widget nélkül is használható)
# --------------------------------------------------------------------- #

def ensure_user_tips(user_dir: Path = USER_TIPS_DIR, bundled_dir: Path = BUNDLED_TIPS_DIR) -> None:
    """Első használatkor átmásolja a mellékelt tippeket a helyi mappába."""
    if user_dir.exists():
        return
    try:
        user_dir.mkdir(parents=True, exist_ok=True)
        for path in sorted(bundled_dir.glob("*.html")):
            shutil.copy2(path, user_dir / path.name)
    except OSError:
        pass


def restore_missing_bundled(user_dir: Path = USER_TIPS_DIR, bundled_dir: Path = BUNDLED_TIPS_DIR) -> int:
    """A hiányzó mellékelt tippek visszamásolása; a meglévőket nem írja felül."""
    user_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for path in sorted(bundled_dir.glob("*.html")):
        target = user_dir / path.name
        if not target.exists():
            shutil.copy2(path, target)
            count += 1
    return count


def tip_title(text: str, fallback: str = "") -> str:
    m = re.search(r"<h1[^>]*>(.*?)</h1>", text, re.S | re.I)
    if m:
        title = html.unescape(re.sub(r"<[^>]+>", "", m.group(1))).strip()
        if title:
            return title
    return fallback


def load_tips(directory: Path = USER_TIPS_DIR) -> list[tuple[str, str, Path]]:
    """(cím, html-szöveg, fájl) hármasok fájlnév szerinti sorrendben."""
    tips: list[tuple[str, str, Path]] = []
    for path in sorted(directory.glob("*.html")):
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        tips.append((tip_title(text, path.stem), text, path))
    return tips


def _slug(title: str) -> str:
    folded = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = re.sub(r"[^a-z0-9]+", "-", folded.lower()).strip("-")
    return slug[:40] or "tipp"


def new_tip_path(title: str, directory: Path = USER_TIPS_DIR) -> Path:
    """Új fájlnév: a legnagyobb sorszám + 1, a cím ékezetmentes változatával."""
    numbers = [int(m.group(1)) for p in directory.glob("*.html") if (m := re.match(r"(\d+)-", p.name))]
    number = (max(numbers) if numbers else 0) + 1
    return directory / f"{number:02d}-{_slug(title)}.html"


def write_tip(path: Path, html_text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".html.tmp")
    tmp.write_text(html_text, encoding="utf-8")
    tmp.replace(path)


# --------------------------------------------------------------------- #
# Tiszta HTML a szerkesztő dokumentumából (a Qt saját toHtml()-je helyett)
# --------------------------------------------------------------------- #

def _is_code(cf: QTextCharFormat) -> bool:
    font = cf.font()
    return cf.fontFixedPitch() or font.fixedPitch() or "mono" in font.family().lower()


def _fragment_html(cf: QTextCharFormat, text: str, in_heading: bool) -> str:
    out = html.escape(text, quote=False).replace(" ", "<br>")
    if not out.strip() and "<br>" not in out:
        return out
    if _is_code(cf):
        out = f"<code>{out}</code>"
    if cf.fontUnderline() and not cf.isAnchor():
        out = f"<u>{out}</u>"
    if cf.fontItalic():
        out = f"<i>{out}</i>"
    if cf.fontWeight() >= QFont.Weight.DemiBold and not in_heading:
        out = f"<b>{out}</b>"
    if cf.isAnchor() and cf.anchorHref():
        out = f'<a href="{html.escape(cf.anchorHref(), quote=True)}">{out}</a>'
    return out


def document_to_html(doc) -> str:
    """A QTextDocument tiszta, a tippek/stilus.css-sel megjelenő HTML-je."""
    lines: list[str] = []
    open_list: tuple[object, str] | None = None  # (QTextList, tag)

    def close_list():
        nonlocal open_list
        if open_list is not None:
            lines.append(f"</{open_list[1]}>")
            open_list = None

    block = doc.begin()
    while block.isValid():
        level = block.blockFormat().headingLevel()
        frags = [it.fragment() for it in block if it.fragment().isValid()]
        texts = [f.text() for f in frags]
        if texts:
            texts[-1] = texts[-1].rstrip()  # a Qt a bekezdés végére szóközt tehet
        inner = "".join(
            _fragment_html(f.charFormat(), t, level > 0) for f, t in zip(frags, texts)
        )
        if not inner.strip():
            block = block.next()
            continue

        lst = block.textList()
        if lst is not None:
            style = lst.format().style()
            tag = "ol" if style == QTextListFormat.Style.ListDecimal else "ul"
            if open_list is None or open_list[0] != lst:
                close_list()
                lines.append(f"<{tag}>")
                open_list = (lst, tag)
            lines.append(f"<li>{inner}</li>")
        else:
            close_list()
            tag = f"h{level}" if 1 <= level <= 2 else "p"
            lines.append(f"<{tag}>{inner}</{tag}>")
        block = block.next()
    close_list()
    return "\n".join(lines) + "\n"


# --------------------------------------------------------------------- #
# Szerkesztő eszköztárral
# --------------------------------------------------------------------- #

class TipEditor(QWidget):
    """Formázó eszköztár + szövegmező. Az eszköztár csak tiszta HTML-ben
    megőrizhető formázásokat kínál."""

    def __init__(self, css: str, parent=None):
        super().__init__(parent)
        self.edit = QTextEdit(self)
        self.edit.setAcceptRichText(False)  # beillesztéskor ne jöjjön idegen formázás
        self.edit.document().setDefaultStyleSheet(css)
        self.edit.setFrameShape(QFrame.Shape.NoFrame)

        self.bar = QToolBar(self)
        self.bar.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonTextOnly)

        def action(text, tip, slot, checkable=False, font=None):
            act = QAction(text, self)
            act.setToolTip(tip)
            act.setCheckable(checkable)
            if font is not None:
                act.setFont(font)
            act.triggered.connect(slot)
            self.bar.addAction(act)
            return act

        bold = QFont(); bold.setBold(True)
        italic = QFont(); italic.setItalic(True)
        underline = QFont(); underline.setUnderline(True)
        mono = QFont("monospace")

        self.act_bold = action("B", "Félkövér", self._toggle_bold, True, bold)
        self.act_italic = action("I", "Dőlt", self._toggle_italic, True, italic)
        self.act_underline = action("U", "Aláhúzott", self._toggle_underline, True, underline)
        self.act_code = action("</>", "Kód (programnév, parancs)", self._toggle_code, True, mono)
        self.bar.addSeparator()
        self.act_h1 = action("Cím", "Cím (a tipp neve a listában) — minden tippnek legyen egy", lambda: self._set_heading(1))
        self.act_h2 = action("Alcím", "Alcím", lambda: self._set_heading(2))
        self.act_p = action("Szöveg", "Normál bekezdés", lambda: self._set_heading(0))
        self.bar.addSeparator()
        self.act_ul = action("• Lista", "Felsorolás", lambda: self._toggle_list(QTextListFormat.Style.ListDisc))
        self.act_ol = action("1. Lista", "Számozott lista", lambda: self._toggle_list(QTextListFormat.Style.ListDecimal))
        self.bar.addSeparator()
        self.act_link = action("Link", "Hivatkozás a kijelölt szövegre", self._make_link)
        self.act_clear = action("Törlés ✕", "Formázás törlése a kijelölésen", self._clear_format)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(4)
        lay.addWidget(self.bar)
        lay.addWidget(self.edit, 1)

        self.edit.cursorPositionChanged.connect(self._sync_toolbar)

    # -- tartalom ------------------------------------------------------ #

    def set_html(self, text: str):
        self.edit.setHtml(text)
        self.edit.document().setModified(False)
        self.edit.moveCursor(QTextCursor.MoveOperation.Start)

    def to_html(self) -> str:
        return document_to_html(self.edit.document())

    def is_modified(self) -> bool:
        return self.edit.document().isModified()

    # -- karakterformázás ---------------------------------------------- #

    def _merge(self, fmt: QTextCharFormat):
        cur = self.edit.textCursor()
        if not cur.hasSelection():
            cur.select(QTextCursor.SelectionType.WordUnderCursor)
        cur.mergeCharFormat(fmt)
        self.edit.mergeCurrentCharFormat(fmt)

    def _toggle_bold(self):
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Bold if self.act_bold.isChecked() else QFont.Weight.Normal)
        self._merge(fmt)

    def _toggle_italic(self):
        fmt = QTextCharFormat()
        fmt.setFontItalic(self.act_italic.isChecked())
        self._merge(fmt)

    def _toggle_underline(self):
        fmt = QTextCharFormat()
        fmt.setFontUnderline(self.act_underline.isChecked())
        self._merge(fmt)

    def _toggle_code(self):
        fmt = QTextCharFormat()
        if self.act_code.isChecked():
            fmt.setFontFamilies(["monospace"])
            fmt.setFontFixedPitch(True)
        else:
            fmt.setFontFamilies([self.edit.document().defaultFont().family()])
            fmt.setFontFixedPitch(False)
        self._merge(fmt)

    def _clear_format(self):
        cur = self.edit.textCursor()
        if not cur.hasSelection():
            cur.select(QTextCursor.SelectionType.WordUnderCursor)
        base = self.edit.document().defaultFont()
        fmt = QTextCharFormat()
        fmt.setFontWeight(QFont.Weight.Normal)
        fmt.setFontItalic(False)
        fmt.setFontUnderline(False)
        fmt.setFontFixedPitch(False)
        fmt.setFontFamilies([base.family()])
        fmt.setAnchor(False)
        fmt.setAnchorHref("")
        fmt.setForeground(self.edit.palette().text())
        cur.mergeCharFormat(fmt)
        self._sync_toolbar()

    def _make_link(self):
        cur = self.edit.textCursor()
        if not cur.hasSelection():
            QMessageBox.information(self, "Link", "Előbb jelöld ki a szöveget, amiből link legyen.")
            return
        url, ok = QInputDialog.getText(self, "Link", "Cím (pl. https://…):")
        if not ok or not url.strip():
            return
        fmt = QTextCharFormat()
        fmt.setAnchor(True)
        fmt.setAnchorHref(url.strip())
        fmt.setFontUnderline(True)
        fmt.setForeground(QColor("#2563eb"))
        cur.mergeCharFormat(fmt)

    # -- blokkformázás ------------------------------------------------- #

    def _selected_blocks(self):
        cur = self.edit.textCursor()
        doc = self.edit.document()
        first = doc.findBlock(cur.selectionStart())
        last = doc.findBlock(cur.selectionEnd())
        block = first
        while block.isValid():
            yield block
            if block == last:
                break
            block = block.next()

    def _set_heading(self, level: int):
        base = self.edit.document().defaultFont().pointSizeF()
        base = base if base > 0 else 10.0
        cur = self.edit.textCursor()
        cur.beginEditBlock()
        for block in self._selected_blocks():
            bc = QTextCursor(block)
            bf = QTextBlockFormat(block.blockFormat())
            bf.setHeadingLevel(level)
            bc.setBlockFormat(bf)
            sel = QTextCursor(block)
            sel.movePosition(QTextCursor.MoveOperation.EndOfBlock, QTextCursor.MoveMode.KeepAnchor)
            fmt = QTextCharFormat()
            fmt.setFontPointSize(base * HEADING_SCALE.get(level, 1.0))
            fmt.setFontWeight(QFont.Weight.Bold if level else QFont.Weight.Normal)
            sel.mergeCharFormat(fmt)
        cur.endEditBlock()
        self._sync_toolbar()

    def _toggle_list(self, style):
        cur = self.edit.textCursor()
        current = cur.currentList()
        cur.beginEditBlock()
        if current is not None and current.format().style() == style:
            for block in list(self._selected_blocks()):
                lst = block.textList()
                if lst is not None:
                    lst.remove(block)
                    bc = QTextCursor(block)
                    bf = bc.blockFormat()
                    bf.setIndent(0)
                    bc.setBlockFormat(bf)
        else:
            cur.createList(style)
        cur.endEditBlock()

    def _sync_toolbar(self):
        cf = self.edit.currentCharFormat()
        self.act_bold.setChecked(cf.fontWeight() >= QFont.Weight.DemiBold)
        self.act_italic.setChecked(cf.fontItalic())
        self.act_underline.setChecked(cf.fontUnderline() and not cf.isAnchor())
        self.act_code.setChecked(_is_code(cf))


# --------------------------------------------------------------------- #
# Az ablak
# --------------------------------------------------------------------- #

class TipsDialog(QDialog):
    def __init__(self, parent=None, tips_dir: Path = USER_TIPS_DIR):
        super().__init__(parent)
        self.tips_dir = tips_dir
        self._editing_path: Path | None = None
        self._new_tip = False
        self.setWindowTitle(f"Tippek – {APP_NAME}")
        self.resize(940, 540)

        ensure_user_tips(self.tips_dir)

        try:
            css = (BUNDLED_TIPS_DIR / "stilus.css").read_text(encoding="utf-8")
        except OSError:
            css = ""
        # A <code> háttere a téma (világos / sötét) színeiből jön, nem fix szín.
        pal = self.palette()
        code_bg = QColor(pal.base().color())
        text = pal.text().color()
        for c in ("red", "green", "blue"):
            setattr(code_bg, f"set{c.capitalize()}", int(getattr(code_bg, c)() * 0.88 + getattr(text, c)() * 0.12))
        css = css.replace("#e4e7eb", code_bg.name())

        self.list = QListWidget(self)
        self.list.setMinimumWidth(270)
        self.list.setWordWrap(True)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.TextElideMode.ElideNone)

        self.view = QTextBrowser(self)
        self.view.setOpenExternalLinks(True)
        self.view.setFrameShape(QFrame.Shape.NoFrame)
        self.view.document().setDefaultStyleSheet(css)

        self.editor = TipEditor(css, self)

        self.stack = QStackedWidget(self)
        self.stack.addWidget(self.view)
        self.stack.addWidget(self.editor)

        split = QSplitter(self)
        split.addWidget(self.list)
        split.addWidget(self.stack)
        split.setStretchFactor(0, 1)
        split.setStretchFactor(1, 3)

        self.btn_edit = QPushButton("Szerkesztés")
        self.btn_new = QPushButton("Új tipp")
        self.btn_delete = QPushButton("Törlés")
        self.btn_restore = QPushButton("Mellékeltek visszaállítása")
        self.btn_restore.setToolTip("A hiányzó, programmal mellékelt tippeket visszamásolja (a meglévőket nem írja felül).")
        self.btn_save = QPushButton("Mentés")
        self.btn_cancel = QPushButton("Mégse")
        self.btn_close = QPushButton("Bezárás")
        self.btn_edit.clicked.connect(self._start_edit)
        self.btn_new.clicked.connect(self._start_new)
        self.btn_delete.clicked.connect(self._delete)
        self.btn_restore.clicked.connect(self._restore)
        self.btn_save.clicked.connect(self._save)
        self.btn_cancel.clicked.connect(self._cancel_edit)
        self.btn_close.clicked.connect(self.close)

        buttons = QHBoxLayout()
        for b in (self.btn_edit, self.btn_new, self.btn_delete, self.btn_restore):
            buttons.addWidget(b)
        buttons.addStretch(1)
        for b in (self.btn_save, self.btn_cancel, self.btn_close):
            buttons.addWidget(b)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(18, 14, 18, 16)
        lay.setSpacing(14)
        lay.addWidget(split)
        lay.addLayout(buttons)

        self.list.currentItemChanged.connect(self._show_current)
        self._reload_list()
        self._set_editing(False)

    # -- lista --------------------------------------------------------- #

    def _reload_list(self, select: Path | None = None):
        self.list.blockSignals(True)
        self.list.clear()
        self._tips = load_tips(self.tips_dir)
        row = 0
        for i, (title, text, path) in enumerate(self._tips):
            item = QListWidgetItem(title)
            item.setData(Qt.ItemDataRole.UserRole, str(path))
            self.list.addItem(item)
            if select is not None and path == select:
                row = i
        self.list.blockSignals(False)
        if self._tips:
            self.list.setCurrentRow(row)
            self._show_current(self.list.currentItem())
        else:
            self.view.setPlainText(
                f"Még nincs tipp. Az „Új tipp” gombbal vehetsz fel egyet ({self.tips_dir})."
            )
        self._update_buttons()

    def _current_path(self) -> Path | None:
        item = self.list.currentItem()
        return Path(item.data(Qt.ItemDataRole.UserRole)) if item else None

    def _show_current(self, item, _prev=None):
        if item is None:
            return
        path = Path(item.data(Qt.ItemDataRole.UserRole))
        for _title, text, p in self._tips:
            if p == path:
                self.view.setHtml(text)
                break
        self._update_buttons()

    # -- szerkesztés --------------------------------------------------- #

    def _set_editing(self, editing: bool):
        self.stack.setCurrentWidget(self.editor if editing else self.view)
        self.list.setEnabled(not editing)
        self._update_buttons()

    def _update_buttons(self):
        editing = self.stack.currentWidget() is self.editor
        have = self._current_path() is not None
        self.btn_edit.setVisible(not editing)
        self.btn_new.setVisible(not editing)
        self.btn_delete.setVisible(not editing)
        self.btn_restore.setVisible(not editing)
        self.btn_close.setVisible(not editing)
        self.btn_save.setVisible(editing)
        self.btn_cancel.setVisible(editing)
        self.btn_edit.setEnabled(have)
        self.btn_delete.setEnabled(have)

    def _start_edit(self):
        path = self._current_path()
        if path is None:
            return
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as e:
            QMessageBox.warning(self, "Tippek", f"Nem olvasható: {e}")
            return
        self._editing_path = path
        self._new_tip = False
        self.editor.set_html(text)
        self._set_editing(True)

    def _start_new(self):
        self._editing_path = None
        self._new_tip = True
        self.editor.set_html("<h1>Új tipp</h1><p>Ide írd a tipp szövegét.</p>")
        self._set_editing(True)

    def _cancel_edit(self):
        if self.editor.is_modified():
            if QMessageBox.question(
                self, "Tippek", "Elveted a nem mentett változtatásokat?"
            ) != QMessageBox.StandardButton.Yes:
                return
        self._set_editing(False)

    def _save(self):
        text = self.editor.to_html()
        title = tip_title(text)
        if not title:
            QMessageBox.warning(
                self, "Tippek",
                "A tippnek címe kell: az első sor legyen „Cím” formátumú (eszköztár: Cím).",
            )
            return
        try:
            path = self._editing_path if self._editing_path and not self._new_tip else new_tip_path(title, self.tips_dir)
            write_tip(path, text)
        except OSError as e:
            QMessageBox.warning(self, "Tippek", f"A mentés nem sikerült: {e}")
            return
        self._set_editing(False)
        self._reload_list(select=path)

    def _delete(self):
        path = self._current_path()
        if path is None:
            return
        item = self.list.currentItem()
        if QMessageBox.question(
            self, "Tipp törlése", f"Biztosan törlöd a(z) „{item.text()}” tippet?"
        ) != QMessageBox.StandardButton.Yes:
            return
        try:
            path.unlink()
        except OSError as e:
            QMessageBox.warning(self, "Tippek", f"A törlés nem sikerült: {e}")
            return
        self._reload_list()

    def _restore(self):
        try:
            count = restore_missing_bundled(self.tips_dir)
        except OSError as e:
            QMessageBox.warning(self, "Tippek", f"Nem sikerült: {e}")
            return
        QMessageBox.information(
            self, "Tippek",
            f"{count} mellékelt tipp visszakerült." if count else "Nincs hiányzó mellékelt tipp.",
        )
        self._reload_list()

    def reject(self):
        if self.stack.currentWidget() is self.editor:
            self._cancel_edit()
            return
        super().reject()
