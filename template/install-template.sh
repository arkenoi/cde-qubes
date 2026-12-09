#!/bin/bash
# Run in dom0. Installs the CDE look (GTK theme, NsCDE icons, Charis SIL font,
# Qt colours, Firefox/Chromium files; CDE icons for Whonix's own tools) into one
# or more templates and makes it the default for every qube based on them.
# Works on Fedora, Debian and Whonix (Workstation and Gateway) templates.
#
#   ./install-template.sh fedora-42-xfce debian-13-xfce whonix-workstation-18 whonix-gateway-18
#   ./install-template.sh --uninstall fedora-42-xfce
#
# Data flows dom0 -> template; the only things read back are status text (with
# terminal escape sequences filtered, also when piped to a file or pager) and,
# as after any template update, its menu entries and their icons (qvm-sync-appmenus).
# Qubes based on a template see the change after they are restarted.
set -euo pipefail
HERE=$(cd "$(dirname "$0")" && pwd)
ACTION=install
case "${1:-}" in
    --uninstall) ACTION=uninstall; shift ;;
    -h|--help|"") sed -n '2,13p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
esac
[ "$(id -u)" != 0 ] || { echo "run as your normal dom0 user" >&2; exit 1; }
[ $# -gt 0 ] || { echo "name at least one template" >&2; exit 1; }

REMOTE='set -eu; D=$(mktemp -d /var/tmp/cde-payload.XXXXXX); trap "rm -rf \"$D\"" EXIT; tar -xzf - -C "$D"; sh "$D/setup.sh" '"$ACTION"

rc=0
for T in "$@"; do
    klass=$(qvm-prefs "$T" klass 2>/dev/null) || { echo "$T: no such qube" >&2; rc=1; continue; }
    if [ "$klass" != TemplateVM ] && [ "$klass" != StandaloneVM ]; then
        echo "$T is a $klass, not a template - changes would be lost on restart; skipped" >&2
        rc=1; continue
    fi
    was_running=0; qvm-check --quiet --running "$T" 2>/dev/null && was_running=1
    echo "== $T ($ACTION)"
    if tar -C "$HERE/payload" --owner=0 --group=0 -czf - . \
         | qvm-run --pass-io --no-gui --filter-escape-chars -u root "$T" "$REMOTE"; then
        # menu icons come from the template (Whonix's own tools now have CDE ones):
        # re-read them while it runs; this also refreshes the qubes based on it
        if qvm-sync-appmenus "$T" >/dev/null 2>&1; then
            echo "  menu icons refreshed (qvm-sync-appmenus)"
        else
            echo "  note: menu icons not refreshed; run  qvm-sync-appmenus $T" >&2
        fi
        if [ $was_running = 0 ]; then
            qvm-shutdown --wait "$T" && echo "  $T shut down"
        else
            echo "  $T was already running; shut it down before restarting its qubes"
        fi
    else
        echo "  FAILED in $T" >&2; rc=1
    fi
done
[ $rc = 0 ] && [ $ACTION = install ] && cat <<'EOF'

Restart qubes based on these templates. The CDE look is now their default.
If a qube still shows its old theme (it had its own setting), run in it:
    cde-theme-apply
Browsers, per qube:  cde-theme-apply --firefox   |   cde-theme-apply --chromium
EOF
exit $rc
