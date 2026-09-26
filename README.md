# Monitor-config / Kijelzőprofil-váltó

Részletesebb hibaleírás - Napló: [changelog.md](changelog.md)

A **Monitor-config** egy saját használatra készült, PySide6 (Qt 6) alapú kijelzőprofil-váltó KDE Plasma környezethez.

A program célja, hogy a laptop kijelzője, a TV és a Soundbar között gyorsan, biztonságosan és ismételhetően lehessen váltani anélkül, hogy minden alkalommal kézzel kellene `kscreen-doctor` parancsokat futtatni.

## A Változásokat és leírásukat a [changelog](changelog.md) tartalmazza

> **Megjegyzés az AI-közreműködésről:** A kód nagy része AI (Claude) segítségével
> készült, emberi tervezés, irányítás és folyamatos ellenőrzés mellett. A
> funkcionalitásért és a projekt irányáért a szerző felel.

## Jelenlegi állapot

A program jelenleg használható, telepíthető alkalmazásként működik.

A profilváltás kizárólag a KDE **KScreen** alrendszerén (`kscreen-doctor`) keresztül
történik. Ez X11 és Wayland munkamenet alatt is elérhető KDE Plasma alatt, ezért a
programnak nem kell külön ágon kezelnie a két munkamenet-típust — csak az fontos, hogy
`kscreen-doctor` elérhető legyen.

A működés Lenovo ThinkPad és Lenovo LOQ gépen is tesztelve lett. A konkrét kimenetnevek
gépenként eltérhetnek, de ez nem számít: a program a kimeneteket **nem névből**, hanem a
**csatlakoztatott kijelző szerepéből** (laptop-panel / legnagyobb felbontású külső = TV /
kisebb felbontású külső = Soundbar) ismeri fel élőben, minden alkalommal.

> **Gépek közötti eltérés:** eredetileg egy közös kódbázis lett volna mindkét gépen
> (LOQ és ThinkPad), de ez a gyakorlatban nem vált be maradéktalanul (pl. eltérő
> hardveres sajátosságok, kábelezés). Emiatt jelenleg gépenként külön git ág tartja a
> saját finomhangolásokat: a `Lenovo-LOQ-main`/`-dev` ág a LOQ-n futó verzió, a
> `Lenovo-ThinkPad-main`/`-dev` ág a ThinkPad-re szabott verzió. A gépfüggetlen fő logika
> (kimenetfelismerés, profilszámítás) mindkét ágon közös marad, csak a gép-specifikus
> apró eltérések (pl. `APP_CHANNEL`) térnek el áganként.

## Fő funkciók

- kijelzőprofilok alkalmazása grafikus felületről, parancssorból vagy a Plasma widgetből;
- kimenetek felismerése a csatlakoztatott kijelző szerepe (laptop/TV/soundbar) alapján,
  a kimenet nevétől függetlenül;
- `kscreen-doctor`-alapú profilkezelés és aktuálisállapot-felismerés (X11 és Wayland alatt egyaránt);
- laptop-, TV- és Soundbar-kimenetek kezelése;
- a profilhoz illő hangkimenet (Soundbar / beépített hangszóró) automatikus beállítása;
- asztal-helyreállítás (plasmashell újraindítása) és hibaelhárító ablak;
- biztonságos hibakezelés hiányzó vagy ismeretlen kijelzőkiosztás esetén;
- naplózás hibakereséshez;
- biztonságos tesztmód a kijelzők tényleges átállítása nélkül;
- Debian-csomagból telepíthető alkalmazás, Plasma panel-widgettel (Kijelző váltó);
- APT-szoftverforrásból frissíthető telepítés.

## Biztonságos működés

A program nem próbál meg bizonytalan kijelzőkiosztásra vakon parancsokat futtatni.

Fontos alapelv:

> Egy kijelzőt nem kapcsolunk be automatikusan csak azért, mert a rendszer `connected` állapotúnak jelzi.

Ez különösen fontos a Soundbar esetén, amely HDMI- vagy DisplayPort-eszközként kijelzőnek is látszhat, miközben elsődlegesen audioeszközként használjuk.

Ha a felismeréshez szükséges adatok hiányoznak vagy nem értelmezhetők, a program nem alkalmaz bizonytalan profilt.

## KScreen működés

A program minden támogatott munkamenetben a `kscreen-doctor` parancsot használja, X11
alatt is (a KDE Plasma X11-en is biztosítja a KScreen-backendet, nem csak Wayland alatt).

A kijelzők felismerése történhet:

- élő `kscreen-doctor -o`-lekérdezésből (elsődleges, minden alkalommal ez fut le előbb);
- mentett `kscreen-doctor -o`-kimenetből (csak akkor, ha az élő azonosítás nem
  egyértelmű, pl. a laptop-panel nem ismerhető fel egyértelműen).

A mentett felismerési fájl alapértelmezett helye:

```text
~/.config/monitor-config/kscreen-input.txt
```

Ez lehetővé teszi, hogy egy korábban elmentett kijelzőállapot alapján lehessen tesztelni a felismerést és a profilokat anélkül, hogy minden kijelzőt fizikailag újra csatlakoztatni kellene.

Példa mentésre:

```bash
mkdir -p ~/.config/monitor-config
kscreen-doctor -o > ~/.config/monitor-config/kscreen-input.txt
```

A fájl tartalma kézzel is bemásolható — a GUI "Kijelzők újrafelvétele" gombja is ezt segíti.

Profilváltás után a program alapból újraindítja a plasmashell-t, hogy az asztal-konténer ne ragadjon be a régi kiosztásban. Ez a Beállítások ablakban kikapcsolható.

## Beállítások

A főablak címsorában lévő fogaskerék gomb, a widget fogaskerék ikonja vagy a `monitor-config --settings` nyitja meg. A változások azonnal mentődnek ide:

```text
~/.config/monitor-config/settings.json
```

Jelenlegi beállítás:

- **Plasmashell újraindítása profilváltás után** (alapból bekapcsolva): az asztal-konténer hibája (fekete asztal, eltűnt ikonok) ellen van. Kikapcsolva a váltás gyorsabb, és a panel sem villan; ha az asztal mégis beragad, az „Asztal helyreállítása” gombbal kézzel újraindítható. A GUI-ból és a `--apply`-jal (így a widgetből) indított váltásra egyaránt érvényes.

## Profilok

A profilok szerep-alapúak (laptop / TV / soundbar), nem konkrét kimenetnévhez kötöttek —
a program minden profilváltáskor élőben állapítja meg, melyik kimenet melyik szerepet
tölti be az adott gépen és pillanatban.

A profilok (belső név → rövid név → megjelenített név):

| Belső név (`--apply`) | Rövid név | Megjelenített név |
|---|---|---|
| `Laptop (csak)` | `laptop` | Laptop mód (a Soundbar kimenete bekapcsolva marad, hangot nem vált) |
| `Laptop + Soundbar` | `zene` | Laptop mód + Zene — **jelenleg inaktív** (`profiles.INACTIVE_PROFILES`) |
| `Laptop + TV + Soundbar` | `film`, `tv` | Film / sorozat mód |

A konkrét kimenetnevek gépenként eltérhetnek, például:

### ThinkPad

```text
eDP
HDMI-A-0
DisplayPort-1
```

### Lenovo LOQ

```text
eDP
HDMI-1-0
DP-1-0
```

Ezek csak illusztrációk — a program nem feltételezi, hogy egy adott gépen mindig ugyanaz a kimenetnév-készlet, és nem is ezekre a nevekre van "hardwire"-olva.

## Soundbar-kezelés

A Soundbar a Linux grafikus alrendszerében kijelzőként is megjelenhet, mert HDMI- vagy DisplayPort-kapcsolaton keresztül csatlakozik.

Ezért a programban a Soundbar:

- kijelzőkimenetként is kezelhető;
- audioútvonal része is lehet;
- géptől és kábelezéstől függően eltérő néven jelenhet meg.

Profilváltás után a program (`audio_switch.py`) a `pactl` segítségével beállítja az alapértelmezett hangkimenetet: Soundbart tartalmazó profilnál a Soundbar sinkjét (a `harman`, `citation`, `soundbar`, `hdmi` kulcsszavak közül a legelőrébb állóra illeszkedő sink — a `hdmi` csak tartalék, mert ThinkPadon a TV is HDMI-n lóg), egyébként a beépített hangszórót, és a futó lejátszásokat is átmozgatja.

Az audioátirányítás hardver- és PipeWire-konfigurációfüggő; a hangváltás hibája a kijelzőváltás sikerét nem befolyásolja.

### ThinkPad: mpv hangútvonal (TV / Soundbar)

A ThinkPadon a filmlejátszás (mpv) a PipeWire megkerülésével, közvetlenül ALSA-n
megy (`alsa/hdmi:CARD=Generic,DEV=1` = TV, SPDIF-en át a Soundbarra;
`DEV=2` = Soundbar közvetlenül, USB-C-n). A futó lejátszás útvonalát a
Hibaelhárítás ablak **Hang → TV** / **Hang → Soundbar** gombja váltja
(`audio-routing.sh tv|bar`, az mpv `/tmp/mpvsocket` IPC socketjén), Film / sorozat
módban a státuszsor pedig kiírja, merre megy éppen a hang.

## Biztonságos tesztmód

A program támogat olyan tesztmódot, amelyben kiírja és naplózza a futtatandó parancsokat, de nem módosítja ténylegesen a kijelzőbeállításokat — és a profilváltás utáni plasmashell-újraindítást sem futtatja le ténylegesen, csak logolja.

Ez használható például:

```bash
monitor-config --dry
```

vagy a fejlesztői konfigurációban a `DRY_RUN` beállítással.

A tesztmód különösen hasznos új profilok, másik gép vagy új kijelzőkiosztás ellenőrzéséhez.

## Parancssori kapcsolók

```bash
monitor-config                                  # grafikus felület
monitor-config film                             # profil alkalmazása ablak nélkül (rövid névvel)
monitor-config --apply "Laptop + TV + Soundbar"  # ugyanez belső profilnévvel
monitor-config --list                           # a profilok rövid neve és leírása
monitor-config --status                         # a jelenlegi profil megjelenített neve (pl. „Laptop mód”)
monitor-config --version                        # a telepített verziószám
monitor-config --restart-shell                  # asztal-helyreállítás: csak a plasmashell újraindítása
monitor-config --settings                       # csak a Beállítások ablak
monitor-config --dry                            # tesztmód, a parancsok csak naplózódnak
```

Az `--apply` rövid nevet (`laptop`, `film`/`tv`) vagy belső profilnevet vár (lásd a Profilok táblázatát). Ismeretlen név esetén kilistázza a választható (aktív) profilokat és hibakóddal lép ki; inaktív profil alkalmazásakor az okát írja ki.

## Plasma widget (Kijelző váltó)

A csomag egy Plasma 6 panel-widgetet (plasmoid) is telepít `Kijelző váltó` néven (`org.szaboger.kijelzovalto`).

Mit tud:

- a jelenlegi profil kijelzése (`monitor-config --status`);
- profilváltó gombok (Laptop mód / Film / sorozat mód; a Zene gomb inaktív, tooltippel) — a gomb a `monitor-config --apply "<belső név>"` parancsot hívja, a váltási logika tehát egy helyen, a programban marad;
- „Asztal helyreállítása” (`monitor-config --restart-shell`) és „Főablak megnyitása” gomb;
- fogaskerék ikon a címsorban: a Beállítások ablak (`monitor-config --settings`);
- állapotsorok: HDMI kimenet (`kscreen-doctor -o`), Soundbar sink állapota (`pactl`, ugyanazokkal a kulcsszavakkal, mint az `audio_switch.py`), eDP panel háttérvilágítása;
- kapcsoló a laptop kijelző idle-elsötétítéséhez (`edp-blank.service` felhasználói systemd-szolgáltatás, a ThinkPad-csomag telepíti);
- a widget alján a telepített verziószám (`monitor-config --version`).

A `--status` egy Python-indítás, ezért félpercenként, a popup megnyitásakor és profilváltás után fut; a könnyebb állapotsorok nyitott popup mellett 5 másodpercenként frissülnek.

Forrás:

```text
packaging/deb/root/usr/share/plasma/plasmoids/org.szaboger.kijelzovalto/
├── metadata.json          # a Version-t a build_deb.sh tölti ki (version_info.APP_VERSION)
└── contents/ui/main.qml
```

Telepítés: a `.deb` a widgetet a `/usr/share/plasma/plasmoids/` alá teszi, a `postinst` pedig lefuttatja a `kbuildsycoca6 --noincremental` parancsot, így a futó Plasma munkamenet is megtalálja (a `prerm` eltávolításkor ugyanezt teszi).

Panelhez adás: jobb klikk a panelen → **Widgetek hozzáadása…** → keresés: `Kijelző váltó` → húzd a panelre.

Módosítás után a widgetet újra kell építeni és telepíteni (`packaging/deb/build_deb.sh`, majd `sudo apt install ./dist/monitor-config-ThinkPad-<verzió>.deb`); a már futó widget a plasmashell újraindítása után tölti be az új QML-t:

```bash
monitor-config --restart-shell
```

## Telepítés

A program Debian-alapú rendszeren `.deb` csomagból telepíthető.

Csomag építése a projekt gyökeréből (kimenet: `dist/monitor-config-ThinkPad-<verzió>.deb`):

```bash
packaging/deb/build_deb.sh
```

Telepítés helyi csomagból:

```bash
sudo apt install ./dist/monitor-config-ThinkPad-<verzió>.deb
```

Telepítés után indítható:

```bash
monitor-config
```

A grafikus alkalmazás az alkalmazásmenüből is elérhető.

## APT-szoftverforrás

A telepített csomag tartalmazhatja a Monitor-config APT-szoftverforrásának beállítását is.

A forrás ellenőrzése:

```bash
sudo apt update
```

Ha a szoftverforrás helyesen van telepítve, az `apt update` kimenetében megjelenik a Monitor-config tárolója és az aktuális kiadási csatorna.

## Függőségek

A futási függőségek a `packaging/deb/control` szerint:

```text
python3
python3-pyside6.qtcore
python3-pyside6.qtgui
python3-pyside6.qtwidgets
bash
libkscreen-bin          # kscreen-doctor
plasma-workspace        # ajánlott (Recommends)
```

Kézi telepítés:

```bash
sudo apt install python3-pyside6.qtcore python3-pyside6.qtgui python3-pyside6.qtwidgets libkscreen-bin
```

Opcionális: a hangváltáshoz `pactl` (`pulseaudio-utils`, PipeWire mellett is), az értesítésekhez `python3-gi` + `gir1.2-notify-0.7` vagy `libnotify-bin` (`notify-send`).

## Projektstruktúra

```text
Monitor-Config/
├── main.py                     # belépési pont, parancssori kapcsolók
├── monitor_config/
│   ├── app.py                  # profil → kscreen-doctor parancs, szerepek azonosítása
│   ├── main_window.py          # grafikus felület (PySide6)
│   ├── cli.py                  # ablak nélküli --apply / --status / --version / --restart-shell
│   ├── troubleshoot_window.py  # hibaelhárító ablak (+ Hang → TV / Soundbar gombok)
│   ├── about.py                # Névjegy ablak (a szövege is itt van)
│   ├── settings_window.py      # Beállítások ablak (bal: menüpontok, jobb: oldalak)
│   ├── settings.py             # felhasználói beállítások (settings.json)
│   ├── setup_dialog.py         # első kijelzőfelvétel párbeszédablak
│   ├── audio_switch.py         # hangkimenet-váltás (pactl)
│   ├── autodetect.py           # aktuális profil felismerése
│   ├── kscreen_input.py        # kscreen-doctor kimenet értelmezése, mentett állapot
│   ├── continuous_monitor.py   # folyamatos háttér-diagnosztika
│   ├── plasma_utils.py         # plasmashell biztonságos újraindítása
│   ├── notifications.py        # asztali értesítések
│   ├── profiles.py             # profildefiníciók
│   ├── command_utils.py        # külső parancsok futtatása
│   ├── log_utils.py, config.py # naplózás, útvonalak, DRY_RUN
│   ├── version_info.py         # verzió (APP_VERSION) — egyetlen forrás
│   └── assets/icons/
├── audio-routing.sh            # mpv hangkimenet váltása (tv / bar), ThinkPad
├── build_venv.sh               # fejlesztői .venv + PySide6
├── packaging/deb/
│   ├── build_deb.sh, control, postinst, prerm
│   └── root/                   # /usr/bin/monitor-config, .desktop, plasmoid, edp-blank, metainfo
├── changelog.md
└── README.md
```

## Naplózás

A program működése naplófájlban követhető.

A napló tartós helyen van (újraindítás után is megmarad):

```text
~/.local/state/monitor-config/monitor_config.log
~/.local/state/monitor-config/continuous_monitor.log
```

Élő megfigyeléshez:

```bash
tail -f ~/.local/state/monitor-config/monitor_config.log
```

A napló többek között tartalmazhatja:

- az észlelt munkamenetet;
- a felismerés forrását;
- a csatlakoztatott kimeneteket;
- a kiválasztott profilt;
- a futtatott vagy tesztmódban csak kiírt parancsokat;
- az esetleges hibákat.

## Hibakeresés

Elsőként az alábbi parancsok kimenetét érdemes ellenőrizni.

```bash
echo "$XDG_SESSION_TYPE"
kscreen-doctor -o
monitor-config --status
```

A munkamenet típusa (`echo "$XDG_SESSION_TYPE"`) csak tájékoztató jellegű, a program viselkedését nem befolyásolja.

Programindítás terminálból:

```bash
monitor-config
```

Így az indulás közben keletkező hibák közvetlenül is láthatók.

## Fejlesztési irányok

Tervezett vagy lehetséges további fejlesztések:

- további gép- és kijelzőprofilok;
- profilok külső konfigurációs fájlba szervezése;
- `--about` és további diagnosztikai kapcsolók;
- egyszerűbb egyéni profilkészítés;
- stabilabb és külön kezelhető audioprofilok.

## Megjegyzés

A projekt saját hardverkörnyezethez készült, ezért más gépen a profilok és kimenetnevek módosítására lehet szükség — bár a szerep-alapú felismerés miatt ez a legtöbb esetben magától is működik.

Új gépen vagy új kijelzőkiosztással először mindig a biztonságos tesztmód használata javasolt.
