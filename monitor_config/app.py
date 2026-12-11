#!/usr/bin/python3
# -*- coding: utf-8 -*-
#########  2026.09.18 ##########

"""
Kijelző-profilváltás logikája (KScreen/kscreen-doctor alapon).

Ez a modul szándékosan NEM függ Qt-től (sem PyQt5-től, sem PySide6-tól) —
a GUI (main_window.py) és a headless CLI (cli.py) is ezt a modult hívja.
Ez teszi lehetővé, hogy a GUI-t PySide6-ra váltsuk anélkül, hogy a
profilváltás logikájához hozzá kellene nyúlni.

 Ha Waylandot is szeretnél használni, ezt javítsd!!!:

  if p.returncode == 0:
 if not is_wayland():
       ...
        p = subprocess.run(...)

"""

import json
import re
import os
import subprocess

from .log_utils import log
from .command_utils import run_cmd
from .config import DRY_RUN
from .kscreen_input import (
    KScreenOutput,
    get_saved_kscreen_state,
    parse_kscreen_text,
)
from .settings import TV_DIRECTION, USE_SOUNDBAR, get_setting
from .layouts import directional_positions, saved_positions
from .profiles import (
    INACTIVE_PROFILES,
    KSCREEN_PROFILES,
    PROFILE_ALL,
    PROFILE_LAPTOP,
    PROFILE_LAPTOP_SOUNDBAR,
)


def _mode_resolution(token: str) -> tuple[int, int]:
    match = re.match(r"(\d+)x(\d+)@", token)
    if not match:
        return (0, 0)
    return (int(match.group(1)), int(match.group(2)))


def _max_mode_area(output: KScreenOutput) -> int:
    areas = [w * h for w, h in (_mode_resolution(mode.token) for mode in output.modes)]
    return max(areas) if areas else 0


def _pick_target_mode(output: KScreenOutput) -> tuple[str, int, int]:
    """A kimenet célmódja: a jelenleg aktív, majd a preferált mód, a felbontásával együtt."""
    wanted_token = output.active_mode or output.preferred_mode
    mode = None
    if wanted_token:
        mode = next((m for m in output.modes if m.token == wanted_token), None)
    if mode is None:
        mode = next((m for m in output.modes if m.preferred), None)
    if mode is None and output.modes:
        mode = output.modes[0]
    if mode is None:
        raise RuntimeError(f"Nincs elérhető mód ehhez: {output.name}")
    width, height = _mode_resolution(mode.token)
    return mode.mode_id, width, height


def _logical_size(output: KScreenOutput, width: int, height: int) -> tuple[int, int]:
    """A kimenet logikai (skálázás utáni) mérete — a KScreen pozíciói ebben számolnak."""
    scale = output.scale or 1.0
    return round(width / scale), round(height / scale)


def classify_live_outputs(live_state):
    """
    A laptop/tv/soundbar szerepeket a JELENLEG ÉLŐ KScreen állapotból azonosítja,
    a kimenetek maximálisan elérhető felbontása alapján — nem a kimenet nevéből
    és nem egy korábban mentett fájlból. Így akkor is helyesen működik, ha a
    kimenetek neve/sorrendje időközben megváltozik (pl. újracsatlakoztatás után).

    A laptop mindig az egyetlen csatlakoztatott "Panel" típusú kimenet.
    A külső kimenetek közül a nagyobb elérhető felbontású a TV, a kisebb a
    Soundbar (a soundbar egy hangroutáshoz használt ál-kijelző, jellemzően
    nem nagyobb Full HD-nél).

    None-nal tér vissza, ha a laptop kijelző nem azonosítható egyértelműen
    (ekkor a hívó a mentett fájlra eshet vissza).
    """
    connected = [output for output in live_state.outputs.values() if output.connected]
    panels = [output for output in connected if output.is_panel]
    if len(panels) != 1:
        return None

    laptop = panels[0]
    external = [output for output in connected if not output.is_panel]
    ranked = sorted(external, key=_max_mode_area, reverse=True)

    if not get_setting(USE_SOUNDBAR):
        # Soundbar-keresés kikapcsolva: a legnagyobb felbontású külső
        # kimenet a TV, soundbar nincs (a többi külső kimenet kikapcsol).
        tv = ranked[0] if ranked else None
        return laptop, tv, None, connected

    tv = ranked[0] if len(ranked) >= 2 else None
    soundbar = ranked[1] if len(ranked) >= 2 else (ranked[0] if len(ranked) == 1 else None)

    return laptop, tv, soundbar, connected


def live_detection_available(logf=None) -> bool:
    """Igaz, ha a profilgombok élőben (mentett fájl nélkül) is használhatók."""
    rc, live_text, _err = run_cmd("kscreen-doctor -o", logf)
    if rc != 0:
        return False
    return classify_live_outputs(parse_kscreen_text(live_text)) is not None


def _classify_saved_outputs():
    state = get_saved_kscreen_state()
    connected = [output for output in state.outputs.values() if output.connected]
    panels = [output for output in connected if output.is_panel]
    if len(panels) != 1:
        raise RuntimeError("A mentett fájlban pontosan egy Panel típusú kijelző szükséges.")

    laptop = panels[0]
    external = [output for output in connected if not output.is_panel]
    ranked = sorted(
        external,
        key=lambda output: output.geometry_size[0] * output.geometry_size[1],
        reverse=True,
    )
    tv = ranked[0] if ranked else None
    soundbar = ranked[1] if len(ranked) > 1 and get_setting(USE_SOUNDBAR) else None
    return laptop, tv, soundbar, connected


def replication_sources(logf=None) -> dict[str, int]:
    """
    Kimenetnév -> replicationSource (a tükrözött kimenet azonosítója, 0 = nem
    tükör) a `kscreen-doctor -j` szerint. Hiba esetén üres szótár.

    A szöveges `kscreen-doctor -o` nem mutatja a tükrözést, ezért kell a JSON.
    A teljes JSON-t (módlisták) szándékosan nem naplózzuk, csak az eredményt.
    """
    try:
        res = subprocess.run(["kscreen-doctor", "-j"], capture_output=True, text=True, timeout=10)
        data = json.loads(res.stdout) if res.returncode == 0 else {}
    except (OSError, subprocess.TimeoutExpired, ValueError) as e:
        log(logf, f"[KSCREEN] 'kscreen-doctor -j' sikertelen: {e!r}")
        return {}
    sources = {
        str(o.get("name")): int(o.get("replicationSource") or 0)
        for o in data.get("outputs", [])
        if isinstance(o, dict)
    }
    log(logf, f"[KSCREEN] replicationSource: {sources}")
    return sources


def is_wayland_session() -> bool:
    return (
        os.environ.get("XDG_SESSION_TYPE", "").lower() == "wayland"
        or bool(os.environ.get("WAYLAND_DISPLAY"))
    )



def build_kscreen_command(profile_name: str, logf=None) -> tuple[str | None, str]:
    if profile_name not in KSCREEN_PROFILES:
        raise RuntimeError(f"Ismeretlen profil: {profile_name}")
    if profile_name in INACTIVE_PROFILES:
        raise RuntimeError(INACTIVE_PROFILES[profile_name])

    rc, live_text, err = run_cmd("kscreen-doctor -o", logf)
    if rc != 0:
        raise RuntimeError(err.strip() or "A kscreen-doctor -o lekérdezés sikertelen.")

    live_state = parse_kscreen_text(live_text)

    # Elsődlegesen élőben azonosítjuk, melyik kimeneten milyen eszköz van
    # (max. felbontás alapján). A mentett kscreen-input.txt csak akkor kell,
    # ha ez az élő azonosítás nem egyértelmű (pl. a laptop-panel nem
    # ismerhető fel) — így a kézi/mentett-fájlos beállítás opcióként megmarad.
    classification = classify_live_outputs(live_state)
    if classification is not None:
        if logf:
            log(logf, "[KSCREEN-CLASSIFY] szerepek forrása: élő állapot (max. felbontás)")
        laptop, tv, soundbar, connected = classification
    else:
        if logf:
            log(logf, "[KSCREEN-CLASSIFY] élő azonosítás nem egyértelmű, mentett fájl (kscreen-input.txt) alapján")
        saved_laptop, saved_tv, saved_soundbar, _saved_connected = _classify_saved_outputs()
        laptop = live_state.outputs.get(saved_laptop.name)
        tv = live_state.outputs.get(saved_tv.name) if saved_tv else None
        soundbar = live_state.outputs.get(saved_soundbar.name) if saved_soundbar else None
        connected = [output for output in live_state.outputs.values() if output.connected]
        if laptop is None:
            raise RuntimeError(
                f"A mentett fájl szerinti laptop-kijelző ({saved_laptop.name}) jelenleg nincs csatlakoztatva."
            )

    if profile_name == PROFILE_LAPTOP:
        # A soundbar kimenete (ha van) bekapcsolva marad, lásd profiles.py.
        enabled = [laptop, soundbar] if soundbar is not None else [laptop]
    elif profile_name == PROFILE_LAPTOP_SOUNDBAR:
        if soundbar is None:
            raise RuntimeError("Nem található külön Soundbar-kimenet.")
        enabled = [laptop, soundbar]
    else:
        if tv is None:
            raise RuntimeError("Nem található TV-kimenet (csak a laptop kijelzője csatlakozik).")
        if soundbar is None and get_setting(USE_SOUNDBAR):
            raise RuntimeError("Nem található külön TV- és Soundbar-kimenet.")
        enabled = [laptop, tv] + ([soundbar] if soundbar is not None else [])

    # A célmódokat (és azok WxH felbontását) még a pozíciószámítás előtt
    # meghatározzuk — a pozíciók a TÉNYLEGES célfelbontásból számolnak,
    # nem egy esetleg elavult/letiltott Geometry mezőből.
    target_modes = {output.name: _pick_target_mode(output) for output in enabled}

    if profile_name == PROFILE_LAPTOP:
        positions = {laptop.name: (0, 0)}
        if soundbar is not None:
            # A soundbar (ál-kijelző, csak audio-útvonalhoz kell) a laptopra
            # pozícionálva, hogy ne legyen mellette láthatatlan asztalterület.
            positions[soundbar.name] = (0, 0)
    elif profile_name == PROFILE_LAPTOP_SOUNDBAR:
        _, laptop_w, _ = target_modes[laptop.name]
        positions = {
            laptop.name: (0, 0),
            soundbar.name: (laptop_w, 0),
        }
    else:
        _, tv_w, tv_h = target_modes[tv.name]
        _, laptop_w, laptop_h = target_modes[laptop.name]
        # A KScreen pozíciói logikai (skálázás utáni) méretben számolnak.
        tv_w, tv_h = _logical_size(tv, tv_w, tv_h)
        laptop_w, laptop_h = _logical_size(laptop, laptop_w, laptop_h)
        laptop_pos = ((tv_w - laptop_w) // 2, tv_h)
        tv_pos = (0, 0)

        # Ha a "Kijelzők elrendezése" ablakban mentve van elrendezés ehhez a
        # TV-hez, az felülírja az alapértelmezettet (TV felül, laptop alatta).
        # Az aktív profil rögzített iránya (Beállítások → Elrendezés) az
        # elsődleges: TV-típustól független, így bármelyik profil bárhol
        # kipróbálható. "auto" esetén a TV-nként mentett elrendezés él.
        direction = get_setting(TV_DIRECTION)
        fixed = directional_positions(direction, (laptop_w, laptop_h), (tv_w, tv_h))
        saved = None
        if fixed is None:
            saved = saved_positions(
                laptop,
                tv,
                {laptop.name: (laptop_w, laptop_h), tv.name: (tv_w, tv_h)},
            )
        if fixed is not None:
            if logf:
                log(logf, f"[LAYOUT] profil szerinti irány: {direction} -> {fixed}")
            tv_pos = fixed["tv"]
            laptop_pos = fixed["laptop"]
        elif saved is not None:
            if logf:
                log(logf, f"[LAYOUT] mentett elrendezés használva: {saved}")
            tv_pos = saved[tv.name]
            laptop_pos = saved[laptop.name]
        elif logf:
            log(logf, "[LAYOUT] nincs (érvényes) mentett elrendezés, alapértelmezett: TV felül, laptop alatta")

        # A soundbar (ál-kijelző, csak audio-útvonalhoz kell) a laptopra
        # pozícionálva — a pontos hely vizuálisan nem számít.
        positions = {
            tv.name: tv_pos,
            laptop.name: laptop_pos,
        }
        if soundbar is not None:
            positions[soundbar.name] = laptop_pos

    enabled_names = {output.name for output in enabled}

    # A külső (nem laptop) kimenetek időnként "enabled" állapotban ragadnak
    # a KScreen/RandR nézetében, miközben a fizikai link (kép/hang) valójában
    # lefagyott vagy a HDMI-kézfogás nem jött létre (LOQ-on NVIDIA PRIME
    # mögött, ThinkPadon a Soundbar HDMI/eARC kézfogásánál tapasztalva). Egy egyszerű "enable" ilyenkor nem
    # kényszerít ki valódi újra-linkelést, mert a cél-állapot a RandR
    # szemében nem változik. Ezért ezeket a kimeneteket minden alkalmazás
    # előtt explicit le- majd felkapcsoljuk (lásd apply_profile).
    #
    # A reset viszont maga is újra-tréningelteti a linket, ami szintén
    # beragadhat — ezért csak akkor fut, ha ugyanazt a felállást alkalmazzuk
    # újra (ez a "javító" újraalkalmazás). Profilok közti váltáskor a már
    # bekapcsolt kimenetekhez (pl. a mindig aktív soundbarhoz) nem nyúlunk.
    currently_enabled = {output.name for output in connected if output.enabled}
    reapply = currently_enabled == {output.name for output in enabled}
    reset_parts = ["kscreen-doctor"]
    for output in enabled:
        if reapply and output.name != laptop.name:
            reset_parts.append(f"output.{output.output_id}.disable")
    reset_command = " ".join(reset_parts) if len(reset_parts) > 1 else None

    parts = ["kscreen-doctor"]

    # Wayland: a már bekapcsolt Soundbar-ághoz csak akkor nem nyúlunk, ha az
    # TÉNYLEG a laptop-kijelző tükre (a Rendszerbeállításokban beállított
    # replika): azt a pozíció/mód újraküldése elrontaná, és a Plasma 6.3
    # kscreen-doctor-ja még nem tud "mirror"-t (az csak 6.6-tól van).
    # Ha nem tükör, önálló, láthatatlan asztalterület: ha a helyén hagynánk,
    # a laptop elmozdulása után (pl. Film → Laptop mód) leszakadna róla, és
    # az egér, illetve az oda nyíló ablakok "eltűnnének" — ez fagyásnak
    # látszott. Ilyenkor a laptopra pozícionáljuk, mint a többi kimenetet.
    # Kivétel a javító újraalkalmazás: ott a reset épp lekapcsolta.
    keep_soundbar_replica = False
    if is_wayland_session() and soundbar is not None and soundbar.enabled and not reapply:
        source = replication_sources(logf).get(soundbar.name, 0)
        keep_soundbar_replica = bool(source) and str(source) == str(laptop.output_id)
        if not keep_soundbar_replica and logf:
            log(logf, f"[KSCREEN] Wayland: {soundbar.name} (Soundbar) nem a laptop tükre "
                      f"(replicationSource={source}), a laptopra pozícionáljuk")

    for output in enabled:
        if keep_soundbar_replica and output.name == soundbar.name:
            if logf:
                log(logf, f"[KSCREEN] Wayland: {output.name} (Soundbar) a laptop tükre, nem nyúlunk hozzá (replika marad)")
            continue


        mode_id, _, _ = target_modes[output.name]
        x, y = positions[output.name]
        parts.extend(
            [
                f"output.{output.output_id}.enable",
                f"output.{output.output_id}.mode.{mode_id}",
                f"output.{output.output_id}.position.{x},{y}",
            ]
        )
        if output.name == laptop.name:
            parts.append(f"output.{output.output_id}.primary")

    for output in connected:
        if output.name in enabled_names:
            continue
        parts.append(f"output.{output.output_id}.disable")

    return reset_command, " ".join(parts)


def wl_connected_outputs(f=None):
    """
    Wayland/KDE alatt visszaadja a csatlakoztatott kimenetek LOGIKAI neveit set-ként.
    Példa: {'eDP-1', 'HDMI-A-1', 'DP-2'}
    """
    pairs, _ = parse_outputs(f)
    connected = set()

    for oid, name in pairs:
        try:
            if output_connected(oid, f):
                connected.add(name)
        except Exception:
            pass

    return connected


# Wayland segédek
_MODE_RE = re.compile(r"(\d{3,4}x\d{3,4}@\d+(?:\.\d+)?)")


def is_wayland() -> bool:
    return False    # False = Nincs Wayland működés

def has_kscreen_doctor(f=None) -> bool:
    rc, _, _ = run_cmd("command -v kscreen-doctor", f)
    return rc == 0

def ksd(*parts: str) -> str:
    return "kscreen-doctor " + " ".join(parts)

def parse_outputs(f=None):
    """Visszaad [(id, name)] a kscreen-doctor -o kimenetből (ANSI nélkül)."""
    rc, out, err = run_cmd("kscreen-doctor -o", f)
    if rc != 0:
        raise RuntimeError(f"Nem sikerült lekérni a kimeneteket: {err.strip() or 'ismeretlen hiba'}")
    pairs = []
    for m in re.finditer(r"^\s*Output:\s+(\d+)\s+(\S+)", out, re.MULTILINE):
        pairs.append((m.group(1), m.group(2)))
    return pairs, out

def resolve_output_id(name: str, f=None) -> str:
    pairs, out = parse_outputs(f)
    for oid, n in pairs:
        if n == name:
            return oid
    lname = name.lower()
    for oid, n in pairs:
        if n.lower() == lname:
            return oid
    for oid, n in pairs:
        if lname in n.lower():
            return oid
    available = ", ".join(f"{n}(id={oid})" for oid, n in pairs) or "nincs kimenet"
    raise RuntimeError(f"Nem találom az '{name}' kimenetet. Elérhetők: {available}\n\n--RAW(clean)--\n{out}")

def output_connected(output_id: str, f=None) -> bool:
    rc, out, _ = run_cmd("kscreen-doctor -o", f)
    if rc != 0:
        return False
    block = re.search(rf"(?s)^Output:\s+{re.escape(output_id)}\s+.*?(?=^Output:|\Z)", out, re.MULTILINE)
    return bool(block and ("connected" in block.group(0)))

def detect_mode_token_by_res(output_id: str, wanted_res: str, f=None) -> str:
    """Teljes mód string (pl. '1920x1200@60') az adott Output ID-hoz. A preferred ('*!') előnyt élvez."""
    rc, out, _ = run_cmd("kscreen-doctor -o", f)
    if rc != 0:
        raise RuntimeError("Nem tudtam lekérni a módlistát (kscreen-doctor -o).")
    block = re.search(rf"(?s)^Output:\s+{re.escape(output_id)}\s+.*?(?=^Output:|\Z)", out, re.MULTILINE)
    if not block:
        raise RuntimeError(f"Nem találom az Output: {output_id} blokkot.")
    cands = []
    for line in block.group(0).splitlines():
        if wanted_res in line:
            m = _MODE_RE.search(line)
            if m:
                tok = m.group(1)
                preferred = (("preferred" in line.lower()) or ("*!" in line) or ("*" in line))
                cands.append((preferred, tok))
    if not cands:
        raise RuntimeError(f"Nincs '{wanted_res}@..' mód az Output {output_id}-on.\nBlokk:\n{block.group(0)}")
    cands.sort(key=lambda x: (not x[0], x[1]))
    return cands[0][1]

# A parancssorozatok végrehajtása
def run_sequence(cmds, logf):
    # DRY mód: csak logolunk
    if DRY_RUN:
        for c in cmds:
            log(logf, "[DRY] would run:", c)
        return True, "OK (dry-run)"

    # Éles mód: első hibánál megáll
    for c in cmds:
        rc, out, err = run_cmd(c, logf)
        if rc != 0:
            try:
                _, dump, _ = run_cmd("kscreen-doctor -o", logf)
                log(logf, "--- kscreen-doctor -o dump ---\n" + dump.rstrip())
            except Exception:
                pass
            return False, (out + err).strip() or f"Hiba (rc={rc})"

    return True, "OK"
