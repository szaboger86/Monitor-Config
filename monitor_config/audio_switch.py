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
# Sorrend = prioritás: előbb a soundbar saját nevére illesztünk, a "hdmi"
# csak végső tartalék. (ThinkPadon a TV is HDMI-n lóg, ezért nem szabad az
# első "hdmi"-t tartalmazó sinket találomra választani, ha van jobb találat.)
SOUNDBAR_KEYWORDS = ("harman", "citation", "soundbar", "hdmi")

# A fizikai eszköz (ELD monitor_name, `aplay -l` [név]) alapján ezekre
# illesztünk — ez az elsődleges azonosítás. A sink Description mezője
# ugyanis átnevezhető (KDE hangbeállítások → wireplumber szabály), és az
# átnevezés a PORT-sorszámhoz (HDMI1/HDMI2/…) kötődik, nem az eszközhöz:
# USB-C-portcsere után a „Harman Kardon Soundbar” nevű sink egy üres
# portra mutathat. Az `alsa.card`/`alsa.device` viszont mindig a valódi
# PCM-eszköz, aminek a neve a ténylegesen csatlakoztatott kijelzőé.
SOUNDBAR_DEVICE_KEYWORDS = ("citation", "harman", "soundbar")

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


def _list_sink_details(logf=None):
    """[{name, description, card, device}, ...] a `pactl list sinks` kimenetéből.
    A card/device az `alsa.card` / `alsa.device` property (str), ha van."""
    rc, out, err = run_cmd("env LC_ALL=C pactl list sinks", logf)
    if rc != 0:
        log(logf, "[AUDIO] 'pactl list sinks' sikertelen:", err.strip())
        return []

    sinks = []
    for block in re.split(r"^Sink #", out, flags=re.MULTILINE)[1:]:
        def prop(pattern):
            m = re.search(pattern, block, flags=re.MULTILINE)
            return m.group(1).strip() if m else None
        name = prop(r"^\s*Name:\s*(.+)$")
        if not name:
            continue
        sinks.append({
            "name": name,
            "description": prop(r"^\s*Description:\s*(.+)$") or "",
            "card": prop(r'^\s*alsa\.card\s*=\s*"([^"]*)"'),
            "device": prop(r'^\s*alsa\.device\s*=\s*"([^"]*)"'),
        })
    return sinks


def _list_sinks(logf=None):
    """[(sink_name, description), ...] a `pactl list sinks` kimenetéből."""
    return [(s["name"], s["description"]) for s in _list_sink_details(logf)]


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


def _find_soundbar_sink_by_device(logf=None):
    """Az a sink, amelyik mögött fizikailag a Soundbar áll (ELD-név alapján)."""
    device_names = _alsa_device_names(logf)
    for sink in _list_sink_details(logf):
        device_name = device_names.get((sink["card"], sink["device"]), "")
        if any(k in device_name.lower() for k in SOUNDBAR_DEVICE_KEYWORDS):
            log(logf, f"[AUDIO] Soundbar-sink eszköznév alapján: {sink['name']} ({device_name})")
            return sink["name"]
    return None


def _find_sink(keywords, exclude_keywords, logf=None):
    """Az első sink, ami a kulcsszavak közül a legelőrébb állóra illeszkedik
    (a keywords sorrendje prioritás)."""
    sinks = _list_sinks(logf)
    candidates = []
    for name, description in sinks:
        haystack = f"{name} {description}".lower()
        if any(bad in haystack for bad in exclude_keywords):
            continue
        candidates.append((name, haystack))
    for good in keywords:
        for name, haystack in candidates:
            if good in haystack:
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
            target = (_find_soundbar_sink_by_device(logf)
                      or _find_sink(SOUNDBAR_KEYWORDS, exclude_keywords=(), logf=logf))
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
