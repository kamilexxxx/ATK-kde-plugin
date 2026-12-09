#!/usr/bin/env bash
#
# Remove the ATK Meter Plasma widget.  The saved full-charge timer state is
# left in ~/.local/state/atk-meter/ so a later reinstall keeps it.
#
#   ./uninstall_plasma.sh          remove the widget package
#   ./uninstall_plasma.sh --udev   also remove /etc/udev/rules.d/99-atk-meter.rules
#
set -euo pipefail

PLUGIN_ID="io.github.atkmeter"
WITH_UDEV=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--udev]

Options:
  --udev      remove the system udev rule with sudo
  -h, --help  show this help
EOF
}

for argument in "$@"; do
    case "$argument" in
        --udev) WITH_UDEV=1 ;;
        -h|--help) usage; exit 0 ;;
        *)
            echo "Unknown option: $argument" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if ! command -v kpackagetool6 >/dev/null 2>&1; then
    echo "kpackagetool6 was not found." >&2
    exit 1
fi

if kpackagetool6 --type Plasma/Applet --list 2>/dev/null | grep -qx "$PLUGIN_ID"; then
    kpackagetool6 --type Plasma/Applet --remove "$PLUGIN_ID"
    kbuildsycoca6 --noincremental >/dev/null 2>&1 || true
    echo "Removed $PLUGIN_ID."
else
    echo "$PLUGIN_ID is not installed."
fi

if [[ "$WITH_UDEV" -eq 1 ]]; then
    if ! command -v sudo >/dev/null 2>&1; then
        echo "--udev needs sudo, but sudo was not found." >&2
        exit 1
    fi
    sudo rm -f /etc/udev/rules.d/99-atk-meter.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=hidraw
    echo "Removed the udev rule."
fi

echo "Saved state remains in ${XDG_STATE_HOME:-$HOME/.local/state}/atk-meter/."
echo "Remove an existing widget from the panel with the panel's context menu."
