#!/bin/bash
# run.sh VM-DIR CDE-QUBES CDE-KIT OUT (after CDE-QUBES/build.sh): the whole way in a virtual machine: Xfce with the CDE panel, install, Plasma by a real login, CDE in Plasma, Xfce again, back.
set -u ; HERE="$(cd "$(dirname "$0")" && pwd)" ; D=$1 Q=$2 KIT=$3 O=$4 ; mkdir -p "$O" ; export HOME_IN=/home/ark ; P=/home/ark/plasma
cp "$D/key" /tmp/vmkey ; chmod 600 /tmp/vmkey ; S=(-q -i /tmp/vmkey -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null -o ConnectTimeout=5)
root() { timeout ${T:-120} ssh "${S[@]}" -p 2222 root@127.0.0.1 "$@" ; }
vm() { python3 "$HERE/vm.py" "$@" ; }
bad=0 ; ok() { local what=$1 ; shift ; if "$@" ; then echo "ok  $what" ; else echo "BAD $what" ; bad=1 ; fi ; }
# without this one the rest says nothing
must() { local was=$bad ; bad=0 ; ok "$@" ; [ $bad = 0 ] && { bad=$was ; return ; } ; { shot stopped ; root 'journalctl -q -b -p err --no-pager -o short-precise | tail -60' > "$O/journal-errors.txt" ; echo "STOPPED there" ; exit 1 ; } ; }
wait_for() { local end=$((SECONDS + $1)) ; while [ $SECONDS -lt $end ] ; do "${@:2}" >/dev/null 2>&1 && return 0 ; sleep 1 ; done ; echo "  waited $1 s for: ${*:2}" ; return 1 ; }
# a command as the user, with the environment of the session that runs now
cat > /tmp/inside <<'I'
#!/bin/bash
# inside PROGRAM COMMAND...: as the user, with the environment of their running PROGRAM
p=$(pgrep -u ark -x "$1" | head -1) ; [ -n "$p" ] || { echo "$1 doesn't run" ; exit 99 ; } ; shift
mapfile -d '' -t e < <(tr '\0' '\0' < /proc/$p/environ) ; exec runuser -u ark -- env -i "${e[@]}" "$@"
I
xfce() { root "inside xfce4-session $*" ; }
plasma() { root "inside ${IN:-ksmserver} $*" ; }
greeter() { root 'pgrep -x lightdm-gtk-gre && ! pgrep -u ark -x "xfce4-session|kwin_wayland"' ; }
shot() { vm shot "$O/$1.png" ; }
login() {   # SESSION PROGRAM: chosen as the menu of the login screen does it, then the password by the keyboard
    wait_for 60 greeter || return 1
    [ -z "$1" ] || root "busctl call org.freedesktop.Accounts /org/freedesktop/Accounts/User\$(id -u ark) org.freedesktop.Accounts.User SetXSession s $1 ; systemctl restart lightdm" ; sleep 6 ; wait_for 60 greeter
    shot "login-$((++n))" ; vm type qubes ; vm key ret ; wait_for 60 root "pgrep -u ark -x $2" ; }
n=0
# what Xfce's programs read: the same before and after?
contents() { root 'cd /home/ark && sha256sum .xprofile .config/gtk-*/gtk.css .config/autostart/* .config/CdePanel/{config,layout} .config/xfce4/xfconf/xfce-perchannel-xml/{xsettings,xfwm4,xfce4-keyboard-shortcuts}.xml .themes/cdetheme/gtk-3.20/*.css .themes/cdetheme/scripts/*.py 2>/dev/null' ; }
state() { root 'cd / && { rpm -qa | sort ; find etc -xdev \( -type f -o -type l \) | sort ; cd /home/ark && find .config .local .themes .icons .xprofile -type f ! -path "*/cache/*" | sort ; }' ; }

vm start "$D" ; wait_for 120 root true || { tail -90 /tmp/vm.console ; exit 1 ; }
scp "${S[@]}" -P 2222 /tmp/inside root@127.0.0.1:/usr/local/bin/inside ; root 'chmod 755 /usr/local/bin/inside ; systemctl is-system-running --wait ; systemctl --failed --no-legend --plain | head'
root 'mkdir -p /opt/q && tar -C /opt/q -xzf - && chown -R ark /opt/q' < "$Q/dist/cde-qubes43-dom0.tar.gz"
tar -C "$Q/dom0/kde/session" -cf - plasma-beside files | root "mkdir -p $P && tar -C $P -xf - && chown -R ark $P" ; tar -C "$KIT" -cf - . | root 'mkdir -p /home/ark/cde && tar -C /home/ark/cde -xf - && chown -R ark /home/ark/cde && chmod +x /home/ark/cde/cde-desktop'

# an installed dom0 knows these keys; Qubes' package for that could not add them while the disk was made
root 'rpm --import /etc/pki/rpm-gpg/RPM-GPG-KEY-fedora-41-primary /etc/pki/rpm-gpg/RPM-GPG-KEY-qubes-4.3-primary && rpm -qa gpg-pubkey* | wc -l'
# the keyboard as Qubes' installer writes it
printf 'Section "InputClass"\nIdentifier "k"\nMatchIsKeyboard "on"\nOption "XkbLayout" "us,ru"\nOption "XkbOptions" "grp:shifts_toggle"\nEndSection\n' | root 'cat > /etc/X11/xorg.conf.d/00-keyboard.conf ; systemctl restart lightdm'
echo "--- Xfce, with the CDE panel as on a machine that has had it for long"
must "login to Xfce" login "" xfce4-session ; sleep 8
xfce 'xfconf-query -c xfce4-keyboard-shortcuts -p "/commands/custom/<Super>y" -n -t string -s "my-command -x"' ; xfce 'xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/dpms-on-ac-off -n -t int -s 7' ; xfce 'xfconf-query -c xfce4-screensaver -p /saver/idle-activation/delay -n -t int -s 9'
OLD=${OLD_CDE:-} ; xfce "bash /opt/q/cde-qubes43-dom0/install-dom0.sh -y" > "$O/install-dom0.log" 2>&1 ; grep -q '^Done' "$O/install-dom0.log" || tail -20 "$O/install-dom0.log" ; must "CDE for Xfce" grep -q '^Done' "$O/install-dom0.log"
root "sed -i '/^OnlyShowIn=/d' $HOME_IN/.config/autostart/cdepanel-qubes.desktop ; echo '# the one from before' >> $HOME_IN/.themes/cdetheme/scripts/cdepanel.py ; sed -i 's/^nworkspaces:.*/nworkspaces: 8/ ; s/^currentpalettefile:.*/currentpalettefile: Desert.dp/' $HOME_IN/.config/CdePanel/config"
xfce 'xfce4-session-logout --logout' ; ok "login with it" login "" xfce4-session ; sleep 15 ; ok "the CDE panel runs in Xfce" root 'pgrep -u ark -f scripts/cdepanel.py' ; shot xfce-before ; xfce 'xrandr --output Virtual-1 --mode 1024x768 || xrandr' ; sleep 2
state > "$O/state-before" ; contents > "$O/contents-before"

echo "--- look" ; xfce "$P/plasma-beside look" | tee "$O/look.txt" ; state > "$O/state-look" ; ok "look changes nothing" diff "$O/state-before" "$O/state-look"
ok "it sees the screen, the layouts and CDE" eval '[ "$(grep -cE "1024x768 at|\"us,ru\"|CDE panel and theme: installed" "$O/look.txt")" = 3 ]'
ok "it names the one shortcut of our own" eval '[ "$(grep -A9 "Your own shortcuts" "$O/look.txt" | grep "^    " | sed "s/^ *//")" = "<Super>y  my-command -x" ]'
echo "--- install" ; T=900 ok "install" xfce "bash -c 'echo y | $P/plasma-beside install'" > "$O/install.log" 2>&1 ; grep -q '^Done' "$O/install.log" || tail -60 "$O/install.log" ; must "it says so" grep -q '^Done' "$O/install.log"
ok "Xfce goes on meanwhile" root 'pgrep -u ark -x xfwm4' ; xfce 'notify-send hello' ; ok "notifications are Xfce's" root 'pgrep -u ark -x xfce4-notifyd && ! pgrep -u ark plasma'
L=$(root 'pgrep -x lightdm') ; xfce 'xfce4-session-logout --logout' ; ok "after the logout the login manager starts anew" wait_for 40 root "pgrep -x lightdm && [ \"\$(pgrep -x lightdm | head -1)\" != '$(head -1 <<< "$L")' ]"
echo "--- Plasma"
T=60 must "login to Plasma" login plasma kwin_wayland ; ok "the panel" wait_for 60 root 'pgrep -u ark -x plasmashell' ; sleep 25 ; shot plasma
plasma "$P/plasma-beside check" | tee "$O/check.txt" ; ok "check" grep -q "^All fine" "$O/check.txt"
ok "the screen has Xfce's size" grep -q "1024x768" "$O/check.txt"
root 'cat /home/ark/.config/{kxkbrc,kscreenlockerrc,powerdevilrc} /run/qubesd-set ; inside ksmserver env | grep -E "^(QT|GTK|XDG_S|XDG_C|XCURSOR)" ; runuser -u ark -- env XDG_RUNTIME_DIR=/run/user/$(id -u ark) systemctl --user --failed --plain --no-legend' | tee "$O/plasma-settings.txt"
plasma 'busctl --user call org.kde.kded6 /kded org.kde.kded6 loadedModules' ; root 'cat /home/ark/.config/kded6rc ; ls -la --time-style=full-iso /home/ark/.config/gtk-3.0'
ok "the login screen offers Xfce first" root 'grep -qx "XSession=xfce\|Session=xfce" /var/lib/AccountsService/users/ark'
: > /tmp/null ; root ': > /run/qubesd-set' ; vm key shift shift_r ; sleep 3 ; ok "both Shift keys: the qubes get ru" root 'grep -qx "keyboard_layout=ru++" /run/qubesd-set' ; vm key shift shift_r ; sleep 3 ; ok "and us again" root 'tail -1 /run/qubesd-set | grep -qx "keyboard_layout=us++"'
plasma 'busctl --user call org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver Lock' ; locked() { plasma 'busctl --user call org.freedesktop.ScreenSaver /ScreenSaver org.freedesktop.ScreenSaver GetActive' | grep -q true ; } ; ok "locked" wait_for 15 locked ; sleep 4
vm type wrong ; vm key ret ; sleep 5 ; ok "a wrong password doesn't open it" locked ; shot locked ; vm key ctrl a ; vm type qubes ; vm key ret ; sleep 4 ; ok "the right one does" eval '! locked'
echo "--- CDE in Plasma"
ok "cde-desktop check" plasma '/home/ark/cde/cde-desktop check' ; ok "cde-desktop install" plasma '/home/ark/cde/cde-desktop install' ; sleep 12 ; plasma '/home/ark/.local/share/cde-desktop/cde-desktop status' ; shot plasma-cde
ok "frame, panel, helper" eval '[ "$(plasma "/home/ark/.local/share/cde-desktop/cde-desktop status" | grep -cE "^cde-(panel|helper): active|^window frame: CDE")" = 3 ]'
ok "eight workspaces, as in Xfce" eval 'plasma "busctl --user get-property org.kde.KWin /VirtualDesktopManager org.kde.KWin.VirtualDesktopManager count" | grep -qx "u 8"'
plasma "$P/plasma-beside check" > "$O/check-cde.txt" ; ok "check" grep -q "^All fine" "$O/check-cde.txt" || cat "$O/check-cde.txt"
plasma 'busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout' ; ok "login to Xfce, which is offered first" login "" xfce4-session ; sleep 15 ; shot xfce-after
ok "its CDE panel runs, KDE's programs don't" root 'pgrep -u ark -f scripts/cdepanel.py && ! pgrep -u ark -x "kwin_wayland|plasmashell"'
ok "workspaces and palette of the panel are Xfce's" root "grep -qx 'nworkspaces: 8' $HOME_IN/.config/CdePanel/config"
xfce 'xfconf-query -c xsettings -lv' > "$O/xsettings-after" ; root 'cat /home/ark/.local/share/cde-qubes/cdepanel.log | tail -5'
xfce 'xfce4-session-logout --logout' ; ok "Plasma again" login plasma kwin_wayland ; ok "with CDE" wait_for 60 plasma 'systemctl --user is-active cde-panel cde-helper' ; sleep 10 ; shot plasma-cde-login
plasma 'busctl --user call org.kde.Shutdown /Shutdown org.kde.Shutdown logout' ; ok "and Xfce" login "" xfce4-session ; sleep 10
echo "--- back"
T=600 xfce "bash -c 'echo y | $P/plasma-beside back'" > "$O/back.log" 2>&1 ; cat "$O/back.log" | tail -60 ; ok "back" grep -q '^Done' "$O/back.log"
state > "$O/state-back" ; echo "what differs from before (packages, /etc, home):" ; diff "$O/state-before" "$O/state-back" | grep '^[<>]' | grep -v 'cde-desktop-old' | head -60
contents > "$O/contents-back" ; ok "what Xfce's programs read is as before" diff "$O/contents-before" "$O/contents-back"
ok "nothing is missing" eval '! diff "$O/state-before" "$O/state-back" | grep "^<"' ; ok "the panel for Xfce is the one from before" root "grep -q 'the one from before' $HOME_IN/.themes/cdetheme/scripts/cdepanel.py"
xfce 'xfce4-session-logout --logout' ; sleep 8 ; ok "Xfce as before" login "" xfce4-session ; sleep 15 ; shot xfce-back ; ok "with its CDE panel" root 'pgrep -u ark -f scripts/cdepanel.py'
ok "no Plasma on the login screen" root '! ls /usr/share/wayland-sessions/plasma.desktop'
root 'journalctl -q -b -p err --no-pager -o short-precise | tail -60' > "$O/journal-errors.txt" ; root 'cat /var/log/lightdm/lightdm.log' > "$O/lightdm.log"
vm off ; [ $bad = 0 ] && echo "SESSION PASS" ; exit $bad
