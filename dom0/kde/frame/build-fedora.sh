#!/bin/bash
# build-fedora.sh OUT [BUILDDIR]: the plugin for Fedora 41's KWin (dom0 of Qubes 4.3) and its kit, as root in a container of fedora:41
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)" ; OUT=$1 ; B=${2:-/tmp/build}
dnf -q -y install --setopt=install_weak_deps=False kwin kdecoration-devel kf6-kcoreaddons-devel qt6-qtbase-devel cmake make gcc-c++ >/tmp/dnf-build.log 2>&1 \
    || { tail -30 /tmp/dnf-build.log ; exit 1 ; }
cmake -S "$HERE" -B "$B" -DCMAKE_BUILD_TYPE=Release >/dev/null
cmake --build "$B" 2>&1 | grep -E "warning|error|Built target org.kde.cdeframe$"
mkdir -p "$OUT" ; cp "$HERE/cde-frame" "$HERE/README.md" "$OUT/" ; strip -o "$OUT/org.kde.cdeframe.so" "$B/org.kde.cdeframe.so"
cd "$OUT" ; sha256sum org.kde.cdeframe.so > SHA256SUMS ; rpm -q --qf '%{VERSION}\n' kwin > KWIN-VERSION ; chmod -R a+rX . ; cat SHA256SUMS KWIN-VERSION
