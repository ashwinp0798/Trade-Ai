"""D1 regressions: synthetic model data only; no orders or real-market claims."""
import json
import math
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime

ROOT = Path(__file__).resolve().parents[1]
for folder in ("india-common", "india-timemachine"):
    sys.path.insert(0, str(ROOT / "scripts" / folder))
import inlib
import timemachine as tm

AT = datetime(2026, 12, 21, 10, 0, tzinfo=inlib.IST)
EXPIRY = date(2026, 12, 29)
RATE = inlib.DEFAULT_CONFIG["rate"]
T = inlib.years_to(EXPIRY, AT)
LOT = 65


class TimeMachineD1(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.state = Path(self.tmp.name) / "state"
        self.p = dict(spot=24000, strike=24500, kind="CE", expiry=EXPIRY,
                      entry=20, stop=15, target=30, rate=RATE,
                      iv=inlib.implied_vol(20, 24000, 24500, T, RATE, 0, "CE"))

    def cli(self, *extra, strike=24000):
        return subprocess.run(
            [sys.executable, str(ROOT / "scripts/india-timemachine/timemachine.py"),
             "--index", "NIFTY", "--kind", "CE", "--spot", "24000", "--strike", str(strike),
             "--expiry", EXPIRY.isoformat(), "--as-of", AT.isoformat(), "--lot", str(LOT),
             "--entry", "20", "--stop", "15", "--target", "30", "--source", "synthetic",
             "--sims", "100", *map(str, extra)],
            env=dict(os.environ, TRADER_DIR=str(self.state)), capture_output=True, text=True, timeout=30)

    def test_reported_explicit_iv_mismatch_refused(self):
        r = self.cli("--iv", 14)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("entry premium inconsistent", r.stderr)
        self.assertIn("model", r.stderr)
        self.assertFalse((self.state / "simulation.json").exists())

    def test_impossible_inferred_iv_still_refused(self):
        r = self.cli()
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("can't be explained", r.stderr)
        self.assertFalse((self.state / "simulation.json").exists())

    def test_invalid_explicit_iv_refused(self):
        for iv in ("0", "-14", "nan", "inf", "-inf"):
            with self.subTest(iv=iv):
                r = self.cli("--iv=" + iv, strike=24500)
                self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
                self.assertIn("finite and positive", r.stderr)
                self.assertFalse((self.state / "simulation.json").exists())

    def test_valid_explicit_iv_and_inferred_iv_agree(self):
        for extras in (("--iv", self.p["iv"] * 100), ()):
            with self.subTest(extras=extras):
                self.state = Path(self.tmp.name) / ("explicit" if extras else "inferred")
                r = self.cli(*extras, strike=24500)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                report = json.loads((self.state / "simulation.json").read_text())
                self.assertAlmostEqual(report["entry_model_premium"], 20, places=7)
                self.assertEqual(report["iv_source"], "supplied" if extras else "inferred")
                self.assertEqual(report["pnl_basis"], tm.PNL_BASIS)
                self.assertEqual(report["exit_model"], tm.EXIT_MODEL)
                self.assertTrue(report["model_only"])
                self.assertFalse(report["sufficient_history"])
                self.assertIn("gross per lot", r.stdout)
                if extras:
                    supplied = report["metrics"]
                else:
                    self.assertEqual(report["metrics"], supplied)

    def test_consistency_tolerance_and_initial_barrier(self):
        price = inlib.bs_price(24000, 24500, T, RATE, 0, self.p["iv"], "CE")
        for entry in (price + 0.1, price - 0.1):
            self.assertAlmostEqual(tm.validated_iv(entry, 24000, 24500, T, RATE, "CE",
                                                   self.p["iv"] * 100, 15, 30)[1], price)
        for entry, stop, target in ((price + 0.5, 15, 30), (price + 0.1, price + 0.05, 30)):
            with self.assertRaisesRegex(ValueError, "entry premium inconsistent"):
                tm.validated_iv(entry, 24000, 24500, T, RATE, "CE",
                                self.p["iv"] * 100, stop, target)

    def test_target_overshoot_means_650_gross_two_R(self):
        paths = tm.monte_carlo({"10:00": {0: math.log(1.03)}}, [600], AT, self.p, 100, 1)
        self.assertGreater(paths[0][1], 30)
        metrics = tm.summarize(paths, self.p, LOT)
        self.assertEqual(metrics["p_target"], 1)
        self.assertEqual(metrics["mean_pnl_lot"], 650)
        self.assertEqual(metrics["mean_R"], 2)
        self.assertEqual((metrics["p10"], metrics["p50"], metrics["p90"]), (650, 650, 650))

    def test_stop_overshoot_means_minus_325_gross_minus_one_R(self):
        paths = tm.replay({"10:00": {0: math.log(0.97)}}, [600], AT, self.p)
        self.assertLess(paths[0][1], 15)
        metrics = tm.summarize(paths, self.p, LOT)
        self.assertEqual(metrics["p_stop"], 1)
        self.assertEqual(metrics["mean_pnl_lot"], -325)
        self.assertEqual(metrics["mean_R"], -1)

    def test_mixed_outcomes_and_flat_mark(self):
        metrics = tm.summarize([("target", 216, 1), ("stop", 1, 1), ("flat", 22, 2)], self.p, LOT)
        self.assertAlmostEqual(metrics["mean_pnl_lot"], (650 - 325 + 130) / 3)
        self.assertAlmostEqual(metrics["mean_R"], (2 - 1 + 0.4) / 3)
        self.assertEqual(metrics["flat_mean_pnl"], 130)
        self.assertAlmostEqual(metrics["p_target"] + metrics["p_stop"] + metrics["p_flat"], 1)


if __name__ == "__main__":
    unittest.main()
