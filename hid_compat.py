"""Small hidapi binding used when the Python ``hid`` package is not installed.

The KDE widget runs on Linux, where the distribution normally ships the
``libhidapi`` C library but not necessarily the ``cython-hidapi`` Python
bindings.  This module implements the tiny subset of the hidapi API used by
:mod:`models` through ``ctypes``: ``enumerate()`` and the ``device`` class with
``open_path``, ``write``, ``read`` and ``close``.

It is only a fallback.  If the real ``hid`` module is available it is preferred.
"""

from __future__ import annotations

import ctypes
import ctypes.util
import os

__all__ = ["enumerate", "device"]


class _HidDeviceInfo(ctypes.Structure):
    pass


_HidDeviceInfo._fields_ = [
    ("path", ctypes.c_char_p),
    ("vendor_id", ctypes.c_ushort),
    ("product_id", ctypes.c_ushort),
    ("serial_number", ctypes.c_wchar_p),
    ("release_number", ctypes.c_ushort),
    ("manufacturer_string", ctypes.c_wchar_p),
    ("product_string", ctypes.c_wchar_p),
    ("usage_page", ctypes.c_ushort),
    ("usage", ctypes.c_ushort),
    ("interface_number", ctypes.c_int),
    ("next", ctypes.POINTER(_HidDeviceInfo)),
]


def _load_library() -> ctypes.CDLL:
    candidates: list[str] = []
    for name in ("hidapi-hidraw", "hidapi-libusb", "hidapi"):
        found = ctypes.util.find_library(name)
        if found:
            candidates.append(found)
    candidates.extend(
        [
            "libhidapi-hidraw.so.0",
            "libhidapi-hidraw.so",
            "libhidapi-libusb.so.0",
            "libhidapi-libusb.so",
        ]
    )

    errors: list[str] = []
    for name in candidates:
        try:
            return ctypes.CDLL(name)
        except OSError as exc:
            errors.append(f"{name}: {exc}")

    raise ImportError(
        "libhidapi not found. Install the hidapi package for your distribution "
        "(Arch: hidapi, Debian/Ubuntu: libhidapi-hidraw0, Fedora: hidapi)."
    )


_lib = _load_library()

_lib.hid_init.restype = ctypes.c_int
_lib.hid_exit.restype = ctypes.c_int
_lib.hid_enumerate.restype = ctypes.POINTER(_HidDeviceInfo)
_lib.hid_enumerate.argtypes = [ctypes.c_ushort, ctypes.c_ushort]
_lib.hid_free_enumeration.argtypes = [ctypes.POINTER(_HidDeviceInfo)]
_lib.hid_open_path.restype = ctypes.c_void_p
_lib.hid_open_path.argtypes = [ctypes.c_char_p]
_lib.hid_write.restype = ctypes.c_int
_lib.hid_write.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ubyte), ctypes.c_size_t]
_lib.hid_read_timeout.restype = ctypes.c_int
_lib.hid_read_timeout.argtypes = [
    ctypes.c_void_p,
    ctypes.POINTER(ctypes.c_ubyte),
    ctypes.c_size_t,
    ctypes.c_int,
]
_lib.hid_close.restype = None
_lib.hid_close.argtypes = [ctypes.c_void_p]
_lib.hid_error.restype = ctypes.c_wchar_p
_lib.hid_error.argtypes = [ctypes.c_void_p]

if _lib.hid_init() != 0:
    raise ImportError("hidapi could not be initialized")


def enumerate(vendor_id: int = 0, product_id: int = 0) -> list[dict]:
    """Return connected HID devices as dictionaries, like ``hid.enumerate()``."""

    devices: list[dict] = []
    head = _lib.hid_enumerate(vendor_id, product_id)
    if not head:
        return devices

    try:
        node = head
        while node:
            info = node.contents
            path = info.path.decode(errors="replace") if info.path else ""
            devices.append(
                {
                    "path": path,
                    "vendor_id": info.vendor_id,
                    "product_id": info.product_id,
                    "serial_number": info.serial_number or "",
                    "release_number": info.release_number,
                    "manufacturer_string": info.manufacturer_string or "",
                    "product_string": info.product_string or "",
                    "usage_page": info.usage_page,
                    "usage": info.usage,
                    "interface_number": info.interface_number,
                }
            )
            node = info.next
    finally:
        _lib.hid_free_enumeration(head)

    return devices


class device:
    """A thin ctypes wrapper with the same basic API as ``hid.device``."""

    def __init__(self) -> None:
        self._dev: int | None = None

    def __enter__(self) -> "device":
        return self

    def __exit__(self, exc_type, exc_value, traceback) -> None:
        self.close()

    def __del__(self) -> None:
        try:
            self.close()
        except Exception:
            pass

    def open_path(self, path: str) -> None:
        self.close()
        self._dev = _lib.hid_open_path(os.fsencode(path))
        if not self._dev:
            raise OSError(f"Unable to open HID device {path!r}")

    def write(self, data) -> int:
        if not self._dev:
            raise OSError("HID device is not open")
        payload = bytes(bytearray(data))
        buffer = (ctypes.c_ubyte * len(payload)).from_buffer_copy(payload)
        written = _lib.hid_write(self._dev, buffer, len(payload))
        if written < 0:
            raise OSError(self._error())
        return written

    def read(self, size: int, timeout_ms: int = 3000) -> list[int]:
        if not self._dev:
            raise OSError("HID device is not open")
        buffer = (ctypes.c_ubyte * size)()
        read = _lib.hid_read_timeout(self._dev, buffer, size, timeout_ms)
        if read < 0:
            raise OSError(self._error())
        return list(buffer[:read])

    def close(self) -> None:
        if self._dev:
            _lib.hid_close(self._dev)
            self._dev = None

    def _error(self) -> str:
        if self._dev:
            message = _lib.hid_error(self._dev)
            if message:
                return message
        return "HID I/O error"
