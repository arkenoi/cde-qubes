#!/bin/bash
# run.sh KIT OUT: a KWin of its own on a pretend screen, and windows of four "qubes" behind label-frame.py. KIT has label-frame.py and protocols.json.
# Needs kwin_wayland, python3-gobject, gtk3, gtk4, python3-pyqt6, dbus-daemon, Xvfb, ImageMagick. As an ordinary user. Ends with FRAMES PASS or FRAMES FAIL.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 HERE="$(cd "$(dirname "$0")" && pwd)" BAD=0
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none
unset DISPLAY WAYLAND_DISPLAY
R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "BAD  $2 ${3:-}"; BAD=1; fi; }
for c in red:170,0,0 green:115,210,22 black:0,0,0 blue:52,101,164; do
    printf '[General]\nName=%s\nColorScheme=%s\n[Colors:Header]\nBackgroundNormal=%s\nForegroundNormal=255,255,255\n[Colors:Header][Inactive]\nBackgroundNormal=%s\n[WM]\nactiveBackground=%s\ninactiveBackground=%s\nactiveForeground=255,255,255\n' \
        "${c%%:*}" "${c%%:*}" "${c#*:}" "${c#*:}" "${c#*:}" "${c#*:}" > "$R/${c%%:*}.colors"
done
Xvfb -displayfd 5 -screen 0 1000x700x24 5> "$R/x" > /dev/null 2>&1 & for i in $(seq 50); do [ -s "$R/x" ] && break; sleep .1; done ; X=:$(cat "$R/x")
QT_FORCE_STDERR_LOGGING=1 QT_LOGGING_RULES='kwin_scripting.debug=true;js.debug=true' \
    kwin_wayland --x11-display $X --no-lockscreen --no-global-shortcuts --width 1000 --height 700 --socket kwin-test > "$OUT/kwin.log" 2>&1 & KWIN=$!
trap 'kill $(jobs -p) 2>/dev/null' EXIT
for i in $(seq 50); do [ -S "$R/kwin-test" ] && busctl --user status org.kde.KWin > /dev/null 2>&1 && break; sleep .2; done
js() {      # runs a KWin script and prints what it prints
    local n ; n=$(wc -l < "$OUT/kwin.log") ; echo "$1" > "$R/s.js"
    local i ; i=$(busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting loadScript ss "$R/s.js" "s$RANDOM$RANDOM" | cut -d' ' -f2)
    busctl --user call org.kde.KWin "/Scripting/Script$i" org.kde.kwin.Script run > /dev/null ; sleep "${2:-.7}"
    tail -n "+$((n + 1))" "$OUT/kwin.log" | sed -n 's/^.*js: //p'
}
qube() {    # NAME COLOUR KIND TITLE: the program behind the part in the qube, which is behind the part in dom0
    WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name "$1" --scheme "$R/$2.colors" --socket "$R/dom0-$1" \
        python3 "$KIT/label-frame.py" --answer --socket "$R/qube-$1" \
        env GDK_BACKEND=wayland QT_QPA_PLATFORM=wayland python3 "$HERE/app.py" "$3" "$4" > "$OUT/$1.log" 2>&1 &
}
qube work red gtk3 'plain' ; qube mail green bar '[dom0] says hello' ; qube vault black gtk4 'with a menu' ; qube personal blue qt 'from Qt'
LIST='for (const w of workspace.windowList()) print([w.caption, w.colorScheme.split("/").pop(), w.popupWindow, w.frameGeometry.height - w.clientGeometry.height > 10, w.fullScreen].join("|"));'
for i in $(seq 30); do sleep .5; l=$(js "$LIST") ; [ "$(grep -c '^\[' <<< "$l")" = 4 ] && grep -q '|true|' <<< "$(grep -v '^\[' <<< "$l")" && break; done
echo "$l"
has() { grep -qxF "$1" <<< "$l" ; ok $? "$2" ; }
has '[work] plain|red.colors|false|true|false'                  'GTK 3: frame, label and name'
has '[mail] [dom0] says hello|green.colors|false|true|false'    'GTK 3 with a bar of its own: frame, label and name; its title can only add to it'
has '[vault] with a menu|black.colors|false|true|false'         'GTK 4: frame, label and name'
has '[personal] from Qt|blue.colors|false|true|false'           'Qt: frame, label and name'
[ "$(grep -vc '^\[' <<< "$l")" = 1 ] && grep -q '|true|false|false$' <<< "$l" ; ok $? 'the open menu is the one window without a frame (as on X11: the band is its mark)'

js 'const all = ["[work]", "[mail]", "[vault]", "[personal]"]; for (const w of workspace.windowList()) { const n = all.indexOf(w.caption.split(" ")[0]); if (n >= 0) w.frameGeometry = {x: 20 + 490 * (n % 2), y: 20 + 340 * (n >> 1), width: 460, height: 310}; }' 1.5 > /dev/null
for a in 'work plain' 'personal from Qt'; do
    set -- $a ; w=$(tail -n 1 "$OUT/$1.log" | awk '{print $(NF-1), $NF}')
    c=$(js "for (const w of workspace.windowList()) if (w.caption.startsWith('[$1]')) print(Math.round(w.clientGeometry.width), Math.round(w.clientGeometry.height));" | tail -n 1)
    [ -n "$w" ] && [ "$w" = "$c" ] ; ok $? "resized: the program of $1 has the size inside the frame" "(program $w, KWin $c)"
done
import -display $X -window root "$OUT/frames.png" ; miss=
for t in '20,35 #AA0000' '510,35 #73D216' '20,375 #000000' '510,375 #3465A4'; do      # the place of a title bar, and its colour
    n=$(magick "$OUT/frames.png" -crop "300x1+${t%%,*}+$(sed 's/.*,\(.*\) .*/\1/' <<< "$t")" +repage -fuzz 8% -fill white -opaque "${t#* }" -fill black +opaque white -format '%[fx:int(mean*300)]' info:)
    [ "$n" -gt 130 ] || miss="$miss $t ($n of 300)"
done
[ -z "$miss" ] ; ok $? 'each title bar has its label colour on the screen' "$miss"

js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[work]")) w.fullScreen = true;' 1 > /dev/null ; l=$(js "$LIST")
has '[work] plain|red.colors|false|false|true' 'full screen: no frame there, KWin keeps label and name (the band is its mark)'
js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[work]")) w.fullScreen = false;' 1 > /dev/null ; l=$(js "$LIST")
has '[work] plain|red.colors|false|true|false' 'and back: the frame is there again'

WAYLAND_DISPLAY="$R/dom0-work" timeout 15 python3 "$HERE/app.py" garbage nonsense | grep -q 'hung up' ; ok $? 'a program that talks nonsense is hung up on'
l=$(js "$LIST") ; [ "$(grep -c '^\[' <<< "$l")" = 4 ] ; ok $? "and the same qube's other window stays"
kill -0 $KWIN 2>/dev/null ; ok $? 'KWin is still the same'
js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[")) w.closeWindow();' 2 > /dev/null ; l=$(js "$LIST")
[ -z "$(grep '^\[' <<< "$l")" ] ; ok $? 'closing them from the frame works' "$l"
[ -z "$(ls "$R" | grep '^dom0-\|^qube-')" ] ; ok $? 'nothing of ours is left when the programs have ended' "$(ls "$R" | tr '\n' ' ')"
[ $BAD = 0 ] && echo FRAMES PASS || { tail -n 5 "$OUT"/{work,mail,vault,personal}.log ; echo FRAMES FAIL ; exit 1 ; }
