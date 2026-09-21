# -*- coding: utf-8 -*-

import sys
from pathlib import Path

DRY_RUN = "--dry" in sys.argv

# Tartós hely (nem /tmp) — újraindítás/kényszer-reboot után is megmarad,
# ami pont fagyás-diagnosztikánál számít.
STATE_DIR = Path.home() / ".local" / "state" / "monitor-config"
STATE_DIR.mkdir(parents=True, exist_ok=True)

LOG_FILE_PATH = str(STATE_DIR / "monitor_config.log")
CONTINUOUS_MONITOR_LOG_PATH = str(STATE_DIR / "continuous_monitor.log")
CONTINUOUS_MONITOR_PID_PATH = str(STATE_DIR / "continuous_monitor.pid")
