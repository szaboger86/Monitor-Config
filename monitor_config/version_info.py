# -*- coding: utf-8 -*-

APP_NAME = "Display Switcher"
APP_DISPLAY_NAME = "Kijelző beállítások"

# Verziószámozás: főverzió.kisebb-funkció.javítás (pl. 1.1.4)
#   1. szám (főverzió) - nagy, esetleg nem visszafelé kompatibilis változás;
#   2. szám (kisebb funkció) - új, visszafelé kompatibilis funkció/bővítés;
#   3. szám (javítás) - hibajavítás, funkcióbővítés nélkül.
APP_VERSION = "1.1.5"
APP_CHANNEL = "thinkpad-local"


# Igen, a felületen az a kis „fejlesztői” felirat és a mellette lévő (i) gomb nem a VS Code-tól függ, hanem dinamikusan a futási környezetből:
# Mikor jelenik meg? Ha a projektet forráskódból (main.py) futtatod, vagy a rendszerben a MONITOR_CONFIG_DEV=1 / --dev kapcsoló aktív.
# Mikor tűnik el automatikusan? Amikor felépíted a végleges .deb csomagot és a felhasználó (vagy te a menüből/rendszerből) az telepített binárisként 
# indítja el a modult, a kód észleli a termelési (production) környezetet, és automatikusan elrejti azt a részt.

def get_window_title(dry_run: bool = False) -> str:
    title = APP_DISPLAY_NAME
    if dry_run:
        title += " — DRY RUN"
    return title
