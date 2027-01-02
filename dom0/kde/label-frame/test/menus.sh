#!/bin/bash
# menus.sh KIT OUT: menus of GTK 3, GTK 4 and Firefox fill the line in the label's colour, without a black edge, once the qube has gtk3.css, gtk4.css and
# firefox-menus.js. Run as root in a throwaway system (it writes /etc/firefox); needs what run.sh needs, and firefox. Ends with MENUS PASS or MENUS FAIL.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 HERE="$(cd "$(dirname "$0")" && pwd)" BAD=0 LINE=115,210,22
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none ; unset DISPLAY WAYLAND_DISPLAY ; R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
printf '[General]\nName=green\nColorScheme=green\n[Colors:Header]\nBackgroundNormal=%s\nForegroundNormal=255,255,255\n[WM]\nactiveBackground=%s\ninactiveBackground=%s\nactiveForeground=255,255,255\ninactiveForeground=255,255,255\n' $LINE $LINE $LINE > green.colors
Xvfb -displayfd 5 -screen 0 1000x700x24 5> x > /dev/null 2>&1 & for i in $(seq 50); do [ -s x ] && break; sleep .1; done ; X=:$(cat x)
kwin_wayland --x11-display $X --no-lockscreen --no-global-shortcuts --width 1000 --height 700 --socket kwin-test > "$OUT/kwin-menus.log" 2>&1 &
trap 'kill $(jobs -p) 2>/dev/null' EXIT
for i in $(seq 50); do [ -S kwin-test ] && busctl --user status org.kde.KWin > /dev/null 2>&1 && break; sleep .2; done
pref=/etc/firefox/defaults/pref/label-frame.js
menu() {    # KIND on|off: a picture of the program's menu, and whether the edge inside the line is black
    local n="$1-$2" run=(python3 "$HERE/menu.py" "$1") p
    rm -f "$pref" "$XDG_CONFIG_HOME"/gtk-?.0/gtk.css
    if [ "$2" = on ]; then
        mkdir -p "$XDG_CONFIG_HOME"/gtk-{3,4}.0 "${pref%/*}" ; for v in 3 4; do cp "$HERE/../gtk$v.css" "$XDG_CONFIG_HOME/gtk-$v.0/gtk.css" ; done ; cp "$HERE/../firefox-menus.js" "$pref"
    fi
    [ "$1" != firefox ] || { mkdir "prof-$n" ; echo '<title>menu</title><body style="background:#fff">' > menu.html ; run=(env HOME="$R" MOZ_ENABLE_WAYLAND=1 WAYLAND_DEBUG=client firefox --no-remote --profile "$R/prof-$n" "file://$R/menu.html") ; }
    WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name work --scheme "$R/green.colors" --socket "$R/dom0-$n" \
        python3 "$KIT/label-frame.py" --answer --socket "$R/qube-$n" env GDK_BACKEND=wayland "${run[@]}" > "$OUT/menu-$n.log" 2>&1 & p=$!
    if [ "$1" = firefox ]; then sleep 20 ; else sleep 4 ; fi
    DISPLAY=$X import -window root "before-$n.png"
    DISPLAY=$X xdotool mousemove 500 400 click 3 ; sleep 3 ; DISPLAY=$X import -window root "$OUT/menu-$n.png" ; kill $p ; sleep 1
    python3 -I - "before-$n.png" "$OUT/menu-$n.png" "$2" <<'P'
import subprocess, sys
def rgb(f):
    w, h = map(int, subprocess.run(['identify', '-format', '%w %h', f], capture_output=True, text=True).stdout.split())
    b = subprocess.run(['convert', f, '-depth', '8', 'rgb:-'], capture_output=True).stdout
    return w, h, lambda x, y: tuple(b[(y * w + x) * 3:(y * w + x) * 3 + 3])
w, h, old = rgb(sys.argv[1]); w, h, new = rgb(sys.argv[2])
line = [(x, y) for y in range(h) for x in range(w) if new(x, y) != old(x, y) and new(x, y) == (115, 210, 22)]
if len(line) < 300: print('no menu'); sys.exit(1)
l, r, t, b = min(p[0] for p in line), max(p[0] for p in line), min(p[1] for p in line), max(p[1] for p in line)
while new(l, (t + b) // 2) == (115, 210, 22): l += 1
while new(r, (t + b) // 2) == (115, 210, 22): r -= 1
while new((l + r) // 2, t) == (115, 210, 22): t += 1
while new((l + r) // 2, b) == (115, 210, 22): b -= 1
edge = [new(x, y) for x in range(l, r + 1) for y in (t, b)] + [new(x, y) for y in range(t, b + 1) for x in (l, r)]
black = sum(max(c) < 40 for c in edge)
print('menu %dx%d, black in its edge: %d of %d' % (r - l + 1, b - t + 1, black, len(edge)))
sys.exit((black > 0) == (sys.argv[3] == 'on'))
P
    [ $? = 0 ] ; r=$? ; [ "$1" != firefox ] || grep -a "get_popup\|get_subsurface\|set_window_geometry\|get_toplevel\|popup.*configure\|set_position" "$OUT/menu-$n.log" | tail -n 30 | cut -c1-160 | sed 's/^/DBG /'
    if [ $r = 0 ]; then echo "ok   $1, settings $2" ; else echo "BAD  $1, settings $2" ; BAD=1 ; echo "picture, base64: $(convert "$OUT/menu-$n.png" -resize 60% -quality 60 jpg:- | base64 -w0)" ; fi
}
for k in gtk3 gtk4 ${MENUS_TOO-firefox}; do menu $k off ; menu $k on ; done
[ $BAD = 0 ] && echo "MENUS PASS" || { echo "MENUS FAIL" ; exit 1 ; }
