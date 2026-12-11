# -*- coding: utf-8 -*-
"""
HDMI-hangkimenet őr: Film / sorozat módba váltáskor szól (vagy beállítás
szerint magától intézkedik), ha egy program — jellemzően az EasyEffects vagy
a FluidSynth — foglalja a HDMI hangkimenetet, mert akkor az `ao=alsa` módban
közvetlenül nyitó mpv hang nélkül marad ("Device or resource busy").

- Film / sorozat mód: a foglalók megkeresése (audio_busy.find_hdmi_holders),
  majd a beállítás (FILM_HDMI_GUARD) szerint kérdés, automatikus bezárás vagy
  semmi.
- Az itt bezárt, visszaindítandó programokat (RESTORABLE_NAMES, pl. az
  EasyEffects-et a zenehallgatáshoz) egy állapotfájl jegyzi; Laptop módba
  visszaváltáskor ugyanazzal a paranccsal újraindulnak. Amit a felhasználó
  maga állított le, azt nem indítjuk el helyette.
- A FluidSynth-et (systemd user unit) `systemctl --user stop` állítja le, és
  nem indul vissza.

Qt-független: a GUI (main_window.py) a kérdést saját ablakkal teszi fel, a
headless CLI pedig egy leválasztott `--film-audio-check` folyamatot indít,
hogy a hívó (pl. a plasmoid) ne várakozzon.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from .audio_busy import close_holder, find_hdmi_holders
from .config import DRY_RUN, STATE_DIR
from .log_utils import log
from .notifications import notify
from .profiles import PROFILE_ALL, PROFILE_LAPTOP
from .settings import (
    FILM_HDMI_GUARD,
    GUARD_CLOSE,
    GUARD_OFF,
    get_setting,
)

# Ezeket Film módban bezárva megjegyezzük, és Laptop módban visszaindítjuk.
# (/proc/<pid>/comm szerinti nevek, kisbetűvel.)
RESTORABLE_NAMES = frozenset({"easyeffects"})

# Az itt bezárt, visszaindítandó programok: [{"name", "argv", "cwd"}, ...]
CLOSED_APPS_PATH = STATE_DIR / "film_closed_apps.json"

# Profilváltás után a hangkimenet-váltásra a programok (pl. az EasyEffects,
# ami az alapértelmezett kimenetet követi) csak késve kapcsolódnak át.
SETTLE_SECONDS = 2.0

# A kérdőablak válaszai.
ANSWER_CLOSE = "close"
ANSWER_ALWAYS = "always"
ANSWER_KEEP = "keep"

MAIN_PY = Path(__file__).resolve().parent.parent / "main.py"


# --------------------------------------------------------------------------- #
# Segédek
# --------------------------------------------------------------------------- #

def _comm(pid) -> str:
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except (OSError, TypeError):
        return ""


def _cmdline(pid) -> list[str]:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except (OSError, TypeError):
        return []
    return [part.decode(errors="replace") for part in raw.split(b"\0") if part]


def _cwd(pid) -> str | None:
    try:
        return os.readlink(f"/proc/{pid}/cwd")
    except (OSError, TypeError):
        return None


def _is_restorable(holder) -> bool:
    return _comm(holder.get("pid")).lower() in RESTORABLE_NAMES


def _running_names() -> set[str]:
    names = set()
    for proc in Path("/proc").iterdir():
        if proc.name.isdigit():
            name = _comm(proc.name).lower()
            if name:
                names.add(name)
    return names


def spawn_detached(argv: list[str], logf=None, cwd: str | None = None,
                   honor_dry: bool = True) -> bool:
    """
    Program indítása a monitor-config folyamatától független háttérfolyamatként.
    Ha elérhető, saját systemd scope-ba kerül: így akkor sem áll le, ha a hívó
    (pl. a plasmoid, vagyis a plasmashell) cgroup-ja megszűnik (lásd
    plasma_utils.restart_plasmashell_detached).
    """
    if DRY_RUN and honor_dry:
        log(logf, "[DRY] would spawn:", " ".join(argv))
        return True
    full = list(argv)
    if shutil.which("systemd-run"):
        full = ["systemd-run", "--user", "--scope", "--collect", "--quiet", *argv]
    try:
        subprocess.Popen(
            full,
            cwd=cwd if cwd and os.path.isdir(cwd) else None,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
        log(logf, "[GUARD] elindítva:", " ".join(argv))
        return True
    except OSError as e:
        log(logf, f"[GUARD] indítás sikertelen ({argv[0]}): {e!r}")
        return False


# --------------------------------------------------------------------------- #
# Állapotfájl (bezárt, visszaindítandó programok)
# --------------------------------------------------------------------------- #

def _load_closed() -> list[dict]:
    try:
        data = json.loads(CLOSED_APPS_PATH.read_text(encoding="utf-8"))
        return [d for d in data if isinstance(d, dict) and d.get("argv")] if isinstance(data, list) else []
    except (OSError, ValueError):
        return []


def _save_closed(entries: list[dict]) -> None:
    if not entries:
        CLOSED_APPS_PATH.unlink(missing_ok=True)
        return
    tmp = CLOSED_APPS_PATH.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    tmp.replace(CLOSED_APPS_PATH)


def _remember(holder) -> None:
    pid = holder.get("pid")
    argv = _cmdline(pid)
    if not argv:
        return
    name = _comm(pid).lower()
    entries = [e for e in _load_closed() if e.get("name") != name]
    entries.append({"name": name, "argv": argv, "cwd": _cwd(pid)})
    _save_closed(entries)


# --------------------------------------------------------------------------- #
# Foglalók keresése és bezárása
# --------------------------------------------------------------------------- #

def closable_holders(logf=None, settle: float = SETTLE_SECONDS) -> list[dict]:
    """A HDMI hangkimenetet foglaló, innen bezárható programok. Előtte
    `settle` másodpercet vár, hogy a hangkimenet-váltás után a programok
    átkapcsolódjanak az új kimenetre."""
    if settle > 0:
        time.sleep(settle)
    return [h for h in find_hdmi_holders(logf) if not h.get("protected") and h.get("pid")]


def _quit_easyeffects(holder, logf) -> tuple[bool, str]:
    """Az EasyEffects saját kilépése (`easyeffects -q`), ami a háttér-
    szolgáltatás módban futó példányt is rendben leállítja; ha nem sikerül,
    a szokásos SIGTERM-es bezárás jön."""
    pid = holder["pid"]
    if shutil.which("easyeffects"):
        try:
            subprocess.run(["easyeffects", "-q"], timeout=5,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired) as e:
            log(logf, f"[GUARD] 'easyeffects -q' hiba: {e!r}")
        deadline = time.monotonic() + 3
        while time.monotonic() < deadline:
            if not Path(f"/proc/{pid}").exists():
                log(logf, f"[GUARD] EasyEffects (pid {pid}) kilépett.")
                return True, f"{holder['name']} bezárva."
            time.sleep(0.1)
    return close_holder(holder, logf)


def close_holders(holders: list[dict], logf=None) -> tuple[list[str], list[str]]:
    """
    A foglalók bezárása; a visszaindítandókat (EasyEffects) előtte megjegyzi.
    Visszatér: (bezárt programok nevei, hibaüzenetek).
    """
    closed, errors = [], []
    for holder in holders:
        if DRY_RUN:
            log(logf, f"[DRY] would close: {holder['name']} (pid {holder['pid']})")
            closed.append(holder["name"])
            continue
        restorable = _is_restorable(holder)
        if restorable:
            _remember(holder)
            ok, message = _quit_easyeffects(holder, logf)
        else:
            ok, message = close_holder(holder, logf)
        if ok:
            closed.append(holder["name"])
        else:
            errors.append(message)
            if restorable:
                # Nem állt le: nincs mit visszaindítani.
                name = _comm(holder["pid"]).lower()
                _save_closed([e for e in _load_closed() if e.get("name") != name])
    return closed, errors


def restore_closed_apps(logf=None) -> list[str]:
    """A Film módban bezárt, visszaindítandó programok újraindítása (a már
    futókat kihagyja). Visszatér: az elindított programok nevei."""
    entries = _load_closed()
    if not entries:
        return []
    running = _running_names()
    started = []
    for entry in entries:
        name = entry.get("name", "")
        if name in running:
            log(logf, f"[GUARD] {name} már fut, nem indítjuk újra.")
            continue
        if spawn_detached(entry["argv"], logf, entry.get("cwd")):
            started.append(name)
    if not DRY_RUN:
        _save_closed([])
    return started


def _summary(holders: list[dict]) -> str:
    return ", ".join(f"{h['name']} ({', '.join(h['sinks'])})" for h in holders)


def handle_film_holders(holders: list[dict], answer: str, logf=None) -> None:
    """A kérdés (vagy az automatikus mód) válaszának végrehajtása."""
    from .settings import set_setting

    if answer == ANSWER_ALWAYS:
        set_setting(FILM_HDMI_GUARD, GUARD_CLOSE)
        log(logf, "[GUARD] beállítás: Film módban mindig bezárja a foglalókat")
    if answer not in (ANSWER_CLOSE, ANSWER_ALWAYS):
        log(logf, "[GUARD] a foglalók maradnak (felhasználói döntés)")
        return

    closed, errors = close_holders(holders, logf)
    if closed:
        restore = [n for n in closed if n.lower() in RESTORABLE_NAMES]
        body = "Bezárva: " + ", ".join(closed) + "."
        if restore:
            body += " Laptop módba váltáskor az EasyEffects visszaindul."
        notify("HDMI hangkimenet felszabadítva", body, "normal", 6000, logf)
    if errors:
        notify("HDMI hangkimenet foglalt maradt", "\n".join(errors), "critical", 10000, logf)


# --------------------------------------------------------------------------- #
# Profilváltás utáni belépési pontok
# --------------------------------------------------------------------------- #

def run_film_check(ask, logf=None) -> None:
    """
    Film / sorozat mód utáni ellenőrzés. `ask(holders) -> válasz` teszi fel a
    kérdést (ANSWER_CLOSE / ANSWER_ALWAYS / ANSWER_KEEP); csak "ask" módban hívódik.
    Sosem dob kivételt.
    """
    try:
        mode = get_setting(FILM_HDMI_GUARD)
        if mode == GUARD_OFF:
            log(logf, "[GUARD] Film mód: HDMI-ellenőrzés kikapcsolva (Beállítások)")
            return
        holders = closable_holders(logf)
        if not holders:
            log(logf, "[GUARD] Film mód: nincs bezárandó HDMI-foglaló")
            return
        log(logf, f"[GUARD] Film mód: foglalók: {_summary(holders)} (mód: {mode})")
        answer = ANSWER_CLOSE if mode == GUARD_CLOSE else ask(holders)
        handle_film_holders(holders, answer, logf)
    except Exception as e:
        log(logf, "[GUARD] kivétel a Film módos ellenőrzésben:", repr(e))


def run_laptop_restore(logf=None) -> None:
    """Laptop mód utáni visszaindítás. Sosem dob kivételt."""
    try:
        started = restore_closed_apps(logf)
        if started:
            notify(
                "Hang visszaállítva",
                "Újraindítva: " + ", ".join(started) + ".",
                "normal",
                4000,
                logf,
            )
    except Exception as e:
        log(logf, "[GUARD] kivétel a visszaindításban:", repr(e))


def after_profile_applied_headless(profile_name: str, logf=None) -> None:
    """
    A CLI (pl. plasmoid) profilváltása után: Laptop módban azonnal visszaindít,
    Film módban egy leválasztott `--film-audio-check` folyamatot indít (az vár,
    ellenőriz és szükség esetén kérdez), hogy a hívónak ne kelljen várnia.
    """
    if profile_name == PROFILE_LAPTOP:
        run_laptop_restore(logf)
    elif profile_name == PROFILE_ALL and get_setting(FILM_HDMI_GUARD) != GUARD_OFF:
        # Dry-run alatt is elindul (--dry-jal), mert a bezárás maga is
        # DRY-tudatos — így a tesztmódban is látszik, mit tenne.
        argv = [sys.executable, str(MAIN_PY), "--film-audio-check"]
        if DRY_RUN:
            argv.append("--dry")
        spawn_detached(argv, logf, honor_dry=False)


def check_audio_cli() -> int:
    """`monitor-config --check-audio`: kiírja, ki foglalja a HDMI hangkimenetet.
    Az első sor rövid összefoglaló (az mpv-s figyelmeztető szkript ezt mutatja).
    Kilépőkód: 0 = szabad, 2 = foglalt."""
    holders = find_hdmi_holders()
    if not holders:
        print("A HDMI hangkimenet szabad.")
        return 0
    names = ", ".join(dict.fromkeys(h["name"] for h in holders))
    print(f"A HDMI hangkimenetet foglalja: {names}")
    for h in holders:
        pid = f" (pid {h['pid']})" if h.get("pid") else ""
        how = ", közvetlenül (ALSA)" if h.get("direct") else ""
        print(f"  {h['name']}{pid} → {', '.join(h['sinks'])}{how}")
    return 2
