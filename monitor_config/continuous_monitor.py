# -*- coding: utf-8 -*-
"""
Folyamatos háttér-diagnosztika: néhány másodpercenként rögzíti a kscreen-doctor
és (ha van) az NVIDIA GPU állapotát egy tartós naplófájlba.

Szándékosan egy, a GUI-tól teljesen független, leválasztott háttérfolyamat
(ugyanaz a systemd-run/setsid mintázat, mint a plasma_utils.py-ban) — ha a
rendszer (kép/kompozitor) lefagy, ez a folyamat attól függetlenül tovább fut
és ír, egészen addig, amíg a gép ténylegesen le nem áll. Ez teszi lehetővé,
hogy egy fagyás utáni kényszer-reboot előtti utolsó pillanatok is látszódjanak
a naplóban.
"""

import os
import shutil
import subprocess

from .config import CONTINUOUS_MONITOR_LOG_PATH, CONTINUOUS_MONITOR_PID_PATH
from .log_utils import log


def is_monitor_running() -> bool:
    if not os.path.exists(CONTINUOUS_MONITOR_PID_PATH):
        return False
    try:
        with open(CONTINUOUS_MONITOR_PID_PATH) as f:
            pid = int(f.read().strip())
        os.kill(pid, 0)
        return True
    except (ValueError, ProcessLookupError, PermissionError, OSError):
        return False


def start_continuous_monitor(logf=None) -> bool:
    if is_monitor_running():
        return True

    log_path = CONTINUOUS_MONITOR_LOG_PATH
    pid_path = CONTINUOUS_MONITOR_PID_PATH

    script = (
        f"echo $$ > {pid_path}; "
        f"echo \"--- Folyamatos diagnosztika indul: $(date '+%Y-%m-%d %H:%M:%S') ---\" >> {log_path}; "
        "while true; do "
        "ts=$(date '+%Y-%m-%d %H:%M:%S'); "
        "lid=$(grep -o 'open\\|closed' /proc/acpi/button/lid/*/state 2>/dev/null | head -1 | cut -d: -f2); "
        "ks=$(kscreen-doctor -o 2>/dev/null | sed -E 's/\\x1b\\[[0-9;]*m//g' | grep -E '^Output:|enabled|disabled|connected|disconnected' | tr '\\n' ' ' | tr -s ' '); "
        "nv=$(nvidia-smi --query-gpu=pstate,clocks.sm,clocks.mem,power.draw,utilization.gpu,temperature.gpu --format=csv,noheader,nounits 2>/dev/null); "
        "echo \"[$ts] lid=$lid | $ks | nvidia: $nv\" >> " + log_path + "; "
        "sleep 3; "
        "done"
    )

    systemd_run = shutil.which("systemd-run")
    if systemd_run:
        log(logf, "[MONITOR] folyamatos diagnosztika indítása (systemd-run --scope, GUI-tól független)")
        cmd = [systemd_run, "--user", "--scope", "--collect", "--quiet", "--", "bash", "-c", script]
    else:
        log(logf, "[MONITOR] folyamatos diagnosztika indítása (setsid fallback)")
        cmd = ["bash", "-c", script]

    subprocess.Popen(
        cmd,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    return True


def stop_continuous_monitor(logf=None) -> bool:
    if not os.path.exists(CONTINUOUS_MONITOR_PID_PATH):
        return True
    try:
        with open(CONTINUOUS_MONITOR_PID_PATH) as f:
            pid = int(f.read().strip())
        os.kill(pid, 15)
        log(logf, f"[MONITOR] folyamatos diagnosztika leállítva (pid={pid})")
    except (ValueError, ProcessLookupError, PermissionError, OSError) as e:
        log(logf, f"[MONITOR] leállítás közben hiba (valószínűleg már nem fut): {e}")
    finally:
        try:
            os.remove(CONTINUOUS_MONITOR_PID_PATH)
        except OSError:
            pass
    return True
