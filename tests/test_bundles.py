"""Exercise a cloud-like mount: only one skill folder, no plugin root or network."""
import csv
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta, datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
MODULES = {"india-scanner": "scan.py", "india-news": "news.py", "india-options": "options.py",
           "india-plan": "plan.py", "india-timemachine": "timemachine.py"}


class IsolatedSkills(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="india trade skills ")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.cwd = self.base / "writable"
        self.cwd.mkdir()
        self.env = dict(os.environ)
        for v in ("CLAUDE_PLUGIN_ROOT", "CLAUDE_SKILL_DIR", "PYTHONPATH"):
            self.env.pop(v, None)
        self.env.update(TRADER_DIR=str(self.cwd / "state"), PYTHONDONTWRITEBYTECODE="1",
                        PYTHONIOENCODING="utf-8")
        # Force any accidental HTTP call to fail, even when a network exists.
        site = self.base / "no network"
        site.mkdir()
        (site / "sitecustomize.py").write_text(
            "import socket\ndef blocked(*args, **kwargs):\n    raise OSError('test network disabled')\nsocket.getaddrinfo = blocked\n",
            encoding="utf-8")
        self.env["PYTHONPATH"] = str(site)
        self.expiry = (date.today() + timedelta(days=14)).isoformat()

    def install(self, name):
        dest = self.base / ("mounted " + name)
        if not dest.exists():
            shutil.copytree(ROOT / "skills" / name, dest)
        return dest

    def invoke(self, name, *args, expected=0, diagnostic=False):
        root = self.install(name)
        path = root / "scripts" / ("india-common/diagnose.py" if diagnostic else name + "/" + MODULES[name])
        r = subprocess.run([sys.executable, str(path), *args], cwd=self.cwd, env=self.env,
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, expected, r.stdout + r.stderr)
        return r.stdout + r.stderr

    def test_bundle_bytes_match_canonical(self):
        for name in MODULES:
            for folder in (name, "india-common"):
                for f in (ROOT / "scripts" / folder).rglob("*"):
                    if f.is_file() and "__pycache__" not in f.parts:
                        clone = ROOT / "skills" / name / "scripts" / f.relative_to(ROOT / "scripts")
                        self.assertEqual(f.read_bytes(), clone.read_bytes(), str(clone))

    def test_all_help_and_diagnostics(self):
        for name in MODULES:
            with self.subTest(skill=name):
                self.assertIn("usage:", self.invoke(name, "--help"))
                result = self.invoke(name, diagnostic=True)
                self.assertIn("PASS shared engine calculation", result)
                self.assertIn("1.2.0", result)
                self.assertIn("NOT TESTED live network", result)

    def test_scanner_universe(self):
        self.assertIn("snapshot", self.invoke("india-scanner", "universe", "nifty50"))

    def test_scanner_network_failure(self):
        r = self.invoke("india-scanner", "daily", "--symbols", "NIFTY", "--sleep", "0", expected=1)
        self.assertIn("DATA UNAVAILABLE", r)
        self.assertFalse((self.cwd / "state/watchlist.json").exists())

    def test_news_network_failure(self):
        r = self.invoke("india-news", "--dry-run", expected=1)
        self.assertIn("DATA UNAVAILABLE", r)

    def test_news_saved_rss(self):
        p = self.cwd / "news.xml"
        p.write_text("<rss><channel><item><title>RBI policy test</title><link>https://example.invalid/test</link>"
                     "<source>Test fixture</source></item></channel></rss>", encoding="utf-8")
        r = self.invoke("india-news", "--rss-file", str(p), "--all", "--dry-run")
        self.assertIn("SNAPSHOT/OFFLINE", r)
        self.assertIn("RBI policy test", r)

    def test_options_offline(self):
        r = self.invoke("india-options", "chain", "NIFTY", "--source", "model", "--spot", "25000",
                        "--iv", "15", "--expiry", self.expiry)
        self.assertIn("THEORETICAL", r)
        self.assertIn("ATM", self.invoke("india-options", "ladder", "--greeks"))

    def test_offline_requires_spot(self):
        self.assertIn("explicit --spot", self.invoke("india-options", "chain", "NIFTY",
                      "--source", "model", expected=1))

    def test_planner_status(self):
        self.assertTrue(self.invoke("india-plan", "status").strip())

    def test_simulation_offline(self):
        r = self.invoke("india-timemachine", "--index", "NIFTY", "--kind", "CE", "--strike", "25000",
                        "--expiry", self.expiry, "--spot", "25000", "--entry", "200", "--stop", "150",
                        "--target", "300", "--iv", "15", "--start", "10:00", "--source", "synthetic",
                        "--sims", "100", "--scenarios")
        self.assertIn("SIMULATED/OFFLINE", r)
        self.assertIn("100 simulated sessions", r)

    def csv_fixture(self, daily=False):
        p = self.cwd / "bars.csv"
        with p.open("w", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            w.writerow(["symbol", "timestamp", "open", "high", "low", "close", "volume"])
            if daily:
                for i in range(30):
                    c = 100 + i
                    w.writerow(["NIFTY", (date(2026, 1, 1) + timedelta(days=i)).isoformat(),
                                c, c+0.5, c-0.5, c, 1000])
            else:
                for i in range(3):
                    for j in range(75):
                        t = datetime(2026, 1, 5+i, 9, 15, tzinfo=timezone(timedelta(hours=5, minutes=30))) + timedelta(minutes=5*j)
                        w.writerow(["NIFTY", t.isoformat(), 25000+j, 25002+j, 24999+j, 25001+j, 1000])
        return p

    def test_scanner_csv(self):
        r = self.invoke("india-scanner", "daily", "--symbols", "NIFTY", "--bars-csv",
                        str(self.csv_fixture(daily=True)), "--all")
        self.assertIn("SNAPSHOT/HISTORICAL", r)
        self.assertIn("2026-01-30", r)
        saved = json.loads((self.cwd / "state/watchlist.json").read_text())
        self.assertEqual(saved["source"], "csv")

    def test_time_machine_csv(self):
        r = self.invoke("india-timemachine", "--index", "NIFTY", "--kind", "CE", "--strike", "25000",
                        "--expiry", self.expiry, "--spot", "25000", "--entry", "200", "--stop", "150",
                        "--target", "300", "--iv", "15", "--start", "10:00", "--source", "csv",
                        "--bars-csv", str(self.csv_fixture()), "--sims", "100")
        self.assertIn("SNAPSHOT/HISTORICAL", r)
        self.assertIn("3 sessions", r)


if __name__ == "__main__":
    unittest.main()
