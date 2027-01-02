#!/bin/bash
# install.sh KIT OUT PALETTE-SCRIPT: the installer in a whole Plasma Wayland session, started by systemd as dom0 does it. As root in a container with systemd.
. "$(dirname "$0")/../../panel/test/setup.sh" ; D=$H/.local/share/cde-desktop
CDE_PLUGINS=$(dirname "$(find /usr/lib* -name org.kde.breeze.so -path '*kdecoration3*' | head -1)") ; export CDE_PLUGINS
sed -i "s|^DefaultEnvironment=|DefaultEnvironment=CDE_PLUGINS=$CDE_PLUGINS |" /etc/systemd/user.conf.d/test.conf ; us daemon-reexec ; sleep 1
cde() { as env CDE_PLUGINS="$CDE_PLUGINS" "$KIT/cde-desktop" "$@" ; }
mine() { as env CDE_PLUGINS="$CDE_PLUGINS" "$D/cde-desktop" "$@" ; }
frame() { as busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation 2>/dev/null | grep -q "Plugin: org.kde.$1" ; }
value() { as python3 -c 'import configparser, sys
c = configparser.RawConfigParser(strict=False) ; c.optionxform = str ; c.read(sys.argv[1]) ; print(c.get(sys.argv[2], sys.argv[3], fallback=""))' "$H/.config/$1" "$2" "$3" ; }
look_on() { [ "$(value kdeglobals General ColorScheme)" = CDE ] && [[ "$(value kdeglobals General font)" == "Charis SIL,"* ]] && [ "$(value kdeglobals Icons Theme)" = NsCDE ] \
    && [ "$(value kcminputrc Mouse cursorTheme)" = cde ] && [ "$(value gtk-3.0/settings.ini Settings gtk-theme-name)" != "$GTK" ] ; }
cde_on() { us --quiet is-active cde-panel cde-helper && [ "$(count)" = 6 ] && ! us --quiet is-active plasma-plasmashell && look_on ; }
both_on() { cde_on && frame cdeframe ; }
parts() { us is-active cde-panel cde-helper plasma-plasmashell | tr '\n' ' ' ; echo "desktops $(count)" ; frame cdeframe || echo "not our frame" ; for v in "kdeglobals General ColorScheme" "kdeglobals General font" "kdeglobals Icons Theme" \
    "kcminputrc Mouse cursorTheme" "gtk-3.0/settings.ini Settings gtk-theme-name" ; do echo "  $v = $(value $v)" ; done
    x xprop -root _NET_NUMBER_OF_DESKTOPS _NET_SUPPORTING_WM_CHECK ; pgrep -u dom0 -a Xwayland ; env_of DISPLAY ; grep nworkspaces $H/.config/CdePanel/config
    as journalctl --user -q -o short-precise -n 80 --no-pager | grep -v "Find icon\|Looking for\|Sticky\|udisks2\|not activatable" | cut -c1-200 | tail -40 ; false ; }
all_on() { wait_for "$1" both_on || parts ; }
kde_on() { us --quiet is-active graphical-session.target && us --quiet is-active plasma-plasmashell && ! us --quiet is-active cde-panel && [ "$(count)" = 2 ] && [ "$(owner)" = plasmashell ] && frame breeze ; }
gone() { [ ! -e "$D" ] && [ ! -e "$CDE_PLUGINS/org.kde.cdeframe.so" ] && ! grep -rqi cde-desktop $H/.config/systemd 2>/dev/null ; }
logout() { as busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout >/dev/null ; for _ in $(seq 40) ; do pgrep -u dom0 -x kwin_wayland >/dev/null || break ; sleep 0.5 ; done ; sleep 2 ; us stop graphical-session.target
    for _ in $(seq 40) ; do us list-jobs --plain --no-legend | grep -q . || break ; sleep 0.5 ; done ; }      # Plasma refuses a login while the old session still ends
login() {   # as session() does it, but there may be no plasmashell to wait for
    as env XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true startplasma-wayland >> "$O/startplasma.log" 2>&1 &
    wait_for 40 "$1" || { parts ; us list-units --all --plain --no-legend 'plasma*' 'cde*' graphical-session.target | cut -c1-120 ; tail -n 15 "$O/startplasma.log" ; as journalctl --user -q -o cat -n 60 --no-pager | cut -c1-200 ; false ; } ; }
settings() {     # GNOME's settings by their values; not KDE's memory of open windows, the file where it lists all shortcuts anew at a login, and two with the time in them
    as gsettings list-recursively org.gnome.desktop.interface | grep "theme\|font"
    (cd $H && find . -type f \( -path './.config/*' -o -path './.local/*' -o -path './.themes/*' -o -path './.icons/*' \) ! -path '*/cde-*-old-*' ! -name '*.lock' ! -path './.config/dconf/*' ! -path './.config/glib-2.0/settings/*' \
        ! -path './.local/share/fonts/.uuid' ! -name konsolerc ! -path '*baloo*' ! -path '*kactivitymanagerd*' ! -path './.local/state/*' ! -path '*/klipper/*' ! -name 'UserFeedback*' \
        ! -path './.config/session/*' ! -name ksmserverrc ! -name konsolesshconfig ! -name 'user-places*' ! -name 'gtkrc*' ! -name kglobalshortcutsrc ! -name "$APPLETS" | sort | xargs -d '\n' sha256sum)
    echo "$(applets < $H/.config/$APPLETS | sha256sum | cut -c1-64)  ./.config/$APPLETS" ; }
# KDE's start menu counts there how often it was opened, and the number falls by itself at each login
APPLETS=plasma-org.kde.plasma.desktop-appletsrc
applets() { awk '/^\[/ {head = $0; next} /^PreloadWeight=/ || !NF {next} {if (head != "") print head; head = ""; print}' ; }
shown() { sed -n 's,^[<>] [0-9a-f]* *\./,,p' | sort -u | grep "^.config" | while read -r f ; do echo "--- $f" ; diff "$O/config-before/${f#.config/}" "$H/$f" | cut -c1-160 | head -12 ; done ; false ; }
quiet() { settings > "$O/files-after" ; d=$(diff "$O/files-before" "$O/files-after" | grep "^<") || return 0 ; echo "$d" ; shown <<< "$d" ; }      # our own files may be there
same() { settings > "$O/files-after" ; d=$(diff "$O/files-before" "$O/files-after") && return 0 ; echo "$d" ; shown <<< "$d" ; }

as tee $H/.config/kcminputrc >/dev/null <<< $'[Libinput][1267][32][Touchpad]\nNaturalScroll=true'
session ; ok "Plasma runs" us --quiet is-active plasma-plasmashell
start_windows ; x env XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true konsole >/dev/null 2>&1 & sleep 5 ; logout ; login kde_on ; sleep 4      # KDE writes some files only then
GTK=$(value gtk-3.0/settings.ini Settings gtk-theme-name) ; cp -r $H/.config "$O/config-before" ; settings > "$O/files-before"
ok "check" cde check ; ok "check changed nothing" quiet
printf "PVH\n" > /tmp/pvh ; ok "a PVH dom0: no frame" eval 'as env CDE_GUEST_TYPE=/tmp/pvh CDE_PLUGINS="$CDE_PLUGINS" "$KIT/cde-desktop" check | grep "Without the window frame"'
start_windows ; ok "install" cde install ; ok "frame, panel, colours, fonts, icons, pointer" all_on 15 ; cde_on ; frame cdeframe || echo "no frame"
[ $bad = 0 ] || { mine status ; mine log 60 ; exit 1 ; }
x gtk-launch xfce4-terminal.desktop ; x env XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true konsole >/dev/null 2>&1 & sleep 5 ; shot 1-on ; ok "dom0's frame in CDE's blue-grey" eval '[ $($(command -v convert-for-the-test || command -v convert) "$O/1-on.png" -fill white +opaque "rgb(174,178,195)" -fill black -opaque "rgb(174,178,195)" -format "%[fx:int((1-mean)*w*h)]" info:) -gt 1000 ]' ; mine status ; ok "no second installation" no cde install
# a native Wayland window (KDE's terminal) in the panel's own list, and through it back again
lists() { x env XDG_CURRENT_DESKTOP=KDE XDG_SESSION_TYPE=wayland QT_QPA_PLATFORM=xcb PYTHONPATH="$(cat $D/modules):$H/.themes/cdetheme/scripts" python3 -B -c '
import sys ; from PyQt5 import QtWidgets ; a = QtWidgets.QApplication([]) ; import WinTasks as W
def k(): return [w for w in W.snapshot() if w.wid < 0 and "konsole" in (w.cls or "")][0]
print([(w.wid, w.cls) for w in W.snapshot()]) ; w = k() ; W.minimize(w.wid) ; h = k().hidden ; W.activate(w.wid) ; print(w.label(), h, k().hidden, W.active_window() == w.wid) ; sys.exit(not (h and not k().hidden))' ; }
x env QT_QPA_PLATFORM=wayland XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true konsole --separate > "$O/konsole.log" 2>&1 & sleep 5
ok "the window list has native Wayland windows" lists ; [ $bad = 0 ] || tail -n 5 "$O/konsole.log"
# the preview with virtio-gpu: no frame of ours unless label-frames is on and every such qube goes through it
pvh() { as env CDE_PLUGINS="$CDE_PLUGINS" CDE_GUEST_TYPE=/tmp/pvh "$D/cde-desktop" recheck ; sleep 2 ; }
host() { as env "WAYLAND_DISPLAY=$1" bash -c 'exec -a qubes-virtgpu-host python3 -c "import time ; time.sleep(60)"' & sleep 1 ; }
pvh ; ok "virtio-gpu without label-frames: Breeze's frame" frame breeze
printf '[Service]\nExecStart=/bin/true\n[Install]\nWantedBy=default.target\n' | as tee $H/.config/systemd/user/label-frames.service >/dev/null ; us --quiet enable label-frames
pvh ; ok "with label-frames: CDE's frame" frame cdeframe ; host label-frame-work ; pvh ; ok "and with a qube that goes through it" frame cdeframe
host wayland-0 ; pvh ; ok "with one that doesn't: Breeze's frame" frame breeze ; pkill -u dom0 -f '^qubes-virtgpu-host' ; pvh ; ok "and when that has ended: CDE's frame" frame cdeframe
us --quiet disable label-frames ; rm $H/.config/systemd/user/label-frames.service ; us daemon-reload
logout ; ok "logged in again: all of it is on" login both_on ; start_windows ; sleep 4 ; shot 2-login
for s in qubes-qube-manager ; do command -v $s ; done
XW=$(pgrep -u dom0 -x Xwayland) ; x_lives() { [ "$XW" = "$(pgrep -u dom0 -x Xwayland)" ] && [ "$(panels)" = "$PANELS" ] && pgrep -f widget.py >/dev/null && return 0 ; echo "Xwayland was $XW, is $(pgrep -u dom0 -x Xwayland); panels: $(panels) instead of $PANELS" ; return 1 ; }      # with it all X11 windows would go, and a dead panel's must not stay
panels() { local w ; for w in $(x xwininfo -root -tree | awk '/"cdepanel/ {print $1}') ; do echo $((w >> 21)) ; done | sort -u | wc -l ; } ; PANELS=1      # how many X11 programs, dead or alive, have windows of the panel
P=$(us show -p MainPID --value cde-panel) ; kill -KILL "$P" ; sleep 3 ; ok "the panel crashed: it is there again" all_on 15 ; sleep 1 ; ok "the X server and the tray's programs live on" x_lives ; sleep 12 ; ok "and stays" both_on
if [ -z "${SHORT:-}" ] ; then
K=$(pgrep -u dom0 -x kwin_wayland | head -1) ; kill -KILL "$K" ; sleep 3 ; ok "KWin crashed: a new one, and all of it is on" all_on 30 ; sleep 12 ; ok "and stays" both_on ; XW=$(pgrep -u dom0 -x Xwayland) ; start_windows
fi
sleep 2 ; us reset-failed cde-panel ; for _ in 1 2 3 4 ; do P=$(us show -p MainPID --value cde-panel) ; [ "$P" = 0 ] || kill -KILL "$P" ; sleep 2.5 ; done
ok "the panel crashes again and again: KDE's look is back" wait_for 30 kde_on ; sleep 2 ; PANELS=0 ; ok "the X server lives on, without the panel's windows" x_lives ; us show -p ActiveState cde-fallback ; ok "settings as before" quiet ; shot 3-fallback
ok "on" mine on ; ok "all of it is on" all_on 15
if [ -z "${SHORT:-}" ] ; then
logout ; echo 6.0.0 > $D/frame/KWIN-VERSION ; login cde_on ; sleep 2 ; ok "another KWin: Breeze's frame, the rest is on" eval 'cde_on && frame breeze' ; mine status ; sleep 9 ; shot 4-other-kwin
logout ; cp "$KIT/frame/KWIN-VERSION" $D/frame/ ; login both_on ; ok "the right KWin: all of it is on" both_on
logout ; as touch $D/state/frame-starting ; login cde_on ; sleep 2 ; ok "KWin didn't last the last time: Breeze's frame, the rest is on" eval 'cde_on && frame breeze' ; mine status
ok "off" mine off ; ok "KDE's look" wait_for 20 kde_on ; sleep 2 ; ok "settings as before" quiet
logout ; ok "logged in while it is off: KDE's look" login kde_on ; ok "on" mine on ; ok "all of it is on" all_on 15 ; sleep 2
fi
ok "remove" mine remove ; ok "KDE's look" wait_for 20 kde_on ; sleep 2 ; ok "nothing of ours in place" gone ; ok "settings as before" same ; shot 5-removed
logout ; ok "logged in after that: KDE's look" login kde_on ; sleep 3 ; ok "settings as before" same
as journalctl --user -q -o cat -u cde-panel -u cde-helper -u cde-login -u cde-fallback --no-pager > "$O/cde.log"
[ $bad = 0 ] && echo "INSTALLER PASS" ; exit $bad
