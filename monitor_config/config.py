# -*- coding: utf-8 -*-

import sys
from pathlib import Path

from .version_info import IS_PREVIEW

DRY_RUN = "--dry" in sys.argv

# Tartós hely (nem /tmp) — újraindítás/kényszer-reboot után is megmarad,
# ami pont fagyás-diagnosztikánál számít.
# A preview külön naplót kap, hogy ne keveredjen a stabil változatéval.
STATE_DIR = Path.home() / ".local" / "state" / (
    "monitor-config-preview" if IS_PREVIEW else "monitor-config"
)
STATE_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE_PATH = str(STATE_DIR / "monitor_config.log")
CONTINUOUS_MONITOR_LOG_PATH = str(STATE_DIR / "continuous_monitor.log")
CONTINUOUS_MONITOR_PID_PATH = str(STATE_DIR / "continuous_monitor.pid")
