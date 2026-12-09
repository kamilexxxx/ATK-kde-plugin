#!/usr/bin/env python3
"""JSON backend for the ATK Meter KDE Plasma widget.

The widget calls this script through Plasma's executable data engine.  It prints
one JSON object to stdout and exits with status 0 even when no mouse is found,
so the QML side can always show a useful state.

Usage:
    atk_meter_helper.py              # read the battery once
    atk_meter_helper.py --reset-timer
    atk_meter_helper.py --list       # dump HID devices (diagnostics)
    atk_meter_helper.py --debug      # verbose logging on stderr
"""

from __future__ import annotations

import argparse
import contextlib
import errno
import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

try:
    import fcntl
except ImportError:  # pragma: no cover - only relevant on non-Linux systems
    fcntl = None  # type: ignore[assignment]

VERSION = "1.1.0"

# The installed widget lives in a versioned package directory.  Do not leave
# __pycache__ files behind when plasmashell runs the helper.
sys.dont_write_bytecode = True

sys.path.insert(0, str(Path(__file__).resolve().parent))

MODELS_IMPORT_ERROR: Optional[BaseException] = None
try:
    import models  # noqa: E402  (path must be set up first)
except Exception as exc:  # pragma: no cover - depends on the host installation
    models = None  # type: ignore[assignment]
    MODELS_IMPORT_ERROR = exc


STATE_DIR = Path(
    os.environ.get("ATK_METER_STATE_DIR")
    or os.environ.get("XDG_STATE_HOME")
    or Path.home() / ".local" / "state"
) / "atk-meter"
STATE_FILE = STATE_DIR / "state.json"


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def _parse_iso(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


def _since_seconds(state: dict, now: datetime) -> Optional[int]:
    date = _parse_iso(state.get("full_charge_date"))
    if date is None:
        return None
    return max(0, int((now - date).total_seconds()))


def _read_state() -> dict:
    try:
        with STATE_FILE.open(encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as exc:
        logging.warning("Could not read state file %s: %s", STATE_FILE, exc)
        return {}
    return data if isinstance(data, dict) else {}


def _write_state(state: dict) -> None:
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        temporary = STATE_FILE.with_name(STATE_FILE.name + ".tmp")
        temporary.write_text(json.dumps(state, indent=2), encoding="utf-8")
        os.replace(temporary, STATE_FILE)
    except OSError as exc:
        logging.warning("Could not write state file %s: %s", STATE_FILE, exc)


@contextlib.contextmanager
def _state_lock() -> Iterator[None]:
    """Serialize state updates and HID reads between widget instances."""

    if fcntl is None:
        yield
        return

    handle = None
    try:
        STATE_DIR.mkdir(parents=True, exist_ok=True)
        handle = (STATE_DIR / "state.lock").open("a+")
        fcntl.flock(handle, fcntl.LOCK_EX)
    except OSError as exc:
        logging.warning("Could not lock state file: %s", exc)
        if handle is not None:
            handle.close()
        yield
        return

    try:
        yield
    finally:
        try:
            fcntl.flock(handle, fcntl.LOCK_UN)
        finally:
            handle.close()


def _json_safe(value: Any) -> Any:
    """Convert bytes from hidapi diagnostics into JSON-friendly strings."""

    if isinstance(value, bytes):
        return value.decode("utf-8", "replace")
    if isinstance(value, dict):
        return {
            key.decode("utf-8", "replace") if isinstance(key, bytes) else str(key): _json_safe(item)
            for key, item in value.items()
        }
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return value


def _print_json(value: Any) -> None:
    try:
        json.dump(_json_safe(value), sys.stdout, ensure_ascii=True)
        sys.stdout.write("\n")
    except BrokenPipeError:
        # The widget closed the pipe because it was removed or reloaded.
        pass


def _friendly_error(exc: BaseException) -> str:
    if isinstance(exc, ImportError):
        return (
            "hidapi is not available. Install libhidapi (Linux) or the "
            "'hidapi' Python package (Windows), then restart the widget."
        )

    message = str(exc).strip() or exc.__class__.__name__
    if getattr(exc, "errno", None) in (errno.EACCES, errno.EPERM) or "permission" in message.lower():
        message += (
            ". Check that your user can access /dev/hidraw*; install "
            "packaging/99-atk-meter.rules and reload udev."
        )
    return message


def _empty_payload(state: dict, now: datetime, reset: bool) -> dict:
    return {
        "schema": 1,
        "ok": True,
        "connected": False,
        "model": None,
        "battery": None,
        "wired": False,
        "charging": False,
        "full": False,
        "protocol": None,
        "full_charge_date": state.get("full_charge_date"),
        "since_full_charge": _since_seconds(state, now),
        "timestamp": _iso_now(),
        "error": None,
        "hint": "Connect the mouse's USB receiver or cable.",
        "reset": reset,
    }


def _error_payload(message: str, reset: bool = False) -> dict:
    now = datetime.now(timezone.utc)
    payload = _empty_payload({}, now, reset)
    payload["ok"] = False
    payload["error"] = message
    payload["hint"] = None
    return payload


def build_payload(reset_timer: bool = False) -> dict:
    with _state_lock():
        return _build_payload(reset_timer)


def _build_payload(reset_timer: bool) -> dict:
    now = datetime.now(timezone.utc)
    state = _read_state()

    if reset_timer:
        state["full_charge_date"] = _iso_now()
        state["was_full"] = False
        _write_state(state)
        logging.info("Full charge timer reset")

    if models is None:
        return _error_payload(
            _friendly_error(MODELS_IMPORT_ERROR or ImportError("hidapi is unavailable")),
            reset_timer,
        )

    mouse = models.detect_mouse()
    payload = _empty_payload(state, now, reset_timer)

    if mouse is None:
        return payload

    payload["connected"] = True
    payload["model"] = mouse.model
    payload["protocol"] = mouse.protocol
    payload["hint"] = None

    try:
        status = models.get_status(mouse)
    except Exception as exc:  # noqa: BLE001 - report every failure to QML
        logging.exception("Battery read failed")
        payload["ok"] = False
        payload["error"] = _friendly_error(exc)
        return payload

    payload.update(
        battery=status.battery,
        wired=status.wired,
        charging=status.charging,
        full=status.full,
    )

    if status.battery is None:
        payload["hint"] = "No response from the mouse. Move it to wake it up."

    if status.battery == 100 and not status.charging:
        if not state.get("was_full"):
            state["full_charge_date"] = _iso_now()
            state["was_full"] = True
            _write_state(state)
    elif state.get("was_full"):
        state["was_full"] = False
        _write_state(state)

    payload["full_charge_date"] = state.get("full_charge_date")
    payload["since_full_charge"] = _since_seconds(state, now)
    return payload


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ATK Meter JSON battery helper")
    parser.add_argument(
        "--version",
        action="version",
        version=f"%(prog)s {VERSION}",
    )
    parser.add_argument(
        "--reset-timer",
        action="store_true",
        help="reset the 'time since last full charge' timer and read the battery",
    )
    parser.add_argument(
        "--list",
        action="store_true",
        help="print all HID devices as JSON and exit (diagnostics)",
    )
    parser.add_argument("--debug", action="store_true", help="verbose logging on stderr")
    args = parser.parse_args(argv)

    logging.basicConfig(
        level=logging.DEBUG if args.debug else logging.WARNING,
        format="%(asctime)s %(levelname)s %(message)s",
        stream=sys.stderr,
    )

    if args.list:
        if models is None:
            _print_json(
                {
                    "ok": False,
                    "error": _friendly_error(
                        MODELS_IMPORT_ERROR or ImportError("hidapi is unavailable")
                    ),
                }
            )
            return 0
        try:
            _print_json(models.hid.enumerate())
        except Exception as exc:  # noqa: BLE001 - diagnostics should not traceback
            _print_json({"ok": False, "error": _friendly_error(exc)})
        return 0

    try:
        payload = build_payload(reset_timer=args.reset_timer)
    except Exception as exc:  # noqa: BLE001 - never let the widget see invalid JSON
        logging.exception("Unexpected helper failure")
        payload = _error_payload(_friendly_error(exc), args.reset_timer)

    _print_json(payload)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
