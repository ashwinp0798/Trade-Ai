"""Offline tests: no network. Run:  python3 -m unittest discover -s tests -v"""
import argparse
import math
import os
import random
import sys
import tempfile
import unittest
from datetime import date, datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for d in ("india-common", "india-options", "india-scanner", "india-plan", "india-timemachine", "india-news"):
    sys.path.insert(0, os.path.join(ROOT, "scripts", d))

os.environ["TRADER_DIR"] = tempfile.mkdtemp()

import inlib  # noqa: E402
import options  # noqa: E402
import scan  # noqa: E402
import plan  # noqa: E402
import timemachine as tm  # noqa: E402
import news  # noqa: E402

IST = inlib.IST


class Calendar(unittest.TestCase):
    def test_nifty_weekly_tuesday_and_monthly(self):
        e = inlib.upcoming_expiries("NIFTY", date(2026, 12, 21), 3)
        self.assertEqual([x["date"] for x in e], [date(2026, 12, 22), date(2026, 12, 29), date(2027, 1, 5)])
        self.assertEqual(e[1]["kind"], "monthly")
        self.assertEqual(e[0]["kind"], "weekly")

    def test_banknifty_monthly_only(self):
        e = inlib.upcoming_expiries("BANKNIFTY", date(2026, 12, 21), 2)
        self.assertEqual([x["date"] for x in e], [date(2026, 12, 29), date(2027, 1, 25)])

    def test_sensex_thursday(self):
        e = inlib.upcoming_expiries("SENSEX", date(2026, 12, 21), 2)
        self.assertEqual([x["date"] for x in e], [date(2026, 12, 24), date(2026, 12, 31)])

    def test_holiday_moves_expiry_back(self):
        # Tue 10 Nov 2026 is a holiday (Diwali-Balipratipada): weekly moves to Mon 9 Nov
        dates = [x["date"] for x in inlib.upcoming_expiries("NIFTY", date(2026, 11, 4), 2)]
        self.assertEqual(dates[0], date(2026, 11, 9))
        # last Tue of Nov 2026 = 24 Nov = holiday (Guru Nanak) -> Mon 23 Nov, still the monthly
        e2 = inlib.upcoming_expiries("BANKNIFTY", date(2026, 11, 10), 1)
        self.assertEqual(e2[0]["date"], date(2026, 11, 23))
        self.assertTrue(e2[0]["shifted"])

    def test_trading_day(self):
        self.assertFalse(inlib.is_trading_day(date(2026, 12, 25)))
        self.assertFalse(inlib.is_trading_day(date(2026, 12, 20)))
        self.assertTrue(inlib.is_trading_day(date(2026, 12, 21)))

    def test_session_state(self):
        self.assertEqual(inlib.session_state(datetime(2026, 12, 21, 10, 0, tzinfo=IST)), "open")
        self.assertIn("close window", inlib.session_state(datetime(2026, 12, 21, 15, 35, tzinfo=IST)))
        self.assertIn("closed", inlib.session_state(datetime(2026, 12, 25, 10, 0, tzinfo=IST)))


class Pricing(unittest.TestCase):
    def test_put_call_parity(self):
        S, K, T, r = 25700.0, 25800.0, 0.02, 0.06
        c = inlib.bs_price(S, K, T, r, 0.0, 0.14, "CE")
        p = inlib.bs_price(S, K, T, r, 0.0, 0.14, "PE")
        self.assertAlmostEqual(c - p, S - K * math.exp(-r * T), places=6)

    def test_implied_vol_roundtrip(self):
        px = inlib.bs_price(25700, 25900, 0.03, 0.06, 0.0, 0.17, "CE")
        iv = inlib.implied_vol(px, 25700, 25900, 0.03, 0.06, 0.0, "CE")
        self.assertAlmostEqual(iv, 0.17, places=4)

    def test_iv_none_below_intrinsic(self):
        self.assertIsNone(inlib.implied_vol(1.0, 25700, 25000, 0.03, 0.06, 0.0, "CE"))

    def test_greeks_signs(self):
        gc = inlib.bs_greeks(25700, 25700, 0.02, 0.06, 0.0, 0.14, "CE")
        gp = inlib.bs_greeks(25700, 25700, 0.02, 0.06, 0.0, 0.14, "PE")
        self.assertTrue(0.4 < gc["delta"] < 0.6)
        self.assertTrue(-0.6 < gp["delta"] < -0.4)
        self.assertLess(gc["theta"], 0)
        self.assertGreater(gc["gamma"], 0)

    def test_expired_is_intrinsic(self):
        self.assertEqual(inlib.bs_price(100, 90, 0, 0.06, 0, 0.2, "CE"), 10)
        self.assertEqual(inlib.bs_price(100, 90, 0, 0.06, 0, 0.2, "PE"), 0)

    def test_years_to_zero_after_expiry(self):
        t = datetime(2026, 12, 22, 16, 0, tzinfo=IST)
        self.assertEqual(inlib.years_to(date(2026, 12, 22), t), 0.0)


class Moneyness(unittest.TestCase):
    def test_labels_call(self):
        spot, step = 25728.55, 50
        self.assertEqual(inlib.moneyness("CE", 25750, spot, step), "ATM")
        self.assertEqual(inlib.moneyness("CE", 25650, spot, step), "ITM2")
        self.assertEqual(inlib.moneyness("CE", 25850, spot, step), "OTM2")

    def test_labels_put_reverse(self):
        spot, step = 25728.55, 50
        self.assertEqual(inlib.moneyness("PE", 25850, spot, step), "ITM2")
        self.assertEqual(inlib.moneyness("PE", 25650, spot, step), "OTM2")

    def test_banknifty_step(self):
        self.assertEqual(inlib.moneyness("CE", 63700, 63909.6, 100), "ITM2")

    def test_infer_step(self):
        ks = [25500 + 50 * i for i in range(10)] + [26000 + 100 * i for i in range(5)]
        self.assertEqual(inlib.infer_step(ks, 25728), 50)


CSV = (',CALLS,,,,,,,,,,PUTS,,,,,,,,,,\n'
       ',OI,CHNG IN OI,VOLUME,IV,LTP,CHNG,BID QTY,BID,ASK,ASK QTY,STRIKE,BID QTY,BID,ASK,ASK QTY,CHNG,LTP,IV,VOLUME,CHNG IN OI,OI\n'
       ',"1,20,000",-500,"3,000",13.5,"95.50",5,75,94.0,95.5,150,25700.00,75,60.0,61.0,150,-3,60.5,13.9,"5,000",900,"2,50,000"\n'
       ',-,-,-,-,-,-,-,-,-,-,25750.00,-,-,-,-,-,-,-,-,-,-\n'
       ',"3,00,000",1000,"9,000",13.0,"69.00",2.5,5,69,70,5,25800.00,5,95,96,5,2,95.5,13.2,"8,000",-100,"1,00,000"\n')


class Chain(unittest.TestCase):
    def test_parse_nse_csv(self):
        rows = options.parse_nse_csv(CSV)
        self.assertEqual([r["strike"] for r in rows], [25700.0, 25750.0, 25800.0])
        self.assertEqual(rows[0]["CE"]["oi"], 120000)
        self.assertEqual(rows[0]["PE"]["ltp"], 60.5)
        self.assertEqual(rows[0]["PE"]["oi"], 250000)
        self.assertIsNone(rows[1]["CE"]["ltp"])
        self.assertEqual(rows[2]["CE"]["chg_oi"], 1000)

    def test_misaligned_csv_is_rejected_not_guessed(self):
        bad = CSV.replace(',"1,20,000",-500,"3,000",13.5,"95.50",5,75,94.0,95.5,150,', ',"1,20,000",-500,"3,000",13.5,"95.50",5,75,94.0,95.5,')
        with self.assertRaises(ValueError):
            options.parse_nse_csv(bad)

    def test_parse_nse_json_any_shape(self):
        j = {"records": {"data": [
            {"strikePrice": 25700, "expiryDate": "22-Dec-2026",
             "CE": {"lastPrice": 95.5, "openInterest": 10, "underlyingValue": 25728.5},
             "PE": {"lastPrice": 60.5, "openInterest": 20, "underlyingValue": 25728.5}},
            {"strikePrice": 25700, "expiryDate": "29-Dec-2026", "CE": {"lastPrice": 1}, "PE": {"lastPrice": 2}}]}}
        rows, spot = options.parse_nse_json(j, date(2026, 12, 22))
        self.assertEqual(len(rows), 1)
        self.assertEqual(spot, 25728.5)
        self.assertEqual(rows[0]["PE"]["oi"], 20)

    def test_model_chain_and_ladder(self):
        now = datetime(2026, 12, 21, 10, 20, tzinfo=IST)
        rows = options.model_chain(25728.55, 50, date(2026, 12, 22), 0.13, 0.0, 12, 0.06, now)
        self.assertEqual(len(rows), 25)
        c = {"index": "NIFTY", "spot": 25728.55, "expiry": "2026-12-22", "source": "model", "step": 50,
             "lot": 65, "rate": 0.06, "rows": rows, "asof": now.isoformat()}
        lad = options.ladder_rows(c, "CE", 3)
        self.assertEqual([r["label"] for r in lad], ["ITM3", "ITM2", "ITM1", "ATM", "OTM1", "OTM2", "OTM3"])
        ltps = [float(r["ltp"]) for r in lad]
        self.assertEqual(ltps, sorted(ltps, reverse=True))     # calls get cheaper going OTM
        lad_p = options.ladder_rows(c, "PE", 3)
        self.assertEqual(lad_p[0]["label"], "ITM3")
        self.assertGreater(float(lad_p[0]["strike"]), float(lad_p[-1]["strike"]))   # put ITM = higher strike

    def test_max_pain(self):
        rows = [{"strike": 100, "CE": {"oi": 10}, "PE": {"oi": 50}},
                {"strike": 110, "CE": {"oi": 40}, "PE": {"oi": 40}},
                {"strike": 120, "CE": {"oi": 50}, "PE": {"oi": 10}}]
        self.assertEqual(options.max_pain(rows), 110)

    def test_payoff_bull_call_spread(self):
        legs = options.parse_legs("BUY CE 25700 130; SELL CE 25900 60")
        lot = 65
        self.assertAlmostEqual(options.payoff_at(legs, 25000, lot), -70 * lot)
        self.assertAlmostEqual(options.payoff_at(legs, 26500, lot), 130 * lot)
        self.assertAlmostEqual(options.payoff_at(legs, 25770, lot), 0, places=6)


def ns(**kw):
    base = dict(index="NIFTY", kind="CE", side="buy", strike=25800.0, expiry="2026-12-22", spot=25728.0,
                entry=48.0, stop=36.0, stop_pct=30.0, target=None, rr=2.0, lot=None, step=None, max_lots=None,
                now=None, commit=False)
    base.update(kw)
    return argparse.Namespace(**base)


T_OK = datetime(2026, 12, 21, 10, 20, tzinfo=IST)


class Planner(unittest.TestCase):
    def setUp(self):
        import shutil
        shutil.rmtree(os.path.join(os.environ["TRADER_DIR"], "state"), ignore_errors=True)

    def test_pass_and_sizing(self):
        r = plan.evaluate(ns(), T_OK)
        self.assertEqual(r["verdict"], "PASS")
        self.assertEqual(r["lot"], 65)
        self.assertEqual(r["lots"], 1)                     # Rs 780 risk/lot + charges < Rs 1000
        self.assertAlmostEqual(r["target"], 72.0)
        self.assertLessEqual(r["loss_at_stop"], 1000)

    def test_block_stop_above_entry(self):
        r = plan.evaluate(ns(stop=50.0), T_OK)
        self.assertEqual(r["verdict"], "BLOCK")

    def test_block_one_lot_too_risky(self):
        r = plan.evaluate(ns(index="BANKNIFTY", entry=300.0, stop=240.0, strike=None, spot=None, expiry=None), T_OK)
        self.assertEqual(r["verdict"], "BLOCK")
        self.assertTrue(any("1 lot" in b for b in r["blocks"]))

    def test_block_outside_entry_window(self):
        early = datetime(2026, 12, 21, 9, 20, tzinfo=IST)
        late = datetime(2026, 12, 21, 14, 45, tzinfo=IST)
        self.assertEqual(plan.evaluate(ns(), early)["verdict"], "BLOCK")
        self.assertEqual(plan.evaluate(ns(), late)["verdict"], "BLOCK")

    def test_block_holiday(self):
        r = plan.evaluate(ns(), datetime(2026, 12, 25, 10, 20, tzinfo=IST))
        self.assertTrue(any("closed" in b for b in r["blocks"]))

    def test_block_sell_side(self):
        self.assertEqual(plan.evaluate(ns(side="sell"), T_OK)["verdict"], "BLOCK")

    def test_block_low_reward_risk(self):
        r = plan.evaluate(ns(target=55.0), T_OK)
        self.assertTrue(any("reward:risk" in b for b in r["blocks"]))

    def test_expiry_day_warning(self):
        r = plan.evaluate(ns(expiry="2026-12-21"), T_OK)
        self.assertTrue(any("EXPIRY DAY" in w for w in r["warns"]))

    def test_stock_option_physical_settlement_warning(self):
        r = plan.evaluate(ns(index="RELIANCE", lot=500, strike=1500.0, spot=1490.0, step=10.0,
                             allow_lot_override=True, lot_source="synthetic test fixture"), T_OK)
        self.assertTrue(any("PHYSICALLY" in w for w in r["warns"]))

    def test_unknown_lot_blocks(self):
        r = plan.evaluate(ns(index="SOMESTOCK"), T_OK)
        self.assertEqual(r["verdict"], "BLOCK")

    def test_trade_limit(self):
        inlib.jsave(inlib.tpath("state", "day.json"),
                    {"date": "2026-12-21", "trades": 3, "realised": 0.0, "open": []})
        self.assertEqual(plan.evaluate(ns(), T_OK)["verdict"], "BLOCK")

    def test_daily_loss_limit(self):
        inlib.jsave(inlib.tpath("state", "day.json"),
                    {"date": "2026-12-21", "trades": 1, "realised": -1500.0, "open": []})
        r = plan.evaluate(ns(), T_OK)
        self.assertTrue(any("daily limit" in b for b in r["blocks"]))

    def test_charges_positive_and_sane(self):
        c = inlib.charges(3120, 2340)
        self.assertTrue(40 < c < 120)


class Simulator(unittest.TestCase):
    def params(self, **kw):
        now = datetime(2026, 12, 21, 10, 20, tzinfo=IST)
        T = inlib.years_to(date(2026, 12, 22), now)
        iv = inlib.implied_vol(48.0, 25728.0, 25800.0, T, 0.06, 0.0, "CE")
        p = {"spot": 25728.0, "strike": 25800.0, "kind": "CE", "expiry": date(2026, 12, 22), "entry": 48.0,
             "stop": 36.0, "target": 72.0, "iv": iv, "rate": 0.06}
        p.update(kw)
        return now, p

    def test_deterministic_and_probabilities_sum(self):
        now, p = self.params()
        pool = tm.synthetic_returns(0.13, days=30)
        slots = tm.slots_between(now, inlib.parse_hhmm("15:15"))
        a = tm.summarize(tm.monte_carlo(pool, slots, now, p, 500, 3), p, 65)
        b = tm.summarize(tm.monte_carlo(pool, slots, now, p, 500, 3), p, 65)
        self.assertEqual(a, b)
        self.assertAlmostEqual(a["p_target"] + a["p_stop"] + a["p_flat"], 1.0)

    def test_nearer_target_hit_more_often(self):
        now, p1 = self.params(target=72.0)
        _, p2 = self.params(target=56.0)
        pool = tm.synthetic_returns(0.13, days=30)
        slots = tm.slots_between(now, inlib.parse_hhmm("15:15"))
        a = tm.summarize(tm.monte_carlo(pool, slots, now, p1, 1500, 5), p1, 65)
        b = tm.summarize(tm.monte_carlo(pool, slots, now, p2, 1500, 5), p2, 65)
        self.assertGreater(b["p_target"], a["p_target"])

    def test_zero_movement_decays(self):
        now, p = self.params(stop=0.01, target=1e9)
        slots = tm.slots_between(now, inlib.parse_hhmm("15:15"))
        o, prem, n = tm.run_path([0.0] * len(slots), slots, now, p)
        self.assertEqual(o, "flat")
        self.assertLess(prem, p["entry"])                 # pure time decay

    def test_slots_round_up_to_grid(self):
        now = datetime(2026, 12, 21, 10, 22, tzinfo=IST)
        s = tm.slots_between(now, inlib.parse_hhmm("10:40"))
        self.assertEqual(s, [10 * 60 + 25, 10 * 60 + 30, 10 * 60 + 35])

    def test_returns_by_slot_and_replay(self):
        bars, price = [], 25000.0
        rng = random.Random(1)
        for d in range(5):
            t = datetime(2026, 12, 7 + d, 9, 15, tzinfo=IST)
            while t.time() < inlib.parse_hhmm("15:30"):
                nxt = price * math.exp(rng.gauss(0, 0.0005))
                bars.append({"t": t, "o": price, "h": max(price, nxt), "l": min(price, nxt), "c": nxt, "v": 1})
                price = nxt
                t += timedelta(minutes=5)
        pool = tm.returns_by_slot(bars)
        self.assertEqual(len(pool["10:20"]), 5)
        now, p = self.params()
        slots = tm.slots_between(now, inlib.parse_hhmm("15:15"))
        self.assertEqual(len(tm.replay(pool, slots, now, p)), 5)


NEWS_XML = """<?xml version="1.0"?><rss><channel>
<item><title>RBI MPC holds repo rate; Nifty gains</title><link>http://x/1</link>
<pubDate>Mon, 21 Dec 2026 04:30:00 GMT</pubDate><source>ET</source></item>
<item><title>Infosys Q3 results: net profit rises</title><link>http://x/2</link>
<pubDate>Mon, 21 Dec 2026 05:00:00 GMT</pubDate><source>Mint</source></item></channel></rss>"""


class News(unittest.TestCase):
    def test_parse_and_ist(self):
        items = news.parse_rss(NEWS_XML)
        self.assertEqual(len(items), 2)
        self.assertEqual(items[0]["when"].strftime("%H:%M"), "10:00")      # 04:30 GMT = 10:00 IST

    def test_tags(self):
        self.assertIn("rbi", news.tag("RBI MPC holds repo rate"))
        self.assertIn("results", news.tag("Infosys Q3 results: net profit rises"))
        self.assertIn("regulatory", news.tag("USFDA issues CRL for Abatacept"))
        self.assertIn("halt/ban", news.tag("Stock enters F&O ban period"))
        self.assertIn("global", news.tag("Wall Street slips as Fed signals"))
        self.assertEqual(news.tag("Weather is nice"), [])


def bars_from_closes(closes, vol=100, start=date(2026, 1, 1)):
    out = []
    for i, c in enumerate(closes):
        d = start + timedelta(days=i)
        out.append({"t": datetime(d.year, d.month, d.day, 15, 30, tzinfo=IST), "o": c, "h": c * 1.005,
                    "l": c * 0.995, "c": c, "v": vol})
    return out


class Scanner(unittest.TestCase):
    def test_rsi_extremes(self):
        up = [100 + i for i in range(30)]
        down = [200 - i for i in range(30)]
        self.assertEqual(scan.rsi(up), 100.0)
        self.assertLess(scan.rsi(down), 5)

    def test_breakout20(self):
        closes = [100.0] * 30 + [110.0]
        setups, m = scan.daily_setups(bars_from_closes(closes))
        self.assertIn("breakout20", setups)
        self.assertAlmostEqual(m["chg_pct"], 10.0)

    def test_oversold(self):
        setups, _ = scan.daily_setups(bars_from_closes([200 - 2 * i for i in range(30)]))
        self.assertIn("oversold", setups)

    def test_too_little_data(self):
        self.assertIsNone(scan.daily_setups(bars_from_closes([100] * 10)))

    def _orb_bars(self, closes_after):
        base = datetime(2026, 12, 21, 9, 15, tzinfo=IST)
        bars = []
        px = [(100, 101, 99.5, 100.5), (100.5, 101.2, 100, 101.0), (101.0, 101.5, 100.2, 101.0)]
        for i, (o, h, l, c) in enumerate(px):
            bars.append({"t": base + timedelta(minutes=5 * i), "o": o, "h": h, "l": l, "c": c, "v": 1})
        for j, c in enumerate(closes_after):
            bars.append({"t": base + timedelta(minutes=15 + 5 * j), "o": c, "h": c + .1, "l": c - .1, "c": c, "v": 1})
        return bars

    def test_orb_long_trigger_uses_close(self):
        r = scan.orb_status(self._orb_bars([101.3, 101.6]))          # 101.3 does not close above 101.5
        self.assertEqual(r["state"], "LONG trigger")
        self.assertEqual(r["time"], "09:35")
        self.assertEqual(r["or_high"], 101.5)
        self.assertEqual(r["or_low"], 99.5)

    def test_orb_waiting(self):
        self.assertEqual(scan.orb_status(self._orb_bars([101.0, 100.9]))["state"], "waiting")

    def test_orb_short_trigger_and_at(self):
        bars = self._orb_bars([100.0, 99.0])
        self.assertEqual(scan.orb_status(bars)["state"], "SHORT trigger")
        at = datetime.strptime("09:35", "%H:%M").time()               # only bars started before 09:35 count
        self.assertEqual(scan.orb_status(bars, at)["state"], "waiting")

    def test_range_still_forming(self):
        self.assertEqual(scan.orb_status(self._orb_bars([])[:2])["state"], "range still forming")


class NewScannerFeatures(unittest.TestCase):
    def test_structure_bullish_bearish_sideways(self):
        up = bars_from_closes([100 + i for i in range(60)])
        down = bars_from_closes([200 - i for i in range(60)])
        flat = bars_from_closes([100 + (1 if i % 2 else -1) for i in range(60)])
        self.assertEqual(scan.structure(up), "bullish")
        self.assertEqual(scan.structure(down), "bearish")
        self.assertEqual(scan.structure(flat), "sideways")
        self.assertEqual(scan.structure(up[:10]), "n/a")

    def test_breakdown20_and_short_levels(self):
        setups, m = scan.daily_setups(bars_from_closes([100.0] * 30 + [90.0]))
        self.assertIn("breakdown20", setups)
        lv = m["levels"]
        self.assertEqual(lv["side"], "short")
        self.assertGreater(lv["stop"], lv["entry"])
        self.assertLess(lv["target"], lv["entry"])
        self.assertAlmostEqual((lv["entry"] - lv["target"]) / (lv["stop"] - lv["entry"]), 2.0, places=2)

    def test_long_levels_two_r(self):
        setups, m = scan.daily_setups(bars_from_closes([100.0] * 30 + [110.0]))
        lv = m["levels"]
        self.assertEqual(lv["side"], "long")
        self.assertAlmostEqual((lv["target"] - lv["entry"]) / (lv["entry"] - lv["stop"]), 2.0, places=2)

    def test_no_levels_without_direction(self):
        self.assertIsNone(scan.levels_for(["oversold"], 100.0, 2.0))
        self.assertIsNone(scan.levels_for(["breakout20"], 100.0, None))

    def test_orb_levels(self):
        t = Scanner()
        r = scan.orb_status(t._orb_bars([101.6]))
        self.assertEqual(r["stop"], 100.5)                    # midpoint of 99.5 and 101.5
        self.assertAlmostEqual(r["target"], 101.6 + 2 * (101.6 - 100.5), places=2)
        r2 = scan.orb_status(t._orb_bars([99.0]))
        self.assertEqual(r2["stop"], 100.5)
        self.assertLess(r2["target"], r2["price"])


class NewNewsFeatures(unittest.TestCase):
    def test_impact(self):
        self.assertEqual(news.impact(["rbi"]), "HIGH")
        self.assertEqual(news.impact(["crude"]), "MEDIUM")
        self.assertEqual(news.impact([]), "LOW")

    def test_verification_labels_never_say_verified(self):
        self.assertEqual(news.verification("Reliance may acquire stake, sources say", "Mint"), "SPECULATIVE")
        self.assertEqual(news.verification("Reliance posts Q3 profit of Rs 20,000 crore", "Economic Times"), "UNCONFIRMED")
        self.assertEqual(news.verification("RBI keeps repo rate unchanged", "Reserve Bank of India"), "PRIMARY-SOURCE?")
        self.assertNotIn("VERIFIED", {news.verification("x", "y"), news.verification("could rise", "y")})

    def test_month_may_is_not_speculation(self):
        self.assertEqual(news.verification("Results due in May 2026", "Mint"), "UNCONFIRMED")


class DataIntegrity(unittest.TestCase):
    def test_rules_banner_has_date_and_sources(self):
        b = inlib.rules_banner(date(2026, 12, 25))
        self.assertIn("2026-12-21", b)
        self.assertIn("NSE", b)
        self.assertNotIn("STALE", b)

    def test_rules_banner_flags_stale(self):
        self.assertIn("STALE", inlib.rules_banner(date(2027, 3, 1)))

    def test_instruments_have_as_of(self):
        as_of, srcs = inlib.rules_meta()
        self.assertTrue(as_of and srcs)

    def test_chain_labels_cover_every_source(self):
        for k in ("nse", "csv", "model"):
            self.assertIn(k, options.DATA_LABEL)
        self.assertIn("THEORETICAL", options.DATA_LABEL["model"])

    def test_ladder_has_greeks(self):
        now = inlib.now_ist()                       # ladder_rows reads the real clock: price at the same moment
        exp = now.date() + timedelta(days=7)
        rows = options.model_chain(25728.55, 50, exp, 0.13, 0.0, 6, 0.06, now)
        c = {"index": "NIFTY", "spot": 25728.55, "expiry": exp.isoformat(), "source": "model", "step": 50,
             "lot": 65, "rate": 0.06, "rows": rows, "asof": now.isoformat()}
        r = options.ladder_rows(c, "CE", 1)[1]
        self.assertNotEqual(r["gamma"], "-")
        self.assertNotEqual(r["vega"], "-")


class Scenarios(unittest.TestCase):
    def test_grid_monotonic_and_zero_move_now_is_entry(self):
        now = datetime(2026, 12, 21, 10, 20, tzinfo=IST)
        T = inlib.years_to(date(2026, 12, 22), now)
        iv = inlib.implied_vol(48.0, 25728.0, 25800.0, T, 0.06, 0.0, "CE")
        blocks = tm.scenario_grid(25728.0, 25800.0, "CE", date(2026, 12, 22), 48.0, iv, 0.06, now,
                                  inlib.parse_hhmm("15:15"), 65)
        shock, labels, rows = blocks[0]
        self.assertEqual(shock, 0.0)
        self.assertEqual(labels[0], "now")
        prem_now = [float(r["now"].split()[0]) for r in rows]
        self.assertEqual(prem_now, sorted(prem_now))               # calls rise with spot
        zero = [r for r in rows if r["move"] == "+0.00%"][0]
        self.assertAlmostEqual(float(zero["now"].split()[0]), 48.0, places=1)
        self.assertLess(float(zero["flat-by"].split()[0]), 48.0)   # time decay with no move
        lo_iv = [r for r in blocks[1][2] if r["move"] == "+0.00%"][0]
        self.assertLess(float(lo_iv["now"].split()[0]), 48.0)      # IV down hurts a long option


if __name__ == "__main__":
    unittest.main()
