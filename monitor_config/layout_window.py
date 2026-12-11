# -*- coding: utf-8 -*-
"""
"Kijelzők elrendezése" ablak — a kijelzők egymáshoz képesti helyzetét
lehet itt egérrel, húzással megadni. A mentett elrendezést a Film / sorozat
mód használja (layouts.py), TV-nként külön.

Megnyitás: Beállítások → Elrendezés → "Kijelzők elrendezése…", vagy
önállóan: `monitor-config --layout`.

Működés:
  - a jelenleg csatlakoztatott laptop és TV látszik kicsinyítve, a
    valódi felbontásuk arányában;
  - húzás közben a szélek/közepek egymáshoz "tapadnak";
  - elengedéskor a húzott kijelző a legközelebbi élhez igazodik, hogy a
    kijelzők mindig összeérjenek, és ne fedjék egymást (KDE ezt várja).
"""

from __future__ import annotations

import sys
import traceback

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QGuiApplication, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .app import _logical_size, _pick_target_mode, classify_live_outputs
from .command_utils import run_cmd
from .kscreen_input import parse_kscreen_text
from .layouts import (
    default_positions,
    delete_layout,
    has_saved_layout,
    layout_key,
    saved_positions,
    save_layout,
)
from .log_utils import log
from .settings import get_active_location
from .version_info import DESKTOP_FILE_NAME
from .theme import init_theme


# Ennyi képernyőpixelen belül "tapad" egy él a másik kijelző éléhez.
SNAP_SCREEN_PX = 14


class DisplayItem:
    """Egy kijelző a vásznon (valódi pixel-koordinátákban)."""

    def __init__(self, name: str, role: str, w: int, h: int, x: int = 0, y: int = 0, res: tuple | None = None):
        self.name = name
        self.role = role  # "laptop" vagy "tv"
        self.w = w
        self.h = h
        self.res = res or (w, h)  # fizikai felbontás (felirathoz)
        self.x = x
        self.y = y

    def rect(self) -> QRectF:
        return QRectF(self.x, self.y, self.w, self.h)


def _overlaps(a: DisplayItem, ax: int, ay: int, b: DisplayItem) -> bool:
    return ax < b.x + b.w and ax + a.w > b.x and ay < b.y + b.h and ay + a.h > b.y


class LayoutCanvas(QWidget):
    """A kicsinyített kijelzők rajzolása és húzása."""

    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items: list[DisplayItem] = []
        self.setMinimumSize(560, 320)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMouseTracking(True)

        self._scale = 0.1
        self._offset = QPointF(0, 0)
        self._drag_item: DisplayItem | None = None
        self._drag_start_mouse = QPointF()
        self._drag_start_pos = (0, 0)

    # -- Nézet (valódi pixel <-> képernyő) ------------------------------ #

    def set_items(self, items: list[DisplayItem]):
        self.items = items
        self._fit_view()
        self.update()

    def _fit_view(self):
        """A teljes elrendezést (körülötte húzási hellyel) a vászonra illeszti."""
        if not self.items:
            return
        min_x = min(i.x for i in self.items)
        min_y = min(i.y for i in self.items)
        max_x = max(i.x + i.w for i in self.items)
        max_y = max(i.y + i.h for i in self.items)
        # Hely a húzáshoz: a legnagyobb kijelző fele minden oldalon.
        pad = max(max(i.w for i in self.items), max(i.h for i in self.items)) * 0.5
        world_w = (max_x - min_x) + 2 * pad
        world_h = (max_y - min_y) + 2 * pad
        self._scale = min(self.width() / world_w, self.height() / world_h)
        cx = (min_x + max_x) / 2
        cy = (min_y + max_y) / 2
        self._offset = QPointF(self.width() / 2 - cx * self._scale, self.height() / 2 - cy * self._scale)

    def _to_screen(self, r: QRectF) -> QRectF:
        return QRectF(
            r.x() * self._scale + self._offset.x(),
            r.y() * self._scale + self._offset.y(),
            r.width() * self._scale,
            r.height() * self._scale,
        )

    def resizeEvent(self, ev):
        self._fit_view()
        super().resizeEvent(ev)

    # -- Rajzolás -------------------------------------------------------- #

    def paintEvent(self, _ev):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pal = self.palette()
        win = pal.window().color()
        base = pal.base().color()
        text = pal.windowText().color()
        accent = pal.highlight().color()
        muted = QColor(
            round(text.red() * 0.58 + win.red() * 0.42),
            round(text.green() * 0.58 + win.green() * 0.42),
            round(text.blue() * 0.58 + win.blue() * 0.42),
        )
        tv_fill = QColor(
            round(base.red() * 0.84 + accent.red() * 0.16),
            round(base.green() * 0.84 + accent.green() * 0.16),
            round(base.blue() * 0.84 + accent.blue() * 0.16),
        )
        p.fillRect(self.rect(), win)

        # A TV-t rajzoljuk előbb, a laptop kerül felülre.
        for item in sorted(self.items, key=lambda i: i.role != "tv"):
            r = self._to_screen(item.rect()).adjusted(1, 1, -1, -1)
            dragging = item is self._drag_item
            if item.role == "tv":
                fill, border = tv_fill, accent
                title = "TV"
            else:
                fill, border = base, muted
                title = "Laptop"
            p.setPen(QPen(border, 3 if dragging else 1.5))
            p.setBrush(fill)
            p.drawRoundedRect(r, 6, 6)

            p.setPen(text)
            f = QFont("Noto Sans")
            f.setPointSizeF(11)
            f.setBold(True)
            p.setFont(f)
            p.drawText(r.adjusted(0, 0, 0, -r.height() * 0.15), Qt.AlignmentFlag.AlignCenter, title)
            f.setBold(False)
            f.setPointSizeF(9)
            p.setFont(f)
            p.setPen(muted)
            p.drawText(
                r.adjusted(0, r.height() * 0.30, 0, 0),
                Qt.AlignmentFlag.AlignCenter,
                f"{item.name} · {item.res[0]}×{item.res[1]}",
            )
        p.end()

    # -- Húzás ----------------------------------------------------------- #

    def _item_at(self, pos: QPointF) -> DisplayItem | None:
        # Felülről lefelé keresünk (a laptop van felül).
        for item in sorted(self.items, key=lambda i: i.role == "tv"):
            if self._to_screen(item.rect()).contains(pos):
                return item
        return None

    def mousePressEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton:
            return
        item = self._item_at(ev.position())
        if item is None:
            return
        self._drag_item = item
        self._drag_start_mouse = ev.position()
        self._drag_start_pos = (item.x, item.y)
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()

    def mouseMoveEvent(self, ev):
        if self._drag_item is None:
            hover = self._item_at(ev.position())
            self.setCursor(Qt.CursorShape.OpenHandCursor if hover else Qt.CursorShape.ArrowCursor)
            return
        item = self._drag_item
        delta = (ev.position() - self._drag_start_mouse) / self._scale
        x = self._drag_start_pos[0] + delta.x()
        y = self._drag_start_pos[1] + delta.y()
        item.x, item.y = self._snap(item, x, y)
        self.update()

    def mouseReleaseEvent(self, ev):
        if ev.button() != Qt.MouseButton.LeftButton or self._drag_item is None:
            return
        item = self._drag_item
        item.x, item.y = self._attach(item)
        self._drag_item = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self._fit_view()
        self.update()
        self.changed.emit()

    # -- Igazítás -------------------------------------------------------- #

    def _snap(self, item: DisplayItem, x: float, y: float) -> tuple[int, int]:
        """Húzás közbeni tapadás a többi kijelző széleihez és közepéhez."""
        threshold = SNAP_SCREEN_PX / self._scale
        best_x, best_dx = x, threshold
        best_y, best_dy = y, threshold
        for other in self.items:
            if other is item:
                continue
            cand_x = (
                other.x - item.w,                       # balra mellé
                other.x + other.w,                      # jobbra mellé
                other.x,                                # bal szélek egyben
                other.x + other.w - item.w,             # jobb szélek egyben
                other.x + (other.w - item.w) / 2,       # középre
            )
            cand_y = (
                other.y - item.h,                       # fölé
                other.y + other.h,                      # alá
                other.y,                                # felső szélek egyben
                other.y + other.h - item.h,             # alsó szélek egyben
                other.y + (other.h - item.h) / 2,       # középre
            )
            for c in cand_x:
                if abs(c - x) < best_dx:
                    best_x, best_dx = c, abs(c - x)
            for c in cand_y:
                if abs(c - y) < best_dy:
                    best_y, best_dy = c, abs(c - y)
        return round(best_x), round(best_y)

    def _attach(self, item: DisplayItem) -> tuple[int, int]:
        """
        Elengedéskor: a kijelzőt a legközelebbi olyan helyre teszi, ahol
        egy másik kijelző éléhez ér, és egyikkel sem fedik egymást.
        """
        others = [o for o in self.items if o is not item]
        if not others:
            return item.x, item.y

        threshold = SNAP_SCREEN_PX / self._scale
        candidates = []
        for o in others:
            # Legalább ennyi közös élhossz kell (sarokkal érintkezés nem elég).
            min_ov_x = max(1, min(item.w, o.w) // 10)
            min_ov_y = max(1, min(item.h, o.h) // 10)
            cx = min(max(item.x, o.x - item.w + min_ov_x), o.x + o.w - min_ov_x)
            cy = min(max(item.y, o.y - item.h + min_ov_y), o.y + o.h - min_ov_y)
            # Az él mentén is igazítunk középre/szélekhez, ha közel van.
            for c in (o.x + (o.w - item.w) // 2, o.x, o.x + o.w - item.w):
                if abs(cx - c) < threshold:
                    cx = c
                    break
            for c in (o.y + (o.h - item.h) // 2, o.y, o.y + o.h - item.h):
                if abs(cy - c) < threshold:
                    cy = c
                    break
            candidates += [
                (cx, o.y - item.h),   # fölötte
                (cx, o.y + o.h),      # alatta
                (o.x - item.w, cy),   # balra
                (o.x + o.w, cy),      # jobbra
            ]

        valid = [
            (x, y) for x, y in candidates
            if not any(_overlaps(item, x, y, o) for o in others)
        ]
        if not valid:
            return self._drag_start_pos
        x, y = min(valid, key=lambda c: (c[0] - item.x) ** 2 + (c[1] - item.y) ** 2)
        return int(x), int(y)


class LayoutWindow(QMainWindow):
    def __init__(self, log_file=None, parent=None):
        super().__init__(parent)
        self.log_file = log_file
        self.key: str | None = None
        self.label = ""
        self.laptop = None
        self.tv = None
        self.sizes: dict[str, tuple[int, int]] = {}

        self.setWindowTitle("Kijelzők elrendezése")
        self.setMinimumSize(720, 520)

        central = QWidget()
        self.setCentralWidget(central)
        root = QVBoxLayout(central)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(10)

        title = QLabel("Kijelzők elrendezése")
        title.setObjectName("windowTitle")
        root.addWidget(title)

        hint = QLabel(
            "Húzd egérrel a kijelzőket a kívánt helyre. Elengedéskor a kijelző "
            "a legközelebbi élhez igazodik, így mindig összeérnek. Az elrendezést "
            "a Film / sorozat mód használja, és ehhez a TV-hez mentődik."
        )
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        root.addWidget(hint)

        self.canvas = LayoutCanvas()
        self.canvas.changed.connect(self._on_changed)
        root.addWidget(self.canvas, 1)

        self.message = QLabel("")
        self.message.setWordWrap(True)
        self.message.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.message.hide()
        root.addWidget(self.message, 1)

        self.status = QLabel("")
        self.status.setObjectName("hint")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

        buttons = QHBoxLayout()
        self.b_default = QPushButton("Alapértelmezett")
        self.b_default.setToolTip("TV felül, laptop alatta középen (még nem ment).")
        self.b_delete = QPushButton("Mentett törlése")
        self.b_delete.setToolTip("Törli ehhez a TV-hez a mentett elrendezést.")
        self.b_reload = QPushButton("Frissítés")
        self.b_reload.setToolTip("A csatlakoztatott kijelzők újbóli beolvasása.")
        self.b_close = QPushButton("Bezárás")
        self.b_save = QPushButton("Mentés")
        self.b_save_apply = QPushButton("Mentés és alkalmazás")
        self.b_save_apply.setToolTip("Ment, majd azonnal átvált Film / sorozat módba ezzel az elrendezéssel.")

        for b in (self.b_default, self.b_delete, self.b_reload):
            buttons.addWidget(b)
        buttons.addStretch(1)
        for b in (self.b_close, self.b_save, self.b_save_apply):
            buttons.addWidget(b)
        root.addLayout(buttons)

        self.b_default.clicked.connect(self._reset_default)
        self.b_delete.clicked.connect(self._delete_saved)
        self.b_reload.clicked.connect(self.reload)
        self.b_close.clicked.connect(self.close)
        self.b_save.clicked.connect(self._save)
        self.b_save_apply.clicked.connect(self._save_and_apply)

        self.reload()

    # ----------------------------------------------------------------- #

    def _show_message(self, text: str):
        self.canvas.hide()
        self.message.setText(text)
        self.message.show()
        self.status.setText("")
        for b in (self.b_default, self.b_delete, self.b_save, self.b_save_apply):
            b.setEnabled(False)

    def reload(self):
        try:
            rc, live_text, err = run_cmd("kscreen-doctor -o", self.log_file)
            if rc != 0:
                self._show_message(f"A kijelzők lekérdezése nem sikerült:\n{err.strip()}")
                return
            classification = classify_live_outputs(parse_kscreen_text(live_text))
            if classification is None:
                self._show_message("A laptop kijelzője nem azonosítható egyértelműen.")
                return
            laptop, tv, _soundbar, _connected = classification
            if tv is None:
                self._show_message(
                    "Csak a laptop kijelzője csatlakozik.\n\n"
                    "Dugd be a TV-t, majd nyomd meg a „Frissítés” gombot."
                )
                return
        except Exception as e:
            log(self.log_file, "[LAYOUT] EXC:", repr(e))
            log(self.log_file, traceback.format_exc())
            self._show_message(f"Hiba a kijelzők beolvasásakor:\n{e}")
            return

        self.laptop, self.tv = laptop, tv
        self.key = layout_key(tv)
        self.label = f"Profil: {get_active_location()}"
        _, lw, lh = _pick_target_mode(laptop)
        _, tw, th = _pick_target_mode(tv)
        self.res = {laptop.name: (lw, lh), tv.name: (tw, th)}
        lw, lh = _logical_size(laptop, lw, lh)
        tw, th = _logical_size(tv, tw, th)
        self.sizes = {laptop.name: (lw, lh), tv.name: (tw, th)}

        self.message.hide()
        self.canvas.show()
        for b in (self.b_default, self.b_save, self.b_save_apply):
            b.setEnabled(True)

        saved = saved_positions(laptop, tv, self.sizes)
        if saved is not None:
            self._set_positions(saved)
            self._set_status(f"Az aktív profilhoz („{get_active_location()}”) van mentett elrendezés — ez látszik.")
        else:
            self._set_default_items()
            self._set_status(
                f"A(z) „{get_active_location()}” profilnak még nincs mentett elrendezése — "
                "az alapértelmezett látszik (TV felül, laptop alatta középen)."
            )
        self.b_delete.setEnabled(has_saved_layout(tv))

    def _set_positions(self, positions: dict):
        items = []
        for output, role in ((self.tv, "tv"), (self.laptop, "laptop")):
            w, h = self.sizes[output.name]
            x, y = positions[output.name]
            items.append(DisplayItem(output.name, role, w, h, x, y, self.res[output.name]))
        self.canvas.set_items(items)

    def _set_default_items(self):
        d = default_positions(self.sizes[self.laptop.name], self.sizes[self.tv.name])
        self._set_positions({self.tv.name: d["tv"], self.laptop.name: d["laptop"]})

    def _set_status(self, text: str):
        self.status.setText(f"{text}\nAzonosító: {self.key}")

    # ----------------------------------------------------------------- #

    def _on_changed(self):
        self._set_status("Nem mentett változás.")

    def _reset_default(self):
        self._set_default_items()
        self._set_status("Alapértelmezett elrendezés (még nincs mentve).")

    def _delete_saved(self):
        if self.key and delete_layout(self.key):
            log(self.log_file, f"[LAYOUT] mentett elrendezés törölve: {self.key}")
            self.reload()

    def _current_outputs(self) -> dict:
        return {
            i.name: {"x": i.x, "y": i.y, "w": i.w, "h": i.h}
            for i in self.canvas.items
        }

    def _save(self) -> bool:
        if not self.key:
            return False
        try:
            outputs = self._current_outputs()
            save_layout(self.key, outputs, self.label)
            log(self.log_file, f"[LAYOUT] mentve: {self.key} -> {outputs}")
        except OSError as e:
            log(self.log_file, f"[LAYOUT] mentés sikertelen: {e!r}")
            self._set_status(f"Mentés sikertelen: {e}")
            return False
        self._set_status("Elrendezés mentve. A Film / sorozat mód ezentúl ezt használja.")
        self.b_delete.setEnabled(True)
        return True

    def _save_and_apply(self):
        if not self._save():
            return
        from .cli import apply_profile_headless
        from .profiles import PROFILE_ALL

        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            rc = apply_profile_headless(PROFILE_ALL)
        finally:
            QApplication.restoreOverrideCursor()
        if rc == 0:
            self._set_status("Elrendezés mentve és alkalmazva (Film / sorozat mód).")
        else:
            self._set_status("Elrendezés mentve, de az alkalmazás nem sikerült — részletek a naplóban.")




def main():
    """Önálló indítás (`monitor-config --layout`)."""
    from .log_utils import log_open

    app = QApplication(sys.argv)
    QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)  # Wayland: címsor-ikon
    init_theme(app)
    logf = log_open()
    w = LayoutWindow(logf)
    w.show()
    rc = app.exec()
    logf.close()
    sys.exit(rc)
