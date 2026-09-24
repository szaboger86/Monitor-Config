"""
Fejnélküli (headless) profilváltás parancssorból.

Ugyanazt a logikát futtatja, mint a GUI "apply_profile" gombjai
(build_kscreen_command + run_sequence, KScreen/kscreen-doctor alapon),
csak QWidget/QApplication nélkül — így külső eszközök (pl. a Kijelző-váltó
plasmoid) is meg tudják hívni ablak megnyitása nélkül.
"""

import sys

from .app import build_kscreen_command, has_kscreen_doctor, run_sequence
from .audio_switch import switch_audio_for_profile
from .autodetect import detect_current_kscreen_setup
from .command_utils import run_cmd
from .config import DRY_RUN
from .log_utils import log, log_open
from .notifications import init_notifications, notify
from .plasma_utils import restart_plasmashell_detached
from .profiles import KSCREEN_PROFILES
from .settings import RESTART_PLASMASHELL_AFTER_APPLY, get_setting

# Ugyanaz a megjelenítendő névtérkép, mint a GUI állapotsorában (main_window.py).
DISPLAY_NAMES = {
    "Laptop (csak)": "Laptop mód",
    "Laptop + Soundbar": "Laptop mód + Zene",
    "Laptop + TV + Soundbar": "Film / sorozat mód",
}


def print_current_status() -> int:
    """A jelenleg élő KScreen állapotból megállapított profil nevét írja ki stdout-ra."""
    rc, live_text, err = run_cmd("kscreen-doctor -o")

    if rc != 0:
        print("ismeretlen")
        return 1

    profile_name, _detail = detect_current_kscreen_setup(live_text)
    print(DISPLAY_NAMES.get(profile_name, profile_name))
    return 0


def print_version() -> int:
    """A telepített monitor-config verziószámát írja ki stdout-ra — egyetlen
    forrásból (version_info.APP_VERSION), hogy pl. a plasmoid widget alján
    mutatott verziószám sose csússzon szét a ténylegesen telepített
    verziótól."""
    from .version_info import APP_VERSION

    print(APP_VERSION)
    return 0


def restart_shell_headless() -> int:
    """
    Önálló asztal-helyreállítás: csak a plasmashell újraindítása, profilváltás
    nélkül. Arra az esetre, ha az asztal-konténer valamiért (KDE/KScreen
    oldali, nem a monitor-config hibája) beragad — fekete asztal, eltűnt
    ikonok, de a panel/menü még működik.
    """
    logf = log_open()
    try:
        log(logf, "[PLASMA] kézi asztal-helyreállítás kérve")
        restart_plasmashell_detached(logf)
        print("OK")
        return 0
    finally:
        log(logf, "[CLI] restart_shell_headless done")
        logf.close()


def apply_profile_headless(name: str) -> int:
    init_notifications()
    logf = log_open()

    try:
        if name not in KSCREEN_PROFILES:
            available = ", ".join(KSCREEN_PROFILES)
            print(f"Ismeretlen profil: {name!r}. Elérhetők: {available}", file=sys.stderr)
            return 1

        if not has_kscreen_doctor(logf):
            notify("Kijelző hiba", "A 'kscreen-doctor' nem érhető el.", "critical", 8000, logf)
            print("A 'kscreen-doctor' nem érhető el.", file=sys.stderr)
            return 1

        try:
            reset_command, command = build_kscreen_command(name, logf)
        except Exception as e:
            log(logf, "[CLI] build_kscreen_command EXC:", repr(e))
            notify("Kijelző hiba", str(e), "critical", 8000, logf)
            print(str(e), file=sys.stderr)
            return 1

        log(logf, f"[CLI] reset={reset_command}, generated={command}")

        cmds = []
        if reset_command:
            cmds.extend([reset_command, "sleep 1.5"])
        cmds.append(command)

        ok, msg = run_sequence(cmds, logf)

        if not ok:
            notify("Kijelző hiba", msg or "Ismeretlen hiba", "critical", 8000, logf)
            print(msg, file=sys.stderr)
            return 1

        switch_audio_for_profile(KSCREEN_PROFILES.get(name, {}).get("enabled_roles", ()), logf)

        if not get_setting(RESTART_PLASMASHELL_AFTER_APPLY):
            log(logf, "[PLASMA] újraindítás profilváltás után kikapcsolva (Beállítások)")
        elif DRY_RUN:
            log(logf, "[DRY] would restart plasmashell (profilváltás után)")
        else:
            log(logf, "[PLASMA] újraindítás profilváltás után (asztal-konténer hiba elkerülése)")
            restart_plasmashell_detached(logf)

        notify("Kijelző beállítva", "Profil alkalmazva (KScreen).", "normal", 4000, logf)
        print("OK")
        return 0
    finally:
        log(logf, "[CLI] apply_profile_headless done")
        logf.close()
