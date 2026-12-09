"""Tests for the JSON helper used by the Plasma widget."""

from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import types
import unittest
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# models imports hid at module import time.  Keep the tests independent of the
# host's hidapi installation.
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

import atk_meter_helper as helper  # noqa: E402
import models  # noqa: E402


class StateTests(unittest.TestCase):
    def test_parse_iso(self):
        parsed = helper._parse_iso("2026-12-08T19:23:49Z")
        self.assertEqual(parsed, datetime(2026, 12, 8, 19, 23, 49, tzinfo=timezone.utc))

    def test_parse_naive_iso_is_utc(self):
        parsed = helper._parse_iso("2026-12-08T19:23:49")
        self.assertEqual(parsed.tzinfo, timezone.utc)

    def test_parse_invalid(self):
        self.assertIsNone(helper._parse_iso(""))
        self.assertIsNone(helper._parse_iso("not a date"))
        self.assertIsNone(helper._parse_iso(None))

    def test_since_seconds(self):
        now = datetime(2026, 12, 8, 20, 0, 0, tzinfo=timezone.utc)
        state = {"full_charge_date": "2026-12-08T19:00:00Z"}
        self.assertEqual(helper._since_seconds(state, now), 3600)

    def test_since_seconds_missing(self):
        now = datetime(2026, 12, 8, 20, 0, 0, tzinfo=timezone.utc)
        self.assertIsNone(helper._since_seconds({}, now))


class PayloadTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.state_dir = Path(self.temp.name) / "state"
        self.original_state_dir = helper.STATE_DIR
        self.original_state_file = helper.STATE_FILE
        self.original_detect = models.detect_mouse
        self.original_status = models.get_status
        helper.STATE_DIR = self.state_dir
        helper.STATE_FILE = self.state_dir / "state.json"

    def tearDown(self):
        helper.STATE_DIR = self.original_state_dir
        helper.STATE_FILE = self.original_state_file
        models.detect_mouse = self.original_detect
        models.get_status = self.original_status
        self.temp.cleanup()

    def test_no_mouse(self):
        models.detect_mouse = lambda: None
        payload = helper.build_payload()
        self.assertTrue(payload["ok"])
        self.assertFalse(payload["connected"])
        self.assertEqual(payload["schema"], 1)
        self.assertIn("receiver", payload["hint"])

    def test_battery_status(self):
        models.detect_mouse = lambda: models.atk_nk_nano
        models.get_status = lambda mouse: models.BatteryStatus(
            battery=73, wired=False, charging=False, full=False
        )
        payload = helper.build_payload()
        self.assertTrue(payload["ok"])
        self.assertTrue(payload["connected"])
        self.assertEqual(payload["battery"], 73)
        self.assertEqual(payload["model"], models.atk_nk_nano.model)
        self.assertFalse(payload["charging"])

    def test_reset_timer_writes_state(self):
        models.detect_mouse = lambda: None
        payload = helper.build_payload(reset_timer=True)
        self.assertTrue(payload["reset"])
        self.assertIsNotNone(payload["full_charge_date"])
        self.assertTrue(helper.STATE_FILE.exists())

    def test_error_payload(self):
        payload = helper._error_payload("boom")
        self.assertFalse(payload["ok"])
        self.assertEqual(payload["error"], "boom")
        self.assertFalse(payload["connected"])

    def test_friendly_import_error(self):
        message = helper._friendly_error(ImportError("missing"))
        self.assertIn("hidapi", message)

    def test_json_safe_bytes(self):
        value = helper._json_safe({b"path": b"/dev/hidraw7", "list": [b"x"]})
        self.assertEqual(value, {"path": "/dev/hidraw7", "list": ["x"]})

    def test_lock_propagates_body_errors_once(self):
        calls = []
        with self.assertRaises(OSError):
            with helper._state_lock():
                calls.append(1)
                raise OSError("simulated read failure")
        self.assertEqual(calls, [1])


class CliTests(unittest.TestCase):
    def test_list_without_hidapi(self):
        original_models = helper.models
        helper.models = None
        try:
            output = io.StringIO()
            with contextlib.redirect_stdout(output):
                code = helper.main(["--list"])
            self.assertEqual(code, 0)
            payload = json.loads(output.getvalue())
            self.assertFalse(payload["ok"])
            self.assertIn("hidapi", payload["error"])
        finally:
            helper.models = original_models


if __name__ == "__main__":
    unittest.main()
