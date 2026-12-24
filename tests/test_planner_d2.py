"""D2 regression tests using synthetic prices and the dated repository lot table."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "scripts/india-plan/plan.py"
AT = "2026-12-21T10:00:00+05:30"


class PlannerD2(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.count = 0

    def cli(self, *args, index="NIFTY", historical=False, stock_lots=None, config_lots=None):
        self.count += 1
        state = self.base / str(self.count)
        if stock_lots is not None:
            (state / "state").mkdir(parents=True)
            (state / "state/fno_lots.json").write_text(json.dumps(stock_lots), encoding="utf-8")
        if config_lots is not None:
            state.mkdir(parents=True, exist_ok=True)
            (state / "instruments.json").write_text(json.dumps(config_lots), encoding="utf-8")
        cmd = [sys.executable, str(SCRIPT), "size", "--index", index, "--kind", "CE",
               "--expiry", "2026-12-29", "--strike", "24000", "--entry", "20",
               "--stop", "15", "--target", "30"]
        cmd += ["--as-of", AT] if historical else ["--now", "2026-12-21 10:00"]
        r = subprocess.run(cmd + [str(arg) for arg in args],
                           env=dict(os.environ, TRADER_DIR=str(state)), capture_output=True,
                           text=True, timeout=30)
        path = state / "risk_plan.json"
        plan = json.loads(path.read_text(encoding="utf-8")) if path.exists() else None
        return r, plan, state

    def assert_block(self, result, message=None):
        r, p, state = result
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertEqual(p["verdict"], "BLOCK")
        self.assertEqual(p["approved_lots"], 0)
        self.assertEqual(p["approved_qty"], 0)
        self.assertEqual(p["executed_pnl"], 0)
        self.assertEqual(p["risk_config"]["max_loss_per_trade"], 1000)
        self.assertFalse((state / "order.json").exists())
        if message:
            self.assertIn(message, " ".join(p["blocks"]))
        return p

    def assert_pass(self, result, lot, status):
        r, p, state = result
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertEqual(p["verdict"], "PASS")
        self.assertEqual(p["lot"], lot)
        self.assertEqual(p["lot_validation"]["status"], status)
        self.assertEqual(p["approved_qty"], p["approved_lots"] * lot)
        self.assertGreater(p["approved_qty"], 0)
        self.assertLessEqual(p["loss_at_stop"], p["risk_config"]["max_loss_per_trade"])
        self.assertEqual(p["risk_config"]["max_loss_per_trade"], 1000)
        return p

    def test_reported_lot_one_is_blocked(self):
        p = self.assert_block(self.cli("--lot", 1), "lot size mismatch")
        self.assertEqual(p["lot_validation"]["requested_lot"], 1)
        self.assertEqual(p["lot_validation"]["reference_lot"], 65)
        self.assertNotIn("qty", p)

    def test_all_index_defaults_and_valid_explicit_lots(self):
        # Dated repository values, not live exchange verification.
        for index, lot in (("NIFTY", 65), ("BANKNIFTY", 30), ("SENSEX", 20),
                           ("FINNIFTY", 60), ("MIDCPNIFTY", 120)):
            with self.subTest(index=index):
                self.assert_pass(self.cli(index=index), lot, "reference_default")
                self.assert_pass(self.cli("--lot", lot, index=index), lot, "reference_match")
                self.assert_block(self.cli("--lot", 1, index=index), "lot size mismatch")

    def test_cross_index_lot_refused(self):
        self.assert_block(self.cli("--lot", 65, index="BANKNIFTY"), "reference 30")
        self.assert_block(self.cli("--lot", 65, index="SENSEX"), "reference 20")
        self.assert_block(self.cli("--lot", 30, index="NIFTY"), "reference 65")

    def test_alias_uses_same_reference(self):
        self.assert_pass(self.cli("--lot", 65, index="NIFTY50"), 65, "reference_match")
        self.assert_block(self.cli("--lot", 1, index="NIFTY50"), "reference 65")

    def test_historical_requires_explicit_lot_and_checks_mismatch(self):
        self.assert_block(self.cli(historical=True), "historical analysis requires explicit --lot")
        self.assert_block(self.cli("--lot", 1, historical=True), "lot size mismatch")
        self.assert_pass(self.cli("--lot", 65, historical=True), 65, "reference_match")

    def test_invalid_lot_even_with_override(self):
        for lot in (0, -1):
            with self.subTest(lot=lot):
                self.assert_block(self.cli("--lot", lot, "--allow-lot-override",
                                           "--lot-source", "synthetic QA"), "positive integer")
        r, p, state = self.cli("--lot", "1.5")
        self.assertEqual(r.returncode, 2)
        self.assertIsNone(p)
        self.assertFalse((state / "order.json").exists())

    def test_override_requires_explicit_lot_and_nonblank_source(self):
        self.assert_block(self.cli("--lot", 75, "--allow-lot-override"), "requires")
        self.assert_block(self.cli("--lot", 75, "--allow-lot-override", "--lot-source", " "),
                          "requires")
        self.assert_block(self.cli("--allow-lot-override", "--lot-source", "synthetic QA"),
                          "requires")
        self.assert_block(self.cli("--lot", 75, "--lot-source", "synthetic QA"), "mismatch")

    def test_contract_specific_override_is_audited_and_still_capped(self):
        p = self.assert_pass(self.cli("--lot", 75, "--allow-lot-override",
                                      "--lot-source", "synthetic historical fixture",
                                      historical=True), 75, "explicit_override")
        self.assertEqual(p["lot_validation"]["reference_lot"], 65)
        self.assertEqual(p["lot_validation"]["source"], "synthetic historical fixture")
        self.assertFalse(p["lot_validation"]["independently_verified"])
        self.assertIn("LOT OVERRIDE", " ".join(p["warns"]))
        self.assert_block(self.cli("--lot", 500, "--allow-lot-override",
                                   "--lot-source", "synthetic QA"), "even 1 lot")

    def test_stock_cached_lot_and_mismatch(self):
        self.assert_pass(self.cli(index="TESTSTOCK", stock_lots={"TESTSTOCK": 100}),
                         100, "reference_default")
        self.assert_pass(self.cli("--lot", 100, index="TESTSTOCK", stock_lots={"TESTSTOCK": 100}),
                         100, "reference_match")
        self.assert_block(self.cli("--lot", 1, index="TESTSTOCK", stock_lots={"TESTSTOCK": 100}),
                          "reference 100")

    def test_uncached_stock_requires_explicit_sourced_override(self):
        self.assert_block(self.cli(index="TESTSTOCK"), "lot size unknown")
        self.assert_block(self.cli("--lot", 100, index="TESTSTOCK"), "lot size unverified")
        p = self.assert_pass(self.cli("--lot", 100, "--allow-lot-override",
                                      "--lot-source", "synthetic stock contract", index="TESTSTOCK"),
                             100, "explicit_override")
        self.assertIsNone(p["lot_validation"]["reference_lot"])

    def test_explicit_local_reference_is_respected(self):
        # Existing user-selected instruments.json mechanism stays intact.
        p = self.assert_pass(self.cli("--lot", 75, config_lots={"NIFTY": {"lot": 75}}),
                             75, "reference_match")
        self.assertEqual(p["lot_validation"]["reference_lot"], 75)
        self.assert_block(self.cli("--lot", 65, config_lots={"NIFTY": {"lot": 75}}),
                          "reference 75")


if __name__ == "__main__":
    unittest.main()
