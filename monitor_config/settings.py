# -*- coding: utf-8 -*-
"""
Felhasználói beállítások (Qt-független, a headless CLI is használja).

Egyszerű JSON-fájl a ~/.config/monitor-config/ alatt. Hiányzó vagy sérült
fájl esetén az alapértékek érvényesek — a beállítások hibája sosem
akadályozhatja meg a profilváltást.

Helyszínek: a helyszín-függő beállítások (LOCATION_KEYS) helyszínenként
külön tárolódnak ("locations"), az aktív helyszín értékei érvényesek. A
get_setting()/set_setting() felülete nem változott: a helyszín-függő
kulcsokat automatikusan az aktív helyszín alól olvassa/írja. Formátum:

{
  "restart_plasmashell_after_apply": true,
  "active_location": "Otthon",
  "locations": {
    "Otthon": {"use_soundbar": true, "mpv_output": "soundbar"},
    "Győri lakás": {"use_soundbar": false, "mpv_output": "tv"}
  }
}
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

# Keresse-e a program a Soundbart (külön ál-kijelző kimenetként). Kikapcsolva
# a program csak laptop + egy TV felállással számol: a külső kimenetek közül
# a legnagyobb felbontású a TV, a hang Film módban a TV HDMI-kimenetére megy.
# Alapból kikapcsolva (más TV-vel, soundbar nélkül használva); a Profilok
# oldalon profilonként bekapcsolható.
USE_SOUNDBAR = "use_soundbar"

# Az mpv hangkimenete (lásd mpv_config.CHOICES kulcsai); üres = nem módosít.
MPV_OUTPUT = "mpv_output"

# A TV helye a laptophoz képest Film / sorozat módban (lásd layouts.DIRECTIONS);
# "auto" = a TV-nként mentett elrendezés, ennek híján TV felül.
TV_DIRECTION = "tv_direction"

# Film / sorozat módba váltáskor: mi legyen, ha egy program (pl. EasyEffects,
# FluidSynth) foglalja a HDMI hangkimenetet (lásd audio_guard.py).
# "ask" = rákérdez, "close" = magától bezárja, "off" = nem ellenőriz.
FILM_HDMI_GUARD = "film_hdmi_guard"
GUARD_ASK = "ask"
GUARD_CLOSE = "close"
GUARD_OFF = "off"

ACTIVE_LOCATION = "active_location"
DEFAULT_LOCATION = "Otthoni"

# Globális beállítások.
DEFAULTS = {
    RESTART_PLASMASHELL_AFTER_APPLY: True,
    THEME_MODE: "auto",
    FILM_HDMI_GUARD: GUARD_ASK,
}

# Helyszínenként külön tárolt beállítások és alapértékeik.
LOCATION_DEFAULTS = {
    USE_SOUNDBAR: False,
    MPV_OUTPUT: "",
    TV_DIRECTION: "auto",
}
LOCATION_KEYS = tuple(LOCATION_DEFAULTS)


def _read_raw() -> dict:
    try:
        data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_raw(data: dict) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = SETTINGS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(SETTINGS_PATH)


def _locations(raw: dict) -> dict:
    """A helyszínek szótára; a régi, lapos formátumot az „Otthon” helyszínbe viszi."""
    locations = raw.get("locations")
    if not isinstance(locations, dict) or not locations:
        legacy = {k: raw[k] for k in LOCATION_KEYS if k in raw}
        locations = {DEFAULT_LOCATION: {**LOCATION_DEFAULTS, **legacy}}
    return {
        str(name): {**LOCATION_DEFAULTS, **{k: v for k, v in values.items() if k in LOCATION_KEYS}}
        for name, values in locations.items()
        if isinstance(values, dict)
    } or {DEFAULT_LOCATION: dict(LOCATION_DEFAULTS)}


def list_locations() -> list[str]:
    return list(_locations(_read_raw()))


def get_active_location() -> str:
    raw = _read_raw()
    locations = _locations(raw)
    active = raw.get(ACTIVE_LOCATION)
    return active if active in locations else next(iter(locations))


def get_location_settings(name: str) -> dict:
    return dict(_locations(_read_raw()).get(name, LOCATION_DEFAULTS))


def _save_locations(locations: dict, active: str) -> None:
    raw = {k: v for k, v in _read_raw().items() if k not in LOCATION_KEYS}
    raw["locations"] = locations
    raw[ACTIVE_LOCATION] = active
    _write_raw(raw)


def set_active_location(name: str) -> None:
    locations = _locations(_read_raw())
    if name not in locations:
        raise ValueError(f"ismeretlen profil: {name}")
    _save_locations(locations, name)


def add_location(name: str, copy_from: str | None = None) -> None:
    name = name.strip()
    raw = _read_raw()
    locations = _locations(raw)
    if not name:
        raise ValueError("a profil neve nem lehet üres")
    if name in locations:
        raise ValueError(f"már van „{name}” nevű profil")
    source = locations.get(copy_from or get_active_location(), LOCATION_DEFAULTS)
    locations[name] = dict(source)
    _save_locations(locations, get_active_location())


def rename_location(old: str, new: str) -> None:
    new = new.strip()
    raw = _read_raw()
    locations = _locations(raw)
    if old not in locations:
        raise ValueError(f"ismeretlen profil: {old}")
    if not new:
        raise ValueError("a profil neve nem lehet üres")
    if new != old and new in locations:
        raise ValueError(f"már van „{new}” nevű profil")
    active = get_active_location()
    locations = {(new if n == old else n): v for n, v in locations.items()}
    _save_locations(locations, new if active == old else active)


def delete_location(name: str) -> None:
    locations = _locations(_read_raw())
    if name not in locations:
        raise ValueError(f"ismeretlen profil: {name}")
    if len(locations) == 1:
        raise ValueError("az utolsó profil nem törölhető")
    active = get_active_location()
    del locations[name]
    _save_locations(locations, active if active in locations else next(iter(locations)))


def load_settings() -> dict:
    """Az érvényes beállítások: globálisak + az aktív helyszín értékei."""
    raw = _read_raw()
    settings = dict(DEFAULTS)
    settings.update({k: v for k, v in raw.items() if k in DEFAULTS})
    settings.update(_locations(raw)[get_active_location()])
    return settings


def get_setting(key: str):
    default = LOCATION_DEFAULTS.get(key, DEFAULTS.get(key))
    return load_settings().get(key, default)


def set_setting(key: str, value) -> None:
    raw = _read_raw()
    if key in LOCATION_KEYS:
        locations = _locations(raw)
        active = get_active_location()
        locations[active][key] = value
        _save_locations(locations, active)
        return
    raw = {k: v for k, v in raw.items() if k not in LOCATION_KEYS}
    raw[key] = value
    if "locations" not in raw:
        raw["locations"] = _locations(_read_raw())
        raw[ACTIVE_LOCATION] = get_active_location()
    _write_raw(raw)
