#!/bin/bash
# build.sh OUT: label-frame.py with its table of Wayland's interfaces, OUT/protocols.json, made from the public descriptions of Fedora's packages
# wayland-devel, wayland-protocols-devel and plasma-wayland-protocols-devel. Runs where these are installed, such as a container of Fedora 41; dom0 doesn't need them.
set -eu
H="$(cd "$(dirname "$0")" && pwd)" ; mkdir -p "$1"
find /usr/share/wayland /usr/share/wayland-protocols /usr/share/plasma-wayland-protocols -name '*.xml' -print0 | LC_ALL=C sort -z | xargs -0 python3 "$H/make-protocols.py" "$1/protocols.json"
cp "$H/label-frame.py" "$H/no-shadow.py" "$1/"
