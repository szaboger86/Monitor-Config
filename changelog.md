# Changelog

Ez a fájl a projektben előforduló nehezebben visszakereshető hibákat,
azok okát és a javításukat gyűjti, dátum szerint, hogy később (vagy más
projektben hasonló tünet esetén) gyorsan visszakereshető legyen.




## 2026-12-12 — 1.6.0 (LOQ)

### Hiba: a TV hangkimenete „Harman Kardon Soundbar” néven látszott

**Tünet:** Győrben (csak TV csatlakoztatva) a hangkimenet a hangerőszabályzóban
és a widgetben „Soundbar” néven szerepelt, pedig a hang a TV-ből szólt.

**Ok:** a `~/.config/wireplumber/wireplumber.conf.d/00-plasma-pa.conf`
(a Plasma hangbeállításának átnevezése) az
`alsa_output.pci-0000_01_00.1.hdmi-stereo` sinket nevezi el, ami a GPU első
HDMI/DP hangcsatornája: otthon a soundbar, máshol a TV van rajta. A program
a soundbart a sink feliratából és a puszta `hdmi` szóból ismerte fel, így
bármilyen HDMI-eszközt soundbarnak hitt.

**Javítás:**

- `audio_switch.py`: új `list_output_devices()` — a sinkhez a hangkártya
  aktív portjának eszközneve (`pactl list cards`, `device.product.name`, az
  ELD-ből, pl. `LG TV SSCR2`) is társul, a párosítás `device.bus_path` +
  port alapján. A soundbar felismerése erre illeszt
  (`SOUNDBAR_DEVICE_KEYWORDS`: `harman`, `citation`, `soundbar`); ha a porton
  nincs eszköznév, a feliratra (a `hdmi` szó nélkül).
- Film módban csatlakoztatott soundbar nélkül a hang a TV-re megy (eddig a
  hangváltás kimaradt).
- A napló a cél eszköz valódi nevét is írja.
- Diagnosztika (Hibaelhárítás ablak és `--diagnose`): új „Hangkimenetek –
  ténylegesen csatlakoztatott eszköz” szakasz.
- Plasmoid: a „Soundbar” sor a port-eszköznévből dolgozik („Nincs
  csatlakoztatva”, ha nincs soundbar), a „Hangkimenet” sor a valódi nevet
  mutatja (pl. `LG TV SSCR2 (HDMI)`).
- Új tipp: „A HDMI hangkimenet neve nem azt mutatja, ami csatlakoztatva van”
  (meglévő helyi tippmappába a Tippek → „Mellékeltek visszaállítása” hozza be).

A WirePlumber-szabály nem lett módosítva (a hangerőszabályzó felirata így
marad, amíg kézzel át nem nevezzük).

### Hiba: Győrben nem volt hang mpv-n a TV-n

**Ok:** az mpv közvetlenül ALSA-n szól, rögzített eszközzel
(`hdmi:CARD=NVidia,DEV=1` – az otthoni bekötés, ahol a TV a második
csatornán van). Győrben a TV az első csatornán (DEV=0) van, a DEV=1 üres.

**Javítás:** az mpv-blokk („Soundbar” / „TV (HDMI)”) a DEV számot a
ténylegesen csatlakoztatott eszköz HDMI-portjából számolja
(`audio_switch.hdmi_port_devices()`, hdmi-output-N → DEV=N), és minden
profilváltáskor frissül (`mpv_config.refresh_for_connected_devices()`).
A blokkban `# kimenet: tv (LG TV SSCR2)` jelölő mutatja, mire állt be.

## 2026-12-11 — 1.5.2 (LOQ)

### Hiba: a deb egy megszűnt APT-forrást telepített, `apt update` 404-es hibával

**Ok:** a csomag (`packaging/deb/root/`) tartalmazta az
`/etc/apt/sources.list.d/monitor-config-loq.sources` fájlt és a hozzá tartozó
kulcsot (`/usr/share/keyrings/monitor-config-archive-keyring.gpg`). A
`szabogergely26.github.io/Kijelzo` tároló már nem létezik, így minden új
telepítés után az `apt update` `404 Not Found` hibát adott.

**Javítás:** mindkét fájl törölve a csomagból. A csomag többé nem ír az
`/etc/apt` alá. (A `.github/workflows/publish-apt-repo.yml` a forrásban még
megvan, de a régi `Lenovo-LOQ` ágra triggerel, így nem fut.)

## 2026-12-11 — 1.5.1 (LOQ)

Csak verziószám-igazítás: a main ágon ekkor került át a Wayland-ikon javítás
(app_id / `DESKTOP_FILE_NAME`), ami a dev ágon már a 0.4.1-től megvolt. A két
ág verziószáma így egyezik.

## 2026-12-11 — 1.5.0 (LOQ, szerkeszthető Tippek; verziószám a telepített 1.5.0-hoz igazítva)

### Új: a Tippek szerkeszthetők (formázó eszköztáras szerkesztő)

A tippek gépenként külön élnek: `~/.config/monitor-config/tippek/` (első
megnyitáskor a mellékelt tippek átmásolódnak), így a ThinkPaden és a LOQ-n
más-más tippek lehetnek. A Tippek ablakban: **Szerkesztés**, **Új tipp**,
**Törlés**, **Mellékeltek visszaállítása** (csak a hiányzókat másolja vissza,
a szerkesztetteket nem írja felül). Az eszköztár: félkövér, dőlt, aláhúzott,
kód, Cím / Alcím / Szöveg, felsorolás, számozott lista, link, formázás törlése.
A mentés tiszta HTML-t ír (`<h1>`, `<p>`, `<b>`…), nem a Qt saját kimenetét,
így a `tippek/stilus.css` megjelenése és a kézi szerkesztés is megmarad.
A tipp címe az első „Cím” sor; a fájlnév előtagja adja a sorrendet.

**Verziószám:** a LOQ-on telepített változat 1.5.0, ezért a forrás is ezt
mutatja (korábban 0.5.0 dev / 0.4.0 main).

## 2026-12-11 — 0.5.0 (LOQ, a telepített ThinkPad-vonal Tippek és Profilok megoldásának átvétele)

### Új: Tippek ablak (főablak „?" gombja)

`tips_window.py` + `tippek/*.html` (új tipp = új HTML fájl, programozás nélkül),
közös párbeszédablak-stílus (`dialog_style.py`). A ThinkPad-specifikus
USB-C-portos tipp LOQ-on kimaradt.

### Új: Profilok (Beállítások → Profilok)

A profil-függő beállítások (Soundbar keresése, mpv hangkimenet, TV helye)
profilonként külön tárolódnak (`settings.py`), a főablak címsorában az aktív
profil látszik (📍). Új Beállítások-oldalak: Profilok, Hang (mpv kimenet),
Elrendezés (TV helye irány szerint + `--layout` / „Kijelzők elrendezése"
ablak), Naplózás (mpv napló). Régi, lapos `settings.json` automatikusan az
„Otthoni" profilba kerül.

**LOQ-os eltérés:** a „Soundbar keresése" alapértéke **bekapcsolt** (a ThinkPad
vonalon kikapcsolt), így a meglévő LOQ-viselkedés nem változik. A `scale.1`
kényszerítés megmaradt a profilváltásnál.

## 2026-12-05 — 0.4.1 (LOQ, a ThinkPad 1.5.1 átvétele — LOQ-n még nem tesztelve)

### Hiba: Wayland alatt a főablak címsorában a Wayland „W" alapikonja látszott

**Ok:** az app `python3 main.py`-ként fut, ezért az ablak app_id-ja
`main.py` volt. Wayland alatt a KDE a címsor- és tálcaikont a `.desktop`
fájlból veszi, amit az app_id alapján keres — ilyet nem talált, így az
alapikon maradt (a `setWindowIcon` Waylanden nem számít).

**Javítás:** `QGuiApplication.setDesktopFileName(DESKTOP_FILE_NAME)` indításkor
(főablak és `--settings`): `monitor-config`, előzetes példányban
`monitor-config-preview` (`version_info.DESKTOP_FILE_NAME`). Az ablak ikonja
a `.desktop` ikonjára (`preferences-desktop-display`) igazítva.
Fejlesztői (nem telepített) futtatásnál az ikon csak telepített
`monitor-config.desktop` esetén jön.

## 2026-12-05 — 0.4.0 (LOQ, a ThinkPad 1.5.0 átvétele — LOQ-n még nem tesztelve)

### Hiba + új funkció: az mpv hang nélkül maradhat, ha más program használja a HDMI-hangkimenetet

**Tünet:** az mpv (`ao=alsa`, direkt HDMI) `[ao/alsa] Playback open error:
Device or resource busy` hibával hang nélkül marad, ha a kimenetet közben
más program (pl. EasyEffects, FluidSynth) használja a PipeWire-on át.

**Javítás:** új modul (`monitor_config/audio_busy.py`: `pw-dump` +
`/proc/asound` alapján felismeri a PipeWire-on át és a közvetlenül (ALSA)
használó programokat). Hibaelhárítás ablak: megnyitáskor és a „Ki foglalja a
hangkimenetet?" gombbal kiírja őket, a nem védett programokhoz „Bezárás"
gomb (systemd user-service stop, egyébként szelíd SIGTERM; SIGKILL soha).
Nem zárható be: PipeWire/WirePlumber, plasmashell, kwin, mpv, maga a program.
Az `audio_switch.py` kapott egy `_alsa_device_names()` segédfüggvényt.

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


