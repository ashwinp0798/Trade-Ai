#!/usr/bin/env python3
"""India chart scanner: daily setups and 15-minute opening-range breakouts on
NSE stocks/indices, from Yahoo Finance bars. Writes trader/watchlist.json.
Standard library only. Never places an order."""
import argparse
import os
import sys
import time
from datetime import datetime, time as dtime, timedelta

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import (DATA, fetch_fno_lots, instrument, jload, jsave, mean, now_ist, table,  # noqa: E402
                   tpath, yahoo_bars, read_bars_csv, prepare_run)

from dataio import as_of, completed, bar_end, symbol, read_candles, envelope, INTRADAY, CALENDAR, interval_delta


def to_yahoo(sym):
    s = sym.upper()
    if s.startswith("^") or s.endswith(".NS") or s.endswith(".BO"):
        return s
    inst = instrument(s)
    if inst["is_index"] and inst.get("yahoo"):
        return inst["yahoo"]
    return s + ".NS"


def load_universe(name, symbols=None, file=None):
    if symbols:
        return [symbol(s) for s in symbols]
    if file:
        return [l.strip().upper() for l in open(file, encoding="utf-8") if l.strip() and not l.startswith("#")]
    if name == "fno":
        lots = jload(tpath("state", "fno_lots.json"))
        if not lots:
            sys.exit("run `scan.py universe fno` first (downloads NSE's F&O list)")
        return sorted(k for k in lots if k not in ("NIFTY", "BANKNIFTY", "FINNIFTY", "MIDCPNIFTY",
                                                   "NIFTYNXT50"))
    u = jload(os.path.join(DATA, "universe.json"), {})
    if name not in u or name.startswith("_"):
        sys.exit("unknown universe %r (nifty50, banknifty, fno) or use --symbols/--file" % name)
    return u[name]


def sma(xs, n):
    return mean(xs[-n:]) if len(xs) >= n else None


def rsi(closes, n=14):
    if len(closes) < n + 1:
        return None
    gains = losses = 0.0
    for i in range(1, n + 1):
        d = closes[i] - closes[i - 1]
        gains += max(d, 0)
        losses += max(-d, 0)
    ag, al = gains / n, losses / n
    for i in range(n + 1, len(closes)):
        d = closes[i] - closes[i - 1]
        ag = (ag * (n - 1) + max(d, 0)) / n
        al = (al * (n - 1) + max(-d, 0)) / n
    if al == 0:
        return 100.0
    return 100.0 - 100.0 / (1.0 + ag / al)


def atr(bars, n=14):
    trs = []
    for i in range(1, len(bars)):
        h, l, pc = bars[i]["h"], bars[i]["l"], bars[i - 1]["c"]
        trs.append(max(h - l, abs(h - pc), abs(l - pc)))
    return mean(trs[-n:]) if len(trs) >= n else None


def structure(bars):
    """bullish / bearish / sideways from the last 20 sessions: compare the latest 10 sessions' swing
    high and low with the 10 before, and price against the 20-day (and 50-day when available) average."""
    if len(bars) < 25:
        return "n/a"
    c = [b["c"] for b in bars]
    s20 = sma(c, 20)
    s50 = sma(c, 50)
    h1, h0 = max(b["h"] for b in bars[-10:]), max(b["h"] for b in bars[-20:-10])
    l1, l0 = min(b["l"] for b in bars[-10:]), min(b["l"] for b in bars[-20:-10])
    above = c[-1] > s20
    if h1 > h0 and l1 > l0 and above and (s50 is None or s20 > s50):
        return "bullish"
    if h1 < h0 and l1 < l0 and not above and (s50 is None or s20 < s50):
        return "bearish"
    return "sideways"


LONG_SETUPS = ("breakout20", "reclaim20", "oversold-bounce")


def levels_for(setups, close, atr_v):
    """ILLUSTRATIVE entry/stop/target from the rule, not a recommendation: entry at the last close,
    stop 1.5 x ATR14 away, target 2R."""
    if not atr_v or not setups:
        return None
    if "breakdown20" in setups:
        side = "short"
    elif any(x in setups for x in LONG_SETUPS):
        side = "long"
    else:
        return None
    risk = 1.5 * atr_v
    if side == "long":
        stop, target = close - risk, close + 2 * risk
    else:
        stop, target = close + risk, close - 2 * risk
    return {"side": side, "entry": round(close, 2), "stop": round(stop, 2), "target": round(target, 2), "rr": 2.0}


def daily_setups(bars):
    """Rules on daily bars. Returns (setups, metrics) or None if too little data."""
    if len(bars) < 25:
        return None
    c = [b["c"] for b in bars]
    h = [b["h"] for b in bars]
    lo = [b["l"] for b in bars]
    v = [b["v"] for b in bars]
    out = []
    if c[-1] > max(h[-21:-1]):
        out.append("breakout20")
    if c[-1] < min(lo[-21:-1]):
        out.append("breakdown20")
    s_now, s_prev = sma(c, 20), sma(c[:-1], 20)
    if s_now and s_prev and c[-2] < s_prev and c[-1] > s_now:
        out.append("reclaim20")
    r_now, r_prev = rsi(c), rsi(c[:-1])
    if r_now is not None and r_now < 30:
        out.append("oversold")
    if r_prev is not None and r_prev < 30 and c[-1] > c[-2]:
        out.append("oversold-bounce")
    avg_v = mean(v[-21:-1])
    vr = v[-1] / avg_v if avg_v else None
    lv = levels_for(out, c[-1], atr(bars))
    m = {"close": round(c[-1], 2), "chg_pct": round((c[-1] / c[-2] - 1) * 100, 2),
         "rsi": round(r_now, 1) if r_now is not None else None,
         "vol_ratio": round(vr, 2) if vr else None, "structure": structure(bars), "levels": lv}
    return out, m


def orb_status(bars, at=None, minutes=15, interval="5m"):
    """Opening range = first `minutes` of the session (09:15 IST). Long trigger = first completed
    completed interval bar that CLOSES above the range high; short trigger = closes below the low."""
    if not bars:
        return None
    day = bars[-1]["t"].date()
    day_bars = [b for b in bars if b["t"].date() == day]
    start = dtime(9, 15)
    step = interval_delta(interval)
    n_or = timedelta(minutes=minutes) // step
    if minutes <= 0 or timedelta(minutes=minutes) % step or minutes >= 375:
        raise ValueError("opening range must be a positive multiple of the selected interval")
    day_bars = [b for b in day_bars if start <= b["t"].time() < dtime(15, 30)]
    if at is not None:
        cutoff = datetime.combine(day, at, day_bars[0]["t"].tzinfo) if day_bars else None
        day_bars = completed(day_bars, cutoff, interval=interval) if cutoff else []
    opening = datetime.combine(day, start, bars[-1]["t"].tzinfo)
    if any(b["t"] != opening + i*step for i,b in enumerate(day_bars)):
        raise ValueError("missing or misaligned opening/session candle")
    if len(day_bars) < n_or:
        return {"state": "range still forming"}
    rng, rest = day_bars[:n_or], day_bars[n_or:]
    hi, lo = max(b["h"] for b in rng), min(b["l"] for b in rng)
    res = {"day": day.isoformat(), "or_high": round(hi, 2), "or_low": round(lo, 2), "state": "waiting",
           "last": round((rest[-1] if rest else rng[-1])["c"], 2)}
    for b in rest:
        if b["c"] > hi:
            mid = (hi + lo) / 2.0
            res.update(state="LONG trigger", time=b["t"].strftime("%H:%M"), signal_at=bar_end(b, interval=interval).isoformat(), price=round(b["c"], 2),
                       over_pct=round((b["c"] / hi - 1) * 100, 2),
                       stop=round(mid, 2), target=round(b["c"] + 2 * (b["c"] - mid), 2))
            return res
        if b["c"] < lo:
            mid = (hi + lo) / 2.0
            res.update(state="SHORT trigger", time=b["t"].strftime("%H:%M"), signal_at=bar_end(b, interval=interval).isoformat(), price=round(b["c"], 2),
                       over_pct=round((b["c"] / lo - 1) * 100, 2),
                       stop=round(mid, 2), target=round(b["c"] - 2 * (mid - b["c"]), 2))
            return res
    return res


def cmd_universe(a):
    if a.name == "fno":
        prepare_run()
        try:
            lots = fetch_fno_lots()
        except Exception as e:
            sys.exit("DATA UNAVAILABLE: NSE F&O list fetch failed: %s" % e)
        if not lots:
            sys.exit("DATA UNAVAILABLE: NSE returned no valid lot sizes")
        jsave(tpath("state", "fno_lots.json"), lots)
        print("saved %d F&O underlyings with lot sizes -> %s" % (len(lots), tpath("state", "fno_lots.json")))
    else:
        u = load_universe(a.name)
        print("%s (%d): %s" % (a.name, len(u), " ".join(u)))
        print("This list is a snapshot: verify index membership before relying on it.")


def _each(symbols, fn, sleep):
    rows, errors = [], []
    for s in symbols:
        try:
            r = fn(s)
            if r:
                rows.append(r)
        except Exception as e:  # noqa: BLE001
            errors.append(s)
            print("  skip %s: %s" % (s, e), file=sys.stderr)
        time.sleep(sleep)
    if errors:
        print("PARTIAL: %d of %d symbols unavailable" % (len(errors), len(symbols)), file=sys.stderr)
    if not symbols or len(errors) == len(symbols):
        sys.exit("DATA UNAVAILABLE: no symbols could be evaluated; watchlist not overwritten")
    return rows, errors


def bar_audit(s, bars, interval):
    """Last completed candle actually available to the scanner, even without a signal."""
    return {"symbol": s, "bar_asof": bars[-1]["t"].isoformat(),
            "bar_end": bar_end(bars[-1], interval=interval).isoformat()}


def print_bar_audit(evaluated):
    for row in evaluated:
        print("%s bar as of %s (completed at %s)" %
              (row["symbol"], row["bar_asof"], row["bar_end"]))


def cmd_daily(a):
    syms = load_universe(a.universe, a.symbols, a.file)
    at = as_of(a.as_of)
    prepare_run(at if a.as_of else None)
    if (a.as_of or a.interval not in ("1d", "5m")) and not (a.bars_csv or a.bars_json):
        sys.exit("historical analysis requires saved candles")

    evaluated = []

    def one(s):
        bars = read_candles(a.bars_csv or a.bars_json, s, interval=a.interval) if (a.bars_csv or a.bars_json) else yahoo_bars(to_yahoo(s), "1d", "6mo")
        bars = completed(bars, at, interval=a.interval)
        r = daily_setups(bars)
        if r is None:
            raise ValueError("insufficient interval bars (need 25)")
        audit = bar_audit(s, bars, a.interval)
        evaluated.append(audit)
        if not r[0] and not a.all:
            return None
        d = {"symbol": s, "setups": ",".join(r[0]) or "-", "n": len(r[0])}
        d.update(r[1])
        d.update(audit)
        lv = d.get("levels") or {}
        d.update(side=lv.get("side", "-"), entry=lv.get("entry", "-"), stop=lv.get("stop", "-"),
                 target=lv.get("target", "-"))
        return d

    rows, errors = _each(syms, one, 0 if (a.bars_csv or a.bars_json) else a.sleep)
    rows.sort(key=lambda r: (-r["n"], r["symbol"]))
    jsave(tpath("watchlist.json"), {"asof": at.isoformat(), "schema": "trade-ai/1", "mode": "historical" if a.as_of else "live", "kind": "daily", "interval": a.interval,
                                    "items": rows, "evaluated_bars": evaluated, "unavailable": errors, "source": "json" if a.bars_json else "csv" if a.bars_csv else "yahoo"}, exclusive=bool(a.as_of))
    print("%d of %d symbols have a setup -> %s" % (sum(r["n"] > 0 for r in rows), len(syms), tpath("watchlist.json")))
    print(table(rows, [("symbol", "symbol", 12, "l"), ("setups", "setups", 28, "l"), ("structure", "structure", 9, "l"),
                       ("close", "close", 10, "r"), ("chg%", "chg_pct", 6, "r"), ("RSI", "rsi", 5, "r"),
                       ("vol x", "vol_ratio", 6, "r"), ("side", "side", 5, "l"), ("entry", "entry", 10, "r"),
                       ("stop", "stop", 10, "r"), ("target", "target", 10, "r")]))
    print("DATA: " + ("SNAPSHOT/HISTORICAL structured JSON (not live)." if a.bars_json else
          "SNAPSHOT/HISTORICAL user-provided CSV (not live)." if a.bars_csv else
          "HISTORICAL daily bars from Yahoo Finance (unofficial, can lag or skip; last bar may be partial)."))
    print_bar_audit(evaluated)
    print("Levels are ILLUSTRATIVE from the rule (entry = last close, stop = 1.5 x ATR14, target = 2R), not a "
          "recommendation. Structure: bullish/bearish/sideways from swing highs/lows and the 20/50-period averages.")
    print("Setups are leads to look at, not signals to act on.")


def cmd_orb(a):
    syms = load_universe(a.universe, a.symbols, a.file)
    at = datetime.strptime(a.at, "%H:%M").time() if a.at else None
    cutoff = as_of(a.as_of)
    prepare_run(cutoff if a.as_of else None)
    if (a.as_of or a.interval not in ("1d", "5m")) and not (a.bars_csv or a.bars_json):
        sys.exit("historical analysis requires saved candles")
    if a.as_of and a.at:
        sys.exit("use --as-of instead of --at for historical analysis")

    evaluated = []

    def one(s):
        bars = read_candles(a.bars_csv or a.bars_json, s, interval=a.interval) if (a.bars_csv or a.bars_json) else yahoo_bars(to_yahoo(s), "5m", "5d")
        bars = completed(bars, cutoff, interval=a.interval)
        if a.as_of or not (a.bars_csv or a.bars_json):
            bars = [b for b in bars if b["t"].date() == cutoff.date()]
        if at and bars:
            bars = completed(bars, datetime.combine(bars[-1]["t"].date(), at, bars[-1]["t"].tzinfo), interval=a.interval)
        # Match the exact current-session candles that orb_status evaluates.
        if bars:
            day = bars[-1]["t"].date()
            bars = [b for b in bars if b["t"].date() == day
                    and dtime(9, 15) <= b["t"].time() < dtime(15, 30)]
        r = orb_status(bars, None, a.minutes, a.interval)
        if not r:
            raise ValueError("no usable intraday bars")
        audit = bar_audit(s, bars, a.interval)
        evaluated.append(audit)
        r.update(audit)
        if r["state"] == "waiting" and not a.all:
            return None
        r["symbol"] = s
        return r

    rows, errors = _each(syms, one, 0 if (a.bars_csv or a.bars_json) else a.sleep)
    for r in rows:
        r.setdefault("time", "-"); r.setdefault("price", "-"); r.setdefault("over_pct", "-")
        r["signal_time"] = r["signal_at"][11:16] if r.get("signal_at") else "-"
        r.setdefault("or_high", "-"); r.setdefault("or_low", "-")
        r.setdefault("stop", "-"); r.setdefault("target", "-")
    jsave(tpath("watchlist.json"), {"asof": cutoff.isoformat(), "schema": "trade-ai/1", "mode": "historical" if a.as_of else "live", "kind": "orb", "interval": a.interval, "opening_range_minutes": a.minutes,
                                    "items": rows, "evaluated_bars": evaluated, "unavailable": errors, "source": "json" if a.bars_json else "csv" if a.bars_csv else "yahoo"}, exclusive=bool(a.as_of))
    print("%d triggers -> %s" % (sum(r["state"] in ("LONG trigger", "SHORT trigger") for r in rows), tpath("watchlist.json")))
    print(table(rows, [("symbol", "symbol", 12, "l"), ("state", "state", 14, "l"), ("OR high", "or_high", 9, "r"),
                       ("OR low", "or_low", 9, "r"), ("bar start", "time", 9, "r"), ("known at", "signal_time", 8, "r"), ("price", "price", 9, "r"),
                       ("beyond%", "over_pct", 8, "r"), ("stop", "stop", 9, "r"), ("target", "target", 9, "r")]))
    print("DATA: " + ("SNAPSHOT/HISTORICAL structured JSON (not live)." if a.bars_json else
          "SNAPSHOT/HISTORICAL user-provided CSV (not live)." if a.bars_csv else
          "HISTORICAL/possibly delayed 5-minute bars from Yahoo Finance; confirm against your broker."))
    print_bar_audit(evaluated)
    print("Stop = opening-range midpoint, target = 2R: illustrative, not a recommendation.")
    print("A SHORT trigger on an index/stock is a bearish read: this pack's planner only sizes BUYING "
          "calls/puts, so you'd look at puts for it.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("universe"); s.add_argument("name", choices=["nifty50", "banknifty", "fno"])
    s.set_defaults(f=cmd_universe)
    for n, f in (("daily", cmd_daily), ("orb", cmd_orb)):
        s = sp.add_parser(n)
        s.add_argument("--universe", default="nifty50"); s.add_argument("--symbols", nargs="*")
        s.add_argument("--file"); s.add_argument("--all", action="store_true")
        s.add_argument("--sleep", type=float, default=0.4)
        inputs = s.add_mutually_exclusive_group()
        inputs.add_argument("--bars-csv", help="offline OHLCV snapshot with symbol and timestamp")
        inputs.add_argument("--bars-json", help="trade-ai/1 candles envelope")
        s.add_argument("--as-of", help="ISO-8601 time with offset; historical saved data only")
        s.add_argument("--interval", choices=INTRADAY if n == "orb" else CALENDAR, default="5m" if n == "orb" else "1d")
        if n == "orb":
            s.add_argument("--at", help="evaluate as of HH:MM IST"); s.add_argument("--minutes", type=int, default=15)
        s.set_defaults(f=f)
    a = p.parse_args(argv)
    try:
        a.f(a)
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: %s" % e)


if __name__ == "__main__":
    main()
