#!/usr/bin/env python3
"""India options tool: expiries, option chain, ITM/ATM/OTM ladder, OI summary,
Black-Scholes calculator and expiry payoff. Reads/writes trader/chain.json.
Standard library only. Never places an order."""
import argparse
import csv
import io
import math
import os
import sys
from datetime import datetime, date, timedelta

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import (IST, DAYNAME, rules_banner, atm_strike, bs_greeks, bs_price, config, implied_vol,  # noqa: E402
                   infer_step, instrument, jload, jsave, moneyness, nse_json, now_ist,
                   round_tick, table, tpath, upcoming_expiries, years_to, yahoo_bars, prepare_run)

from dataio import as_of, timestamp, symbol, number, load_envelope

CHAIN_FILE = lambda: tpath("chain.json")  # noqa: E731

DATA_LABEL = {
    "nse": "LIVE/near-live: fetched from NSE at the 'asof' time (NSE data can lag or be incomplete)",
    "csv": "SNAPSHOT: from a CSV you exported, so its age is whatever the export time was (not known to this tool)",
    "json": "SNAPSHOT: structured option-chain rows supplied by host; coverage may be partial",
    "model": "THEORETICAL: Black-Scholes model prices, NOT market quotes",
}


# ---------- building a chain ----------

def _num(x):
    if x is None:
        return None
    s = str(x).strip().replace(",", "")
    if s in ("", "-", "--", "nan", "None"):
        return None
    try:
        n = float(s)
        return n if math.isfinite(n) else None
    except ValueError:
        return None


def parse_nse_csv(text):
    """NSE's 'Download (.csv)' on the option-chain page: CALLS | STRIKE | PUTS."""
    rows = list(csv.reader(io.StringIO(text)))
    hi = None
    for i, r in enumerate(rows):
        if any(c.strip().upper() == "STRIKE" for c in r):
            hi = i
            break
    if hi is None:
        raise ValueError("no STRIKE column found: is this NSE's option-chain CSV?")
    head = [c.strip().upper() for c in rows[hi]]
    si = head.index("STRIKE")
    names = {"OI": "oi", "CHNG IN OI": "chg_oi", "VOLUME": "vol", "IV": "iv", "LTP": "ltp",
             "CHNG": "chg", "BID QTY": "bidq", "BID": "bid", "ASK": "ask", "ASK QTY": "askq"}
    out = []
    for ln, r in enumerate(rows[hi + 1:], start=hi + 2):
        if not any(c.strip() for c in r):
            continue
        if len(r) > len(head) and not any(c.strip() for c in r[len(head):]):
            r = r[:len(head)]
        if len(r) != len(head):
            raise ValueError("CSV line %d has %d columns, header has %d: the file is misaligned, "
                             "re-download it from NSE" % (ln, len(r), len(head)))
        k = _num(r[si])
        if k is None:
            continue
        ce, pe = {}, {}
        for j, h in enumerate(head[:si]):
            if h in names and j < len(r):
                ce[names[h]] = _num(r[j])
        for j, h in enumerate(head[si + 1:], start=si + 1):
            if h in names and j < len(r):
                pe[names[h]] = _num(r[j])
        out.append({"strike": k, "CE": ce, "PE": pe})
    return out


def _find_rows(obj):
    if isinstance(obj, list):
        if obj and isinstance(obj[0], dict) and "strikePrice" in obj[0]:
            return obj
        for v in obj:
            r = _find_rows(v)
            if r:
                return r
    elif isinstance(obj, dict):
        for v in obj.values():
            r = _find_rows(v)
            if r:
                return r
    return None


def _leg(d):
    if not d:
        return {}
    return {"ltp": d.get("lastPrice"), "oi": d.get("openInterest"),
            "chg_oi": d.get("changeinOpenInterest"), "vol": d.get("totalTradedVolume"),
            "iv": d.get("impliedVolatility"), "bid": d.get("bidprice"), "ask": d.get("askPrice")}


def parse_nse_json(j, expiry):
    rows = _find_rows(j)
    if not rows:
        raise ValueError("no option rows in NSE response")
    want = expiry.strftime("%d-%b-%Y").upper()
    spot = None
    out = []
    for r in rows:
        ed = str(r.get("expiryDate") or r.get("expiryDates") or "").upper()
        if ed and ed != want:
            continue
        for side in ("CE", "PE"):
            if r.get(side) and r[side].get("underlyingValue"):
                spot = r[side]["underlyingValue"]
        out.append({"strike": float(r["strikePrice"]), "CE": _leg(r.get("CE")), "PE": _leg(r.get("PE"))})
    if not out:
        raise ValueError("no rows for expiry %s" % want)
    return out, spot


def model_chain(spot, step, expiry, iv, skew, n, rate, now=None):
    """THEORETICAL chain from Black-Scholes. Not market quotes."""
    T = years_to(expiry, now)
    atm = atm_strike(spot, step)
    rows = []
    for i in range(-n, n + 1):
        k = atm + i * step
        sig = max(iv + skew * abs(k - spot) / spot, 0.03)
        ce = round_tick(bs_price(spot, k, T, rate, 0.0, sig, "CE"))
        pe = round_tick(bs_price(spot, k, T, rate, 0.0, sig, "PE"))
        rows.append({"strike": float(k), "CE": {"ltp": ce, "iv": round(sig * 100, 2)},
                     "PE": {"ltp": pe, "iv": round(sig * 100, 2)}})
    return rows


def cmd_chain(a):
    inst = instrument(a.index)
    cfg = config()
    at = as_of(a.as_of)
    prepare_run(at if a.as_of else None)
    if a.as_of and a.source == "nse":
        sys.exit("historical as-of cannot use today's NSE chain")
    if a.as_of and not a.expiry and a.source != "json":
        sys.exit("historical analysis requires explicit --expiry")
    expiry = datetime.strptime(a.expiry, "%Y-%m-%d").date() if a.expiry else (None if a.source == "json" else upcoming_expiries(a.index, frm=at.date(), n=4)[0]["date"])
    spot = a.spot
    observed = at if a.source == "model" or a.as_of else None
    expected_strikes = None
    iv_unit = "percent"
    provider = a.source
    rows, source = None, None

    if a.source == "csv":
        if not a.csv:
            sys.exit("--source csv needs --csv FILE")
        try:
            rows = parse_nse_csv(open(a.csv, encoding="utf-8").read())
        except (ValueError, OSError) as e:
            sys.exit("could not read the CSV: %s" % e)
        source = "csv"
    elif a.source == "json":
        if not a.json:
            sys.exit("--source json requires --json")
        snap = load_envelope(a.json, "option_chain")
        if symbol(snap.get("symbol")) != symbol(a.index):
            sys.exit("option chain symbol mismatch")
        observed = timestamp(snap["as_of"])
        if observed > at:
            sys.exit("option chain snapshot is after analysis as-of")
        snap_expiry = date.fromisoformat(snap["expiry"])
        if a.expiry and expiry != snap_expiry:
            sys.exit("option chain expiry mismatch")
        expiry = snap_expiry
        snap_spot = number(snap.get("spot"), "spot", 0.01)
        if spot is not None and spot != snap_spot:
            sys.exit("option chain spot mismatch")
        spot = snap_spot
        rows = snap.get("rows")
        expected_strikes = snap.get("expected_strikes")
        iv_unit = snap.get("iv_unit", "percent")
        if iv_unit not in ("percent", "fraction"):
            sys.exit("iv_unit must be percent or fraction")
        provider = snap["source"]
        source = "json"
    elif a.source == "nse":
        sym = inst.get("nse_symbol")
        if not sym:
            sys.exit("NSE chain not available for %s (BSE index). Use --source csv or model." % inst["name"])
        ex = expiry.strftime("%d-%b-%Y")
        typ = "Indices" if inst["is_index"] else "Equity"
        urls = ["https://www.nseindia.com/api/option-chain-v3?type=%s&symbol=%s&expiry=%s" % (typ, sym, ex),
                "https://www.nseindia.com/api/option-chain-%s?symbol=%s" % (
                    "indices" if inst["is_index"] else "equities", sym)]
        last = None
        for u in urls:
            try:
                rows, sp = parse_nse_json(nse_json(u), expiry)
                spot = spot or sp
                source = "nse"
                observed = now_ist()
                break
            except Exception as e:  # noqa: BLE001
                last = e
        if rows is None:
            sys.exit("NSE fetch failed (%s). NSE often blocks scripts. Download the CSV from the option-chain "
                     "page and use --source csv --csv FILE --spot X, or use --source model." % last)
    else:
        source = "model"

    if spot is None:
        if a.source in ("csv", "model"):
            sys.exit("Offline CSV/model mode requires explicit --spot; no network fallback.")
        if inst.get("yahoo"):
            try:
                spot = yahoo_bars(inst["yahoo"], "1d", "5d")[-1]["c"]
            except Exception as e:  # noqa: BLE001
                sys.exit("could not fetch spot (%s). Pass --spot." % e)
        else:
            sys.exit("pass --spot")

    spot = number(spot, "spot", 0.01)
    if years_to(expiry, at) <= 0:
        sys.exit("contract already expired at analysis as-of")
    if a.lot is not None and a.lot <= 0:
        sys.exit("lot must be positive")
    step = inst.get("step") or None
    if rows is None:
        step = step or 50.0
        rows = model_chain(spot, step, expiry, a.iv / 100.0, a.skew / 100.0, a.n, cfg["rate"], at)
    else:
        if not isinstance(rows, list) or not rows:
            sys.exit("empty option-chain snapshot")
        seen = set()
        for r in rows:
            r["strike"] = number(r.get("strike"), "strike", 0.01)
            if r["strike"] in seen:
                sys.exit("duplicate strike")
            seen.add(r["strike"])
            for side in ("CE", "PE"):
                leg = r.get(side) or {}
                if not isinstance(leg, dict):
                    sys.exit("invalid option leg")
                for key in ("ltp", "bid", "ask", "oi", "vol", "iv"):
                    if leg.get(key) is not None:
                        leg[key] = number(leg[key], key, 0)
                        if key == "iv" and iv_unit == "fraction":
                            leg[key] *= 100
                r[side] = leg
        step = infer_step([r["strike"] for r in rows], spot)
        near = min(abs(r["strike"] - spot) for r in rows)
        if near > 0.1 * spot:
            sys.exit("no strike within 10%% of spot %.2f (nearest is %.0f away): wrong --spot, wrong file, "
                     "or a misparsed chain. Not saving it." % (spot, near))

    chain = {"index": inst["name"], "spot": spot, "expiry": expiry.isoformat(),
             "asof": observed.isoformat() if observed else None, "analysis_asof": at.isoformat(),
             "schema": "trade-ai/1", "kind": "option_chain", "provider": provider,
             "source": source, "iv_unit": "percent", "step": step, "expected_strikes": expected_strikes,
             "values": "calculated" if source == "model" else "provider-supplied",
             "lot": a.lot if a.as_of or source == "json" else a.lot or inst.get("lot"), "rate": cfg["rate"], "rows": rows}
    jsave(CHAIN_FILE(), chain, exclusive=bool(a.as_of))
    print("%s %s  spot %.2f  step %g  lot %s  strikes %d  source=%s  -> %s" % (
        inst["name"], expiry, spot, step, chain["lot"], len(rows), source, CHAIN_FILE()))
    if source == "model":
        print("WARNING: these are THEORETICAL Black-Scholes prices at IV %.1f%%, not market quotes. "
              "Use the real chain (NSE CSV / your broker) before trading." % a.iv)


# ---------- reading a chain ----------

def load_chain():
    c = jload(CHAIN_FILE())
    if not c:
        sys.exit("no %s: run `options.py chain` first" % CHAIN_FILE())
    return c


def ltp_of(leg):
    if not leg:
        return None
    if leg.get("ltp") is not None:
        return leg["ltp"]
    b, k = leg.get("bid"), leg.get("ask")
    return round((b + k) / 2, 2) if b and k else None


def ladder_rows(c, kind, n):
    strikes = sorted(r["strike"] for r in c["rows"])
    by = {r["strike"]: r for r in c["rows"]}
    spot, step = c["spot"], c["step"]
    atm = min(strikes, key=lambda s: abs(s - atm_strike(spot, step)))
    T = years_to(date.fromisoformat(c["expiry"]), timestamp(c["asof"])) if c.get("asof") else None
    lot = c.get("lot")
    i0 = strikes.index(atm)
    out = []
    # ITM first, then ATM, then OTM: for calls ITM is below spot, for puts above
    idx = range(i0 - n, i0 + n + 1) if kind == "CE" else range(i0 + n, i0 - n - 1, -1)
    for i in idx:
        if i < 0 or i >= len(strikes):
            continue
        k = strikes[i]
        leg = by[k].get(kind) or {}
        p = ltp_of(leg)
        if p is None:
            continue
        iv = implied_vol(p, spot, k, T, c["rate"], 0.0, kind) if T is not None else None
        g = bs_greeks(spot, k, T, c["rate"], 0.0, iv, kind) if iv else {}
        intr = max(spot - k, 0.0) if kind == "CE" else max(k - spot, 0.0)
        be = k + p if kind == "CE" else k - p
        out.append({
            "label": moneyness(kind, k, spot, step), "strike": "%g" % k, "ltp": "%.2f" % p,
            "intrinsic": "%.2f" % intr, "timeval": "%.2f" % (p - intr),
            "iv": "%.1f" % (iv * 100) if iv else "-",
            "gamma": "%.5f" % g["gamma"] if g else "-", "vega": "%.2f" % g["vega"] if g else "-",
            "delta": "%.2f" % g["delta"] if g else "-",
            "theta_lot": "%.0f" % (g["theta"] * lot) if g and lot else "-",
            "cost_lot": "%.0f" % (p * lot) if lot else "-",
            "breakeven": "%.0f" % be,
            "dist_pct": "%+.2f" % ((k - spot) / spot * 100),
            "oi": format(int(leg["oi"]), ",") if leg.get("oi") is not None else "-",
        })
    return out


LADDER_COLS = [("", "label", 5, "l"), ("strike", "strike", 8, "r"), ("ltp", "ltp", 8, "r"),
               ("intrinsic", "intrinsic", 9, "r"), ("time val", "timeval", 8, "r"),
               ("IV%", "iv", 5, "r"), ("delta", "delta", 6, "r"), ("theta/lot/day", "theta_lot", 13, "r"),
               ("cost/lot", "cost_lot", 9, "r"), ("breakeven", "breakeven", 9, "r"),
               ("vs spot%", "dist_pct", 8, "r"), ("OI", "oi", 10, "r")]


GREEK_COLS = [("gamma", "gamma", 8, "r"), ("vega/pt", "vega", 7, "r")]


def cmd_ladder(a):
    c = load_chain()
    d = datetime.strptime(c["expiry"], "%Y-%m-%d").date()
    print("%s  spot %.2f  expiry %s (%s, %s days)  lot %s  source=%s" % (
        c["index"], c["spot"], c["expiry"], DAYNAME[d.weekday()],
        ("%.1f" % (years_to(d, timestamp(c["asof"])) * 365)) if c.get("asof") else "unknown", c.get("lot"), c["source"]))
    print("DATA: %s. Chain as of %s." % (DATA_LABEL.get(c["source"], c["source"]), c.get("asof")))
    if c.get("provider"):
        print("Input provenance: %s" % c["provider"])
    print("IV/Greeks: calculated from premium at snapshot time; if LTP missing, bid/ask midpoint is calculated, not a trade. OI/premium are input values unless model.")
    print(rules_banner(timestamp(c["asof"]).date() if c.get("asof") else None))
    cols = LADDER_COLS[:7] + GREEK_COLS + LADDER_COLS[7:] if a.greeks else LADDER_COLS
    for kind in (["CE", "PE"] if a.side == "both" else [a.side]):
        print("\n%s  (ITM -> ATM -> OTM)" % ("CALLS" if kind == "CE" else "PUTS"))
        print(table(ladder_rows(c, kind, a.n), cols))
    print("\nLabels are strike-based: ATM = strike nearest spot; ITM1/OTM1 = one strike step away.")
    print("theta/lot/day = rupees of time value one lot loses per calendar day, all else equal.")
    if c["source"] == "model":
        print("NOTE: model prices, not market quotes.")


def valid_oi(rows):
    return bool(rows) and all(
        isinstance(r.get(side, {}).get("oi"), (float, int))
        and math.isfinite(r[side]["oi"]) and r[side]["oi"] >= 0
        for r in rows for side in ("CE", "PE"))


def full_chain_oi(c):
    expected = c.get("expected_strikes")
    return (c.get("source") == "json" and isinstance(expected, list) and len(expected) >= 2
            and len(expected) == len(set(expected)) == len(c["rows"])
            and set(expected) == {r["strike"] for r in c["rows"]} and valid_oi(c["rows"]))


def max_pain(rows):
    if not valid_oi(rows):
        return None
    ks = [r["strike"] for r in rows]
    best = None
    for k in ks:
        pay = 0.0
        for r in rows:
            pay += (r["CE"].get("oi") or 0) * max(k - r["strike"], 0)
            pay += (r["PE"].get("oi") or 0) * max(r["strike"] - k, 0)
        if best is None or pay < best[1]:
            best = (k, pay)
    return best[0] if best else None


def cmd_summary(a):
    c = load_chain()
    rows, spot, step = c["rows"], c["spot"], c["step"]
    strikes = [r["strike"] for r in rows]
    atm = min(strikes, key=lambda s: abs(s - atm_strike(spot, step)))
    r0 = next(r for r in rows if r["strike"] == atm)
    ce, pe = ltp_of(r0["CE"]), ltp_of(r0["PE"])
    print("%s  spot %.2f  expiry %s  source=%s" % (c["index"], spot, c["expiry"], c["source"]))
    print("DATA: %s. Chain as of %s." % (DATA_LABEL.get(c["source"], c["source"]), c.get("asof")))
    if c.get("provider"):
        print("Input provenance: %s" % c["provider"])
    if ce is not None and pe is not None:
        s = ce + pe
        print("ATM %g straddle: %.2f + %.2f = %.2f (%.2f%% of spot). The market is pricing roughly "
              "%.0f to %.0f by expiry." % (atm, ce, pe, s, s / spot * 100, spot - s, spot + s))
    coi = sum((r["CE"].get("oi") or 0) for r in rows)
    poi = sum((r["PE"].get("oi") or 0) for r in rows)
    if full_chain_oi(c) and coi > 0:
        print("PCR (put OI / call OI): %.2f   total call OI %s, put OI %s" % (poi / coi, format(int(coi), ","), format(int(poi), ",")))
        top_c = sorted(rows, key=lambda r: -(r["CE"].get("oi") or 0))[:3]
        top_p = sorted(rows, key=lambda r: -(r["PE"].get("oi") or 0))[:3]
        print("Highest call OI (often acts as resistance): " +
              ", ".join("%g (%s)" % (r["strike"], format(int(r["CE"].get("oi") or 0), ",")) for r in top_c))
        print("Highest put OI  (often acts as support):    " +
              ", ".join("%g (%s)" % (r["strike"], format(int(r["PE"].get("oi") or 0), ",")) for r in top_p))
        print("Max pain: %g" % max_pain(rows))
        print("OI levels are context, not predictions. Price can and does go through them.")
    else:
        print("Full-chain coverage and OI not established: PCR, OI walls and max pain skipped.")


# ---------- calculator and payoff ----------

def cmd_price(a):
    cfg = config()
    exp = datetime.strptime(a.expiry, "%Y-%m-%d").date() if a.expiry else None
    T = years_to(exp, as_of(a.as_of)) if exp else a.days / 365.0
    iv = a.iv / 100.0 if a.iv else None
    p = a.premium
    if iv is None and p is not None:
        iv = implied_vol(p, a.spot, a.strike, T, cfg["rate"], 0.0, a.kind)
        if iv is None:
            sys.exit("premium is outside what Black-Scholes can explain for these inputs")
    if iv is None:
        sys.exit("give --iv or --premium")
    price = bs_price(a.spot, a.strike, T, cfg["rate"], 0.0, iv, a.kind)
    g = bs_greeks(a.spot, a.strike, T, cfg["rate"], 0.0, iv, a.kind)
    step = instrument(a.index)["step"] if a.index else None
    lab = moneyness(a.kind, a.strike, a.spot, step) if step else "?"
    print("%s %g  spot %g  days %.2f  IV %.2f%%  ->  price %.2f  [%s]" % (
        a.kind, a.strike, a.spot, T * 365, iv * 100, price, lab))
    print("delta %.3f  gamma %.5f  vega %.2f per vol pt  theta %.2f per day" % (
        g["delta"], g["gamma"], g["vega"], g["theta"]))


def parse_legs(s):
    legs = []
    for part in s.split(";"):
        t = part.split()
        if not t:
            continue
        if len(t) not in (4, 5):
            sys.exit("leg needs: BUY|SELL CE|PE STRIKE PREMIUM [LOTS]  got %r" % part)
        side_token, kind = t[0].upper(), t[1].upper()
        if side_token not in ("BUY", "SELL"):
            raise ValueError("invalid side: expected BUY or SELL")
        if kind not in ("CE", "PE"):
            raise ValueError("invalid kind: expected CE or PE")
        k = number(t[2], "strike", 0)
        prem = number(t[3], "premium", 0)
        lots = number(t[4], "lots", 0) if len(t) > 4 else 1.0
        if k <= 0 or lots <= 0 or not lots.is_integer():
            raise ValueError("strike and whole-number lots must be positive")
        legs.append({"sign": 1 if side_token == "BUY" else -1, "kind": kind,
                     "k": k, "prem": prem, "lots": lots})
    if not legs:
        raise ValueError("at least one payoff leg required")
    return legs


def payoff_at(legs, S, lot):
    tot = 0.0
    for L in legs:
        intr = max(S - L["k"], 0.0) if L["kind"] == "CE" else max(L["k"] - S, 0.0)
        tot += L["sign"] * (intr - L["prem"]) * lot * L["lots"]
    return tot


def cmd_payoff(a):
    lot = a.lot if a.lot is not None else instrument(a.index)["lot"]
    if type(lot) is not int or lot <= 0:
        raise ValueError("lot size must be a positive integer")
    legs = parse_legs(a.legs)
    ks = [L["k"] for L in legs]
    lo, hi = min(ks) * 0.9, max(ks) * 1.1
    pts = 400
    grid = [lo + (hi - lo) * i / pts for i in range(pts + 1)] + ks
    grid = sorted(set(grid))
    vals = [(s, payoff_at(legs, s, lot)) for s in grid]
    be = []
    for (s1, v1), (s2, v2) in zip(vals, vals[1:]):
        if v1 == 0:
            be.append(s1)
        elif v1 * v2 < 0:
            be.append(s1 + (s2 - s1) * (-v1) / (v2 - v1))
    up_slope = sum(L["sign"] * L["lots"] for L in legs if L["kind"] == "CE")
    p0 = payoff_at(legs, 0.0, lot)
    best = max(v for _, v in vals + [(0, p0)])
    worst = min(v for _, v in vals + [(0, p0)])
    net = sum(L["sign"] * L["prem"] * lot * L["lots"] for L in legs)
    print("Legs: " + "; ".join("%s %s %g @ %g x%g" % ("BUY" if L["sign"] > 0 else "SELL", L["kind"], L["k"],
                                                      L["prem"], L["lots"]) for L in legs))
    print("Lot size %g.  Net premium: %s Rs %.0f" % (lot, "paid" if net > 0 else "received", abs(net)))
    print("Payoff AT EXPIRY (before charges), index options are cash-settled:")
    show = sorted(set([round(lo + (hi - lo) * i / 12, 0) for i in range(13)] + [round(k, 0) for k in ks]))
    for s in show:
        print("  spot %8.0f   P&L %10.0f" % (s, payoff_at(legs, s, lot)))
    print("Breakevens: " + (", ".join("%.0f" % b for b in be) if be else "none in range"))
    print("Max profit: %s   Max loss: %s" % (
        "UNLIMITED (upside)" if up_slope > 0 else "Rs %.0f" % best,
        "UNLIMITED (upside)" if up_slope < 0 else "Rs %.0f" % abs(worst)))
    if any(L["sign"] < 0 for L in legs):
        print("Selling options needs margin (SPAN + exposure) and can lose far more than the premium. "
              "This tool does not model margin: use your broker's margin calculator.")


def cmd_expiries(a):
    inst = instrument(a.index)
    print("%s (%s)  lot %s  %s" % (inst["name"], inst["exchange"], inst.get("lot"),
                                  "weekly+monthly" if inst.get("weekly") else "monthly only"))
    today = as_of(a.as_of).date()
    for e in upcoming_expiries(a.index, frm=today, n=a.n):
        d = e["date"]
        print("  %s %s  %-7s  in %2d days%s" % (d, DAYNAME[d.weekday()], e["kind"], (d - today).days,
              "  (moved earlier: %s is a holiday)" % e["raw"] if e["shifted"] else ""))
    if inst.get("lot_note"):
        print("note: " + inst["lot_note"])
    print(rules_banner(today))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="cmd", required=True)

    s = sp.add_parser("expiries"); s.add_argument("index"); s.add_argument("-n", type=int, default=5); s.add_argument("--as-of")
    s.set_defaults(f=cmd_expiries)

    s = sp.add_parser("chain")
    s.add_argument("index"); s.add_argument("--expiry")
    s.add_argument("--source", choices=["nse", "csv", "json", "model"], default="nse")
    s.add_argument("--as-of", help="ISO-8601 time with offset; CSV timestamp asserted by user")
    s.add_argument("--json"); s.add_argument("--csv"); s.add_argument("--spot", type=float); s.add_argument("--lot", type=int)
    s.add_argument("--iv", type=float, default=14.0, help="model source: IV in percent")
    s.add_argument("--skew", type=float, default=0.0, help="model: extra IV pct per 100%% moneyness distance")
    s.add_argument("-n", type=int, default=12, help="model: strikes each side")
    s.set_defaults(f=cmd_chain)

    s = sp.add_parser("ladder"); s.add_argument("--side", choices=["CE", "PE", "both"], default="both")
    s.add_argument("--greeks", action="store_true", help="also show gamma and vega")
    s.add_argument("-n", type=int, default=3); s.set_defaults(f=cmd_ladder)

    s = sp.add_parser("summary"); s.set_defaults(f=cmd_summary)

    s = sp.add_parser("price")
    s.add_argument("--kind", choices=["CE", "PE"], required=True)
    s.add_argument("--spot", type=float, required=True); s.add_argument("--strike", type=float, required=True)
    s.add_argument("--as-of"); s.add_argument("--expiry"); s.add_argument("--days", type=float, default=7.0)
    s.add_argument("--iv", type=float); s.add_argument("--premium", type=float); s.add_argument("--index")
    s.set_defaults(f=cmd_price)

    s = sp.add_parser("payoff"); s.add_argument("--legs", required=True)
    s.add_argument("--index", default="NIFTY"); s.add_argument("--lot", type=int); s.set_defaults(f=cmd_payoff)

    a = p.parse_args(argv)
    try:
        a.f(a)
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: %s" % e)


if __name__ == "__main__":
    main()
