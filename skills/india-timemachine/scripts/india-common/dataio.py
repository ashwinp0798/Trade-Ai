"""Versioned, offline market data boundary. No MCP calls or implicit data synthesis."""
import csv
import json
import math
import re
from datetime import datetime, date, time, timedelta
from inlib import IST, now_ist, ALIASES, is_trading_day, calendar_known

SCHEMA = "trade-ai/1"
INTERVAL = timedelta(minutes=5)
INTRADAY = ("1m", "3m", "5m", "10m", "15m", "30m", "60m")
CALENDAR = ("1d", "1w", "1mo")
INTERVALS = INTRADAY + CALENDAR

def interval_delta(interval):
    if interval not in INTRADAY:
        raise ValueError("expected supported intraday interval")
    return timedelta(minutes=int(interval[:-1]))

def period_bounds(day, interval):
    if interval == "1w":
        start = day - timedelta(days=day.weekday())
        return start, start + timedelta(days=7)
    if interval == "1mo":
        start = day.replace(day=1)
        return start, date(start.year + (start.month == 12), start.month % 12 + 1, 1)
    raise ValueError("expected weekly or monthly interval")

def period_days(day, interval):
    start, end = period_bounds(day, interval)
    days = [start + timedelta(days=i) for i in range((end-start).days)]
    if any(not calendar_known(d) for d in days):
        raise ValueError("unverified holiday calendar for aggregation period")
    return [d for d in days if is_trading_day(d)]



def timestamp(value):
    if not isinstance(value, str):
        raise ValueError("timestamp must be ISO-8601 with offset")
    t = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if t.tzinfo is None or t.utcoffset() is None:
        raise ValueError("timestamp requires explicit timezone")
    return t.astimezone(IST)


def as_of(value=None):
    now = now_ist()
    at = timestamp(value) if value else now
    if at > now:
        raise ValueError("analysis as-of cannot be in the future")
    return at


def symbol(value):
    if not isinstance(value, str):
        raise ValueError("symbol required")
    s = value.strip().upper()
    s = ALIASES.get(s, s)
    # Explicit provider index alias; retain raw request identity in FYERS envelope.
    if s == "NSE:NIFTY50-INDEX":
        s = "NIFTY"
    if not re.fullmatch(r"[A-Z0-9^][A-Z0-9&._:^ -]{0,79}", s) or " " in s:
        raise ValueError("invalid symbol: %r" % value)
    return s


def number(value, name, minimum=None):
    if isinstance(value, bool):
        raise ValueError("%s is not numeric" % name)
    try:
        n = float(value)
    except (ValueError, TypeError):
        raise ValueError("missing or invalid %s" % name)
    if not math.isfinite(n) or (minimum is not None and n < minimum):
        raise ValueError("invalid %s" % name)
    return n


def read_json(path):
    with open(path, encoding="utf-8-sig") as f:
        return json.load(f)


def envelope(kind, source, at, **values):
    return dict(schema=SCHEMA, kind=kind, source=source, as_of=at.isoformat(), **values)


def load_envelope(path, kind):
    d = read_json(path)
    if not isinstance(d, dict) or d.get("schema") != SCHEMA or d.get("kind") != kind:
        raise ValueError("expected %s %s envelope" % (SCHEMA, kind))
    if not isinstance(d.get("source"), str) or not d["source"].strip():
        raise ValueError("source required")
    timestamp(d.get("as_of"))
    return d


# NSE/FAOP/77356 (06 Nov 2026), go-live NSE/FAOP/77753 (07 Dec 2026).
# Only extend identifiable NSE index options with explicit contract metadata.
# Cash/index continuous session and unrecognized instruments stay conservative.
def candle_session_close(day, expected=None, contract=None):
    if contract is not None and expected and re.fullmatch(
            r"NSE:(?:NIFTY|BANKNIFTY|FINNIFTY|MIDCPNIFTY|NIFTYNXT50)[0-9][A-Z0-9]*(?:CE|PE)", symbol(expected)):
        expiry = date.fromisoformat(contract["expiry"])
        if day > expiry:
            raise ValueError("option candle date is after contract expiry")
        if day >= date(2026, 12, 7) and day < expiry:
            return time(15, 45)
    return time(15, 30)


def normalize_candles(rows, expected, daily=False, contract=None, interval=None):
    interval = interval or ("1d" if daily else "5m")
    if interval not in INTERVALS or (daily and interval != "1d"):
        raise ValueError("invalid candle interval")
    intraday = interval in INTRADAY
    expected = symbol(expected)
    result = []
    seen = set()
    for row in rows:
        if symbol(row.get("symbol")) != expected:
            continue
        raw = row.get("timestamp")
        if not intraday and isinstance(raw, str) and len(raw) == 10:
            t = datetime.combine(date.fromisoformat(raw), time(), IST)
        else:
            t = timestamp(raw)
        if t in seen:
            raise ValueError("duplicate timestamp for %s: %s" % (expected, t))
        if intraday:
            op = datetime.combine(t.date(), time(9, 15), IST)
            close = datetime.combine(t.date(), candle_session_close(t.date(), expected, contract), IST)
            step = interval_delta(interval)
            if t < op or (t-op) % step or t + step > close:
                raise ValueError("invalid %s session bar timestamp or incomplete session bucket" % interval)
        elif interval in ("1w", "1mo"):
            if t.date() != period_bounds(t.date(), interval)[0] or t.time() != time():
                raise ValueError("invalid period start timestamp")
        if contract is not None and t.date() > date.fromisoformat(contract["expiry"]):
            raise ValueError("option candle date is after contract expiry")
        o, h, l, c, v = [number(row.get(k), k, 0) for k in
                          ("open", "high", "low", "close", "volume")]
        if min(o, h, l, c) <= 0 or l > min(o, c) or h < max(o, c):
            raise ValueError("invalid OHLCV")
        seen.add(t)
        result.append(dict(t=t, o=o, h=h, l=l, c=c, v=v))
    if not result:
        raise ValueError("no candle rows for %s" % expected)
    result.sort(key=lambda b: b["t"])
    if intraday:
        for prev, nxt in zip(result, result[1:]):
            if prev["t"].date() == nxt["t"].date() and nxt["t"] - prev["t"] != interval_delta(interval):
                raise ValueError("missing %s bars inside a session; do not interpolate" % interval)
    elif interval in ("1w", "1mo"):
        for prev, nxt in zip(result, result[1:]):
            if period_bounds(prev["t"].date(), interval)[1] != nxt["t"].date():
                raise ValueError("missing calendar period; do not interpolate")
    return result


def read_candles(path, expected, daily=False, contract=None, interval=None):
    """CSV legacy rows or structured JSON. Option replay requires exact contract identity."""
    interval = interval or ("1d" if daily else "5m")
    if interval not in INTERVALS:
        raise ValueError("unsupported interval")
    if str(path).lower().endswith(".json"):
        obj = load_envelope(path, "candles")
        if obj.get("interval") != interval or obj.get("timestamp_kind") != "bar_start":
            raise ValueError("candle interval/timestamp_kind mismatch")
        if symbol(obj.get("symbol")) != symbol(expected):
            raise ValueError("candle symbol mismatch")
        if contract is not None and obj.get("contract") != contract:
            raise ValueError("option contract mismatch")
        rows = obj.get("rows")
        if not isinstance(rows, list):
            raise ValueError("rows must be a list")
        bars = normalize_candles(rows, expected, daily, contract, interval)
        if any(bar_end(b, daily, expected, contract, interval) > timestamp(obj["as_of"]) for b in bars):
            raise ValueError("candle not complete at dataset as_of")
        return bars
    with open(path, encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"symbol", "timestamp", "open", "high", "low", "close", "volume"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("CSV requires symbol,timestamp,open,high,low,close,volume")
        rows = list(reader)
    if contract is not None:
        for r in rows:
            if symbol(r.get("symbol")) == symbol(expected):
                if (r.get("expiry") != contract["expiry"] or r.get("kind") != contract["kind"]
                        or number(r.get("strike"), "strike") != contract["strike"]):
                    raise ValueError("option contract mismatch")
    return normalize_candles(rows, expected, daily, contract, interval)


def bar_end(bar, daily=False, expected=None, contract=None, interval=None):
    interval = interval or ("1d" if daily else "5m")
    t = bar["t"].astimezone(IST)
    if interval in INTRADAY:
        return t + interval_delta(interval)
    if interval == "1d":
        day = t.date()
    else:
        days = period_days(t.date(), interval)
        if not days:
            raise ValueError("period has no trading days")
        day = days[-1]
    return datetime.combine(day, candle_session_close(day, expected, contract), IST)


def completed(bars, at, daily=False, expected=None, contract=None, interval=None):
    return [b for b in bars if bar_end(b, daily, expected, contract, interval) <= at]


def fyers_candles(payload, requested_symbol, at, interval="5m", contract=None):
    """Convert an already returned FYERS history payload; symbol is request metadata.
    Unknown/mismatched response shapes fail closed. No network or MCP invocation.
    """
    if not isinstance(payload, dict) or payload.get("s") != "ok":
        raise ValueError("FYERS response not successful")
    s = symbol(requested_symbol)
    if payload.get("symbol") and symbol(payload["symbol"]) != s:
        raise ValueError("FYERS response symbol mismatch")
    if interval not in INTRADAY + ("1d",):
        raise ValueError("unsupported interval")
    # FYERS expired-contract history supplies explicit column names and resolution.
    # Legacy chart responses have neither; when present, reject inconsistent metadata.
    if "columns" in payload and payload["columns"] != ["timestamp", "open", "high", "low", "close", "volume"]:
        raise ValueError("FYERS candle columns mismatch: expected timestamp,open,high,low,close,volume")
    if "resolution" in payload and str(payload["resolution"]).lower() != (interval[:-1] if interval in INTRADAY else "1d"):
        raise ValueError("FYERS candle resolution mismatch")
    raw = payload.get("candles")
    if not isinstance(raw, list) or not raw:
        raise ValueError("missing FYERS candles")
    rows = []
    excluded_postmarket = []
    seen = set()
    for r in raw:
        if not isinstance(r, list) or len(r) != 6:
            raise ValueError("expected [epoch, O, H, L, C, V]")
        t = datetime.fromtimestamp(number(r[0], "epoch", 0), IST)
        if t in seen:
            raise ValueError("duplicate FYERS timestamp")
        seen.add(t)
        if interval in INTRADAY:
            step = interval_delta(interval)
            op = datetime.combine(t.date(), time(9, 15), IST)
            if (t-op) % step:
                raise ValueError("misaligned FYERS timestamp")
            # Only explicit zero-volume post-close placeholder slots observed in the host report.
            # Other out-of-session rows are still rejected by normalize_candles.
            if (candle_session_close(t.date(), s, contract) == time(15, 30)
                    and ((interval == "5m" and t.time() in (time(15, 30), time(15, 35)))
                         or (interval == "1m" and s == "NIFTY" and time(15, 30) <= t.time() < time(15, 40)))):
                if number(r[5], "volume", 0) != 0:
                    raise ValueError("nonzero-volume post-close candle; review provider session")
                excluded_postmarket.append(t.isoformat())
                continue
        rows.append(dict(zip(("timestamp", "open", "high", "low", "close", "volume"),
                             (t.isoformat(), *r[1:])), symbol=s))
    bars = normalize_candles(rows, s, interval == "1d", contract, interval)
    valid = {b["t"] for b in completed(bars, at, interval == "1d", s, contract, interval)}
    rows = [r for r in rows if timestamp(r["timestamp"]) in valid]
    if not rows:
        raise ValueError("no completed candles at as_of")
    return envelope("candles", "FYERS (request metadata supplied by host)", at, symbol=s,
                    source_symbol=requested_symbol, interval=interval, timestamp_kind="bar_start",
                    contract=contract, rows=rows, normalization={
                        "input_rows": len(raw), "output_rows": len(rows),
                        "excluded_zero_volume_postmarket": excluded_postmarket,
                        "excluded_incomplete_or_future_rows": len(bars)-len(rows)})


def resample_candles(payload, target, at=None):
    """Aggregate complete, contiguous source buckets; never interpolate."""
    if payload.get("schema") != SCHEMA or payload.get("kind") != "candles" or payload.get("timestamp_kind") != "bar_start":
        raise ValueError("expected structured bar_start candle envelope")
    source = payload.get("interval")
    if source not in INTERVALS or target not in INTERVALS:
        raise ValueError("unsupported source or target interval")
    sym = symbol(payload["symbol"])
    contract = payload.get("contract")
    captured = timestamp(payload["as_of"])
    at = min(at, captured) if at is not None else captured
    bars = normalize_candles(payload["rows"], sym, contract=contract, interval=source)
    if any(bar_end(b, expected=sym, contract=contract, interval=source) > captured for b in bars):
        raise ValueError("source contains incomplete or future bars")
    bars = completed(bars, at, expected=sym, contract=contract, interval=source)
    if not bars:
        raise ValueError("no source bars complete at cutoff")
    groups = {}
    excluded_special = []
    if target in INTRADAY and source in INTRADAY:
        base, step = interval_delta(source), interval_delta(target)
        if step % base:
            raise ValueError("target must be a multiple of source interval")
        for b in bars:
            t = b["t"]
            op = datetime.combine(t.date(), time(9,15), IST)
            start = op + ((t-op)//step)*step
            groups.setdefault(start, []).append(b)
        def complete(start, group):
            close = datetime.combine(start.date(), candle_session_close(start.date(),sym,contract),IST)
            return (start+step <= min(at,close) and len(group)==step//base
                    and all(b["t"]==start+i*base for i,b in enumerate(group)))
    elif source == "1d" and target in ("1w", "1mo") and contract is None:
        for b in bars:
            day = b["t"].date()
            if day in (date(2026,2,1),date(2026,11,8)):
                excluded_special.append(day.isoformat())
                continue
            if not is_trading_day(day):
                raise ValueError("unexpected non-regular session in daily history")
            start = datetime.combine(period_bounds(b["t"].date(),target)[0],time(),IST)
            groups.setdefault(start,[]).append(b)
        def complete(start,group):
            # Boundary periods may straddle an unverified year: omit, not invent.
            lo, hi = period_bounds(start.date(),target)
            if not calendar_known(lo) or not calendar_known(hi-timedelta(days=1)):
                if start in (min(groups),max(groups)):
                    return False
                raise ValueError("unverified interior holiday calendar")
            days = period_days(start.date(),target)
            return (bool(days) and [b["t"].date() for b in group]==days
                    and bar_end({"t":start},expected=sym,interval=target)<=at)
    elif source == target:
        return envelope("candles",payload["source"],at,symbol=sym,interval=target,
                        timestamp_kind="bar_start",contract=contract,
                        rows=[dict(symbol=sym,timestamp=b["t"].isoformat(),open=b["o"],high=b["h"],low=b["l"],close=b["c"],volume=b["v"]) for b in bars],
                        normalization={"source_interval":source,"output_rows":len(bars)})
    else:
        raise ValueError("unsupported interval conversion; calendar aggregation requires daily non-option candles")
    rows, dropped = [], []
    for start, group in sorted(groups.items()):
        if not complete(start,group):
            dropped.append(start.isoformat())
            continue
        rows.append(dict(symbol=sym,timestamp=start.isoformat(),open=group[0]["o"],
                         high=max(b["h"] for b in group),low=min(b["l"] for b in group),
                         close=group[-1]["c"],volume=sum(b["v"] for b in group)))
    normalize_candles(rows,sym,contract=contract,interval=target)
    return envelope("candles","Derived from "+payload["source"],at,symbol=sym,interval=target,
                    timestamp_kind="bar_start",contract=contract,rows=rows,
                    normalization={"source_interval":source,"input_rows":len(bars),"output_rows":len(rows),
                                   "excluded_incomplete_buckets":dropped, "excluded_special_session_dates":excluded_special})
