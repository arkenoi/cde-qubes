#!/bin/bash
# run.sh BUILDDIR OUTDIR PALETTE-SCRIPT: the built frame in KWin, which runs as a window on virtual X servers, as root in a container.
# PALETTE-SCRIPT is Qubes' own qubes-generate-color-palette; a stand-in gives it the label colours.
# Three KWins at once: clicks on the buttons; pictures with the real title font; the same with a small font, to compare with mwm.
set -e
HERE="$(cd "$(dirname "$0")" && pwd)" ; B="$1" ; O="$2" ; GEN="$3"
export LC_ALL=C.UTF-8 KWIN_COMPOSE=Q XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true
export QT_PLUGIN_PATH=/tmp/plug QT_FORCE_STDERR_LOGGING=1
mkdir -p "$O" /tmp/plug/org.kde.kdecoration3 /tmp/stub ; mkdir -p -m 1777 /tmp/.X11-unix
cp "$B/org.kde.cdeframe.so" /tmp/plug/org.kde.kdecoration3/
cat > /tmp/stub/qubesadmin.py <<'P'
class L:
    def __init__(self, c): self.color = c
class Qubes:
    labels = {k: L(v) for k, v in dict(red="0xcc0000", orange="0xf57900", yellow="0xedd400", green="0x73d216",
        gray="0x555753", blue="0x3465a4", purple="0x75507b", black="0x000000").items()}
P
KWIN=$(command -v kwin_wayland) ; "$KWIN" --version || true

session() {    # NAME SCREEN FONT RIGHT-BUTTONS COMMAND
    local x
    export HOME=/tmp/h-$1 XDG_RUNTIME_DIR=/tmp/rt-$1 XDG_DATA_HOME=/tmp/h-$1/data XDG_CONFIG_HOME=/tmp/h-$1/config OUTER=:$2
    mkdir -p "$O/$1" "$XDG_DATA_HOME" "$XDG_CONFIG_HOME" ; mkdir -p -m 700 "$XDG_RUNTIME_DIR"
    PYTHONPATH=/tmp/stub python3 "$GEN"
    printf '[org.kde.kdecoration2]\nlibrary=org.kde.cdeframe\ntheme=\nButtonsOnLeft=M\nButtonsOnRight=%s\nCloseOnDoubleClickOnMenu=true\n[Compositing]\nBackend=QPainter\n' "$4" > "$XDG_CONFIG_HOME/kwinrc"
    # dom0's own colours: what an ordinary KDE colour scheme leaves here. They must not reach a qube's frame.
    printf '[WM]\nactiveBackground=174,178,195\nactiveForeground=0,0,0\ninactiveBackground=153,153,153\ninactiveForeground=255,255,255\nactiveFont=%s\n' "$3" > "$XDG_CONFIG_HOME/kdeglobals"
    Xvfb "$OUTER" -screen 0 800x600x24 >/dev/null 2>&1 & x=$! ; sleep 1
    timeout 100 dbus-run-session -- "$KWIN" --xwayland --x11-display "$OUTER" --width 800 --height 600 --no-lockscreen \
        --exit-with-session "sh -c 'python3 $HERE/$5 $O/$1 > $O/$1/output.txt 2>&1'" > "$O/$1/kwin.log" 2>&1 || echo "$1: KWin ended with $?"
    kill $x
}
SMALL="DejaVu Sans,8"
( session clicks 99 "$SMALL" IAX clicks.py ) &
( session pictures 98 "${TITLE_FONT:-Charis SIL,10}" IA scene.py ) &
( session small 97 "$SMALL" IA scene.py ) &
wait
grep -E "ecoration|cdeframe" "$O"/*/kwin.log || true
cat "$O"/*/output.txt
bad=0
[ "$(grep -c ^ok "$O/clicks/output.txt")" = 14 ] || bad=1
python3 -W ignore "$HERE/check.py" "$O/pictures" || bad=1
python3 "$HERE/compare.py" "$O/small" "$HERE/mwm" || bad=1
[ $bad = 0 ] && echo "ALL PASS" ; exit $bad
