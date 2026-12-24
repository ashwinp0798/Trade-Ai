"""Long-option candle replay, separate from theoretical Monte Carlo."""
from datetime import timedelta, time, datetime
from inlib import charges, config
from dataio import completed, bar_end, number, interval_delta


def replay_option(bars, decision_at, until, entry_limit, stop, target, lot, lots=1, cfg=None, interval="5m"):
    """Assume marketable buy limit at the first next bar open only; no intrabar entry guesses.
    Stop wins ambiguous candles. Gaps through stop use the open. Target is capped at target.
    All fills are modeled from supplied OHLC, not actual broker fills.
    """
    cfg = cfg or config()
    entry_limit, stop, target = [number(x, "price", 0.01) for x in (entry_limit, stop, target)]
    if not 0 < stop < entry_limit < target or type(lot) is not int or type(lots) is not int or lot <= 0 or lots <= 0:
        raise ValueError("invalid replay plan")
    if decision_at.date() != until.date() or until <= decision_at or until.time() > time(15, 30):
        raise ValueError("replay must be within one trading session")
    step = interval_delta(interval)
    opening = datetime.combine(decision_at.date(), time(9,15), decision_at.tzinfo)
    if decision_at < opening or (until-opening) % step:
        raise ValueError("replay end must align to selected session interval")
    slip = number(cfg["slippage_per_unit"], "slippage", 0)
    selection = [b for b in completed(bars, until, interval=interval) if b["t"] >= decision_at]
    first = opening + ((decision_at-opening)//step)*step
    if first < decision_at:
        first += step
    expected = (until-first)//step
    if expected <= 0 or len(selection) != expected or any(b["t"] != first + i*step for i,b in enumerate(selection)):
        raise ValueError("missing replay candles in requested interval")
    fill = selection[0]["o"] + slip
    if fill > entry_limit:
        return {"status": "NO_FILL", "reason": "first eligible open plus slippage exceeds buy limit",
                "pnl": 0.0, "quantity": 0, "ambiguous": False}
    out = None
    for b in selection:
        both = b["l"] <= stop and b["h"] >= target
        if b["o"] <= stop:
            out = ("stop_gap", b["o"], False)
        elif b["o"] >= target:
            out = ("target_gap", target, False)
        elif b["l"] <= stop:
            out = ("stop_first_assumed" if both else "stop", stop, both)
        elif b["h"] >= target:
            out = ("target", target, False)
        if out:
            break
    if out is None:
        b = selection[-1]
        out = ("time_exit", b["c"], False)
    reason, raw, ambiguous = out
    exit_fill = max(0.0, raw-slip)
    qty = lots*lot
    fee = charges(fill*qty, exit_fill*qty, cfg)
    return {"status": "REPLAYED", "reason": reason, "entry_fill": fill, "exit_fill": exit_fill,
            "entry_at": selection[0]["t"].isoformat(), "exit_bar_start": b["t"].isoformat(),
            "exit_known_at": bar_end(b, interval=interval).isoformat(), "quantity": qty, "charges": fee,
            "pnl": (exit_fill-fill)*qty-fee, "ambiguous": ambiguous,
            "slippage_per_unit": slip}
