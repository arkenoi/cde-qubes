#!/bin/sh
# Build the two installer tarballs from this repository and its submodules:
#   dist/cde-qubes43-dom0.tar.gz      (copy to dom0, see dom0/README.txt)
#   dist/cde-qubes43-template.tar.gz (run from dom0, see template/README.txt)
# Needs git, tar, gzip and a C compiler (for the cde-decor GTK module; no GTK
# headers are needed, libgtk-3.so.0, libgdk-3.so.0 and libgobject-2.0.so.0 must
# be installed).
# The submodules are read at their committed revisions (git archive), so local
# changes in them are not packed.
set -eu

top=$(cd "$(dirname "$0")" && pwd)
cd "$top"
git submodule update --init dom0/cde dom0/qubes-top

out="$top/dist"
mkdir -p "$out"
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT

# the theme's source files (sprite sheets, generator scripts, test suite) are
# not installed
CDE_EXCLUDE='--exclude=tests --exclude=pytest.ini --exclude=legacy_readmes
  --exclude=gtk-2.0/img/SpritesGtk2.py --exclude=gtk-2.0/img/resource*.xcf
  --exclude=gtk-2.0/img/src/SpritesGtk2.py --exclude=gtk-2.0/img/src/resource*.xcf
  --exclude=img2/resource*.xcf
  --exclude=gtk-3.16/go --exclude=gtk-3.16/process.py
  --exclude=gtk-3.20/go --exclude=gtk-3.20/process.py
  --exclude=gtk-4.0/go --exclude=gtk-4.0/process.py
  --exclude=img/*.orig.png --exclude=img2/SpritesGtk2.py --exclude=img2/readme'

# cde-decor: GTK 3 module, built without GTK headers. It must carry NEEDED entries
# for GTK and GObject: without them, programs that load GTK privately (python gi)
# crash with "undefined symbol gtk_widget_get_type".
# The templates get their own build of it (template/src/cde-decor-orage.c: the same
# terminal part plus Orage's CDE colours, which also calls GDK), under the same
# name, so the module path that setup.sh and cde-theme-apply list stays the same.
check_needed() {  # check_needed SO LIB...
    so=$1; shift
    needed=$(readelf -d "$so" | grep NEEDED)
    for lib in "$@"; do
        case $needed in *"[$lib]"*) ;; *) echo "$so: no NEEDED $lib" >&2; exit 1;; esac
    done
}
cc -O2 -shared -fPIC -Wl,--no-as-needed -Wl,-z,defs -o "$work/libcde-decor.so" \
    src/cde-decor/cde-decor.c -l:libgtk-3.so.0 -l:libgobject-2.0.so.0 -l:libglib-2.0.so.0
check_needed "$work/libcde-decor.so" libgtk-3.so.0 libgobject-2.0.so.0 libglib-2.0.so.0
mkdir -p "$work/tpl-lib"
cc -O2 -shared -fPIC -Wl,--no-as-needed -Wl,-z,defs -I src/cde-decor -o "$work/tpl-lib/libcde-decor.so" \
    template/src/cde-decor-orage.c \
    -l:libgtk-3.so.0 -l:libgdk-3.so.0 -l:libgobject-2.0.so.0 -l:libglib-2.0.so.0
check_needed "$work/tpl-lib/libcde-decor.so" libgtk-3.so.0 libgdk-3.so.0 libgobject-2.0.so.0 libglib-2.0.so.0

# --- dom0 ---------------------------------------------------------------------
d="$work/cde-qubes43-dom0"
mkdir -p "$d/cde" "$d/qubes-top" "$d/cde-decor" "$d/fonts"
cp -p dom0/README.txt dom0/SOURCE.txt dom0/install-dom0.sh dom0/uninstall-dom0.sh dom0/traybox.py "$d/"
cp -Rp dom0/icons dom0/tools "$d/"
# shellcheck disable=SC2086
git -C dom0/cde archive --format=tar HEAD | tar -x -C "$d/cde" $CDE_EXCLUDE
git -C dom0/qubes-top archive --format=tar HEAD | tar -x -C "$d/qubes-top" --exclude=tests
cp -p src/cde-decor/cde-decor.c "$work/libcde-decor.so" "$d/cde-decor/"
cp -Rp fonts/charis-sil "$d/fonts/"

# --- templates ------------------------------------------------------------------
t="$work/cde-qubes43-template"
p="$t/payload"
mkdir -p "$p/themes/cdetheme" "$p/icons" "$p/fonts" "$p/lib" "$p/share/obsidian/CDE Motif" \
    "$p/share/chromium-theme" "$p/share/chromium-controls" "$p/share/firefox" "$t/src"
cp -p template/README.txt template/install-template.sh "$t/"
cp -p template/payload/setup.sh template/payload/cde-theme-apply "$p/"
cp -Rp template/payload/whonix "$p/"
cp -p template/payload/share/qt-palette.json template/payload/share/orage.css \
    template/payload/share/claws.css "$p/share/"
cp -Rp template/payload/share/xdg "$p/share/"
cp -Rp template/payload/share/claws-mail-themes "$p/share/"
# the GTK theme and the NsCDE icons as the dom0 panel ships them
# shellcheck disable=SC2086
git -C dom0/cde archive --format=tar HEAD gtk-2.0 gtk-3.0 gtk-3.16 gtk-3.20 gtk-4.0 img img2 index.theme |
    tar -x -C "$p/themes/cdetheme" $CDE_EXCLUDE
git -C dom0/cde archive --format=tar HEAD icon_themes/NsCDE | tar -x -C "$p/icons" --strip-components=1
# our index.theme, and names NsCDE lacks as links to its own icons (Orage's app icon ->
# the calendar page, gtk-ok -> dialog-ok-apply) so they don't fall back to colour ones
cp -RPp template/overrides/NsCDE/. "$p/icons/NsCDE/"
cp -Rp fonts/charis-sil "$p/fonts/"
cp -p "$work/tpl-lib/libcde-decor.so" "$p/lib/"
cp -Rp browsers/firefox/chrome browsers/firefox/user.js browsers/firefox/install.sh "$p/share/firefox/"
cp -Rp browsers/chromium-theme/manifest.json browsers/chromium-theme/images "$p/share/chromium-theme/"
cp -p browsers/chromium-controls/manifest.json browsers/chromium-controls/motif.css "$p/share/chromium-controls/"
cp -p obsidian/manifest.json obsidian/theme.css "$p/share/obsidian/CDE Motif/"
cp -p src/cde-decor/cde-decor.c template/src/cde-decor-orage.c template/src/make_kdeglobals.py \
    template/src/whonix_icons.py template/src/claws_theme.py template/src/claws_toolbar_art.py "$t/src/"
git -C dom0/cde show HEAD:scripts/QtPalette.py > "$t/src/QtPalette.py"

for name in cde-qubes43-dom0 cde-qubes43-template; do
    tar -C "$work" --owner=0 --group=0 --numeric-owner --sort=name -czf "$out/$name.tar.gz" "$name"
    echo "$out/$name.tar.gz"
done
