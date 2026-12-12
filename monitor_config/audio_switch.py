# -*- coding: utf-8 -*-
"""
A kijelző-profilváltáshoz (kscreen-doctor) tartozó hangkimenet-váltás.

A "Soundbar" a projektben egy ál-kijelző (DP-2), aminek bekapcsolása a
GPU HDMI/DP hangeszközét teszi elérhetővé PipeWire/PulseAudio alatt —
de ettől a rendszer NEM vált át rá automatikusan alapértelmezett
lejátszóeszközként. Ezt itt explicit módon el kell végezni, különben a
profil vált, a hang viszont a beépített hangszórón marad.
"""

import re
import time

from .command_utils import run_cmd
from .log_utils import log
from .settings import USE_SOUNDBAR, get_setting


# A HDMI/DP sink neve (és a WirePlumber-átnevezés utáni felirata) csak a
# GPU csatlakozóját jelöli, nem azt, ami rajta van: ugyanaz a sink otthon a
# soundbar, máshol a TV. A ténylegesen csatlakoztatott eszköz nevét (az ELD-ből)
# a hangkártya aktív portja adja (`pactl list cards`, port-tulajdonság
# `device.product.name`, pl. "LG TV SSCR2") — a soundbart erre illesztjük.
SOUNDBAR_DEVICE_KEYWORDS = ("harman", "citation", "soundbar")

# Régi, felirat-alapú illesztés: csak akkor használjuk, ha a porton nincs
# eszköznév (ELD nem érvényes), illetve a beépített hangszóró keresésénél
# kizárásra (minden HDMI-sinket kizár).
SOUNDBAR_KEYWORDS = ("harman", "soundbar", "hdmi")

# A TV HDMI/DP hangeszköze (soundbar-keresés kikapcsolt állapotában).
TV_KEYWORDS = ("hdmi", "displayport")

# A HDMI hangeszköz a kimenet bekapcsolása után csak késve jelenik meg
# PipeWire alatt, ezért ennyi ideig várunk rá (másodperc).
TV_SINK_WAIT_SECONDS = 10

# A beépített laptop-hangszóróhoz tipikusan ezek a kulcsszavak illenek.
LAPTOP_KEYWORDS = ("analog", "analóg", "speaker", "hangszóró")

# Az EasyEffects virtuális sinkje — a rajta futó streamek az EasyEffects-en
# keresztül mennek, azokat nem szabad közvetlenül a hardveres sinkre tenni.
EASYEFFECTS_SINK = "easyeffects_sink"


def _list_sinks(logf=None):
    """[(sink_name, description), ...] a `pactl list sinks` kimenetéből."""
    rc, out, err = run_cmd("pactl list sinks", logf)
    if rc != 0:
        log(logf, "[AUDIO] 'pactl list sinks' sikertelen:", err.strip())
        return []

    sinks = []
    name = None
    for line in out.splitlines():
        line = line.strip()
        m = re.match(r"Name:\s*(.+)$", line)
        if m:
            name = m.group(1).strip()
            continue
        m = re.match(r"Description:\s*(.+)$", line)
        if m and name is not None:
            sinks.append((name, m.group(1).strip()))
            name = None
    return sinks


def _parse_blocks(text, header_re):
    """A `pactl list sinks|cards` kimenetét blokkokra (sorlistákra) bontja."""
    blocks, current = [], None
    for line in text.splitlines():
        if re.match(header_re, line):
            current = []
            blocks.append(current)
        elif current is not None:
            current.append(line)
    return blocks


def _prop(lines, key):
    for line in lines:
        m = re.match(r'\s*' + re.escape(key) + r'\s*=\s*"(.*)"\s*$', line)
        if m:
            return m.group(1)
    return ""


def _card_port_devices(logf=None):
    """{(bus_path, port_name): eszköznév} a `pactl list cards` kimenetéből.

    Az eszköznév a porton csatlakoztatott kijelző/soundbar saját neve (ELD),
    csak a ténylegesen csatlakoztatott portokon van kitöltve.
    """
    # A (hosszú) kimenetet nem naplózzuk, csak a hibát.
    rc, out, err = run_cmd("env LC_ALL=C pactl list cards")
    if rc != 0:
        log(logf, "[AUDIO] 'pactl list cards' sikertelen:", err.strip())
        return {}
    result = {}
    for block in _parse_blocks(out, r"^Card #"):
        bus_path = ""
        port = None
        in_ports = False
        for line in block:
            if not in_ports:
                m = re.match(r'\s*device\.bus_path\s*=\s*"(.*)"', line)
                if m and not bus_path:
                    bus_path = m.group(1)
                if re.match(r"^\tPorts:\s*$", line):
                    in_ports = True
                continue
            if re.match(r"^\t\S", line):  # a Ports szakasz vége
                break
            m = re.match(r"^\t\t(\S+): ", line)
            if m:
                port = m.group(1)
                continue
            m = re.match(r'\s*device\.product\.name\s*=\s*"(.*)"', line)
            if m and port and bus_path:
                result[(bus_path, port)] = m.group(1).strip()
    return result


def list_output_devices(logf=None):
    """A hardveres hangkimenetek, a ténylegesen csatlakoztatott eszközzel.

    [{"name", "description", "state", "port", "connected"}, ...], ahol a
    "connected" a port eszközneve (pl. "LG TV SSCR2"), vagy "" ha nem ismert.
    """
    rc, out, err = run_cmd("env LC_ALL=C pactl list sinks")
    if rc != 0:
        log(logf, "[AUDIO] 'pactl list sinks' sikertelen:", err.strip())
        return []
    ports = _card_port_devices(logf)
    devices = []
    for block in _parse_blocks(out, r"^Sink #"):
        info = {"name": "", "description": "", "state": "", "port": "", "connected": ""}
        for line in block:
            for key, field in (("Name", "name"), ("Description", "description"),
                               ("State", "state"), ("Active Port", "port")):
                m = re.match(r"^\t" + key + r":\s*(.*)$", line)
                if m:
                    info[field] = m.group(1).strip()
        if not info["name"] or info["name"] == EASYEFFECTS_SINK:
            continue
        bus_path = _prop(block, "device.bus_path")
        info["connected"] = ports.get((bus_path, info["port"]), "")
        devices.append(info)
    return devices


def _is_hdmi(dev):
    haystack = f"{dev['name']} {dev['port']}".lower()
    return any(k in haystack for k in TV_KEYWORDS)


def _is_soundbar(dev):
    if dev["connected"]:
        return any(k in dev["connected"].lower() for k in SOUNDBAR_DEVICE_KEYWORDS)
    # Nincs eszköznév a porton: a felirat alapján döntünk (régi viselkedés,
    # a puszta "hdmi" szó nélkül).
    haystack = f"{dev['name']} {dev['description']}".lower()
    return any(k in haystack for k in SOUNDBAR_DEVICE_KEYWORDS)


def hdmi_port_devices(logf=None):
    """[(port_index, eszköznév), ...] a ténylegesen csatlakoztatott HDMI/DP portokról.

    A port indexe (hdmi-output-N → N) megegyezik az ALSA `hdmi:CARD=..,DEV=N`
    számával, így az mpv közvetlen ALSA-kimenete is ebből számolható.
    A kártya aktív profiljától függetlenül minden csatlakoztatott portot lát.
    """
    result = []
    for (_bus, port), name in _card_port_devices(logf).items():
        m = re.match(r"hdmi-output-(\d+)$", port)
        if m and name:
            result.append((int(m.group(1)), name))
    return sorted(result)


def is_soundbar_name(name: str) -> bool:
    return any(k in name.lower() for k in SOUNDBAR_DEVICE_KEYWORDS)


def find_soundbar_sink(logf=None):
    for dev in list_output_devices(logf):
        if _is_hdmi(dev) and _is_soundbar(dev):
            return dev
    return None


def find_tv_sink(logf=None):
    """HDMI/DP sink, amin nem a soundbar van; a csatlakoztatott eszközzel bírók előnyben."""
    candidates = [d for d in list_output_devices(logf) if _is_hdmi(d) and not _is_soundbar(d)]
    candidates.sort(key=lambda d: d["connected"] == "")
    return candidates[0] if candidates else None


def device_label(dev) -> str:
    """Emberi név egy hangkimenethez: a csatlakoztatott eszköz, ha ismert."""
    if dev is None:
        return "ismeretlen"
    if dev["connected"]:
        return f"{dev['connected']} (HDMI)" if _is_hdmi(dev) else dev["connected"]
    return dev["description"] or dev["name"]


def describe_outputs(logf=None) -> list[str]:
    """Diagnosztikai sorok: sink → ténylegesen csatlakoztatott eszköz."""
    rc, default, _err = run_cmd("pactl get-default-sink", logf)
    default = default.strip() if rc == 0 else ""
    lines = []
    for dev in list_output_devices(logf):
        role = ""
        if _is_hdmi(dev):
            role = "soundbar" if _is_soundbar(dev) else ("TV / kijelző" if dev["connected"] else "nincs eszköz / ismeretlen")
        mark = "  ← alapértelmezett" if dev["name"] == default else ""
        lines.append(
            f"{dev['name']} [{dev['state'] or '?'}]\n"
            f"    felirat: {dev['description']}  ·  csatlakoztatva: "
            f"{dev['connected'] or '—'}{'  ·  szerep: ' + role if role else ''}{mark}"
        )
    if default == EASYEFFECTS_SINK:
        lines.append("Alapértelmezett: easyeffects_sink (az Easy Effects a fenti kimenetek egyikére vezet)")
    return lines


def _alsa_device_names(logf=None):
    """{(card, device): név} az `aplay -l` kimenetéből, pl. ("0", "8"): "Citation MB"."""
    rc, out, _err = run_cmd("env LC_ALL=C aplay -l", logf)
    if rc != 0:
        return {}
    names = {}
    for line in out.splitlines():
        m = re.match(r"^card (\d+): .*, device (\d+): .*\[([^\]]*)\]\s*$", line)
        if m:
            names[(m.group(1), m.group(2))] = m.group(3).strip()
    return names


def _find_sink(keywords, exclude_keywords, logf=None):
    sinks = _list_sinks(logf)
    for name, description in sinks:
        haystack = f"{name} {description}".lower()
        if any(bad in haystack for bad in exclude_keywords):
            continue
        if any(good in haystack for good in keywords):
            return name
    return None


def _sink_index(sink_name, logf=None):
    """A `pactl list short sinks` szerinti index (str), vagy None."""
    rc, out, _err = run_cmd("pactl list short sinks", logf)
    if rc != 0:
        return None
    for line in out.splitlines():
        fields = line.strip().split("\t")
        if len(fields) >= 2 and fields[1] == sink_name:
            return fields[0]
    return None


def _move_existing_streams(sink_name, logf=None):
    # Az EasyEffects sinkjén futó streameket nem mozgatjuk: azokat az
    # EasyEffects maga vezeti a (most átállított) alapértelmezett kimenetre
    # ("use-default-output-device"). Ha ide is áthelyeznénk őket, a hang
    # megkerülné az EasyEffects-et.
    skip_sink = _sink_index(EASYEFFECTS_SINK, logf)

    rc, out, _err = run_cmd("pactl list short sink-inputs", logf)
    if rc != 0:
        return
    for line in out.splitlines():
        fields = line.strip().split("\t")
        stream_id = fields[0].strip()
        if not stream_id.isdigit():
            continue
        if skip_sink is not None and len(fields) >= 2 and fields[1].strip() == skip_sink:
            log(logf, f"[AUDIO] Stream {stream_id} az EasyEffects-en fut, nem mozgatjuk.")
            continue
        run_cmd(f"pactl move-sink-input {stream_id} {sink_name}", logf)


def set_default_sink(sink_name, logf=None) -> bool:
    rc, _out, err = run_cmd(f"pactl set-default-sink {sink_name}", logf)
    if rc != 0:
        log(logf, f"[AUDIO] Alapértelmezett sink beállítása sikertelen ({sink_name}):", err.strip())
        return False
    _move_existing_streams(sink_name, logf)
    log(logf, f"[AUDIO] Alapértelmezett hangkimenet: {sink_name}")
    return True


def switch_audio_for_profile(profile, logf=None) -> None:
    """
    Best-effort hangkimenet-váltás a profil enabled_roles-a alapján.
    Sosem dob kivételt — a kijelzőváltás sikerét ez nem befolyásolhatja.
    """
    from .mpv_config import refresh_for_connected_devices
    refresh_for_connected_devices(logf)
    try:
        if not profile.get("switch_audio", True):
            log(logf, "[AUDIO] ez a profil nem vált hangkimenetet (a hangerőszabályzó szerinti marad)")
            return

        profile_enabled_roles = profile.get("enabled_roles", ())
        use_soundbar = get_setting(USE_SOUNDBAR)
        target_dev = None
        if "soundbar" in profile_enabled_roles and use_soundbar:
            target_dev = find_soundbar_sink(logf)
            if target_dev is None and "tv" not in profile_enabled_roles:
                log(logf, "[AUDIO] Nem található soundbar-sink, hangváltás kihagyva.")
                return
            if target_dev is None:
                log(logf, "[AUDIO] Nincs soundbar csatlakoztatva, a hang a TV-re megy.")
        if target_dev is None and "tv" in profile_enabled_roles:
            # Soundbar nélkül (vagy ha nincs csatlakoztatva): a TV HDMI-kimenete.
            # A HDMI hangeszköz a kimenet bekapcsolása után késve jelenik meg.
            deadline = time.monotonic() + TV_SINK_WAIT_SECONDS
            while True:
                target_dev = find_tv_sink(logf)
                if target_dev is not None or time.monotonic() >= deadline:
                    break
                time.sleep(1)
            if target_dev is None:
                log(logf, "[AUDIO] Nem található TV (HDMI) hangkimenet, hangváltás kihagyva.")
                return
        if target_dev is not None:
            target = target_dev["name"]
            log(logf, f"[AUDIO] Cél: {device_label(target_dev)} — felirat: {target_dev['description']!r}")
        else:
            target = _find_sink(LAPTOP_KEYWORDS, exclude_keywords=SOUNDBAR_KEYWORDS, logf=logf)
            if target is None:
                log(logf, "[AUDIO] Nem található beépített hangszóró-sink, hangváltás kihagyva.")
                return

        set_default_sink(target, logf)
    except Exception as e:
        log(logf, "[AUDIO] Kivétel hangváltás közben:", repr(e))
