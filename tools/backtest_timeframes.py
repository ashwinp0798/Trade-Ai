#!/usr/bin/env python3
"""Offline, independent ORB/option scenarios. No broker execution or risk-limit changes."""
import argparse
from collections import Counter
from datetime import datetime, timedelta
import json
from pathlib import Path
from types import SimpleNamespace
import sys

ROOT = Path(__file__).resolve().parents[1]
for module in ("india-common", "india-scanner", "india-plan"):
    sys.path.insert(0, str(ROOT/"scripts"/module))
from dataio import (INTRADAY, bar_end, completed, read_json, read_candles,
                    resample_candles, normalize_candles, timestamp)
from inlib import config, parse_hhmm, round_tick, is_trading_day, validate_state_path
from scan import orb_status
from plan import evaluate
from option_replay import replay_option


def run(req, folder):
    underlying = read_json(folder/req["underlying"])
    if underlying["interval"] != "1m":
        raise ValueError("underlying must be 1m")
    index, expiry, lot, strike_step = (req[k] for k in ("index","expiry","lot","strike_step"))
    if type(lot) is not int or lot < 1 or strike_step <= 0:
        raise ValueError("positive explicit lot and strike step required")
    at = timestamp(underlying["as_of"])
    if underlying["symbol"] != index:
        raise ValueError("underlying symbol mismatch")
    cfg = config()
    ranges = {"1m":15,"3m":15,"5m":15,"10m":30,"15m":15,"30m":30,"60m":60}
    output = []
    contracts = {}
    for c in req["contracts"]:
        key = (c["strike"],c["kind"])
        if key in contracts:
            raise ValueError("duplicate contract mapping")
        contracts[key] = (c["symbol"], read_candles(folder/c["file"],c["symbol"],interval="1m",
                                  contract={"expiry":expiry,"kind":c["kind"],"strike":c["strike"]}))
    for tf in INTRADAY:
        derived = resample_candles(underlying,tf)
        bars = normalize_candles(derived["rows"],index,interval=tf)
        for day in sorted({b["t"].date() for b in bars}):
            if not is_trading_day(day):
                continue
            signal = orb_status([b for b in bars if b["t"].date()==day],minutes=ranges[tf],interval=tf)
            base = dict(day=str(day),interval=tf,opening_range=ranges[tf],signal=signal)
            if "signal_at" not in signal:
                output.append(dict(base,status="NO_SIGNAL")); continue
            decision = timestamp(signal["signal_at"])
            kind = "CE" if signal["state"].startswith("LONG") else "PE"
            atm = int(signal["price"]/strike_step+0.5)*strike_step
            until = datetime.combine(day,parse_hhmm(cfg["flat_by"]),decision.tzinfo)
            for label,offset in (("ATM",0),("ITM1",-1 if kind=="CE" else 1),("OTM1",1 if kind=="CE" else -1)):
                strike=atm+offset*strike_step
                row=dict(base,kind=kind,strike=strike,moneyness=label,broker_execution=False,executed_pnl=None)
                output.append(row)
                if (strike,kind) not in contracts or until <= decision or until > at:
                    row.update(status="DATA_UNAVAILABLE",reason="missing contract or complete replay window"); continue
                sym, data=contracts[strike,kind]
                prior=[b for b in completed(data,decision,interval="1m") if bar_end(b,interval="1m")==decision]
                if len(prior)!=1 or prior[0]["v"]<=0:
                    row.update(status="DATA_UNAVAILABLE",reason="no traded option candle immediately before decision"); continue
                entry=prior[0]["c"]
                stop=round_tick(.8*entry); target=round_tick(1.5*entry)
                args=SimpleNamespace(index=index,kind=kind,expiry=expiry,lot=lot,strike=strike,entry=entry,
                                     stop=stop,target=target,spot=signal["price"],side="buy",max_lots=None,
                                     as_of=decision.isoformat(),day_state=None,step=strike_step)
                plan=evaluate(args,decision)
                row.update(contract_symbol=sym,entry=entry,stop=plan["stop"],target=target,
                           entry_reference_known_at=decision.isoformat(),risk=plan)
                if plan["verdict"]!="PASS":
                    row.update(status="RISK_BLOCKED",executed_pnl=0.0); continue
                try:
                    replay=replay_option(data,decision,until,entry,plan["stop"],target,lot,plan["lots"],cfg,interval="1m")
                    row.update(status=replay["status"],replay=replay,executed_pnl=replay["pnl"])
                except ValueError as e:
                    row.update(status="DATA_UNAVAILABLE",reason=str(e))
    return dict(data_source=underlying["source"], independent_scenarios=True, risk_config=cfg,
                lot=lot, lot_provenance=req["lot_provenance"], expiry=expiry,
                assumptions="First ORB close, next eligible 1m open plus slippage <= prior option close limit; 20% stop, 50% target; risk-blocked cases never replayed; no historical chain/news/portfolio ledger.",
                counts=dict(Counter(r["status"] for r in output)),scenarios=output)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("request",type=Path); p.add_argument("output",type=Path)
    a=p.parse_args()
    result=run(read_json(a.request),a.request.resolve().parent)
    validate_state_path(a.output).write_text(json.dumps(result,indent=2,allow_nan=False)+"\n")
    print(json.dumps(result["counts"],sort_keys=True))

if __name__=="__main__":
    main()
