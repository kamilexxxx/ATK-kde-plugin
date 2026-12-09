# ATK Meter

Battery level of **ATK / VXE / VGN / MADLIONS** wireless mice, shown in the
Windows system tray and in the **KDE Plasma 6** panel.

![Windows tray](images/screenshot.png)

## Features

- Compact panel widget with a battery icon and percentage.
- Popup with battery state, charging state and time since the last full charge.
- Configurable poll interval and appearance.
- Native KDE Plasma 6 configuration page.
- Shared protocol layer for the Windows tray and the Plasma widget.
- Works without the Python `hid` package on Linux by using `libhidapi` through
  a small `ctypes` wrapper.
- No network access, no telemetry and no background daemon. The helper runs
  only when the widget refreshes.

## Supported devices

The same device table is used by the Windows tray and the Plasma widget.

| Model | USB ID (wireless / wired) | Protocol |
| --- | --- | --- |
| ATK F1 Ultimate | `373B:1031` / `373B:102E` | 1 |
| ATK A9 Ultimate | `373B:11D9` / `373B:11B6` | 1 |
| ATK Zero | `373B:1155` / `373B:1154` | 2 |
| ATK / VXE / MADLIONS NK NANO | `373B:1216` | 3 |
| ATK / VXE / MADLIONS NK 8K NANO | `373B:11DC` | 3 |
| VXE MAD R | `373B:104D` / `373B:103F` | 1 |
| VXE MAD R Major Plus | `373B:1040` / `373B:104C` | 1 |
| VXE R1 Pro Max | `3554:F58A` / `3554:F58C` | 1 |
| VXE R1 SE+ | `3554:F58E` / `3554:F58F` | 1 |
| VGN F1 Pro | `3554:F503` / `3554:F502` | 1 |

The NK NANO dongle identifies itself as a **MADLIONS NK mouse NANO dongle**
(`373B:1216`) and uses protocol 3. Other mice that use the same ATK BITMOUSE
protocols may work, but they are not tested.

## KDE Plasma 6

![ATK Meter popup in KDE Plasma](images/plasma-popup.png)

### Requirements

- KDE Plasma 6 (tested with Plasma 6.8 on Wayland).
- Python 3.10 or newer.
- `libhidapi` and `kpackagetool6`.

Install the distribution packages:

| Distribution | Command |
| --- | --- |
| Arch / CachyOS | `sudo pacman -S hidapi` |
| Debian / Ubuntu | `sudo apt install libhidapi-hidraw0` |
| Fedora | `sudo dnf install hidapi` |

`kpackagetool6` is usually part of the Plasma development/package tools
package.

### Install

```bash
git clone <your-repository-url> atk-meter
cd atk-meter
./install_plasma.sh --udev
```

`--udev` installs `packaging/99-atk-meter.rules` with `sudo` and reloads udev.
It is needed once so the desktop user can read `/dev/hidraw*`. If you prefer to
do it manually:

```bash
sudo install -Dm644 packaging/99-atk-meter.rules /etc/udev/rules.d/99-atk-meter.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
```

Then add the widget:

1. Right-click the panel and choose **Enter Edit Mode** → **Add Widgets**.
2. Search for **ATK Meter**.
3. Drag it onto the panel.

After an upgrade, restart plasmashell if the panel still shows the old code:

```bash
systemctl --user restart plasma-plasmashell.service
```

or reinstall with `./install_plasma.sh --restart`.

### Configuration

Right-click the widget → **Configure** → **General**.

| Option | Default | Description |
| --- | --- | --- |
| Poll interval | 60 s | Normal refresh interval (30–3600 s). Charging uses the same interval. |
| Fast poll interval | 10 s | Used only while the USB receiver is disconnected (5–60 s). |
| Show battery icon | on | Draw the compact battery icon. |
| Show percentage | on | Show the numeric percentage next to the icon. |
| Color by charge level | on | Green when charging/full, red at ≤10%, neutral at ≤20%. |
| Show time since last full charge | on | Shown in the tooltip and popup. |

The popup also has **Refresh** and **Reset timer** buttons. The reset timer
state is stored in:

```text
${XDG_STATE_HOME:-~/.local/state}/atk-meter/state.json
```

### Manual backend test

```bash
python3 atk_meter_helper.py
python3 atk_meter_helper.py --list      # all HID devices, useful for diagnostics
python3 atk_meter_helper.py --debug     # verbose logging on stderr
python3 atk_meter_helper.py --version
```

The helper prints one JSON object. `connected: false` with no error only means
that no supported mouse is currently plugged in. A permission problem is
reported in the `error` field.

## Windows tray

The original Windows tray application is still included.

```powershell
pip install -r requirements.txt
python atk_tray.py
```

Rename `atk_tray.py` to `atk_tray.pyw` if you do not want a console window. The
poll rate and colors are configured with the variables at the top of
`atk_tray.py`.

To build a Windows release folder, install [uv](https://docs.astral.sh/uv/) and
run `python make_release.py` from the repository root. The script produces an
`ATK_tray` directory with a standalone executable.

## Battery life and polling

**Does more frequent polling drain the mouse battery faster?** Only
negligibly, but the design still avoids unnecessary wake-ups.

A refresh sends one or two very small HID requests through the receiver. The
mouse's radio and sensor use far more energy during normal use than one status
request per minute. A 60-second interval is conservative and is the default.

Fast polling is used **only when the receiver is disconnected**. In that state
the widget is looking for a USB device and no radio traffic is sent to the
mouse. When the receiver is connected but the mouse is asleep, the widget keeps
the normal 60-second interval so it does not wake the mouse every few seconds.
Charging also uses the normal interval.

You can change the interval in the widget settings. Intervals below 60 seconds
are allowed, but 60 seconds is the recommended value for everyday use.

## Is it universal?

It is universal for the **ATK / VXE / VGN / MADLIONS families listed above**,
not for every wireless mouse. Detection is based on USB vendor/product IDs and
the vendor HID collection. Three ATK protocols are implemented:

- **Protocol 1** — 17-byte feature/output report used by most Nordic-based ATK,
  VXE and VGN mice.
- **Protocol 2** — 64-byte report used by the ATK Zero.
- **Protocol 3** — BITMOUSE/NearLink 64-byte report used by the NK NANO and NK
  8K NANO dongles; battery and charging are separate commands.

If your mouse is supported by another ATK-family tool but not detected here,
open an issue with the output of:

```bash
python3 atk_meter_helper.py --list
python3 atk_meter_helper.py --debug
```

A new model usually only needs a `MouseClass` entry in `models.py` with its
vendor/product IDs, usage page, usage and protocol.

## Troubleshooting

### “No supported mouse detected”

- Connect the USB receiver or cable.
- Move the mouse to wake it up.
- Run `python3 atk_meter_helper.py --list` and check that a supported vendor ID
  appears.
- Check the Plasma widget tooltip for the helper error.

### “Permission denied” or an empty battery reading

The user needs access to the vendor `hidraw` device. Install the udev rule and
reload it:

```bash
sudo install -Dm644 packaging/99-atk-meter.rules /etc/udev/rules.d/99-atk-meter.rules
sudo udevadm control --reload-rules
sudo udevadm trigger --subsystem-match=hidraw
```

If the ACL is still missing, log out and back in.

### Widget does not update after an upgrade

Plasma caches QML. Restart it:

```bash
systemctl --user restart plasma-plasmashell.service
```

### Configuration page is empty or the widget disappeared

Reinstall the package, then re-add the widget:

```bash
./install_plasma.sh
```

`kpackagetool6 --upgrade` has historically failed to add new package files on
some versions; the installer works around that by copying the staged package
after the upgrade.

### Helper takes a few seconds

A sleeping mouse may take a moment to answer. The widget has a 20-second
watchdog and will show an error instead of hanging forever.

## Development

Run the tests:

```bash
python3 -m unittest discover -s tests -v
```

The tests use a fake `hid` module, so they do not need a mouse or `libhidapi`.
CI runs them on Python 3.10, 3.12, 3.13 and 3.14.

Inspect QML with `qmllint` if it is installed:

```bash
qmllint -I /usr/lib/qt6/qml \
  plasmoid/contents/ui/*.qml \
  plasmoid/contents/ui/config/*.qml
```

### Project layout

```text
atk_tray.py                 Windows system-tray application
models.py                   device table and HID protocols (shared)
hid_compat.py               ctypes fallback for libhidapi
atk_meter_helper.py         JSON backend used by the Plasma widget
plasmoid/                   KDE Plasma 6 package
  metadata.json
  contents/config/          KConfigXT schema and config categories
  contents/ui/              QML widget, popup and config page
packaging/99-atk-meter.rules  udev rule for hidraw access
install_plasma.sh           install/upgrade helper
uninstall_plasma.sh         remove helper
tests/                      unit and packaging tests
```

The installer stages `models.py`, `hid_compat.py` and `atk_meter_helper.py`
into `plasmoid/contents/backend` inside the installed package, so the widget is
self-contained.

## License and credits

MIT — see [LICENSE](LICENSE).

The Windows tray application and the original device/protocol work are based on
the [ATK Tray project](https://github.com/Fan4Metal/ATK_tray). Protocol 3
(BITMOUSE/NearLink) was implemented with
reference to the `atk_bitmouse` provider from HaloBattery and the
[Fan4Metal/mouse_tray](https://github.com/Fan4Metal/mouse_tray) project.
# ATK-kde-plugin
# ATK-kde-plugin
# ATK-kde-plugin
# ATK-kde-plugin
