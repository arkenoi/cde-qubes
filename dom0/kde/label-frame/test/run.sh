#!/bin/bash
# run.sh KIT OUT: a KWin of its own on a pretend screen, and windows of four "qubes" behind label-frame.py. KIT has label-frame.py and protocols.json.
# Needs kwin_wayland, python3-gobject, gtk3, gtk4, python3-pyqt6, dbus-daemon, Xvfb, ImageMagick. As an ordinary user. Ends with FRAMES PASS or FRAMES FAIL.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 MENU='#75507B' HERE="$(cd "$(dirname "$0")" && pwd)" BAD=0
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none
unset DISPLAY WAYLAND_DISPLAY
R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "BAD  $2 ${3:-}"; BAD=1; fi; }
for c in red:170,0,0 green:115,210,22 purple:117,80,123 blue:52,101,164; do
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
qube work red gtk3 'plain' ; qube mail green bar '[dom0] says hello' ; qube vault purple gtk4 'with a menu' ; qube personal blue qt 'from Qt'
LIST='for (const w of workspace.windowList()) print([w.caption, w.colorScheme.split("/").pop(), w.popupWindow, w.frameGeometry.height - w.clientGeometry.height > 10, w.fullScreen].join("|"));'
for i in $(seq 30); do sleep .5; l=$(js "$LIST") ; [ "$(grep -c '^\[' <<< "$l")" = 4 ] && grep -q '|true|' <<< "$(grep -v '^\[' <<< "$l")" && break; done
echo "$l"
has() { grep -qxF "$1" <<< "$l" ; ok $? "$2" ; }
has '[work] plain|red.colors|false|true|false'                  'GTK 3: frame, label and name'
has '[mail] [dom0] says hello|green.colors|false|true|false'    'GTK 3 with a bar of its own: frame, label and name; its title can only add to it'
has '[vault] with a menu|purple.colors|false|true|false'         'GTK 4: frame, label and name'
has '[personal] from Qt|blue.colors|false|true|false'           'Qt: frame, label and name'
[ "$(grep -vc '^\[' <<< "$l")" = 1 ] && grep -q '|true|false|false$' <<< "$l" ; ok $? 'the open menu is the one window without a frame'

js 'const all = ["[work]", "[mail]", "[vault]", "[personal]"]; for (const w of workspace.windowList()) { const n = all.indexOf(w.caption.split(" ")[0]); if (n >= 0) w.frameGeometry = {x: 20 + 490 * (n % 2), y: 20 + 340 * (n >> 1), width: 460, height: 310}; }' 1.5 > /dev/null
for a in 'work plain' 'personal from Qt'; do
    set -- $a ; w=$(tail -n 1 "$OUT/$1.log" | awk '{print $(NF-1), $NF}')
    c=$(js "for (const w of workspace.windowList()) if (w.caption.startsWith('[$1]')) print(Math.round(w.clientGeometry.width), Math.round(w.clientGeometry.height));" | tail -n 1)
    [ -n "$w" ] && [ "$w" = "$c" ] ; ok $? "resized: the program of $1 has the size inside the frame" "(program $w, KWin $c)"
done
import -display $X -window root "$OUT/frames.png" ; miss=
for t in '20,35 #AA0000' '510,35 #73D216' '20,375 #75507B' '510,375 #3465A4'; do      # the place of a title bar, and its colour
    n=$(magick "$OUT/frames.png" -crop "300x1+${t%%,*}+$(sed 's/.*,\(.*\) .*/\1/' <<< "$t")" +repage -fuzz 8% -fill black +opaque "${t#* }" -fill white -opaque "${t#* }" -format '%[fx:int(mean*300)]' info:)
    [ "$n" -gt 130 ] || miss="$miss $t ($n of 300)"
done
[ -z "$miss" ] ; ok $? 'each title bar has its label colour on the screen' "$miss"
m=$(js 'for (const w of workspace.windowList()) if (w.popupWindow) print(["menu", w.frameGeometry.x, w.frameGeometry.y, w.frameGeometry.width, w.frameGeometry.height].map(v => typeof v == "number" ? Math.round(v) : v).join(" "));' | tail -n 1)
set -- $m ; miss=
if [ "$#" = 5 ]; then       # the line is at the edge of all that the program draws, its shadow included, so a little outside the menu
    only="-fuzz 3% -fill black +opaque $MENU -fill white -opaque $MENU"
    IFS='x+' read -r w h x y <<< "$(magick "$OUT/frames.png" -crop "$(($4 + 30))x$(($5 + 30))+$(($2 - 15))+$(($3 - 15))" +repage $only -format '%@' info:)"
    x=$((x + $2 - 15)) y=$((y + $3 - 15)) ; [ "$w" -ge "$4" ] && [ "$h" -ge "$5" ] || miss=size
    for t in "${w}x2+$x+$y top" "${w}x2+$x+$((y + h - 2)) bottom" "2x$h+$x+$y left" "2x$h+$((x + w - 2))+$y right"; do
        n=$(magick "$OUT/frames.png" -crop "${t% *}" +repage $only -format '%[fx:int(mean*100)]' info:) ; [ "$n" -gt 98 ] || miss="$miss ${t#* } ($n %)"
    done
else miss='no menu' ; fi
[ -z "$miss" ] ; ok $? 'the open menu has the line in the label colour on all four sides' "$miss; $m"

js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[work]")) w.fullScreen = true;' 1 > /dev/null ; l=$(js "$LIST")
has '[work] plain|red.colors|false|false|true' 'full screen by the user: no frame there, as on X11; KWin keeps label and name'
js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[work]")) w.fullScreen = false;' 1 > /dev/null ; l=$(js "$LIST")
has '[work] plain|red.colors|false|true|false' 'and back: the frame is there again'

WAYLAND_DISPLAY="$R/dom0-work" GDK_BACKEND=wayland python3 "$HERE/app.py" full 'wants it all' > "$OUT/full.log" 2>&1 & F=$! ; sleep 2 ; l=$(js "$LIST")
has '[work] wants it all|red.colors|false|true|false' 'a program that wants the full screen gets a big window with its frame' ; kill $F
raw() { WAYLAND_DISPLAY="$R/dom0-work" timeout 15 python3 "$HERE/app.py" "$@" ; }
o=$(raw offers x) ; x=$(grep -i 'decoration\|shell\|plasma\|kde\|lock\|icon\|capture\|screencast\|input_method\|data_control' <<< "$o" | grep -v zxdg_decoration_manager_v1)
grep -qx xdg_wm_base <<< "$o" && [ -z "$x" ] ; ok $? "a qube isn't offered palettes, panels, lock screens, icons, pictures of the screen" "$x"
grep -q 'still connected' <<< "$o" ; ok $? 'a program that only looks stays connected'
n=$(WAYLAND_DISPLAY="$R/kwin-test" python3 "$HERE/app.py" number x)
raw palette "$n" | grep -q 'hung up' ; ok $? 'a program that asks for the palettes all the same is hung up on'
raw old x | grep -q 'still connected' ; ok $? 'a request newer than agreed is left out, without an end'
raw garbage x | grep -q 'hung up' ; ok $? 'a program that talks nonsense is hung up on'
l=$(js "$LIST") ; [ "$(grep -c '^\[' <<< "$l")" = 4 ] ; ok $? "and the same qube's other window stays"
kill -0 $KWIN 2>/dev/null ; ok $? 'KWin is still the same'

js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[")) w.closeWindow();' 2 > /dev/null ; l=$(js "$LIST")
[ -z "$(grep '^\[' <<< "$l")" ] ; ok $? 'closing them from the frame works' "$l"
[ -z "$(ls "$R" | grep '^dom0-\|^qube-')" ] ; ok $? 'nothing of ours is left when the programs have ended' "$(ls "$R" | tr '\n' ' ')"

WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name evil --scheme "$R/blue.colors" --socket "$R/dom0-evil" python3 "$HERE/app.py" escape x > "$OUT/evil.log" 2>&1 &
box() { magick "$OUT/$1" -fuzz 3% -fill black +opaque "$2" -fill white -opaque "$2" -format '%@' info: ; }
for i in 1 2 3; do
    sleep 1.5 ; [ $i = 1 ] || sleep 2.2
    c=$(js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[evil]")) print([w.clientGeometry.width, w.clientGeometry.height, w.clientGeometry.x, w.clientGeometry.y].map(Math.round).join(" "));' | tail -n 1)
    import -display $X -window root "$OUT/escape-$i.png"
    IFS='x+' read -r w h x y <<< "$(box escape-$i.png '#FF00FF')" ; read -r W H A B <<< "$c"
    if [ $i != 2 ]; then
        [ "$W $H" = '400 300' ] && [ "$x" -ge "$A" ] && [ "$y" -ge "$B" ] && [ $((x + w)) -le $((A + W)) ] && [ $((y + h)) -le $((B + H)) ]
        ok $? 'a program that says its window is smaller than what it draws gets the frame around all of it' "(KWin $c, seen $w $h $x $y)"
    fi
    IFS='x+' read -r w h x y <<< "$(box escape-$i.png '#00FFFF')" ; miss="cyan $w $h $x $y, KWin $c"
    if [ "$x" -ge "$A" ] && [ "$y" -ge "$B" ] && [ $((x + w)) -le $((A + W)) ] && [ $((y + h)) -le $((B + H)) ]; then how='inside its frame' ; [ $i = 1 ] || miss=
    elif [ "$w $h" = '196 116' ]; then
        how='with the line around it' ; miss= ; for t in "200x2+$((x - 2))+$((y - 2))" "200x2+$((x - 2))+$((y + h))" "2x120+$((x - 2))+$((y - 2))" "2x120+$((x + w))+$((y - 2))"; do
            n=$(magick "$OUT/escape-$i.png" -crop "$t" +repage -fuzz 3% -fill black +opaque '#3465A4' -fill white -opaque '#3465A4' -format '%[fx:int(mean*100)]' info:) ; [ "$n" -gt 98 ] || miss="$miss $t ($n %)"
        done
    fi
    case $i in 1) what='a part that reaches out over the title bar' ;; 2) what='a part that is larger than its window became' ;; 3) what='and back inside: the part without a line'
        [ "$w $h" = '200 120' ] || miss="$miss size" ;; esac
    [ -z "$miss" ] ; ok $? "$what: $how" "$miss"
done
wait $!

# a border of the program's own outside of its window must not eat it up
WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name band --scheme "$R/blue.colors" --socket "$R/dom0-band" python3 "$HERE/app.py" band x > "$OUT/band.log" 2>&1 &
sleep 2 ; seen=
for i in 1 2 3 4; do
    case $i in 2|3) s='w.frameGeometry = {x: 50, y: 50, width: 600, height: 500};' ;; 4) s='workspace.activeWindow = null; workspace.activeWindow = w;' ;; *) s= ;; esac
    seen="$seen$(js "for (const w of workspace.windowList()) if (w.caption.startsWith('[band]')) { $s }" > /dev/null
        js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[band]")) print(Math.round(w.clientGeometry.width) + "x" + Math.round(w.clientGeometry.height));' | tail -n 1) "
done
read -r a b c d <<< "$seen" ; [ "$a" = 308x208 ] && [ "$b" = "$c" ] && [ "$c" = "$d" ] && [ "${b%x*}" -ge 596 ] ; ok $? "a window with a border of its own outside keeps its size" "$seen"
js 'for (const w of workspace.windowList()) if (w.caption.startsWith("[band]")) w.closeWindow();' > /dev/null

[ $BAD = 0 ] && echo FRAMES PASS || { tail -n 5 "$OUT"/{work,mail,vault,personal,evil,band}.log ; echo FRAMES FAIL ; exit 1 ; }
