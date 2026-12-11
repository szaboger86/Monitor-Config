# -*- coding: utf-8 -*-

import os
from pathlib import Path

APP_NAME = "Display Switcher"
APP_DISPLAY_NAME = "Kijelző beállítások"

# Verziószámozás: főverzió.kisebb-funkció.javítás (pl. 1.1.4)
#   1. szám (főverzió) - nagy, esetleg nem visszafelé kompatibilis változás;
#   2. szám (kisebb funkció) - új, visszafelé kompatibilis funkció/bővítés;
#   3. szám (javítás) - hibajavítás, funkcióbővítés nélkül.
APP_VERSION = "1.5.2"
APP_CHANNEL = "loq-local"

# A .desktop fájl neve (kiterjesztés nélkül). Wayland alatt ez az ablak
# app_id-ja: ebből találja meg a KDE a címsor- és tálcaikont. Az előzetes
# (preview) példányt a telepítő MONITOR_CONFIG_PREVIEW=1-gyel indítja.
DESKTOP_FILE_NAME = (
    "monitor-config-preview"
    if os.environ.get("MONITOR_CONFIG_PREVIEW") == "1"
    else "monitor-config"
)

# A .desktop fájl neve (kiterjesztés nélkül). Wayland alatt ez az ablak
# app_id-ja: ebből találja meg a KDE a címsor- és tálcaikont. Az előzetes
# (preview) példányt a telepítő MONITOR_CONFIG_PREVIEW=1-gyel indítja.
DESKTOP_FILE_NAME = (
    "monitor-config-preview"
    if os.environ.get("MONITOR_CONFIG_PREVIEW") == "1"
    else "monitor-config"
)


def get_window_title(dry_run: bool = False) -> str:
    title = APP_DISPLAY_NAME
    if dry_run:
        title += " — DRY RUN"
    return title


def is_installed_instance() -> bool:
    """
    Igaz, ha ez a folyamat a telepített (.deb-ből származó,
    /usr/... alá telepített) csomagból fut, hamis, ha dev-forrásból.
    """
    try:
        return str(Path(__file__).resolve()).startswith("/usr/")
    except Exception:
        return False
