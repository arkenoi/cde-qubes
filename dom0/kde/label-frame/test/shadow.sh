#!/bin/bash
# shadow.sh KIT OUT CHROMIUM [FLAGS...]: Chromium behind no-shadow.py (with label-frame.py and protocols.json in KIT): no black edge in its window and its menu, and the mouse is where it points.
# NO_MENU=1 leaves the menu out, for clumsy.py in place of Chromium. Needs what run.sh needs, and xdotool. Ends with SHADOW PASS or SHADOW FAIL; the pictures stay in OUT.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 ; shift 2 ; BAD=0 LINE=115,210,22
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none ; unset DISPLAY WAYLAND_DISPLAY ; R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "BAD  $2 ${3:-}"; BAD=1; fi; }
printf '[General]\nName=green\nColorScheme=green\n[Colors:Header]\nBackgroundNormal=%s\nForegroundNormal=255,255,255\n[WM]\nactiveBackground=%s\ninactiveBackground=%s\nactiveForeground=255,255,255\ninactiveForeground=255,255,255\n' $LINE $LINE $LINE > green.colors
Xvfb -displayfd 5 -screen 0 1400x1000x24 5> x > /dev/null 2>&1 & for i in $(seq 50); do [ -s x ] && break; sleep .1; done ; X=:$(cat x)
QT_FORCE_STDERR_LOGGING=1 QT_LOGGING_RULES='js.debug=true;qml.debug=true;kwin_scripting.debug=true' kwin_wayland --x11-display $X --no-lockscreen --no-global-shortcuts --width 1400 --height 1000 --socket kwin-test > "$OUT/kwin-shadow.log" 2>&1 &
trap 'kill $(jobs -p) 2>/dev/null' EXIT
for i in $(seq 50); do [ -S kwin-test ] && busctl --user status org.kde.KWin > /dev/null 2>&1 && break; sleep .2; done
js() { echo "for (const w of workspace.stackingOrder) if (w.normalWindow) { $1 }" > s.js ; local i ; i=$(busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting loadScript ss "$R/s.js" "s$RANDOM$RANDOM" | cut -d' ' -f2) ; busctl --user call org.kde.KWin "/Scripting/Script$i" org.kde.kwin.Script run > /dev/null ; sleep "${2:-1.5}" ; }
cat > page.html <<'P'
<title>page</title><body style="background:#fff;margin:0"><script>
function dot(e) { const d = document.createElement('div'); d.style = 'position:fixed;width:12px;height:12px;background:#ff00ff;left:' + (e.clientX - 6) + 'px;top:' + (e.clientY - 6) + 'px'; document.body.replaceChildren(d) }
addEventListener('click', dot)</script>
P
WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name work --scheme "$R/green.colors" --socket "$R/d" \
    python3 "$KIT/no-shadow.py" --answer --socket "$R/q" env WAYLAND_DEBUG=client "$@" --ozone-platform=wayland --no-first-run --user-data-dir="$R/prof" --window-size=640,440 "file://$R/page.html" > "$OUT/shadow.log" 2>&1 &
sleep 8
look() {    # NAME: inside the frame nothing at the edges is black; a click leaves its mark where the mouse is
    js 'const c = w.clientGeometry; print("GEOMETRY " + [c.x, c.y, c.width, c.height].join(" "))' .3
    read -r gx gy gw gh <<< "$(grep -o 'GEOMETRY .*' "$OUT/kwin-shadow.log" | tail -n 1 | cut -d' ' -f2-)"
    px=$((gx + gw / 3)) py=$((gy + gh * 3 / 4)) ; DISPLAY=$X xdotool mousemove $px $py click 1 ; sleep 1 ; DISPLAY=$X import -window root "$OUT/shadow-$1.png"
    python3 -I - "$OUT/shadow-$1.png" $gx $gy $gw $gh $px $py <<'P'
import subprocess, sys
f, (x, y, w, h, px, py) = sys.argv[1], map(int, sys.argv[2:])
W, H = map(int, subprocess.run(['identify', '-format', '%w %h', f], capture_output=True, text=True).stdout.split())
b = subprocess.run(['convert', f, '-depth', '8', 'rgb:-'], capture_output=True).stdout
at = lambda i, j: tuple(b[(j * W + i) * 3:(j * W + i) * 3 + 3])
x1, y1 = min(x + w, W) - 3, min(y + h, H) - 3
edge = [at(i, j) for i in range(x + 3, x1) for j in (y + 3, y1)] + [at(i, j) for j in range(y + 3, y1) for i in (x + 3, x1)]
black = sum(max(c) < 40 for c in edge)
marks = [(i, j) for j in range(max(py - 60, 0), min(py + 60, H)) for i in range(max(px - 60, 0), min(px + 60, W)) if at(i, j) == (255, 0, 255)]
off = (sum(m[0] for m in marks) / len(marks) - px, sum(m[1] for m in marks) / len(marks) - py) if marks else None
print('     window %dx%d at %d,%d: black in its edge %d of %d; the click is off by %s' % (w, h, x, y, black, len(edge), off and '%.1f, %.1f' % off))
sys.exit(black > 0 or not off or max(map(abs, off)) > 2.5)
P
    ok $? "$1"
}
look plain
js 'w.setMaximize(true, true)' ; look maximized
js 'w.setMaximize(false, false)' ; look restored
js 'w.frameGeometry = {x: 100, y: 60, width: 720, height: 560}' ; look resized
js 'w.setMaximize(true, true)' ; look 'maximized again' ; js 'w.setMaximize(false, false)' ; look 'restored again'
if [ -z "${NO_MENU:-}" ]; then
DISPLAY=$X xdotool mousemove $px $((gy + gh - 40)) ; sleep .5 ; DISPLAY=$X import -window root before.png ; DISPLAY=$X xdotool click 3 ; sleep 1.5 ; DISPLAY=$X import -window root "$OUT/shadow-menu.png"
python3 -I - before.png "$OUT/shadow-menu.png" <<'P'
import subprocess, sys
W, H, L = 1400, 1000, (115, 210, 22)
old, new = (subprocess.run(['convert', f, '-depth', '8', 'rgb:-'], capture_output=True).stdout for f in sys.argv[1:])
at = lambda b, i, j: tuple(b[(j * W + i) * 3:(j * W + i) * 3 + 3])
line = [(i, j) for j in range(H) for i in range(W) if at(new, i, j) == L != at(old, i, j)]
if len(line) < 300: sys.exit('no menu')
x0, x1, y0, y1 = min(p[0] for p in line) + 2, max(p[0] for p in line) - 2, min(p[1] for p in line) + 2, max(p[1] for p in line) - 2
edge = [at(new, i, j) for i in range(x0, x1 + 1) for j in (y0, y1)] + [at(new, i, j) for j in range(y0, y1 + 1) for i in (x0, x1)]
black = sum(max(c) < 40 for c in edge)
print('     menu %dx%d: black in its edge %d of %d, its round corners' % (x1 - x0 + 1, y1 - y0 + 1, black, len(edge)))
sys.exit(black > len(edge) * .05)
P
ok $? 'menu'
do_() { DISPLAY=$X xdotool "$@" ; sleep .7 ; }
opened() { grep -c 'get_popup' "$OUT/shadow.log" ; }      # so far
many() { [ $(($(opened) - had)) -ge $1 ] ; ok $? "$2" "only $(($(opened) - had))" ; }
do_ key Escape ; look 'menu closed with Escape'
had=$(opened) ; do_ mousemove $px $py click 3 ; do_ mousemove $((gx + 20)) $((gy + gh - 20)) click 1 ; many 1 'second menu' ; look 'menu closed with a click beside it'
had=$(opened) ; do_ key alt+f ; for i in 1 2 3 4 5 6 7 8; do do_ key Down ; do_ key Right ; do_ key Left ; done ; many 3 'menus within a menu' ; do_ key Escape ; do_ key Escape ; look 'all menus closed'
had=$(opened) ; for x in 20 55 90 150 20; do do_ mousemove $((gx + x)) $((gy + 60)) ; do_ mousemove_relative 2 1 ; sleep 1 ; done ; many 1 'tooltips' ; look 'tooltips gone'
fi
grep -q 'Traceback\|^label-frame: ' "$OUT/shadow.log" ; [ $? != 0 ] ; ok $? 'no complaints'
[ $BAD = 0 ] && echo "SHADOW PASS" || { grep "label-frame" "$OUT/shadow.log" | tail -n 5 ; echo "picture, base64: $(convert "$OUT/shadow-plain.png" -resize 50% -quality 60 jpg:- | base64 -w0)" ; } ; [ $BAD = 0 ] || { echo "SHADOW FAIL" ; exit 1 ; }
