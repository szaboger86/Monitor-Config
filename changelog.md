# Changelog

Ez a fájl a projektben előforduló nehezebben visszakereshető hibákat,
azok okát és a javításukat gyűjti, dátum szerint, hogy később (vagy más
projektben hasonló tünet esetén) gyorsan visszakereshető legyen.




## 2026-12-11 — 1.9.1 (ThinkPad)

### Javítás: Laptop módba váltás után „fagyás”, eltűnő egér (Wayland)

**Tünet:** Film → Laptop mód után kb. egy percen belül a kép teljesen
megállt, vagy eltűnt az egér; a gép közben élt (a bekapcsológombra reagált,
a kernelnapló tiszta).
**Ok:** Wayland alatt a bekapcsolt Soundbar-kimenethez (`DP-1`) a program
nem nyúlt, mert feltételezte, hogy a laptop-kijelző tükre (replika). A
ThinkPadon viszont nem tükör (`kscreen-doctor -j`: `replicationSource: 0`),
hanem önálló, láthatatlan 1280×800-as asztalterület. Film módban a laptoppal
együtt `960,2160`-ra került, Laptop módban a laptop visszaugrott `0,0`-ra, a
Soundbar viszont ottmaradt — leszakadt, láthatatlan képernyő lett belőle, ahová
az egér és az új ablakok (pl. Kijelzőbeállítás, kijelentkezési ablak) kerültek.
**Javítás (`app.py`):** a „replika marad” kihagyás csak akkor él, ha a
`kscreen-doctor -j` szerint a Soundbar ténylegesen a laptopot tükrözi; egyébként
a Soundbar-kimenet a laptop pozíciójára kerül (mint az 1.6.1-ben).
**Kézi helyreállítás:** `kscreen-doctor output.3.position.0,0`

## 2026-12-11 — 1.9.0 (ThinkPad)

### Új: foglalt HDMI hangkimenet figyelése Film / sorozat módban

**Tünet:** bekapcsolás után (FluidSynth és EasyEffects automatikusan indul)
Film módban az mpv-nek nincs hangja.
**Ok:** az mpv `ao=alsa` módban közvetlenül nyitja a HDMI-eszközt; ha azt
közben a PipeWire-on át az EasyEffects vagy a FluidSynth használja, az mpv
„Device or resource busy” hibát kap és néma marad.

**Megoldás (`audio_guard.py`):**
- Film / sorozat módba váltás után a program megkeresi a HDMI-foglalókat, és
  beállítás szerint (Beállítások → Hang) rákérdez (**Bezárás / Mindig zárd be
  / Hagyd**), kérdés nélkül bezárja őket, vagy nem ellenőriz.
- Az EasyEffects `easyeffects -q`-val lép ki, az indító parancsa az
  állapotmappába (`film_closed_apps.json`) kerül; **Laptop módba váltáskor
  visszaindul** (saját systemd scope-ban). Amit a felhasználó maga állított
  le, azt nem indítja el. A FluidSynth `systemctl --user stop`-pal áll le, és
  nem indul vissza.
- A plasmoid (headless CLI) nem vár: Film módban egy leválasztott
  `--film-audio-check` folyamat végzi az ellenőrzést és a kérdést.
- Új parancs: `monitor-config --check-audio` (kilépőkód: 0 = szabad, 2 = foglalt).
- Új mpv-szkript (Beállítások → Hang → „Az mpv szóljon, ha nincs hang”):
  `~/.config/mpv/scripts/monitor-config-audio-check.lua` — hangkimenet-hiba
  esetén az OSD-n kiírja, melyik program foglalja a kimenetet.

## 2026-12-11 — 1.8.0 (ThinkPad)

### Új: Profilok (Beállítások → Profilok), átvéve a LOQ ágról

A profil-függő beállítások (Soundbar keresése, mpv hangkimenet, TV helye)
profilonként külön tárolódnak (`settings.py`), a főablak címsorában az aktív
profil látszik (📍). Új Beállítások-oldalak: Profilok, Módváltás (Soundbar
keresése), Hang (mpv kimenet), Elrendezés (TV helye irány szerint és a
„Kijelzők elrendezése" húzós ablak, `--layout`), Naplózás (mpv napló). Régi,
lapos `settings.json` automatikusan az „Otthoni" profilba kerül.

**ThinkPad-os beállítások:** a „Soundbar keresése" alapból **kikapcsolt** (a
korábbi viselkedés laptop + TV + Soundbar volt; kikapcsolva a külső kijelző a
TV, Film módban a hang a TV HDMI-kimenetére megy — a profilon bekapcsolható).
Profilváltáskor a KScreen logikai (skálázott) méretekkel számol, nincs
`scale.1` kényszerítés. Az elrendezés-szerkesztő a világos/sötét témához igazodik.
Új mellékelt tipp: „Soundbar keresése" beállítás.

## 2026-12-11 — 1.7.0 (ThinkPad)

### Új: Tippek ablak (főablak „?" gombja), szerkeszthető

A tippek gépenként külön élnek: `~/.config/monitor-config/tippek/` (első
megnyitáskor a mellékelt tippek átmásolódnak), így a ThinkPaden és a LOQ-n
más-más tippek lehetnek. Az ablakban: **Szerkesztés**, **Új tipp**,
**Törlés**, **Mellékeltek visszaállítása** (csak a hiányzókat másolja vissza).
Formázó eszköztár: félkövér, dőlt, aláhúzott, kód, Cím / Alcím / Szöveg,
felsorolás, számozott lista, link, formázás törlése. A mentés tiszta HTML-t
ír, a megjelenést a `tippek/stilus.css` adja (a kód háttere a világos/sötét
témához igazodik). Mellékelt tippek: soundbar kábel után, Easy Effects,
ThinkPad USB-C port, plasmoid frissítése.

## 2026-12-05 — 1.6.1 (ThinkPad)

### Hiba: az Információ ablak görgetősávja régimódi, fekete blokkos volt

**Ok:** a témában egy `QScrollArea#pageScroll > QWidget > QWidget` stíluslap-szabály
a görgetősávra is ráillett, és ettől a Qt a régi rajzolásra váltott.

**Javítás:** a szabály kikerült, az átlátszó hátteret kódból állítjuk
(`setAutoFillBackground(False)`), így a natív Breeze görgetősáv látszik.

## 2026-12-05 — 1.6.0 (ThinkPad)

### Újdonság: KDE Breeze megjelenés, Automatikus / Világos / Sötét téma

**Ok:** a globális `QWidget { background … }` stíluslap miatt a Qt a régimódi
widget- és görgetősáv-rajzolásra esett vissza (a Hibaelhárítás görgetősávja
„1995-ös" lett).

**Javítás:** a program a natív Breeze stílust használja; a stíluslap csak a
névvel ellátott egyedi elemekre vonatkozik, a palettából számolt színekkel
(`monitor_config/theme.py`). Beállítások → Megjelenés: Automatikus (a rendszer
színsémája), Világos, Sötét — azonnal érvényes. A Hibaelhárításban ikonok és
szakaszcímek lettek.

## 2026-12-05 — 1.5.1 (ThinkPad)

### Hiba: Wayland alatt a főablak címsorában a Wayland „W" alapikonja látszott

**Ok:** az app `python3 main.py`-ként fut, ezért az ablak app_id-ja
`main.py` volt. Wayland alatt a KDE a címsor- és tálcaikont a `.desktop`
fájlból veszi, amit az app_id alapján keres — `main.py` nevűt nem talált,
így az alapikon maradt (a `setWindowIcon` Waylanden nem számít).

**Javítás:** `QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)` indításkor
(főablak és `--settings`): `monitor-config`, előzetes példányban
`monitor-config-preview` (`version_info.DESKTOP_FILE_NAME`). Az ablak ikonja
is a `.desktop` ikonjára (`preferences-desktop-display`) igazítva.
Fejlesztői (nem telepített) futtatásnál az ikon csak akkor jön, ha a
`monitor-config.desktop` telepítve van.

## 2026-12-05 — 1.5.0 (ThinkPad)

### Hiba + új funkció: az mpv hang nélkül maradt, mert más program foglalta a Soundbart

**Tünet:** az mpv (`ao=alsa`, direkt HDMI-passthrough) nem adott hangot, a
terminálban `[ao/alsa] Playback open error: Device or resource busy`,
majd `Could not open/initialize audio device -> no sound`. A kimenet
választása (`soundbar-default.lua`, `DEV=2`) jó volt.

**Ok:** a Soundbar HDMI-eszközét a PipeWire tartotta nyitva, mert valamelyik
program a PipeWire-on át használta: először az EasyEffects (az ő kimenete
a Soundbar sinkre kötött), utána a FluidSynth (user service, a
bejelentkezéssel indul). Az ALSA `hdmi:` eszközt egyszerre csak egy
program nyithatja meg, ezért az mpv nem tudta. A `pactl suspend-sink`
nem segített: az aktív kapcsolat miatt a sink azonnal visszaébredt.

**Javítás:** új modul (`monitor_config/audio_busy.py`), ami a `pw-dump`
alapján megkeresi, mely programok kapcsolódnak a futó HDMI-sinkekre.
Hibaelhárítás ablak: megnyitáskor (és a „Ki foglalja a hangkimenetet?"
gombbal) kiírja őket, mindegyik mellett „Bezárás" gombbal. A systemd
user-service-t `systemctl --user stop`-pal állítja le, a többit szelíd
SIGTERM-mel (SIGKILL-t sosem küld). Nem zárható be: PipeWire/WirePlumber,
plasmashell, kwin, mpv és maga a program.
Teszt: ideiglenes `pw-cat` és a valódi `fluidsynth.service` felismerése
és bezárása; bezárás után a `pcm8p` státusza pár mp múlva `closed`.

**Megjegyzés:** a service csak a következő bejelentkezésig marad leállítva.

## 2026-09-26 — 1.4.0 (ThinkPad)

### Új: az eDP-elsötétítés ideje a Beállítások ablakban

- Beállítások → **Laptop kijelző**: a várakozási idő percben (1–60)
  állítható. A `~/.config/monitor-config/edp-blank.conf` `IDLE_THRESHOLD`
  sorát írja (a fájl többi sora marad, hiányzó fájl sablonból jön létre),
  ez továbbra is az egyetlen forrás, amit az `edp-blank.sh` olvas.
- Ha az `edp-blank.service` fut, mentéskor újraindul, így az új idő
  azonnal érvényes (a szkript csak induláskor olvassa a conf-ot).
  A mentés a léptetés után 0,8 mp késleltetéssel történik.
- Új modul: `monitor_config/edp_blank.py` (Qt-független).
- Élő teszt (1.3.1): 180 mp tétlenség után a fényerő 64 → 0, egér-
  mozdulatra azonnal vissza 64-re.

## 2026-09-26 — 1.3.1 (ThinkPad)

### Hiba: Film módban a hang egy üres HDMI-portra ment (KDE-átnevezés)

**Tünet:** USB-C-portcsere után a Film / sorozat mód a hangot a
„Harman Kardon Soundbar” nevű sinkre állította — a Soundbar mégsem szólt.

**Ok:** A sink-neveket a KDE hangbeállításaiban adott átnevezés
(`~/.config/wireplumber/wireplumber.conf.d/00-plasma-pa.conf`) a
PipeWire node-névhez köti (`…HiFi__HDMI1__sink`), ami a PCM-slot
sorszáma, nem az eszközé. Portcsere után a `HDMI1` sink a `device 3`-ra
(üres port) mutatott, a Soundbar (`Citation MB`, `device 8`) pedig a
`HDMI3` sinken volt, általános néven. Az `audio_switch.py` és a plasmoid
a Description-ben keresett „harman”-t → az üres portot választották.

**Javítás:** Elsődleges azonosítás a sink `alsa.card` / `alsa.device`
property-je + az `aplay -l` eszköznév (ELD `monitor_name`) alapján
(`citation` / `harman` / `soundbar`); a Description-kulcsszavas keresés
csak tartalék. Ugyanez a plasmoidban (`aplay -l` + `pactl list sinks`
egy parancsban).

**Megjegyzés:** A KDE-átnevezés ettől még rossz nevet mutat a
hangerőszabályzóban — a hangbeállításokban érdemes visszaállítani.

## 2026-09-26 — 1.3.0 (ThinkPad)

### APT-szoftverforrás eltávolítva a csomagból

**Ok:** A ThinkPad `.deb` a LOQ gép APT-tárolóját regisztrálta
(`/etc/apt/sources.list.d/monitor-config-loq.sources`, suite
`lenovo-loq`, + keyring). Ebből ugyanaz a `monitor-config` csomagnév
érkezik — `apt install monitor-config` (fájl nélkül) a LOQ-verziót
telepítené, és ha a LOQ-tárolóba magasabb verziószám kerül, egy
`apt upgrade` a ThinkPad-verziót LOQ-ra cserélné.

**Javítás:** A sources-fájl, a keyring, a `conffiles` (csak ez volt
benne) és a hozzá tartozó lintian-kivétel kikerült; a README APT-szakasza
is. A régi, már telepített sources-fájl conffile volt, ezért a
`apt remove` meghagyná: egyszer `apt purge monitor-config` kell (vagy a
fájl kézi törlése).

### Hiba: a „Hang → Soundbar” gomb egy üres HDMI-portra küldte az mpv hangját

**Tünet:** A Hibaelhárítás „Hang → Soundbar” gombja után az mpv néma
maradt, a státuszsor mégis „natívan, USB-C-n a Soundbarra”-t írt ki.

**Ok:** Az `audio-routing.sh` és a `main_window.py` fix ALSA-sorszámokkal
dolgozott (`tv` = `DEV=1`, `bar` = `DEV=2`). Az AMD HDMI-hangvezérlő a
PCM-eszközöket csatlakoztatáskor osztja ki, így USB-C-portcsere /
újradugás után a sorszám elcsúszik: az egyik porton a Soundbar `DEV=0`
volt (`DEV=2` üres), a másikon `DEV=2`.

**Javítás:** Mindkét helyen az `aplay -l` szerinti eszköznév (ELD
`monitor_name`) alapján keresünk: Soundbar = `citation` / `harman` /
`soundbar`, TV = `tv` (egész szó). Ha nincs találat, a script hibát ír
ki, nem egy véletlen portra route-ol.

**Mellékszál (hardver):** A ThinkPad bal oldali, felhasználóhoz közelebbi
USB-C portján a Soundbar felé a kép és az ELD rendben van, a laptop
(`pcm` RUNNING) küldi is a hangot, a Soundbar mégsem szól; a távolabbi
porton hibátlan. Szoftveresen nem javítható — a Soundbar a távolabbi
portra kerüljön.

### LOQ-ág fejlesztéseinek átvezetése a ThinkPad ágra

A Lenovo-LOQ-dev ág (0.3.3) teljes fejlesztése beolvasztva, a
ThinkPad-specifikus részek megtartásával:

- **Átvéve a LOQ-ról:** argparse-alapú CLI (`--status`, `--list`,
  `--diagnose`, `--log`, `--dry`, `--verbose`, rövid profilnevek:
  `laptop` / `film` / `tv`), Beállítások ablak (kikapcsolható
  plasmashell-újraindítás), külön Névjegy ablak (`about.py`), tartós
  naplózás (`~/.local/state/monitor-config/`), folyamatos háttér-
  diagnosztika, EasyEffects-kompatibilis automatikus hangváltás
  (`audio_switch.py`), rendbetett plasmoid.
- **Laptop mód + Zene inaktív, Soundbar mindig bekapcsolva:** a Laptop mód
  a Soundbar kimenetét is bekapcsolva tartja (a laptopra pozícionálva), a
  hangkimenethez nem nyúl. Ok ThinkPadon: minden ki-bekapcsolás új
  HDMI/eARC-kézfogást indít, ami néha csendben elbukik. A Zene mód a
  kódban megmaradt, de kiszürkítve (GUI, plasmoid, CLI).
- **Megtartva a ThinkPadről:** Hibaelhárítás „Hang → TV” / „Hang →
  Soundbar” gombjai (`audio-routing.sh`), mpv audio-route jelzés a
  státuszsorban, eDP-elsötétítés (`edp-blank`), AppStream metainfo,
  lintian-javítások, `build_venv.sh`.
- **ThinkPad-igazítás:** a soundbar-sink keresése prioritásos lett
  (`harman` / `citation` / `soundbar` előbb, a `hdmi` csak tartalék), mert
  ThinkPadon a TV is HDMI-n lóg. A `.deb` neve:
  `monitor-config-ThinkPad-<verzió>.deb`.

## A LOQ ágról átvett bejegyzések

## 2026-09-25 — 0.3.3

- Új rövid profilnév: `tv` (= `film`).
- Ismeretlen profilnévnél a hibaüzenet csak az aktív profilokat sorolja
  fel (`laptop, film/tv`), a `--list` rövid nevek szerint csoportosít.
- README: Profilok táblázat (rövid nevek, inaktív Zene) és CLI-példák
  frissítve.



## 2026-09-25 — 0.3.2

- A kscreen-doctor hibakimenetre írt, de nem hiba jellegű visszajelzései
  („Taddaaa! Found mode”, „Output N set mode”, „Set output position”,
  „kscreen.qscreen: Screen added”) a naplóba `STDERR_INFO:`-ként kerülnek,
  a csendes terminálba nem. A valódi hibák (`STDERR_RAW:`) továbbra is
  látszanak. Ezzel kész a CLI parancskészlet utolsó hátralévő pontja is.



## 2026-09-25 — 0.3.1

- Plasmoid az új profilokhoz igazítva: a Laptop és Film gombokon leíró
  tooltip, új „Hangkimenet” sor (Soundbar / Beépített hangszóró — a Laptop
  mód már nem vált hangot, így látszik, hová megy ténylegesen), a widget
  tooltipjében „(hangkimenet)” jelzés, metadata leírásból kikerült a Zene mód.



## 2026-09-25 — 0.3.0

### Hiba: Zene módban a Soundbar nem kapott jelet (beragadt DP-link)

**Tünet:** Zene módra váltás után a Soundbar „nincs jel”-et mutatott, a gép
szerint viszont minden rendben volt: a profilváltás RC=0, a sink RUNNING, az
ALSA-eszköz (`hw:0,3`) fut, az ELD érvényes, X szerint a DP-1-0 aktív.

**Ok:** a Soundbar DP-kimenetének ki-bekapcsolása (a profilváltás előtti
reset is) újra-tréningelteti a linket, ami NVIDIA PRIME mögött néha
beragad. Szoftveresen nem észlelhető (a `/sys/class/drm/*/enabled` X11 +
NVIDIA alatt működő állapotban is `disabled`).

**Javítás:** a Laptop mód a Soundbar kimenetét is bekapcsolva tartja (a
laptopra pozícionálva), a hangkimenethez nem nyúl; a reset csak ugyanannak
a felállásnak az újraalkalmazásakor fut. A Zene mód így fölösleges lett:
a kódban megmaradt, de inaktív (`profiles.INACTIVE_PROFILES`). A Soundbar
készenléte nem jár hotplug-gal, így kikapcsolt bar mellett is működik.
Ha mégis beragad: ugyanannak a profilnak az újraalkalmazása megoldja.

### Egyéb

- Beállítások ablak: kétpaneles (bal: menüpontok, jobb: oldalak).
- Névjegy ablak kiszervezve az `about.py`-be.
- A .deb fájlnév tartalmazza a verziót: `monitor-config-LOQ-<verzió>.deb`.



## 2026-09-24

### Új: Beállítások ablak, kikapcsolható plasmashell-újraindítás

A profilváltás utáni plasmashell-újraindítás mostantól kikapcsolható. A
kapcsoló egy új, önálló **Beállítások** ablakba került
(`settings_window.py`, QMainWindow), nem a főablakba vagy a
Hibaelhárításba. Megnyitható a főablak címsorának fogaskerék gombjával, a
widget fogaskerék ikonjával és a `monitor-config --settings` kapcsolóval.

A beállítás a `~/.config/monitor-config/settings.json`-ba mentődik
(`settings.py`, Qt-független, így a headless `--apply` is olvassa).
Hiányzó vagy sérült fájl esetén az alapérték (bekapcsolva) érvényes. A
kézi „Asztal helyreállítása” (`--restart-shell`) a beállítástól
függetlenül mindig újraindít.

### Hiba: profilváltás után a hang megkerülte az EasyEffects-et

**Tünet:** Profilváltás után a Spotify közvetlenül a Soundbar hardveres
sinkjén szólt, az `easyeffects_sink` üresjáratba ment (EQ/effektek nélkül).

**Ok:** Az `audio_switch.py` `_move_existing_streams()` függvénye az
alapértelmezett sink átállítása után MINDEN sink-inputot áthelyezett a
hardveres sinkre, az EasyEffects sinkjén futókat is. Az EasyEffects
(„use-default-output-device”) magától is követi az új alapértelmezett
kimenetet, ezért ezeket nem kell, sőt nem szabad mozgatni.

**Javítás:** az `easyeffects_sink`-en futó streameket a függvény kihagyja,
csak a közvetlenül hardveres sinken szóló streameket helyezi át.
Azonnali helyreállítás: `pactl move-sink-input <id> easyeffects_sink`.

### Plasma widget (Kijelző váltó) rendbetétele

**Tünet / állapot:** A widget még a régi fejlesztői útvonalat
(`~/Projects/Kijelzo/.venv/bin/python main.py`) hívta, így telepített
csomag mellett a profilgombok és a „Jelenlegi profil” sor nem működtek. A
HDMI-állapotot `xrandr`-ral kérdezte le (Wayland alatt értelmetlen), a
Soundbar-sor pedig bármely `RUNNING` sinkre (pl. az Easy Effects sinkre)
„Aktív”-at írt. A `--status` 5 másodpercenként indított egy Python-folyamatot.

**Javítás (`contents/ui/main.qml`):**

- minden hívás a telepített `/usr/bin/monitor-config`-on megy (`--apply`,
  `--status`, `--version`, `--restart-shell`); az `onNewData`
  forrásnév-egyeztetése az új parancsokra igazodik (`--apply ` előtag);
- HDMI-állapot a `kscreen-doctor -o` kimenetéből (ANSI-színkódok
  levágásával): Aktív / Csatlakoztatva, kikapcsolva / Lecsatlakoztatva /
  Nincs HDMI kimenet;
- Soundbar-állapot csak a soundbar sinkjére, az `audio_switch.py`
  `SOUNDBAR_KEYWORDS`-ével (`harman`, `soundbar`, `hdmi`) azonosítva,
  `LC_ALL=C pactl list sinks` alapján (a mezőnevek ne legyenek lokalizálva);
- profilgombok feliratai a GUI megjelenített neveivel egyeznek (Laptop mód /
  Laptop mód + Zene / Film / sorozat mód), az `--apply` továbbra is a belső
  profilnevet kapja;
- címsor: „Kijelző-profilok”; új gombok: „Asztal helyreállítása” és
  „Főablak megnyitása” (`setsid -f`, háttérben);
- verziószám a widget alján (`monitor-config --version`, egyszer induláskor);
- frissítés: `--status` félpercenként + popup megnyitásakor + profilváltás
  után; a könnyű állapotsorok csak nyitott popup mellett, 5 mp-enként.

Az `edp-blank.service` kapcsoló megmaradt (a felhasználói szolgáltatás
létezik és fut).

**Egyéb:** a `metadata.json` leírása profilváltóra frissült, a `Version`
mezőt a `build_deb.sh` tölti ki a `version_info.APP_VERSION`-ból (mint a
`control` fájlnál). A GUI `DISPLAY_NAMES`-ében „Film / Sorozat mód” →
„Film / sorozat mód”, hogy egyezzen a `cli.py`-jal (a `--status` kimenetével).




## A ThinkPad ág korábbi bejegyzései

## 2026-09-13

### Hiba: telepített (.deb) csomagban a "Hang → TV" / "Hang → Soundbar" gombok nem működtek

**Tünet:** A Hibaelhárítás ablak audio-route gombjai forrásból (`main.py`)
futtatva rendben működtek, de a `.deb` csomagból telepített változatban
semmit nem csináltak — a `troubleshoot_window.py` `_run_process_and_show`
hívása azonnal hibával tért vissza, mert a `QProcess` nem találta a
futtatandó fájlt.

**Ok:** A `troubleshoot_window.py` az `audio-routing.sh`-t a saját
telepített helyéhez képest relatív útvonalon keresi
(`Path(__file__).resolve().parent.parent / "audio-routing.sh"`) — ez
forrásból futtatva a repo gyökerére mutat (ahol tényleg ott van a script),
telepítve viszont `/usr/share/monitor-config/audio-routing.sh`-ra. A
`packaging/deb/build_deb.sh` "Programfájlok csomagolása" lépése azonban
csak a `main.py`-t és a `monitor_config/` mappát másolta be a `.deb`-be —
az `audio-routing.sh` sosem került bele, holott maga a script az
`54bf7ef` commit óta követve van git-ben. Ez pontosan azóta áll fenn,
amióta az audio-route funkció és a plasmoid-javítás elkészült és élesben
(`.deb`-ből) lett tesztelve, nem csak forrásból.

**Javítás:** `build_deb.sh`-ban felvéve az `audio-routing.sh` másolása
`usr/share/monitor-config/audio-routing.sh`-ba, végrehajtható (0755)
joggal — ugyanoda, ahol a `troubleshoot_window.py` keresi. Verzióemelés
1.2.8 → 1.2.9.

**Tanulság:** Amikor egy telepített modul relatív útvonallal (`__file__`
alapján) hivatkozik egy másik, nem Python-fájlra, a csomagoló scriptet is
frissíteni kell ugyanabban a commitban — forrásból futtatva ez a fajta
hiányzó másolás észrevétlen marad, mert a relatív útvonal ott véletlenül
mindig helyes.

### Hiba: mpv "stale" socket-je hamis pozitívot adott az audio-route jelzésnél

**Tünet:** A státuszsorban bevezetett "mpv lejátszás ..." sor (ami csak
Film / Sorozat módban, aktív mpv-lejátszás alatt jelenne meg) akkor is
kiíródott, amikor az mpv már régen be volt zárva, és semmilyen lejátszás
nem futott.

**Ok:** Az mpv a `/tmp/mpvsocket` IPC socket-fájlt bezáráskor nem törli —
a fájl a fájlrendszeren marad, típusa továbbra is `socket`, csak nincs
mögötte élő, `accept()`-elő folyamat ("stale" socket). Az ellenőrzés
eredetileg csak `Path.is_socket()`-tel nézte a fájl *típusát*, ami stale
socket esetén is igazat ad vissza, így hamis pozitívot okozott.

**Javítás:** A puszta típus-ellenőrzés helyett ténylegesen megpróbálunk
csatlakozni a socket-hez (`socket.connect()`, rövid timeout-tal) —
csak sikeres kapcsolódás esetén tekintjük úgy, hogy fut az mpv. Ugyanezt
az elvet követi az `audio-routing.sh` is a `socat` hívásán keresztül.

### Új funkció: audio-route jelzés a státuszsorban + Hibaelhárítás gombok

- A főablak státuszsora Film / Sorozat módban, aktív mpv-lejátszás alatt
  mostantól élőben lekérdezi az mpv `audio-device` property-jét az IPC
  socketen (`get_property`), és aszerint írja ki, hogy a hang épp a TV-n
  vagy natívan a Soundbaron (USB-C) megy.
- A Hibaelhárítás ablakba két új gomb került ("Hang → TV", "Hang →
  Soundbar"), amik QProcess-szel futtatják az `audio-routing.sh`-t
  `tv`/`bar` paraméterrel; a kimenet a meglévő log-mezőbe kerül, ugyanabban
  a formátumban, mint a Diagnosztika/Automatikus javítás.
- Az `audio-routing.sh` mostantól a repo része (korábban szándékosan
  untracked maradt, amíg semmi nem hívta a GUI-ból).
- A `MainWindow._init_current_status()`-ból publikus `reload()` lett,
  amit a Hibaelhárítás gombjai is meghívnak a script lefutása után — így a
  főablak státuszsora azonnal frissül, nem kell hozzá bezárni a
  Hibaelhárítás ablakot.

### Hiba: a "org.szaboger.kijelzovalto" plasmoid mindig "ismeretlen" profilt mutatott, a gombjai nem működtek

**Tünet:** A plasmoid (panelre/asztalra kirakott widget) a "Jelenlegi
profil:" mezőben örökre "ismeretlen"-t mutatott, a profil-váltó gombok
kattintásra semmit nem csináltak — annak ellenére, hogy a `.deb` csomag
rendben telepítve volt, és a GUI-alkalmazás és a CLI (`monitor-config
--status`/`--apply`) önmagában hibátlanul működött.

**Ok:** A widget QML-je (`main.qml`) egy hardcode-olt, elavult fejlesztői
útvonalat hívott: `$HOME/Kijelzo/.venv/bin/python $HOME/Kijelzo/main.py
--status`. A projekt mappája régen tényleg `~/Kijelzo` volt, de azóta
`Projects-helyi/Monitor-Config`-ra költözött, és a telepített (.deb-es)
verziónak nincs is `.venv`-je — a parancs `exit code 127`-tel
("No such file or directory") elszállt minden hívásnál.

**Javítás:** A QML mostantól a telepített, PATH-on elérhető
`/usr/bin/monitor-config` wrappert hívja (`monitor-config --status` /
`monitor-config --apply '<profil>'`), nincs szüksége a projekt
fájlrendszeri helyére vagy egy venv-re.

**Tanulság (QML-csomag frissítésénél, futó plasmashell mellett):** a
plasmoid puszta fájl-cseréje (akár a rendszerszintű `/usr/share/plasma/
plasmoids/...`, akár a felhasználói `~/.local/share/plasma/plasmoids/...`
alatt) **nem elég**, ha a plasmashell már fut és a widget már be van
töltve — a "Widgetek eltávolítása + újra hozzáadása" trükk sem elég,
mert a QML komponens-cache (`~/.cache/plasmashell/qmlcache`) és a már
betöltött JS-állapot a memóriában marad. Ehhez teljes plasmashell-
újraindítás kell (`monitor-config --restart-shell`, vagy kézzel
`kquitapp6 plasmashell && kstart6 plasmashell`) — ez ugyanaz a jelenség,
mint amit a 2026-08-19-i symlinkes eset is mutatott, csak most a
"Widgetek hozzáadása" lista helyett a már futó widget tartalma ragadt be
a régi állapotban.

**Melléktalálat — hibás kísérlet, ami az egész panelt lefagyasztotta:**
egy köztes iterációban a widgetbe egy névjegy-ablakot (`Kirigami.
OverlaySheet`, majd `QQC2.Dialog`) próbáltunk beépíteni, `preferredWidth`
property-vel az `OverlaySheet`-en — ami **nem létezik** ezen a Kirigami-
verzión (`Cannot assign to non-existent property "preferredWidth"`).
Amikor ez a hibás QML a felhasználói plasmoid-mappába került (ami
felülbírálja a rendszerszintűt) és a már futó widget megpróbálta
újratölteni, az egész plasmashell panel (menü, gyorsindítók, minden)
inaktívvá, kattinthatatlanná vált — nem csak maga a widget. A javítás
ugyanaz volt: a hibás fájl eltávolítása a felhasználói mappából +
plasmashell-újraindítás. Tanulság: egy plasmoid QML-jében elkövetett
súlyos hiba (nem-létező property, végtelen binding loop) a teljes
plasmashell render-szálat magával ránthatja, nem csak az adott widget-et
— ezért új/kockázatos QML-t mindig `plasmawindowed <id>`-vel, egy
ideiglenes, MÁSIK ID-jű teszt-csomagban érdemes kipróbálni előbb, sosem
közvetlenül az élesben használt widget helyén.

**Kapcsolódó kisebb változtatások:**
- A profil-gombok feliratai a GUI-ban használt nevekre lettek igazítva
  ("Laptop mód", "Laptop mód + Zene", "Film / Sorozat mód").
- A widget alján egy elválasztó után megjelenik a telepített
  monitor-config verziószáma, futásidőben lekérdezve (`monitor-config
  --version`, ami a `version_info.APP_VERSION`-t írja ki) — nincs külön
  karbantartva a `metadata.json`-ban, hogy sose csússzon szét a
  ténylegesen telepített verziótól.
- Verzióemelés 1.2.5 → 1.2.8 (1.2.6/1.2.7 közben helyben lett tesztelve,
  1.2.7 alatt a fent leírt hibás build futott egy darabig telepítve).


## 2026-09-12

### Hiba: Discoverben "Ismeretlen szerző" és nincs ikon a helyben telepített .deb-nél

**Tünet:** A helyben (nem repóból) telepített `.deb` csomagnál a KDE
Discoverben a Leírás rendben megjelent, a verziószám is, de a Szerző és a
License mező "Ismeretlen"-t mutatott, ikon pedig egyáltalán nem jelent
meg. Sem a `.desktop` fájl `Icon=` sora, sem a `control` fájl `Maintainer`
mezője nem hibás formátumú volt.

**Ok:** A Discover ezeket a mezőket nem a dpkg `control`-ból olvassa, hanem
AppStream komponens-metaadatból (`/usr/share/metainfo/*.metainfo.xml`) —
a csomagnak viszont egyáltalán nem volt ilyen fájlja, így nem volt honnan
kiolvasnia sem a szerzőt, sem a licencet, sem az ikont.

**Javítás:** Felvéve `packaging/deb/root/usr/share/metainfo/
org.szaboger.monitor-config.metainfo.xml`, benne fejlesztő névvel,
`project_license`-szel (`LicenseRef-proprietary`, mivel privát, nem
publikált szoftver), és a `.desktop`-ban is használt
`preferences-desktop-display` stock ikonnal (ez a Breeze témából jön, így
teljesen offline is működik, nem kell hozzá saját ikonfájlt csomagolni).
A `postinst`-be bekerült egy `appstreamcli refresh-cache --force` hívás
is, hogy ne a rendszer `appstream` csomagjának trigger-időzítésén
múljon, mikor frissül a gyorsítótár.

**Eredmény:** Telepítés után a Discover "Telepítve" listájában a program
egyáltalán meg sem jelent — ez már a Discovernek a kézzel/`apt install
./valami.deb`-bel (nem repóból) telepített csomagokkal szembeni saját
korlátja, nem javítható a csomag oldaláról. A metaadat attól még helyes és
hasznos marad (pl. egy jövőbeli Discover-verziónál vagy más AppStream-
tudatos eszköznél).

### PyQt5 → PySide6 migráció elmaradt maradványai

A GUI korábban átállt PyQt5-ről PySide6-ra, de ennek több nyoma kimaradt:

- a `packaging/deb/control` még `python3-pyqt5`-öt kérte `Depends`-ben,
  holott a teljes GUI-kód (`main_window.py`, `setup_dialog.py`,
  `troubleshoot_window.py`) már csak `PySide6`-ot importál → javítva a
  moduláris `python3-pyside6.qtcore`/`qtgui`/`qtwidgets` csomagokra;
- `packaging/deb/root/usr/share/monitor-config/monitor_config.py` egy
  951 soros, sehonnan nem hivatkozott, még PyQt5-ös régi egyfájlos
  verzió volt, ami minden build-nél feleslegesen bekerült a `.deb`-be →
  törölve;
- `install.sh` és `install-venv.sh` még `pip install PyQt5`-öt futtatott
  volna a venv-be, ami a mai kóddal `ModuleNotFoundError`-ral elszállt
  volna → javítva `PySide6`-ra;
- a `README.md` függőséglistája is PyQt5-öt írt még.

### Lintian hibák a .deb csomagon (GDebi jelezte, exit code 2)

- `Depends`-ből kivéve a `bash`-t (essential csomag, sosem hiányzik,
  felesleges kiírni);
- az `/etc/apt/sources.list.d/...sources` fájl felvéve `DEBIAN/conffiles`-be
  (különben dpkg nem kezelte volna konfigfájlként);
- felvéve `/usr/share/doc/monitor-config/copyright` (hiányzott, minden
  Debian csomagnál kötelező) és egy build-időben, a `VERSION`-nel
  szinkronban generált `changelog.gz` (szigorú `dpkg-parsechangelog`
  formátumban — ezért nem a szabadszöveges `changelog.md` került be
  ide, csak egy arra mutató bejegyzés);
- a munkakönyvtárban az umask miatt csoport-írhatóvá vált néhány fájl
  (`edp-blank.sh`, a systemd unit, a keyring, a sources fájl) jogai
  vissza lettek állítva 0755/0644-re, mert a csomagoló script (`cp -a`)
  a tényleges fájlrendszeri módot másolja át, nem a git által tárolt
  módot;
- lintian override + indoklás a három szándékosan meghagyott jelzésre:
  saját (privát LOQ-) apt-repó telepítése a csomagból, nincs man page,
  nincs publikus honlap-URL az AppStream metaadatban.

Emellett a `build_deb.sh`-ban javítva egy apró eltérés (a kiírt "Elkészült"
útvonal nem tartalmazta a verziószámot, a ténylegesen létrehozott fájl
igen), és mostantól a `__pycache__` mappák sem kerülnek be a csomagba.


## 2026-08-19

### Hiba: symlinkelt plasmoid nem jelent meg a "Widgetek hozzáadása" listában

**Tünet:** A `org.szaboger.kijelzovalto` plasmoidot fejlesztés közben (még
`.deb` csomagolás előtt) symlinkkel kötöttük be a repóból ide:
`~/.local/share/plasma/plasmoids/org.szaboger.kijelzovalto` (a repóbeli
`packaging/deb/root/usr/share/plasma/plasmoids/...` mappára mutatva), majd
`kbuildsycoca6 --noincremental`-t futtattunk, és `plasmashell`-t is
újraindítottunk. A `kpackagetool6 --type Plasma/Applet --show
org.szaboger.kijelzovalto` és a `plasmawindowed org.szaboger.kijelzovalto`
mindkettő hibátlanul megtalálta és be is töltötte a widgetet — vagyis a
csomag maga (metadata.json, QML) érvényes és betölthető volt. Ennek
ellenére a KDE "Widgetek hozzáadása" (Add Widgets) párbeszédablak
keresőjében sehogy nem jelent meg, sem névre, sem kulcsszóra keresve, sem
plasmashell-újraindítás után.

**Ok:** A `kpackagetool6 --show` és a `plasmawindowed` közvetlen,
ID-alapú csomag-feloldást használ (megkapják a plasmoid azonosítóját, és
azt egyenesen megkeresik a szokásos csomaggyökerekben) — ez a keresési út
követi a symlinket. A "Widgetek hozzáadása" lista viszont egy teljes
könyvtár-bejárással épül fel (az összes elérhető Plasma/Applet csomag
felsorolásával), és ez az enumerálás valamiért kihagyja a symlinkelt
mappákat — a symlink emiatt "láthatatlan" marad kifejezetten ebben a
listázási útvonalban, minden más (ID-alapú) elérés számára viszont
tökéletesen működik.

**Hibakeresés menete (röviden):** `kbuildsycoca6` és plasmashell-restart
után is hiányzott a keresőből → `kpackagetool6 --show <id>` és
`plasmawindowed <id>` viszont hibátlanul megtalálta/betöltötte → ez
kizárta, hogy a metadata.json vagy a QML lenne hibás, és ráirányította a
figyelmet magára a symlinkes telepítési módra mint különálló, a listázás
szempontjából eltérően viselkedő tényezőre.

**Javítás:** A symlink helyett valódi (másolt) telepítés
`kpackagetool6`-val:

```bash
rm ~/.local/share/plasma/plasmoids/org.szaboger.kijelzovalto   # ha symlink volt
kpackagetool6 --type Plasma/Applet --install \
    ~/Kijelzo/packaging/deb/root/usr/share/plasma/plasmoids/org.szaboger.kijelzovalto
kbuildsycoca6 --noincremental
kquitapp5 plasmashell || kquitapp6 plasmashell; kstart5 plasmashell || kstart6 plasmashell
```

Ezután a widget rendesen megjelent és felvehető volt panelre/asztalra is.
QML-szerkesztés után újra kell futtatni: `kpackagetool6 --type
Plasma/Applet --upgrade <útvonal>` (a `--install` már meglévő csomagnál
hibával elutasítja a felülírást).

**Tanulság:** Plasmoid-fejlesztésnél a gyors előnézethez
(`plasmawindowed <id>`) és az ID-alapú lekérdezéshez
(`kpackagetool6 --show`) a symlinkes bekötés tökéletesen elég — de a
tényleges "Widgetek hozzáadása" listázást csak valódi
`kpackagetool6 --install`/`--upgrade`-es telepítéssel érdemes tesztelni,
különben a hiányzó widget könnyen csomag-/metadata-hibának tűnhet, holott
csak a listázás nem követi a symlinket.


## 2026-08-03

### Hiba: profilváltás után a teljes KDE felület angolra váltott

**Tünet:** Kijelző-profil váltás (pl. "Film / sorozat mód") után, amikor a
plasmashell automatikusan újraindult, a teljes Plasma felület (System
Settings, alkalmazásmenü, widgetek) angolra váltott, miközben minden
locale-beállítás (`~/.config/plasma-localerc`, `LANG` env, `systemctl
--user show-environment`) helyesen `hu_HU.UTF-8`-at mutatott. A jelenség a
GUI-ból indított profilváltásnál nem jelentkezett, csak a plasmoidból.
Egy teljesen friss bejelentkezés (logout/login) mindig visszaállította a
magyar felületet — egészen a következő plasmoidból indított profilváltásig.

**Ok:** A `cli.py`-ban a `_restart_plasmashell_detached()` egy `bash -c`
scriptet indít, ami a `kscreen-doctor -o` és a `sleep N,N` alakú
tizedesvesszős várakozás locale-függetlenítése miatt a script elején
`export LC_ALL=C`-t állít be. Ez a shell-en belül helyénvaló és szükséges
— viszont a script a végén ugyanebből a (már `LC_ALL=C`-vel szennyezett)
shell-ből indította el a `kstart5`/`kstart6 plasmashell`-t is. A `kstart`
nem tisztítja meg az örökölt környezetet, így az új plasmashell process
már explicit `LC_ALL=C`-vel indult el, és onnantól minden, amit a
plasmashell maga indított (Konsole, menük, System Settings), ezt a
környezetet örökölte tovább — egészen a következő teljes
kijelentkezésig/bejelentkezésig, ami friss (nem a plasmashell-ből
öröklött) környezettel indította újra a session-t.

**Hibakeresés menete (röviden):** `LANG` és `plasma-localerc` rendben
→ `systemctl --user show-environment` is rendben → a futó `plasmashell`
process `/proc/<pid>/environ`-jában viszont már `LC_ALL=C` szerepelt →
plasmashell manuális restart nem oldotta meg (mert ugyanabból a
szennyezett shell-ből indítottuk újra) → friss logout/login viszont
igen (tiszta env-vel indul a session) → ez megerősítette, hogy valami
*aktívan* exportálja és továbbadja ezt a beállítást minden alkalommal,
amikor a plasmashell újraindul → a `cli.py`-ban lévő `export LC_ALL=C;`
sor és a hozzá tartozó kommentek (amik már eleve utaltak a locale-függő
`sleep` viselkedésre) mutatták meg a pontos forrást.

**Javítás:** A `kstart5`/`kstart6` hívás elé egy eseti (csak arra az egy
parancsra vonatkozó) környezeti változó felülírás került, hogy a
`plasmashell` már helyes locale-lal induljon újra, függetlenül attól,
hogy az őt indító bash script korábbi lépései (`sleep`, `kscreen-doctor`
parse-olás) miért igényeltek `C` locale-t:

```bash
# előtte:
kstart5 plasmashell || kstart6 plasmashell;

# utána:
LC_ALL= LANG=hu_HU.UTF-8 kstart5 plasmashell || LC_ALL= LANG=hu_HU.UTF-8 kstart6 plasmashell;
```

**Tanulság:** Ha egy script a saját belső logikájának kiszámíthatósága
miatt (pl. `sleep N,N` vagy egy CLI-eszköz locale-függő kimenete miatt)
explicit `LC_ALL=C`-t (vagy bármilyen más env felülírást) állít be, és a
script a végén egy hosszú életű, más folyamatokat is indító processt
indít el (mint egy desktop shell), mindig érdemes explicit visszaállítani
vagy felülírni a környezetet közvetlenül az adott hívás előtt — különben
a "belső" env-hack kiszivároghat olyan folyamatokba is, amik jóval túlélik
magát a scriptet.






### 0.1.4 – 2026.08.01
- Javítva a hidegindítású HDMI/TV-profilváltásnál (kikapcsolt → bekapcsolt)
  jelentkező fekete képernyő (kurzorral): a `cli.py`
  `_restart_plasmashell_detached()` függvénye eddig egy locale-függő,
  hibásan tizedesvesszős `sleep 2,5` parancsot tartalmazott, ami más
  (pl. `C`) locale alatt azonnal hibával elszállt, így a plasmashell a
  HDMI stabilizálódása előtt indult újra. Helyette most `LC_ALL=C` és egy
  `kscreen-doctor -o` kimenetét figyelő poll-loop biztosítja, hogy a
  plasmashell csak a kijelzőállapot stabilizálódása után induljon újra
  (timeout-tal biztosítva a végtelen várakozás ellen). A plasmoidból
  (widgetből) indított profilváltás is érintett volt, javítva.

### 0.1.3 – 2026.07.20
- A `org.szaboger.kijelzovalto` plasmoid mostantól a `.deb` csomag része,
  nem kell külön kézzel telepíteni.


