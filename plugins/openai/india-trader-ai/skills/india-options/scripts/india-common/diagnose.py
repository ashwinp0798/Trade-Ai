#!/usr/bin/env python3
"""Check bundled files offline; optionally probe only the normal data hosts."""
import argparse
import json
import os
import sys
sys.dont_write_bytecode = True
from inlib import DATA, http_get, bs_price, instrument, tdir

VERSION = "1.3.0"
BUILD = "1.3.0-rc6"
MODULES = {"india-scanner": "scan.py", "india-news": "news.py",
           "india-options": "options.py", "india-plan": "plan.py",
           "india-timemachine": "timemachine.py"}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--network", action="store_true", help="optional direct network probes")
    a = p.parse_args()
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    print("India Trader AI packaged engine " + VERSION)
    print("Build: " + BUILD)
    ok = sys.version_info >= (3, 8)
    print("Python: %s (%s)" % ("PASS" if ok else "FAIL", sys.version.split()[0]))
    found = 0
    for name, script in MODULES.items():
        path = os.path.join(root, name, script)
        if os.path.isfile(path):
            found += 1
            print("PASS " + path)
    if not found:
        print("FAIL no executable found")
        ok = False
    for name in ("instruments.json", "holidays.json", "universe.json"):
        try:
            with open(os.path.join(DATA, name), encoding="utf-8") as f:
                if not json.load(f):
                    raise ValueError("empty JSON")
            print("PASS " + name)
        except (OSError, ValueError) as e:
            print("FAIL %s: %s" % (name, e))
            ok = False
    try:
        print("State directory: " + tdir())
        assert instrument("NIFTY")["lot"] > 0
        assert bs_price(100, 100, .1, .06, 0, .2, "CE") > 0
        print("PASS shared engine calculation")
    except (AssertionError, KeyError, TypeError, ValueError, OSError) as e:
        print("FAIL shared engine calculation: %s" % e)
        ok = False
    if a.network:
        for host in ("www.nseindia.com", "query1.finance.yahoo.com", "news.google.com"):
            try:
                http_get("https://" + host, timeout=5)
                print("PASS HTTP probe: " + host)
            except Exception as e:
                print("UNAVAILABLE %s: %s" % (host, e))
                ok = False
        print("Host probes do not verify market data APIs or quote freshness.")
    else:
        print("NOT TESTED live network (use --network explicitly)")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
