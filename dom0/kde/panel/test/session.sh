#!/bin/bash
# session.sh KIT OUT PALETTE-SCRIPT: the kit in a whole Plasma Wayland session, started by systemd as dom0 does it. As root in a container with systemd.
. "$(dirname "$0")/setup.sh"
session ; ok "Plasma runs" us --quiet is-active plasma-plasmashell ; us restart plasma-plasmashell ; sleep 5      # its first start writes files late
cp -r $H/.config "$O/config-before" ; settings > "$O/files-before"
ok "check" kit check ; ok "check changed nothing" same
start_windows ; shot 1-plasma ; echo "notifications: $(owner)"
ok "try" kit try 600 ; [ $bad = 0 ] || { as journalctl --user -q -o cat -u 'cde-panel-*' -u 'cde-helper-*' --no-pager | tail -30 ; exit 1 ; } ; sleep 5 ; shot 2-cde ; ok "the CDE panel in place of Plasma's" panel_on
echo "notifications: $(owner)" ; ok "no second trial" no kit try
as notify-send -i qui-clipboard "Global Clipboard" "Copied 12 characters from work. Press Ctrl+Shift+V in the target qube." ; as notify-send -u critical "Qube Status: work" "Failed to start: <b>not enough memory</b>"
sleep 1 ; shot 3-notes
# the terminal's button, the fifth from the left. It must live on when the panel has let go of it.
DISPLAY=:96 xdotool mousemove 291 765 sleep 0.3 click 1 ; sleep 8 ; shot 3-terminal ; ok "a terminal started from the panel stays" pgrep -u dom0 -x xfce4-terminal
ok "the terminal has its frame, though its own setting says no" framed
ok "no list of processes in the log" eval '! as journalctl --user -q -o cat -u "cde-panel-*" --no-pager | grep "^USER  *PID\|/usr/lib/systemd/systemd"'
as env $(us show-environment | grep "^DISPLAY=\|^XAUTHORITY=") QT_QPA_PLATFORM=xcb gtk-launch cdemotif-qubes-system.desktop ; sleep 4 ; shot 3-qubesmenu ; ok "the Qubes menu's own entry finds the kit's modules" pgrep -u dom0 -f "QubesMenu.py system"
pkill -u dom0 -f "QubesMenu.py system" ; T=$(pgrep -u dom0 -x xfce4-terminal | head -1) ; ok "it doesn't get the kit's Python modules" eval '! tr "\0" "\n" < /proc/$T/environ | grep "^PYTHONPATH=."'
ok "back" kit back ; sleep 4 ; shot 4-back ; ok "Plasma's panel, 2 desktops, nothing of ours in place" plasma_on ; ok "settings as before" same
ok "try for 5 seconds" kit try 5 ; ok "went back by itself" wait_for 25 plasma_on
if [ -z "${SHORT:-}" ] ; then
ok "try and keep" eval 'kit try 5 && kit keep' ; sleep 8 ; ok "still on" panel_on
XW=$(pgrep -u dom0 -x Xwayland) ; kill -KILL "$(us show -p MainPID --value "$(unit panel)")" ; ok "panel crashed: went back" wait_for 25 plasma_on ; ok "the X server lives on" [ "$XW" = "$(pgrep -u dom0 -x Xwayland)" ]
ok "try again" kit try 600 ; K=$(pgrep -u dom0 -x kwin_wayland | head -1) ; kill -KILL "$K" ; ok "KWin crashed: a new one, and Plasma's panel" wait_for 40 plasma_on
ok "try, then log out" kit try 600 ; as busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout >/dev/null
put_away() { [ ! -e $H/.config/CdePanel ] && [ ! -e $H/.local/share/cde-panel-trial ] && ! systemctl --quiet is-active cde-panel-guard ; } ; ok "logged out: nothing of ours in place" wait_for 40 put_away
sleep 3 ; us stop graphical-session.target ; session ; sleep 4 ; shot 5-login ; ok "logged in again: Plasma's panel, 2 desktops" wait_for 20 plasma_on
fi
as journalctl --user -q -o cat -u 'cde-panel-*' --no-pager > "$O/panel.log" ; as journalctl --user -q -o cat -u 'cde-helper-*' --no-pager > "$O/helper.log" ; journalctl -q -o cat -u cde-panel-guard --no-pager > "$O/guard.log"
[ $bad = 0 ] && echo "PANEL KIT PASS" ; exit $bad
