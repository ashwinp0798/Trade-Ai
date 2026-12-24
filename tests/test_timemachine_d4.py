"""D4 CLI mode and planner handoff regressions (synthetic data, no broker)."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
TM = ROOT / "scripts/india-timemachine/timemachine.py"
PLANNER = ROOT / "scripts/india-plan/plan.py"
AT = "2026-12-23T10:00:00+05:30"
END = "2026-12-23T10:05:00+05:30"
EXP = "2026-12-29"
SYMBOL = "NSE:TESTCE"


class TimeMachineD4(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.state = self.base / "state"
        self.env = dict(os.environ, TRADER_DIR=str(self.state))
        self.option_bars = self.base / "option.json"
        self.option_bars.write_text(json.dumps(dict(
            schema="trade-ai/1", kind="candles", source="SYNTHETIC D4",
            as_of=END, symbol=SYMBOL, interval="5m", timestamp_kind="bar_start",
            contract=dict(expiry=EXP, kind="CE", strike=24000),
            rows=[dict(symbol=SYMBOL, timestamp=AT, open=20, high=31, low=19, close=30, volume=10)])),
            encoding="utf-8")

    def common(self, lot=True, blocked=False):
        args = ["--index", "NIFTY", "--kind", "CE", "--strike", "24000", "--expiry", EXP,
                "--entry", "300" if blocked else "20", "--stop", "240" if blocked else "15",
                "--target", "420" if blocked else "30"]
        if lot:
            args += ["--lot", "65"]
        return args

    def cli(self, *args, lot=True, blocked=False, common=True, env=None):
        cmd = [sys.executable, str(TM), *(self.common(lot, blocked) if common else []),
               *map(str, args)]
        return subprocess.run(cmd, env=env if env is not None else self.env,
                              capture_output=True, text=True, timeout=30)

    def plan(self, blocked=False):
        r = subprocess.run([sys.executable, str(PLANNER), "size", *self.common(blocked=blocked),
                            "--as-of", AT], capture_output=True, text=True, env=self.env, timeout=30)
        self.assertEqual(r.returncode, 1 if blocked else 0, r.stdout + r.stderr)
        result = json.loads((self.state / "risk_plan.json").read_text())
        self.assertEqual(result["verdict"], "BLOCK" if blocked else "PASS")
        self.assertEqual(result["risk_config"]["max_loss_per_trade"], 1000)
        return self.state / "risk_plan.json"

    def assert_error(self, r, *expected):
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        error = r.stderr.splitlines()[-1]
        for text in expected:
            self.assertIn(text, error)
        self.assertFalse((self.state / "replay.json").exists())
        self.assertFalse((self.state / "simulation.json").exists())
        return error

    def test_reported_as_of_already_present(self):
        plan = self.plan()
        r = self.cli("--risk-plan", plan, "--as-of", AT)
        error = self.assert_error(r, "selected by --risk-plan",
                                  "missing required argument(s): --replay-until",
                                  "--option-bars, --option-symbol")
        self.assertNotIn("--as-of", error)

    def test_missing_as_of_and_cutoff_are_reported_together_before_state(self):
        env = dict(self.env)
        env.pop("TRADER_DIR")
        r = self.cli("--risk-plan", "missing.json", env=env)
        self.assert_error(r, "missing required argument(s): --as-of, --replay-until")
        self.assertFalse(self.state.exists())

    def test_only_missing_as_of_is_reported(self):
        r = self.cli("--replay-until", END, "--option-bars", self.option_bars,
                     "--option-symbol", SYMBOL)
        error = self.assert_error(r, "missing required argument(s): --as-of.")
        self.assertNotIn("--replay-until, --as-of", error)

    def test_missing_candle_inputs_listed_for_pass_plan(self):
        plan = self.plan()
        r = self.cli("--as-of", AT, "--replay-until", END, "--risk-plan", plan, lot=False)
        self.assert_error(r, "missing required argument(s): --option-bars, --option-symbol, --lot")

    def test_only_missing_symbol_when_bars_and_lot_present(self):
        r = self.cli("--as-of", AT, "--replay-until", END, "--option-bars", self.option_bars)
        self.assert_error(r, "missing required argument(s): --option-symbol.")
        self.assertFalse(self.state.exists())

    def test_option_symbol_or_interval_alone_selects_replay(self):
        for flag, value in (("--option-symbol", SYMBOL), ("--option-interval", "1m")):
            with self.subTest(flag=flag):
                self.assert_error(self.cli(flag, value), "selected by " + flag,
                                  "missing required argument(s): --as-of, --replay-until")

    def test_monte_carlo_only_flags_rejected_when_replay_selected(self):
        r = self.cli("--as-of", AT, "--replay-until", END, "--option-bars", self.option_bars,
                     "--option-symbol", SYMBOL, "--source", "synthetic", "--iv", 14)
        self.assert_error(r, "Monte Carlo-only argument(s) not accepted: --source, --iv")
        self.assertFalse(self.state.exists())

    def test_valid_plan_handoff_has_modeled_not_broker_execution(self):
        plan = self.plan()
        r = self.cli("--as-of", AT, "--replay-until", END, "--risk-plan", plan,
                     "--option-bars", self.option_bars, "--option-symbol", SYMBOL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads((self.state / "replay.json").read_text())
        self.assertEqual(out["option_interval"], "5m")
        self.assertTrue(out["risk_approved"])
        self.assertFalse(out["broker_execution"])
        self.assertGreater(out["quantity"], 0)
        self.assertIsNotNone(out["executed_pnl"])
        self.assertFalse((self.state / "simulation.json").exists())

    def test_blocked_plan_needs_no_candles_or_lot(self):
        plan = self.plan(blocked=True)
        r = self.cli("--as-of", AT, "--replay-until", END, "--risk-plan", plan,
                     blocked=True, lot=False)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads((self.state / "replay.json").read_text())
        self.assertEqual(out["status"], "RISK_BLOCKED")
        self.assertEqual(out["quantity"], 0)
        self.assertEqual(out["executed_pnl"], 0)
        self.assertFalse(out["risk_approved"])
        self.assertFalse(out["broker_execution"])

    def test_no_plan_replay_is_hypothetical(self):
        r = self.cli("--as-of", AT, "--replay-until", END, "--option-bars", self.option_bars,
                     "--option-symbol", SYMBOL)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        out = json.loads((self.state / "replay.json").read_text())
        self.assertFalse(out["risk_approved"])
        self.assertIsNone(out["executed_pnl"])
        self.assertIsNotNone(out["hypothetical_pnl"])
        self.assertFalse(out["broker_execution"])

    def test_blank_plan_path_and_nonpositive_lot_are_rejected(self):
        common = ("--as-of", AT, "--replay-until", END, "--option-bars", self.option_bars,
                  "--option-symbol", SYMBOL)
        self.assert_error(self.cli(*common, "--risk-plan", ""), "--risk-plan must name")
        self.assert_error(self.cli(*common, "--lot", 0, lot=False), "--lot must be a positive integer")

    def test_live_plan_not_eligible_for_historical_replay(self):
        live_env = dict(self.env, TRADER_DIR=str(self.base / "live"))
        r = subprocess.run([sys.executable, str(PLANNER), "size", *self.common(),
                            "--now", "2026-12-23 10:00"], capture_output=True, text=True,
                           env=live_env, timeout=30)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertIn("live snapshot, not eligible for historical replay", r.stdout)
        r = self.cli("--risk-plan", self.base / "live" / "risk_plan.json",
                     "--as-of", AT, "--replay-until", END, "--option-bars", self.option_bars,
                     "--option-symbol", SYMBOL)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("risk plan must be historical", r.stderr)
        self.assertFalse(self.state.exists())

    def test_risk_plan_identity_mismatch_still_fails_closed(self):
        plan = self.plan()
        r = self.cli("--as-of", AT, "--replay-until", END, "--risk-plan", plan,
                     "--option-bars", self.option_bars, "--option-symbol", SYMBOL, "--strike", 24500)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("risk plan identity/as-of mismatch", r.stderr)
        self.assertFalse((self.state / "replay.json").exists())

    def test_model_simulation_without_replay_flags_still_runs(self):
        r = self.cli("--as-of", AT, "--source", "synthetic", "--spot", 24000,
                     "--strike", 24500, "--sims", 10)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        self.assertTrue((self.state / "simulation.json").exists())
        self.assertFalse((self.state / "replay.json").exists())

    def test_help_identifies_mode_and_block_exception(self):
        r = self.cli("--help", common=False)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("MODES:", r.stdout)
        self.assertIn("NOT Monte Carlo", r.stdout)
        self.assertIn("BLOCK risk plan", r.stdout)


if __name__ == "__main__":
    unittest.main()
