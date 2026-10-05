#!/bin/bash
# audio-routing.sh
# Usage: audio-routing.sh [tv|bar]
#
# Az AMD HDMI-hangvezérlő a PCM-eszközöket csatlakoztatáskor osztja ki,
# így a DEV-sorszám portcsere / újradugás / újraindítás után elcsúszhat.
# Ezért az eszközt az `aplay -l` szerinti név (ELD monitor_name) alapján
# keressük meg: a DEV az adott kártya HDMI-eszközei közötti sorszám (0-tól).

SOCKET=/tmp/mpvsocket
CARD=Generic

if [ ! -S "$SOCKET" ]; then
    echo "HIBA: Nincs lejátszás. Lejátszás alatt használható."
    exit 1
fi

# $1: kis-nagybetű-független, egész szóra illesztett regex a [név] mezőre
# → DEV-sorszám, vagy üres
find_hdmi_dev() {
    local idx
    idx=$(aplay -l 2>/dev/null \
        | grep -E "^card [0-9]+: $CARD .*HDMI" \
        | sed -E 's/.*\[([^]]*)\]$/\1/' \
        | grep -n -i -w -E "$1" \
        | head -1 | cut -d: -f1)
    [ -n "$idx" ] && echo $((idx - 1))
}

case "$1" in
    tv)
        N=$(find_hdmi_dev 'tv')
        LABEL="TV (SPDIF passthrough)"
        ;;
    bar)
        N=$(find_hdmi_dev 'citation|harman|soundbar')
        LABEL="Soundbar (direct)"
        ;;
    *)
        echo "HIBA: érvénytelen paraméter, használat: tv|bar"
        exit 1
        ;;
esac

if [ -z "$N" ]; then
    echo "HIBA: $LABEL nem található az HDMI-hangeszközök között (aplay -l)."
    exit 1
fi
DEV="alsa/hdmi:CARD=$CARD,DEV=$N"

RESULT=$(echo "{ \"command\": [\"set_property\", \"audio-device\", \"$DEV\"] }" | socat - "$SOCKET" 2>&1)

if echo "$RESULT" | grep -q '"error":"success"'; then
    echo "OK: audio route -> $LABEL ($DEV)"
    exit 0
else
    echo "HIBA: Nincs lejátszás. Lejátszás alatt használható."
    exit 1
fi
