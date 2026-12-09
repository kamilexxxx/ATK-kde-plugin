"""Tests for the ATK Meter HID protocol layer."""

from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# The test suite must also run on machines and CI images without libhidapi.
# Install a tiny fake before importing models.
_fake_hid = types.ModuleType("hid")


class _FakeDevice:
    def open_path(self, path):
        self.path = path

    def write(self, report):
        return len(report)

    def read(self, size, timeout_ms=0):
        return []

    def close(self):
        pass


_fake_hid.device = _FakeDevice
_fake_hid.enumerate = lambda: []
sys.modules["hid"] = _fake_hid

import models  # noqa: E402


class NormalizeBatteryTests(unittest.TestCase):
    def test_valid_values(self):
        self.assertEqual(models._normalize_battery(0), 0)
        self.assertEqual(models._normalize_battery(95), 95)
        self.assertEqual(models._normalize_battery("50"), 50)

    def test_invalid_values(self):
        for value in (None, -1, 101, "battery", object()):
            with self.subTest(value=value):
                self.assertIsNone(models._normalize_battery(value))


class StatusTests(unittest.TestCase):
    def setUp(self):
        self.original_1 = models.get_battery_1
        self.original_2 = models.get_battery_2
        self.original_3 = models.get_battery_3

    def tearDown(self):
        models.get_battery_1 = self.original_1
        models.get_battery_2 = self.original_2
        models.get_battery_3 = self.original_3

    def test_protocol_3_charging(self):
        models.get_battery_3 = lambda mouse: (87, True)
        status = models.get_status(models.atk_nk_nano)
        self.assertEqual(status.battery, 87)
        self.assertTrue(status.charging)
        self.assertFalse(status.full)

    def test_protocol_3_full(self):
        models.get_battery_3 = lambda mouse: (100, False)
        status = models.get_status(models.atk_nk_nano)
        self.assertEqual(status.battery, 100)
        self.assertTrue(status.full)

    def test_protocol_1_wired_is_charging(self):
        models.get_battery_1 = lambda mouse: (42, True)
        status = models.get_status(models.atk_f1_ultimate)
        self.assertEqual(status.battery, 42)
        self.assertTrue(status.wired)
        self.assertTrue(status.charging)

    def test_invalid_battery_is_normalized(self):
        models.get_battery_3 = lambda mouse: (255, False)
        status = models.get_status(models.atk_nk_nano)
        self.assertIsNone(status.battery)
        self.assertFalse(status.full)


class DetectMouseTests(unittest.TestCase):
    def setUp(self):
        self.original_enumerate = models.hid.enumerate

    def tearDown(self):
        models.hid.enumerate = self.original_enumerate

    def test_exact_collection(self):
        models.hid.enumerate = lambda: [
            {
                "vendor_id": 0x373B,
                "product_id": 0x1216,
                "usage_page": 0xFF05,
                "usage": 0x0001,
                "path": b"/dev/hidraw7",
            }
        ]
        mouse = models.detect_mouse()
        self.assertIsNotNone(mouse)
        self.assertIn("NK", mouse.model)
        self.assertEqual(mouse.device_path, b"/dev/hidraw7")
        self.assertFalse(mouse.wired)

    def test_fallback_for_changed_usage(self):
        models.hid.enumerate = lambda: [
            {
                "vendor_id": 0x373B,
                "product_id": 0x1216,
                "usage_page": 0xFF00,
                "usage": 0x0002,
                "path": b"/dev/hidraw8",
            }
        ]
        mouse = models.detect_mouse()
        self.assertIsNotNone(mouse)
        self.assertEqual(mouse.device_path, b"/dev/hidraw8")

    def test_ambiguous_fallback_is_rejected(self):
        models.hid.enumerate = lambda: [
            {
                "vendor_id": 0x373B,
                "product_id": 0x1216,
                "usage_page": 0xFF00,
                "usage": 0x0002,
                "path": b"/dev/hidraw8",
            },
            {
                "vendor_id": 0x373B,
                "product_id": 0x1216,
                "usage_page": 0xFF01,
                "usage": 0x0003,
                "path": b"/dev/hidraw9",
            },
        ]
        self.assertIsNone(models.detect_mouse())

    def test_unknown_vendor(self):
        models.hid.enumerate = lambda: [
            {
                "vendor_id": 0x1234,
                "product_id": 0x5678,
                "usage_page": 0xFF02,
                "usage": 0x0002,
                "path": b"/dev/hidraw10",
            }
        ]
        self.assertIsNone(models.detect_mouse())


if __name__ == "__main__":
    unittest.main()
