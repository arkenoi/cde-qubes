#!/bin/bash
# build.sh OUT: KWin 6.4.4 of Fedora 41 with the patches in this folder, as packages, in a Fedora 41 container, as root. About 40 minutes.
# Takes Fedora's own source package (signature checked), adds the patches and a release of its own.
# In OUT: new/ (corrected), old/ (Fedora's own, signed, for the way back), source/ (the source package), SHA256SUMS of new/ and old/.
set -euo pipefail
OUT=$(realpath "$1") HERE=$(dirname "$(realpath "$0")") V=6.4.4-3.fc41 N=3.vgpu3; mkdir -p "$OUT/new" "$OUT/old" "$OUT/source"
dnf -q -y install rpm-build rpmdevtools 'dnf-command(builddep)' > /dev/null
W=$(mktemp -d); cd "$W"; dnf -q download --source "kwin-$V"; grep -q 'digests signatures OK' <<< "$(rpm -K "kwin-$V.src.rpm")"
rpm -i "kwin-$V.src.rpm"; S=~/rpmbuild/SPECS/kwin.spec; cp "$HERE"/*.patch ~/rpmbuild/SOURCES/
sed -i -E "s/^Release:.*/Release: $N%{?dist}/; 0,/^%description/s//Patch9000: nested-commits.patch\nPatch9001: lost-parts.patch\nPatch9002: frame-painted.patch\n\n%description/" "$S"; grep -qE '^%autosetup.*-p1' "$S"
mapfile -t names < <(rpmspec -q --qf '%{NAME}\n' "$S" | grep -vE -- '-(devel|debuginfo|debugsource)$' | sort -u); echo "packages: ${names[*]}"
(cd "$OUT/old"; for p in "${names[@]}"; do dnf -q download --arch x86_64 --arch noarch "$p-$V"; done; ls)
if grep -v 'signatures OK' <<< "$(rpm -K "$OUT"/old/*.rpm)"; then echo "a package of Fedora isn't signed"; exit 1; fi
dnf -q -y builddep "$S" > /dev/null; rpmbuild -ba --nocheck --define 'debug_package %{nil}' "$S" > "$OUT/build.log" 2>&1 || { tail -40 "$OUT/build.log"; exit 1; }
for p in "${names[@]}"; do cp ~/rpmbuild/RPMS/*/"$p-6.4.4-$N.fc41".*.rpm "$OUT/new/"; done; cp ~/rpmbuild/SRPMS/*.src.rpm "$OUT/source/"; cd "$OUT"; sha256sum new/*.rpm old/*.rpm | tee SHA256SUMS
