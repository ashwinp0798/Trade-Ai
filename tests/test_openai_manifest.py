"""Regression coverage for hosted RC4 manifest errors and RC5 identity."""
import copy
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
from build_skills import BUILD, NAMES, manifest
from plugin_metadata import validate_openai_interface


class OpenAIListing(unittest.TestCase):
    def setUp(self):
        self.interface = manifest("india-trader-ai", "openai")["interface"]

    def test_all_six_generated_manifests(self):
        for name in NAMES:
            with self.subTest(plugin=name):
                path = ROOT / "plugins" / "openai" / name / ".codex-plugin" / "plugin.json"
                data = json.loads(path.read_text(encoding="utf-8"))
                self.assertEqual(data, manifest(name, "openai"))
                self.assertEqual(data["name"], name)
                self.assertEqual(data["version"], BUILD)
                self.assertEqual(data["skills"], "./skills/")
                self.assertTrue(data["interface"]["displayName"].endswith("v" + BUILD))
                self.assertEqual(data["interface"]["developerName"], data["author"]["name"])
                self.assertEqual(data["interface"]["category"], "Finance")
                self.assertTrue(data["interface"]["capabilities"])
                validate_openai_interface(data["interface"])

    def test_candidate_version_consistent_across_platforms(self):
        self.assertRegex(BUILD, r"^1\.3\.0-rc[1-9][0-9]*$")
        for name in NAMES:
            with self.subTest(plugin=name):
                path = ROOT / "plugins" / "claude" / name / ".claude-plugin" / "plugin.json"
                self.assertEqual(json.loads(path.read_text(encoding="utf-8"))["version"], BUILD)
        self.assertIn('BUILD = "' + BUILD + '"',
                      (ROOT / "scripts/india-common/diagnose.py").read_text(encoding="utf-8"))

    def test_required_fields_missing_blank_or_wrong_type(self):
        for field in ("displayName", "shortDescription", "longDescription", "developerName", "category"):
            for value in (None, "", " \t\n", 123, []):
                with self.subTest(field=field, value=value):
                    meta = copy.deepcopy(self.interface)
                    if value is None:
                        del meta[field]
                    else:
                        meta[field] = value
                    with self.assertRaisesRegex(ValueError, "interface." + field):
                        validate_openai_interface(meta)

    def test_interface_required(self):
        for value in (None, [], ""):
            with self.subTest(value=value), self.assertRaises(ValueError):
                validate_openai_interface(value)

    def test_length_and_line_limits(self):
        for field, size in (("displayName", 30), ("shortDescription", 30),
                            ("longDescription", 4000), ("developerName", 80)):
            with self.subTest(field=field):
                meta = copy.deepcopy(self.interface)
                meta[field] = "A" * size
                validate_openai_interface(meta)
                meta[field] += "A"
                with self.assertRaisesRegex(ValueError, "exceeds"):
                    validate_openai_interface(meta)
        for field in ("displayName", "shortDescription", "developerName"):
            meta = copy.deepcopy(self.interface)
            meta[field] = "Two\nlines"
            with self.assertRaises(ValueError):
                validate_openai_interface(meta)
        meta = copy.deepcopy(self.interface)
        meta["longDescription"] = "Two\nlines"
        validate_openai_interface(meta)

    def test_category_and_capability_validation(self):
        for field, value in (
            ("category", "Bogus"), ("capabilities", None), ("capabilities", "Text"),
            ("capabilities", [" "] ), ("capabilities", [123]),
            ("capabilities", ["A" * 121]), ("capabilities", ["A"] * 21),
            ("capabilities", ["Two\nlines"]),
        ):
            with self.subTest(field=field, value=value):
                meta = copy.deepcopy(self.interface)
                meta[field] = value
                with self.assertRaises(ValueError):
                    validate_openai_interface(meta)
        meta = copy.deepcopy(self.interface)
        del meta["capabilities"]
        with self.assertRaises(ValueError):
            validate_openai_interface(meta)

    def test_optional_listing_urls(self):
        for value in ("http://example.com", "https://", "https://user:pass@example.com",
                      "https://example.com/with space", ""):
            with self.subTest(value=value):
                meta = copy.deepcopy(self.interface)
                meta["supportURL"] = value
                with self.assertRaises(ValueError):
                    validate_openai_interface(meta)
        meta = copy.deepcopy(self.interface)
        del meta["supportURL"]
        del meta["websiteURL"]
        validate_openai_interface(meta)

    def test_marketplace_build_label_and_plugin_ids(self):
        catalog = json.loads((ROOT / ".agents/plugins/marketplace.json").read_text(encoding="utf-8"))
        self.assertTrue(catalog["interface"]["displayName"].endswith("v" + BUILD))
        self.assertCountEqual([entry["name"] for entry in catalog["plugins"]], NAMES)


if __name__ == "__main__":
    unittest.main()
