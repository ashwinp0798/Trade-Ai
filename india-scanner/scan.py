#!/usr/bin/env python3
"""India chart scanner: daily setups and 15-minute opening-range breakouts on
NSE stocks/indices, from Yahoo Finance bars. Writes trader/watchlist.json.
Standard library only. Never places an order."""
import argparse
import os
import sys
import time
from datetime import datetime, time as dtime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import (DATA, fetch_fno_lots, instrument, jload, jsave, mean, now_ist, table,  # noqa: E402
                   tpath, yahoo_bars)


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
        return [s.upper() for s in symbols]
    if file:
        return [l.strip().upper() for l in open(file) if l.strip() and not l.startswith("#")]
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


def daily_setups(bars):
    """Rules on daily bars. Returns (setups, metrics) or None if too little data."""
    if len(bars) < 25:
        return None
    c = [b["c"] for b in bars]
    h = [b["h"] for b in bars]
    v = [b["v"] for b in bars]
    out = []
    if c[-1] > max(h[-21:-1]):
        out.append("breakout20")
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
    return out, {"close": round(c[-1], 2), "chg_pct": round((c[-1] / c[-2] - 1) * 100, 2),
                 "rsi": round(r_now, 1) if r_now is not None else None,
                 "vol_ratio": round(vr, 2) if vr else None}


def orb_status(bars, at=None, minutes=15):
    """Opening range = first `minutes` of the session (09:15 IST). Long trigger = first completed
    5-minute bar that CLOSES above the range high; short trigger = closes below the low."""
    if not bars:
        return None
    day = bars[-1]["t"].date()
    day_bars = [b for b in bars if b["t"].date() == day]
    start = dtime(9, 15)
    n_or = minutes // 5
    day_bars = [b for b in day_bars if b["t"].time() >= start]
    if len(day_bars) < n_or:
        return {"state": "range still forming"}
    rng, rest = day_bars[:n_or], day_bars[n_or:]
    hi, lo = max(b["h"] for b in rng), min(b["l"] for b in rng)
    if at is not None:
        rest = [b for b in rest if b["t"].time() < at]   # bar start before `at` = bar completed by `at`+0
    res = {"day": day.isoformat(), "or_high": round(hi, 2), "or_low": round(lo, 2), "state": "waiting",
           "last": round((rest[-1] if rest else rng[-1])["c"], 2)}
    for b in rest:
        if b["c"] > hi:
            res.update(state="LONG trigger", time=b["t"].strftime("%H:%M"), price=round(b["c"], 2),
                       over_pct=round((b["c"] / hi - 1) * 100, 2))
            return res
        if b["c"] < lo:
            res.update(state="SHORT trigger", time=b["t"].strftime("%H:%M"), price=round(b["c"], 2),
                       over_pct=round((b["c"] / lo - 1) * 100, 2))
            return res
    return res


def cmd_universe(a):
    if a.name == "fno":
        lots = fetch_fno_lots()
        jsave(tpath("state", "fno_lots.json"), lots)
        print("saved %d F&O underlyings with lot sizes -> %s" % (len(lots), tpath("state", "fno_lots.json")))
    else:
        u = load_universe(a.name)
        print("%s (%d): %s" % (a.name, len(u), " ".join(u)))
        print("This list is a snapshot: verify index membership before relying on it.")


def _each(symbols, fn, sleep):
    rows = []
    for s in symbols:
        try:
            r = fn(s)
            if r:
                rows.append(r)
        except Exception as e:  # noqa: BLE001
            print("  skip %s: %s" % (s, e), file=sys.stderr)
        time.sleep(sleep)
    return rows


def cmd_daily(a):
    syms = load_universe(a.universe, a.symbols, a.file)

    def one(s):
        r = daily_setups(yahoo_bars(to_yahoo(s), "1d", "6mo"))
        if not r or (not r[0] and not a.all):
            return None
        d = {"symbol": s, "setups": ",".join(r[0]) or "-", "n": len(r[0])}
        d.update(r[1])
        return d

    rows = sorted(_each(syms, one, a.sleep), key=lambda r: (-r["n"], r["symbol"]))
    jsave(tpath("watchlist.json"), {"asof": now_ist().isoformat(timespec="seconds"), "kind": "daily",
                                    "items": rows})
    print("%d of %d symbols have a setup -> %s" % (len(rows), len(syms), tpath("watchlist.json")))
    print(table(rows, [("symbol", "symbol", 12, "l"), ("setups", "setups", 28, "l"), ("close", "close", 10, "r"),
                       ("chg%", "chg_pct", 6, "r"), ("RSI", "rsi", 5, "r"), ("vol x", "vol_ratio", 6, "r")]))
    print("Daily bars from Yahoo (unofficial, can lag). Setups are leads to look at, not signals to act on.")


def cmd_orb(a):
    syms = load_universe(a.universe, a.symbols, a.file)
    at = datetime.strptime(a.at, "%H:%M").time() if a.at else None

    def one(s):
        r = orb_status(yahoo_bars(to_yahoo(s), "5m", "5d"), at, a.minutes)
        if not r:
            return None
        if r["state"] in ("waiting", "range still forming") and not a.all:
            return None
        r["symbol"] = s
        return r

    rows = _each(syms, one, a.sleep)
    for r in rows:
        r.setdefault("time", "-"); r.setdefault("price", "-"); r.setdefault("over_pct", "-")
        r.setdefault("or_high", "-"); r.setdefault("or_low", "-")
    jsave(tpath("watchlist.json"), {"asof": now_ist().isoformat(timespec="seconds"), "kind": "orb",
                                    "items": rows})
    print("%d triggers -> %s" % (len(rows), tpath("watchlist.json")))
    print(table(rows, [("symbol", "symbol", 12, "l"), ("state", "state", 14, "l"), ("OR high", "or_high", 9, "r"),
                       ("OR low", "or_low", 9, "r"), ("time", "time", 5, "r"), ("price", "price", 9, "r"),
                       ("beyond%", "over_pct", 8, "r")]))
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
        if n == "orb":
            s.add_argument("--at", help="evaluate as of HH:MM IST"); s.add_argument("--minutes", type=int, default=15)
        s.set_defaults(f=f)
    a = p.parse_args(argv)
    a.f(a)


if __name__ == "__main__":
    main()
