# setup.sh, for session.sh and ../../desktop/test/install.sh to read in: a user dom0 with systemd, what the session needs, and helpers.
# The screen is a window on Xvfb. Qubes' programs are stand-ins: a tray icon as the Qubes widgets make it, windows with qubes' names.
set -u ; umask 022 ; export LC_ALL=C.UTF-8
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)" ; KIT=$1 O=$2 GEN=$3 ; mkdir -p "$O"
id dom0 >/dev/null 2>&1 || useradd -m dom0 ; U=$(id -u dom0) ; H=/home/dom0
printf 'dom0 ALL=(ALL) NOPASSWD: ALL\n' > /etc/sudoers.d/dom0
# GitHub's Ubuntu keeps PAM's password helper in this container from reading /etc/shadow. Only this container is changed.
printf 'auth sufficient pam_permit.so\naccount sufficient pam_permit.so\nsession optional pam_permit.so\n' > /etc/pam.d/sudo
# the same for the user's own systemd
sed -i 's/^account.*/account sufficient pam_permit.so/' /etc/pam.d/systemd-user 2>/dev/null || sed 's/^account.*/account sufficient pam_permit.so/' /usr/lib/pam.d/systemd-user > /etc/pam.d/systemd-user
for _ in $(seq 120) ; do busctl status >/dev/null 2>&1 && break ; sleep 0.5 ; done ; systemctl daemon-reload
mkdir -p -m 1777 /tmp/.X11-unix
Xvfb :96 -screen 0 1280x800x24 >/dev/null 2>&1 &
as() { runuser -u dom0 -- env -i HOME=$H USER=dom0 PATH=/usr/local/bin:/usr/sbin:/usr/bin LC_ALL=C.UTF-8 XDG_RUNTIME_DIR=/run/user/$U DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/$U/bus "$@" ; }
d=/etc/systemd/user/plasma-kwin_wayland.service.d ; mkdir -p $d
printf '[Service]\nExecStart=\nExecStart=/usr/bin/kwin_wayland_wrapper --xwayland --x11-display :96 --width 1280 --height 800 --no-lockscreen\nEnvironment=KWIN_COMPOSE=Q\n' > $d/test.conf
mkdir -p /etc/systemd/user.conf.d ; printf '[Manager]\nDefaultEnvironment=QT_QUICK_BACKEND=software LIBGL_ALWAYS_SOFTWARE=1 QSG_RENDER_LOOP=basic\n' > /etc/systemd/user.conf.d/test.conf
printf '[Service]\nExecStart=/usr/bin/python3 %s/widget.py %%i\n' "$HERE" > /etc/systemd/user/qubes-widget@.service
printf '<busconfig><policy context="default"><allow own="org.freedesktop.UPower"/><allow send_destination="org.freedesktop.UPower"/></policy></busconfig>' > /etc/dbus-1/system.d/test-upower.conf
systemctl mask --now upower 2>/dev/null ; busctl call org.freedesktop.DBus / org.freedesktop.DBus ReloadConfig ; python3 "$HERE/upower.py" > "$O/upower.log" 2>&1 &
loginctl enable-linger dom0 ; for _ in $(seq 20) ; do [ -S /run/user/$U/bus ] && break ; sleep 0.5 ; done
as mkdir -p $H/.config ; as tee $H/.config/kwinrc > /dev/null <<'K'
[Compositing]
Backend=QPainter

[Desktops]
Id_1=11111111-1111-1111-1111-111111111111
Id_2=22222222-2222-2222-2222-222222222222
Name_2=Two
Number=2
Rows=1
K
mkdir -p /tmp/stub-panel ; printf 'class L: color = "0xcc0000"\nclass G(L): color = "0x73d216"\nclass K(L): color = "0x000000"\nclass Qubes: labels = dict(red=L(), green=G(), black=K()); domains = {}\n' > /tmp/stub-panel/qubesadmin.py
tar -C /tmp/stub-panel -xJf "$KIT/python.tar.xz" ; MODS="$(ls -d /tmp/stub-panel/modules/* | paste -sd:)" ; as env PYTHONPATH="/tmp/stub-panel:$MODS" python3 "$GEN"
printf '[Plugins]\nkwalletEnabled=false\n' | as tee $H/.config/kwalletrc >/dev/null
# dom0's terminal as somebody with the CDE theme on Xfce has it: "Display borders around new windows" is off
X=$H/.config/xfce4/xfconf/xfce-perchannel-xml ; as mkdir -p $X
printf '<?xml version="1.1" encoding="UTF-8"?>\n\n<channel name="xfce4-terminal" version="1.0">\n  <property name="misc-borders-default" type="bool" value="false"/>\n</channel>\n' | as tee $X/xfce4-terminal.xml >/dev/null
session() {
    as env XDG_SESSION_TYPE=wayland XDG_CURRENT_DESKTOP=KDE KDE_SESSION_VERSION=6 KDE_FULL_SESSION=true \
        startplasma-wayland >> "$O/startplasma.log" 2>&1 &
    for _ in $(seq 60) ; do us --quiet is-active plasma-plasmashell && break ; sleep 0.5 ; done ; sleep 4 ; }
us() { as systemctl --user "$@" ; }
env_of() { us show-environment | sed -n "s/^$1=//p" ; }
x() { as env DISPLAY="$(env_of DISPLAY)" XAUTHORITY="$(env_of XAUTHORITY)" "$@" ; }
shot() { import -display :96 -window root "$O/$1.png" ; }
bad=0
ok() { local what=$1 ; shift ; if "$@" ; then echo "ok  $what" ; else echo "BAD $what" ; bad=1 ; fi ; }
no() { ! "$@" ; }
kit() { as "$KIT/cde-panel" "$@" ; }
count() { as busctl --user get-property org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager count | awk '{print $2}' ; }
owner() { as busctl --user status org.freedesktop.Notifications 2>/dev/null | sed -n 's/^Comm=//p' ; }
settings() { (cd $H && find . -type f \( -path './.config/*' -o -path './.local/*' -o -path './.themes/*' -o -path './.icons/*' \) ! -path '*/cde-panel-old-*' ! -path '*/cde-desktop-old-*' ! -name '*.lock' \
    ! -path './.local/share/fonts/.uuid' ! -name konsolerc ! -path '*baloo*' ! -path '*kactivitymanagerd*' ! -path './.local/state/*' ! -path '*/klipper/*' ! -name 'UserFeedback*' | sort | xargs -d '\n' sha256sum) ; }
start_windows() { us start qubes-widget@qui-domains qubes-widget@qui-devices qubes-widget@qui-clipboard ;  x env PYTHONPATH="$MODS" XDG_DATA_HOME=$H/.local/share python3 "$HERE/wins.py" > "$O/wins.log" 2>&1 & x python3 "$HERE/widget.py" qui-updates > "$O/tray.log" 2>&1 & sleep 3 ; }
framed() { local w ; for w in $(x xdotool search --onlyvisible --class xfce4-terminal) ; do x xprop -id $w _NET_FRAME_EXTENTS | grep "= [1-9]" && return 0 ; done ; return 1 ; }
unit() { us list-units --plain --no-legend --state=active "cde-$1-*.service" | awk '{print $1}' ; }
panel_on() { [ -n "$(unit panel)" ] && [ -n "$(unit helper)" ] && [ "$(count)" = 6 ] && ! us --quiet is-active plasma-plasmashell ; }
plasma_on() { us --quiet is-active plasma-plasmashell && us --quiet is-active plasma-xembedsniproxy &&  [ -z "$(unit panel)" ] \
    && [ "$(count)" = 2 ] && [ "$(owner)" = plasmashell ] && [ ! -e $H/.config/CdePanel ] && [ ! -e $H/.local/share/cde-panel-trial ] ; }
wait_for() { for _ in $(seq "$1") ; do "$2" && return 0 ; sleep 1 ; done ; return 1 ; }
# our own folders must be gone, and Plasma's files as they were, apart from what plasmashell itself writes at every start
same() { settings > "$O/files-after" ; diff "$O/files-before" "$O/files-after" ; }
[ -S /run/user/$U/bus ] || { echo "the user has no systemd" ; systemctl --no-pager status dbus.socket dbus-broker user@$U ; journalctl -q --no-pager -n 40 ; exit 1 ; }
