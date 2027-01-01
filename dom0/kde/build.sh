#!/bin/bash
# build.sh OUT: both trial kits, OUT/cde-frame and OUT/cde-panel, and the whole installation, OUT/cde-desktop, built in containers of Fedora 41 (dom0's release). Needs git and docker.
# The submodules dom0/cde and dom0/qubes-top must be checked out.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)" ; mkdir -p "$1/cde-frame" "$1/cde-panel" ; OUT="$(cd "$1" && pwd)"
docker run --rm -v "$HERE/frame:/kit:ro" -v "$OUT/cde-frame:/o" fedora:41 bash /kit/build-fedora.sh /o
docker build -t cde-dom0like - < "$HERE/panel/Dockerfile.fedora"
docker run --rm -v "$HERE/panel:/k:ro" -v "$OUT/cde-panel:/o" cde-dom0like bash /k/python-fedora.sh /o
[ -w "$OUT/cde-panel/python.tar.xz" ] || sudo chown -R "$(id -u)" "$OUT"
"$HERE/panel/pack.sh" "$OUT/cde-panel"
"$HERE/desktop/pack.sh" "$OUT/cde-panel" "$OUT/cde-frame" "$OUT/cde-desktop"
