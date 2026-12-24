#!/usr/bin/env python3
"""Turn a saved FYERS history tool result into trade-ai/1 JSON. Host supplies request metadata."""
import argparse
import json
from pathlib import Path
import sys
sys.dont_write_bytecode = True
from inlib import validate_state_path
from dataio import fyers_candles, timestamp, INTRADAY, INTERVALS, resample_candles

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--symbol", required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--interval", choices=INTRADAY + ("1d",), default="5m")
    p.add_argument("--aggregate-to", choices=INTERVALS)
    p.add_argument("--expiry")
    p.add_argument("--kind", choices=["CE", "PE"])
    p.add_argument("--strike", type=float)
    a = p.parse_args()
    contract = None
    if any(v is not None for v in (a.expiry, a.kind, a.strike)):
        if not all(v is not None for v in (a.expiry, a.kind, a.strike)):
            p.error("provide all contract fields")
        contract = dict(expiry=a.expiry, kind=a.kind, strike=a.strike)
    raw = json.loads(a.input.read_text(encoding="utf-8-sig"))
    out = fyers_candles(raw, a.symbol, timestamp(a.as_of), a.interval, contract)
    if a.aggregate_to:
        out = resample_candles(out, a.aggregate_to)
    validate_state_path(a.output).write_text(json.dumps(out, indent=2, allow_nan=False), encoding="utf-8")
    print(json.dumps(out["normalization"], sort_keys=True))
if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as e:
        sys.exit("DATA UNAVAILABLE: " + str(e))
