#!/usr/bin/env python3
"""India trade planner for BUYING index/stock options: sets stop and target on the
premium, sizes in LOTS against your max loss, checks your limits and timing, estimates
charges, and writes a manual order ticket. Prints PASS or BLOCK. Never places an order."""
import argparse
import math
import os
import sys
from datetime import datetime, timedelta

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import (IST, rules_banner, bs_greeks, charges, config, implied_vol, instrument, is_trading_day,  # noqa: E402
                   jload, jsave, moneyness, now_ist, parse_hhmm, round_tick, session_state,
                   tpath, years_to, prepare_run)

from dataio import as_of, number, symbol, envelope


def day_state(now):
    path = tpath("state", "day.json")
    if os.path.exists(path):
        from dataio import read_json
        st = read_json(path)
        if not isinstance(st, dict):
            raise ValueError("invalid trade state")
    else:
        st = {}
    if st.get("date") != now.date().isoformat():
        st = {"date": now.date().isoformat(), "trades": 0, "realised": 0.0, "open": []}
    return st


def validate_lot(a, inst, res):
    """Validate a lot against the effective instrument/stock-lot reference.

    A caller may explicitly attest a contract-specific exception. The source
    is retained for audit; the script cannot independently verify that source.
    """
    requested = a.lot
    reference = inst.get("lot")
    valid_reference = type(reference) is int and reference > 0
    historical = bool(getattr(a, "as_of", None))
    override = getattr(a, "allow_lot_override", False) is True
    source = getattr(a, "lot_source", None)
    source = source.strip() if isinstance(source, str) else ""
    audit = res["lot_validation"] = dict(
        requested_lot=requested, reference_lot=reference if valid_reference else None,
        status="rejected", override_requested=override, source=source or None,
        independently_verified=False)
    block = res["blocks"].append

    if historical and requested is None:
        block("historical analysis requires explicit --lot for %s" % inst["name"])
        return None
    if requested is not None and (type(requested) is not int or requested <= 0):
        block("--lot must be a positive integer")
        return None
    if override and (requested is None or not source):
        block("--allow-lot-override requires an explicit positive --lot and nonblank --lot-source")
        return None
    if requested is None:
        if not valid_reference:
            block("lot size unknown for %s: obtain the exact contract lot (stock lots: run scan.py universe fno)" % inst["name"])
            return None
        audit["status"] = "reference_default"
        return reference
    if valid_reference and requested == reference:
        audit["status"] = "reference_match"
        return requested
    if not override:
        reason = ("lot size mismatch for %s: supplied --lot %d, reference %d"
                  % (inst["name"], requested, reference) if valid_reference else
                  "lot size unverified for %s: supplied --lot %d, no valid reference"
                  % (inst["name"], requested))
        block(reason + ". Verify the exact contract; for a genuine exception explicitly use "
              "--allow-lot-override --lot-source SOURCE.")
        return None

    audit["status"] = "explicit_override"
    res["warns"].append("LOT OVERRIDE: %s supplied lot %d, reference %s; source: %s. "
                        "User-attested exception, not independently exchange-verified; risk caps still apply."
                        % (inst["name"], requested, reference if valid_reference else "unavailable", source))
    return requested


def evaluate(a, now=None):
    """Pure function so tests can call it. Returns dict with verdict, lines, numbers."""
    cfg = config()
    now = now or now_ist()
    inst = instrument(a.index)
    res = {"blocks": [], "warns": [], "notes": []}
    B, W, N = res["blocks"].append, res["warns"].append, res["notes"].append

    for key in ("capital", "max_loss_per_trade", "daily_loss_limit", "max_trades_per_day",
                "min_reward_risk", "position_cap_pct", "slippage_per_unit"):
        number(cfg[key], key, 0)
    for k, v in cfg["costs"].items():
        number(v, k, 0)
    slip = number(cfg["slippage_per_unit"], "slippage_per_unit", 0)
    lot = validate_lot(a, inst, res)
    if lot is None:
        res["verdict"] = "BLOCK"
        return res
    if a.side != "buy":
        B("only BUYING options is sized here. Selling/spreads need margin and can lose more than the "
          "premium: use `options.py payoff` and your broker's margin calculator.")
    entry = number(a.entry, "entry", 0.01)
    if a.max_lots is not None and a.max_lots < 0:
        raise ValueError("max_lots must be nonnegative")
    stop = a.stop if a.stop is not None else entry * (1 - a.stop_pct / 100.0)
    stop = round_tick(number(stop, "stop", 0.01))
    target = a.target if a.target is not None else round_tick(entry + a.rr * (entry - stop))
    target = number(target, "target", 0.01)
    res.update(lot=lot, entry=entry, stop=stop, target=target, slippage_per_unit=slip)

    # --- price logic
    if stop >= entry:
        B("stop %.2f is at or above entry %.2f" % (stop, entry))
    if target <= entry:
        B("target %.2f is at or below entry %.2f" % (target, entry))
    if res["blocks"]:
        res["verdict"] = "BLOCK"
        return res
    buy_fill = entry + slip
    stop_fill = max(0.0, stop - slip)
    target_fill = max(0.0, target - slip)
    risk_u = buy_fill - stop_fill
    reward_u = target_fill - buy_fill
    rr = reward_u / risk_u
    res.update(risk_per_unit=risk_u, rr=rr)
    if risk_u < max(0.5, 0.02 * entry):
        B("stop is only Rs %.2f from entry: too tight to survive the bid-ask spread and noise" % risk_u)
    if rr < cfg["min_reward_risk"]:
        B("reward:risk %.2f is below your minimum %.2f" % (rr, cfg["min_reward_risk"]))
    if entry < cfg["min_premium"]:
        W("premium Rs %.2f is a lottery ticket: wide spreads, and a few ticks is a big percentage" % entry)

    # --- sizing in lots
    risk_lot = risk_u * lot
    res["risk_per_lot"] = risk_lot
    by_loss = by_cap = 10 ** 9
    # lots so that loss at stop INCLUDING charges fits max loss
    lots_loss = 0
    for n in range(1, 500):
        qty = n * lot
        loss = risk_u * qty + charges(buy_fill * qty, stop_fill * qty, cfg)
        if loss > cfg["max_loss_per_trade"]:
            break
        lots_loss = n
    by_loss = lots_loss
    by_cap = int(math.floor(cfg["capital"] * cfg["position_cap_pct"] / 100.0 / (buy_fill * lot)))
    caps = {"max loss per trade": by_loss, "position cap (%g%% of capital)" % cfg["position_cap_pct"]: by_cap}
    if a.max_lots is not None:
        caps["--max-lots"] = a.max_lots
    lots = min(caps.values())
    decided = min(caps, key=caps.get)
    if lots < 1:
        if by_loss < 1:
            B("even 1 lot risks about Rs %.0f at the stop (with charges), above your max loss Rs %.0f. "
              "Tighten the stop, pick a cheaper strike, or raise the limit yourself: this tool won't shrink it."
              % (risk_lot + charges(buy_fill * lot, stop_fill * lot, cfg), cfg["max_loss_per_trade"]))
        else:
            B("1 lot costs Rs %.0f, above the position cap of Rs %.0f" % (
                entry * lot, cfg["capital"] * cfg["position_cap_pct"] / 100.0))
    res.update(lots=lots, decided_by=decided)

    # --- today's limits
    if getattr(a, "day_state", None):
        from dataio import read_json
        st = read_json(a.day_state)
        if st.get("date") != now.date().isoformat():
            raise ValueError("day-state date mismatch")
        if type(st["trades"]) is not int or st["trades"] < 0:
            raise ValueError("invalid day-state trade count")
        number(st["realised"], "realised")
        for trade in st["open"]:
            number(trade["risk"], "open risk", 0)
    elif getattr(a, "as_of", None):
        st = {"date": now.date().isoformat(), "trades": 0, "realised": 0.0, "open": []}
        W("isolated historical scenario: no supplied prior trade ledger; not live trade approval")
    else:
        st = day_state(now)
    if st["trades"] >= cfg["max_trades_per_day"]:
        B("already %d trades today (limit %d)" % (st["trades"], cfg["max_trades_per_day"]))
    open_risk = sum(o["risk"] for o in st["open"])
    new_risk = (risk_u * lot * max(lots, 1)) + (charges(buy_fill * lot * max(lots, 1), stop_fill * lot * max(lots, 1), cfg)
                                                if lots >= 1 else 0)
    potential = max(0.0, -st["realised"]) + open_risk + new_risk
    if lots >= 1 and potential > cfg["daily_loss_limit"]:
        B("day's possible loss would be Rs %.0f (realised %.0f, open risk %.0f, this trade %.0f) "
          "above the daily limit Rs %.0f" % (potential, st["realised"], open_risk, new_risk, cfg["daily_loss_limit"]))
    res["day"] = {"trades": st["trades"], "realised": st["realised"], "open_risk": open_risk}

    # --- timing
    t = now.time()
    if not is_trading_day(now.date()):
        B("market is closed today (holiday/weekend)")
    elif t < parse_hhmm(cfg["entry_start"]):
        B("before your entry window opens (%s IST): the first minutes are noisy" % cfg["entry_start"])
    elif t > parse_hhmm(cfg["entry_end"]):
        B("after your entry window closes (%s IST)" % cfg["entry_end"])
    res["session"] = session_state(now)

    # --- contract checks
    if a.expiry:
        ex = datetime.strptime(a.expiry, "%Y-%m-%d").date()
        if ex < now.date():
            B("expiry %s has passed" % ex)
        elif ex == now.date():
            W("EXPIRY DAY: time value melts fast, and expiring index contracts stop trading at 15:30 "
              "(settled on the 15:00-15:30 VWAP). Plan to be out by %s." % cfg["flat_by"])
        if inst["is_index"] is False:
            W("stock options are PHYSICALLY settled: an in-the-money stock option held to expiry means "
              "delivery obligations and large margin. Square off before expiry.")
    if a.spot and a.strike:
        step = inst.get("step") or a.step
        if step:
            lab = moneyness(a.kind, a.strike, a.spot, step)
            res["moneyness"] = lab
            if lab.startswith("OTM") and int(lab[3:]) >= 4:
                W("%s is far out of the money: low probability, mostly time value" % lab)
        if a.expiry:
            T = years_to(ex, now)
            iv = implied_vol(entry, a.spot, a.strike, T, cfg["rate"], 0.0, a.kind)
            if iv:
                g = bs_greeks(a.spot, a.strike, T, cfg["rate"], 0.0, iv, a.kind)
                res["delta"], res["iv"] = g["delta"], iv * 100
                res["theta_lot_day"] = g["theta"] * lot
                N("model delta %.2f, IV %.1f%%, time decay about Rs %.0f per lot per calendar day" % (
                    g["delta"], iv * 100, abs(g["theta"] * lot)))
    W("a stop on the premium is a plan, not a guarantee: in a fast move or a gap the fill can be worse")

    # --- numbers
    qty = max(lots, 1) * lot
    res["qty"] = qty
    res["outlay"] = buy_fill * qty
    res["loss_at_stop"] = risk_u * qty + charges(buy_fill * qty, stop_fill * qty, cfg)
    res["gain_at_target"] = reward_u * qty - charges(buy_fill * qty, target_fill * qty, cfg)
    res["verdict"] = "BLOCK" if res["blocks"] else "PASS"
    return res


def contract_name(a):
    ex = datetime.strptime(a.expiry, "%Y-%m-%d").strftime("%d-%b-%Y").upper() if a.expiry else "<expiry>"
    return "%s %s %s %s" % (a.index.upper(), ex, ("%g" % a.strike) if a.strike else "<strike>", a.kind)


def cmd_size(a):
    now = as_of(a.as_of) if a.as_of else datetime.strptime(a.now, "%Y-%m-%d %H:%M").replace(tzinfo=IST) if a.now else now_ist()
    if (a.as_of or a.now) and a.commit:
        sys.exit("historical mode cannot commit to live trade ledger")
    prepare_run(now if a.as_of else None)
    symbol(a.index)
    r = evaluate(a, now)
    result = envelope("risk_plan", "calculated from supplied inputs/config", now,
                      symbol=symbol(a.index), contract={"expiry": a.expiry, "kind": a.kind, "strike": a.strike},
                      mode="historical" if a.as_of else "live", risk_config=config(), **r)
    result["approved_lots"] = r.get("lots", 0) if r["verdict"] == "PASS" else 0
    result["approved_qty"] = result["approved_lots"] * r.get("lot", 0)
    result["executed_pnl"] = 0.0 if r["verdict"] == "BLOCK" else None
    jsave(tpath("risk_plan.json"), result, exclusive=bool(a.as_of))
    print("Risk plan: %s (%s; not a Monte Carlo input)" % (
        tpath("risk_plan.json"),
        "historical option-candle replay input" if a.as_of else
        "live snapshot, not eligible for historical replay; create a matching --as-of plan"))
    print("Contract : %s%s" % (contract_name(a), ("   [%s]" % r["moneyness"]) if r.get("moneyness") else ""))
    print("Time     : %s IST   %s" % (now.strftime("%a %d %b %Y %H:%M"), r.get("session", "")))
    if "entry" in r:
        print("Plan     : entry %.2f   stop %.2f   target %.2f   lot %s" % (r["entry"], r["stop"], r["target"], r["lot"]))
    if "rr" in r:
        print("R:R      : %.2f   risk per lot Rs %.0f (before charges)" % (r["rr"], r["risk_per_lot"]))
    if r.get("lots", 0) >= 1:
        print("Size     : %d lot(s) = %d qty, decided by %s" % (r["lots"], r["qty"], r["decided_by"]))
        print("Outlay   : Rs %.0f   loss at stop (with charges) Rs %.0f   gain at target (net) Rs %.0f" % (
            r["outlay"], r["loss_at_stop"], r["gain_at_target"]))
    elif "qty" in r:
        print("Size     : 0 lots fit your limits (decided by %s). For 1 lot: outlay Rs %.0f, loss at stop "
              "(with charges) Rs %.0f" % (r["decided_by"], r["outlay"], r["loss_at_stop"]))
    lot_check = r["lot_validation"]
    print("Lot check: %s (requested %s, reference %s; not independently contract-verified)" %
          (lot_check["status"], lot_check["requested_lot"], lot_check["reference_lot"]))
    print("Rules    : " + rules_banner())
    print("Charges  : estimate only. " + config().get("costs_as_of", ""))
    print("Inputs   : premium, spot and levels are what YOU supplied; this tool has not checked them "
          "against a live quote.")
    for n in r["notes"]:
        print("Note     : " + n)
    for w in r["warns"]:
        print("WARN     : " + w)
    for b in r["blocks"]:
        print("BLOCK    : " + b)
    print("\nVERDICT: %s" % r["verdict"])
    if r["verdict"] == "PASS":
        ticket = {"contract": contract_name(a), "action": "BUY", "lots": r["lots"], "qty": r["qty"],
                  "order_type": "LIMIT", "limit_price": r["entry"], "product": "MIS (intraday) unless you mean to hold",
                  "after_fill": {"stop_loss_trigger": r["stop"], "target": r["target"]},
                  "flat_by": config()["flat_by"] + " IST", "placed": False,
                  "note": "NOT sent anywhere. Place it yourself in your broker app after you check it."}
        if not a.as_of:
            jsave(tpath("order.json"), ticket)
        print("\nTICKET (manual, nothing is sent): BUY %d lot(s) / %d qty of %s, LIMIT %.2f." % (
            r["lots"], r["qty"], contract_name(a), r["entry"]))
        print("  After it fills, place a stop-loss order with trigger %.2f and a target at %.2f; be flat by %s IST." % (
            r["stop"], r["target"], config()["flat_by"]))
        print("  Many brokers no longer offer bracket orders, so the stop is a separate order you place.")
        print("  historical plan only" if a.as_of else "  written -> %s" % tpath("order.json"))
        if a.commit:
            st = day_state(now)
            st["trades"] += 1
            st["open"].append({"id": st["trades"], "risk": r["loss_at_stop"], "contract": contract_name(a)})
            jsave(tpath("state", "day.json"), st)
            print("  recorded as trade #%d today (open risk Rs %.0f). Close it with: plan.py record --id %d --pnl <rupees>"
                  % (st["trades"], r["loss_at_stop"], st["trades"]))
    sys.exit(0 if r["verdict"] == "PASS" else 1)


def cmd_record(a):
    prepare_run()
    now = now_ist()
    st = day_state(now)
    if a.id not in {o["id"] for o in st["open"]}:
        sys.exit("unknown or already closed trade id")
    st["realised"] += number(a.pnl, "pnl")
    st["open"] = [o for o in st["open"] if o["id"] != a.id]
    jsave(tpath("state", "day.json"), st)
    print("recorded P&L Rs %.0f for trade #%d. Realised today: Rs %.0f" % (a.pnl, a.id, st["realised"]))


def cmd_status(a):
    prepare_run()
    cfg = config()
    st = day_state(now_ist())
    print("Today %s: %d trade(s), realised Rs %.0f, open risk Rs %.0f" % (
        st["date"], st["trades"], st["realised"], sum(o["risk"] for o in st["open"])))
    print("Limits: max loss/trade Rs %g, daily loss Rs %g, trades/day %d, window %s-%s, flat by %s" % (
        cfg["max_loss_per_trade"], cfg["daily_loss_limit"], cfg["max_trades_per_day"],
        cfg["entry_start"], cfg["entry_end"], cfg["flat_by"]))
    print("Session: " + session_state())


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    sp = p.add_subparsers(dest="cmd", required=True)
    s = sp.add_parser("size")
    s.add_argument("--index", required=True, help="NIFTY, BANKNIFTY, SENSEX, FINNIFTY or a stock symbol")
    s.add_argument("--kind", choices=["CE", "PE"], required=True)
    s.add_argument("--side", choices=["buy", "sell"], default="buy")
    s.add_argument("--strike", type=float); s.add_argument("--expiry"); s.add_argument("--spot", type=float)
    s.add_argument("--entry", type=float, required=True, help="option premium you plan to pay")
    s.add_argument("--stop", type=float); s.add_argument("--stop-pct", type=float, default=30.0)
    s.add_argument("--target", type=float); s.add_argument("--rr", type=float, default=2.0)
    s.add_argument("--lot", type=int, help="positive contract lot; must match the instrument reference unless explicitly overridden")
    s.add_argument("--allow-lot-override", action="store_true",
                   help="allow a verified contract-specific lot differing from or absent in the reference; requires --lot-source")
    s.add_argument("--lot-source", help="exact contract lot evidence/reference (user-attested, not independently verified)")
    s.add_argument("--step", type=float); s.add_argument("--max-lots", type=int)
    s.add_argument("--day-state", help="explicit same-date replay/paper risk ledger JSON")
    s.add_argument("--as-of", help="historical ISO-8601 timestamp; explicit historical --lot required")
    s.add_argument("--now", help="test only: 'YYYY-MM-DD HH:MM' IST"); s.add_argument("--commit", action="store_true")
    s.set_defaults(f=cmd_size)
    s = sp.add_parser("record"); s.add_argument("--id", type=int, required=True)
    s.add_argument("--pnl", type=float, required=True); s.set_defaults(f=cmd_record)
    s = sp.add_parser("status"); s.set_defaults(f=cmd_status)
    a = p.parse_args(argv)
    try:
        a.f(a)
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: %s" % e)


if __name__ == "__main__":
    main()
