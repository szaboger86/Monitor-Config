# -*- coding: utf-8 -*-
"""
Kijelző beállítások — főablak (PySide6).

A tényleges profilváltás-logika a `.app` modulban van (Qt-független) —
ez a fájl csak a megjelenítést és a felhasználói interakciót kezeli.

Layout (2026-09-11 véglegesített terv, ThinkPad ágról átemelve):
  1. Címsor: "Kijelző beállítások" (+ halvány telepített/előzetes/dev jelző, Beállítások, Információ, Névjegy)
  2. Státuszsor: jelenlegi KScreen állapot, mindig látható
  3. Két másodlagos gomb: Automatikus felismerés / Kijelzők újrafelvétele
  4. Három nagy profil-csempe egymás mellett
  5. Elválasztó vonal
  6. Két harmadlagos gomb 2 oszlopos rácsban: Asztal helyreállítása / Hibaelhárítás
"""

from __future__ import annotations

import json
import re
import socket
import subprocess
import sys
import traceback
from pathlib import Path

if __package__ in (None, ""):
    project_root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(project_root))
    __package__ = "monitor_config"

from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QGuiApplication, QIcon, QKeySequence, QShortcut, QPixmap
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from .app import (
    DRY_RUN,
    build_kscreen_command,
    classify_live_outputs,
    has_kscreen_doctor,
    live_detection_available,
    parse_kscreen_text,
    run_sequence,
)
from .about import AboutDialog
from .info_dialog import InfoDialog
from .audio_switch import switch_audio_for_profile
from .audio_guard import run_film_check, run_laptop_restore
from .autodetect import detect_current_kscreen_setup, detect_saved_kscreen_setup
from .command_utils import run_cmd
from .kscreen_input import clear_kscreen_input_file, has_usable_kscreen_input
from .log_utils import log, log_open
from .notifications import init_notifications, notify
from .plasma_utils import restart_plasmashell_detached
from .profiles import INACTIVE_PROFILES, KSCREEN_PROFILES, PROFILE_ALL, PROFILE_LAPTOP, PROFILE_LAPTOP_SOUNDBAR, is_profile_active
from .settings import RESTART_PLASMASHELL_AFTER_APPLY, get_active_location, get_setting
from .settings_window import SettingsWindow
from .setup_dialog import KScreenFirstRunDialog
from .theme import init_theme
from .tips_window import TipsDialog
from .troubleshoot_window import TroubleshootWindow
from .version_info import (
    DESKTOP_FILE_NAME,
    IS_PREVIEW,
    get_origin_label,
    get_window_title,
    is_installed_instance,
)

# A GUI-ban megjelenített nevek — ugyanaz a térkép, mint a cli.py-ban.
DISPLAY_NAMES = {
    PROFILE_LAPTOP: "Laptop mód",
    PROFILE_LAPTOP_SOUNDBAR: "Laptop mód + Zene",
    PROFILE_ALL: "Film / sorozat mód",
}

# Audio-route jelzés a státuszsorban (ThinkPad) — csak Film / sorozat módban
# jelenik meg, és csak akkor, ha épp fut mpv-lejátszás. Az mpv IPC socketjén
# (ugyanaz a /tmp/mpvsocket, amit az audio-routing.sh is használ) élőben
# lekérdezzük az aktuális "audio-device" property-t, és aszerint írjuk ki,
# hogy a hang jelenleg a TV-n vagy natívan a Soundbaron (USB-C) megy.
# A DEV-sorszám az AMD HDMI-hangvezérlőn csatlakoztatáskor osztódik ki (portcsere
# után elcsúszhat), ezért nem sorszám, hanem az `aplay -l` szerinti eszköznév
# (ELD monitor_name) alapján döntünk — ugyanúgy, mint az audio-routing.sh.
MPV_LABEL_TV = "\nmpv lejátszás a TV-n keresztül"
MPV_LABEL_SOUNDBAR = "\nmpv lejátszás natívan, USB-C-n a Soundbarra"
MPV_SOUNDBAR_NAME_KEYWORDS = ("citation", "harman", "soundbar")
MPV_HDMI_DEVICE_RE = re.compile(r"^alsa/hdmi:CARD=(?P<card>[^,]+),DEV=(?P<dev>\d+)$")

MPV_SOCKET_PATH = Path("/tmp/mpvsocket")


def _hdmi_device_name(card: str, dev: int) -> str | None:
    """Az `aplay -l` szerinti [név] a kártya dev-edik HDMI-eszközéhez."""
    try:
        out = subprocess.run(["aplay", "-l"], capture_output=True, text=True, timeout=2).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    names = [
        m.group(1)
        for line in out.splitlines()
        if line.startswith("card ") and f": {card} " in line and "HDMI" in line
        for m in [re.search(r"\[([^\]]*)\]$", line)]
        if m
    ]
    return names[dev] if dev < len(names) else None


def _mpv_audio_device_label(device: str) -> str:
    unknown = "\nmpv lejátszás (ismeretlen audio-route)"
    m = MPV_HDMI_DEVICE_RE.match(device)
    if not m:
        return unknown
    name = (_hdmi_device_name(m.group("card"), int(m.group("dev"))) or "").lower()
    if any(k in name for k in MPV_SOUNDBAR_NAME_KEYWORDS):
        return MPV_LABEL_SOUNDBAR
    if re.search(r"\btv\b", name):
        return MPV_LABEL_TV
    return unknown


def _mpv_audio_device() -> str | None:
    """Az mpv jelenlegi audio-device property-je az IPC socketen keresztül,
    vagy None, ha nincs aktív lejátszás / a lekérdezés sikertelen."""
    if not MPV_SOCKET_PATH.is_socket():
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
            s.settimeout(0.3)
            s.connect(str(MPV_SOCKET_PATH))
            s.sendall(b'{ "command": ["get_property", "audio-device"], "request_id": 1 }\n')
            buf = b""
            for _ in range(20):
                chunk = s.recv(4096)
                if not chunk:
                    break
                buf += chunk
                while b"\n" in buf:
                    line, buf = buf.split(b"\n", 1)
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except ValueError:
                        continue
                    if obj.get("request_id") == 1:
                        return obj.get("data") if obj.get("error") == "success" else None
    except OSError:
        return None
    return None


def _audio_route_suffix(profile_name: str) -> str:
    if profile_name != PROFILE_ALL:
        return ""
    device = _mpv_audio_device()
    if device is None:
        return ""
    return _mpv_audio_device_label(device)


# Megjegyzés / Felirat a kártyákon
PROFILE_SUBTITLES = {
    PROFILE_LAPTOP: "Beépített kijelző (+ Soundbar készenlétben)",
    PROFILE_LAPTOP_SOUNDBAR: "Beépített kijelző + Soundbar",
    PROFILE_ALL: "Beépített kijelző + TV + Soundbar",
}

# Melyik csempéhez melyik ikon tartozik (monitor_config/assets/icons/ alatt).
PROFILE_ICON_FILES = {
    PROFILE_LAPTOP: "laptop_mode.png",
    PROFILE_LAPTOP_SOUNDBAR: ["laptop_mode.png", "soundbar.png"],
    PROFILE_ALL: ["laptop_mode.png", "tv.png", "soundbar.png"],
}

ICONS_DIR = Path(__file__).resolve().parent / "assets" / "icons"


# --------------------------------------------------------------------------- #
# Profil-ikon (kép-fájlból betöltve)
# --------------------------------------------------------------------------- #

class ProfileGlyph(QWidget):
    """
    Profil-csempe ikon konténer.
    Képes kezelni egyetlen képet (str) és képek listáját (list[str]) is.
    """
    def __init__(self, icon_files, parent=None):
        super().__init__(parent)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)

        # Ha egyetlen sztringet kapott, listává alakítjuk
        if isinstance(icon_files, str):
            icon_files = [icon_files]
        elif not icon_files:
            icon_files = []

        for icon_filename in icon_files:
            icon_path = ICONS_DIR / icon_filename
            lbl = QLabel()
            lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

            if icon_path.exists():
                pixmap = QPixmap(str(icon_path))
                # Fix 45x45 skálázás élsimítással
                scaled_pixmap = pixmap.scaled(
                    QSize(45, 45),
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation
                )
                lbl.setPixmap(scaled_pixmap)
            else:
                print(f"[FIGYELMEZTETÉS] A kép nem található: {icon_path}")

            layout.addWidget(lbl)

# --------------------------------------------------------------------------- #
# Profil-csempe
# --------------------------------------------------------------------------- #

class ProfileTile(QFrame):
    """Egy nagy, kattintható profil-csempe (ikon + cím + alcím)."""

    def __init__(self, profile_name: str, parent=None):
        super().__init__(parent)
        self.profile_name = profile_name
        self._active = False

        self.setObjectName("tile")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self.setMinimumHeight(140)
        self.setMinimumWidth(200)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 18, 14, 14)
        lay.setSpacing(10)
        lay.setAlignment(Qt.AlignmentFlag.AlignHCenter)

        icon_filename = PROFILE_ICON_FILES.get(profile_name)
        self.icon_glyph = ProfileGlyph(icon_filename)

        glyph_row = QHBoxLayout()
        glyph_row.addStretch(1)
        glyph_row.addWidget(self.icon_glyph)
        glyph_row.addStretch(1)

        self.title_label = QLabel(DISPLAY_NAMES.get(profile_name, profile_name))
        self.title_label.setObjectName("tileTitle")
        self.title_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.sub_label = QLabel(PROFILE_SUBTITLES.get(profile_name, ""))
        self.sub_label.setObjectName("tileSub")
        self.sub_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_label.setWordWrap(True)

        lay.addLayout(glyph_row)
        lay.addWidget(self.title_label)
        lay.addWidget(self.sub_label)

        self.on_click = None  # a MainWindow állítja be

    def set_active(self, active: bool):
        self._active = active
        self.setProperty("active", active)
        self.style().unpolish(self)
        self.style().polish(self)

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.on_click is not None:
            self.on_click()
        super().mouseReleaseEvent(event)


# --------------------------------------------------------------------------- #
# Főablak
# --------------------------------------------------------------------------- #

class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.log_file = log_open()
        self.troubleshoot_window: TroubleshootWindow | None = None
        self.settings_window: SettingsWindow | None = None

        self.setWindowTitle(get_window_title(DRY_RUN))
        # Ugyanaz az ikon, mint a .desktop fájlban (preferences-desktop-display).
        self.setWindowIcon(
            QIcon.fromTheme("preferences-desktop-display", QIcon.fromTheme("video-display"))
        )
        self.setMinimumWidth(820)
        self.resize(880, 480)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 16)
        root.setSpacing(14)

        # -- Címsor (saját, mert a jelzőt is bele kell tenni) --------------- #
        titlebar = QHBoxLayout()
        titlebar.setSpacing(8)

        title_lbl = QLabel("Kijelző beállítások")
        title_lbl.setObjectName("windowTitle")

        if IS_PREVIEW:
            origin_short = "előzetes"
        else:
            origin_short = "telepített" if is_installed_instance() else "fejlesztői"
        self.origin_tag = QLabel(origin_short)
        self.origin_tag.setObjectName("originTag")
        self.origin_tag.setToolTip(f"Ez a példány: {get_origin_label()}.")

        # „i” = Információ (Stabil / Előzetes, frissítés), „?” = Névjegy.
        info_btn = QPushButton()
        info_btn.setFlat(True)
        info_btn.setToolTip("Információ")
        ico = QIcon.fromTheme("help-about")
        if not ico.isNull():
            info_btn.setIcon(ico)
        else:
            info_btn.setText("ℹ")
        info_btn.clicked.connect(self.show_info)

        self.location_tag = QLabel()
        self.location_tag.setObjectName("locationTag")
        self.location_tag.setToolTip("Aktív profil (Beállítások → Profilok)")
        self._refresh_location_tag()

        tips_btn = QPushButton()
        tips_btn.setFlat(True)
        tips_btn.setToolTip("Tippek")
        ico = QIcon.fromTheme("help-contents")
        if not ico.isNull():
            tips_btn.setIcon(ico)
        else:
            tips_btn.setText("?")
        tips_btn.clicked.connect(self.show_tips)

        help_btn = QPushButton()
        help_btn.setFlat(True)
        help_btn.setToolTip("Névjegy")
        ico = QIcon.fromTheme("question")
        if not ico.isNull():
            help_btn.setIcon(ico)
        else:
            help_btn.setText("?")
        help_btn.clicked.connect(self.show_about)

        settings_btn = QPushButton()
        settings_btn.setFlat(True)
        settings_btn.setToolTip("Beállítások")
        ico = QIcon.fromTheme("configure")
        if ico.isNull():
            ico = QIcon(str(ICONS_DIR / "settings.svg"))
        settings_btn.setIcon(ico)
        settings_btn.clicked.connect(self.open_settings)

        titlebar.addWidget(title_lbl, 1, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(self.location_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(self.origin_tag, 0, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(settings_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(info_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(tips_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        titlebar.addWidget(help_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        root.addLayout(titlebar)

        # -- Státuszsor (mindig látható) ------------------------------------ #
        self.status_bar = QFrame()
        self.status_bar.setObjectName("statusBar")
        sb_lay = QHBoxLayout(self.status_bar)
        sb_lay.setContentsMargins(14, 10, 14, 10)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        self.sb_msg = QLabel("Aktuális állapot: lekérdezés…")
        self.sb_msg.setObjectName("statusText")
        sb_lay.addWidget(self.status_dot)
        sb_lay.addWidget(self.sb_msg, 1)
        root.addWidget(self.status_bar)

        # -- Másodlagos gombok ------------------------------------------------ #
        secondary_row = QHBoxLayout()
        secondary_row.setSpacing(10)
        self.b_auto = QPushButton("Automatikus felismerés")
        self.b_auto.setObjectName("secondaryButton")
        self.b_relearn = QPushButton("Kijelzők újrafelvétele")
        self.b_relearn.setObjectName("secondaryButton")
        self.b_relearn.setToolTip("Mentett KScreen bemenet törlése és új kijelzőfelvétel indítása.")
        secondary_row.addWidget(self.b_auto)
        secondary_row.addWidget(self.b_relearn)
        root.addLayout(secondary_row)

        # -- Profil-csempék ---------------------------------------------------- #
        tiles_row = QHBoxLayout()
        tiles_row.setSpacing(12)
        self.tiles: dict[str, ProfileTile] = {}
        for profile_name in (PROFILE_LAPTOP, PROFILE_LAPTOP_SOUNDBAR, PROFILE_ALL):
            tile = ProfileTile(profile_name)
            tile.on_click = lambda p=profile_name: self.apply_profile(p)
            if not is_profile_active(profile_name):
                tile.setEnabled(False)
                tile.setToolTip(INACTIVE_PROFILES[profile_name])
                tile.setCursor(Qt.CursorShape.ArrowCursor)
            tiles_row.addWidget(tile)
            self.tiles[profile_name] = tile
        root.addLayout(tiles_row)

        # -- Elválasztó ---------------------------------------------------- #
        divider = QFrame()
        divider.setObjectName("divider")
        divider.setFrameShape(QFrame.Shape.HLine)
        root.addWidget(divider)

        # -- Harmadlagos gombok (2 oszlopos rács) --------------------------- #
        tertiary_row = QHBoxLayout()
        tertiary_row.setSpacing(10)
        self.b_restart_shell = QPushButton("Asztal helyreállítása")
        self.b_restart_shell.setObjectName("tertiaryButton")
        self.b_restart_shell.setToolTip(
            "Csak a plasmashell újraindítása, kijelző-profilváltás nélkül — akkor "
            "hasznos, ha az asztal (háttér/ikonok) elszállt, de a panel még megy."
        )
        self.b_troubleshoot = QPushButton("Hibaelhárítás")
        self.b_troubleshoot.setObjectName("tertiaryButton")
        tertiary_row.addWidget(self.b_restart_shell)
        tertiary_row.addWidget(self.b_troubleshoot)
        root.addLayout(tertiary_row)

        # -- Signálok -------------------------------------------------------- #
        self.b_auto.clicked.connect(self.auto_detect_and_apply)
        self.b_relearn.clicked.connect(self.relearn_displays)
        self.b_restart_shell.clicked.connect(self.restart_shell)
        self.b_troubleshoot.clicked.connect(self.open_troubleshoot)

        QShortcut(QKeySequence(QKeySequence.StandardKey.HelpContents), self, activated=self.show_about)


        self._refresh_auto_button_text()
        self.reload()

        # A profilalkalmazás minden támogatott munkamenetben KScreenen keresztül történik.
        if not has_kscreen_doctor(self.log_file):
            self.sb_msg.setText("HIBA: 'kscreen-doctor' nem érhető el (KDE/Plasma szükséges).")

    # ----------------------------------------------------------------- #
    # Segéd: aktív csempe kiemelése
    # ----------------------------------------------------------------- #

    def _highlight_active_tile(self, profile_name: str | None):
        for name, tile in self.tiles.items():
            tile.set_active(name == profile_name)

    # ----------------------------------------------------------------- #
    # Állapot
    # ----------------------------------------------------------------- #

    def reload(self):
        """
        Státuszsor frissítése a pillanatnyi KScreen- (és audio-route-)
        állapotból. Élőben kerül lekérdezésre, nem függ a mentett fájltól —
        indításkor, illetve külső hívásra is használható (pl. a Hibaelhárítás
        ablak audio-route gombjai után).
        """
        try:
            log(self.log_file, "[DETECT] aktuális profil forrása: élő KScreen állapot")

            rc, live_text, err = run_cmd("kscreen-doctor -o", self.log_file)
            if rc != 0:
                raise RuntimeError(err.strip() or "A kscreen-doctor -o lekérdezés sikertelen.")

            profile_name, detail = detect_current_kscreen_setup(live_text, self.log_file)
            display_name = DISPLAY_NAMES.get(profile_name, profile_name)

            self.sb_msg.setText(
                f"Aktuális állapot: {display_name} · {detail}{_audio_route_suffix(profile_name)}"
            )
            self._highlight_active_tile(profile_name)
            log(self.log_file, f"[STARTUP] current_profile={profile_name}")
            log(self.log_file, f"[STARTUP] current_detail={detail}")

        except Exception as e:
            log(self.log_file, f"[STARTUP] saved detect FAIL: {e}")
            self.sb_msg.setText("Aktuális állapot: ismeretlen")

    # ----------------------------------------------------------------- #
    # Profilváltás
    # ----------------------------------------------------------------- #

    def apply_profile(self, name: str):
        if not live_detection_available(self.log_file) and not has_usable_kscreen_input():
            log(
                self.log_file,
                "[KSCREEN-INPUT] profil alkalmazása tiltva: sem élőben, sem mentett "
                "fájlból nem azonosítható a laptop-kijelző",
            )
            self.sb_msg.setText("Aktuális állapot: a laptop-kijelző nem azonosítható.")
            notify(
                "Kijelző nem azonosítható",
                "Sem élőben, sem a mentett kscreen-input.txt-ből nem azonosítható "
                "egyértelműen a laptop-kijelző.",
                "normal",
                4000,
                self.log_file,
            )
            self._refresh_auto_button_text()
            return

        display_name = DISPLAY_NAMES.get(name, name)
        self.sb_msg.setText(f"A(z) „{display_name}” profil alkalmazása…")
        QApplication.processEvents()
        self._set_buttons_enabled(False)
        try:
            if not has_kscreen_doctor(self.log_file):
                notify("Kijelző hiba", "A 'kscreen-doctor' nem érhető el.", "critical", 8000, self.log_file)
                return

            log(self.log_file, f"[APPLY] profile={name}, DRY_RUN={DRY_RUN}, backend=kscreen-doctor")
            reset_command, command = build_kscreen_command(name, self.log_file)
            log(self.log_file, f"[APPLY] reset={reset_command}, generated={command}")

            cmds = []
            if reset_command:
                # Külső kimenetek "beragadt" (kép/hang nélküli) linkjének
                # kényszerített újra-linkelése: le, rövid várakozás, majd fel.
                cmds.extend([reset_command, "sleep 1.5"])
            cmds.append(command)

            ok, msg = run_sequence(cmds, self.log_file)

            if ok:
                switch_audio_for_profile(KSCREEN_PROFILES.get(name, {}), self.log_file)

                if get_setting(RESTART_PLASMASHELL_AFTER_APPLY):
                    log(self.log_file, "[PLASMA] újraindítás profilváltás után (asztal-konténer hiba elkerülése)")
                    restart_plasmashell_detached(self.log_file)
                else:
                    log(self.log_file, "[PLASMA] újraindítás profilváltás után kikapcsolva (Beállítások)")

                self.sb_msg.setText(f"Aktuális állapot: {display_name}{_audio_route_suffix(name)}")
                self._highlight_active_tile(name)
                notify("Kijelző beállítva", "Profil alkalmazva (KScreen).", "normal", 4000, self.log_file)
                self._after_profile_audio(name)
            else:
                notify("Kijelző hiba", msg if isinstance(msg, str) else str(msg), "critical", 8000, self.log_file)

        except Exception as e:
            log(self.log_file, "EXC:", repr(e))
            log(self.log_file, traceback.format_exc())
            notify("Kijelző kivétel", str(e), "critical", 8000, self.log_file)
        finally:
            self._refresh_auto_button_text()

    def _after_profile_audio(self, name: str):
        """Film módban a HDMI-foglalók ellenőrzése (kérdéssel), Laptop módban
        a Film módban bezárt programok (EasyEffects) visszaindítása."""
        if name == PROFILE_LAPTOP:
            run_laptop_restore(self.log_file)
        elif name == PROFILE_ALL:
            from .audio_guard_dialog import ask_film_holders

            self.sb_msg.setText(self.sb_msg.text() + " · HDMI hang ellenőrzése…")
            QApplication.processEvents()
            run_film_check(lambda holders: ask_film_holders(self, holders), self.log_file)
            self.sb_msg.setText(f"Aktuális állapot: {DISPLAY_NAMES.get(name, name)}{_audio_route_suffix(name)}")

    def auto_detect_and_apply(self):
        self._refresh_auto_button_text()
        self.sb_msg.setText("Kijelzők felismerése…")
        QApplication.processEvents()
        self._set_buttons_enabled(False)

        try:
            rc, live_text, err = run_cmd("kscreen-doctor -o", self.log_file)
            if rc != 0:
                raise RuntimeError(err.strip() or "A kscreen-doctor -o lekérdezés sikertelen.")

            if classify_live_outputs(parse_kscreen_text(live_text)) is not None:
                profile_name, detail = detect_current_kscreen_setup(live_text, self.log_file)
                log(self.log_file, "[AUTODETECT] forrás: élő KScreen állapot")
            elif has_usable_kscreen_input():
                profile_name, detail = detect_saved_kscreen_setup(self.log_file)
                log(self.log_file, "[AUTODETECT] forrás: mentett KScreen bemenet (élő azonosítás nem egyértelmű)")
            else:
                raise RuntimeError(
                    "A laptop-kijelző élőben nem azonosítható, és nincs használható mentett KScreen bemenet sem."
                )

            log(self.log_file, f"[AUTODETECT] selected_profile={profile_name}")
            log(self.log_file, f"[AUTODETECT] detail={detail}")

            notify("Autodetect", f"{detail}\n→ {DISPLAY_NAMES.get(profile_name, profile_name)}", "normal", 3500, self.log_file)

            self.apply_profile(profile_name)

        except Exception as e:
            log(self.log_file, "AUTODETECT EXC:", repr(e))
            log(self.log_file, traceback.format_exc())
            notify("Autodetect hiba", str(e), "critical", 8000, self.log_file)
            self.sb_msg.setText("Aktuális állapot: autodetect hiba történt.")
        finally:
            self._refresh_auto_button_text()

    def relearn_displays(self):
        try:
            path = clear_kscreen_input_file()
            log(self.log_file, f"[KSCREEN-INPUT] mentett KScreen bemeneti fájl előkészítve: {path}")

            self.sb_msg.setText(
                "Mentett KScreen bemenet előkészítve. Másold be a kscreen-doctor -o "
                "teljes kimenetét a fájlba."
            )
            self._refresh_auto_button_text()

            KScreenFirstRunDialog(self).exec()

            self._refresh_auto_button_text()

        except Exception as e:
            log(self.log_file, f"[KSCREEN-INPUT] újrafelvétel hiba: {e}")
            notify("Kijelzők újrafelvétele hiba", str(e), "critical", 6000, self.log_file)

    def restart_shell(self):
        """
        Önálló asztal-helyreállítás: csak a plasmashell újraindítása,
        kijelző-profilváltás nélkül.
        """
        self.sb_msg.setText("Aktuális állapot: asztal helyreállítása (plasmashell újraindítása)…")
        QApplication.processEvents()
        self.b_restart_shell.setEnabled(False)
        try:
            log(self.log_file, "[PLASMA] kézi asztal-helyreállítás kérve (GUI)")
            restart_plasmashell_detached(self.log_file)
            notify("Asztal helyreállítása", "A plasmashell újraindítása folyamatban.", "normal", 4000, self.log_file)
        finally:
            self.b_restart_shell.setEnabled(True)
            self.reload()

    def open_settings(self):
        if self.settings_window is None:
            self.settings_window = SettingsWindow(self.log_file, parent=self)
            self.settings_window.location_changed.connect(lambda _name: self._on_location_changed())
        self.settings_window.show()
        self.settings_window.raise_()
        self.settings_window.activateWindow()

    def _refresh_location_tag(self):
        self.location_tag.setText(f"📍 {get_active_location()}")

    def _on_location_changed(self):
        # A profil-függő beállítások (pl. Soundbar keresése) a gombok
        # állapotát is érinthetik, ezért azokat is frissítjük.
        self._refresh_location_tag()
        try:
            self.reload()
            self._refresh_auto_button_text()
        except Exception as e:
            log(self.log_file, f"[LOCATION] gombfrissítés sikertelen: {e!r}")

    def open_troubleshoot(self):
        if self.troubleshoot_window is None:
            self.troubleshoot_window = TroubleshootWindow(self.log_file, parent=self)
        self.troubleshoot_window.show()
        self.troubleshoot_window.raise_()
        self.troubleshoot_window.activateWindow()

    # ----------------------------------------------------------------- #
    # Egyéb
    # ----------------------------------------------------------------- #

    def _refresh_auto_button_text(self):
        try:
            has_live = live_detection_available(self.log_file)
            has_saved = has_usable_kscreen_input()
            can_apply = has_live or has_saved

            if has_live:
                self.b_auto.setText("Automatikus felismerés")
                self.b_auto.setToolTip(
                    "Profil felismerése és alkalmazása a jelenleg csatlakoztatott "
                    "kijelzők élő állapota (max. felbontás) alapján."
                )
            elif has_saved:
                self.b_auto.setText("Felismerés fájlból")
                self.b_auto.setToolTip(
                    "Élő felismerés nem egyértelmű. Profil felismerése a mentett "
                    "kscreen-input.txt fájlból."
                )
            else:
                self.b_auto.setText("Kijelző nem azonosítható")
                self.b_auto.setToolTip(
                    "Sem élőben, sem mentett fájlból nem azonosítható egyértelműen a "
                    "laptop-kijelző. Használd a „Kijelzők újrafelvétele” gombot."
                )

            for tile in self.tiles.values():
                tile.setEnabled(can_apply and is_profile_active(tile.profile_name))
            self.b_auto.setEnabled(can_apply)
            self.b_relearn.setEnabled(True)

        except Exception as e:
            log(self.log_file, f"[KSCREEN-INPUT] button refresh FAIL: {e}")
            self.b_auto.setText("Kijelző nem azonosítható")
            for tile in self.tiles.values():
                tile.setEnabled(False)
            self.b_auto.setEnabled(False)
            self.b_relearn.setEnabled(True)

    def _set_buttons_enabled(self, enabled: bool):
        for tile in self.tiles.values():
            tile.setEnabled(enabled and is_profile_active(tile.profile_name))
        self.b_auto.setEnabled(enabled)
        self.b_relearn.setEnabled(True)

    def show_about(self):
        try:
            AboutDialog(self).exec()
            log(self.log_file, "About opened")
        except Exception as e:
            log(self.log_file, f"About FAIL: {e}")

    def show_info(self):
        try:
            InfoDialog(self).exec()
            log(self.log_file, "Info opened")
        except Exception as e:
            log(self.log_file, f"Info FAIL: {e}")
            notify("Névjegy hiba", str(e), "critical", 6000, self.log_file)

    def show_tips(self):
        try:
            TipsDialog(self).exec()
            log(self.log_file, "Tips opened")
        except Exception as e:
            log(self.log_file, f"Tips FAIL: {e}")
            notify("Tippek hiba", str(e), "critical", 6000, self.log_file)

    def closeEvent(self, ev):
        try:
            self.log_file.close()
        except Exception:
            pass
        super().closeEvent(ev)


# --------------------------------------------------------------------------- #
# Stílus (Breeze-közeli, kék akcent — a jóváhagyott mockup alapján)
# --------------------------------------------------------------------------- #



# --------------------------------------------------------------------------- #
# main
# --------------------------------------------------------------------------- #

def main():
    app = QApplication(sys.argv)
    # Wayland alatt a címsor- és tálcaikont a .desktop fájlból veszi a KDE,
    # amit az app_id alapján talál meg. Beállítás nélkül az app_id "main.py"
    # lenne (nincs hozzá .desktop), és a Wayland alapértelmezett "W" ikonja látszana.
    QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)
    init_theme(app)
    init_notifications()
    w = MainWindow()
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
