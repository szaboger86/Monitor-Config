# -*- coding: utf-8 -*-
"""
Az mpv hangkimenetének beállítása (~/.config/mpv/mpv.conf).

Az mpv.conf-ban `ao=alsa` esetén az mpv közvetlenül az ALSA-t használja, és
megkerüli a PipeWire-t — ezért a profilváltáskor beállított alapértelmezett
hangkimenet (audio_switch.py) rá nem hat. Az mpv kimenetét itt külön, az
mpv.conf végére írt, jelölt blokkal állítjuk: az mpv a később megadott értéket
használja, így a fájl többi sorát nem kell módosítani. A blokk törlésével
(„Nem módosít”) minden visszaáll az eredeti beállításra.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

from .config import STATE_DIR

MPV_CONF = Path.home() / ".config" / "mpv" / "mpv.conf"

BLOCK_START = "# >>> monitor-config: mpv hangkimenet (automatikusan kezelt, ne szerkeszd) >>>"
BLOCK_END = "# <<< monitor-config: mpv hangkimenet <<<"

# kulcs -> (megjelenő név, a blokkba kerülő sorok)
# A soundbar és a TV DEV-száma csak tartalék (otthoni bekötés): a blokk
# írásakor a ténylegesen csatlakoztatott eszköz portjából számoljuk
# (lásd _resolved_lines), mert a szám a GPU csatlakozóját jelöli, nem az
# eszközt — Győrben a TV a DEV=0-n van, otthon a DEV=1-en.
HDMI_DEVICE_PREFIX = "audio-device=alsa/hdmi:CARD=NVidia,DEV="
CHOICES: dict[str, tuple[str, list[str]]] = {
    "soundbar": (
        "Soundbar (HDMI/USB-C)",
        ["ao=alsa", HDMI_DEVICE_PREFIX + "0"],
    ),
    "tv": (
        "TV (HDMI)",
        ["ao=alsa", HDMI_DEVICE_PREFIX + "1"],
    ),
    "laptop": (
        "Laptop hangszóró",
        [
            "ao=pipewire",
            "audio-spdif=",  # passthrough kikapcsolva
            "audio-device=pipewire/alsa_output.pci-0000_05_00.6.analog-stereo",
        ],
    ),
}

LOG_BLOCK_START = "# >>> monitor-config: mpv napló (automatikusan kezelt, ne szerkeszd) >>>"
LOG_BLOCK_END = "# <<< monitor-config: mpv napló <<<"
MPV_LOG_PATH = STATE_DIR / "mpv.log"
# Részletes hangnapló: csak az audio-kimenet és az audio-lánc üzenetei.
MPV_VERBOSE_AUDIO = "msg-level=ao=v,audio=v,ad=v"


def _block_re(start: str, end: str):
    return re.compile(re.escape(start) + r".*?" + re.escape(end) + r"\n?", re.S)


_BLOCK_RE = _block_re(BLOCK_START, BLOCK_END)
_LOG_BLOCK_RE = _block_re(LOG_BLOCK_START, LOG_BLOCK_END)


def _read() -> str:
    try:
        return MPV_CONF.read_text(encoding="utf-8")
    except FileNotFoundError:
        return ""


def _write(text: str) -> None:
    MPV_CONF.parent.mkdir(parents=True, exist_ok=True)
    tmp = MPV_CONF.with_name("mpv.conf.tmp")
    tmp.write_text(text + "\n", encoding="utf-8")
    tmp.replace(MPV_CONF)


def _backup_once() -> None:
    backup = MPV_CONF.with_name("mpv.conf.monitor-config.bak")
    if MPV_CONF.exists() and not backup.exists():
        shutil.copy2(MPV_CONF, backup)


def _replace_block(text: str, regex, start: str, end: str, lines: list[str] | None) -> str:
    text = regex.sub("", text).rstrip("\n")
    if lines:
        text += ("\n\n" if text else "") + "\n".join([start, *lines, end])
    return text


KEY_MARKER = "# kimenet: "


def _resolved_lines(key: str) -> list[str]:
    """A blokk sorai; soundbar/TV esetén a DEV a csatlakoztatott eszköz portja."""
    lines = list(CHOICES[key][1])
    if key not in ("soundbar", "tv"):
        return [KEY_MARKER + key, *lines]
    note = "nem észlelt eszköz, alapérték"
    try:
        from .audio_switch import hdmi_port_devices, is_soundbar_name
        ports = hdmi_port_devices()
        wanted = [(i, n) for i, n in ports if is_soundbar_name(n) == (key == "soundbar")]
        if wanted:
            index, name = wanted[0]
            lines = [line if not line.startswith(HDMI_DEVICE_PREFIX) else HDMI_DEVICE_PREFIX + str(index)
                     for line in lines]
            note = name
    except Exception:  # a felismerés hibája ne akadályozza a mentést
        pass
    return [f"{KEY_MARKER}{key} ({note})", *lines]


def current_choice() -> str:
    """A fájlban lévő blokk alapján a jelenlegi választás kulcsa, vagy ''."""
    m = _BLOCK_RE.search(_read())
    if not m:
        return ""
    mk = re.search(re.escape(KEY_MARKER) + r"(\w+)", m.group(0))
    if mk and mk.group(1) in CHOICES:
        return mk.group(1)
    for key, (_name, lines) in CHOICES.items():  # régi, jelölő nélküli blokk
        if all(line in m.group(0) for line in lines):
            return key
    return ""


def apply_choice(key: str) -> None:
    """A választott kimenet beírása az mpv.conf-ba ('' = blokk eltávolítása)."""
    if key and key not in CHOICES:
        raise ValueError(f"ismeretlen mpv kimenet: {key}")
    if key:
        _backup_once()
    lines = _resolved_lines(key) if key else None
    _write(_replace_block(_read(), _BLOCK_RE, BLOCK_START, BLOCK_END, lines))


def refresh_for_connected_devices(logf=None) -> None:
    """Profilváltáskor: a beállított mpv-kimenet DEV-számának frissítése."""
    from .log_utils import log
    from .settings import MPV_OUTPUT, get_setting
    try:
        key = get_setting(MPV_OUTPUT) or ""
        if key not in ("soundbar", "tv"):
            return
        apply_choice(key)
        m = _BLOCK_RE.search(_read())
        dev = re.search(re.escape(HDMI_DEVICE_PREFIX) + r"\d+", m.group(0)) if m else None
        log(logf, f"[MPV] hangkimenet ({key}) frissítve: {dev.group(0) if dev else '?'}")
    except Exception as e:
        log(logf, "[MPV] mpv.conf frissítése sikertelen:", repr(e))


def current_log() -> tuple[bool, bool]:
    """(napló be van kapcsolva, részletes hangnapló)."""
    m = _LOG_BLOCK_RE.search(_read())
    if not m:
        return False, False
    return True, MPV_VERBOSE_AUDIO in m.group(0)


def apply_log(enabled: bool, verbose: bool = False) -> None:
    """Az mpv napló (log-file) be-/kikapcsolása az mpv.conf-ban."""
    lines = None
    if enabled:
        _backup_once()
        lines = [f"log-file={MPV_LOG_PATH}"]
        if verbose:
            lines.append(MPV_VERBOSE_AUDIO)
    _write(_replace_block(_read(), _LOG_BLOCK_RE, LOG_BLOCK_START, LOG_BLOCK_END, lines))
