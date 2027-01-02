#!/bin/bash
# copy.sh KIT OUT: two programs of one qube and one of another. What is copied or marked in one can be pasted in the other of the same qube, and not in the other qube.
# Needs what run.sh needs, and xdotool. Ends with COPY PASS or COPY FAIL.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 HERE="$(cd "$(dirname "$0")" && pwd)" BAD=0
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none ; unset DISPLAY WAYLAND_DISPLAY ; R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "BAD  $2 ${3:-}"; BAD=1; fi; }
for c in red:170,0,0 blue:52,101,164; do printf '[WM]\nactiveBackground=%s\n' "${c#*:}" > "$R/${c%%:*}.colors" ; done
Xvfb -displayfd 5 -screen 0 1000x700x24 5> "$R/x" > /dev/null 2>&1 & for i in $(seq 50); do [ -s "$R/x" ] && break; sleep .1; done ; X=:$(cat "$R/x")
kwin_wayland --x11-display $X --no-lockscreen --no-global-shortcuts --width 1000 --height 700 --socket kwin-test > "$OUT/kwin-copy.log" 2>&1 &
trap 'kill $(jobs -p) 2>/dev/null' EXIT
for i in $(seq 50); do [ -S "$R/kwin-test" ] && busctl --user status org.kde.KWin > /dev/null 2>&1 && break; sleep .2; done
for q in work:red other:blue; do WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name "${q%:*}" --scheme "$R/${q#*:}.colors" --socket "$R/dom0-${q%:*}" 2> "$OUT/copy-${q%:*}.log" & done
for i in $(seq 50); do [ -S "$R/dom0-work" ] && [ -S "$R/dom0-other" ] && break; sleep .1; done
go() { WAYLAND_DISPLAY="$R/dom0-$1" GDK_BACKEND=wayland QT_QPA_PLATFORM=wayland python3 "$HERE/copy.py" "${@:2}" > "$OUT/copy.out" 2> "$OUT/copy.err" & P=$! ; sleep 1.7 ; click ; sleep "${WAIT:-0}" ; }
click() {       # into the newest window
    echo 'const l = workspace.stackingOrder.filter(w => w.normalWindow), w = l[l.length - 1]; w.frameGeometry = {x: 50, y: 50, width: 220, height: 140}; workspace.activeWindow = w;' > "$R/s.js"
    i=$(busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting loadScript ss "$R/s.js" "s$RANDOM$RANDOM" | cut -d' ' -f2) ; busctl --user call org.kde.KWin "/Scripting/Script$i" org.kde.kwin.Script run > /dev/null
    sleep .7 ; DISPLAY=$X xdotool mousemove 150 130 click 1 ; sleep .7
}
for from in gtk3 qt; do
    go work $from copy "text from $from" ; C=$P
    for to in gtk3 qt; do
        go work $to paste x ; kill $P ; o=$(cat "$OUT/copy.out") ; [ "$o" = "copied 'text from $from copied'
marked 'text from $from marked'" ] ; ok $? "the same qube, $from to $to" "$o" ; tail -n 3 "$OUT/copy.err" | grep -i error
        go other $to paste x ; kill $P ; o=$(cat "$OUT/copy.out") ; [ "$(tr -d '\n' <<< "$o")" = "copied Nonemarked None" ] || [ "$(tr -d '\n' <<< "$o")" = "copied ''marked ''" ] ; ok $? "another qube, $to: nothing" "$o"
    done
    kill $C ; sleep .5
done
go work gtk3 paste x ; o=$(cat "$OUT/copy.out") ; [ "$(tr -d '\n' <<< "$o")" = "copied Nonemarked None" ] ; ok $? 'the program that had copied is gone: nothing to paste, as on X11' "$o"
e=$(cat "$OUT"/copy-{work,other}.log) ; [ -z "$e" ] ; ok $? 'no complaints' "$e"
[ $BAD = 0 ] && echo COPY PASS || { echo COPY FAIL ; exit 1 ; }
