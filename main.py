#!/usr/bin/python3

##################
# Lenovo-ThinkPad ág
##################

import argparse
import sys

from monitor_config.profiles import (
    INACTIVE_PROFILES,
    KSCREEN_PROFILES,
    PROFILE_ORDER,
    get_short_names,
    resolve_profile_name,
)
from monitor_config.version_info import APP_VERSION



def profile_argument(value: str) -> str:
    """Az --apply után megadott nevet belső profilnévvé alakítja."""
    profile = resolve_profile_name(value)
    if profile is None:
        short_names = ", ".join(
            "/".join(get_short_names(name))
            for name in PROFILE_ORDER
            if name not in INACTIVE_PROFILES
        )
        raise argparse.ArgumentTypeError(
            f"ismeretlen profil: {value!r} (választható: {short_names})"
        )
    return profile



def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="monitor-config",
        description="Kijelző- és hangprofil-váltó KDE Plasmához. "
                    "Kapcsoló nélkül a grafikus főablak indul.",
        epilog="Példa: monitor-config --dry --apply film",
    )

    # Egyszerre csak egy művelet adható meg.
    group = parser.add_mutually_exclusive_group()

    group.add_argument(
        "-v", "--version",
        action="store_true",
        help="kiírja a telepített verziószámot",
    )
    group.add_argument(
        "-d", "--diagnose",
        action="store_true",
        help="lefuttatja a diagnosztikát (kijelzők, hang) és kiírja az eredményt",
    )
    group.add_argument(
        "--log",
        action="store_true",
        help="kiírja a napló helyét és az utolsó 40 sorát",
    )
    group.add_argument(
        "-s", "--status",
        action="store_true",
        help="kiírja a jelenleg aktív kijelzőprofilt",
    )
    group.add_argument(
        "-l", "--list",
        action="store_true",
        help="felsorolja az elérhető profilokat",
    )
    group.add_argument(
        "-a", "--apply",
        metavar="PROFIL",
        type=profile_argument,
        help="alkalmazza a profilt: laptop vagy film/tv (a zene jelenleg inaktív)",
    )
    group.add_argument(
        "profile",
        nargs="?",
        metavar="PROFIL",
        type=profile_argument,
        help="rövid forma: monitor-config film  (ugyanaz, mint az --apply film)",
    )





    group.add_argument(
        "--check-audio",
        action="store_true",
        help="kiírja, mely programok foglalják a HDMI hangkimenetet "
             "(kilépőkód: 0 = szabad, 2 = foglalt)",
    )
    group.add_argument(
        "--film-audio-check",
        action="store_true",
        help=argparse.SUPPRESS,  # belső: a Film mód utáni háttér-ellenőrzés
    )
    group.add_argument(
        "--restart-shell",
        action="store_true",
        help="újraindítja a Plasma asztalt (ha beragadt vagy fekete lett)",
    )
    group.add_argument(
        "--layout",
        action="store_true",
        help="megnyitja a Kijelzők elrendezése ablakot",
    )
    group.add_argument(
        "--settings",
        action="store_true",
        help="megnyitja a Beállítások ablakot",
    )

    # A --dry nem külön művelet, hanem módosító: bármelyik mellé odaírható,
    # ezért nincs a fenti csoportban. (A config.py magától észreveszi.)
    parser.add_argument(
        "--dry",
        action="store_true",
        help="tesztmód: csak kiírja és naplózza a parancsokat, nem állít át semmit",
    )

    parser.add_argument(
        "--verbose",
        action="store_true",
        help="részletes kimenet: minden parancs és nyers eredmény a terminálba is",
    )



    return parser


def print_profile_list() -> int:
    for name in PROFILE_ORDER:
        short_names = "/".join(get_short_names(name))
        description = KSCREEN_PROFILES[name]["description"]
        if name in INACTIVE_PROFILES:
            description += " (inaktív)"
        print(f"{short_names:<10} {description}")
    return 0



def main() -> int:
    args = build_parser().parse_args()
    if not args.verbose:
        from monitor_config.log_utils import set_quiet_terminal

        set_quiet_terminal(True)

    if args.version:
        print(APP_VERSION)
        return 0

    if args.log:
        from monitor_config.cli import print_log_tail

        return print_log_tail()

    if args.diagnose:
        from monitor_config.cli import run_diagnostics_cli

        return run_diagnostics_cli()

    if args.list:
        return print_profile_list()

    if args.status:
        from monitor_config.cli import print_current_status

        return print_current_status()

    if args.check_audio:
        from monitor_config.audio_guard import check_audio_cli

        return check_audio_cli()

    if args.film_audio_check:
        from monitor_config.audio_guard_dialog import main as film_check_main

        return film_check_main()

    if args.restart_shell:
        from monitor_config.cli import restart_shell_headless

        return restart_shell_headless()

    if args.layout:
        from monitor_config.layout_window import main as layout_main

        layout_main()
        return 0

    if args.settings:
        from monitor_config.settings_window import main as settings_main

        settings_main()
        return 0

    profile = args.apply or args.profile
    if profile:
        from monitor_config.cli import apply_profile_headless

        return apply_profile_headless(profile)

    from monitor_config.main_window import main as gui_main

    gui_main()
    return 0


if __name__ == "__main__":
    sys.exit(main())
