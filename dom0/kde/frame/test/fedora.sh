#!/bin/bash
# fedora.sh: build the kit and test it on Fedora 41 (dom0 of Qubes 4.3), in a container as root, with systemd running.
# /kit: the folder above, /gen: Qubes' qubes-generate-color-palette, /out: results (/out/cde-frame is the kit)
set -e
dnf -q -y install --setopt=install_weak_deps=False kwin plasma-integration xorg-x11-server-Xvfb xorg-x11-server-Xwayland dbus-daemon \
    python3-xlib python3-pillow python3-pyxdg xdotool ImageMagick fontconfig sil-charis-fonts dejavu-sans-fonts findutils procps-ng \
    sudo systemd util-linux diffutils gawk /usr/bin/kwriteconfig6 /usr/bin/kreadconfig6 \
    /usr/lib64/qt6/plugins/org.kde.kdecoration3/org.kde.breeze.so >/tmp/dnf.log 2>&1 || { tail -30 /tmp/dnf.log ; exit 1 ; }
/kit/build-fedora.sh /out/cde-frame /tmp/build ; cp -r /out/cde-frame /tmp/kit
rpm -q kwin kdecoration qt6-qtbase xorg-x11-server-Xwayland
setcap -r /usr/bin/kwin_wayland 2>/dev/null || true
bad=0
( timeout 200 /kit/test/kit.sh /tmp/kit /out/pictures/kit /gen > /tmp/kit.log 2>&1 ) & k=$!
TITLE_FONT="Charis SIL,10,-1,5,700,0,0,0,0,0" /kit/test/run.sh /tmp/build /out/pictures /gen || bad=1
wait $k || bad=1 ; cat /tmp/kit.log
exit $bad
