# -*- coding: utf-8 -*-
"""
Felhasználói beállítások (Qt-független, a headless CLI is használja).

Egyszerű JSON-fájl a ~/.config/monitor-config/ alatt. Hiányzó vagy sérült
fájl esetén az alapértékek érvényesek — a beállítások hibája sosem
akadályozhatja meg a profilváltást.
"""

import json

from .kscreen_input import CONFIG_DIR

SETTINGS_PATH = CONFIG_DIR / "settings.json"

# A plasmashell újraindítása profilváltás után: az asztal-konténer hibája
# (fekete asztal, eltűnt ikonok a kiosztás változása után) ellen került be,
# ezért alapból bekapcsolt.
RESTART_PLASMASHELL_AFTER_APPLY = "restart_plasmashell_after_apply"

# Megjelenés: "auto" (a rendszer színsémáját követi), "light" vagy "dark".
THEME_MODE = "theme_mode"

DEFAULTS = {
    RESTART_PLASMASHELL_AFTER_APPLY: True,
    THEME_MODE: "auto",
}


def load_settings() -> dict:
    settings = dict(DEFAULTS)
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            settings.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError):
        pass
    return settings


def get_setting(key: str):
    return load_settings().get(key, DEFAULTS.get(key))


def set_setting(key: str, value) -> None:
    settings = load_settings()
    settings[key] = value
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(settings, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(SETTINGS_PATH)
