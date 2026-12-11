# -*- coding: utf-8 -*-
"""
Mentett kijelző-elrendezések (Qt-független, a headless CLI is használja).

Az elrendezést a "Kijelzők elrendezése" ablakban lehet megadni (húzással).
A Film/Sorozat mód (laptop + TV) ez alapján pozícionálja a kijelzőket;
ha nincs mentett elrendezés, marad az alapértelmezett (TV felül, laptop
alatta középen).

Tárolás: ~/.config/monitor-config/layouts.json — profilonként külön kulcs
("profil:<név>"), így minden profilnak (pl. Otthoni, Tátika utca) saját
elrendezése van, és bármelyik bármelyik TV-vel kipróbálható. Ha a mentett
elrendezés más felbontású TV-hez készült, a program a mentett irányt
(TV felül / jobbra…) átveszi, és az aktuális méretekből számolja újra.
A régi, TV-nként ("HDMI-A-1@3840x2160") kulcsolt bejegyzéseket az első
profil továbbra is fallbackként használja.

Formátum:
{
  "HDMI-A-1@3840x2160": {
    "label": "TV (HDMI-A-1)",
    "outputs": {
      "eDP-1":    {"x": 960, "y": 2160, "w": 1920, "h": 1080},
      "HDMI-A-1": {"x": 0,   "y": 0,    "w": 3840, "h": 2160}
    }
  }
}
"""

from __future__ import annotations

import json
import re

from .kscreen_input import CONFIG_DIR, KScreenOutput
from .settings import get_active_location, list_locations

LAYOUTS_PATH = CONFIG_DIR / "layouts.json"


def _max_resolution(output: KScreenOutput) -> tuple[int, int]:
    # A kimenet natív (preferált) felbontása — ez a valódi panelfelbontás.
    # (A legnagyobb mód néha DCI 4096x2160, miközben a TV 3840x2160.)
    if output.preferred_mode:
        m = re.match(r"(\d+)x(\d+)@", output.preferred_mode)
        if m:
            return int(m.group(1)), int(m.group(2))
    best = (0, 0)
    for mode in output.modes:
        m = re.match(r"(\d+)x(\d+)@", mode.token)
        if m:
            size = (int(m.group(1)), int(m.group(2)))
            if size[0] * size[1] > best[0] * best[1]:
                best = size
    return best


def legacy_layout_key(tv: KScreenOutput) -> str:
    """A régi, TV-nkénti kulcs: kimenet neve + max. felbontás."""
    w, h = _max_resolution(tv)
    return f"{tv.name}@{w}x{h}"


def layout_key(tv: KScreenOutput | None = None) -> str:
    """Az aktív profil elrendezés-kulcsa (a TV-től független)."""
    return f"profil:{get_active_location()}"


def _find_outputs(tv: KScreenOutput) -> dict | None:
    """Az aktív profil mentett elrendezése; az első profil a régi kulcsot is használja."""
    outputs = load_layout(layout_key(tv))
    if outputs:
        return outputs
    profiles = list_locations()
    if profiles and get_active_location() == profiles[0]:
        return load_layout(legacy_layout_key(tv))
    return None


def has_saved_layout(tv: KScreenOutput) -> bool:
    return _find_outputs(tv) is not None


def load_all_layouts() -> dict:
    try:
        data = json.loads(LAYOUTS_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def load_layout(key: str) -> dict | None:
    """{kimenet_neve: {"x", "y", "w", "h"}} vagy None, ha nincs mentve."""
    entry = load_all_layouts().get(key)
    if not isinstance(entry, dict):
        return None
    outputs = entry.get("outputs")
    return outputs if isinstance(outputs, dict) and outputs else None


def normalize(outputs: dict) -> dict:
    """Eltolja az elrendezést, hogy a bal felső sarok (0, 0) legyen."""
    min_x = min(o["x"] for o in outputs.values())
    min_y = min(o["y"] for o in outputs.values())
    return {
        name: {"x": o["x"] - min_x, "y": o["y"] - min_y, "w": o["w"], "h": o["h"]}
        for name, o in outputs.items()
    }


def save_layout(key: str, outputs: dict, label: str = "") -> None:
    layouts = load_all_layouts()
    layouts[key] = {"label": label or key, "outputs": normalize(outputs)}
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = LAYOUTS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(layouts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(LAYOUTS_PATH)


def delete_layout(key: str) -> bool:
    layouts = load_all_layouts()
    if key not in layouts:
        return False
    del layouts[key]
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    tmp = LAYOUTS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(layouts, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(LAYOUTS_PATH)
    return True


def default_positions(laptop_size, tv_size) -> dict:
    """Alapértelmezett elrendezés: TV felül, laptop alatta középen."""
    tv_w, tv_h = tv_size
    laptop_w, _ = laptop_size
    return {"tv": (0, 0), "laptop": ((tv_w - laptop_w) // 2, tv_h)}


# A TV helye a laptophoz képest (a helyszín beállítása, TV-típustól független).
DIRECTIONS = {
    "up": "Felül",
    "right": "Jobbra",
    "left": "Balra",
    "down": "Alul",
}


def directional_positions(direction: str, laptop_size, tv_size) -> dict | None:
    """
    {"tv": (x, y), "laptop": (x, y)} a TV megadott helyzetéhez a laptophoz
    képest; a két kijelző éle összeér, a kisebbik a nagyobbhoz képest
    középre igazítva. A méretek logikai (skálázás utáni) pixelek.
    Ismeretlen irány (pl. "auto") esetén None.
    """
    if direction not in DIRECTIONS:
        return None
    lw, lh = laptop_size
    tw, th = tv_size
    if direction in ("up", "down"):
        dx = (lw - tw) // 2  # a TV x-eltolása a laptophoz képest
        tv = (dx, -th if direction == "up" else lh)
    else:
        dy = (lh - th) // 2
        tv = (-tw if direction == "left" else lw, dy)
    laptop = (0, 0)
    min_x = min(laptop[0], tv[0])
    min_y = min(laptop[1], tv[1])
    return {
        "tv": (tv[0] - min_x, tv[1] - min_y),
        "laptop": (laptop[0] - min_x, laptop[1] - min_y),
    }


def _infer_direction(saved_laptop: dict, saved_tv: dict) -> str:
    """A mentett pozíciókból: hol van a TV a laptophoz képest (up/down/left/right)."""
    dx = (saved_tv["x"] + saved_tv["w"] / 2) - (saved_laptop["x"] + saved_laptop["w"] / 2)
    dy = (saved_tv["y"] + saved_tv["h"] / 2) - (saved_laptop["y"] + saved_laptop["h"] / 2)
    if abs(dy) >= abs(dx):
        return "down" if dy > 0 else "up"
    return "right" if dx > 0 else "left"


def saved_positions(laptop: KScreenOutput, tv: KScreenOutput, target_sizes: dict) -> dict | None:
    """
    Az aktív profil mentett elrendezésének pozíciói {kimenet_neve: (x, y)}
    formában — vagy None, ha nincs mentve. Ha a mentés más felbontású
    kijelzőkhöz készült, a mentett irányt megtartva az AKTUÁLIS méretekből
    számolja újra (a régi pozíciók átfedést/rést okoznának).
    """
    saved = _find_outputs(tv)
    if not saved:
        return None
    entries = {}
    for output in (laptop, tv):
        entry = saved.get(output.name)
        if not entry:
            return None
        entries[output.name] = entry

    if all((entries[o.name].get("w"), entries[o.name].get("h")) == tuple(target_sizes[o.name]) for o in (laptop, tv)):
        return {o.name: (int(entries[o.name]["x"]), int(entries[o.name]["y"])) for o in (laptop, tv)}

    direction = _infer_direction(entries[laptop.name], entries[tv.name])
    fixed = directional_positions(direction, target_sizes[laptop.name], target_sizes[tv.name])
    return {laptop.name: fixed["laptop"], tv.name: fixed["tv"]}
