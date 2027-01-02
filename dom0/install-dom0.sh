#!/bin/bash
# CDE / Motif panel + theme installer for Qubes OS 4.3 dom0 (Fedora 41, XFCE, X11).
# Upstream: https://github.com/netrunner01/cde  (pinned commit, see SOURCE.txt)
#
# Run as your normal dom0 user (NOT root):   ./install-dom0.sh [options]
#
#   --no-wallpaper   don't let the panel manage desktop wallpapers
#   --cde-windows    CDE window decorations (xfwm4) instead of the stock Qubes (Mofit) ones
#   --no-windows     keep the stock Qubes (Mofit) window decorations (default)
#   --no-gtk         don't switch GTK theme / icon theme / cursor / GTK font
#   --no-qt          don't theme Qt apps (Qube Manager etc.)
#   --xfce-traybox   keep a small Xfce panel (tray, clock, sound...) as a box in the
#                    top-right corner instead of the default: tray icons in the
#                    CDE panel (left of the workspace switcher), Xfce panel off
#   --no-traybox     leave the Xfce panel and its tray as they are
#   --stock-frames   leave dom0's window frames in the stock theme colours (default:
#                    the palette's hue; qube frames are never changed)
#   --no-autostart   don't start the panel at login
#   --no-start       don't start the panel at the end of install
#   --force          also reset the panel settings (~/.config/CdePanel) to defaults;
#                    the theme dir is always updated
#   -y, --yes        don't ask for confirmation
#
# Undo everything with ./uninstall-dom0.sh (also copied to ~/.local/share/cde-qubes/).
set -euo pipefail

HERE=$(cd "$(dirname "$(readlink -f "$0")")" && pwd)
SRC="$HERE/cde"
STATE="$HOME/.local/share/cde-qubes"
BACKUP="$STATE/backup"
THEMEDIR="$HOME/.themes/cdetheme"
CFG="$HOME/.config/CdePanel/config"

WALL=1 WIN=0 FRAMES=1 GTK=1 QT=1 TRAY=cde AUTOSTART=1 START=1 FORCE=0 YES=0
for a in "$@"; do
    case "$a" in
        --no-wallpaper) WALL=0 ;;
        --no-windows)   WIN=0 ;;
        --cde-windows)  WIN=1 ;;
        --stock-frames) FRAMES=0 ;;
        --no-gtk)       GTK=0 ;;
        --no-qt)        QT=0 ;;
        --no-traybox)   TRAY=none ;;
        --xfce-traybox) TRAY=box ;;
        --no-autostart) AUTOSTART=0 ;;
        --no-start)     START=0 ;;
        --force)        FORCE=1 ;;
        -y|--yes)       YES=1 ;;
        -h|--help)      awk 'NR>1 && /^set -euo/ {exit} NR>1' "$0"; exit 0 ;;
        *) echo "Unknown option: $a (see --help)"; exit 2 ;;
    esac
done

die() { echo "ERROR: $*" >&2; exit 1; }
yn()  { [ "$1" = 1 ] && echo yes || echo no; }

[ "$(id -u)" -ne 0 ] || die "run as your normal dom0 user, not root (it uses sudo only for packages)"
[ -d "$SRC/scripts" ] || die "bundle incomplete: $SRC/scripts missing"
[ "$(uname -m)" = x86_64 ] || die "expected x86_64"
if [ "$(hostname)" != dom0 ] || ! command -v qubes-dom0-update >/dev/null; then
    echo "WARNING: this doesn't look like Qubes dom0 (hostname=$(hostname))."
    [ "$YES" = 1 ] || { read -rp "Continue anyway? [y/N] " r; [[ "$r" =~ ^[yY] ]] || exit 1; }
fi
if [ -n "${WAYLAND_DISPLAY:-}" ]; then die "Wayland session detected; the panel is X11-only"; fi
[ -n "${DISPLAY:-}" ] || export DISPLAY=:0

echo "CDE panel for Qubes 4.3 dom0"
echo "  manage wallpapers:          $(yn $WALL)"
echo "  CDE window decorations:     $(yn $WIN)  (default: stock Qubes/Mofit)"
echo "  CDE GTK/icons/cursor/font:  $(yn $GTK)"
echo "  Qt apps (Qube Manager):     $(yn $QT)"
echo "  tray icons:                 $(case $TRAY in cde) echo "CDE panel (Xfce panel off)";; box) echo "small Xfce box, top right";; *) echo "Xfce panel unchanged";; esac)"
echo "  autostart at login:         $(yn $AUTOSTART)"
echo "  overwrite existing install: yes if one exists (always updated)"
if [ "$YES" != 1 ]; then read -rp "Proceed? [Y/n] " r; [[ -z "$r" || "$r" =~ ^[yY] ]] || exit 1; fi

# ---------------------------------------------------------------- 1. packages
PKGS=(python3 python3-qt5 python3-pillow python3-pyxdg python3-xlib python3-pyyaml ImageMagick xhost xfconf)
MISSING=()
for p in "${PKGS[@]}"; do rpm -q "$p" >/dev/null 2>&1 || MISSING+=("$p"); done
if [ ${#MISSING[@]} -gt 0 ]; then
    echo; echo "==> Installing via qubes-dom0-update: ${MISSING[*]}"
    sudo qubes-dom0-update -y "${MISSING[@]}"
else
    echo "==> All packages already installed"
fi
python3 -c 'import PyQt5.QtWidgets, PIL, xdg, Xlib, yaml' \
    || die "Python modules still missing after package install"
command -v convert >/dev/null || die "ImageMagick 'convert' not found"
# colors.py (not packaged in Fedora) is vendored in cde/scripts/colors
PYTHONPATH="$SRC/scripts" python3 -c 'from colors import hsv, hex' || die "vendored colors.py broken"

# ---------------------------------------------------------------- 2. backup (once)
mkdir -p "$STATE"
if [ -d "$BACKUP" ]; then
    echo "==> Keeping existing pre-CDE backup in $BACKUP (from first install)"
else
    echo "==> Backing up current desktop settings to $BACKUP"
    mkdir -p "$BACKUP"
    for ch in xsettings xfwm4 xfce4-desktop; do
        xfconf-query -c "$ch" -lv > "$BACKUP/$ch.lv" 2>/dev/null || true
        f="$HOME/.config/xfce4/xfconf/xfce-perchannel-xml/$ch.xml"
        [ -f "$f" ] && cp -a "$f" "$BACKUP/$ch.xml"
    done
    for v in gtk-3.0 gtk-4.0; do
        if [ -f "$HOME/.config/$v/gtk.css" ]; then cp -a "$HOME/.config/$v/gtk.css" "$BACKUP/$v.gtk.css"
        else touch "$BACKUP/$v.gtk.css.absent"; fi
    done
    # files the installer drops into shared dirs - remember only ones that didn't exist yet
    : > "$BACKUP/created-files"
    for f in "$SRC"/scripts/CdePanel/applications/*; do
        t="$HOME/.local/share/applications/$(basename "$f")"
        [ -e "$t" ] || echo "$t" >> "$BACKUP/created-files"
    done
    for f in "$SRC"/scripts/CdePanel/xpm/*; do
        t="$HOME/.local/share/icons/hicolor/48x48/apps/$(basename "$f")"
        [ -e "$t" ] || echo "$t" >> "$BACKUP/created-files"
    done
    date -Is > "$BACKUP/timestamp"
fi

# ---------------------------------------------------------------- 3. install
echo; echo "==> Installing theme + panel"
# An existing install is always updated: without --force install.py silently
# keeps the old theme/scripts dir. The panel regenerates its colour files on start.
if [ "$FORCE" = 1 ] || [ -e "$THEMEDIR" ]; then
    pkill -f "$THEMEDIR/scripts/cdepanel.py" 2>/dev/null || true
    # wait for it to go, so it can't write its layout/drawers over the changes below
    for _ in 1 2 3 4 5 6 7 8 9 10; do pgrep -f "$THEMEDIR/scripts/cdepanel.py" >/dev/null || break; sleep 1; done
    pkill -KILL -f "$THEMEDIR/scripts/cdepanel.py" 2>/dev/null || true
    # install.py --force also resets ~/.config/CdePanel; keep the user's panel setup
    CFGDIR=$(dirname "$CFG"); KEEP=""
    if [ "$FORCE" != 1 ] && [ -d "$CFGDIR" ]; then
        KEEP="$CFGDIR.keep-$$"; mv "$CFGDIR" "$KEEP"
    fi
    python3 "$SRC/install.py" --force
    if [ -n "$KEEP" ]; then
        rm -rf "$CFGDIR"; mv "$KEEP" "$CFGDIR"
        echo "  kept your panel settings in $CFGDIR"
    fi
else
    printf 'y\n' | python3 "$SRC/install.py"
fi

# ---------------------------------------------------------------- 4. config toggles
set_opt() {  # key value
    if grep -q "^$1:" "$CFG"; then sed -i "s|^$1:.*|$1: $2|" "$CFG"; else echo "$1: $2" >> "$CFG"; fi
}
[ -f "$CFG" ] || die "$CFG missing after install"
set_opt environment xfce
# Charis SIL 6.2 ships with the bundle: the Fedora package may be Charis 7, whose
# family is just "Charis", and then GTK silently falls back to DejaVu Serif.
mkdir -p "$HOME/.local/share/fonts"
rm -rf "$HOME/.local/share/fonts/cde-charis-sil"
cp -r "$HERE/fonts/charis-sil" "$HOME/.local/share/fonts/cde-charis-sil"
fc-cache -f "$HOME/.local/share/fonts/cde-charis-sil" >/dev/null 2>&1 || true
fc-match -f '%{family}\n' "Charis SIL" | grep -q "Charis SIL" \
    || echo "   WARNING: fontconfig does not find Charis SIL; text will fall back to another serif"
set_opt font "Charis SIL"
set_opt fontStyle Regular
set_opt fontSize 13
set_opt themeBackdrops "$([ $WALL = 1 ] && echo xfce || echo "''")"
set_opt themeWindecs   "$([ $WIN  = 1 ] && echo xfce || echo "''")"
# The panel keeps GTK theme, icons, cursor and fonts in sync with its palette/font
# settings (--no-gtk turns that off). Window decorations stay stock Qubes unless
# --cde-windows: the panel only touches what its config enables.
set_opt themeGtk       "$([ $GTK  = 1 ] && echo true || echo false)"
set_opt nworkspaces 6
# xflock4 does not lock a Qubes dom0 session: ask xfce4-screensaver (a custom command is kept)
grep -qx 'lockbuttoncommand: xflock4' "$CFG" && set_opt lockbuttoncommand "xfce4-screensaver-command --lock"
set_opt systray "$([ "$TRAY" = cde ] && echo true || echo false)"

# ---------------------------------------------------------------- 4d. theme start state / cleanup
if [ "$GTK" = 1 ]; then
    xfconf-query -c xsettings -p /Net/ThemeName -n -t string -s cdetheme
    xfconf-query -c xsettings -p /Net/IconThemeName -n -t string -s NsCDE
    # "cde" cursor theme the panel selects: an empty theme, so X uses its classic
    # core cursors (the CDE look) and Xfce's mouse settings can list it
    mkdir -p "$HOME/.icons/cde"
    printf '[Icon Theme]\nName=cde\nComment=Classic X11 core cursors (CDE look)\n' > "$HOME/.icons/cde/index.theme"
    echo "==> GTK: the panel keeps theme, icons, cursor and fonts in sync (window borders untouched)"
elif [ -d "$BACKUP" ]; then
    # --no-gtk: undo what an earlier GTK-managing install left behind
    rm -f "$HOME/.themes/cdetheme1"
    line=$(awk '$1=="/Gtk/CursorThemeName" {print; exit}' "$BACKUP/xsettings.lv" 2>/dev/null)
    xfconf-query -c xsettings -p /Gtk/CursorThemeName -n -t string -s "$(printf '%s' "$line" | sed -E 's/^[^[:space:]]+[[:space:]]*//')" 2>/dev/null || true
    for v in gtk-3.0 gtk-4.0; do
        if [ -f "$BACKUP/$v.gtk.css" ]; then cp -f "$BACKUP/$v.gtk.css" "$HOME/.config/$v/gtk.css"
        elif [ -f "$BACKUP/$v.gtk.css.absent" ]; then rm -f "$HOME/.config/$v/gtk.css"; fi
    done
    for p in /Net/ThemeName /Net/IconThemeName; do
        line=$(awk -v p="$p" '$1==p {print; exit}' "$BACKUP/xsettings.lv")
        [ -n "$line" ] && xfconf-query -c xsettings -p "$p" -s "$(printf '%s' "$line" | sed -E 's/^[^[:space:]]+[[:space:]]*//')" 2>/dev/null || true
    done
fi

# earlier versions let the panel force Gtk/FontName=Sans 10 and Xft/Antialias;
# put the user's own values back from the first-run backup
if [ -f "$BACKUP/xsettings.lv" ]; then
    # with GTK sync on, the panel sets Gtk/FontName from its own font setting
    for p in $([ "$GTK" = 1 ] || echo /Gtk/FontName) /Xft/Antialias /Xft/HintStyle /Xft/Hinting /Xft/RGBA /Xft/DPI; do
        line=$(awk -v p="$p" '$1==p {print; exit}' "$BACKUP/xsettings.lv")
        if [ -n "$line" ]; then
            xfconf-query -c xsettings -p "$p" -s "$(printf '%s' "$line" | sed -E 's/^[^[:space:]]+[[:space:]]*//')" 2>/dev/null || true
        else
            xfconf-query -c xsettings -p "$p" -r 2>/dev/null || true
        fi
    done
    echo "==> Font settings: restored your own (Gtk/FontName = $(xfconf-query -c xsettings -p /Gtk/FontName 2>/dev/null))"
fi

# stock Qubes window decorations: put back the xfwm4 settings from the first-run backup
if [ "$WIN" = 0 ] && [ -f "$BACKUP/xfwm4.lv" ]; then
    for p in /general/theme /general/button_layout /general/title_font /general/placement_mode; do
        line=$(awk -v p="$p" '$1==p {print; exit}' "$BACKUP/xfwm4.lv")
        if [ -n "$line" ]; then
            xfconf-query -c xfwm4 -p "$p" -s "$(printf '%s' "$line" | sed -E 's/^[^[:space:]]+[[:space:]]*//')" 2>/dev/null || true
        fi
    done
    echo "==> Window decorations: stock Qubes theme ($(xfconf-query -c xfwm4 -p /general/theme 2>/dev/null))"
fi

# ---------------------------------------------------------------- 4a. Qubes button + drawer
# Leftmost panel slot: the blue Qubes logo starts Qube Manager; its drawer holds
# Apps / Templates / Service qubes / System tools, which open the Qubes menu as
# cascading menus straight out of the drawer (scripts/QubesMenu.py, Drawer.py).
APPS="$HOME/.local/share/applications"; mkdir -p "$APPS"
CFGDIR=$(dirname "$CFG"); DD="$CFGDIR/drawers"; LAYOUT="$CFGDIR/layout"
# icons: the CDE set in CdePanel/xpm (installed to ~/.local/share/icons/hicolor)
for sec in "apps:Apps:cdemotif-qubes-apps:Applications in your qubes" \
           "templates:Templates:cdemotif-qubes-templates:Templates and disposable templates" \
           "service:Service qubes:cdemotif-qubes-service:sys-net, sys-usb and other service qubes" \
           "system:System tools:cdemotif-qubes-system:Qubes tools and dom0 settings"; do
    IFS=: read -r id name icon comment <<EOS
$sec
EOS
    cat > "$APPS/cdemotif-qubes-$id.desktop" <<DE
[Desktop Entry]
Type=Application
Name=$name
Comment=$comment
Exec=python3 $THEMEDIR/scripts/QubesMenu.py $id
Icon=$icon
Terminal=false
NoDisplay=true
X-CDE-QubesMenu=$id
DE
done
# the panel greys launcher icons unless the file name starts with cdemotif-
install -D -m 0644 "$HERE/icons/cdemotif-qubes.png" "$CFGDIR/xpm/cdemotif-qubes.png"
rm -f "$CFGDIR/cache/cdemotif-qubes.png"
cat > "$APPS/cdemotif-qubes-button.desktop" <<DE
[Desktop Entry]
Type=Application
Name=Qubes
Comment=Qube Manager (the drawer above has the Qubes menu)
Exec=qubes-qube-manager
Icon=cdemotif-qubes
Terminal=false
NoDisplay=true
DE
QMGR=$(grep -l '^Exec=qubes-qube-manager' /usr/share/applications/*.desktop 2>/dev/null | head -n 1 || true)
if [ -s "$LAYOUT" ]; then
    mkdir -p "$DD"
    # older versions put the Qubes entries into the rightmost (volume) drawer
    for f in "$DD"/*; do
        if [ -f "$f" ] && [ "$f" != "$DD/Qubes" ]; then sed -i '\#/cdemotif-qubes-\(apps\|templates\|service\|system\)\.desktop$#d' "$f"; fi
    done
    if [ ! -f "$DD/Qubes" ]; then
        { for id in apps templates service system; do echo "$APPS/cdemotif-qubes-$id.desktop"; done
          if [ -n "$QMGR" ]; then echo "$QMGR"; fi; } > "$DD/Qubes"
    else
        for id in apps templates service system; do
            grep -qx "$APPS/cdemotif-qubes-$id.desktop" "$DD/Qubes" || echo "$APPS/cdemotif-qubes-$id.desktop" >> "$DD/Qubes"
        done
    fi
    # repair layouts saved by the panel's old save bug: the clock and date after the
    # Qubes button inherited its drawer (and the clock its Qube Manager action)
    awk -v qb="$APPS/cdemotif-qubes-button.desktop" '
        ($1=="clock" || $1=="date") && $3=="Qubes" { $3="NODRAWER" }
        $1=="clock" && $2==qb { $2="NOAPP" }
        { print }' "$LAYOUT" > "$LAYOUT.tmp" && mv "$LAYOUT.tmp" "$LAYOUT"
    if ! awk '$1=="launcher" && $3=="Qubes" {f=1} END {exit !f}' "$LAYOUT"; then
        sed -i "1i launcher $APPS/cdemotif-qubes-button.desktop Qubes" "$LAYOUT"
    fi
    echo "==> Qubes button + drawer: leftmost panel slot"
else
    echo "WARNING: no panel layout at $LAYOUT; Qubes button not added" >&2
fi
echo "==> Panel config: $CFG"

# ---------------------------------------------------------------- 4f. Qubes Top + CPU meter
# qubes-top (restyled for this desktop, see qubes-top/CDE-CHANGES.txt) opens from
# the CPU meter, which shows the busiest qube (xentop) just before the mixer.
QT_DIR="$STATE/qubes-top"
if [ -d "$HERE/qubes-top" ]; then
    rm -rf "${QT_DIR:?}"
    mkdir -p "$STATE"
    cp -a "$HERE/qubes-top" "$QT_DIR"
    chmod 0755 "$QT_DIR/cde-qubes-top"
    sed "s|@LAUNCHER@|$QT_DIR/cde-qubes-top|" "$QT_DIR/cdemotif-qubes-top.desktop.in" \
        > "$APPS/cdemotif-qubes-top.desktop"
    if [ -f "$DD/Qubes" ] && ! grep -qx "$APPS/cdemotif-qubes-top.desktop" "$DD/Qubes"; then
        echo "$APPS/cdemotif-qubes-top.desktop" >> "$DD/Qubes"
    fi
    set_opt perfmeterCommand "$QT_DIR/cde-qubes-top"
    echo "==> Qubes Top: $QT_DIR (CPU meter click, Qubes drawer)"
fi
grep -q '^perfmeterStyle:' "$CFG" 2>/dev/null || set_opt perfmeterStyle graph
# added once: after "Remove from Panel" a reinstall must not bring it back
if [ -s "$LAYOUT" ] && { [ "$FORCE" = 1 ] || [ ! -e "$STATE/perfmeter-added" ]; } && ! awk '$1=="perfmeter" {f=1} END {exit !f}' "$LAYOUT"; then
    n=$(awk '$1=="launcher" && $2 ~ /pavucontrol/ {print NR; exit}' "$LAYOUT")
    [ -n "$n" ] || n=$(awk '$1=="launcher" {l=NR} END {print l}' "$LAYOUT")
    if [ -n "$n" ]; then sed -i "${n}i perfmeter NOAPP NODRAWER" "$LAYOUT"
    else echo "perfmeter NOAPP NODRAWER" >> "$LAYOUT"; fi
    echo "==> CPU meter: panel slot before the mixer"
fi
if [ -s "$LAYOUT" ] && awk '$1=="perfmeter" {f=1} END {exit !f}' "$LAYOUT"; then
    mkdir -p "$STATE"; : > "$STATE/perfmeter-added"
fi

# Qubes wallpaper, once: the old default backdrop mix becomes Gradient everywhere (a
# mix the user picked is kept); the panel draws the Qubes logo over each backdrop
if [ "$WALL" = 1 ] && [ ! -e "$STATE/wallpaper-gradient" ]; then
    python3 - "$CFG" <<'PY' || echo "   (wallpaper defaults left as they were)"
import sys, yaml
p = sys.argv[1]
d = yaml.safe_load(open(p)) or {}
old = [["Gradient", "Gradient", "Gradient", "WaterDrops", "Paver", "Gradient", "Paver",
        "Gradient", "Gradient", "Paver", "Waterdrops"],
       ["Gradient", "Paver", "Gradient", "WaterDrops", "Gradient", "Gradient", "Gradient", "Gradient"]]
if d.get("workspacebackdrops") in old:
    d["workspacebackdrops"] = ["Gradient"] * 11
    with open(p, "w") as f:
        yaml.dump(d, f)
    print("==> Wallpapers: Gradient with the Qubes logo on every workspace")
PY
    mkdir -p "$STATE"; : > "$STATE/wallpaper-gradient"
fi

# dom0's own window frames in the palette's hue (stock decorations kept): the panel
# generates <theme>-cde from the original theme at every palette change
if [ "$WIN" = 0 ]; then
    base=$(xfconf-query -c xfwm4 -p /general/theme 2>/dev/null || true)
    base=${base%-cde1}; base=${base%-cde}
    set_opt xfwmBase "${base:-Mofit}"
    set_opt paletteFrames "$([ "$FRAMES" = 1 ] && echo true || echo false)"
    echo "==> dom0 window frames: $([ "$FRAMES" = 1 ] && echo "palette hue (from ${base:-Mofit})" || echo stock)"
fi

# ---------------------------------------------------------------- 4b. cde-decor GTK module
# Lets the theme draw the terminal frame only when the window has borders.
if [ "$GTK" = 1 ]; then
    MOD="$HOME/.local/lib/cde-qubes/libcde-decor.so"
    install -D -m 0644 "$HERE/cde-decor/libcde-decor.so" "$MOD"
    cur=$(xfconf-query -c xsettings -p /Gtk/Modules 2>/dev/null || true)
    case ":$cur:" in
        *":$MOD:"*) ;;
        *) xfconf-query -c xsettings -p /Gtk/Modules -n -t string -s "${cur:+$cur:}$MOD" ;;
    esac
    echo "==> GTK module: $MOD"
fi

# ---------------------------------------------------------------- 4e. tray icons
# cde (default): the CDE panel is the system tray (icon matrix left of the
#   workspace switcher). The tray plugins come off the Xfce panel so it never
#   grabs the icons; with a single Xfce panel it is auto-hidden and quit at login.
# box: the top Xfce panel shrinks to a tray box in the top-right corner.
# The original Xfce panel config is saved once; uninstall-dom0.sh puts it back.
PANELXML="$HOME/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
rm -f "$STATE/quit-xfce-panel"
TRAY_RELOGIN=0
if [ "$TRAY" != none ]; then
    if [ ! -e "$BACKUP/xfce4-panel.xml" ] && [ ! -e "$BACKUP/xfce4-panel.xml.absent" ]; then
        if [ -f "$PANELXML" ]; then cp -a "$PANELXML" "$BACKUP/xfce4-panel.xml"
        else touch "$BACKUP/xfce4-panel.xml.absent"; fi
        xfconf-query -c xfce4-panel -lv > "$BACKUP/xfce4-panel.lv" 2>/dev/null || true
    fi
    cp -f "$HERE/traybox.py" "$STATE/traybox.py"
fi
if [ "$TRAY" = box ]; then
    fsize=$(awk -F': *' '$1=="fontSize"{print $2}' "$CFG"); fsize=${fsize:-13}
    ffont=$(awk -F': *' '$1=="font"{print $2}' "$CFG"); ffont=${ffont:-Charis SIL}
    python3 "$STATE/traybox.py" apply "$ffont $(( (fsize * 3 + 2) / 4 ))" && timeout 10 xfce4-panel -r 2>/dev/null || true
elif [ "$TRAY" = cde ]; then
    res=$(python3 "$STATE/traybox.py" notray || true)
    case "$res" in *power*)
        # the battery icon comes from the power manager's own tray icon now
        if [ ! -e "$BACKUP/pm-show-tray-icon" ]; then
            xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/show-tray-icon > "$BACKUP/pm-show-tray-icon" 2>/dev/null \
                || echo ABSENT > "$BACKUP/pm-show-tray-icon"
        fi
        xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/show-tray-icon -n -t bool -s true || true ;;
    esac
    case "$res" in
    quit*)
        cat > "$STATE/quit-xfce-panel" <<'QX'
#!/bin/sh
# started by the CDE panel's autostart: quit xfce4-panel once it is up
i=0
while [ $i -lt 60 ]; do
    if pgrep -x xfce4-panel >/dev/null; then sleep 1; exec timeout 10 xfce4-panel --quit; fi
    sleep 0.5; i=$((i + 1))
done
QX
        chmod +x "$STATE/quit-xfce-panel"
        if pgrep -x xfce4-panel >/dev/null; then timeout 10 xfce4-panel --quit 2>/dev/null || true; fi
        echo "==> Tray: CDE panel; Xfce panel quit (and at every login)" ;;
    *)
        if pgrep -x xfce4-panel >/dev/null; then timeout 10 xfce4-panel -r 2>/dev/null || true; fi
        echo "==> Tray: CDE panel; your Xfce panels stay, without their tray" ;;
    esac
    TRAY_RELOGIN=1
fi

# ---------------------------------------------------------------- 4c. Qt apps (Qube Manager etc.)
# Qt 6 follows the GTK theme (gtk3 platform theme) with exact CDE colours from a
# JSON palette the panel regenerates, drawn in Qt's bevelled "Windows" style.
# Takes effect at the next login (~/.xprofile is read by the X session).
if [ "$QT" = 1 ]; then
    python3 "$THEMEDIR/scripts/QtPalette.py" "$THEMEDIR/gtk-3.20/cdecolors.css" "$HOME/.config/cde-qubes/qt-palette.json"
    touch "$HOME/.xprofile"
    sed -i '/^# CDE-QT-BEGIN/,/^# CDE-QT-END/d' "$HOME/.xprofile"
    cat >> "$HOME/.xprofile" <<'XP'
# CDE-QT-BEGIN (added by cde-qubes install-dom0.sh; removed by uninstall)
export QT_QPA_PLATFORMTHEME=gtk3
export QT_STYLE_OVERRIDE=Windows
export QT_GUI_GTK_JSON="$HOME/.config/cde-qubes/qt-palette.json"
# CDE-QT-END
XP
    echo "==> Qt theming: ~/.xprofile (log out and in to apply)"
fi

# ---------------------------------------------------------------- 5. autostart
cp -f "$HERE/uninstall-dom0.sh" "$STATE/uninstall-dom0.sh"; chmod +x "$STATE/uninstall-dom0.sh"
AS="$HOME/.config/autostart/cdepanel-qubes.desktop"
if [ "$AUTOSTART" = 1 ]; then
    mkdir -p "$(dirname "$AS")"
    cat > "$AS" <<EOF
[Desktop Entry]
Type=Application
Name=CDE Panel
Comment=CDE/Motif front panel
Exec=sh -c '[ -x "$STATE/quit-xfce-panel" ] && "$STATE/quit-xfce-panel" & exec "$THEMEDIR/startpanel" >"$STATE/cdepanel.log" 2>&1'
Icon=cdepanel
Terminal=false
StartupNotify=false
OnlyShowIn=XFCE;
X-XFCE-Autostart-Phase=Panel
X-GNOME-Autostart-Delay=5
EOF
    echo "==> Autostart: $AS"
else
    rm -f "$AS"
fi

# ---------------------------------------------------------------- 4g. Qubes widget tray icons
# CDE versions of the Qubes widgets' tray icons, installed under the widgets' own icon
# names (qui-domains-scalable, qubes-devices, qui-disk-space, qui-disk-space-warn,
# qui-updates, qui-red-warn, qui-clipboard) in ~/.local/share/icons/hicolor, which GTK
# searches before /usr/share. Only these dom0 widget names; qubes' own icons are never
# replaced. A file already there that we did not put there is saved for uninstall.
TI_LIST="$STATE/tray-icons.list"
touch "$TI_LIST"
for f in "$HERE"/icons/tray/*/*; do
    sub=$(basename "$(dirname "$f")")
    t="$HOME/.local/share/icons/hicolor/$sub/apps/$(basename "$f")"
    if [ -e "$t" ] && ! grep -qxF "$t" "$TI_LIST"; then
        b="$BACKUP/tray-icons/$sub/$(basename "$f")"
        [ -e "$b" ] || install -D -m 0644 "$t" "$b"
    fi
    install -D -m 0644 "$f" "$t"
    grep -qxF "$t" "$TI_LIST" || echo "$t" >> "$TI_LIST"
done
# the widgets look their icons up when they start: restart the running ones (as a
# Qubes update of the widgets does)
for w in domains devices disk-space updates clipboard; do
    systemctl --user try-restart "qubes-widget@qui-$w.service" 2>/dev/null || true
done
echo "==> Qubes widget tray icons: CDE set (running widgets restarted)"

# ---------------------------------------------------------------- 6. start
echo
if [ "$START" = 1 ]; then
    pkill -f "$THEMEDIR/scripts/cdepanel.py" 2>/dev/null || true
    setsid -f sh -c "exec '$THEMEDIR/startpanel' >'$STATE/cdepanel.log' 2>&1"
    echo "==> Panel started (log: $STATE/cdepanel.log)"
fi
cat <<EOF

Done.
  start manually:  $THEMEDIR/startpanel
  log:             $STATE/cdepanel.log
  uninstall:       $STATE/uninstall-dom0.sh   (restores your pre-CDE settings)

$([ "$TRAY_RELOGIN" = 1 ] && printf '%s\n\n' "Tray icons now live in the CDE panel. Icons that were in the Xfce tray may be gone
until their app restarts: log out and back in once to get them all back.")
Qubes label colours are kept (decorations are written as XPM, which Qubes' xfwm4 tints).
Quick check: open windows from two differently-labelled qubes and compare the borders.
EOF
