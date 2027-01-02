#!/bin/bash
# pack.sh CDE-KIT OUT.tar: one file for dom0: plasma-beside, and the CDE look for Plasma in the folder cde-desktop. Qubes Top is left out, because it has no
# licence and this file may be passed on; the CDE panel for Xfce, where it is installed, has it already.
set -eu ; HERE="$(cd "$(dirname "$0")" && pwd)" ; T=$(mktemp -d) ; mkdir -p "$T/k/cde-desktop" "$T/h"
cp -r "$HERE/plasma-beside" "$HERE/files" "$HERE/README.md" "$T/k/" ; cp -r "$1"/. "$T/k/cde-desktop/"
tar -C "$T/h" -xJf "$1/home.tar.xz" ; rm -r "$T/h/.local/share/cde-qubes/qubes-top" "$T/h/.local/share/applications/cdemotif-qubes-top.desktop" ; sed -i '/cdemotif-qubes-top.desktop$/d' "$T/h/.config/CdePanel/drawers/Qubes"
tar -C "$T/h" --sort=name --owner=0 --group=0 --mtime=2027-01-01 -cJf "$T/k/cde-desktop/home.tar.xz" .
( cd "$T/k/cde-desktop" && chmod 755 cde-desktop && sha256sum cde-desktop home.tar.xz python.tar.xz frame/* > SHA256SUMS )
tar -C "$T/k" --sort=name --owner=0 --group=0 --mtime=2027-01-01 -cf "$2" . ; sha256sum "$2"
