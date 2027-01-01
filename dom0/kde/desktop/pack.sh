#!/bin/bash
# pack.sh PANEL-KIT FRAME-KIT OUT: the installer's folder, from the two trial kits and the parts that only a whole installation has
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)" ; Q="$(cd "$HERE/../../.." && pwd)" ; P=$1 F=$2 OUT=$3 ; T=$(mktemp -d) ; H="$T/home" ; mkdir -p "$H" "$OUT/frame"
tar -C "$H" -xJf "$P/home.tar.xz"
mkdir -p "$H/.local/share/icons" "$H/.config/systemd/user"
cp -r "$Q/dom0/cde/icon_themes/NsCDE" "$Q/dom0/kde/pointers/cde" "$H/.local/share/icons/"
cp -r "$HERE"/units/* "$H/.config/systemd/user/"
sed -i 's/^themeGtk:.*/themeGtk: true/' "$H/.config/CdePanel/config" ; grep -qx 'themeGtk: true' "$H/.config/CdePanel/config"
cp "$HERE/cde-desktop" "$HERE/README.md" "$P/python.tar.xz" "$OUT/" ; cp "$F/org.kde.cdeframe.so" "$F/KWIN-VERSION" "$OUT/frame/"
tar -C "$H" --sort=name --owner=0 --group=0 --mtime=2027-01-01 -cJf "$OUT/home.tar.xz" .
( cd "$OUT" && sha256sum cde-desktop home.tar.xz python.tar.xz frame/* > SHA256SUMS && cat SHA256SUMS )
