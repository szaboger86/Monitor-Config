#!/bin/bash

set -e
# Mindig a projekt gyökeréből dolgozunk, akkor is,
# ha a scriptet a packaging/deb mappából indítjuk.
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"
cd "$PROJECT_ROOT"

# Név, verzió:
# A verziószám egyetlen forrásból, a monitor_config/version_info.py
# APP_VERSION értékéből származik - máshova (control, ez a script) ne
# kerüljön kézzel beírt verziószám, mindig innen töltődik be.
PACKAGE_NAME="monitor-config"
VERSION="$(python3 -c 'from monitor_config.version_info import APP_VERSION; print(APP_VERSION)')"
BUILD_DIR="build/${PACKAGE_NAME}_${VERSION}_all"
OUTPUT_DIR="dist"

rm -rf build
mkdir -p "$BUILD_DIR/DEBIAN"
mkdir -p "$OUTPUT_DIR"

cp packaging/deb/control "$BUILD_DIR/DEBIAN/control"
sed -i "s/@VERSION@/${VERSION}/" "$BUILD_DIR/DEBIAN/control"
cp packaging/deb/postinst "$BUILD_DIR/DEBIAN/postinst"
cp packaging/deb/prerm "$BUILD_DIR/DEBIAN/prerm"
cp -a packaging/deb/root/. "$BUILD_DIR/"
# A plasmoid verziója is a version_info.APP_VERSION-ból töltődik, mint a control-é.
sed -i "s/@VERSION@/${VERSION}/" "$BUILD_DIR/usr/share/plasma/plasmoids/org.szaboger.kijelzovalto/metadata.json"

# Programfájlok csomagolása
mkdir -p "$BUILD_DIR/usr/share/monitor-config"

cp main.py "$BUILD_DIR/usr/share/monitor-config/main.py"
cp -a monitor_config "$BUILD_DIR/usr/share/monitor-config/"
find "$BUILD_DIR/usr/share/monitor-config/monitor_config" -name "__pycache__" -type d -exec rm -rf {} +

find "$BUILD_DIR" -type d -exec chmod 755 {} \;

# jogosultság beállítása
chmod 755 "$BUILD_DIR/DEBIAN/postinst"
chmod 755 "$BUILD_DIR/DEBIAN/prerm"
chmod 755 "$BUILD_DIR/usr/bin/monitor-config"
chmod 644 "$BUILD_DIR/usr/share/monitor-config/main.py"
find "$BUILD_DIR/usr/share/monitor-config/monitor_config" -type f -exec chmod 644 {} \;
find "$BUILD_DIR/usr/share/monitor-config/monitor_config" -type d -exec chmod 755 {} \;
chmod 644 "$BUILD_DIR/usr/share/applications/monitor-config.desktop"
chmod 644 "$BUILD_DIR/usr/share/plasma/plasmoids/org.szaboger.kijelzovalto/metadata.json"
chmod 644 "$BUILD_DIR/usr/share/plasma/plasmoids/org.szaboger.kijelzovalto/contents/ui/main.qml"

# Kimeneti fájlnév: eszköz (ág) + verzió, pl. monitor-config-LOQ-0.3.0.deb
DEB_FILE="$OUTPUT_DIR/${PACKAGE_NAME}-LOQ-${VERSION}.deb"

dpkg-deb --root-owner-group --build "$BUILD_DIR" "$DEB_FILE"
rm -rf build

echo
echo "Elkészült:"
echo "$DEB_FILE"
