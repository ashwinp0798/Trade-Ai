"""D5: expose completed-candle evidence even when no setup is returned (synthetic)."""
import csv
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
IST = timezone(timedelta(hours=5, minutes=30))
sys.path.insert(0, str(ROOT / "scripts" / "india-common"))
from inlib import is_trading_day


class ScannerD5(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.count = 0
        self.open = datetime(2026, 12, 23, 9, 15, tzinfo=IST)

    @staticmethod
    def row(t, sym="NIFTY", c=100, h=102):
        return dict(symbol=sym, timestamp=t.isoformat(), open=100, high=h,
                    low=99, close=c, volume=10)

    def scan(self, mode, rows, at, interval, symbols=("NIFTY",), all_rows=False):
        self.count += 1
        fixture = self.root / ("bars%d.csv" % self.count)
        with fixture.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        state = self.root / ("run%d" % self.count)
        cmd = [sys.executable, str(ROOT / "scripts" / "india-scanner" / "scan.py"),
               mode, "--symbols", *symbols, "--bars-csv", str(fixture),
               "--as-of", at.isoformat(), "--interval", interval]
        if all_rows:
            cmd.append("--all")
        out = subprocess.run(cmd, env=dict(os.environ, TRADER_DIR=str(state)),
                             capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        return out, json.loads((state / "watchlist.json").read_text(encoding="utf-8"))

    def assert_candle(self, result, data, start, end, symbol="NIFTY"):
        record = dict(symbol=symbol, bar_asof=start.isoformat(), bar_end=end.isoformat())
        self.assertIn(record, data["evaluated_bars"])
        self.assertIn("%s bar as of %s (completed at %s)" %
                      (symbol, start.isoformat(), end.isoformat()), result.stdout)
        self.assertLessEqual(end, datetime.fromisoformat(data["asof"]))

    def test_daily_no_setup_excludes_incomplete_day_and_future(self):
        days = [date(2026, 10, 1) + timedelta(days=i) for i in range(90)]
        with patch.dict(os.environ, TRADER_DIR=str(self.root / 'calendar')):
            days = [d for d in days if is_trading_day(d)]
        cutoff_day = date(2026, 12, 23)
        rows = [self.row(datetime.combine(d, time(), IST)) if d < cutoff_day
                else self.row(datetime.combine(d, time(), IST), c=150, h=151)
                for d in days]
        last = max(d for d in days if d < cutoff_day)
        at = self.open.replace(hour=14)
        out, data = self.scan("daily", rows, at, "1d")
        self.assertEqual(data["items"], [])
        self.assertEqual(len(data["evaluated_bars"]), 1)
        self.assert_candle(out, data, datetime.combine(last, time(), IST),
                           datetime.combine(last, time(15, 30), IST))

    def test_orb_waiting_no_setup_excludes_incomplete_and_future_breakout(self):
        rows = [self.row(self.open + timedelta(minutes=5*i), c=100 if i < 4 else 110,
                         h=102 if i < 4 else 111) for i in range(9)]
        at = self.open + timedelta(minutes=22)
        out, data = self.scan("orb", rows, at, "5m")
        self.assertEqual(data["items"], [])
        self.assertIn("0 triggers", out.stdout)
        self.assert_candle(out, data, self.open + timedelta(minutes=15),
                           self.open + timedelta(minutes=20))
        out_all, all_data = self.scan("orb", rows, at, "5m", all_rows=True)
        self.assertEqual(all_data["items"][0]["state"], "waiting")
        self.assertEqual(data["evaluated_bars"], all_data["evaluated_bars"])
        self.assert_candle(out_all, all_data, self.open + timedelta(minutes=15),
                           self.open + timedelta(minutes=20))

    def test_orb_multitimeframe_audit_completed_three_minute_candle(self):
        rows = [self.row(self.open + timedelta(minutes=3*i), c=100 if i < 6 else 110,
                         h=102 if i < 6 else 111) for i in range(10)]
        out, data = self.scan("orb", rows, self.open + timedelta(minutes=20), "3m")
        self.assertEqual(data["items"], [])
        self.assert_candle(out, data, self.open + timedelta(minutes=15),
                           self.open + timedelta(minutes=18))

    def test_partial_scan_audits_only_successfully_evaluated_symbols(self):
        rows = [self.row(self.open + timedelta(minutes=5*i)) for i in range(5)]
        out, data = self.scan("orb", rows, self.open + timedelta(minutes=22), "5m",
                              symbols=("NIFTY", "BANKNIFTY"))
        self.assertEqual(data["items"], [])
        self.assertEqual(data["unavailable"], ["BANKNIFTY"])
        self.assertEqual(len(data["evaluated_bars"]), 1)
        self.assertIn("PARTIAL", out.stderr)
        self.assertNotIn("BANKNIFTY bar as of", out.stdout)
        self.assert_candle(out, data, self.open + timedelta(minutes=15),
                           self.open + timedelta(minutes=20))

    def test_trigger_preserves_signal_availability_and_latest_candle(self):
        rows = [self.row(self.open + timedelta(minutes=5*i), c=100 if i < 3 else 110,
                         h=102 if i < 3 else 111) for i in range(6)]
        out, data = self.scan("orb", rows, self.open + timedelta(minutes=30), "5m")
        self.assertEqual(len(data["items"]), 1)
        hit = data["items"][0]
        self.assertEqual(hit["signal_at"], (self.open + timedelta(minutes=20)).isoformat())
        self.assertEqual(hit["bar_end"], (self.open + timedelta(minutes=30)).isoformat())
        self.assert_candle(out, data, self.open + timedelta(minutes=25),
                           self.open + timedelta(minutes=30))


if __name__ == "__main__":
    unittest.main()
