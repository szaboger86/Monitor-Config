# -*- coding: utf-8 -*-
"""
Hibaelhárítás ablak — külön, a főablak "Hibaelhárítás" gombjával nyitható.

Felül egy sor diagnosztikai/javító gomb, alatta egy nagy, beágyazott
log/CLI-kimenet terület — a gombokra kattintva a parancsok kimenete
ide íródik ki, nem egy külön Konsole ablakba.
"""

from __future__ import annotations

import shutil
import subprocess
import time
from pathlib import Path

from PySide6.QtCore import Qt, QProcess
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from .audio_busy import close_holder, find_hdmi_holders
from .command_utils import run_cmd, strip_ansi
from .config import STATE_DIR
from .continuous_monitor import (
    is_monitor_running,
    start_continuous_monitor,
    stop_continuous_monitor,
)
from .log_utils import log

# ThinkPad-specifikus: az mpv futó lejátszásának hangkimenetét váltja
# (TV SPDIF-en át / Soundbar USB-C-n közvetlenül) az mpv IPC socketjén.
AUDIO_ROUTING_SCRIPT = Path(__file__).resolve().parent.parent / "audio-routing.sh"

AUDIO_ROUTE_LABELS = {
    "tv": "Hang → TV",
    "bar": "Hang → Soundbar",
}

def _escape_html(text: str) -> str:
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


class TroubleshootWindow(QWidget):
    def __init__(self, log_file, parent=None):
        super().__init__(parent)
        self.log_file = log_file

        self.setWindowTitle("Hibaelhárítás")
        self.setMinimumSize(680, 460)
        # Önálló ablakként nyíljon meg, ne a főablakba ágyazva.
        self.setWindowFlag(Qt.WindowType.Window, True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(12)

        # -- Akció gombok sora --------------------------------------------- #
        actions_row = QHBoxLayout()
        actions_row.setSpacing(10)

        self.b_diagnostics = QPushButton("Diagnosztika")
        self.b_diagnostics.setObjectName("secondaryButton")
        self.b_diagnostics.clicked.connect(self.run_diagnostics)

        self.b_autofix = QPushButton("Automatikus javítás")
        self.b_autofix.setObjectName("secondaryButton")
        self.b_autofix.setToolTip(
            "PipeWire/WirePlumber újraindítása és az audio-profil ellenőrzése."
        )
        self.b_autofix.clicked.connect(self.run_autofix)

        self.b_clear = QPushButton("Kimenet törlése")
        self.b_clear.setObjectName("tertiaryButton")
        self.b_clear.clicked.connect(lambda: self.output.clear())

        actions_row.addWidget(self.b_diagnostics)
        actions_row.addWidget(self.b_autofix)
        actions_row.addStretch(1)
        actions_row.addWidget(self.b_clear)
        root.addLayout(actions_row)

        # -- Audio-route gombok sora (ThinkPad) ------------------------------ #
        audio_row = QHBoxLayout()
        audio_row.setSpacing(10)

        self.b_audio_tv = QPushButton(AUDIO_ROUTE_LABELS["tv"])
        self.b_audio_tv.setObjectName("secondaryButton")
        self.b_audio_tv.setToolTip(
            "Az mpv hangkimenetét TV-re irányítja (SPDIF passthrough). "
            "Csak aktív mpv-lejátszás alatt van hatása."
        )
        self.b_audio_tv.clicked.connect(lambda: self.run_audio_route("tv"))

        self.b_audio_bar = QPushButton(AUDIO_ROUTE_LABELS["bar"])
        self.b_audio_bar.setObjectName("secondaryButton")
        self.b_audio_bar.setToolTip(
            "Az mpv hangkimenetét Soundbarra irányítja (direct). "
            "Csak aktív mpv-lejátszás alatt van hatása."
        )
        self.b_audio_bar.clicked.connect(lambda: self.run_audio_route("bar"))

        audio_row.addWidget(self.b_audio_tv)
        audio_row.addWidget(self.b_audio_bar)
        audio_row.addStretch(1)
        root.addLayout(audio_row)

        # -- Hangkimenet-foglaltság (mpv "Device or resource busy" ellen) --- #
        busy_row = QHBoxLayout()
        busy_row.setSpacing(10)

        self.b_busy_check = QPushButton("Ki foglalja a hangkimenetet?")
        self.b_busy_check.setObjectName("secondaryButton")
        self.b_busy_check.setToolTip(
            "Megkeresi, mely programok használják a HDMI hangkimeneteket "
            "(pl. EasyEffects, FluidSynth). Ha ilyen van, az mpv nem tudja "
            "közvetlenül megnyitni az eszközt, és hang nélkül marad."
        )
        self.b_busy_check.clicked.connect(
            lambda: self.refresh_audio_holders(announce=True)
        )
        busy_row.addWidget(self.b_busy_check)
        busy_row.addStretch(1)
        root.addLayout(busy_row)

        # A foglaló programok panelje: csak akkor látszik, ha van foglaló.
        self.busy_panel = QFrame()
        self.busy_panel.setObjectName("busyPanel")
        self.busy_layout = QVBoxLayout(self.busy_panel)
        self.busy_layout.setContentsMargins(12, 10, 12, 10)
        self.busy_layout.setSpacing(8)
        self.busy_panel.setVisible(False)
        root.addWidget(self.busy_panel)

        # -- Napló sor -------------------------------------------------------- #
        log_row = QHBoxLayout()
        log_row.setSpacing(10)

        self.b_monitor = QPushButton()
        self.b_monitor.setObjectName("secondaryButton")
        self.b_monitor.setCheckable(True)
        self.b_monitor.setToolTip(
            "Néhány másodpercenként rögzíti a kijelző- és GPU-állapotot egy "
            "tartós naplóba — a GUI-tól függetlenül, akár fagyás közben is "
            "tovább fut, egészen a gép leállásáig."
        )
        self.b_monitor.clicked.connect(self.toggle_continuous_monitor)

        self.b_open_log = QPushButton("Napló megnyitása")
        self.b_open_log.setObjectName("secondaryButton")
        self.b_open_log.setToolTip(f"Naplók mappája: {STATE_DIR}")
        self.b_open_log.clicked.connect(self.open_log_folder)

        log_row.addWidget(self.b_monitor)
        log_row.addWidget(self.b_open_log)
        log_row.addStretch(1)
        root.addLayout(log_row)

        self._refresh_monitor_button()

        # -- Beágyazott kimeneti terület ------------------------------------ #
        self.output = QTextEdit()
        self.output.setObjectName("logOutput")
        self.output.setReadOnly(True)
        mono = QFont("Monospace")
        mono.setStyleHint(QFont.StyleHint.TypeWriter)
        mono.setPointSize(10)
        self.output.setFont(mono)
        self.output.setPlaceholderText(
            "A diagnosztikai parancsok kimenete itt jelenik meg…"
        )
        root.addWidget(self.output, 1)

        self.setStyleSheet(QSS)

    # ----------------------------------------------------------------- #
    # Segédek
    # ----------------------------------------------------------------- #

    def _append_html(self, html: str):
        self.output.append(html)
        scrollbar = self.output.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())

    def _append(self, text: str):
        """Sima, nem kiemelt szöveg (pl. szakasz-fejlécek) hozzáfűzése."""
        self._append_html(_escape_html(text).replace("\n", "<br>"))

    def _run_and_show(self, label: str, cmd: str):
        # A parancssor félkövéren, kék akcent-színnel — jól elkülönül a
        # felette/alatta lévő parancsok kimenetétől.
        self._append_html(
            f'<div style="margin-top:6px;">'
            f'<span style="color:#2563eb; font-weight:600;">$ {_escape_html(cmd)}</span>'
            f'</div>'
        )
        log(self.log_file, f"[TROUBLESHOOT] {label}: $ {cmd}")
        rc, out, err = run_cmd(cmd, self.log_file)
        if out.strip():
            self._append_html(
                f'<pre style="margin:2px 0; white-space:pre-wrap;">{_escape_html(out.rstrip())}</pre>'
            )
        if err.strip():
            self._append_html(
                f'<pre style="margin:2px 0; white-space:pre-wrap; color:#c0392b;">{_escape_html(err.rstrip())}</pre>'
            )
        exit_color = "#1f9d55" if rc == 0 else "#c0392b"
        self._append_html(
            f'<span style="color:{exit_color};">(kilépőkód: {rc})</span>'
        )
        return rc, out, err

    def _run_process_and_show(self, label: str, program: str, args: list[str]):
        """A _run_and_show pár QProcess-alapú változata (külön bináris/script
        futtatásához, shell-parsing nélkül)."""
        cmd_display = " ".join([program, *args])
        self._append_html(
            f'<div style="margin-top:6px;">'
            f'<span style="color:#2563eb; font-weight:600;">$ {_escape_html(cmd_display)}</span>'
            f'</div>'
        )
        log(self.log_file, f"[TROUBLESHOOT] {label}: $ {cmd_display}")

        proc = QProcess(self)
        proc.start(program, args)
        if not proc.waitForFinished(5000):
            proc.kill()
            proc.waitForFinished(1000)
            out, err, rc = "", "HIBA: időtúllépés (5 mp), a folyamat megszakítva.", -1
        else:
            out = strip_ansi(bytes(proc.readAllStandardOutput()).decode("utf-8", "replace"))
            err = strip_ansi(bytes(proc.readAllStandardError()).decode("utf-8", "replace"))
            rc = proc.exitCode()

        if out.strip():
            log(self.log_file, "STDOUT_RAW:", out.rstrip())
            self._append_html(
                f'<pre style="margin:2px 0; white-space:pre-wrap;">{_escape_html(out.rstrip())}</pre>'
            )
        if err.strip():
            log(self.log_file, "STDERR_RAW:", err.rstrip())
            self._append_html(
                f'<pre style="margin:2px 0; white-space:pre-wrap; color:#c0392b;">{_escape_html(err.rstrip())}</pre>'
            )
        log(self.log_file, f"RC={rc}")
        exit_color = "#1f9d55" if rc == 0 else "#c0392b"
        self._append_html(
            f'<span style="color:{exit_color};">(kilépőkód: {rc})</span>'
        )
        return rc, out, err

    # ----------------------------------------------------------------- #
    # Akciók
    # ----------------------------------------------------------------- #

    def _append_section(self, text: str):
        self._append_html(
            f'<div style="margin-top:10px; color:#6b7280; font-weight:600;">{_escape_html(text)}</div>'
        )

    def run_diagnostics(self):
        self._set_buttons_enabled(False)
        try:
            self._append_section("=== Diagnosztika indítva ===")
            self._run_and_show("kscreen", "kscreen-doctor -o")
            self._run_and_show("wpctl", "wpctl status")
            self._run_and_show("pactl-sinks", "pactl list short sinks")
            self._append_section("=== Diagnosztika kész ===")
        finally:
            self._set_buttons_enabled(True)

    def run_autofix(self):
        self._set_buttons_enabled(False)
        try:
            self._append_section("=== Automatikus javítás indítva ===")
            self._run_and_show("wireplumber-restart", "systemctl --user restart wireplumber")
            time.sleep(1)
            self._run_and_show("pipewire-restart", "systemctl --user restart pipewire pipewire-pulse")
            time.sleep(1)
            self._run_and_show("wpctl-status", "wpctl status")
            self._append_section("=== Automatikus javítás kész ===")
        finally:
            self._set_buttons_enabled(True)

    def run_audio_route(self, direction: str):
        label = AUDIO_ROUTE_LABELS.get(direction, direction)
        self._set_buttons_enabled(False)
        try:
            self._append_section(f"=== {label} ===")
            self._run_process_and_show(
                f"audio-route-{direction}", str(AUDIO_ROUTING_SCRIPT), [direction]
            )
        finally:
            self._set_buttons_enabled(True)
            self._reload_main_window()

    def showEvent(self, event):
        super().showEvent(event)
        # Az ablak megnyitásakor csendben ellenőrzünk: ha van foglaló
        # program, a panel magától megjelenik.
        self.refresh_audio_holders()

    def refresh_audio_holders(self, announce: bool = False):
        """Megkeresi, mely programok foglalják a HDMI-hangkimeneteket, és a
        panelben egy-egy "Bezárás" gombbal megjeleníti őket. Foglaló nélkül
        a panel rejtve marad (announce=True esetén a napló ezt ki is írja)."""
        while self.busy_layout.count():
            item = self.busy_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()

        holders = find_hdmi_holders(self.log_file)
        self.busy_panel.setVisible(bool(holders))

        if announce:
            self._append_section("=== Hangkimenet-foglaltság ===")
            if not holders:
                self._append("Jelenleg egyik program sem használja a HDMI hangkimeneteket.")
            for h in holders:
                pid = f" (pid {h['pid']})" if h["pid"] else ""
                how = " — közvetlenül (ALSA)" if h.get("direct") else ""
                self._append(f"{h['name']}{pid} → {', '.join(h['sinks'])}{how}")

        if not holders:
            return

        title = QLabel(
            "A HDMI hangkimenetet jelenleg ezek a programok használják. Ha "
            "közben egy másik program (pl. az mpv) is rá akar írni, hang nélkül "
            "maradhat (\"Device or resource busy\"):"
        )
        title.setWordWrap(True)
        self.busy_layout.addWidget(title)

        for holder in holders:
            row = QWidget()
            row.setObjectName("busyRow")
            row_layout = QHBoxLayout(row)
            row_layout.setContentsMargins(0, 0, 0, 0)
            row_layout.setSpacing(10)

            pid = f" (pid {holder['pid']})" if holder["pid"] else ""
            how = " — közvetlenül (ALSA)" if holder.get("direct") else ""
            label = QLabel(
                f"<b>{_escape_html(holder['name'])}</b>{pid} — "
                f"{_escape_html(', '.join(holder['sinks']))}{how}"
            )
            row_layout.addWidget(label, 1)

            if holder["protected"]:
                note = QLabel("használatban, nem zárható be innen")
                note.setObjectName("mutedLabel")
                row_layout.addWidget(note)
            else:
                button = QPushButton("Bezárás")
                button.setObjectName("dangerButton")
                button.setToolTip(
                    "A program szelíden kilép (SIGTERM). Ha háttérszolgáltatás, "
                    "csak a mostani bejelentkezésig marad leállítva."
                )
                button.clicked.connect(
                    lambda _checked=False, h=holder: self.close_audio_holder(h)
                )
                row_layout.addWidget(button)

            self.busy_layout.addWidget(row)

    def close_audio_holder(self, holder: dict):
        self._set_buttons_enabled(False)
        try:
            self._append_section(f"=== {holder['name']} bezárása ===")
            ok, message = close_holder(holder, self.log_file)
            color = "#1f9d55" if ok else "#c0392b"
            self._append_html(
                f'<span style="color:{color};">{_escape_html(message)}</span>'
            )
        finally:
            self._set_buttons_enabled(True)
            self.refresh_audio_holders()

    def _reload_main_window(self):
        """A főablak státuszsorát is frissítjük, mert az audio-route váltás
        után az ott megjelenő 'mpv lejátszás ...' sor elévül."""
        parent = self.parent()
        if hasattr(parent, "reload"):
            parent.reload()

    def _set_buttons_enabled(self, enabled: bool):
        self.b_diagnostics.setEnabled(enabled)
        self.b_autofix.setEnabled(enabled)
        self.b_audio_tv.setEnabled(enabled)
        self.b_audio_bar.setEnabled(enabled)
        self.b_busy_check.setEnabled(enabled)

    # ----------------------------------------------------------------- #
    # Folyamatos diagnosztika / napló
    # ----------------------------------------------------------------- #

    def _refresh_monitor_button(self):
        running = is_monitor_running()
        self.b_monitor.setChecked(running)
        self.b_monitor.setText(
            "Folyamatos diagnosztika: BE" if running else "Folyamatos diagnosztika: KI"
        )

    def toggle_continuous_monitor(self):
        # A gomb kattintás-checked állapota már a tényleges szándékot mutatja —
        # nem az is_monitor_running()-ból deriváljuk itt, mert a most indított
        # háttérfolyamat PID-fájlja még nem biztos, hogy megíródott (verseny-
        # helyzet lenne). Az induláskori állapotot _refresh_monitor_button()
        # már helyesen, a tényleges folyamatból olvassa ki.
        if self.b_monitor.isChecked():
            start_continuous_monitor(self.log_file)
            self.b_monitor.setText("Folyamatos diagnosztika: BE")
            self._append_section("Folyamatos diagnosztika elindítva (háttérben, a GUI-tól függetlenül).")
        else:
            stop_continuous_monitor(self.log_file)
            self.b_monitor.setText("Folyamatos diagnosztika: KI")
            self._append_section("Folyamatos diagnosztika leállítva.")

    def open_log_folder(self):
        xdg_open = shutil.which("xdg-open")
        if not xdg_open:
            self._append_section(f"A naplók mappája: {STATE_DIR} (xdg-open nem található).")
            return
        try:
            subprocess.Popen(
                [xdg_open, str(STATE_DIR)],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
        except Exception as e:
            log(self.log_file, f"[MONITOR] napló mappa megnyitása sikertelen: {e}")
            self._append_section(f"Nem sikerült megnyitni: {STATE_DIR}")


QSS = """
QWidget            { background: #eef0f2; color: #1b1e24;
                     font-family: "Noto Sans"; font-size: 12.5px; }

QPushButton#secondaryButton {
    background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 9px 12px;
}
QPushButton#secondaryButton:hover  { background: #f5f8fc; border-color: #b9c4d4; }
QPushButton#secondaryButton:pressed { background: #e8ecf0; }

QPushButton#tertiaryButton {
    background: transparent; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 9px 12px; color: #6b7280;
}
QPushButton#tertiaryButton:hover { background: #e4e7eb; color: #1b1e24; }

QFrame#busyPanel {
    background: #fff7e6; border: 1px solid #f0c36d; border-radius: 8px;
}
QFrame#busyPanel QLabel, QWidget#busyRow { background: transparent; }
QLabel#mutedLabel { color: #6b7280; }

QPushButton#dangerButton {
    background: #ffffff; border: 1px solid #e0a3a3; border-radius: 8px;
    padding: 7px 14px; color: #a32020;
}
QPushButton#dangerButton:hover   { background: #fdeeee; border-color: #c97b7b; }
QPushButton#dangerButton:pressed { background: #f7dcdc; }

QTextEdit#logOutput {
    background: #ffffff; border: 1px solid #d7dbe0; border-radius: 8px;
    padding: 8px;
}
"""
