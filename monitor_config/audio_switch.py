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


# A soundbar HDMI/DP hangeszközét ezekkel a kulcsszavakkal azonosítjuk a
# `pactl list sinks` kimenetében (Name és Description mezők, kisbetűsítve
# összehasonlítva) — gépfüggetlen, mert magára a fizikai soundbar-eszközre
# illeszkedik, nem egy adott laptop PCI-címére.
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
    try:
        if not profile.get("switch_audio", True):
            log(logf, "[AUDIO] ez a profil nem vált hangkimenetet (a hangerőszabályzó szerinti marad)")
            return

        profile_enabled_roles = profile.get("enabled_roles", ())
        use_soundbar = get_setting(USE_SOUNDBAR)
        if "tv" in profile_enabled_roles and not use_soundbar:
            # Soundbar nélkül: a hang a TV HDMI-kimenetére megy.
            target = None
            deadline = time.monotonic() + TV_SINK_WAIT_SECONDS
            while True:
                target = _find_sink(TV_KEYWORDS, exclude_keywords=(), logf=logf)
                if target is not None or time.monotonic() >= deadline:
                    break
                time.sleep(1)
            if target is None:
                log(logf, "[AUDIO] Nem található TV (HDMI) hangkimenet, hangváltás kihagyva.")
                return
        elif "soundbar" in profile_enabled_roles and use_soundbar:
            target = _find_sink(SOUNDBAR_KEYWORDS, exclude_keywords=(), logf=logf)
            if target is None:
                log(logf, "[AUDIO] Nem található soundbar-sink, hangváltás kihagyva.")
                return
        else:
            target = _find_sink(LAPTOP_KEYWORDS, exclude_keywords=SOUNDBAR_KEYWORDS, logf=logf)
            if target is None:
                log(logf, "[AUDIO] Nem található beépített hangszóró-sink, hangváltás kihagyva.")
                return

        set_default_sink(target, logf)
    except Exception as e:
        log(logf, "[AUDIO] Kivétel hangváltás közben:", repr(e))
