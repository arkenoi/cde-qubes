#!/bin/bash
# between.sh KIT OUT: Ctrl+Shift+C and Ctrl+Shift+V in the windows of two qubes, with files as Qubes' GUI daemon leaves them, and a policy that allows or refuses.
# Needs what copy.sh needs, and root: it makes /run/qubes, so only in a container. Ends with BETWEEN PASS or BETWEEN FAIL.
set -u
[ "${DBUS_SESSION_BUS_ADDRESS:-}" = "${LF_BUS:-none}" ] || exec dbus-run-session -- bash -c 'LF_BUS=$DBUS_SESSION_BUS_ADDRESS exec bash "$@"' - "$0" "$@"
KIT=$1 OUT=$2 HERE="$(cd "$(dirname "$0")" && pwd)" BAD=0
! [ -e /var/lib/qubes ] || { echo 'this is a Qubes system' ; exit 2 ; }
export XDG_RUNTIME_DIR="$(mktemp -d)" XDG_CONFIG_HOME="$(mktemp -d)" GTK_A11Y=none ; unset DISPLAY WAYLAND_DISPLAY ; R=$XDG_RUNTIME_DIR ; cd "$R" || exit 1
Q=/run/qubes/qubes-clipboard.bin ; rm -f $Q $Q.source $Q.metadata $Q.xevent $Q.image
ok() { if [ "$1" = 0 ]; then echo "ok   $2"; else echo "BAD  $2 ${3:-}"; BAD=1; fi; }
mkdir "$R/bin" ; printf '#!/bin/sh\nfor i in "$@"; do :; done; echo "$i" >> %s/told\n' "$R" > "$R/bin/notify-send" ; chmod 755 "$R/bin/notify-send" ; export PATH="$R/bin:$PATH"
for c in red:170,0,0 blue:52,101,164; do printf '[WM]\nactiveBackground=%s\n' "${c#*:}" > "$R/${c%%:*}.colors" ; done
python3 "$HERE/between_dom0.py" "$R" & 
Xvfb -displayfd 5 -screen 0 1000x700x24 5> "$R/x" > /dev/null 2>&1 & for i in $(seq 50); do [ -s "$R/x" ] && break; sleep .1; done ; X=:$(cat "$R/x")
kwin_wayland --x11-display $X --no-lockscreen --no-global-shortcuts --width 1000 --height 700 --socket kwin-test > "$OUT/kwin-between.log" 2>&1 &
trap 'kill $(jobs -p) 2>/dev/null' EXIT
for i in $(seq 50); do [ -S "$R/kwin-test" ] && busctl --user status org.kde.KWin > /dev/null 2>&1 && break; sleep .2; done
frames() { WAYLAND_DISPLAY=kwin-test python3 "$KIT/label-frame.py" --name "$1" --scheme "$R/$2.colors" --socket "$R/dom0-$1" "${@:3}" 2>> "$OUT/between-$1.log" & }
rm -f "$OUT"/between-*.log ; frames work red ; frames other blue --clipboard-size 1000
for i in $(seq 50); do [ -S "$R/dom0-work" ] && [ -S "$R/dom0-other" ] && break; sleep .1; done
window() {  # NAME QUBE: opens one, with a way in and its words in a file
    mkfifo "$R/$1.in" ; WAYLAND_DISPLAY="$R/dom0-$2" GDK_BACKEND=wayland python3 "$HERE/between.py" < "$R/$1.in" >> "$R/$1.out" 2> "$OUT/between-$1.err" & eval "pid_$1=$!"
    eval "exec {fd_$1}> '$R/$1.in'" ; for i in $(seq 50); do windows | grep -q "\[$2\] between" && break; sleep .1; done ; sleep .3
}
script() { echo "$1" > "$R/s.js" ; i=$(busctl --user call org.kde.KWin /Scripting org.kde.kwin.Scripting loadScript ss "$R/s.js" "s$RANDOM$RANDOM" | cut -d' ' -f2) ; busctl --user call org.kde.KWin "/Scripting/Script$i" org.kde.kwin.Script run > /dev/null ; }
windows() { script 'print("WINDOWS " + workspace.stackingOrder.filter(w => w.normalWindow).map(w => w.caption).join("|"))' ; sleep .1 ; grep WINDOWS "$OUT/kwin-between.log" | tail -n 1 ; }
focus() { script "for (const w of workspace.stackingOrder) if (w.normalWindow && w.caption.startsWith('[$1]')) workspace.activeWindow = w" ; sleep .3 ; }
press() { DISPLAY=$X xdotool key "$1" ; sleep "${2:-.5}" ; }
tell() { local f="fd_$1" ; echo "${*:2}" >&"${!f}" ; sleep .3 ; }
said() { tail -n 1 "$R/$1.out" ; }
meta() { python3 -c 'import json, sys
m = json.load(open("/run/qubes/qubes-clipboard.bin.metadata")) ; print(*(m[k] for k in sys.argv[1].split()))' "vmname copy_action paste_action successful oversized_request cleared sent_size buffer_size" ; }
in_dom0() { cat $Q 2> /dev/null ; }
is() { [ "$2" = "$3" ] ; ok $? "$1" "$2, not $3" ; }

# the first key on the keyboard that gives c or v, whatever the layout
is 'the keys in several layouts' "$(python3 - "$KIT" <<'P'
import ctypes, importlib.util, sys
s = importlib.util.spec_from_file_location('lf', sys.argv[1] + '/label-frame.py') ; lf = importlib.util.module_from_spec(s) ; s.loader.exec_module(lf)
x = ctypes.CDLL('libxkbcommon.so.0') ; p = ctypes.c_void_p
x.xkb_context_new.restype = x.xkb_keymap_new_from_names.restype = p ; x.xkb_keymap_get_as_string.restype = ctypes.c_char_p
for layout, variant in (b'us', b''), (b'us', b'dvorak'), (b'ru,us', b',dvorak'), (b'ru', b''), (b'de', b'neo'), (b'fr', b'bepo'):
    names = (ctypes.c_char_p * 5)(b'evdev', b'pc105', layout, variant, None)
    t = x.xkb_keymap_get_as_string(p(x.xkb_keymap_new_from_names(p(x.xkb_context_new(0)), names, 0)), 1)
    print(lf.key_number(t, 'c'), lf.key_number(t, 'v'), end=' ')
print(lf.sequence('Ctrl-Shift-c', ''), lf.sequence('Mod4-Insert', ''), lf.sequence('none', ''))
P
)" "46 47 23 52 23 52 46 47 19 17 35 22 (5, 'c') (64, 'Insert') None"

window work work ; window other other
focus work ; press a ; is 'an ordinary key arrives' "$(tr '\n' ' ' < "$R/work.out")" 'press a release a '
tell work copy 'from work ü' ; : > "$R/work.out" ; press ctrl+shift+c
is 'copied: what is in dom0' "$(in_dom0) $(cat $Q.source)" 'from work ü work' ; is 'what the panel is told' "$(meta)" 'work 1 0 1 0 0 12 64000'
is 'files as the GUI daemon makes them' "$(stat -c %a $Q $Q.source $Q.metadata $Q.xevent | tr '\n' ' ')" '660 664 664 664 '
grep -qx 'press [Cc]' "$R/work.out" ; is 'the program hears nothing of the key' $? 1 ; grep -qx 'release [Cc]' "$R/work.out" ; is 'nor of its end' $? 1
press ctrl+shift+alt+c ; grep -qx 'press C' "$R/work.out" ; ok $? 'with another key it is the program'"'"'s' ; : > "$R/work.out" ; press ctrl+c ; grep -qx 'press c' "$R/work.out" ; ok $? 'so is Ctrl+C'
tell other copy 'its own' ; tell other paste ; is 'the other qube still has its own' "$(said other)" "pasted 'its own'"
focus other ; press ctrl+shift+v ; tell other paste ; is 'pasted' "$(said other)" "pasted 'from work ü'" ; is 'the policy was asked' "$(cat "$R/asked")" 'policy.EvalSimple+qubes.ClipboardPaste+text dom0 keyword adminvm|work|other'
is 'dom0 is emptied' "$(in_dom0)$(cat $Q.source)" '' ; is 'what the panel is told of it' "$(meta)" 'other 0 1 1 0 1 12 1000'
press ctrl+shift+v ; tell other paste ; is 'once more: nothing to take, and the qube keeps what it has' "$(said other)" "pasted 'from work ü'" ; is '- and nobody is asked' "$(wc -l < "$R/asked")" 1
press ctrl+shift+c ; is 'from there again into dom0' "$(in_dom0) $(cat $Q.source)" 'from work ü other'
echo 'other>work' > "$R/refuse" ; focus work ; press ctrl+shift+v ; tell work paste ; is 'refused by the policy' "$(said work)" "pasted 'from work ü'" ; is '- it stays in dom0' "$(in_dom0)" 'from work ü' ; is '- and the user is told' "$(cat "$R/told")" 'Pasting from other to work is denied by policies'
tell work copy 'different' ; press ctrl+shift+v ; tell work paste ; is '- and the qube keeps its own' "$(said work)" "pasted 'different'" ; rm "$R/refuse" "$R/told"
window late other ; kill $pid_other ; sleep .5 ; tell late paste ; is 'it stays when the window is gone' "$(said late)" "pasted 'from work ü'"

gui_daemon() { # TEXT SOURCE SECONDS: as that one leaves it
    printf %s "$1" > $Q ; printf %s "$2" > $Q.source ; t=$(python3 -c "import time; print(int((time.monotonic() + $3) * 1000) % 2**32)")
    printf '{\n"vmname":"%s",\n"xevent_timestamp":%s,\n"successful":1,\n"copy_action":1,\n"paste_action":0,\n"cleared":0,\n"data_type":%s\n}\n' "$2" "$t" "${4:-0}" > $Q.metadata ; }
focus other ; gui_daemon 'from X11' xwork -1 ; press ctrl+shift+v ; tell late paste ; is 'from an X11 qube' "$(said late)" "pasted 'from X11'"
gui_daemon 'newer' xwork 5 ; press ctrl+shift+v ; tell late paste ; is 'not what came after the key' "$(said late)" "pasted 'from X11'" ; tell late copy no ; press ctrl+shift+c ; is '- nor over it' "$(in_dom0)" newer
gui_daemon 'x' xwork -1 1 ; press ctrl+shift+v ; is 'a picture: the user is told' "$(cat "$R/told")" "This window of other can't take a picture from xwork, only text" ; tail -n 1 "$R/asked" | grep -q '+image dom0' ; ok $? '- and the policy for pictures was asked'
tell late long 1000 ; press ctrl+shift+c ; is 'as much as allowed' "$(in_dom0 | wc -c)" 1000
tell late long 300000 ; press ctrl+shift+c ; is 'more than that: nothing' "$(in_dom0 | wc -c) $(meta)" '0 other 1 0 0 1 1 300000 1000'
focus work ; tell work long 60000 ; press ctrl+shift+c ; is 'the other qube may more' "$(in_dom0 | wc -c)" 60000 ; focus other ; press ctrl+shift+v ; tell late paste ; is '- and all of it arrives' "$(said late)" 'pasted 60000'
gui_daemon 'x' xwork -1 ; tell late picture ; press ctrl+shift+c ; is 'a picture in the qube isn'"'"'t text' "$(in_dom0)$(meta)" 'other 1 0 0 0 1 0 1000'
gui_daemon 'x' xwork -1 ; tell late stuck ; press ctrl+shift+c 1 ; is 'a program that does not answer: the older text is gone at once' "$(in_dom0)" '' ; sleep 9.6 ; is '- after ten seconds' "$(in_dom0)$(meta)" 'other 1 0 0 0 1 0 1000'
focus work ; tell work copy again ; press ctrl+shift+c ; is 'work goes on' "$(in_dom0)" again
frames third red --copy-keys none --paste-keys Mod4-Insert ; for i in $(seq 50); do [ -S "$R/dom0-third" ] && break; sleep .1; done
window third third ; focus third ; tell third copy mine ; press ctrl+shift+c ; is 'keys switched off' "$(in_dom0)" again ; grep -qx 'press C' "$R/third.out" ; ok $? '- belong to the program'
press super+Insert ; tell third paste ; is 'other keys' "$(said third)" "pasted 'again'"
kill $pid_late ; sleep .5 ; window new other ; tell new paste ; is 'with the last window it is gone' "$(said new)" 'pasted None'
e=$(cat "$OUT"/between-{work,other,third}.log | grep -v 'denied by policies\|only text') ; [ -z "$e" ] ; ok $? 'no complaints' "$e"
is 'nobody is left behind' "$(pgrep -fc "$KIT/label-frame.py --name other")" 2
[ $BAD = 0 ] && echo BETWEEN PASS || { echo BETWEEN FAIL ; exit 1 ; }
