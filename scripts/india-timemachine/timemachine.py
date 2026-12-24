#!/usr/bin/env python3
"""Time Machine for Indian index/stock option BUYS.

Takes a plan (contract, entry premium, stop, target), rebuilds the rest of the session
10,000 times by drawing 5-minute returns of the underlying from its own recent bars at the
same time of day, reprices the option with Black-Scholes at every bar (time decay included),
and reports the odds of target first, stop first, or neither by your flat-by time. It also
replays every past session's actual path the same way. A simulation, not a prediction.
Standard library only. Never places an order."""
import argparse
import math
import os
import random
import sys
from datetime import datetime, timedelta, time as dtime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import (IST, rules_banner, bs_price, config, implied_vol, instrument, jload, mean, now_ist,  # noqa: E402
                   parse_hhmm, percentile, years_to, yahoo_bars, read_bars_csv, jsave, tpath)

from dataio import as_of, timestamp, completed, read_candles, load_envelope, envelope, symbol, INTRADAY
from option_replay import replay_option

BAR_MIN = 5


def slot_key(t):
    return t.strftime("%H:%M")


def returns_by_slot(bars):
    """{ 'HH:MM': {date: log-return of that 5-min bar} }. First bar of a day = open to close."""
    days = {}
    for b in bars:
        days.setdefault(b["t"].date(), []).append(b)
    out = {}
    for d, bs in days.items():
        bs.sort(key=lambda x: x["t"])
        prev = None
        for b in bs:
            base = b["o"] if prev is None else prev
            if base > 0 and b["c"] > 0:
                out.setdefault(slot_key(b["t"]), {})[d] = math.log(b["c"] / base)
            prev = b["c"]
    return out


def synthetic_returns(vol_annual, days=60, seed=7):
    """Fallback when no bars are available: normal returns at the given annual vol."""
    rng = random.Random(seed)
    sd = vol_annual * math.sqrt(1.0 / (252 * 75))
    out = {}
    t = datetime(2026, 1, 1, 9, 15)
    while t.time() < dtime(15, 30):
        out[slot_key(t)] = {i: rng.gauss(0, sd) for i in range(days)}
        t += timedelta(minutes=BAR_MIN)
    return out


def slots_between(start_dt, end_time):
    """5-minute bar start times from the first bar at/after start_dt up to end_time (exclusive)."""
    m = start_dt.hour * 60 + start_dt.minute
    m = ((m + BAR_MIN - 1) // BAR_MIN) * BAR_MIN
    end = end_time.hour * 60 + end_time.minute
    return [m2 for m2 in range(m, end, BAR_MIN)]


def run_path(rets, slots, now, p):
    """Walk one path of per-slot log-returns. Returns (outcome, exit_premium, bars_held)."""
    S = p["spot"]
    prem = p["entry"]
    for i, (m, r) in enumerate(zip(slots, rets)):
        S *= math.exp(r)
        t = now.replace(hour=m // 60, minute=m % 60, second=0, microsecond=0) + timedelta(minutes=BAR_MIN)
        T = years_to(p["expiry"], t)
        prem = bs_price(S, p["strike"], T, p["rate"], 0.0, p["iv"], p["kind"])
        if prem <= p["stop"]:
            return "stop", prem, i + 1
        if prem >= p["target"]:
            return "target", prem, i + 1
    return "flat", prem, len(slots)


def summarize(results, p, lot):
    n = len(results)
    cnt = {"target": 0, "stop": 0, "flat": 0}
    pnl, rs = [], []
    risk_u = p["entry"] - p["stop"]
    for o, prem, _ in results:
        cnt[o] += 1
        d = prem - p["entry"]
        pnl.append(d * lot)
        rs.append(d / risk_u)
    return {"n": n, "p_target": cnt["target"] / n, "p_stop": cnt["stop"] / n, "p_flat": cnt["flat"] / n,
            "mean_pnl_lot": mean(pnl), "mean_R": mean(rs),
            "p10": percentile(pnl, 10), "p50": percentile(pnl, 50), "p90": percentile(pnl, 90),
            "flat_mean_pnl": mean([(prem - p["entry"]) * lot for o, prem, _ in results if o == "flat"]) if cnt["flat"] else 0.0}


def monte_carlo(pool, slots, now, p, sims, seed):
    rng = random.Random(seed)
    cols = []
    for m in slots:
        vals = list(pool.get("%02d:%02d" % (m // 60, m % 60), {}).values())
        if not vals:
            raise ValueError("no history for slot %02d:%02d" % (m // 60, m % 60))
        cols.append(vals)
    res = []
    for _ in range(sims):
        res.append(run_path([rng.choice(c) for c in cols], slots, now, p))
    return res


def replay(pool, slots, now, p):
    keys = ["%02d:%02d" % (m // 60, m % 60) for m in slots]
    days = None
    for k in keys:
        ds = set(pool.get(k, {}).keys())
        days = ds if days is None else days & ds
    out = []
    for d in sorted(days or []):
        out.append(run_path([pool[k][d] for k in keys], slots, now, p))
    return out


def scenario_grid(spot, strike, kind, expiry, entry, iv, rate, now, flat, lot,
                  moves=(-1.0, -0.5, -0.25, 0.0, 0.25, 0.5, 1.0), iv_shocks=(0.0, -2.0, 2.0)):
    """What-if table: option premium and P&L per lot for a spot move (percent) at three times,
    and for IV shocks in vol points. Pure Black-Scholes repricing, no randomness."""
    flat_dt = now.replace(hour=flat.hour, minute=flat.minute, second=0, microsecond=0)
    times = [("now", now)]
    if now + timedelta(hours=1) < flat_dt:
        times.append(("+1h", now + timedelta(hours=1)))
    times.append(("flat-by", flat_dt))
    blocks = []
    for shock in iv_shocks:
        sig = max(iv + shock / 100.0, 0.01)
        rows = []
        for m in moves:
            row = {"move": "%+.2f%%" % m, "spot": "%.0f" % (spot * (1 + m / 100.0))}
            for label, t in times:
                prem = bs_price(spot * (1 + m / 100.0), strike, years_to(expiry, t), rate, 0.0, sig, kind)
                row[label] = "%6.1f (%+d)" % (prem, round((prem - entry) * lot))
            rows.append(row)
        blocks.append((shock, [t[0] for t in times], rows))
    return blocks


def print_scenarios(blocks):
    print("\nScenario analysis: premium (P&L Rs per lot) if spot moves by X and time passes. Model prices.")
    for shock, labels, rows in blocks:
        print("\n  IV %s" % ("unchanged" if shock == 0 else "%+g vol points" % shock))
        print("  %-8s %-8s " % ("move", "spot") + " ".join("%-18s" % l for l in labels))
        for r in rows:
            print("  %-8s %-8s " % (r["move"], r["spot"]) + " ".join("%-18s" % r[l] for l in labels))


def verdict(mc, hist):
    edge = mc["p_target"] - mc["p_stop"]
    if abs(edge) < 0.05:
        s = "close to a coin flip between target and stop"
    elif edge > 0:
        s = "target is reached first more often than the stop in this model"
    else:
        s = "the stop is hit first more often than the target in this model"
    ev = "average result per lot is %s Rs %.0f BEFORE charges" % ("+" if mc["mean_pnl_lot"] >= 0 else "-",
                                                                   abs(mc["mean_pnl_lot"]))
    return "%s; %s. Add charges and slippage, which this does not." % (s, ev)


def actual_replay(a, cfg):
    at, until = timestamp(a.as_of), timestamp(a.replay_until)
    if until > now_ist():
        raise ValueError("replay cutoff is in the future")
    expiry = datetime.strptime(a.expiry, "%Y-%m-%d").date()
    contract = {"expiry": a.expiry, "kind": a.kind, "strike": a.strike}
    if years_to(expiry, at) <= 0 or until.date() > expiry:
        raise ValueError("invalid replay expiry")
    if until.time() > parse_hhmm(cfg["flat_by"]):
        raise ValueError("replay end exceeds configured flat-by")
    plan = load_envelope(a.risk_plan, "risk_plan") if a.risk_plan else None
    if plan:
        if (timestamp(plan["as_of"]) != at or plan["contract"] != contract
                or plan["symbol"] != symbol(a.index) or plan.get("mode") != "historical"):
            raise ValueError("risk plan identity/as-of mismatch")
        if plan["verdict"] == "BLOCK":
            result = {"status": "RISK_BLOCKED", "executed_pnl": 0.0, "quantity": 0, "risk_approved": False, "broker_execution": False, "hypothetical_pnl": None}
            jsave(tpath("replay.json"), envelope("historical_replay", "risk plan", at,
                                                contract=contract, option_interval=a.option_interval, **result))
            print("RISK_BLOCKED: zero executed P&L; no candle replay performed")
            return
        if plan["verdict"] != "PASS" or any(plan[k] != getattr(a, k) for k in ("entry", "stop", "target", "lot")):
            raise ValueError("risk plan must approve identical inputs")
        lots = plan["approved_lots"]
        if type(lots) is not int or lots <= 0 or plan.get("approved_qty") != lots*a.lot:
            raise ValueError("invalid approved quantity")
        if plan.get("risk_config") != cfg or plan.get("slippage_per_unit") != cfg["slippage_per_unit"]:
            raise ValueError("risk plan and replay configuration mismatch")
    else:
        lots = 1
    if not a.option_bars or not a.option_symbol or not a.lot:
        raise ValueError("explicit option candles, contract symbol and historical lot required")
    bars = read_candles(a.option_bars, a.option_symbol, contract=contract, interval=a.option_interval)
    result = replay_option(bars, at, until, a.entry, a.stop, a.target, a.lot, lots, cfg, interval=a.option_interval)
    result["executed_pnl"] = result["pnl"] if plan else None
    result["hypothetical_pnl"] = result["pnl"]
    result["risk_approved"] = bool(plan)
    result["broker_execution"] = False
    jsave(tpath("replay.json"), envelope("historical_replay", "supplied option OHLCV; modeled fills", at,
                                        contract=contract, option_interval=a.option_interval, replay_until=until.isoformat(), **result))
    print("HISTORICAL OPTION-CANDLE REPLAY (modeled fills, not real execution): %s" % result)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--index", required=True)
    p.add_argument("--kind", choices=["CE", "PE"], required=True)
    p.add_argument("--strike", type=float, required=True)
    p.add_argument("--expiry", required=True, help="YYYY-MM-DD")
    p.add_argument("--spot", type=float, help="underlying now (else Yahoo)")
    p.add_argument("--entry", type=float, required=True); p.add_argument("--stop", type=float, required=True)
    p.add_argument("--target", type=float, required=True)
    p.add_argument("--iv", type=float, help="percent; default = implied from entry premium")
    p.add_argument("--start", help="entry time HH:MM IST (default now)")
    p.add_argument("--flat-by", help="default from config (15:15)")
    p.add_argument("--sims", type=int, default=10000); p.add_argument("--seed", type=int, default=1)
    p.add_argument("--source", choices=["yahoo", "csv", "synthetic"], default="yahoo")
    p.add_argument("--bars-csv", help="user-supplied historical 5-minute OHLCV CSV")
    p.add_argument("--bars-json", help="structured underlying candles")
    p.add_argument("--as-of", help="decision timestamp with explicit offset")
    p.add_argument("--option-bars", help="actual historical option OHLCV CSV or JSON; separate replay mode")
    p.add_argument("--option-interval", choices=INTRADAY, default="5m")
    p.add_argument("--option-symbol", help="exact provider option contract symbol")
    p.add_argument("--replay-until", help="historical cutoff with offset")
    p.add_argument("--risk-plan", help="structured plan JSON from planner")
    p.add_argument("--min-sessions", type=int, default=20, help="minimum diverse historical sessions for model verdict")
    p.add_argument("--vol", type=float, default=0.13, help="synthetic only: annual vol, e.g. 0.13")
    p.add_argument("--lot", type=int)
    p.add_argument("--scenarios", action="store_true", help="also print a spot-move / time / IV what-if grid")
    a = p.parse_args(argv)

    cfg = config()
    if a.option_bars or a.risk_plan or a.replay_until:
        if not a.as_of or not a.replay_until:
            p.error("option replay requires --as-of and --replay-until")
        if a.start:
            p.error("option replay uses --as-of, not --start")
        return actual_replay(a, cfg)
    if a.as_of and a.start:
        p.error("historical simulation uses --as-of instead of --start")
    if a.as_of and a.source == "yahoo":
        p.error("historical simulation requires --source csv or synthetic")
    if a.min_sessions < 2:
        p.error("min-sessions must be at least 2")
    inst = instrument(a.index)
    lot = a.lot if a.as_of else a.lot or inst.get("lot")
    if not isinstance(lot, int) or lot <= 0:
        sys.exit("lot size unknown: pass --lot")
    expiry = datetime.strptime(a.expiry, "%Y-%m-%d").date()
    now = as_of(a.as_of)
    if a.start:
        h, m = a.start.split(":")
        now = now.replace(hour=int(h), minute=int(m), second=0, microsecond=0)
    if years_to(expiry, now) <= 0:
        sys.exit("expired contract at analysis as-of")
    flat = parse_hhmm(a.flat_by or cfg["flat_by"])

    if a.source == "yahoo":
        if not inst.get("yahoo"):
            sys.exit("no Yahoo symbol for %s: use --source synthetic" % inst["name"])
        try:
            bars = yahoo_bars(inst["yahoo"], "5m", "60d")
            if not bars:
                raise ValueError("empty bar history")
        except Exception as e:
            sys.exit("DATA UNAVAILABLE: Yahoo fetch failed: %s. Provide historical CSV or explicitly use synthetic mode." % e)
        bars = completed(bars, now)
        pool = returns_by_slot([b for b in bars if b["t"].date() < now.date()])
        spot = a.spot or bars[-1]["c"]
        src = "%s 5-minute bars, %d sessions" % (inst["yahoo"], len({b["t"].date() for b in bars}))
    elif a.source == "csv":
        if not (a.bars_csv or a.bars_json) or not a.spot:
            sys.exit("--source csv needs --bars-csv FILE and explicit --spot")
        try:
            bars = read_candles(a.bars_csv or a.bars_json, a.index)
            bars = [b for b in completed(bars, now) if b["t"].date() < now.date()]
            if not bars:
                raise ValueError("no completed prior sessions")
            pool = returns_by_slot(bars)
        except (OSError, ValueError) as e:
            sys.exit("DATA UNAVAILABLE: invalid historical candles: %s" % e)
        spot = a.spot
        src = "user %s, %d sessions, %s to %s" % ("JSON" if a.bars_json else "CSV", len({b["t"].date() for b in bars}), bars[0]["t"], bars[-1]["t"])
    else:
        if not a.spot:
            sys.exit("--spot is required with --source synthetic")
        pool, spot = synthetic_returns(a.vol), a.spot
        src = "SYNTHETIC normal returns at %.0f%% annual vol (no real history used)" % (a.vol * 100)

    T0 = years_to(expiry, now)
    iv = a.iv / 100.0 if a.iv else implied_vol(a.entry, spot, a.strike, T0, cfg["rate"], 0.0, a.kind)
    if not iv:
        sys.exit("entry premium %.2f can't be explained by Black-Scholes at spot %.2f: check inputs" % (a.entry, spot))
    prm = {"spot": spot, "strike": a.strike, "kind": a.kind, "expiry": expiry, "entry": a.entry,
           "stop": a.stop, "target": a.target, "iv": iv, "rate": cfg["rate"]}
    slots = slots_between(now, flat)
    if a.sims <= 0 or not (0 < a.stop < a.entry < a.target):
        sys.exit("Require positive simulations and 0 < stop < entry < target")
    if len(slots) < 2:
        sys.exit("less than two 5-minute bars left before %s" % flat.strftime("%H:%M"))

    if a.source == "csv" and any(not pool.get("%02d:%02d" % (m // 60, m % 60)) for m in slots):
        sys.exit("DATA UNAVAILABLE: saved candles lack observations for one or more requested 5-minute slots")
    paths = monte_carlo(pool, slots, now, prm, a.sims, a.seed)
    mc = summarize(paths, prm, lot)
    hs = replay(pool, slots, now, prm)
    keys = ["%02d:%02d" % (m//60, m%60) for m in slots]
    dates = set.intersection(*(set(pool[k]) for k in keys))
    diversity = len({tuple(pool[k][d] for k in keys) for d in dates})
    reliable = len(dates) >= a.min_sessions and diversity >= a.min_sessions and a.source != "synthetic"
    if not reliable:
        print("WARNING: insufficient diverse actual historical sessions (%d complete, %d distinct paths); model frequencies are not usable estimates." % (len(dates), diversity))
    if len(set(paths)) == 1:
        print("WARNING: identical simulated outcomes; do not interpret frequencies as statistical evidence.")
    jsave(tpath("simulation.json"), envelope("simulation", src, now, model_only=True,
                                           sufficient_history=reliable, complete_sessions=len(dates),
                                           distinct_paths=diversity, metrics=mc))

    print("%s %s %g %s   entry %.2f stop %.2f target %.2f   lot %d   IV %.1f%% (held constant)" % (
        inst["name"], a.expiry, a.strike, a.kind, a.entry, a.stop, a.target, lot, iv * 100))
    print("Spot %.2f   from %s to %s IST (%d bars)   data: %s" % (spot, now.strftime("%H:%M"),
                                                               flat.strftime("%H:%M"), len(slots), src))
    print("DATA LABEL: %s" % ("SIMULATED/OFFLINE (synthetic returns, not market history)" if a.source == "synthetic"
                              else (("SNAPSHOT/HISTORICAL user-supplied %s; " % ("JSON" if a.bars_json else "CSV")) if a.source == "csv" else "HISTORICAL underlying bars (Yahoo, unofficial, may lag); ") +
                                   "option prices are THEORETICAL Black-Scholes, not historical option quotes"))
    print("Inputs the tool did not verify: spot (%s), entry premium, stop, target." % (
        "you gave it" if a.spot else "last Yahoo bar"))
    print(rules_banner())
    print("\n%d simulated sessions (seed %d):" % (mc["n"], a.seed))
    print("  target first %5.1f%%   stop first %5.1f%%   neither by flat time %5.1f%%" % (
        mc["p_target"] * 100, mc["p_stop"] * 100, mc["p_flat"] * 100))
    print("  per lot (Rs): mean %+.0f   p10 %+.0f   median %+.0f   p90 %+.0f   mean R %+.2f" % (
        mc["mean_pnl_lot"], mc["p10"], mc["p50"], mc["p90"], mc["mean_R"]))
    if hs:
        h = summarize(hs, prm, lot)
        print("\nReplay of %d %s paths on the analysis-date contract (theoretical):" % (
            h["n"], "SYNTHETIC" if a.source == "synthetic" else "real past sessions'"))
        print("  target first %d   stop first %d   neither %d   (mean per lot Rs %+.0f)" % (
            round(h["p_target"] * h["n"]), round(h["p_stop"] * h["n"]), round(h["p_flat"] * h["n"]),
            h["mean_pnl_lot"]))
    if a.scenarios:
        print_scenarios(scenario_grid(spot, a.strike, a.kind, expiry, a.entry, iv, cfg["rate"], now, flat, lot))
    print("\nVerdict: " + (verdict(mc, None) if reliable else "INSUFFICIENT EVIDENCE / HYPOTHETICAL ONLY"))
    print("These percentages are frequencies in a MODEL based on the stated input source. They are not "
          "probabilities of what will happen and not a guarantee.")
    print("Caveats: IV is held constant (a real IV crush or spike changes everything); no gaps, halts or "
          "news; fills are assumed at the model price; input bars may be incomplete or delayed. Expiry-day contracts "
          "decay fastest. A reality check, not a promise.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: %s" % e)
