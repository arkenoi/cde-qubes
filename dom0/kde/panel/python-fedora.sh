#!/bin/bash
# python-fedora.sh OUT: make the kit's python.tar.xz from Fedora 41's own signed packages, as root in a container of Dockerfile.fedora.
# It has the panel's Python modules and the libraries that they need, which look for each other by relative paths. Not in it: what every
# system with Plasma has and what must be the system's own (the C library, OpenGL, X11, fonts, D-Bus).
set -eu
OUT=$1 ; B=$(mktemp -d)/python ; M=$B/modules ; L=$B/lib64 ; mkdir -p "$M" "$L/qt5/plugins"
dnf -q -y install --setopt=install_weak_deps=False python3-qt5 qt5-qtsvg python3-pillow python3-pyxdg python3-xlib python3-pyyaml patchelf >/tmp/dnf2.log 2>&1 || { tail -30 /tmp/dnf2.log ; exit 1 ; }
V=$(python3 -c 'import sys; print("python%d.%d" % sys.version_info[:2])') ; S=/usr/lib64/$V/site-packages ; P=/usr/lib/$V/site-packages
mkdir -p "$M"/{PyQt5/PyQt5,PIL,xdg,Xlib,yaml}
cp "$S"/PyQt5/__init__.py "$S"/PyQt5/{sip*,QtCore,QtGui,QtWidgets,QtDBus,QtX11Extras,QtSvg}.*so "$M/PyQt5/PyQt5/"
cp -r "$S/PIL" "$M/PIL/" ; cp -r "$P/xdg" "$M/xdg/" ; cp -r "$P/Xlib" "$M/Xlib/" ; cp "$P/six.py" "$M/Xlib/" ; cp -r "$S/yaml" "$S"/_yaml* "$M/yaml/"
( cd /usr/lib64/qt5/plugins && cp --parents platforms/libq{xcb,offscreen}.so imageformats/libq*.so iconengines/libqsvgicon.so platforminputcontexts/libcompose*.so "$L/qt5/plugins/" )
cat >> "$M/PyQt5/PyQt5/__init__.py" <<'P'

# added for the kit: Qt's plugins are beside it, not in /usr. Said here, so that no program started from the panel inherits a variable
import os.path
from PyQt5 import QtCore
QtCore.QCoreApplication.addLibraryPath(os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../../lib64/qt5/plugins')))
P
find "$B" -name __pycache__ -prune -exec rm -r {} +
OWN='^(ld-linux.*|lib(c|m|dl|pthread|rt|resolv|stdc\+\+|gcc_s|GL|EGL|GLX|OpenGL|GLdispatch|X11|X11-xcb|Xau|Xext|xcb|fontconfig|freetype|glib-2.0|gthread-2.0|dbus-1|systemd|z|expat|cap|python3.*))\.so'
list() { find "$B" -name '*.so*' -type f -exec ldd {} + 2>/dev/null | awk '$2 == "=>" && $3 ~ /^\// {print $3}' | sort -u ; }
for f in $(list) ; do
    [[ "$(basename "$f")" =~ $OWN ]] && continue
    cp -L "$f" "$L/$(basename "$f")" ; rpm -qf --qf '%{NAME}\n' "$(readlink -f "$f")" | head -1 >> /tmp/used
done
if ldd $(find "$B" -name '*.so*' -type f) | grep "not found" ; then exit 1 ; fi
find "$B" -name '*.so*' -type f | while read -r f ; do chmod u+w "$f" ; patchelf --set-rpath "\$ORIGIN/$(realpath --relative-to="$(dirname "$f")" "$L")" "$f" ; done
{ echo "From Fedora 41's packages (their licenses: see there):" ; sort -u /tmp/used <(echo python3-qt5 ; echo python3-qt5-base ; echo qt5-qtbase-gui ; echo qt5-qtsvg ; echo python3-pillow ; echo python3-pyxdg ; echo python3-xlib ; echo python3-six ; echo python3-pyyaml) \
    | xargs rpm -q --qf '%{NEVRA} %{LICENSE}\n' ; } > "$B/PACKAGES"
cat "$B/PACKAGES" ; du -sh "$B"
ls "$L" | tr "\n" " "
mkdir /tmp/moved ; cp -r "$B" /tmp/moved/ ; rpm -e --nodeps $(rpm -qa 'qt5*' python3-qt5-base python3-qt5 --qf '%{NAME}\n')
PYTHONPATH=/tmp/moved/python/modules/PyQt5 QT_QPA_PLATFORM=offscreen QT_LOGGING_TO_CONSOLE=1 python3 -B -c '
from PyQt5 import QtCore, QtGui, QtWidgets, QtDBus, QtSvg, QtX11Extras
a = QtWidgets.QApplication([]) ; QtWidgets.QLabel("x").sizeHint()
print(QtCore.QT_VERSION_STR, a.libraryPaths(), sorted(bytes(f).decode() for f in QtGui.QImageReader.supportedImageFormats()))' || { echo "Qt does not work from the bundle" ; exit 1 ; }
tar -C "$B" --sort=name --owner=0 --group=0 --mtime=2027-01-01 -cJf "$OUT/python.tar.xz" . ; ls -l "$OUT/python.tar.xz"
