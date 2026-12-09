#!/usr/bin/env bash
#
# Install the ATK Meter widget and its Python backend for KDE Plasma 6.
#
#   ./install_plasma.sh            install / reinstall for the current user
#   ./install_plasma.sh --udev     also install the udev rule (asks for sudo)
#   ./install_plasma.sh --restart  restart plasmashell after installing
#
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PLUGIN_ID="io.github.atkmeter"
PACKAGE_DIR="$ROOT/plasmoid"
BACKEND_FILES=(atk_meter_helper.py models.py hid_compat.py)
WITH_UDEV=0
WITH_RESTART=0

usage() {
    cat <<EOF
Usage: $(basename "$0") [--udev] [--restart]

Installs the ATK Meter Plasma widget for the current user.

Options:
  --udev      install packaging/99-atk-meter.rules with sudo and reload udev
  --restart   restart plasmashell after installing (closes open popups)
  -h, --help  show this help
EOF
}

for argument in "$@"; do
    case "$argument" in
        --udev) WITH_UDEV=1 ;;
        --restart) WITH_RESTART=1 ;;
        -h|--help) usage; exit 0 ;;
        *)
            echo "Unknown option: $argument" >&2
            usage >&2
            exit 1
            ;;
    esac
done

if ! command -v kpackagetool6 >/dev/null 2>&1; then
    echo "kpackagetool6 was not found. Install the KDE Plasma development/package tools first." >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "python3 was not found. Install Python 3.10 or newer." >&2
    exit 1
fi

if ! python3 -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'; then
    echo "ATK Meter needs Python 3.10 or newer. Found: $(python3 --version 2>&1)" >&2
    exit 1
fi

# The helper uses the cython-hidapi bindings when they are installed and a
# small ctypes wrapper around libhidapi otherwise.  Fail early with a useful
# message instead of letting the widget show a backend error.
if ! python3 - <<'PY'
import ctypes
import ctypes.util
import sys

names = []
for name in ("hidapi-hidraw", "hidapi-libusb", "hidapi"):
    found = ctypes.util.find_library(name)
    if found:
        names.append(found)
names += [
    "libhidapi-hidraw.so.0",
    "libhidapi-libusb.so.0",
    "libhidapi-hidraw.so",
    "libhidapi-libusb.so",
]
for name in names:
    try:
        ctypes.CDLL(name)
    except OSError:
        continue
    sys.exit(0)
sys.exit(1)
PY
then
    echo "libhidapi was not found. Install the hidapi package first:" >&2
    echo "  Arch:          sudo pacman -S hidapi" >&2
    echo "  Debian/Ubuntu: sudo apt install libhidapi-hidraw0" >&2
    echo "  Fedora:        sudo dnf install hidapi" >&2
    exit 1
fi

STAGE="$(mktemp -d "${TMPDIR:-/tmp}/atk-meter.XXXXXX")"
trap 'rm -rf "$STAGE"' EXIT

cp -a "$PACKAGE_DIR/." "$STAGE/"
mkdir -p "$STAGE/contents/backend"
for file in "${BACKEND_FILES[@]}"; do
    install -m 644 "$ROOT/$file" "$STAGE/contents/backend/$file"
done
chmod 755 "$STAGE/contents/backend/atk_meter_helper.py"

# Prefer an in-place upgrade: removing and re-adding the package can make
# Plasma re-create the applet instance at the beginning of the panel.  If
# upgrade fails, fall back to a clean install.  After either path, copy the
# staged files once more because some kpackagetool6 versions do not add files
# that were missing from an older package (for example the configuration page).
INSTALLED="$HOME/.local/share/plasma/plasmoids/$PLUGIN_ID"
if kpackagetool6 --type Plasma/Applet --list 2>/dev/null | grep -qx "$PLUGIN_ID"; then
    echo "Upgrading existing $PLUGIN_ID installation..."
    if ! kpackagetool6 --type Plasma/Applet --upgrade "$STAGE"; then
        echo "Upgrade failed; replacing the package..." >&2
        kpackagetool6 --type Plasma/Applet --remove "$PLUGIN_ID" >/dev/null
        kpackagetool6 --type Plasma/Applet --install "$STAGE"
    fi
else
    kpackagetool6 --type Plasma/Applet --install "$STAGE"
fi
if [[ -d "$INSTALLED" ]]; then
    cp -a "$STAGE/." "$INSTALLED/"
fi

kbuildsycoca6 --noincremental >/dev/null 2>&1 || true

if [[ "$WITH_UDEV" -eq 1 ]]; then
    if ! command -v sudo >/dev/null 2>&1; then
        echo "--udev needs sudo, but sudo was not found." >&2
        exit 1
    fi
    sudo install -Dm644 "$ROOT/packaging/99-atk-meter.rules" /etc/udev/rules.d/99-atk-meter.rules
    sudo udevadm control --reload-rules
    sudo udevadm trigger --subsystem-match=hidraw
    echo "Installed udev rule."
fi

if [[ "$WITH_RESTART" -eq 1 ]]; then
    if command -v systemctl >/dev/null 2>&1; then
        systemctl --user restart plasma-plasmashell.service 2>/dev/null || true
        echo "Requested a plasmashell restart."
    else
        echo "systemctl was not found; restart Plasma manually to reload QML." >&2
    fi
fi

HELPER="$INSTALLED/contents/backend/atk_meter_helper.py"
if [[ -f "$HELPER" ]]; then
    echo
    echo "Backend check:"
    if ! python3 "$HELPER"; then
        echo "The backend could not read the mouse. Check /dev/hidraw permissions." >&2
    fi
fi

cat <<EOF

ATK Meter was installed as $PLUGIN_ID.

Add it to the panel:
  1. Right-click the panel or desktop.
  2. Choose "Add Widgets..." / "Enter Edit Mode" -> "Add Widgets".
  3. Search for "ATK Meter" and drag it onto the panel.

If you are upgrading and an already-added widget still shows the old code,
restart plasmashell or rerun this script with --restart.

If the widget shows "No supported mouse detected", connect the USB receiver
or cable and move the mouse.  If the helper reports a permission error, run:

  sudo install -Dm644 "$ROOT/packaging/99-atk-meter.rules" /etc/udev/rules.d/99-atk-meter.rules
  sudo udevadm control --reload-rules
  sudo udevadm trigger --subsystem-match=hidraw

or rerun this script with --udev.

Right-click the widget -> Configure -> General to change the poll interval,
compact appearance and charge-level colors.
EOF
