#!/bin/bash
# audio-routing.sh
# Usage: audio-routing.sh [tv|bar]

SOCKET=/tmp/mpvsocket

if [ ! -S "$SOCKET" ]; then
    echo "HIBA: Nincs lejátszás. Lejátszás alatt használható."
    exit 1
fi

case "$1" in
    tv)
        DEV="alsa/hdmi:CARD=Generic,DEV=1"
        LABEL="TV (SPDIF passthrough)"
        ;;
    bar)
        DEV="alsa/hdmi:CARD=Generic,DEV=2"
        LABEL="Soundbar (direct)"
        ;;
    *)
        echo "HIBA: érvénytelen paraméter, használat: tv|bar"
        exit 1
        ;;
esac

RESULT=$(echo "{ \"command\": [\"set_property\", \"audio-device\", \"$DEV\"] }" | socat - "$SOCKET" 2>&1)

if echo "$RESULT" | grep -q '"error":"success"'; then
    echo "OK: audio route -> $LABEL"
    exit 0
else
    echo "HIBA: Nincs lejátszás. Lejátszás alatt használható."
    exit 1
fi
