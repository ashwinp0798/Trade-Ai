"""Versioned, offline market data boundary. No MCP calls or implicit data synthesis."""
import csv
import json
import math
import re
from datetime import datetime, date, time, timedelta
from inlib import IST, now_ist, ALIASES

SCHEMA = "trade-ai/1"
INTERVAL = timedelta(minutes=5)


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


def normalize_candles(rows, expected, daily=False, contract=None):
    expected = symbol(expected)
    result = []
    seen = set()
    for row in rows:
        if symbol(row.get("symbol")) != expected:
            continue
        raw = row.get("timestamp")
        if daily and isinstance(raw, str) and len(raw) == 10:
            t = datetime.combine(date.fromisoformat(raw), time(), IST)
        else:
            t = timestamp(raw)
        if t in seen:
            raise ValueError("duplicate timestamp for %s: %s" % (expected, t))
        if not daily and (t.minute % 5 or t.second or t.microsecond
                          or not time(9, 15) <= t.time() < candle_session_close(t.date(), expected, contract)):
            raise ValueError("invalid 5-minute session bar timestamp")
        o, h, l, c, v = [number(row.get(k), k, 0) for k in
                          ("open", "high", "low", "close", "volume")]
        if min(o, h, l, c) <= 0 or l > min(o, c) or h < max(o, c):
            raise ValueError("invalid OHLCV")
        seen.add(t)
        result.append(dict(t=t, o=o, h=h, l=l, c=c, v=v))
    if not result:
        raise ValueError("no candle rows for %s" % expected)
    result.sort(key=lambda b: b["t"])
    if not daily:
        for prev, nxt in zip(result, result[1:]):
            if prev["t"].date() == nxt["t"].date() and nxt["t"] - prev["t"] != INTERVAL:
                raise ValueError("missing five-minute bars inside a session; do not interpolate")
    return result


def read_candles(path, expected, daily=False, contract=None):
    """CSV legacy rows or structured JSON. Option replay requires exact contract identity."""
    if str(path).lower().endswith(".json"):
        obj = load_envelope(path, "candles")
        if obj.get("interval") != ("1d" if daily else "5m") or obj.get("timestamp_kind") != "bar_start":
            raise ValueError("candle interval/timestamp_kind mismatch")
        if symbol(obj.get("symbol")) != symbol(expected):
            raise ValueError("candle symbol mismatch")
        if contract is not None and obj.get("contract") != contract:
            raise ValueError("option contract mismatch")
        rows = obj.get("rows")
        if not isinstance(rows, list):
            raise ValueError("rows must be a list")
        bars = normalize_candles(rows, expected, daily, contract)
        if any(bar_end(b, daily, expected, contract) > timestamp(obj["as_of"]) for b in bars):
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
    return normalize_candles(rows, expected, daily, contract)


def bar_end(bar, daily=False, expected=None, contract=None):
    t = bar["t"].astimezone(IST)
    return datetime.combine(t.date(), candle_session_close(t.date(), expected, contract), IST) if daily else t + INTERVAL


def completed(bars, at, daily=False, expected=None, contract=None):
    return [b for b in bars if bar_end(b, daily, expected, contract) <= at]


def fyers_candles(payload, requested_symbol, at, interval="5m", contract=None):
    """Convert an already returned FYERS history payload; symbol is request metadata.
    Unknown/mismatched response shapes fail closed. No network or MCP invocation.
    """
    if not isinstance(payload, dict) or payload.get("s") != "ok":
        raise ValueError("FYERS response not successful")
    s = symbol(requested_symbol)
    if payload.get("symbol") and symbol(payload["symbol"]) != s:
        raise ValueError("FYERS response symbol mismatch")
    if interval not in ("5m", "1d"):
        raise ValueError("unsupported interval")
    # FYERS expired-contract history supplies explicit column names and resolution.
    # Legacy chart responses have neither; when present, reject inconsistent metadata.
    if "columns" in payload and payload["columns"] != ["timestamp", "open", "high", "low", "close", "volume"]:
        raise ValueError("FYERS candle columns mismatch: expected timestamp,open,high,low,close,volume")
    if "resolution" in payload and str(payload["resolution"]).lower() != ("5" if interval == "5m" else "1d"):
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
        if interval == "5m":
            if t.minute % 5 or t.second or t.microsecond:
                raise ValueError("misaligned FYERS timestamp")
            # Only explicit zero-volume post-close placeholder slots observed in the host report.
            # Other out-of-session rows are still rejected by normalize_candles.
            if (candle_session_close(t.date(), s, contract) == time(15, 30)
                    and t.time() in (time(15, 30), time(15, 35))):
                if number(r[5], "volume", 0) != 0:
                    raise ValueError("nonzero-volume post-close candle; review provider session")
                excluded_postmarket.append(t.isoformat())
                continue
        rows.append(dict(zip(("timestamp", "open", "high", "low", "close", "volume"),
                             (t.isoformat(), *r[1:])), symbol=s))
    bars = normalize_candles(rows, s, interval == "1d", contract)
    valid = {b["t"] for b in completed(bars, at, interval == "1d", s, contract)}
    rows = [r for r in rows if timestamp(r["timestamp"]) in valid]
    if not rows:
        raise ValueError("no completed candles at as_of")
    return envelope("candles", "FYERS (request metadata supplied by host)", at, symbol=s,
                    source_symbol=requested_symbol, interval=interval, timestamp_kind="bar_start",
                    contract=contract, rows=rows, normalization={
                        "input_rows": len(raw), "output_rows": len(rows),
                        "excluded_zero_volume_postmarket": excluded_postmarket,
                        "excluded_incomplete_or_future_rows": len(bars)-len(rows)})
