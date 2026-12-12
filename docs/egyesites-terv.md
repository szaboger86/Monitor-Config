# Egyesítési terv: egy kódbázis, egy ágmenet (LOQ + ThinkPad)

*Készült: 2026-12-12. Állapot: terv, kód még nem változott.*

## 0. Összefoglaló

- **Cél:** a `Lenovo-LOQ-*` és a `Lenovo-ThinkPad-*` ágcsalád helyett egyetlen
  `dev` → `main` ágmenet. A gépek közti eltérést futásidőben a **gépfelismerés**
  (`/sys/class/dmi/id/…`) és a meglévő **beállítások** (`settings.py`, helyszínek/profilok)
  adják, nem külön ágak.
- **Kiinduló ág:** `Lenovo-ThinkPad-dev` (1.9.1). Ebben van több funkció és a
  modernebb szerkezet (téma, HDMI-őr, Információ ablak bekötve, preview, eDP-oldal,
  jobb `build_deb.sh`). A LOQ-ból kevesebb, jól körülhatárolt rész kerül át.
- **Mit hozunk át a LOQ-ból:** a port/ELD-alapú hangkimenet-felismerést
  (`audio_switch.py`), a dinamikus mpv DEV-számot (`mpv_config.py`), a
  „ténylegesen csatlakoztatott eszköz” diagnosztikát (`cli.py`, Hibaelhárítás),
  a plasmoid ehhez tartozó részét (`main.qml`) és a 06-os tippet.
- **Valódi gépfüggő eltérésből kevés van** (lásd 1.1): az ALSA HDMI-kártya neve
  (`NVidia` / `Generic`), a `scale.1` kényszerítése a LOQ-n, a Soundbar-keresés
  alapértéke, a gép neve a feliratokban, és egy-két gépspecifikus tipp. A ~3000 sornyi
  eltérés nagy része csak az, hogy egy funkció az egyik ágon megvan, a másikon nincs.
- **Verzió:** közös **2.0.0** (nagy szerkezeti változás, és mindkét gépen
  frissítésnek számít az 1.9.1 / 1.6.0 után). A csomagnév marad `monitor-config`, a
  `.deb` fájlnévből kikerül a `-LOQ` / `-ThinkPad` jelölés.

### Fontos felfedezések az összehasonlítás közben

1. **ThinkPad-hiba:** a ThinkPad ág `mpv_config.py`-ja `audio-device=alsa/hdmi:CARD=NVidia,…`
   értéket ír, de a ThinkPad AMD-s (a kártya neve `Generic`, lásd `audio-routing.sh`).
   A ThinkPadon az mpv Soundbar/TV választás így valószínűleg nem működik. Az
   egyesítésnél ez automatikusan javul (a kártyanevet felismerjük).
2. **A LOQ-n a DMI `product_name` nem a modellnév**, hanem a géptípus-kód: `83DX`.
   A beszédes név a `product_version`-ben / `product_family`-ben van (`LOQ 15AHP9`).
   A ThinkPadokon jellemzően ugyanez a helyzet (`product_name` = géptípus-kód,
   `product_version` = `ThinkPad …`; a ThinkPadon még ellenőrizni kell). A felismerés ezért a `product_version` /
   `product_family` mezőt nézze, ne a `product_name`-et.
3. **A LOQ-n félkész átvételek vannak:** az `info_dialog.py` és az `edp_blank.py` megvan,
   de nincs bekötve (nincs Információ gomb, nincs „Laptop kijelző” beállítás-oldal), és
   az `info_dialog.py` olyan nevet importál (`IS_PREVIEW`, `get_origin_label`), ami a LOQ
   `version_info.py`-jában nincs. Ha bekötnék, elszállna. A ThinkPad alapból indulva ez
   megoldódik.
4. **A LOQ `build_deb.sh` nem csomagolja be az `audio-routing.sh`-t**, a ThinkPadé igen.
   (Ezt a ThinkPad ágon már javították: `ceb3347`.)
5. **`Lenovo-LOQ-main` (1.5.2) le van maradva `Lenovo-LOQ-dev` (1.6.0) mögött**: a
   hangkimenet-felismerés és a dinamikus mpv DEV csak a dev ágon van. Ez a terv a
   `-dev` ágakból dolgozik, így ez nem gond, de a LOQ-n jelenleg telepített csomag
   régebbi lehet.
6. A ThinkPad ág verziókövetésben tartja a `diff.txt`-t (742 sor, véletlen) és a
   `.vscode/`-ot; a LOQ ág kizárja őket. Az egyesített ágból a `diff.txt` kerüljön ki.

---

## 1. Összehasonlítás: `Lenovo-LOQ-dev` ↔ `Lenovo-ThinkPad-dev`

Közös ős: `44bc88d` (2026-09-25). Azóta a LOQ-on 16, a ThinkPadon ~60 commit van.
A két tip közti eltérés: 37 fájl, +2985 / −818 sor (LOQ → ThinkPad irányban).

Jelmagyarázat:
- **GÉP**: valódi gépfüggő eltérés → gépprofilba / beállításba kerül.
- **TP+**: csak a ThinkPadon meglévő funkció → az alapágban már benne van.
- **LOQ+**: csak a LOQ-n meglévő funkció → át kell hozni.
- **ÜTK**: mindkét ágon másképp fejlődött ugyanaz → kézzel kell összefésülni.

### 1.1 Valódi gépfüggő eltérések (GÉP)

| Hol | LOQ | ThinkPad | Megoldás |
|---|---|---|---|
| ALSA HDMI-kártya neve (`mpv_config.py`, `audio-routing.sh`, `main_window.py` mpv-felirat) | `NVidia` (NVIDIA PRIME) | `Generic` (AMD) — de az `mpv_config.py` tévesen `NVidia`-t ír | Felismerés `aplay -l`-ből (az a kártya, amelyiknek HDMI-eszköze van); a gépprofil csak tartalékérték. Az `audio-routing.sh` paraméterként / környezeti változóban kapja. |
| Kimenetek skálázása (`app.py`, `build_kscreen_command`) | minden kimenet `scale.1`-et kap; a pozíciószámítás ezt feltételezi | nincs `scale.1`, a pozíció a logikai (skálázás utáni) méretből jön (`_logical_size`) | Gépprofil: `force_scale_1` (LOQ: igen, ThinkPad: nem). A pozíciószámítás mindig `_logical_size`-t használ; `scale.1` mellett ez a fizikai mérettel egyezik, így a LOQ-n sem változik semmi. |
| Soundbar-keresés alapértéke (`settings.py`, `LOCATION_DEFAULTS[USE_SOUNDBAR]`) | `True` (laptop + TV + Soundbar) | `False` (más TV, soundbar nélkül; profilonként bekapcsolható) | Gépprofil adja a helyszín-alapértéket. A meglévő `settings.json`-ok nem változnak (a helyszínek értékei ott már mentve vannak). |
| Gép neve a felületen (`about.py`, `main.py` fejkomment, `version_info.APP_CHANNEL`, `info_dialog.py` ágnevek) | „Lenovo-LOQ laptop-hoz tartozik”, `loq-local` | „Lenovo-ThinkPad …”, `thinkpad-local` | Felirat a felismert gépből („Felismert gép: Lenovo LOQ 15AHP9”). `APP_CHANNEL` = `local`. Ágnevek az Információ ablakban: `dev` / `main`. |
| Gépspecifikus tipp (`tippek/03-thinkpad-usbc-port.html`) | nincs | van | Tipp-fájlban gépjelölés (pl. `<!-- gep: thinkpad -->`), az `ensure_user_tips()` csak a megfelelő gépen másolja be. |
| Kommentek / hibamagyarázatok (`profiles.py`, `app.py` reset-logika) | „NVIDIA PRIME mögött” | „HDMI/eARC kézfogás” — már mindkét gépet említi | A ThinkPad szövege marad (gépfüggetlen). Logikai különbség nincs. |
| mpv státuszsor szövege (`main_window.py`, `MPV_LABEL_SOUNDBAR`) | – | „natívan, USB-C-n a Soundbarra”, „AMD HDMI-hangvezérlő” | Semlegesíteni („közvetlenül a Soundbarra”), a kártyanév felismerésből. |

Nem gépfüggő, de helyszínfüggő (marad a meglévő helyszín-rendszerben, ahogy most is):
melyik HDMI-porton mi van (Győr: TV DEV=0; otthon: Soundbar DEV=0, TV DEV=1),
az mpv kimenete, a TV iránya.

### 1.2 Fájlonként

| Fájl | Típus | Mi az eltérés | Teendő |
|---|---|---|---|
| `main.py` | TP+ / GÉP | TP: `--check-audio`, rejtett `--film-audio-check`; fejkomment „Lenovo-… ág” | TP marad; fejkomment törlése |
| `monitor_config/about.py` | GÉP / TP+ | gépnév szövegben; TP: `get_origin_label()`, „?” ikon | TP alap + gépnév a felismerésből |
| `monitor_config/version_info.py` | TP+ / GÉP | TP: `IS_PREVIEW`, `get_origin_label()`; verzió + `APP_CHANNEL` | TP alap, `APP_VERSION="2.0.0"`, `APP_CHANNEL="local"` |
| `monitor_config/config.py` | TP+ | preview külön naplómappát kap | TP marad |
| `monitor_config/profiles.py` | – | csak komment | TP marad |
| `monitor_config/settings.py` | TP+ / GÉP | TP: `THEME_MODE`, `FILM_HDMI_GUARD`; `USE_SOUNDBAR` alapérték | TP alap + gépprofilból jövő alapértékek (2. fejezet) |
| `monitor_config/app.py` | TP+ / GÉP | TP: `replication_sources()`, `is_wayland_session()`, Soundbar-replika kezelés (Wayland-fagyás javítás, 1.9.1); LOQ: `scale.1` | TP alap + `force_scale_1` gépprofil-kapcsoló |
| `monitor_config/audio_switch.py` | **ÜTK** | LOQ: `pactl list cards` port-tulajdonságból (ELD `device.product.name`) a tényleges eszköz, `list_output_devices`, `find_soundbar_sink` / `find_tv_sink`, `hdmi_port_devices`, `describe_outputs`, `device_label`, és Soundbar hiányában TV-re váltás; TP: `aplay -l` + `alsa.card`/`alsa.device` alapján Soundbar, prioritásos kulcsszavak | LOQ-logika legyen az elsődleges (általánosabb, a TV nevét is tudja); a TP `aplay`-alapú keresése tartalék. Részletek: 3.3 |
| `monitor_config/mpv_config.py` | **ÜTK** / GÉP | LOQ: `HDMI_DEVICE_PREFIX`, `KEY_MARKER`, `_resolved_lines`, `refresh_for_connected_devices` (DEV a csatlakoztatott eszközből); TP: mpv „nincs hang” Lua-szkript telepítése (`audio_check_installed`, `set_audio_check`); kártyanév fixen `NVidia` | Mindkettő kell; kártyanév felismerésből. 3.4 |
| `monitor_config/cli.py` | **ÜTK** | LOQ: diagnosztikában „Hangkimenetek – ténylegesen csatlakoztatott eszköz”; TP: `after_profile_applied_headless` (HDMI-őr) | Mindkettő bekerül |
| `monitor_config/main_window.py` | **ÜTK** (TP-túlsúly) | TP: Információ gomb, mpv audio-route státusz IPC-n, HDMI-őr Film/Laptop módváltáskor, téma, preview-jelzés, QSS törölve; LOQ: QSS-sel | TP alap; az mpv-felirat kártyanevét és szövegét gépfüggetlenné tenni |
| `monitor_config/settings_window.py` | **ÜTK** (TP-túlsúly) | TP: „Megjelenés” és „Laptop kijelző” (eDP) oldal, HDMI-őr opciók, mpv-szkript kapcsoló; LOQ: QSS | TP alap; új sor az Általános oldalon: „Felismert gép” (+ kézi felülbírálás) |
| `monitor_config/troubleshoot_window.py` | **ÜTK** | TP: „Hang → TV / Soundbar” gombok (`audio-routing.sh`), szakaszcímek, téma-színek, ikonok; LOQ: `describe_outputs` a diagnosztikában | TP alap + LOQ `describe_outputs` szakasz visszarakása |
| `monitor_config/theme.py` | TP+ | Breeze + Automatikus/Világos/Sötét | marad |
| `monitor_config/audio_guard.py`, `audio_guard_dialog.py`, `assets/mpv/monitor-config-audio-check.lua` | TP+ | Film módban foglalt HDMI-kimenet figyelése, EasyEffects visszaindítás | marad (gépfüggetlen) |
| `monitor_config/dialog_style.py`, `info_dialog.py`, `layout_window.py`, `tips_window.py` | TP+ | QSS helyett téma-paletta; `info_dialog` nincs a LOQ `settings_window.QSS`-hez kötve | TP marad; `info_dialog.py` ágnév-szövegei → `dev`/`main` |
| `monitor_config/tippek/03-thinkpad-usbc-port.html` | GÉP | csak ThinkPad | gépjelöléssel marad |
| `monitor_config/tippek/06-hangkimenet-neve-hdmi.html` | LOQ+ | a HDMI-felirat vs. valós eszköz magyarázata | átjön (a LOQ-felismeréshez tartozik); a példa sink-név (`pci-0000_01_00.1`) legyen általános |
| `packaging/deb/root/…/plasmoid/contents/ui/main.qml` | **ÜTK** | LOQ: `pactl list cards` port-ELD, `sinkLabels` (a valós eszköz neve az alapértelmezett kimenetnél), Easy Effects felirat; TP: `aplay -l` + `alsa.card/device` | LOQ logika + TP tartalék, mint a Pythonban. 3.6 |
| `packaging/deb/build_deb.sh` | TP+ / GÉP | TP: `audio-routing.sh`, copyright, lintian, `changelog.gz`; fájlnév `-LOQ-`/`-ThinkPad-` | TP alap; fájlnév `monitor-config-<verzió>.deb`, changelog-disztribúció `local` |
| `packaging/deb/postinst` | TP+ | `appstreamcli refresh-cache` | marad |
| `packaging/deb/control` | – | azonos (`Package: monitor-config`) | marad |
| `packaging/preview/install_preview.sh` | GÉP-ág | alap `REF=Lenovo-ThinkPad-dev` (a LOQ-n is!) | `REF=dev` |
| `audio-routing.sh` | GÉP | azonos, de `CARD=Generic` fix | kártyanév paraméter/felismerés |
| `edp_blank.py`, `edp-blank.sh`, `edp-blank.service` | – | azonos | marad |
| `build_venv.sh`, `build_venv.desktop`, `install-venv.*`, `requirements.txt` | TP+ | TP: közös build_venv 1.0, `requirements.txt`; LOQ: régi `install-venv.*` | TP marad, `install-venv.*` nem kell |
| `kijelzo.sh` | TP+ | TP: `$HOME` a fix útvonal helyett | TP marad |
| `.gitignore`, `.vscode/`, `diff.txt` | – | lásd 0. fejezet, 6. pont | `diff.txt` törlése és kizárása; a `.vscode/` a te döntésed (TP-n verziózott) |
| `README.md`, `changelog.md` | **ÜTK** (szöveg) | külön fejlődtek | 3.8 |

---

## 2. Gépfelismerés és gépenkénti alapértékek

### 2.1 Felismerés — új modul: `monitor_config/machine.py` (Qt-független)

Sorrend (az első találat nyer):

1. `MONITOR_CONFIG_MACHINE` környezeti változó (`loq` / `thinkpad` / `generic`) —
   teszteléshez, preview-hoz.
2. `settings.json` globális `machine` kulcsa — kézi felülbírálás a Beállításokból
   (alapból üres = automatikus).
3. DMI: `/sys/class/dmi/id/product_version`, majd `product_family`, majd
   `product_name` (kisbetűsítve). Szabályok: `"loq"` → `loq`, `"thinkpad"` → `thinkpad`.
   (A LOQ-n mért értékek: `product_name=83DX`, `product_version=LOQ 15AHP9`,
   `product_family=LOQ 15AHP9`, `sys_vendor=LENOVO`.)
4. Hostname (`socket.gethostname()`), ugyanazokkal a szabályokkal (a LOQ hostname-je
   `Lenovo-LOQ`) — tartalék, ha a DMI nem olvasható (pl. konténer).
5. Különben `generic`.

A DMI-fájlok normál felhasználóként olvashatók (a `product_serial` nem kell, nem is
olvasható). Az eredményt modulszinten gyorsítótárazzuk (`functools.cache`), és a
naplóba is kiírjuk (`[MACHINE] felismert gép: loq (dmi product_version='LOQ 15AHP9')`).

A plasmoid nem futtat Pythont gépfelismeréshez: amire szüksége van (Soundbar-sink,
eszköznevek), azt gépfüggetlenül maga is kiolvassa (3.6).

### 2.2 Gépprofilok — `machine.py`-ban, kódként

```python
MACHINE_PROFILES = {
    "loq": {
        "display_name": "Lenovo LOQ",
        "alsa_hdmi_card_fallback": "NVidia",   # ha az aplay -l nem dönt
        "force_scale_1": True,                 # kscreen: minden kimenet scale.1
        "location_defaults": {"use_soundbar": True},
        "tips_tag": "loq",
    },
    "thinkpad": {
        "display_name": "Lenovo ThinkPad",
        "alsa_hdmi_card_fallback": "Generic",
        "force_scale_1": False,
        "location_defaults": {"use_soundbar": False},
        "tips_tag": "thinkpad",
    },
    "generic": {
        "display_name": "Ismeretlen gép",
        "alsa_hdmi_card_fallback": "",         # csak felismerésből
        "force_scale_1": False,
        "location_defaults": {},
        "tips_tag": "",
    },
}
```

Kódként és nem JSON-fájlként, mert:
- kevés, ritkán változó érték, és a `.deb` frissítése úgyis kicseréli;
- a felhasználó által állítható dolgok már most is a `settings.json`-ban vannak.

### 2.3 Kapcsolódás a `settings.py` helyszín/profil rendszeréhez

A meglévő rendszer marad: globális `DEFAULTS` + helyszínenkénti `LOCATION_DEFAULTS`,
az aktív helyszín értékei érvényesek. Csak annyi változik, hogy a gép is ad alapértéket:

```
érvényes érték = settings.json (helyszín / globális)
                 ?? gépprofil.location_defaults
                 ?? kódbeli LOCATION_DEFAULTS / DEFAULTS
```

Megvalósítás: `LOCATION_DEFAULTS` helyett egy `_location_defaults()` függvény, ami a
kódbeli alapértékeket a gépprofillal felülírja; a `_locations()`, `add_location()` és
`get_setting()` ezt használja. Új globális kulcs: `MACHINE = "machine"` (alap: `""` =
automatikus).

Visszafelé kompatibilitás: a mindkét gépen meglévő `settings.json` helyszínei már
minden kulcsot tartalmaznak (a `set_setting` a teljes helyszín-szótárt menti), tehát
az alapérték-változás a meglévő beállításokat nem írja felül; csak új helyszín
létrehozásakor és friss telepítésnél számít.

A Beállítások → Általános oldalon egy sor: „Gép: Lenovo LOQ (automatikusan
felismerve)” + legördülő: Automatikus / LOQ / ThinkPad / Általános.

---

## 3. Lépések

### 3.0 Előkészítés (a meglévő ágakhoz nem nyúlunk)

1. Archív tagek a mostani csúcsokra (csak helyben):
   `archive/loq-dev-1.6.0`, `archive/loq-main-1.5.2`,
   `archive/thinkpad-dev-1.9.1`, `archive/thinkpad-main-1.9.1`.
2. Új ág: `git branch dev Lenovo-ThinkPad-dev`, ezen dolgozunk.
3. A `Lenovo-*` ágakra ettől kezdve nem kerül új commit; az egyesítés végén
   eldöntöd, hogy törlöd-e őket (a tagek megmaradnak).

**Miért nem `git merge Lenovo-LOQ-dev`?** A két ág 37 fájlban tér el, nagyrészt
másként megírt azonos funkciók miatt, így a merge szinte minden fájlban ütközne, és a
LOQ régebbi (QSS-es, téma nélküli) változatai visszaszivárognának. Helyette a
LOQ-funkciókat célzottan, commitonként hozzuk át. A legvégén opcionálisan egy
`git merge -s ours --no-ff Lenovo-LOQ-dev` commit rögzíti a történetben, hogy a LOQ ág
be van olvasztva (a tartalmat nem változtatja; ezután a `git branch --merged dev`
mindkét régi ágat mutatja).

### 3.1 Takarítás (1 commit)

- `diff.txt` törlése, `.gitignore`: `diff.txt`, `*.zip`, `*.7zip`, `*.tar.gz`.
- `main.py` fejkomment („Lenovo-ThinkPad ág”) törlése.

### 3.2 Gépfelismerés, viselkedésváltozás nélkül (1–2 commit)

- `machine.py` (2.1–2.2), `settings.py` bővítése (2.3).
- `about.py`, `info_dialog.py`, `version_info.py`: gépnév és ágnevek a felismerésből /
  `dev`–`main`; `APP_CHANNEL = "local"`.
- Beállítások → Általános: „Felismert gép” sor.
- `--diagnostics` / Hibaelhárítás: első sorként kiírja a felismert gépet és a
  DMI-értékeket.
- **Ellenőrzés:** ThinkPadon minden pontosan úgy működik, mint 1.9.1-ben; a LOQ-n
  helyesen `loq`-ot ismer fel.

### 3.3 Hangkimenet-felismerés (LOQ → `audio_switch.py`) — fő ütközés

A két megközelítés ugyanazt a problémát oldja meg (a sink felirata a GPU-csatlakozót
jelöli, nem a rajta lévő eszközt):

| | LOQ | ThinkPad |
|---|---|---|
| Forrás | `pactl list cards` → aktív port `device.product.name` (ELD) | `aplay -l` [név] ↔ sink `alsa.card` / `alsa.device` |
| Tudja a TV nevét is | igen (`find_tv_sink`, `device_label`) | nem |
| Soundbar hiányában Film módban | a hang a TV-re megy | kihagyja a hangváltást |
| Kulcsszavak | `SOUNDBAR_DEVICE_KEYWORDS` + felirat tartalék (`hdmi` nélkül) | prioritásos lista, `hdmi` végső tartalék |

Javaslat: a **LOQ `list_output_devices()` legyen az elsődleges**, a ThinkPad
`_find_soundbar_sink_by_device()` maradjon tartaléknak, ha a porton nincs ELD-név (pl.
ha a kártya profilja nem mutatja a portot). A ThinkPad prioritásos `_find_sink()`-je
marad a laptop-hangszóró és a végső, felirat-alapú tartalék kereséshez. A
`switch_audio_for_profile` a LOQ-féle folyamatot követi (Soundbar → ha nincs, TV).

**ThinkPadon ellenőrizni kell (AMD, `Generic` kártya):** megjelenik-e a
`pactl list cards` port-blokkjában a `device.product.name`, és a `hdmi-output-N`
port N-je egyezik-e az `aplay -l` szerinti HDMI-sorszámmal (az `audio-routing.sh`
szerint az AMD a PCM-eket csatlakoztatáskor osztja ki). Ha nem, a ThinkPadon az
`aplay`-alapú út legyen az elsődleges; ez lehet gépprofil-kapcsoló
(`hdmi_detect: "cards" | "aplay"`), de csak akkor vezessük be, ha a mérés indokolja.

### 3.4 mpv (LOQ + ThinkPad → `mpv_config.py`)

- LOQ-ból: `HDMI_DEVICE_PREFIX` helyett függvény, ami a kártyanevet a felismerésből
  rakja össze; `KEY_MARKER`, `_resolved_lines()`, `refresh_for_connected_devices()`,
  és a `switch_audio_for_profile` eleji hívása.
- ThinkPadról: Lua figyelmeztető szkript (`audio_check_installed`, `set_audio_check`).
- Közös segédfüggvény az `audio_switch.py`-ban: `hdmi_alsa_card()` — az `aplay -l`
  azon kártyája, amelyiknek HDMI-eszköze van; tartalék a gépprofil
  `alsa_hdmi_card_fallback`-je. Ezt használja az `mpv_config.py`, a `main_window.py`
  mpv-státusza és (paraméterként) az `audio-routing.sh` is.
- A `CHOICES` feliratai semlegesek: „Soundbar (HDMI/USB-C)”, „TV (HDMI)”.
- Ezzel a ThinkPad `CARD=NVidia` hibája is megszűnik (0. fejezet, 1. pont).

### 3.5 Diagnosztika és Hibaelhárítás (`cli.py`, `troubleshoot_window.py`)

- `cli.py`: a TP `after_profile_applied_headless` marad, a LOQ „Hangkimenetek –
  ténylegesen csatlakoztatott eszköz” blokkja visszakerül a `run_diagnostics_cli`-be.
- `troubleshoot_window.py`: TP alap (audio-route gombok, szakaszok, téma-színek) + a
  LOQ `describe_outputs` szakasz a `run_diagnostics`-ban.
- `audio-routing.sh`: `CARD` a környezetből / 2. paraméterből, alapból felismerés
  `aplay -l`-ből; a Python a felismert kártyát adja át.

### 3.6 Plasmoid (`main.qml`)

- LOQ-ból: `pactl list cards` lekérdezés, `parseCardPorts`, `sinkLabels` (az
  alapértelmezett kimenetnél a valós eszköz neve, „Easy Effects” felirat).
- TP-ből tartalék: `aplay -l` + `alsa.card`/`alsa.device` (egy parancsba fűzve:
  `aplay -l; echo @@SINKS@@; pactl list sinks; echo @@CARDS@@; pactl list cards`).
- A kulcsszó-listák egyezzenek a Python oldalival (komment hivatkozzon rájuk).

### 3.7 Kijelző, tippek, alapértékek

- `app.py`: `scale.1` csak `force_scale_1` esetén; a pozíció mindig `_logical_size`-ból.
- `tips_window.py`: `ensure_user_tips()` / `restore_missing_bundled()` csak azokat a
  beépített tippeket másolja, amelyek gépjelölése üres vagy egyezik a gépével.
  `03-thinkpad-usbc-port.html` jelölést kap; `06-hangkimenet-neve-hdmi.html` átjön a
  LOQ-ból.
- `settings.py`: `USE_SOUNDBAR` alapértéke a gépprofilból (2.3).

### 3.8 Csomagolás, dokumentáció, verzió

- `build_deb.sh`: kimenet `monitor-config-${VERSION}.deb`; a `changelog.gz`
  disztribúciója `local`.
- `install_preview.sh`: alap `REF=dev`; a preview-ág szövegei az Információ ablakban
  is `dev` / `main`.
- `README.md`: ThinkPad változat az alap; új fejezet: „Gépek és gépfelismerés”
  (mit ismer fel, hogyan lehet felülbírálni, mi gépfüggő).
- `changelog.md`: a ThinkPad changelog az alap; legfelül a **2.0.0** bejegyzés
  (egyesítés, gépfelismerés, a LOQ-ból átvett funkciók, a ThinkPad mpv-kártya javítás);
  a LOQ-only bejegyzések (1.5.0–1.6.0, a hibaleírásokkal, pl. a győri hanghiba) külön
  szakaszba: „A Lenovo-LOQ ág története (archív)”.
- **Verzió: 2.0.0** a `version_info.py`-ban (major: szerkezeti átalakítás; mindkét
  gépen frissítésként települ, mert 2.0.0 > 1.9.1 és > 1.6.0). Utána a megszokott
  szabály (minor: új funkció, patch: javítás), **egy** közös számozással.
- **Csomagnév:** marad `monitor-config` (a `control`-ban most is ez, csak a fájlnévben
  volt `-LOQ` / `-ThinkPad`). Így a `dpkg -i` mindkét gépen a régi csomagot frissíti,
  nincs csomagnév-váltás és nincs `Conflicts/Replaces`.

### 3.9 Tesztelés mindkét gépen (a `dev` ágról, preview-ként)

Mindkét gépen `install_preview.sh dev`, a stabil `.deb` mellett:

- [ ] Felismert gép helyes (Beállítások + `--diagnostics`).
- [ ] Laptop / Film / Laptop+TV váltás; LOQ-n a skálázás nem változott, ThinkPadon a
      Soundbar-replika (1.9.1-es javítás) működik.
- [ ] Film módban a hang: Soundbarral → Soundbar; Soundbar nélkül → TV.
- [ ] mpv: `~/.config/mpv/mpv.conf` blokk a helyes `CARD=` és `DEV=` értékkel
      (LOQ: otthon Soundbar DEV=0 / TV DEV=1, Győrben TV DEV=0; ThinkPad: `Generic`).
- [ ] Hibaelhárítás: „Hang → TV / Soundbar” gombok mpv-lejátszás közben.
- [ ] HDMI-őr: EasyEffects foglalja a HDMI-t → kérdés; Laptop módban visszaindul.
- [ ] Plasmoid: Soundbar-állapot és az alapértelmezett kimenet neve.
- [ ] Tippek: ThinkPadon látszik a 03-as, LOQ-n nem.
- [ ] `build_deb.sh` → `monitor-config-2.0.0.deb`, telepítés a régi csomag fölé
      mindkét gépen, a `settings.json` megmarad.

### 3.10 Lezárás

1. `dev` → `main` merge (a `main` ág itt jön létre: `git branch main dev` az első
   kiadásnál), `.deb` build, telepítés mindkét gépre.
2. Opcionálisan a `git merge -s ours` jelölő-commit (3.0).
3. A régi `Lenovo-*` ágak sorsa a te döntésed (törlés vagy meghagyás); a tagek miatt
   semmi nem vész el.

### Javasolt commit-sorrend (összefoglalva)

1. Takarítás (`diff.txt`, fejkomment)
2. `machine.py` + `settings.py` alapértékek + feliratok (viselkedésváltozás nélkül)
3. `audio_switch.py`: LOQ-féle port/ELD-felismerés + TP tartalék; `hdmi_alsa_card()`
4. `mpv_config.py`: dinamikus DEV + felismert kártya + Lua-szkript
5. `cli.py` / `troubleshoot_window.py` / `audio-routing.sh`: diagnosztika és kártyanév
6. `main.qml`: plasmoid eszköznevek
7. `app.py` `force_scale_1`; tippek gépjelöléssel; 06-os tipp
8. Csomagolás, README, changelog, verzió 2.0.0

Minden lépés után ThinkPadon (ahol most a fejlesztés folyik) gyors kézi próba; a LOQ-n
a 3–7. lépés után preview-val.

### Ütközési kockázatok röviden

| Fájl | Kockázat | Mire figyelni |
|---|---|---|
| `audio_switch.py` | magas | két felismerési logika; AMD-n a port ↔ DEV megfeleltetés mérése |
| `mpv_config.py` | közepes | `apply_choice` mindkét ág szerint változott; a jelölő nélküli régi blokkot is fel kell ismerni |
| `main.qml` | közepes | két parse-logika egy kimenetben; QML-ben nincs teszt, csak kézi próba |
| `cli.py` | alacsony | két független bővítés, egymás mellé kerülnek |
| `main_window.py` | alacsony | a TP változat marad, csak a kártyanév / felirat változik |
| `settings_window.py` | alacsony | TP marad, egy új sor (felismert gép) |
| `app.py` | alacsony | egyetlen feltételes `scale.1` sor |
