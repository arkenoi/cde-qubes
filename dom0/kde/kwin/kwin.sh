#!/bin/bash
# kwin.sh: KWin 6.4.4 with the corrections in this folder, in a dom0 with Fedora 41's KWin 6.4.4-3.fc41, as root.
#   look          what is installed, and whether the running KWin is the installed one
#   install DIR   DIR: new/, old/ and SHA256SUMS from build.sh. Puts the corrected packages in place of Fedora's and keeps Fedora's in /var/lib/vgpu/kwin-old.
#                 The running KWin stays as it is: the new one works after the next login, and that ends all windows
#   back          Fedora's own again, signature checked, also after the next login
set -euo pipefail
V=6.4.4-3.fc41 N=6.4.4-3.vgpu3.fc41 KEEP=/var/lib/vgpu/kwin-old; [ "$(id -u)" = 0 ] || { echo "as root, please"; exit 1; }
have() { rpm -qa --qf '%{NAME} %{VERSION}-%{RELEASE}\n' 'kwin*' | awk -v v="$1" '$2 == v {print $1}' | sort; }
look() {
    local p; rpm -qa 'kwin*' | sort
    # shellcheck disable=SC2046
    rpm -V $(have $V) $(have $N) || true
    for p in $(pgrep -x kwin_wayland); do
        if grep -q 'libkwin.so.*(deleted)' "/proc/$p/maps"; then echo "the running KWin $p still is the one from before: log in again"; else echo "the running KWin $p is the installed one"; fi
        echo "it holds $(find "/proc/$p/fd" -lname '*dmabuf*' | wc -l) descriptors of buffers, $(awk '/^VmRSS/ {print int($2 / 1024)}' "/proc/$p/status") MB"; done
}
case ${1:-} in
look) look ;;
install)
    cd "$2"; sha256sum --quiet -c SHA256SUMS; [ -n "$(have $V)" ] || { echo "KWin $V isn't installed here, so these packages don't fit"; have $N; exit 1; }
    new=() old=(); for p in $(have $V); do new+=("$(ls new/"$p-$N".*.rpm)"); old+=("$(ls old/"$p-$V".*.rpm)"); done
    if grep -v 'signatures OK' <<< "$(rpm -K "${old[@]}")"; then echo "Fedora's packages don't pass their signature check, nothing was changed"; exit 1; fi
    mkdir -p "$KEEP"; cp "${old[@]}" "$KEEP/"; rpm -U --test --define '_pkgverify_level digest' "${new[@]}"; rpm -U --define '_pkgverify_level digest' "${new[@]}"; look; echo "KWIN INSTALLED, works after the next login" ;;
back) ls "$KEEP"/*.rpm > /dev/null; if grep -v 'signatures OK' <<< "$(rpm -K "$KEEP"/*.rpm)"; then echo "signature check failed, nothing was changed"; exit 1; fi
    rpm -U --oldpackage "$KEEP"/*.rpm; look; echo "KWIN BACK, works after the next login" ;;
*) sed -n '2,6p' "$0" ;;
esac
