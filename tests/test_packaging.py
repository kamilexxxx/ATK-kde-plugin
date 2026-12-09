"""Packaging checks: catch missing files before publishing the plasmoid."""

from __future__ import annotations

import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PLASMOID = ROOT / "plasmoid"


class PackagingTests(unittest.TestCase):
    def test_metadata(self):
        metadata = json.loads((PLASMOID / "metadata.json").read_text(encoding="utf-8"))
        self.assertEqual(metadata["KPackageStructure"], "Plasma/Applet")
        self.assertEqual(metadata["KPlugin"]["Id"], "io.github.atkmeter")
        self.assertEqual(metadata["KPlugin"]["License"], "MIT")
        self.assertEqual(metadata["X-Plasma-MainScript"], "ui/main.qml")

    def test_required_files_exist(self):
        files = [
            "contents/ui/main.qml",
            "contents/ui/BatteryService.qml",
            "contents/ui/CompactRepresentation.qml",
            "contents/ui/FullRepresentation.qml",
            "contents/ui/BatteryIcon.qml",
            "contents/ui/config/configGeneral.qml",
            "contents/config/config.qml",
            "contents/config/main.xml",
        ]
        for name in files:
            with self.subTest(name=name):
                self.assertTrue((PLASMOID / name).is_file(), name)

    def test_config_page_references_existing_file(self):
        config = (PLASMOID / "contents/config/config.qml").read_text(encoding="utf-8")
        self.assertIn("config/configGeneral.qml", config)
        self.assertTrue((PLASMOID / "contents/ui/config/configGeneral.qml").is_file())

    def test_default_poll_interval(self):
        config = (PLASMOID / "contents/config/main.xml").read_text(encoding="utf-8")
        self.assertIn('<entry name="pollInterval" type="Int">', config)
        self.assertIn("<default>60</default>", config)

    def test_version_is_consistent(self):
        metadata = json.loads((PLASMOID / "metadata.json").read_text(encoding="utf-8"))
        version = metadata["KPlugin"]["Version"]
        pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
        helper = (ROOT / "atk_meter_helper.py").read_text(encoding="utf-8")
        self.assertIn(f'version = "{version}"', pyproject)
        self.assertIn(f'VERSION = "{version}"', helper)

    def test_readme_local_links_exist(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        targets = re.findall(r"!?\[[^\]]*\]\(([^)]+)\)", readme)
        for target in targets:
            if target.startswith(("http://", "https://", "#")):
                continue
            with self.subTest(target=target):
                self.assertTrue((ROOT / target).exists(), target)


if __name__ == "__main__":
    unittest.main()
