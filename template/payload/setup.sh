#!/bin/sh
# Runs as root INSIDE the template (sent there by install-template.sh in dom0).
#   setup.sh install    install theme, icons, font, browser files; make them the defaults
#   setup.sh uninstall  remove all of it and restore the original default settings
set -eu
P=$(cd "$(dirname "$0")" && pwd)
R=${CDE_TEST_ROOT:-}   # test hook only; empty in real use
STATE=$R/var/lib/cde-qubes
BK=$STATE/backup
SHARE=$R/usr/share/cde-qubes
FONTDIR=$R/usr/share/fonts/cde-charis-sil
CLAWS=$R/usr/share/claws-mail/themes
XFCONF=$R/etc/xdg/xfce4/xfconf/xfce-perchannel-xml/xsettings.xml
DEFAULTS="$R/etc/gtk-3.0/settings.ini $R/etc/gtk-4.0/settings.ini $R/etc/gtk-2.0/gtkrc $XFCONF"

say() { echo "  [$(hostname)] $*"; }

backup_once() {
    [ -d "$BK" ] && return 0
    mkdir -p "$BK"
    for f in $DEFAULTS; do
        if [ -e "$f" ]; then
            mkdir -p "$BK$(dirname "${f#$R}")"; cp -a "$f" "$BK${f#$R}"
        else
            echo "$f" >> "$BK/absent"
        fi
    done
}

set_defaults() {
    python3 - "$XFCONF" "$R" <<'EOF'
import configparser, os, sys, xml.etree.ElementTree as ET
R = sys.argv[2]
THEME, ICONS = "cdetheme", "NsCDE"
MOD = "/usr/lib/cde-qubes/libcde-decor.so"   # NOT /usr/local: qubes don't inherit it from the template

def add_mod(cur):
    # drop any older cde-decor path (e.g. the /usr/local one from earlier versions)
    parts = [m for m in (cur or "").split(":") if m and (m == MOD or not m.endswith("/libcde-decor.so"))]
    return ":".join(parts if MOD in parts else parts + [MOD])

# GTK 3/4 system defaults (used when no xsettings daemon overrides them)
for path in (R + "/etc/gtk-3.0/settings.ini", R + "/etc/gtk-4.0/settings.ini"):
    cp = configparser.ConfigParser(interpolation=None)
    cp.optionxform = str
    if os.path.exists(path):
        cp.read(path)
    if not cp.has_section("Settings"):
        cp.add_section("Settings")
    cp["Settings"]["gtk-theme-name"] = THEME
    cp["Settings"]["gtk-icon-theme-name"] = ICONS
    if "gtk-3.0" in path:   # GTK 4 has no modules
        cp["Settings"]["gtk-modules"] = add_mod(cp["Settings"].get("gtk-modules"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        cp.write(f, space_around_delimiters=False)

# GTK 2
path = R + "/etc/gtk-2.0/gtkrc"
lines = []
if os.path.exists(path):
    lines = [l for l in open(path) if not l.lstrip().startswith(("gtk-theme-name", "gtk-icon-theme-name"))]
lines += [f'gtk-theme-name="{THEME}"\n', f'gtk-icon-theme-name="{ICONS}"\n']
os.makedirs(os.path.dirname(path), exist_ok=True)
open(path, "w").writelines(lines)

# Xfce xsettings default (what xfsettingsd uses for users who never changed it)
path = sys.argv[1]
if os.path.isdir(R + "/etc/xdg/xfce4") or os.path.exists(path):
    if os.path.exists(path):
        tree = ET.parse(path)
        root = tree.getroot()
    else:
        root = ET.Element("channel", name="xsettings", version="1.0")
        tree = ET.ElementTree(root)
    net = next((p for p in root.findall("property") if p.get("name") == "Net"), None)
    if net is None:
        net = ET.SubElement(root, "property", name="Net", type="empty")
    for key, val in (("ThemeName", THEME), ("IconThemeName", ICONS)):
        prop = next((p for p in net.findall("property") if p.get("name") == key), None)
        if prop is None:
            prop = ET.SubElement(net, "property", name=key, type="string")
        prop.set("type", "string")
        prop.set("value", val)
    gtk = next((p for p in root.findall("property") if p.get("name") == "Gtk"), None)
    if gtk is None:
        gtk = ET.SubElement(root, "property", name="Gtk", type="empty")
    prop = next((p for p in gtk.findall("property") if p.get("name") == "Modules"), None)
    if prop is None:
        prop = ET.SubElement(gtk, "property", name="Modules", type="string")
    prop.set("type", "string")
    prop.set("value", add_mod(prop.get("value")))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tree.write(path, encoding="UTF-8", xml_declaration=True)
EOF
}

restore_defaults() {
    [ -d "$BK" ] || { say "no backup of default settings found, leaving them"; return 0; }
    for f in $DEFAULTS; do
        if [ -e "$BK${f#$R}" ]; then cp -a "$BK${f#$R}" "$f"; fi
    done
    if [ -f "$BK/absent" ]; then
        while read -r f; do rm -f "$f"; rmdir "$(dirname "$f")" 2>/dev/null || true; done < "$BK/absent"
    fi
    rm -rf "$BK"
}

# Whonix / Kicksecure tools name their icons by file path (icon-pack-dist, sdwdate-gui,
# tor-control-panel), so no icon theme reaches them: swap those files for the CDE ones in
# payload/whonix, with dpkg-divert so package upgrades keep ours and --uninstall puts the
# originals (kept as <file>.cde-orig) back. Only files that exist here, only on dpkg systems.
DIVERTED=$STATE/diverted
divert() { dpkg-divert ${R:+--root "$R"} "$@"; }

swap_icons() {
    [ -d "$P/whonix" ] && command -v dpkg-divert >/dev/null 2>&1 || return 0
    n=0
    for f in $(cd "$P/whonix" && find . -type f | sed 's#^\.##' | sort); do
        to=$(divert --truename "$f")
        if [ "$to" = "$f" ]; then                 # not diverted yet
            [ -e "$R$f" ] || continue             # that tool isn't installed in this template
            divert --local --rename --divert "$f.cde-orig" --add "$f" >/dev/null ||
                { say "could not divert $f; left as it is"; continue; }
        elif [ "$to" != "$f.cde-orig" ]; then
            continue                              # someone else's diversion: leave it
        fi
        install -m 0644 "$P/whonix$f" "$R$f"
        grep -qxF "$f" "$DIVERTED" 2>/dev/null || echo "$f" >> "$DIVERTED"
        n=$((n + 1))
    done
    [ "$n" = 0 ] || say "Whonix tools: $n icon files now CDE ones (originals kept as *.cde-orig)"
}

restore_icons() {
    [ -f "$DIVERTED" ] || return 0
    while read -r f; do
        [ -n "$f" ] || continue
        if [ "$(divert --truename "$f")" = "$f.cde-orig" ]; then
            rm -f "$R$f"
            divert --rename --remove "$f" >/dev/null || say "could not restore $f (see dpkg-divert --list)"
        fi
    done < "$DIVERTED"
    rm -f "$DIVERTED"
}

refresh_caches() {
    command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -f -q $R/usr/share/icons/NsCDE 2>/dev/null || true
    command -v fc-cache >/dev/null 2>&1 && fc-cache -f ${R:+"$FONTDIR"} >/dev/null 2>&1 || true
}

case "${1:-}" in
install)
    command -v python3 >/dev/null 2>&1 || { say "python3 is required in the template"; exit 1; }
    . /etc/os-release 2>/dev/null || true
    say "installing into ${PRETTY_NAME:-unknown distribution}"
    backup_once
    rm -rf $R/usr/share/themes/cdetheme $R/usr/share/icons/NsCDE "$FONTDIR" "$SHARE"
    mkdir -p $R/usr/share/themes $R/usr/share/icons $R/usr/share/fonts $R/usr/bin "$SHARE"
    cp -r "$P/themes/cdetheme" $R/usr/share/themes/cdetheme
    cp -r "$P/icons/NsCDE" $R/usr/share/icons/NsCDE
    cp -r "$P/fonts/charis-sil" "$FONTDIR"
    cp -r "$P/share/." "$SHARE/"
    # Claws Mail lists pixmap themes only from /usr/share/claws-mail/themes and the user's
    # ~/.claws-mail/themes; the user picks it there or with cde-theme-apply --claws
    rm -rf "$CLAWS/CDE"; mkdir -p "$CLAWS"
    mv "$SHARE/claws-mail-themes/CDE" "$CLAWS/CDE"; rmdir "$SHARE/claws-mail-themes"
    # files under /usr/local are per-qube in Qubes (not inherited), so use /usr
    rm -rf $R/usr/local/bin/cde-theme-apply $R/usr/local/lib/cde-qubes   # left by earlier versions
    install -m 0755 "$P/cde-theme-apply" $R/usr/bin/cde-theme-apply
    install -D -m 0644 "$P/lib/libcde-decor.so" $R/usr/lib/cde-qubes/libcde-decor.so
    # Qt apps: CDE colours, bevelled "Windows" style. Apps started from the Qubes menu
    # run through a login shell, so profile.d applies. Qt 6's GTK plugin (exact colours
    # from qt-palette.json, matching GTK apps) when the template has it; else Qt's
    # built-in KDE theme, in every Qt 5 and Qt 6 build, which reads our kdeglobals
    # (same colours, NsCDE icons, Charis SIL) - Whonix 18 has no GTK plugin and no Qt 5
    # theme plugin at all. Sorted after Whonix's 15_desktop-config-dist.sh, so this wins.
    # Whonix / Kicksecure log users in with zsh, whose /etc/zsh/zprofile reads only
    # /etc/zprofile.d/*.zsh (Whonix links its own profile.d scripts there), so ours is
    # linked there too; the script is plain sh that zsh runs as well (no wildcards: zsh
    # stops a script at one that matches nothing). Whonix also runs its profile scripts
    # again from /etc/X11/Xsession.d when the GUI session starts (15_desktop-config-dist
    # sets QT_QPA_PLATFORMTHEME=lxqt there), and apps from the Qubes menu inherit that
    # session (qrexec fork server), so ours is linked there too, sorted last.
    mkdir -p $R/etc/profile.d
    cat > $R/etc/profile.d/cde-qt.sh <<'QT'
# added by the CDE template installer (cde-qubes); removed by its --uninstall
# (read by sh/bash login shells, by zsh through /etc/zprofile.d/90_cde-qt.zsh and by
# the X session through /etc/X11/Xsession.d/90_cde-qt)
export QT_STYLE_OVERRIDE=Windows
cde_qt_gtk=
for cde_qt_f in /usr/lib64/qt6/plugins/platformthemes/libqgtk3.so \
                /usr/lib/qt6/plugins/platformthemes/libqgtk3.so \
                /usr/lib/x86_64-linux-gnu/qt6/plugins/platformthemes/libqgtk3.so \
                /usr/lib/aarch64-linux-gnu/qt6/plugins/platformthemes/libqgtk3.so; do
    [ -e "$cde_qt_f" ] && cde_qt_gtk=1
done
if [ -n "$cde_qt_gtk" ]; then
    export QT_QPA_PLATFORMTHEME=gtk3
    export QT_GUI_GTK_JSON=/usr/share/cde-qubes/qt-palette.json
else
    export QT_QPA_PLATFORMTHEME=kde
    export KDE_SESSION_VERSION="${KDE_SESSION_VERSION:-5}"   # Qt reads kdeglobals only when set
    # our folder first (moved there if something prepended others since)
    cde_qt_d=":${XDG_CONFIG_DIRS:-/etc/xdg}:"
    while case $cde_qt_d in *:/usr/share/cde-qubes/xdg:*) true ;; *) false ;; esac; do
        cde_qt_d="${cde_qt_d%%:/usr/share/cde-qubes/xdg:*}:${cde_qt_d#*:/usr/share/cde-qubes/xdg:}"
    done
    cde_qt_d="${cde_qt_d#:}"; cde_qt_d="${cde_qt_d%:}"
    export XDG_CONFIG_DIRS="/usr/share/cde-qubes/xdg${cde_qt_d:+:$cde_qt_d}"
fi
unset cde_qt_f cde_qt_gtk cde_qt_d
QT
    if [ -d $R/etc/zprofile.d ]; then
        ln -sfn ../profile.d/cde-qt.sh $R/etc/zprofile.d/90_cde-qt.zsh
    fi
    if [ -d $R/etc/X11/Xsession.d ]; then
        ln -sfn ../../profile.d/cde-qt.sh $R/etc/X11/Xsession.d/90_cde-qt
    fi
    # the same for apps started as systemd user services, which never read profile.d
    # (Whonix's sdwdate-gui tray): a user environment generator
    mkdir -p $R/usr/lib/systemd/user-environment-generators
    cat > $R/usr/lib/systemd/user-environment-generators/90-cde-qt <<'GEN'
#!/bin/sh
# added by the CDE template installer (cde-qubes); removed by its --uninstall
# Same Qt settings as /etc/profile.d/cde-qt.sh, for systemd user services.
gtk=
for f in /usr/lib64/qt6/plugins/platformthemes/libqgtk3.so \
         /usr/lib/qt6/plugins/platformthemes/libqgtk3.so \
         /usr/lib/x86_64-linux-gnu/qt6/plugins/platformthemes/libqgtk3.so \
         /usr/lib/aarch64-linux-gnu/qt6/plugins/platformthemes/libqgtk3.so; do
    [ -e "$f" ] && gtk=1
done
echo QT_STYLE_OVERRIDE=Windows
if [ -n "$gtk" ]; then
    echo QT_QPA_PLATFORMTHEME=gtk3
    echo QT_GUI_GTK_JSON=/usr/share/cde-qubes/qt-palette.json
else
    echo QT_QPA_PLATFORMTHEME=kde
    echo "KDE_SESSION_VERSION=${KDE_SESSION_VERSION:-5}"
    case ":${XDG_CONFIG_DIRS:-}:" in
        *:/usr/share/cde-qubes/xdg:*) ;;
        *) echo "XDG_CONFIG_DIRS=/usr/share/cde-qubes/xdg:${XDG_CONFIG_DIRS:-/etc/xdg}" ;;
    esac
fi
GEN
    chmod 0755 $R/usr/lib/systemd/user-environment-generators/90-cde-qt
    chmod -R u=rwX,go=rX $R/usr/share/themes/cdetheme $R/usr/share/icons/NsCDE "$FONTDIR" "$SHARE" "$CLAWS/CDE"
    chmod 0755 "$SHARE/firefox/install.sh"
    set_defaults
    swap_icons
    refresh_caches
    say "done: theme cdetheme, icons NsCDE, font Charis SIL are now the defaults"
    ;;
uninstall)
    rm -rf $R/usr/share/themes/cdetheme $R/usr/share/icons/NsCDE "$FONTDIR" "$SHARE" $R/usr/bin/cde-theme-apply $R/usr/lib/cde-qubes $R/usr/local/bin/cde-theme-apply $R/usr/local/lib/cde-qubes $R/etc/profile.d/cde-qt.sh $R/etc/zprofile.d/90_cde-qt.zsh $R/etc/X11/Xsession.d/90_cde-qt $R/usr/lib/systemd/user-environment-generators/90-cde-qt
    rm -rf "$CLAWS/CDE"; rmdir "$CLAWS" $R/usr/share/claws-mail 2>/dev/null || true   # only if now empty
    restore_icons
    restore_defaults
    rmdir "$STATE" 2>/dev/null || true
    refresh_caches
    say "removed; original default settings restored"
    ;;
*)
    echo "usage: setup.sh install|uninstall" >&2; exit 2 ;;
esac
