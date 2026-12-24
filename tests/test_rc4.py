"""Synthetic payoff validation regressions."""
import subprocess
import sys
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / 'scripts/india-options/options.py'
class PayoffValidation(unittest.TestCase):
    def run_leg(self, leg):
        return subprocess.run([sys.executable, str(SCRIPT), 'payoff', '--legs', leg, '--lot', '65'], capture_output=True, text=True)
    def test_invalid_legs(self):
        for leg in ['HOLD CE 25300 94.3 1','BYU CE 25300 94.3 1','BUY XX 25300 94.3 1','BUY CE nan 94.3 1','BUY CE 25300 -1 1','BUY CE 25300 94.3 0','BUY CE 25300 94.3 1.5','BUY CE 25300 94.3 1 extra',';']:
            with self.subTest(leg=leg):
                self.assertNotEqual(self.run_leg(leg).returncode, 0)
    def test_valid_legs(self):
        for leg in ['buy CE 25300 94.3 1','SELL PE 25300 94.3 1','BUY CE 25300 94.3; SELL CE 25400 50']:
            with self.subTest(leg=leg):
                self.assertEqual(self.run_leg(leg).returncode, 0)


class MultiTimeframe(unittest.TestCase):
    def setUp(self):
        import sys
        for name in ("india-common","india-scanner"):
            sys.path.insert(0,str(ROOT/"scripts"/name))
        import dataio, inlib
        from datetime import datetime, timedelta
        self.d = dataio
        self.dt = timedelta
        self.open = datetime(2026,12,23,9,15,tzinfo=inlib.IST)
        self.daily_close = self.open.replace(hour=15,minute=30)
    def row(self,t,o=100,h=102,l=99,c=101,v=10,sym="NIFTY"):
        return dict(timestamp=t.isoformat(),symbol=sym,open=o,high=h,low=l,close=c,volume=v)
    def payload(self,rows,at=None,interval="1m"):
        return self.d.envelope("candles","SYNTHETIC",at or self.daily_close,
                           symbol="NIFTY",interval=interval,timestamp_kind="bar_start",contract=None,rows=rows)
    def test_all_intraday_counts_and_ohlcv(self):
        rows=[self.row(self.open+self.dt(minutes=i),v=i+1) for i in range(375)]
        for tf,expected in zip(self.d.INTRADAY,[375,125,75,37,25,12,6]):
            with self.subTest(interval=tf):
                out=self.d.resample_candles(self.payload(rows),tf)
                self.assertEqual(len(out["rows"]),expected)
                step=int(tf[:-1])
                self.assertEqual(out["rows"][0]["volume"],sum(range(1,step+1)))
                self.assertEqual(out["rows"][0]["timestamp"],self.open.isoformat())
    def test_sources_gap_and_future_rejected(self):
        rows=[self.row(self.open+self.dt(minutes=i)) for i in range(5)]
        for broken in (self.payload(rows[:2]+rows[3:]),self.payload(rows,self.open+self.dt(minutes=4))):
            with self.assertRaises(ValueError): self.d.resample_candles(broken,"5m")
    def test_10m_cutoff_no_incomplete_bucket(self):
        rows=[self.row(self.open+self.dt(minutes=i)) for i in range(40)]
        out=self.d.resample_candles(self.payload(rows),"10m",self.open+self.dt(minutes=39))
        self.assertEqual(len(out["rows"]),3)
    def test_orb_3m_close_and_forming(self):
        import scan
        rows=[self.row(self.open+self.dt(minutes=3*i)) for i in range(5)]
        rows.append(self.row(self.open+self.dt(minutes=15),101,106,100,105))
        bars=self.d.normalize_candles(rows,"NIFTY",interval="3m")
        self.assertEqual(scan.orb_status(bars,self.open.replace(minute=29).time(),15,"3m")["state"],"range still forming")
        self.assertEqual(scan.orb_status(bars,self.open.replace(minute=32).time(),15,"3m")["state"],"waiting")
        self.assertEqual(scan.orb_status(bars,None,15,"3m")["signal_at"],self.open.replace(minute=33).isoformat())
        with self.assertRaises(ValueError): scan.orb_status(bars,None,10,"3m")
    def test_1m_replay_approved_model_and_gap(self):
        from option_replay import replay_option
        decision=self.open+self.dt(minutes=15)
        rows=[self.row(decision,40,41,39,40),self.row(decision+self.dt(minutes=1),40,61,39,60)]
        bars=self.d.normalize_candles(rows,"NIFTY",interval="1m")
        r=replay_option(bars,decision,decision+self.dt(minutes=2),40,30,60,65,interval="1m")
        self.assertEqual(r["status"],"REPLAYED")
        self.assertEqual(r["exit_known_at"],(decision+self.dt(minutes=2)).isoformat())
        self.assertGreater(r["pnl"],0)
        with self.assertRaises(ValueError):
            replay_option(bars[1:],decision,decision+self.dt(minutes=2),40,30,60,65,interval="1m")
    def test_replay_unaligned_10m_and_missing(self):
        from option_replay import replay_option
        decision=self.open+self.dt(minutes=30)
        bars=self.d.normalize_candles([self.row(decision,40,41,39,40)],"NIFTY",interval="10m")
        self.assertEqual(replay_option(bars,decision,decision+self.dt(minutes=10),40,30,60,65,interval="10m")["status"],"REPLAYED")
        with self.assertRaises(ValueError):
            replay_option(bars,decision,decision+self.dt(minutes=11),40,30,60,65,interval="10m")
    def test_calendar_buckets_and_incomplete_month(self):
        from datetime import date, datetime, time
        from inlib import IST,is_trading_day
        start=date(2026,11,1); end=date(2026,12,24)
        rows=[self.row(datetime.combine(d,time(),IST)) for i in range((end-start).days+1)
              if is_trading_day(d:=start+self.dt(days=i))]
        # December is not complete, November is complete.
        out=self.d.resample_candles(self.payload(rows,at=self.daily_close+self.dt(days=1),interval="1d"),"1mo")
        self.assertEqual(len(out["rows"]),1)
        self.assertEqual(out["rows"][0]["timestamp"][:10],"2026-11-01")
        self.assertEqual(self.d.bar_end({"t":datetime(2026,11,1,tzinfo=IST)},interval="1mo").date(),date(2026,11,30))
    def test_2027_calendar_verified_and_unknown_rejected(self):
        from datetime import date
        from inlib import calendar_known,is_trading_day,upcoming_expiries
        self.assertTrue(calendar_known(date(2027,1,26)))
        self.assertFalse(is_trading_day(date(2027,1,26)))
        self.assertFalse(calendar_known(date(2030,1,1)))
        with self.assertRaises(ValueError): upcoming_expiries("NIFTY",date(2030,1,1))
    def test_payoff_lot_invalid(self):
        for lot in ("0","-65"):
            r=subprocess.run([sys.executable,str(SCRIPT),"payoff","--legs","BUY CE 25300 94.3","--lot",lot],capture_output=True)
            self.assertNotEqual(r.returncode,0)

    def test_structured_iv_fraction_normalized(self):
        import json, tempfile, os
        at=self.open+self.dt(minutes=45)
        payload=self.d.envelope("option_chain","SYNTHETIC",at,symbol="NIFTY",expiry="2026-12-29",
                                spot=25000,iv_unit="fraction",
                                rows=[{"strike":25000,"CE":{"ltp":45,"iv":0.12},"PE":{"ltp":50,"iv":0.14}}])
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"input.json"; path.write_text(json.dumps(payload))
            r=subprocess.run([sys.executable,str(SCRIPT),"chain","NIFTY","--source","json","--json",str(path),
                              "--lot","65","--as-of",at.isoformat()],env=dict(os.environ,TRADER_DIR=tmp),capture_output=True,text=True)
            self.assertEqual(r.returncode,0,r.stderr)
            normalized=json.loads((Path(tmp)/"chain.json").read_text())
            self.assertEqual(normalized["iv_unit"],"percent")
            self.assertEqual(normalized["rows"][0]["CE"]["iv"],12)
