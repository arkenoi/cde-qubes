#!/bin/bash
# Remove the CDE panel/theme from Qubes dom0 and restore the settings saved at first install.
#   ./uninstall-dom0.sh [-y] [--keep-packages]
# Packages are never removed automatically (they may be used by other things);
# the command to remove them is printed at the end.
set -uo pipefail

STATE="$HOME/.local/share/cde-qubes"
BACKUP="$STATE/backup"
THEMEDIR="$HOME/.themes/cdetheme"
YES=0
for a in "$@"; do case "$a" in -y|--yes) YES=1 ;; --keep-packages) ;; *) echo "Unknown option $a"; exit 2 ;; esac; done
[ "$(id -u)" -ne 0 ] || { echo "run as your normal user, not root"; exit 1; }
[ -n "${DISPLAY:-}" ] || export DISPLAY=:0

echo "This removes ~/.themes/cdetheme{,1}, ~/.config/CdePanel, ~/.local/share/icons/NsCDE,"
echo "the autostart entry, and restores theme/font/wallpaper settings from:"
if [ -d "$BACKUP" ]; then echo "  $BACKUP (saved $(cat "$BACKUP/timestamp" 2>/dev/null))"
else echo "  (no backup found - settings will NOT be restored)"; fi
if [ "$YES" != 1 ]; then read -rp "Proceed? [y/N] " r; [[ "$r" =~ ^[yY] ]] || exit 1; fi

echo "==> Stopping panel"
pkill -f "$THEMEDIR/scripts/cdepanel.py" 2>/dev/null || true
pkill -f "cdetheme/startpanel" 2>/dev/null || true
rm -f "$HOME/.config/autostart/cdepanel-qubes.desktop"

# ---- restore xfconf properties the panel touches
restore_prop() {  # channel prop  (uses $BACKUP/$ch.lv)
    local ch=$1 p=$2 line old
    line=$(awk -v p="$p" '$1==p {print; exit}' "$BACKUP/$ch.lv")
    if [ -n "$line" ]; then
        old=$(printf '%s' "$line" | sed -E 's/^[^[:space:]]+[[:space:]]*//')
        xfconf-query -c "$ch" -p "$p" -s "$old" 2>/dev/null \
            || echo "   could not restore $ch $p (old value: $old)"
    else
        xfconf-query -c "$ch" -p "$p" -r 2>/dev/null || true
    fi
}
if [ -d "$BACKUP" ]; then
    echo "==> Restoring xsettings / xfwm4 / wallpaper settings"
    for p in /Net/ThemeName /Net/IconThemeName /Gtk/CursorThemeName /Gtk/FontName /Gtk/DialogsUseHeader /Xft/Antialias /Gtk/Modules; do
        restore_prop xsettings "$p"
    done
    for p in /general/theme /general/button_layout /general/title_font /general/placement_mode; do
        restore_prop xfwm4 "$p"
    done
    # the palette-coloured copies of the window theme (the original is selected again above)
    fb=$(awk -F': *' '$1=="xfwmBase" {print $2}' "$HOME/.config/CdePanel/config" 2>/dev/null)
    fb=${fb:-Mofit}
    case "$fb" in */*|.*|"") ;; *) rm -rf "$HOME/.themes/${fb:?}-cde" "$HOME/.themes/${fb:?}-cde1" ;; esac
    # every /backdrop property that exists now or existed before
    { awk '$1 ~ "^/backdrop/" {print $1}' "$BACKUP/xfce4-desktop.lv"
      xfconf-query -c xfce4-desktop -l 2>/dev/null | grep '^/backdrop/'; } | sort -u |
    while read -r p; do restore_prop xfce4-desktop "$p"; done
    command -v xfdesktop >/dev/null && xfdesktop --reload >/dev/null 2>&1 &

    echo "==> Restoring gtk.css"
    for v in gtk-3.0 gtk-4.0; do
        if [ -f "$BACKUP/$v.gtk.css" ]; then cp -a "$BACKUP/$v.gtk.css" "$HOME/.config/$v/gtk.css"
        elif [ -f "$BACKUP/$v.gtk.css.absent" ]; then rm -f "$HOME/.config/$v/gtk.css"; fi
    done

    echo "==> Removing files added to shared dirs"
    [ -f "$BACKUP/created-files" ] && while read -r f; do rm -f "$f"; done < "$BACKUP/created-files"
rm -rf "$HOME/.local/lib/cde-qubes"
rm -rf "$HOME/.local/share/fonts/cde-charis-sil"; fc-cache -f >/dev/null 2>&1 || true
rm -f "$HOME"/.local/share/applications/cdemotif-qubes-*.desktop
# the panel's CDE icons (incl. the Qubes tools / qube class icons): all named cdemotif-*
rm -f "$HOME"/.local/share/icons/hicolor/48x48/apps/cdemotif-*.png
if [ -f "$HOME/.xprofile" ]; then
    sed -i '/^# CDE-QT-BEGIN/,/^# CDE-QT-END/d' "$HOME/.xprofile"
    [ -s "$HOME/.xprofile" ] || rm -f "$HOME/.xprofile"
fi
rm -rf "$HOME/.config/cde-qubes"
fi

echo "==> Removing theme, config and icons"
rm -f  "$HOME/.themes/cdetheme1"; rm -rf "$HOME/.icons/cde"
rm -rf "$THEMEDIR" "$HOME/.config/CdePanel" "$HOME/.local/share/icons/NsCDE"

# ---- top Xfce panel: put back the config saved before the tray box
PANELXML="$HOME/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-panel.xml"
if [ -f "$BACKUP/xfce4-panel.xml" ] || [ -f "$BACKUP/xfce4-panel.xml.absent" ]; then
    echo "==> Restoring the top Xfce panel"
    # (--quit hangs when no panel runs, e.g. after the CDE panel took over the tray)
    if pgrep -x xfce4-panel >/dev/null; then timeout 10 xfce4-panel --quit 2>/dev/null || true; fi
    # it saves its layout while quitting: restore only once it is gone
    for i in $(seq 1 20); do pgrep -x xfce4-panel >/dev/null || break; sleep 0.5; done
    sleep 1
    TB="$STATE/traybox.py"; [ -f "$TB" ] || TB="$(dirname "$0")/traybox.py"
    if [ -f "$BACKUP/xfce4-panel.xml" ]; then python3 "$TB" restore "$BACKUP/xfce4-panel.xml"
    else xfconf-query -c xfce4-panel -p / -r -R 2>/dev/null || true; fi
    setsid -f xfce4-panel >/dev/null 2>&1 || true
fi

# ---- power manager tray icon (turned on when the CDE panel became the tray)
if [ -f "$BACKUP/pm-show-tray-icon" ]; then
    v=$(cat "$BACKUP/pm-show-tray-icon")
    if [ "$v" = ABSENT ]; then xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/show-tray-icon -r 2>/dev/null || true
    else xfconf-query -c xfce4-power-manager -p /xfce4-power-manager/show-tray-icon -n -t bool -s "$v" 2>/dev/null || true; fi
fi
# ---- Qubes widget tray icons: remove exactly the files the installer put there, put
# back any it replaced, restart the running widgets
if [ -f "$STATE/tray-icons.list" ]; then
    while IFS= read -r t; do
        case "$t" in "$HOME"/.local/share/icons/hicolor/*/apps/*) rm -f "$t" ;; esac
    done < "$STATE/tray-icons.list"
    if [ -d "$BACKUP/tray-icons" ]; then
        for b in "$BACKUP"/tray-icons/*/*; do
            [ -f "$b" ] || continue
            install -D -m 0644 "$b" "$HOME/.local/share/icons/hicolor/$(basename "$(dirname "$b")")/apps/$(basename "$b")"
        done
    fi
    rm -f "$STATE/tray-icons.list"
    for w in domains devices disk-space updates clipboard; do
        systemctl --user try-restart "qubes-widget@qui-$w.service" 2>/dev/null || true
    done
fi
rm -f "$STATE/quit-xfce-panel" "$STATE/perfmeter-added" "$STATE/wallpaper-gradient"
rm -rf "$HOME/.cache/cde-qubes/xfwm-gtk"
rm -rf "${STATE:?}/qubes-top" "$HOME/.config/qubes-top"
rm -rf "${STATE:?}/favorites"         # favorite qubes' generated entries (Favorites.py)

if [ -d "$BACKUP" ]; then
    mv "$BACKUP" "$STATE/backup.restored-$(date +%Y%m%d-%H%M%S)"
fi


cat <<EOF

Uninstalled. Your full pre-CDE xfconf XML files are kept in $STATE/backup.restored-*
in case anything needs manual fixing.
If xfce4-panel was hidden, re-enable it with:  xfce4-panel &
Optional, remove packages (only if nothing else needs them):
  sudo dnf remove python3-qt5 python3-pyxdg python3-xlib
EOF
