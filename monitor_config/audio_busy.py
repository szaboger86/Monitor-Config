# -*- coding: utf-8 -*-
"""
Hangkimenet-foglaltság: ki tartja nyitva a HDMI hangeszközt?

Az mpv `ao=alsa` módban közvetlenül nyitja meg a HDMI-eszközt (ez kell az
AC3/EAC3 passthrough-hoz). Ha viszont addig a PipeWire-on át valamelyik
program (pl. EasyEffects, FluidSynth) használja ugyanazt a kimenetet, az
eszköz foglalt, és az mpv hang nélkül marad ("Device or resource busy").

Ez a modul a `pw-dump` kimenetéből megkeresi, mely programok kapcsolódnak
a futó HDMI-sinkekre, és be is tudja zárni őket. Qt-független.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import signal
import subprocess
import time
from pathlib import Path

from .audio_switch import _alsa_device_names
from .command_utils import run_cmd
from .log_utils import log

# Ezeket sosem ajánljuk fel bezárásra: a hang- és asztali környezet
# alapfolyamatai, a lejátszó maga és ez a program. (A /proc/<pid>/comm
# neve legfeljebb 15 karakter.)
PROTECTED_NAMES = frozenset({
    "pipewire", "pipewire-pulse", "wireplumber", "plasmashell",
    "kwin_wayland", "kwin_x11", "kded6", "systemd", "mpv",
    "monitor-config", "python", "python3",
})

# A sink akkor tart nyitva hardvereszközt, ha fut, vagy épp csak tétlen
# (a PipeWire a tétlen sinket néhány másodperc után függeszti fel).
_ACTIVE_STATES = ("running", "idle")

# Ha az ALSA-eszköz tulajdonosa ezek egyike, a PipeWire tartja nyitva
# (a mögötte lévő programokat a pw-dump kapcsolatai adják meg).
_PIPEWIRE_NAMES = frozenset({"pipewire", "pipewire-pulse", "wireplumber"})


def _pw_dump():
    try:
        res = subprocess.run(["pw-dump"], capture_output=True, text=True, timeout=5)
        if res.returncode != 0:
            return None
        return json.loads(res.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError):
        return None


def _as_int(value):
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _process_name(pid):
    try:
        return Path(f"/proc/{pid}/comm").read_text().strip()
    except OSError:
        return None


def _alive(pid) -> bool:
    return Path(f"/proc/{pid}").exists()


def _systemd_user_unit(pid):
    """A folyamatot futtató user-szintű .service unit neve (pl.
    "fluidsynth.service"), vagy None, ha nem ilyen unitból fut."""
    try:
        lines = Path(f"/proc/{pid}/cgroup").read_text().strip().splitlines()
    except OSError:
        return None
    if not lines:
        return None
    parts = lines[-1].split(":", 2)[-1].strip("/").split("/")
    if not any(p.startswith("user@") and p.endswith(".service") for p in parts):
        return None
    last = parts[-1]
    if last.endswith(".service") and not last.startswith("user@"):
        return last
    return None


def _node_pid(props, clients):
    pid = _as_int(props.get("application.process.id"))
    if pid:
        return pid
    client = clients.get(props.get("client.id"), {}).get("info", {}).get("props", {})
    return (_as_int(client.get("application.process.id"))
            or _as_int(client.get("pipewire.sec.pid")))


def _add_direct_alsa_holders(holders, device_names, own_pid):
    """Azok a programok, amelyek a HDMI-eszközt a PipeWire megkerülésével,
    közvetlenül (ALSA) tartják nyitva — pl. az mpv `ao=alsa` módban. Ezek
    nem látszanak a PipeWire-kapcsolatok között, a /proc/asound-ból derülnek ki."""
    for status in Path("/proc/asound").glob("card*/pcm*p/sub*/status"):
        try:
            owner = re.search(r"owner_pid\s*:\s*(\d+)", status.read_text())
            info = (status.parent.parent / "info").read_text()
        except OSError:
            continue
        if not owner:
            continue
        pid = int(owner.group(1))
        comm = _process_name(pid)
        if comm in _PIPEWIRE_NAMES:
            continue
        pcm_id = re.search(r"^id:\s*(.+)$", info, flags=re.MULTILINE)
        if not pcm_id or not pcm_id.group(1).startswith("HDMI"):
            continue
        card = re.search(r"^card:\s*(\d+)", info, flags=re.MULTILINE)
        device = re.search(r"^device:\s*(\d+)", info, flags=re.MULTILINE)
        label = (device_names.get((card.group(1), device.group(1))) if card and device else None) \
            or pcm_id.group(1)
        holder = holders.setdefault(pid, {
            "pid": pid,
            "name": comm or "ismeretlen",
            "sinks": [],
            "unit": _systemd_user_unit(pid),
            "protected": pid == own_pid or comm in PROTECTED_NAMES,
            "direct": True,
        })
        holder["direct"] = True
        if label not in holder["sinks"]:
            holder["sinks"].append(label)


def find_hdmi_holders(logf=None):
    """
    A HDMI-hangkimeneteket használó programok listája:
    [{pid, name, sinks, unit, protected, direct}, ...] — a PipeWire-on át
    kapcsolódók és a közvetlenül (ALSA) megnyitók is (direct=True).
    Hiba esetén üres lista.
    """
    dump = _pw_dump()
    if dump is None:
        log(logf, "[BUSY] A 'pw-dump' nem futott le, a foglaltság nem ellenőrizhető.")
        return []

    nodes = {o["id"]: o for o in dump if o.get("type") == "PipeWire:Interface:Node"}
    clients = {o["id"]: o for o in dump if o.get("type") == "PipeWire:Interface:Client"}
    links = [o for o in dump if o.get("type") == "PipeWire:Interface:Link"]
    device_names = _alsa_device_names(logf)
    own_pid = os.getpid()

    holders = {}
    for sink_id, sink in nodes.items():
        info = sink.get("info", {})
        props = info.get("props", {})
        if props.get("media.class") != "Audio/Sink":
            continue
        if "HDMI" not in props.get("node.name", ""):
            continue
        if info.get("state") not in _ACTIVE_STATES:
            continue

        key = (str(props.get("alsa.card")), str(props.get("alsa.device")))
        sink_label = (device_names.get(key)
                      or props.get("node.description")
                      or props.get("node.name"))

        for link in links:
            link_info = link.get("info", {})
            if link_info.get("input-node-id") != sink_id:
                continue
            upstream = nodes.get(link_info.get("output-node-id"))
            if upstream is None:
                continue
            up_props = upstream.get("info", {}).get("props", {})
            pid = _node_pid(up_props, clients)
            comm = _process_name(pid) if pid else None
            name = (up_props.get("application.name") or comm
                    or up_props.get("node.description") or up_props.get("node.name") or "ismeretlen")
            holder_key = pid if pid else name
            holder = holders.setdefault(holder_key, {
                "pid": pid,
                "name": name,
                "sinks": [],
                "unit": _systemd_user_unit(pid) if pid else None,
                "protected": (not pid) or pid == own_pid or comm in PROTECTED_NAMES,
                "direct": False,
            })
            if sink_label not in holder["sinks"]:
                holder["sinks"].append(sink_label)

    _add_direct_alsa_holders(holders, device_names, own_pid)

    result = list(holders.values())
    log(logf, f"[BUSY] HDMI-foglalók: {[(h['name'], h['pid']) for h in result]}")
    return result


def close_holder(holder, logf=None, timeout=3.0):
    """
    Bezárja a foglaló programot. Ha systemd user-service, előbb azt állítja
    le (így nem indul újra azonnal); egyébként SIGTERM-et küld (szelíd
    kilépés). Sosem használ SIGKILL-t. Visszatér: (sikerült, üzenet).
    """
    pid = holder.get("pid")
    name = holder.get("name", "?")
    if holder.get("protected") or not pid:
        return False, f"{name}: ezt a folyamatot innen nem zárjuk be."

    unit = holder.get("unit")
    if unit:
        rc, _out, err = run_cmd(f"systemctl --user stop {shlex.quote(unit)}", logf)
        if rc != 0:
            log(logf, f"[BUSY] {unit} leállítása sikertelen, SIGTERM jön:", err.strip())

    if _alive(pid):
        try:
            os.kill(pid, signal.SIGTERM)
        except ProcessLookupError:
            pass
        except PermissionError as e:
            return False, f"{name} (pid {pid}): nincs jogosultság a bezáráshoz ({e})."

    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if not _alive(pid):
            log(logf, f"[BUSY] {name} (pid {pid}) bezárva.")
            return True, f"{name} bezárva."
        time.sleep(0.1)
    return False, (f"{name} (pid {pid}) {timeout:.0f} mp alatt sem állt le. "
                   "Zárd be kézzel, vagy próbáld újra.")
