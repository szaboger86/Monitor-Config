# -*- coding: utf-8 -*-
"""
A laptop-panel (eDP) automatikus elsötétítésének beállítása (Qt-független).

A tényleges elsötétítést a /usr/lib/monitor-config/edp-blank.sh végzi az
edp-blank.service (felhasználói systemd unit) alatt; a panel-widget kapcsolója
indítja / állítja le. A várakozási időt a szkript a
~/.config/monitor-config/edp-blank.conf fájlból olvassa (shell-változó:
IDLE_THRESHOLD, másodperc) — ez az egyetlen forrás, a Beállítások ablak is
ezt a fájlt írja, a többi sorát (megjegyzések, POLL_INTERVAL) meghagyva.
"""

import re
import subprocess

from .kscreen_input import CONFIG_DIR

EDP_BLANK_CONF = CONFIG_DIR / "edp-blank.conf"
EDP_BLANK_SERVICE = "edp-blank.service"

# Az edp-blank.sh beépített alapértéke (ha nincs conf / nincs benne érték).
DEFAULT_IDLE_THRESHOLD = 180

_THRESHOLD_RE = re.compile(r"^\s*IDLE_THRESHOLD\s*=\s*(\d+)\s*(#.*)?$")

CONF_TEMPLATE = """\
# edp-blank.sh (automatikus laptop-panel elsötétítés) beállításai.
# Ez a fájl NEM íródik felül .deb-frissítéskor. A Monitor Config
# Beállítások ablaka (Laptop kijelző) is ezt a fájlt írja.

# Ennyi mp inaktivitás után sötétíti el a panelt (alapérték: 180 = 3 perc):
IDLE_THRESHOLD={seconds}

# Ilyen gyakran (mp) ellenőrzi az idle-időt — normál esetben nem kell bántani:
#POLL_INTERVAL=1
"""


def get_idle_threshold() -> int:
    """A beállított várakozási idő másodpercben (conf hiányában az alapérték)."""
    try:
        for line in EDP_BLANK_CONF.read_text(encoding="utf-8").splitlines():
            m = _THRESHOLD_RE.match(line)
            if m:
                return int(m.group(1))
    except OSError:
        pass
    return DEFAULT_IDLE_THRESHOLD


def set_idle_threshold(seconds: int) -> None:
    """IDLE_THRESHOLD átírása a conf-ban (a többi sor marad); hiányzó fájlnál
    a sablonból jön létre."""
    seconds = int(seconds)
    try:
        lines = EDP_BLANK_CONF.read_text(encoding="utf-8").splitlines()
    except OSError:
        lines = None

    if lines is None:
        text = CONF_TEMPLATE.format(seconds=seconds)
    else:
        replaced = False
        for i, line in enumerate(lines):
            if _THRESHOLD_RE.match(line):
                lines[i] = f"IDLE_THRESHOLD={seconds}"
                replaced = True
                break
        if not replaced:
            lines.append(f"IDLE_THRESHOLD={seconds}")
        text = "\n".join(lines) + "\n"

    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = EDP_BLANK_CONF.with_suffix(".conf.tmp")
    tmp.write_text(text, encoding="utf-8")
    tmp.replace(EDP_BLANK_CONF)


def restart_service_if_running() -> bool:
    """Ha az edp-blank.service fut, újraindítja, hogy az új érték azonnal
    érvényes legyen (a szkript csak induláskor olvassa a conf-ot).
    Igazat ad, ha futott és újraindult."""
    try:
        active = subprocess.run(
            ["systemctl", "--user", "is-active", "--quiet", EDP_BLANK_SERVICE], timeout=5
        ).returncode == 0
        if active:
            subprocess.run(["systemctl", "--user", "restart", EDP_BLANK_SERVICE], timeout=10, check=True)
        return active
    except (OSError, subprocess.SubprocessError):
        return False
