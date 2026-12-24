"""Isolated, fully synthetic cross-plugin workflow tests; no broker or network access."""
import json
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts' / 'india-common'))
from dataio import envelope
from inlib import IST

AT = datetime(2026, 12, 23, 10, 0, tzinfo=IST)


class UnifiedWorkflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.d = Path(self.tmp.name)
        first = AT.replace(hour=9, minute=15)
        underlying = [self.bar(first + timedelta(minutes=5*i)) for i in range(9)]
        underlying[3].update(high=105, close=104)
        self.put('underlying.json', self.bars('NIFTY', underlying, AT))
        self.put('news.json', envelope('news', 'SYNTHETIC QA', AT,
                 items=[dict(title='Test historical headline', source='SYNTHETIC',
                             link='https://example.invalid/test',
                             published_at=(AT-timedelta(hours=1)).isoformat())]))
        self.put('chain.json', envelope('option_chain', 'SYNTHETIC QA', AT,
                 symbol='NIFTY', expiry='2026-12-29', spot=25000,
                 rows=[{'strike':25000, 'CE':{'ltp':48}, 'PE':{'ltp':50}}]))
        self.put('option.json', self.bars('NSE:TESTCE',
                 [self.bar(AT, 48, 75, 35, 55, 'NSE:TESTCE')], AT+timedelta(minutes=5),
                 contract={'expiry':'2026-12-29', 'kind':'CE', 'strike':25000}))
        self.put('config.json', {})  # Never overrides default risk limits.
        self.req = dict(mode='historical', symbol='NIFTY', as_of=AT.isoformat(),
                        underlying_candles='underlying.json', news='news.json', chain='chain.json',
                        lot=65, strike=25000, stop=36, target=72,
                        option_candles='option.json', option_symbol='NSE:TESTCE',
                        replay_until=(AT+timedelta(minutes=5)).isoformat())

    @staticmethod
    def bar(t, o=100, h=102, l=99, c=101, sym='NIFTY'):
        return dict(symbol=sym, timestamp=t.isoformat(), open=o, high=h,
                    low=l, close=c, volume=10)

    @staticmethod
    def bars(sym, rows, at, contract=None):
        return envelope('candles', 'SYNTHETIC QA', at, symbol=sym, interval='5m',
                        timestamp_kind='bar_start', contract=contract, rows=rows)

    def put(self, name, obj):
        (self.d / name).write_text(json.dumps(obj), encoding='utf-8')

    def check(self, expected):
        self.put('request.json', self.req)
        result = subprocess.run([sys.executable, str(ROOT / 'tools' / 'workflow.py'),
                                 str(self.d / 'request.json'), '--config', str(self.d / 'config.json'),
                                 '--output', str(self.d / 'run')], cwd=ROOT,
                                capture_output=True, text=True, timeout=45)
        self.assertEqual(result.returncode, 0, result.stderr)
        report = json.loads((self.d / 'run' / 'report.json').read_text())
        self.assertEqual(report['status'], expected, report)
        self.assertIs(report['broker_execution'], False)
        return report

    def test_all_five_plugins_synthetic_replay(self):
        report = self.check('REPLAY_COMPLETE')
        self.assertEqual([i['exit_code'] for i in report['stages']], [0]*5)
        self.assertLess(report['executed_pnl'], 0)

    def test_all_five_plugins_multitimeframe_synthetic_replay(self):
        first = AT.replace(hour=9, minute=15)
        under = [self.bar(first+timedelta(minutes=i)) for i in range(45)]
        under[16].update(high=105,close=104)
        u=self.bars("NIFTY",under,AT); u["interval"]="1m"; self.put("underlying.json",u)
        o=self.bars("NSE:TESTCE",[self.bar(AT,48,75,35,55,"NSE:TESTCE")],AT+timedelta(minutes=1),
                    contract={"expiry":"2026-12-29","kind":"CE","strike":25000})
        o["interval"]="1m"; self.put("option.json",o)
        self.req.update(scanner_interval="1m",opening_range_minutes=15,option_interval="1m",replay_until=(AT+timedelta(minutes=1)).isoformat())
        report=self.check("REPLAY_COMPLETE")
        self.assertEqual(report["stages"][-1]["result"]["option_interval"],"1m")

    def test_risk_gate_no_order_or_replay(self):
        self.req.update(stop=10, target=124)
        report = self.check('RISK_BLOCKED')
        self.assertEqual(report['executed_pnl'], 0)
        self.assertEqual(len(report['stages']), 4)
        self.assertEqual(report['stages'][-1]['result']['approved_qty'], 0)

    def test_lot_mismatch_blocks_workflow_before_replay(self):
        self.req["lot"] = 1
        report = self.check("RISK_BLOCKED")
        self.assertEqual(report["executed_pnl"], 0)
        self.assertEqual(len(report["stages"]), 4)
        plan = report["stages"][-1]["result"]
        self.assertEqual(plan["approved_qty"], 0)
        self.assertEqual(plan["lot_validation"]["reference_lot"], 65)
        self.assertEqual(plan["lot_validation"]["requested_lot"], 1)

    def test_explicit_historical_lot_override_handoff(self):
        self.req.update(lot=60, allow_lot_override=True, lot_source="synthetic contract fixture")
        report = self.check("REPLAY_COMPLETE")
        plan = report["stages"][3]["result"]
        self.assertEqual(plan["lot_validation"]["status"], "explicit_override")
        self.assertEqual(plan["approved_qty"], 60)
        self.assertLessEqual(plan["loss_at_stop"], 1000)

    def test_missing_news_fails_closed(self):
        self.req['news'] = 'absent.json'
        report = self.check('NEWS_UNAVAILABLE')
        self.assertEqual(len(report['stages']), 2)

    def test_future_news_snapshot_fails_closed(self):
        future = envelope('news', 'SYNTHETIC QA', AT+timedelta(minutes=30),
                          items=[dict(title='Earlier headline', source='SYNTHETIC',
                                      link='https://example.invalid/test',
                                      published_at=(AT-timedelta(hours=1)).isoformat())])
        self.put('news.json', future)
        report = self.check('NEWS_UNAVAILABLE')
        self.assertEqual(report['stages'][-1]['exit_code'], 1)

    def test_stale_option_chain_fails_closed(self):
        self.put('chain.json', envelope('option_chain', 'SYNTHETIC QA', AT-timedelta(minutes=6),
                 symbol='NIFTY', expiry='2026-12-29', spot=25000,
                 rows=[{'strike':25000, 'CE':{'ltp':48}, 'PE':{'ltp':50}}]))
        self.check('CHAIN_UNAVAILABLE_OR_STALE')

    def test_no_signal_stops_before_news(self):
        first = AT.replace(hour=9, minute=15)
        self.put('underlying.json', self.bars('NIFTY',
                 [self.bar(first+timedelta(minutes=5*i)) for i in range(9)], AT))
        report = self.check('NO_SIGNAL')
        self.assertEqual(len(report['stages']), 1)
        watchlist = report['stages'][0]['result']
        self.assertEqual(watchlist['items'], [])
        self.assertEqual(watchlist['evaluated_bars'][0]['bar_end'], AT.isoformat())

    def test_option_replay_data_missing_does_not_invent_trade(self):
        self.req['option_candles'] = 'absent.json'
        report = self.check('REPLAY_UNAVAILABLE')
        self.assertNotIn('executed_pnl', report)
