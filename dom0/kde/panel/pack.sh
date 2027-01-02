#!/bin/bash
# pack.sh OUT: make the kit's cde-panel, README.md and home.tar.xz in OUT, from this repository and its submodules.
# python.tar.xz comes from python-fedora.sh. @HOME@ stands for the home folder, @MODULES@ for the Python modules; cde-panel fills them in.
set -eu
HERE="$(cd "$(dirname "$0")" && pwd)" ; Q="$(cd "$HERE/../../.." && pwd)" ; CDE="$Q/dom0/cde" ; OUT=$1 ; T=$(mktemp -d) ; H="$T/home"
mkdir -p "$H/.themes" "$H/.config" "$H/.local/share/icons/hicolor/48x48/apps" "$H/.local/share/fonts" "$H/.local/share/cde-qubes"
# the theme's folder, without what only an installation needs: icon theme, tests, pictures of the README
tar -C "$CDE" --exclude=./.git --exclude=./icon_themes --exclude=./tests --exclude=./legacy_readmes --exclude=__pycache__ --exclude='./make_pyinstaller*' \
    --exclude=./install.py --transform 's,^\.,cdetheme,' -cf - . | tar -C "$H/.themes" -xf -
chmod 755 "$H/.themes/cdetheme/startpanel"      # Xfce's autostart runs it, where both sessions share the theme
cp -r "$CDE/scripts/CdePanel" "$H/.config/CdePanel" ; echo notfirstrun > "$H/.config/CdePanel/notfirstrun"     # no message about ImageMagick
mkdir -p "$H/.local/share/applications" ; A="$H/.local/share/applications" ; D="$H/.config/CdePanel/drawers"
cp "$CDE"/scripts/CdePanel/applications/*.desktop "$A/"
cp "$CDE"/scripts/CdePanel/xpm/* "$H/.local/share/icons/hicolor/48x48/apps/" 2>/dev/null || true
cp -r "$Q/fonts/charis-sil" "$H/.local/share/fonts/cde-charis-sil"
for f in "$Q"/dom0/icons/tray/*/* ; do install -D -m 644 "$f" "$H/.local/share/icons/hicolor/$(basename "$(dirname "$f")")/apps/$(basename "$f")" ; done

# what install-dom0.sh of cde-qubes sets up, for KDE: options, the Qubes button with its drawer, Qubes Top
set_opt() { sed -i "/^$1:/d" "$H/.config/CdePanel/config" ; echo "$1: $2" >> "$H/.config/CdePanel/config" ; }
set_opt environment xfce ; set_opt font "Charis SIL" ; set_opt fontStyle Regular ; set_opt fontSize 13 ; set_opt nworkspaces 6
set_opt systray true ; set_opt themeBackdrops xfce ; set_opt perfmeterStyle graph
set_opt themeGtk false ; set_opt themeWindecs "''" ; set_opt paletteFrames false      # the trial leaves KDE's colours, fonts and frames alone
set_opt perfmeterCommand "@HOME@/.local/share/cde-qubes/qubes-top/cde-qubes-top"
entry() { printf '[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\nIcon=%s\nTerminal=false\nNoDisplay=true\n' "$2" "$3" "$4" "$5" > "$A/$1.desktop" ; }
while IFS='|' read -r id name comment ; do
    entry "cdemotif-qubes-$id" "$name" "$comment" "env PYTHONPATH=@MODULES@ python3 @HOME@/.themes/cdetheme/scripts/QubesMenu.py $id" "cdemotif-qubes-$id"
    echo "X-CDE-QubesMenu=$id" >> "$A/cdemotif-qubes-$id.desktop"
done <<'L'
apps|Apps|Applications in your qubes
templates|Templates|Templates and disposable templates
service|Service qubes|Network, USB and other service qubes
system|System tools|Qubes tools and dom0 settings
L
entry cdemotif-qubes-button Qubes "Qube Manager (the drawer above has the Qubes menu)" qubes-qube-manager cdemotif-qubes
install -D -m 644 "$Q/dom0/icons/cdemotif-qubes.png" "$H/.config/CdePanel/xpm/cdemotif-qubes.png"
cp "$Q/dom0/icons/cdemotif-qubes.png" "$H/.local/share/icons/hicolor/48x48/apps/"
cp -r "$Q/dom0/qubes-top" "$H/.local/share/cde-qubes/qubes-top" ; chmod 755 "$H/.local/share/cde-qubes/qubes-top/cde-qubes-top"
sed -i 's|^set -u$|set -u ; CDE_QUBES_TOP_PYTHONPATH=@MODULES@|' "$H/.local/share/cde-qubes/qubes-top/cde-qubes-top"     # it raises its window with Xlib
sed "s|@LAUNCHER@|@HOME@/.local/share/cde-qubes/qubes-top/cde-qubes-top|" "$Q/dom0/qubes-top/cdemotif-qubes-top.desktop.in" > "$A/cdemotif-qubes-top.desktop"
{ for id in apps templates service system top ; do echo "@HOME@/.local/share/applications/cdemotif-qubes-$id.desktop" ; done
  echo /usr/share/applications/open-qubes-app-menu.desktop ; } > "$D/Qubes"
for x in systemsettings kdesystemsettings org.kde.konsole org.kde.spectacle org.kde.plasma-systemmonitor ; do echo "/usr/share/applications/$x.desktop" ; done > "$D/DesktopSettings"
entry cdemotif-kde-calendar Calendar "This month" "python3 @HOME@/.themes/cdetheme/scripts/KdeCalendar.py" cdemotif-calendar
L="$H/.config/CdePanel/layout"
# dom0 has no browser and no calendar. CDE's own browser entry starts one in a new disposable, or in the workspace's favourite qube
sed -i 's|^date .*|date @HOME@/.local/share/applications/cdemotif-kde-calendar.desktop NODRAWER|
    s|^launcher [^ ]*firefox.desktop Internet|launcher @HOME@/.local/share/applications/cdemotif-web-browser.desktop Internet|' "$L"
sed -i '1i launcher @HOME@/.local/share/applications/cdemotif-qubes-button.desktop Qubes' "$L"
n=$(awk '$1 == "launcher" && $2 ~ /pavucontrol/ {print NR; exit}' "$L") ; sed -i "${n}i perfmeter NOAPP NODRAWER" "$L"
cat "$L" ; cp "$HERE/cde-panel" "$HERE/README.md" "$OUT/"
tar -C "$H" --sort=name --owner=0 --group=0 --mtime=2027-01-01 -cJf "$OUT/home.tar.xz" . ; du -sh "$H" "$OUT/home.tar.xz"
( cd "$OUT" && sha256sum cde-panel home.tar.xz python.tar.xz > SHA256SUMS && cat SHA256SUMS )
