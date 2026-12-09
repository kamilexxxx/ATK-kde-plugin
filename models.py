from dataclasses import dataclass, replace
import logging
import time
from typing import Optional

try:
    import hid
except ImportError:  # Linux without the cython-hidapi bindings
    try:
        from . import hid_compat as hid
    except ImportError:
        import hid_compat as hid

__all__ = [
    "atk_mice",
    "MouseClass",
    "BatteryStatus",
    "detect_mouse",
    "get_battery",
    "get_battery_1",
    "get_battery_2",
    "get_battery_3",
    "get_status",
]


@dataclass
class MouseClass:
    model: str
    vid: int
    pid_wireless: int
    pid_wired: int
    usage_page: int
    usage: int
    protocol: int
    device_path: Optional[str] = None
    wired: Optional[bool] = None


@dataclass
class BatteryStatus:
    """Normalized battery state used by the Linux helper and the KDE widget."""

    battery: Optional[int]
    wired: bool
    charging: bool
    full: bool


def _read_report(device, size: int, timeout_ms: int = 1000) -> Optional[list[int]]:
    """Read one HID report, tolerating hidapi wrappers without a timeout arg."""

    try:
        return device.read(size, timeout_ms)
    except TypeError:
        return device.read(size)


def _normalize_battery(value) -> Optional[int]:
    """Return a sane 0-100 percentage, or ``None`` for missing/invalid data."""

    if value is None:
        return None
    try:
        battery = int(value)
    except (TypeError, ValueError):
        return None
    if not 0 <= battery <= 100:
        return None
    return battery


def get_battery_1(mouse: MouseClass):
    """Read battery state using the first ATK HID protocol.

    Protocol 1 uses a 17-byte feature/output report with report ID 0x08.
    The request sets byte 1 to 0x04 and byte 16 to 0x49, then reads a
    17-byte response. In the response byte 6 contains the battery level
    and byte 7 contains the connection flag, where a non-zero value means
    the mouse is connected over wire.
    
    Used for ATK F1 Ultimate, ATK A9 Ultimate, VXE MAD R,
    VXE MAD R Major Plus, VXE R1 Pro Max, VXE R1 SE+, and VGN F1 Pro on
    Nordic 52840 MCU.
    
    Returns:
        tuple[Optional[int], bool]: Battery percentage, or ``None`` when the
        mouse did not answer, and the raw wired flag from the device response.
    """
    device = hid.device()
    try:
        device.open_path(mouse.device_path)
        report = [0] * 17
        report[0] = 8  # Report ID
        report[1] = 4
        report[16] = 73
        logging.info(f"Sending report:  {report}")
        device.write(report)
        time.sleep(0.1)

        res = _read_report(device, 17)
        logging.info(f"Received report: {res}")

        if not res or len(res) < 8:
            logging.warning("No valid response from device")
            return None, bool(mouse.wired)

        battery = res[6]
        wired = res[7]
        logging.info(f"Battery: {battery}, Wired: {bool(wired)}")
        return battery, wired
    finally:
        try:
            device.close()
        except Exception as e:
            logging.exception(e)


def get_battery_2(mouse: MouseClass):
    """Read battery state using the second ATK HID protocol.

    Protocol 2 uses a 64-byte report with report ID 0x08 and command
    marker 0x72. The request differs by connection type: wired devices use
    byte 1 = 0x7C and byte 5 = 0x00, while wireless devices use byte 1 =
    0x7D and byte 5 = 0x01. Common request bytes are byte 2 = 0x72, byte 3
    = 0x02, byte 4 = 0x00, byte 6 = 0x07, and byte 7 = 0x01.

    A valid response is expected to contain byte 1 = 0x72 and byte 5 =
    0x07. Wireless responses report the battery level in byte 7. Wired
    protocol 2 responses do not provide a reliable battery level, so the
    function returns None for the battery in wired mode.
    
    Used for ATK Zero on Nordic 54L15 MCU.

    Returns:
        tuple[Optional[int], Optional[bool]]: Battery percentage, or None
        when it is unavailable, and the connection mode stored on the
        mouse object.
    """
    device = hid.device()
    try:
        device.open_path(mouse.device_path)

        report = [0] * 64
        report[0] = 0x08

        if mouse.wired:
            report[1] = 0x7C
            report[5] = 0x00
        else:
            report[1] = 0x7D
            report[5] = 0x01

        report[2] = 0x72
        report[3] = 0x02
        report[4] = 0x00
        report[6] = 0x07
        report[7] = 0x01

        logging.info(f"Sending report:  {report}")
        device.write(report)
        time.sleep(0.1)

        res = _read_report(device, 64)
        logging.info(f"Received report: {res}")

        if not res or len(res) < 8:
            logging.warning("No valid response from device")
            return None, mouse.wired

        if res[1] != 0x72 or res[5] != 0x07:
            logging.warning(f"Unexpected response: {res}")
            return None, mouse.wired

        if mouse.wired:
            logging.info("Protocol 2 wired connection does not report a reliable battery level")
            return None, mouse.wired

        battery = res[7]
        logging.info(f"Battery: {battery}, Wired: {bool(mouse.wired)}")
        return battery, mouse.wired
    finally:
        try:
            device.close()
        except Exception as e:
            logging.exception(e)


def _drain_reports(device) -> None:
    """Discard stale input reports left over from an earlier query."""

    for _ in range(4):
        report = _read_report(device, 64, 50)
        if not report:
            break


def _bitmouse_request(device, command: int) -> Optional[list[int]]:
    """Send one ATK BITMOUSE request and return a matching 64-byte reply.

    The NK NANO / NearLink receivers use the same 64-byte BITMOUSE frames as
    protocol 2, but the battery and charging state are read with two different
    commands (0x07 and 0x0F).  See HaloBattery's ``atk_bitmouse`` provider and
    the protocol notes for ``373B:1216``.
    """

    _drain_reports(device)

    report = [0] * 64
    report[0] = 0x08
    report[1] = 0x7D
    report[2] = 0x72
    report[3] = 0x02
    report[4] = 0x00
    report[5] = 0x01
    report[6] = command
    report[7] = 0x01

    logging.info(f"Sending BITMOUSE report for command 0x{command:02X}: {report[:8]}")
    device.write(report)
    time.sleep(0.1)

    res = _read_report(device, 64)
    logging.info(f"Received report: {res}")

    _drain_reports(device)

    if not res or len(res) < 8:
        logging.warning("No valid response from device")
        return None

    if res[1] != 0x72 or res[5] != command:
        logging.warning(f"Unexpected response for command 0x{command:02X}: {res}")
        return None

    return res


def get_battery_3(mouse: MouseClass):
    """Read battery and charging state using the ATK NearLink/NK protocol.

    Used by the ATK/VXE NK NANO dongle (``373B:1216``) and its 8K sibling
    (``373B:11DC``).  The battery query uses command ``0x07`` and the charging
    query uses command ``0x0F``.  The second return value is *charging*, not
    the wired flag.

    Returns:
        tuple[Optional[int], bool]: Battery percentage (or None when the mouse
        is asleep / does not answer) and whether it is charging.
    """

    device = hid.device()
    try:
        device.open_path(mouse.device_path)

        battery_reply = _bitmouse_request(device, 0x07)
        if battery_reply is None:
            return None, False

        battery = battery_reply[7]

        charging_reply = _bitmouse_request(device, 0x0F)
        charging = bool(charging_reply[7]) if charging_reply else False

        logging.info(f"Battery: {battery}, Charging: {charging}")
        return battery, charging
    finally:
        try:
            device.close()
        except Exception as e:
            logging.exception(e)


def get_battery(mouse: MouseClass):
    if mouse.protocol == 1:
        return get_battery_1(mouse)
    if mouse.protocol == 2:
        return get_battery_2(mouse)
    if mouse.protocol == 3:
        return get_battery_3(mouse)
    raise ValueError(f"Unsupported mouse protocol: {mouse.protocol}")


def get_status(mouse: MouseClass) -> BatteryStatus:
    """Return a normalized battery status for any supported protocol."""

    if mouse.protocol in (1, 2):
        battery, wired = get_battery(mouse)
        battery = _normalize_battery(battery)
        wired = bool(wired)
        charging = wired and battery is not None and battery < 100
        return BatteryStatus(
            battery=battery,
            wired=wired,
            charging=charging,
            full=battery == 100 and not charging,
        )

    if mouse.protocol == 3:
        battery, charging = get_battery_3(mouse)
        battery = _normalize_battery(battery)
        charging = bool(charging)
        return BatteryStatus(
            battery=battery,
            wired=False,
            charging=charging,
            full=battery == 100 and not charging,
        )

    raise ValueError(f"Unsupported mouse protocol: {mouse.protocol}")



atk_f1_ultimate = MouseClass(
    model="ATK F1 Ultimate",
    vid=0x373B,
    pid_wireless=0x1031,
    pid_wired=0x102E,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
vxe_mad_r = MouseClass(
    model="VXE MAD R",
    vid=0x373B,
    pid_wireless=0x104D,
    pid_wired=0x103F,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
vxe_mad_r_major_plus = MouseClass(
    model="VXE MAD R Major Plus",
    vid=0x373B,
    pid_wireless=0x1040,
    pid_wired=0x104C,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
vxe_r1_pro_max = MouseClass(
    model="VXE R1 Pro Max",
    vid=0x3554,
    pid_wireless=0xF58A,
    pid_wired=0xF58C,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
vxe_r1_se_plus = MouseClass(
    model="VXE R1 SE+",
    vid=0x3554,
    pid_wireless=0xF58E,
    pid_wired=0xF58F,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
vgn_f1_pro = MouseClass(
    model="VGN F1 Pro",
    vid=0x3554,
    pid_wireless=0xF503,
    pid_wired=0xF502,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
atk_a9_ultimate = MouseClass(
    model="ATK A9 Ultimate",
    vid=0x373B,
    pid_wireless=0x11D9,
    pid_wired=0x11B6,
    usage_page=0xFF02,
    usage=0x0002,
    protocol=1,
)
atk_zero = MouseClass(
    model="ATK Zero",
    vid=0x373B,
    pid_wireless=0x1155,
    pid_wired=0x1154,
    usage_page=0xFF05,
    usage=0x0001,
    protocol=2,
)
atk_nk_nano = MouseClass(
    model="ATK/VXE/MADLIONS NK (NANO dongle)",
    vid=0x373B,
    pid_wireless=0x1216,
    pid_wired=0x1216,
    usage_page=0xFF05,
    usage=0x0001,
    protocol=3,
)
atk_nk_8k_nano = MouseClass(
    model="ATK/VXE/MADLIONS NK (8K NANO dongle)",
    vid=0x373B,
    pid_wireless=0x11DC,
    pid_wired=0x11DC,
    usage_page=0xFF05,
    usage=0x0001,
    protocol=3,
)

atk_mice = [
    atk_f1_ultimate,
    atk_a9_ultimate,
    atk_zero,
    atk_nk_nano,
    atk_nk_8k_nano,
    vxe_mad_r,
    vxe_mad_r_major_plus,
    vxe_r1_pro_max,
    vxe_r1_se_plus,
    vgn_f1_pro,
]


def _device_matches(device: dict, mouse: MouseClass, check_usage: bool = True) -> bool:
    """Return whether a HID enumeration entry belongs to ``mouse``."""

    if device.get("vendor_id") != mouse.vid:
        return False
    if device.get("product_id") not in (mouse.pid_wireless, mouse.pid_wired):
        return False
    if not check_usage:
        return True
    return (
        device.get("usage_page") == mouse.usage_page
        and device.get("usage") == mouse.usage
    )


def _mouse_from_device(mouse: MouseClass, device: dict) -> MouseClass:
    wired = (
        device.get("product_id") == mouse.pid_wired
        and mouse.pid_wired != mouse.pid_wireless
    )
    logging.info("Detected model: %s", mouse.model)
    return replace(mouse, device_path=device.get("path"), wired=wired)


def detect_mouse() -> Optional[MouseClass]:
    """Find the first supported mouse and return a copy with its device path.

    The exact vendor collection (usage page + usage) is preferred.  Some
    firmware revisions change those fields, so a single VID/PID match is used
    as a fallback instead of silently failing.
    """

    devices = list(hid.enumerate())

    for mouse in atk_mice:
        for device in devices:
            if _device_matches(device, mouse):
                return _mouse_from_device(mouse, device)

    for mouse in atk_mice:
        candidates = [
            device
            for device in devices
            if _device_matches(device, mouse, check_usage=False)
        ]
        if len(candidates) == 1:
            logging.warning(
                "Using fallback HID collection for %s (usage page/usage changed)",
                mouse.model,
            )
            return _mouse_from_device(mouse, candidates[0])

    return None

