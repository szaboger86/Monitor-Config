#!/bin/bash
# install_preview.sh
# A stabil (.deb-ből telepített) monitor-config MELLÉ telepít egy
# "monitor-config-preview" változatot a felhasználó saját könyvtárába
# (sudo nélkül), tesztelésre. A stabil változathoz, a plasmoidhoz és a
# Super+P gyorsbillentyűhöz nem nyúl.
#
# Használat:
#   packaging/preview/install_preview.sh            # telepítés / frissítés (Lenovo-ThinkPad-dev)
#   packaging/preview/install_preview.sh <ág|commit> # más ágból / commitból
#   packaging/preview/install_preview.sh --remove   # eltávolítás
#
# A telepített példány egy pillanatkép (git archive): a repóban való
# ágváltás / szerkesztés nem hat rá, amíg újra nem futtatod ezt a scriptet.

set -euo pipefail

NAME="monitor-config-preview"
APP_DIR="$HOME/.local/share/$NAME"
BIN="$HOME/.local/bin/$NAME"
MENU_ENTRY="$HOME/.local/share/applications/$NAME.desktop"
DESKTOP_DIR="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
DESKTOP_ENTRY="$DESKTOP_DIR/$NAME.desktop"

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
REF="${1:-Lenovo-ThinkPad-dev}"

refresh_menu() {
    command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true
    command -v update-desktop-database >/dev/null \
        && update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true
}

if [ "$REF" = "--remove" ]; then
    rm -rf -- "$APP_DIR"
    rm -f -- "$BIN" "$MENU_ENTRY" "$DESKTOP_ENTRY"
    refresh_menu
    echo "Eltávolítva: $NAME (a naplók megmaradtak: ~/.local/state/$NAME)"
    exit 0
fi

COMMIT="$(git -C "$REPO_DIR" rev-parse --short "$REF^{commit}")"
VERSION="$(git -C "$REPO_DIR" show "$REF:monitor_config/version_info.py" \
    | sed -n 's/^APP_VERSION = "\(.*\)"/\1/p')"

# Programfájlok: tiszta pillanatkép a megadott ágból (commitolatlan
# változások nélkül), a régi példány helyére.
rm -rf -- "$APP_DIR"
mkdir -p "$APP_DIR"
git -C "$REPO_DIR" archive "$REF" main.py monitor_config audio-routing.sh \
    | tar -x -C "$APP_DIR"
echo "$REF @ $COMMIT" > "$APP_DIR/PREVIEW_SOURCE"

# Indító: ugyanazzal a rendszer-Pythonnal fut, mint a .deb-es változat.
mkdir -p "$(dirname "$BIN")"
cat > "$BIN" <<EOF
#!/bin/bash
export MONITOR_CONFIG_PREVIEW=1
exec python3 "$APP_DIR/main.py" "\$@"
EOF
chmod 755 "$BIN"

write_desktop_entry() {
    cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=Monitor Config (Előzetes)
GenericName=Kijelző beállítások – teszt
Comment=Monitor Config $VERSION tesztváltozat ($REF @ $COMMIT)
Exec=$BIN
Icon=preferences-desktop-display
Terminal=false
Categories=Settings;HardwareSettings;Qt;
Keywords=monitor;display;kijelző;soundbar;tv;preview;
EOF
    chmod 755 "$1"
}

mkdir -p "$(dirname "$MENU_ENTRY")" "$DESKTOP_DIR"
write_desktop_entry "$MENU_ENTRY"
write_desktop_entry "$DESKTOP_ENTRY"
# KDE: megbízhatónak jelöli az asztali indítót (ne kérdezzen rá indításkor).
command -v gio >/dev/null \
    && gio set "$DESKTOP_ENTRY" metadata::trusted true 2>/dev/null || true

refresh_menu

echo "Telepítve: $NAME $VERSION ($REF @ $COMMIT)"
echo "  program:  $APP_DIR"
echo "  indító:   $BIN"
echo "  menü:     $MENU_ENTRY"
echo "  asztal:   $DESKTOP_ENTRY"
echo "  napló:    ~/.local/state/$NAME/"
