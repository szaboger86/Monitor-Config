# -*- coding: utf-8 -*-

import os
from pathlib import Path

APP_NAME = "Display Switcher"
APP_DISPLAY_NAME = "Kijelző beállítások"

# Verziószámozás: főverzió.kisebb-funkció.javítás (pl. 1.1.4)
#   1. szám (főverzió) - nagy, esetleg nem visszafelé kompatibilis változás;
#   2. szám (kisebb funkció) - új, visszafelé kompatibilis funkció/bővítés;
#   3. szám (javítás) - hibajavítás, funkcióbővítés nélkül.
APP_VERSION = "1.8.0"
APP_CHANNEL = "thinkpad-local"

# A stabil (.deb) változat mellé telepített preview (packaging/preview/)
# ezt a környezeti változót állítja be: saját naplómappa + jelzés az ablakcímben.
IS_PREVIEW = os.environ.get("MONITOR_CONFIG_PREVIEW") == "1"

# A .desktop fájl neve (kiterjesztés nélkül). Wayland alatt ez az ablak
# app_id-ja: ebből találja meg a KDE a címsor- és tálcaikont.
DESKTOP_FILE_NAME = "monitor-config-preview" if IS_PREVIEW else "monitor-config"


def get_window_title(dry_run: bool = False) -> str:
    title = APP_DISPLAY_NAME
    if IS_PREVIEW:
        title += " — Előzetes"
    if dry_run:
        title += " — DRY RUN"
    return title


def get_origin_label() -> str:
    """Melyik változat fut: Stabil (.deb), Előzetes, vagy fejlesztői forrás."""
    if IS_PREVIEW:
        return "Előzetes (felhasználói telepítés)"
    if is_installed_instance():
        return "Stabil (telepített .deb)"
    return "fejlesztői forrás"


def is_installed_instance() -> bool:
    """
    Igaz, ha ez a folyamat a telepített (.deb-ből származó,
    /usr/... alá telepített) csomagból fut, hamis, ha dev-forrásból.
    """
    try:
        return str(Path(__file__).resolve()).startswith("/usr/")
    except Exception:
        return False
