#!/usr/bin/env python3
"""Run a single isolated scanner/news/options/risk/replay workflow from saved data.
No broker order API or shell commands. Never reuse stale output from an earlier run.
"""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from datetime import timedelta
sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts" / "india-common"))
from dataio import timestamp, now_ist, symbol
from inlib import validate_state_path

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("request", type=Path)
    p.add_argument("--output", type=Path, required=True, help="new run directory (must not exist)")
    p.add_argument("--config", type=Path, required=True, help="user-selected risk/charges configuration JSON")
    args = p.parse_args()
    req = json.loads(args.request.read_text(encoding="utf-8-sig"))
    at = timestamp(req["as_of"])
    mode = req["mode"]
    if mode not in ("live", "historical", "paper"):
        p.error("invalid mode")
    if at > now_ist() or (mode != "historical" and now_ist()-at > timedelta(minutes=10)):
        p.error("snapshot timestamp is future/stale for selected mode")
    if mode != "historical" and not req.get("day_state"):
        p.error("live/paper analysis requires same-date risk ledger")
    if type(req.get("allow_lot_override", False)) is not bool:
        p.error("allow_lot_override must be boolean")
    if "lot_source" in req and not isinstance(req["lot_source"], str):
        p.error("lot_source must be a string")
    lot_override_args = (["--allow-lot-override"] if req.get("allow_lot_override") is True else [])
    if "lot_source" in req:
        lot_override_args.extend(["--lot-source", req["lot_source"]])
    s = symbol(req["symbol"])
    try:
        out = validate_state_path(args.output)
    except (ValueError, OSError) as e:
        p.error(str(e))
    out.mkdir(parents=True, exist_ok=False)
    (out / "config.json").write_bytes(args.config.read_bytes())
    env = dict(os.environ, TRADER_DIR=str(out))
    report = dict(mode=mode, as_of=at.isoformat(), symbol=s, stages=[], status="INCOMPLETE",
                  broker_execution=False)
    def stage(name, filename, inputs, output_name):
        cmd = [sys.executable, str(ROOT / "scripts" / name / filename), *map(str, inputs)]
        r = subprocess.run(cmd, cwd=ROOT, env=env, capture_output=True, text=True, timeout=90)
        item = {"stage": name, "exit_code": r.returncode, "stdout": r.stdout, "stderr": r.stderr}
        report["stages"].append(item)
        path = out / output_name
        if path.is_file():
            item["result"] = json.loads(path.read_text(encoding="utf-8"))
        return r.returncode, item.get("result")
    def path(key):
        return str((args.request.resolve().parent / req[key]).resolve())
    common = ["--as-of", at.isoformat()]
    try:
        ret, signals = stage("india-scanner", "scan.py",
                             ["orb","--symbols",s,"--bars-json",path("underlying_candles"),"--interval",req.get("scanner_interval","5m"),"--minutes",req.get("opening_range_minutes",15),*common], "watchlist.json")
        if ret or not signals:
            report["status"]="DATA_UNAVAILABLE"; return
        signal = next((i for i in signals["items"] if "trigger" in i["state"]), None)
        if not signal:
            report["status"]="NO_SIGNAL"; return
        ret, headlines = stage("india-news","news.py",
                               ["--news-json",path("news"),"--dry-run",*common], "news.json")
        if ret or not headlines:
            report["status"]="NEWS_UNAVAILABLE"; return
        ret, chain = stage("india-options","options.py",
                           ["chain",s,"--source","json","--json",path("chain"),"--lot",req["lot"],*common], "chain.json")
        if ret or not chain or at-timestamp(chain["asof"]) > timedelta(minutes=5):
            report["status"]="CHAIN_UNAVAILABLE_OR_STALE"; return
        kind = "CE" if signal["state"] == "LONG trigger" else "PE"
        row = next((r for r in chain["rows"] if r["strike"]==req["strike"]),None)
        entry = row[kind].get("ltp") if row else None
        if entry is None or entry <= 0 or timestamp(chain["asof"]) < timestamp(signal["signal_at"]):
            report["status"]="PREMIUM_UNAVAILABLE"; return
        plan_args = ["--index",s,"--kind",kind,"--strike",req["strike"],"--expiry",chain["expiry"],
                     "--entry",entry,"--stop",req["stop"],"--target",req["target"],"--lot",req["lot"],*common]
        ret, plan = stage("india-plan","plan.py",["size","--spot",chain["spot"],*plan_args,*lot_override_args,*(["--day-state",path("day_state")] if req.get("day_state") else [])],"risk_plan.json")
        if not plan or (ret != 0 and plan["verdict"] != "BLOCK"):
            report["status"]="RISK_DATA_UNAVAILABLE"; return
        if plan["verdict"]=="BLOCK":
            report.update(status="RISK_BLOCKED",executed_pnl=0.0); return
        if mode=="historical" or (mode=="paper" and "replay_until" in req):
            ret, replay = stage("india-timemachine","timemachine.py",
                                [*plan_args,"--option-bars",path("option_candles"),"--option-symbol",req["option_symbol"],
                                 "--option-interval",req.get("option_interval","5m"),"--risk-plan",out/"risk_plan.json","--replay-until",req["replay_until"]],"replay.json")
            report["status"]="REPLAY_COMPLETE" if ret==0 and replay else "REPLAY_UNAVAILABLE"
            if replay: report["executed_pnl"]=replay["executed_pnl"]
        else:
            report["status"]="SNAPSHOT_PLAN_ONLY"
    finally:
        (out/"report.json").write_text(json.dumps(report,indent=2,allow_nan=False),encoding="utf-8")
        print("Report:",out/"report.json",report["status"])

if __name__=="__main__":
    main()
