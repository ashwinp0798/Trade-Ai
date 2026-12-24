"""Synthetic fixtures and mocked regressions, never genuine FYERS observations."""
import argparse
import json
import os
import sys
import tempfile
import unittest
import subprocess
from pathlib import Path
from datetime import datetime, timedelta, date
from unittest.mock import patch
ROOT = Path(__file__).resolve().parents[1]
for d in ("india-common","india-scanner","india-options","india-plan","india-news","india-timemachine"):
    sys.path.insert(0, str(ROOT/"scripts"/d))
import dataio, scan, options, inlib, plan, news, timemachine
from option_replay import replay_option
AT = datetime(2026,12,23,10,0,tzinfo=inlib.IST)
EXP = "2026-12-29"

def row(t, o=100, h=102, l=99, c=101, sym="NIFTY"):
    return dict(symbol=sym,timestamp=t.isoformat(),open=o,high=h,low=l,close=c,volume=10)

def candles(rows, at, sym="NIFTY", contract=None):
    return dataio.envelope("candles","SYNTHETIC TEST FIXTURE",at,symbol=sym,interval="5m",
                           timestamp_kind="bar_start",contract=contract,rows=rows)

class Regression(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root=Path(self.tmp.name)
        self.env=dict(os.environ,TRADER_DIR=str(self.root/"state"))
    def write(self,name,data):
        path=self.root/name
        path.write_text(json.dumps(data),encoding="utf-8")
        return path
    def cli(self,name,script,*args,code=0):
        r=subprocess.run([sys.executable,str(ROOT/"scripts"/name/script),*map(str,args)],
                         env=self.env,capture_output=True,text=True)
        self.assertEqual(r.returncode,code,r.stdout+r.stderr)
        return r.stdout+r.stderr
    def test_explicit_ist_and_naive_rejected(self):
        self.assertEqual(dataio.timestamp("2026-12-23T04:30:00Z"),AT)
        with self.assertRaises(ValueError): dataio.timestamp("2026-12-23T10:00:00")
    def test_fyers_adapter_drops_incomplete(self):
        payload={"s":"ok","candles":[[(AT-timedelta(minutes=5)).timestamp(),100,103,99,102,10],
                                         [AT.timestamp(),102,103,99,100,10]]}
        snap=dataio.fyers_candles(payload,"NIFTY",AT)
        self.assertEqual(len(snap["rows"]),1)
        with self.assertRaises(ValueError): dataio.fyers_candles({"s":"error"},"NIFTY",AT)
    def test_fyers_symbol_mismatch(self):
        with self.assertRaises(ValueError): dataio.fyers_candles({"s":"ok","symbol":"BANKNIFTY"},"NIFTY",AT)
    def test_missing_values_rejected(self):
        bad=row(AT); bad["open"]=None
        with self.assertRaises(ValueError): dataio.normalize_candles([bad],"NIFTY")
    def test_incomplete_json_rejected(self):
        path=self.write("bars.json",candles([row(AT)],AT))
        with self.assertRaises(ValueError): dataio.read_candles(path,"NIFTY")
    def test_missing_opening_candle(self):
        t=AT.replace(hour=9,minute=20)
        bars=dataio.normalize_candles([row(t+timedelta(minutes=5*i)) for i in range(5)],"NIFTY")
        with self.assertRaises(ValueError): scan.orb_status(bars)
    def test_no_incomplete_trigger(self):
        t=AT.replace(hour=9,minute=15)
        rows=[row(t+timedelta(minutes=5*i)) for i in range(3)]
        rows.append(row(t+timedelta(minutes=15),101,105,100,104))
        bars=dataio.normalize_candles(rows,"NIFTY")
        at=datetime(2026,12,23,9,33,tzinfo=inlib.IST)
        self.assertEqual(scan.orb_status(bars,at.time())["state"],"waiting")
        self.assertEqual(scan.orb_status(bars)["signal_at"],"2026-12-23T09:35:00+05:30")
    def test_historical_model_clock(self):
        self.cli("india-options","options.py","chain","NIFTY","--source","model","--spot",25000,
                 "--expiry",EXP,"--as-of",AT.isoformat(),"--lot",65)
        c=json.loads((self.root/"state"/"chain.json").read_text())
        self.assertEqual(c["asof"],AT.isoformat())
        with patch.object(options,"now_ist",return_value=AT+timedelta(days=100)):
            self.assertNotEqual(options.ladder_rows(c,"CE",1)[1]["delta"],"-")
    def test_partial_oi(self):
        rows=[{"strike":100,"CE":{"oi":3},"PE":{}}]
        self.assertIsNone(options.max_pain(rows))
        self.assertFalse(options.full_chain_oi({"source":"json","rows":rows,"expected_strikes":[100,105]}))
    def test_future_chain_rejected(self):
        snap=dataio.envelope("option_chain","TEST",AT+timedelta(minutes=1),symbol="NIFTY",expiry=EXP,spot=100,
                             rows=[{"strike":100,"CE":{"ltp":5},"PE":{"ltp":5}}])
        self.cli("india-options","options.py","chain","NIFTY","--source","json","--json",self.write("chain.json",snap),
                 "--as-of",AT.isoformat(),code=1)
    def test_news_cutoff(self):
        items=[dict(title=label,link="https://example.invalid/"+label,source="TEST",published_at=t.isoformat() if t else None)
               for label,t in [("past",AT-timedelta(hours=1)),("future",AT+timedelta(hours=1)),
                               ("stale",AT-timedelta(days=3)),("unknown",None)]]
        snap=dataio.envelope("news","TEST",AT,items=items)
        self.cli("india-news","news.py","--news-json",self.write("news.json",snap),"--as-of",AT.isoformat())
        output=json.loads((self.root/"state"/"news.json").read_text())
        self.assertEqual([i["title"] for i in output["items"]],["past"])
        self.assertEqual(output["undated_count"],1)
    def test_news_future_snapshot_rejected(self):
        future_snapshot = dataio.envelope("news", "SYNTHETIC TEST FIXTURE", AT+timedelta(minutes=30),
            items=[dict(title="past headline", link="https://example.invalid/past", source="TEST",
                        published_at=(AT-timedelta(minutes=15)).isoformat())])
        self.cli("india-news", "news.py", "--news-json", self.write("future_news.json", future_snapshot),
                 "--as-of", AT.isoformat(), code=1)
        self.assertFalse((self.root/"state"/"news.json").exists())

    def test_replay_stop_first_and_gap(self):
        bars=dataio.normalize_candles([row(AT,48,75,35,55)],"NIFTY")
        r=replay_option(bars,AT,AT+timedelta(minutes=5),48,36,72,65)
        self.assertTrue(r["ambiguous"]); self.assertEqual(r["reason"],"stop_first_assumed")
        bars=dataio.normalize_candles([row(AT,48,50,45,46),row(AT+timedelta(minutes=5),30,32,25,26)],"NIFTY")
        r=replay_option(bars,AT,AT+timedelta(minutes=10),48,36,72,65)
        self.assertEqual(r["exit_fill"],30)
    def test_replay_no_missing_fill_guess(self):
        bars=dataio.normalize_candles([row(AT,52,55,50,54)],"NIFTY")
        r=replay_option(bars,AT,AT+timedelta(minutes=5),48,36,72,65)
        self.assertEqual(r["status"],"NO_FILL")
        with self.assertRaises(ValueError): replay_option(bars,AT,AT+timedelta(minutes=10),48,36,72,65)
    def test_risk_block_replay_zero(self):
        common=["--index","NIFTY","--strike",25000,"--kind","CE","--expiry",EXP,"--entry",300,
                "--stop",240,"--target",420,"--lot",65,"--as-of",AT.isoformat()]
        self.cli("india-plan","plan.py","size",*common,code=1)
        risk=self.root/"state"/"risk_plan.json"
        result=json.loads(risk.read_text())
        self.assertEqual(result["approved_qty"],0)
        self.cli("india-timemachine","timemachine.py",*common,"--risk-plan",risk,
                 "--replay-until",(AT+timedelta(minutes=5)).isoformat())
        result=json.loads((self.root/"state"/"replay.json").read_text())
        self.assertEqual(result["executed_pnl"],0)
    def test_end_to_end_actual_replay(self):
        t=AT.replace(hour=9,minute=15)
        underlying=[row(t+timedelta(minutes=5*i),100,102,99,101) for i in range(9)]
        underlying[3].update(high=105,close=104)
        up=self.write("underlying.json",candles(underlying,AT))
        ch=self.write("chain.json",dataio.envelope("option_chain","TEST",AT,symbol="NIFTY",expiry=EXP,
               spot=25000,rows=[{"strike":25000,"CE":{"ltp":48},"PE":{"ltp":50}}]))
        n=self.write("news.json",dataio.envelope("news","TEST",AT,items=[]))
        sym="NSE:TESTCE"; contract=dict(expiry=EXP,kind="CE",strike=25000)
        op=self.write("option.json",candles([row(AT,48,75,35,55,sym)],AT+timedelta(minutes=5),sym,contract))
        request=self.write("request.json",dict(mode="historical",symbol="NIFTY",as_of=AT.isoformat(),
                 underlying_candles=up.name,chain=ch.name,news=n.name,lot=65,strike=25000,stop=36,target=72,
                 option_candles=op.name,option_symbol=sym,replay_until=(AT+timedelta(minutes=5)).isoformat()))
        cfg=self.write("config.json",{})
        run=self.root/"run"
        r=subprocess.run([sys.executable,str(ROOT/"tools"/"workflow.py"),str(request),"--config",str(cfg),
                          "--output",str(run)],capture_output=True,text=True)
        self.assertEqual(r.returncode,0,r.stdout+r.stderr)
        report=json.loads((run/"report.json").read_text())
        self.assertEqual(report["status"],"REPLAY_COMPLETE",report)
        self.assertLess(report["executed_pnl"],0)
        self.assertFalse(report["broker_execution"])

    def test_fallback_network_mock(self):
        import io
        from contextlib import redirect_stdout
        rss = b'<rss><channel><item><title>Test fallback</title><link>https://example.invalid/x</link><pubDate>Wed, 23 Dec 2026 04:25:00 GMT</pubDate></item></channel></rss>'
        with patch.object(news,"fetch",side_effect=OSError("DNS mocked")), patch.object(news,"http_get",return_value=rss), patch.object(news,"as_of",return_value=AT), patch.dict(os.environ,{"TRADER_DIR":str(self.root/"state")}), redirect_stdout(io.StringIO()) as o:
            news.main(["--fallback-rss-url","https://example.invalid/rss","--dry-run"])
        self.assertIn("FALLBACK",o.getvalue())
        self.assertIn("Test fallback",o.getvalue())

    def test_replay_time_exit_slippage(self):
        bars=dataio.normalize_candles([row(AT,46,51,43,49)],"NIFTY")
        cfg=dict(inlib.DEFAULT_CONFIG,slippage_per_unit=1)
        r=replay_option(bars,AT,AT+timedelta(minutes=5),48,36,72,65,cfg=cfg)
        self.assertEqual(r["reason"],"time_exit")
        self.assertEqual(r["entry_fill"],47)
        self.assertEqual(r["exit_fill"],48)
        self.assertAlmostEqual(r["pnl"],65-r["charges"])

    def test_model_small_sample_warning(self):
        t=AT-timedelta(days=1)
        t=t.replace(hour=9,minute=15)
        rows=[row(t+timedelta(minutes=5*i),25000,25002,24999,25001) for i in range(75)]
        p=self.write("underlying.json",candles(rows,AT))
        out=self.cli("india-timemachine","timemachine.py","--index","NIFTY","--kind","CE","--strike",25000,
                     "--expiry",EXP,"--spot",25000,"--entry",200,"--stop",150,"--target",300,
                     "--iv",15,"--as-of",AT.isoformat(),"--lot",65,"--source","csv","--bars-json",p,
                     "--sims",10)
        self.assertIn("insufficient diverse",out)
        self.assertIn("identical simulated outcomes",out)

    def test_fyers_reported_77_row_shape(self):
        # Synthetic representation of reported 75 regular-session rows + two zero-volume placeholders.
        start=AT.replace(hour=9,minute=15)
        end=AT.replace(hour=15,minute=30)
        raw=[[ (start+timedelta(minutes=5*i)).timestamp(),100,103,99,102,0] for i in range(77)]
        payload={"s":"ok","symbol":"NSE:NIFTY50-INDEX","candles":raw}
        result=dataio.fyers_candles(payload,"NSE:NIFTY50-INDEX",end)
        self.assertEqual(result["symbol"],"NIFTY")
        self.assertEqual(result["source_symbol"],"NSE:NIFTY50-INDEX")
        self.assertEqual(len(result["rows"]),75)
        self.assertEqual(result["normalization"]["input_rows"],77)
        self.assertEqual(result["normalization"]["excluded_zero_volume_postmarket"],
                         ["2026-12-23T15:30:00+05:30","2026-12-23T15:35:00+05:30"])
        path=self.write("normalized.json",result)
        self.assertEqual(len(dataio.read_candles(path,"NIFTY")),75)
        self.cli("india-scanner","scan.py","orb","--symbols","NIFTY","--bars-json",path,
                 "--as-of",end.isoformat(),"--all")
        raw[-1][-1]=1
        with self.assertRaisesRegex(ValueError,"nonzero-volume post-close"):
            dataio.fyers_candles(payload,"NSE:NIFTY50-INDEX",end)

    def test_fyers_offsession_not_silently_deleted(self):
        t=AT.replace(hour=9,minute=10)
        payload={"s":"ok","candles":[[t.timestamp(),100,103,99,102,0],
                                     [(t+timedelta(minutes=5)).timestamp(),100,103,99,102,0]]}
        with self.assertRaisesRegex(ValueError,"session bar timestamp"):
            dataio.fyers_candles(payload,"NIFTY",AT)

    def test_nse_index_option_extended_session(self):
        sym="NSE:NIFTY26DEC25350PE"
        contract=dict(expiry=EXP,kind="PE",strike=25350)
        start=AT.replace(hour=15,minute=25)
        data={"s":"ok","candles":[[(start+timedelta(minutes=5*i)).timestamp(),100,103,99,102,10] for i in range(4)]}
        full=dataio.fyers_candles(data,sym,start+timedelta(minutes=20),contract=contract)
        self.assertEqual(len(full["rows"]),4)
        cutoff=dataio.fyers_candles(data,sym,start+timedelta(minutes=5),contract=contract)
        self.assertEqual(len(cutoff["rows"]),1)
        self.assertEqual(cutoff["normalization"]["excluded_incomplete_or_future_rows"],3)
        self.assertEqual(len(dataio.read_candles(self.write("extended.json",full),sym,contract=contract)),4)
        data["candles"].append([(start+timedelta(minutes=20)).timestamp(),100,103,99,102,10])
        with self.assertRaisesRegex(ValueError,"session bar timestamp"):
            dataio.fyers_candles(data,sym,start+timedelta(minutes=25),contract=contract)

    def test_nse_index_option_expiry_and_pre_change_close(self):
        sym="NSE:NIFTY26DEC25350PE"
        for day,expiry in [(date(2026,12,23),"2026-12-23"),(date(2026,12,4),EXP)]:
            t=datetime.combine(day,AT.replace(hour=15,minute=30).time(),inlib.IST)
            payload={"s":"ok","candles":[[t.timestamp(),100,103,99,102,10]]}
            with self.assertRaisesRegex(ValueError,"nonzero-volume post-close"):
                dataio.fyers_candles(payload,sym,t+timedelta(minutes=5),contract=dict(expiry=expiry,kind="PE",strike=25350))

    def test_fyers_expired_contract_columns_and_resolution(self):
        sym="NSE:NIFTY26DEC25350PE"
        contract=dict(expiry=EXP,kind="PE",strike=25350)
        raw={"s":"ok","symbol":sym,"resolution":"5",
             "columns":["timestamp","open","high","low","close","volume"],
             "candles":[[(AT-timedelta(minutes=5)).timestamp(),100,103,99,102,10]]}
        self.assertEqual(len(dataio.fyers_candles(raw,sym,AT,contract=contract)["rows"]),1)
        bad=dict(raw,columns=["timestamp","close","high","low","open","volume"])
        with self.assertRaisesRegex(ValueError,"columns mismatch"):
            dataio.fyers_candles(bad,sym,AT,contract=contract)
        with self.assertRaisesRegex(ValueError,"resolution mismatch"):
            dataio.fyers_candles(dict(raw,resolution="15"),sym,AT,contract=contract)
