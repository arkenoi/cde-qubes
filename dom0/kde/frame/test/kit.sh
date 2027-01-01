#!/bin/bash
# kit.sh KIT OUTDIR PALETTE-SCRIPT: the trial kit (KIT: cde-frame, plugin, SHA256SUMS, KWIN-VERSION) in a KWin session with Breeze,
# as root in a container, which should have systemd running. The session runs as an ordinary user under KDE's own kwin_wayland_wrapper, which restarts KWin after
# a crash. Without systemd there are stand-ins for systemd-run and systemctl. /run is emptied by hand for a restart.
set -u ; umask 022
HERE="$(cd "$(dirname "$0")" && pwd)" ; KIT="$1" ; O="$2" ; GEN="$3" ; export LC_ALL=C.UTF-8
mkdir -p "$O" ; mkdir -p -m 1777 /tmp/.X11-unix
useradd -m dom0 ; U=$(id -u dom0) ; H=/home/dom0
mkdir -p /opt/stand-in
if [ -d /run/systemd/system ] ; then REAL=1 ; else REAL=""      # a service gets nothing of our environment, as with the real one
cat > /opt/stand-in/systemd-run <<'S'
#!/bin/bash
[ -e /tmp/no-guard ] && exit 0
env=() ; while [[ "$1" == --* ]] ; do [[ "$1" == --setenv=* ]] && env+=("${1#--setenv=}") ; shift ; done
setsid env -i PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin "${env[@]}" "$@" >> /tmp/guard.log 2>&1 < /dev/null & echo $! > /tmp/guard.pid
S
cat > /opt/stand-in/systemctl <<'S'
#!/bin/bash
p=$(cat /tmp/guard.pid 2>/dev/null) || exit 3
case "$*" in *is-active*) kill -0 "$p" 2>/dev/null ;; *stop*) kill "$p" 2>/dev/null ; true ;; esac
S
chmod +x /opt/stand-in/*
fi
echo "systemd: $([ -n "$REAL" ] && echo real || echo stand-in)"
guard_log() { if [ -n "$REAL" ] ; then journalctl -q -o cat -u cde-frame-guard | grep -vE "^pam_|COMMAND=" ; else cat /tmp/guard.log ; fi ; }
printf 'Defaults secure_path=/opt/stand-in:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\ndom0 ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/dom0
# GitHub's Ubuntu keeps PAM's password helper in this container from reading /etc/shadow, and sudo fails. Only this container is changed.
printf 'auth sufficient pam_permit.so\naccount sufficient pam_permit.so\nsession optional pam_permit.so\n' > /etc/pam.d/sudo
runuser -u dom0 -- sudo -n true || { echo "BAD sudo doesn't work in this container, nothing was tested" ; exit 1 ; }
# KDE's defaults of this system, which are not the user's own settings
mkdir -p /etc/xdg ; printf '[org.kde.kdecoration2]\nlibrary=org.kde.breeze\ntheme=Breeze\n' > /etc/xdg/kwinrc
printf '[WM]\nactiveForeground=252,252,252\n' > /etc/xdg/kdeglobals
export CDE_PLUGINS=$(dirname "$(find /usr/lib* -name org.kde.breeze.so -path '*kdecoration3*' | head -1)")
install -d -m 700 -o dom0 /tmp/rt
as() { runuser -u dom0 -- env HOME=$H XDG_RUNTIME_DIR=/tmp/rt DBUS_SESSION_BUS_ADDRESS=unix:path=/tmp/rt/bus XDG_DATA_HOME=$H/.local/share \
    PATH=/opt/stand-in:/usr/sbin:/usr/bin CDE_PLUGINS="$CDE_PLUGINS" KWIN_COMPOSE=Q XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true "$@" ; }
mkdir -p /tmp/stub-kit ; cat > /tmp/stub-kit/qubesadmin.py <<'P'
class L: color = "0xcc0000"
class Qubes: labels = dict(red=L())
P
as env PYTHONPATH=/tmp/stub-kit python3 "$GEN"
as mkdir -p $H/.config ; as tee $H/.config/kwinrc >/dev/null <<'K'
[Compositing]
Backend=QPainter

[org.kde.kdecoration2]
ButtonsOnRight=HIAX
K
as tee $H/.config/kdeglobals >/dev/null <<'K'
[WM]
activeBackground=39,44,49
K
cp $H/.config/kwinrc $H/.config/kdeglobals /tmp/
Xvfb :96 -screen 0 500x400x24 >/dev/null 2>&1 & sleep 1
as dbus-daemon --session --address=unix:path=/tmp/rt/bus --fork
session() {
    as kwin_wayland_wrapper --xwayland --x11-display :96 --width 500 --height 400 --no-lockscreen >> "$O/kwin.log" 2>&1 & WRAPPER=$! ; sleep 4 ; windows ; }
windows() {     # the X server of the session is in KWin's command line
    arg() { tr '\0' '\n' < "/proc/$(pid)/cmdline" | grep -x -A1 -- "--xwayland-$1" | tail -1 ; }
    as env DISPLAY="$(arg display)" XAUTHORITY="$(arg xauthority)" python3 "$HERE/windows.py" > "$O/windows.log" 2>&1 & sleep 2 ; }
pid() { pgrep -u dom0 -x kwin_wayland | head -1 ; }
has() { as busctl --user call org.kde.KWin /KWin org.kde.KWin supportInformation 2>/dev/null | grep -q "Plugin: $1" ; }
bad=0
ok() { local what=$1 ; shift ; if "$@" ; then echo "ok  $what" ; else echo "BAD $what" ; bad=1 ; fi ; }
settings_back() {       # our groups as before, line by line; KWin itself adds others (its virtual desktops)
    for f in kwinrc:org.kde.kdecoration2 kdeglobals:WM ; do
        group() { awk -v g="[${f#*:}]" '/^\[/ {on = $0 == g} on && /=/' "$1" | sort ; }
        diff <(group /tmp/${f%:*}) <(group $H/.config/${f%:*}) || return 1
    done ; }
clean() { [ ! -e /run/cde-frame ] && [ ! -L "$CDE_PLUGINS/org.kde.cdeframe.so" ] && [ ! -e $H/.cde-frame-old-settings ] && settings_back ; }
shot() { import -display :96 -window root "$O/$1.png" ; }
colour() { python3 -c "
from PIL import Image; import sys
im = Image.open('$O/$1.png').convert('RGB'); n = sum(c for c, p in im.getcolors(1 << 24) if p == tuple($2))
sys.exit(n < 1000)" ; }
no() { ! "$@" ; }
kit() { as "$KIT/cde-frame" "$@" ; }

session ; ok "before: Breeze" has org.kde.breeze ; shot 1-breeze
ok "check" kit check
ok "try" kit try 600 ; shot 2-trial ; K=$(pid)
ok "qube's frame in the label's colour (paler, without the focus)" colour 2-trial "(214, 52, 52)"
ok "dom0's own frame in CDE's blue-grey" colour 2-trial "(174, 178, 195)"
ok "no second trial" no kit try
ok "back" kit back ; shot 3-back
ok "the same KWin and windows, settings as before, nothing left" eval '[ "$K" = "$(pid)" ] && pgrep -f windows.py >/dev/null && clean'
ok "Breeze's colours again" eval 'colour 3-back "(102, 0, 0)" && colour 3-back "(39, 44, 49)"'
ok "try for 7 seconds" kit try 7 ; sleep 7
ok "went back by itself" clean
ok "try and keep" eval 'kit try 7 && kit keep' ; sleep 7
ok "still on" eval 'has org.kde.cdeframe && [ -e /run/cde-frame ]'
kill -SEGV "$(pid)" ; sleep 6
ok "KWin crashed: a new one runs, without the plugin" eval 'guard_log | grep -q "KWin ended" && [ -n "$(pid)" ] && [ "$(pid)" != "$K" ] && has org.kde.breeze && clean'
windows ; ok "try for 8 seconds, KWin hangs" eval 'kit try 8 && kill -STOP $(pid)' ; sleep 20
ok "a new KWin runs, without the plugin" eval 'guard_log | grep -q "answer" && [ -n "$(pid)" ] && has org.kde.breeze && clean'
windows ; ok "try again" kit try 600
if [ -n "$REAL" ] ; then systemctl kill -s KILL cde-frame-guard ; else kill "$(cat /tmp/guard.pid)" ; fi ; rm -rf /run/cde-frame ; kill $WRAPPER ; sleep 2 ; pkill -u dom0 kwin_wayland ; sleep 1
session ; ok "after a restart without going back: Breeze" eval has org.kde.breeze ; shot 4-restart
ok "back cleans up after a restart" eval 'kit back && clean'
cp -r "$KIT" /tmp/other ; echo 6.4.3 > /tmp/other/KWIN-VERSION ; chmod -R a+rX /tmp/other
if [ -n "$REAL" ] ; then systemctl mask --runtime --quiet cde-frame-guard ; else touch /tmp/no-guard ; fi
ok "no guard: refuses, and no setting was touched" eval 'no kit try && has org.kde.breeze && clean'
if [ -n "$REAL" ] ; then systemctl unmask --runtime --quiet cde-frame-guard ; else rm /tmp/no-guard ; fi
ok "the next try works" eval 'kit try 600 && kit back && clean'
ok "refuses another KWin" eval 'no as /tmp/other/cde-frame try && clean'
cp "$KIT/KWIN-VERSION" /tmp/other/ ; echo x >> /tmp/other/org.kde.cdeframe.so
ok "refuses another plugin file" eval 'no as /tmp/other/cde-frame try && clean'
kill $WRAPPER ; guard_log ; [ $bad = 0 ] && echo "KIT PASS" ; exit $bad
