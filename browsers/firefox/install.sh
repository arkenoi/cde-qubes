#!/bin/bash
# Install the CDE look into a Firefox profile. Close Firefox first.
#   ./install.sh                 -> default profile (from profiles.ini)
#   ./install.sh /path/to/profile
#   ./install.sh --uninstall [/path/to/profile]
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
UN=0; [ "${1:-}" = --uninstall ] && { UN=1; shift; }
find_profile() {
  for base in "$HOME/.config/mozilla/firefox" "$HOME/.mozilla/firefox"; do
    ini="$base/profiles.ini"; [ -f "$ini" ] || continue
    p=$(awk -F= '/^\[Install/{f=1} f&&/^Default=/{print $2; exit}' "$ini")
    [ -n "$p" ] || p=$(awk -F= '/^Path=/{path=$2} /^Default=1/{print path; exit}' "$ini")
    [ -n "$p" ] && { [[ "$p" = /* ]] && echo "$p" || echo "$base/$p"; return; }
  done
}
P=${1:-$(find_profile)}
[ -d "$P" ] || { echo "Profile not found: '$P'"; exit 1; }
if [ -L "$P/lock" ]; then   # Firefox leaves this symlink behind after exit; only the PID in it matters
  lpid=$(readlink "$P/lock"); lpid=${lpid##*+}
  if [ -n "$lpid" ] && grep -qi firefox "/proc/$lpid/comm" 2>/dev/null; then
    echo "Firefox (PID $lpid) is using this profile - close it first."; exit 1
  fi
fi
B="$P/cde-backup"
if [ $UN = 1 ]; then
  [ -d "$B" ] || { echo "No backup in $B"; exit 1; }
  rm -rf "$P/chrome"; [ -d "$B/chrome" ] && mv "$B/chrome" "$P/chrome"
  if [ -f "$B/user.js" ]; then mv "$B/user.js" "$P/user.js"; else rm -f "$P/user.js"; fi
  # prefs set by user.js persist in prefs.js; reset ours
  sed -i '/toolkit.legacyUserProfileCustomizations.stylesheets\|browser.tabs.inTitlebar\|widget.non-native-theme.scrollbar.style\|layout.css.scrollbar-width-thin.disabled\|widget.gtk.overlay-scrollbars.enabled\|browser.uidensity/d' "$P/prefs.js"
  rm -rf "$B"; echo "Removed CDE look from $P"; exit 0
fi
if [ ! -d "$B" ]; then
  mkdir -p "$B"; [ -d "$P/chrome" ] && cp -a "$P/chrome" "$B/chrome"; [ -f "$P/user.js" ] && cp -a "$P/user.js" "$B/user.js"
fi
mkdir -p "$P/chrome"; cp -a "$HERE/chrome/." "$P/chrome/"
touch "$P/user.js"; grep -v '^// CDE-BEGIN' "$P/user.js" | sed '/\/\/ CDE-BEGIN/,/\/\/ CDE-END/d' > "$P/user.js.tmp" || true
{ cat "$P/user.js.tmp"; echo '// CDE-BEGIN'; cat "$HERE/user.js"; echo '// CDE-END'; } > "$P/user.js"; rm -f "$P/user.js.tmp"
echo "Installed CDE look into $P (backup: $B). Start Firefox."
