# -*- coding: utf-8 -*-
"""A gépfüggetlen KScreen profilok közös definíciói."""


PROFILE_LAPTOP = "Laptop (csak)"
PROFILE_LAPTOP_SOUNDBAR = "Laptop + Soundbar"
PROFILE_ALL = "Laptop + TV + Soundbar"


KSCREEN_PROFILES = {
    PROFILE_LAPTOP: {
        # A soundbar kimenete (ha csatlakoztatva van) itt is bekapcsolva marad:
        # minden ki-bekapcsolás új HDMI-kézfogást indít, ami néha csendben
        # elbukik (a gép szerint minden rendben, a Soundbar mégsem kap jelet —
        # LOQ-on NVIDIA PRIME mögött, ThinkPadon a HDMI/eARC-nál is). Ha végig
        # bekapcsolva marad, nincs mi beragadjon.
        "enabled_roles": ("laptop", "soundbar"),
        # A hangkimenethez ez a profil nem nyúl: az marad, amit a
        # felhasználó a hangerőszabályzóban kiválasztott.
        "switch_audio": False,
        "description": "A laptop kijelző aktív, a soundbar kimenete bekapcsolva marad.",
    },
    PROFILE_LAPTOP_SOUNDBAR: {
        "enabled_roles": ("laptop", "soundbar"),
        "description": "A laptop és a soundbar kijelző-ága aktív.",
    },
    PROFILE_ALL: {
        "enabled_roles": ("laptop", "tv", "soundbar"),
        "description": "A laptop, a TV és a soundbar kijelző-ága aktív.",
    },
}


PROFILE_ORDER = (
    PROFILE_LAPTOP,
    PROFILE_LAPTOP_SOUNDBAR,
    PROFILE_ALL,
)


DEFAULT_PROFILE = PROFILE_LAPTOP


# Kódban megtartott, de jelenleg nem választható profilok (név -> indoklás,
# ez jelenik meg tooltipként / hibaüzenetként). Visszakapcsolás: a bejegyzés
# törlése + a Laptop profil enabled_roles-ából a "soundbar" kivétele.
INACTIVE_PROFILES = {
    PROFILE_LAPTOP_SOUNDBAR: (
        "Jelenleg inaktív: a Laptop mód a Soundbar kimenetét is bekapcsolva "
        "tartja, a hangkimenet a hangerőszabályzóban választható."
    ),
}


def is_profile_active(profile_name: str) -> bool:
    return profile_name not in INACTIVE_PROFILES


def get_profile_names() -> list[str]:
    return list(PROFILE_ORDER)


def get_profile(profile_name: str):
    return KSCREEN_PROFILES.get(profile_name)


def get_default_profile_name() -> str:
    return DEFAULT_PROFILE


# Kompatibilitás a régebbi modulnevekkel; új kód már a fenti neveket használja.
X11_PROFILES = KSCREEN_PROFILES
DEFAULT_X11_PROFILE = DEFAULT_PROFILE
get_x11_profile_names = get_profile_names
get_x11_profile = get_profile
get_default_x11_profile_name = get_default_profile_name







# Rövid, parancssorban kényelmes nevek (szóköz és idézőjel nélkül).
# A belső profilnevek (fent) változatlanok maradnak, mert a GUI, a
# felismerés és a plasmoid is azokra épít.
PROFILE_ALIASES = {
    "laptop": PROFILE_LAPTOP,
    "zene": PROFILE_LAPTOP_SOUNDBAR,
    "film": PROFILE_ALL,
    "tv": PROFILE_ALL,
}


def get_short_names(profile_name: str) -> list[str]:
    """Egy belső profilnév rövid nevei, pl. ['film', 'tv']."""
    return [short for short, name in PROFILE_ALIASES.items() if name == profile_name]


def resolve_profile_name(name: str) -> str | None:
    """Rövid névből (pl. 'zene') vagy teljes névből a belső profilnevet adja."""
    if name in KSCREEN_PROFILES:
        return name
    return PROFILE_ALIASES.get(name.strip().lower())