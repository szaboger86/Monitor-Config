# -*- coding: utf-8 -*-

from pathlib import Path

APP_NAME = "Display Switcher"
APP_DISPLAY_NAME = "Kijelző beállítások"

# Verziószámozás: főverzió.kisebb-funkció.javítás (pl. 1.1.4)
#   1. szám (főverzió) - nagy, esetleg nem visszafelé kompatibilis változás;
#   2. szám (kisebb funkció) - új, visszafelé kompatibilis funkció/bővítés;
#   3. szám (javítás) - hibajavítás, funkcióbővítés nélkül.
APP_VERSION = "0.3.3"
APP_CHANNEL = "loq-local"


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
