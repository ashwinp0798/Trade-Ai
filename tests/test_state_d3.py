"""D3 installed-skill state routing and historical run isolation (synthetic data)."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
AT = datetime(2026, 12, 23, 10, tzinfo=IST)
STAMP = AT.isoformat()
EXP = "2026-12-29"
SCRIPTS = {"india-scanner": "scan.py", "india-news": "news.py", "india-options": "options.py",
           "india-plan": "plan.py", "india-timemachine": "timemachine.py"}
OUTPUTS = ("watchlist.json", "news.json", "chain.json", "risk_plan.json", "simulation.json")


class StateD3(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="trade d3 ")
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.plugin = self.base / "mounted package"
        shutil.copytree(ROOT / "plugins/openai/india-trader-ai", self.plugin,
                        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        self.out = self.base / "external run"
        self.work = self.base / "working directory"
        self.work.mkdir()
        self.fixture = self.base / "fixture.json"
        first = AT.replace(hour=9, minute=15)
        rows = [dict(symbol="NIFTY", timestamp=(first + timedelta(minutes=5*i)).isoformat(),
                     open=100, high=102, low=99, close=101, volume=10) for i in range(9)]
        self.fixture.write_text(json.dumps(dict(schema="trade-ai/1", kind="candles", source="SYNTHETIC",
                                          as_of=STAMP, symbol="NIFTY", interval="5m",
                                          timestamp_kind="bar_start", rows=rows)), encoding="utf-8")
        self.news = self.base / "snapshot.json"
        self.news.write_text(json.dumps(dict(schema="trade-ai/1", kind="news", source="SYNTHETIC",
                                            as_of=STAMP, items=[])), encoding="utf-8")
        self.env = dict(os.environ)
        for key in ("TRADER_DIR", "CLAUDE_PLUGIN_ROOT", "CLAUDE_SKILL_DIR", "PYTHONDONTWRITEBYTECODE"):
            self.env.pop(key, None)
        self.before = self.snapshot()

    def snapshot(self):
        return {str(f.relative_to(self.plugin)): hashlib.sha256(f.read_bytes()).hexdigest()
                for f in self.plugin.rglob("*") if f.is_file()}

    def args(self, name, historical=True, at=STAMP):
        common = ["--as-of", at] if historical else []
        if name == "india-scanner":
            return ["orb", "--symbols", "NIFTY", "--bars-json", str(self.fixture), "--all", *common]
        if name == "india-news":
            return ["--news-json", str(self.news), "--dry-run", *common]
        if name == "india-options":
            return ["chain", "NIFTY", "--source", "model", "--spot", "24000",
                    "--expiry", EXP, "--lot", "65", *common]
        if name == "india-plan":
            return ["size", "--index", "NIFTY", "--kind", "CE", "--entry", "20",
                    "--stop", "15", "--target", "30", "--lot", "65", "--expiry", EXP,
                    *(common if historical else ["--now", "2026-12-23 10:00"])]
        return ["--index", "NIFTY", "--kind", "CE", "--spot", "24000", "--strike", "24500",
                "--entry", "20", "--stop", "15", "--target", "30", "--lot", "65",
                "--expiry", EXP, "--source", "synthetic", "--sims", "10",
                *(common if historical else ["--start", "10:00"])]

    def run_skill(self, name, args=None, state=None, cwd=None):
        folder = self.plugin / "skills" / name / "scripts" / name
        env = dict(self.env)
        if state is not None:
            env["TRADER_DIR"] = str(state)
        return subprocess.run([sys.executable, str(folder / SCRIPTS[name]), *(args or self.args(name))],
                              cwd=cwd or folder, env=env, capture_output=True, text=True, timeout=30)

    def assert_refused(self, r, message="STATE DIRECTORY"):
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn(message, r.stderr)

    def test_no_default_writes_inside_installed_skills_all_five(self):
        for name in SCRIPTS:
            with self.subTest(name=name):
                self.assert_refused(self.run_skill(name))
        self.assertEqual(self.snapshot(), self.before)
        self.assertFalse(any(self.plugin.rglob("trader")))

    def test_same_external_directory_all_five_and_read_only_ladder(self):
        for name, output in zip(SCRIPTS, OUTPUTS):
            with self.subTest(name=name):
                r = self.run_skill(name, state=self.out)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                self.assertTrue((self.out / output).is_file())
        marker = json.loads((self.out / ".trade-ai-run.json").read_text())
        self.assertEqual(marker, {"mode": "historical", "as_of": STAMP})
        r = self.run_skill("india-options", ["ladder"], state=self.out)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertFalse((self.out / "order.json").exists())
        self.assertEqual(self.snapshot(), self.before)

    def test_repeat_same_as_of_preserves_each_historical_output(self):
        for name, output in zip(SCRIPTS, OUTPUTS):
            with self.subTest(name=name):
                r = self.run_skill(name, state=self.out)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
                before = (self.out / output).read_bytes()
                self.assert_refused(self.run_skill(name, state=self.out), "historical result already exists")
                self.assertEqual((self.out / output).read_bytes(), before)

    def test_actual_replay_cannot_overwrite_previous_result(self):
        name = "india-plan"
        r = self.run_skill(name, [*self.args(name), "--strike", "24000"], state=self.out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        cutoff = (AT + timedelta(minutes=5)).isoformat()
        sym = "NSE:TESTCE"
        op = self.base / "option.json"
        op.write_text(json.dumps(dict(schema="trade-ai/1", kind="candles", source="SYNTHETIC",
            as_of=cutoff, symbol=sym, interval="5m", timestamp_kind="bar_start",
            contract=dict(expiry=EXP, kind="CE", strike=24000),
            rows=[dict(symbol=sym, timestamp=STAMP, open=20, high=31, low=19, close=30, volume=10)])),
            encoding="utf-8")
        args = ["--index", "NIFTY", "--kind", "CE", "--strike", "24000", "--entry", "20",
                "--stop", "15", "--target", "30", "--lot", "65", "--expiry", EXP, "--as-of", STAMP,
                "--risk-plan", str(self.out / "risk_plan.json"), "--option-bars", str(op),
                "--option-symbol", sym, "--replay-until", cutoff]
        r = self.run_skill("india-timemachine", args, state=self.out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        before = (self.out / "replay.json").read_bytes()
        self.assert_refused(self.run_skill("india-timemachine", args, state=self.out),
                            "historical result already exists")
        self.assertEqual((self.out / "replay.json").read_bytes(), before)

    def test_different_as_of_needs_new_directory(self):
        name = "india-scanner"
        r = self.run_skill(name, state=self.out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        before = (self.out / "watchlist.json").read_bytes()
        earlier = (AT - timedelta(minutes=5)).isoformat()
        args = self.args(name, at=earlier)
        self.assert_refused(self.run_skill(name, args, state=self.out), "bound to another as-of")
        self.assertEqual((self.out / "watchlist.json").read_bytes(), before)
        r = self.run_skill(name, args, state=self.base / "new run")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)

    def test_historical_cannot_reuse_live_state_or_default_workdir(self):
        state = self.work / "trader"
        state.mkdir()
        old = state / "risk_plan.json"
        old.write_text('{"previous": true}', encoding="utf-8")
        self.assert_refused(self.run_skill("india-plan", cwd=self.work), "explicit absolute TRADER_DIR")
        self.assert_refused(self.run_skill("india-plan", state=state), "cannot reuse existing")
        self.assertEqual(old.read_text(encoding="utf-8"), '{"previous": true}')
        self.assertFalse((state / ".trade-ai-run.json").exists())

    def test_live_writer_cannot_overwrite_historical_state(self):
        name = "india-plan"
        r = self.run_skill(name, state=self.out)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        before = (self.out / "risk_plan.json").read_bytes()
        self.assert_refused(self.run_skill(name, self.args(name, historical=False), state=self.out),
                            "historical run cannot be used for live")
        self.assertEqual((self.out / "risk_plan.json").read_bytes(), before)
        self.assertFalse((self.out / "order.json").exists())

    def test_explicit_bad_paths_fail_without_writing(self):
        for path in ("", "relative", self.plugin / "state", self.plugin / "skills" / "india-plan" / "trader"):
            with self.subTest(path=path):
                self.assert_refused(self.run_skill("india-plan", state=path, cwd=self.work))
        self.assertEqual(self.snapshot(), self.before)

    def test_symlink_into_installed_tree_refused(self):
        linked = self.base / "linked"
        try:
            linked.symlink_to(self.plugin, target_is_directory=True)
        except (OSError, NotImplementedError):
            self.skipTest("symlinks not available on host")
        self.assert_refused(self.run_skill("india-plan", state=linked / "trader"))
        self.assertEqual(self.snapshot(), self.before)

    def test_normal_external_default_keeps_existing_risk_config(self):
        state = self.work / "trader"
        state.mkdir()
        (state / "config.json").write_text('{"max_loss_per_trade": 1000}', encoding="utf-8")
        r = self.run_skill("india-plan", self.args("india-plan", historical=False), cwd=self.work)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        plan = json.loads((state / "risk_plan.json").read_text())
        self.assertEqual(plan["risk_config"]["max_loss_per_trade"], 1000)
        self.assertLessEqual(plan["loss_at_stop"], 1000)
        self.assertEqual(self.snapshot(), self.before)

    def test_legacy_risk_config_is_not_silently_migrated(self):
        folder = self.plugin / "skills/india-plan/scripts/india-plan/trader"
        folder.mkdir()
        conf = folder / "config.json"
        conf.write_text('{"max_loss_per_trade": 500}', encoding="utf-8")
        self.assert_refused(self.run_skill("india-plan", self.args("india-plan", historical=False)))
        self.assertEqual(conf.read_text(), '{"max_loss_per_trade": 500}')
        self.assertFalse((folder / "risk_plan.json").exists())


if __name__ == "__main__":
    unittest.main()
