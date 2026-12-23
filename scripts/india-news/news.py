#!/usr/bin/env python3
"""India market news monitor: Google News RSS (India edition) for the index or your stocks,
tagged (RBI, results, FII/DII, crude, global, regulatory...), newest first, in IST, and only what
is new since the last check. Standard library only. Reads headlines, never trades."""
import argparse
import os
import re
import sys
import urllib.parse
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "india-common"))
from inlib import IST, http_get, jload, jsave, now_ist, tpath, upcoming_expiries  # noqa: E402

TAGS = [
    ("results", r"\b(q[1-4]\s?(fy)?\d*|results?|earnings|net profit|net loss|revenue|ebitda|dividend|buyback)\b"),
    ("rbi", r"\b(rbi|mpc|repo rate|monetary policy|crr|slr)\b"),
    ("global", r"\b(fed|fomc|wall street|nasdaq|dow jones|s&p 500|us yields?|treasury|dollar index|gift nifty)\b"),
    ("crude", r"\b(crude|brent|opec|oil prices?)\b"),
    ("flows", r"\b(fii|fpi|dii|foreign (investors?|portfolio))\b"),
    ("regulatory", r"\b(sebi|nse circular|rbi (penalty|curbs)|usfda|cdsco|cci|ed raid|probe|penalty)\b"),
    ("macro", r"\b(inflation|cpi|wpi|gdp|iip|pmi|budget|tariff|trade deal|rupee|gst)\b"),
    ("deal", r"\b(acquisition|acquire|merger|demerger|stake|block deal|bulk deal|takeover|open offer)\b"),
    ("halt/ban", r"\b(f&o ban|ban period|circuit|suspend(ed)?|trading halt|delist)\b"),
    ("ipo", r"\b(ipo|listing|gmp|anchor investors?)\b"),
    ("rating", r"\b(upgrade|downgrade|target price|initiates coverage|brokerage|buy rating|sell rating)\b"),
]
HIGH = {"rbi", "regulatory", "halt/ban", "results"}

# Heuristics for a first-pass label only. "VERIFIED" is never assigned by this script: only Claude (or you)
# can say that, after opening the primary source and reading it.
SPECULATIVE = (r"\b(might|could|likely|unlikely|expected to|set to|poised|rumou?rs?|speculation|buzz|"
               r"reportedly|sources?|insiders?|eyes|eyeing|mulls?|plans? to|in talks|said to|tipped)\b")
PRIMARY_SOURCES = ("reserve bank of india", "rbi", "sebi", "pib", "press information bureau", "nse india",
                   "national stock exchange", "bse india", "bombay stock exchange", "ministry of finance",
                   "income tax department", "fda")


def impact(tags):
    """HIGH: results, RBI, regulatory, ban/halt. MEDIUM: any other tagged theme. LOW: untagged."""
    if HIGH & set(tags):
        return "HIGH"
    return "MEDIUM" if tags else "LOW"


def verification(title, source):
    """First-pass label from the wording and publisher. Not a fact check."""
    src = (source or "").lower()
    if any(p in src for p in PRIMARY_SOURCES):
        return "PRIMARY-SOURCE?"       # looks like an official body: still open it and read it
    if re.search(SPECULATIVE, title.lower()):
        return "SPECULATIVE"
    return "UNCONFIRMED"               # a media report nobody here has checked


def tag(title):
    low = title.lower()
    return [n for n, rx in TAGS if re.search(rx, low)]


def feed_url(query, hours):
    q = "%s when:%dh" % (query, max(1, hours))
    return "https://news.google.com/rss/search?q=%s&hl=en-IN&gl=IN&ceid=IN:en" % urllib.parse.quote(q)


def parse_rss(xml_text):
    root = ET.fromstring(xml_text)
    if root.tag != "rss" or root.find("channel") is None:
        raise ValueError("not an RSS feed")
    out = []
    for it in root.iter("item"):
        title = (it.findtext("title") or "").strip()
        link = (it.findtext("link") or "").strip()
        pub = it.findtext("pubDate")
        src = it.findtext("source") or ""
        try:
            when = parsedate_to_datetime(pub).astimezone(IST)
        except (TypeError, ValueError):
            when = None
        if title:
            out.append({"title": title, "link": link, "when": when, "source": src})
    return out


def fetch(query, hours):
    return parse_rss(http_get(feed_url(query, hours)).decode("utf-8", "ignore"))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--query", default='Nifty OR Sensex OR "Bank Nifty"')
    p.add_argument("--symbols", nargs="*", help="company names or NSE symbols, one feed each")
    p.add_argument("--hours", type=int, default=24)
    p.add_argument("--all", action="store_true", help="include items already shown")
    p.add_argument("--dry-run", action="store_true", help="don't update the seen-list")
    p.add_argument("--limit", type=int, default=15)
    p.add_argument("--rss-file", help="offline user-supplied RSS XML snapshot")
    a = p.parse_args(argv)

    state_path = tpath("state", "news_in.json")
    seen = set((jload(state_path, {}) or {}).get("seen", []))
    queries = [("MARKET", a.query)] + [(s.upper(), '%s stock NSE' % s) for s in (a.symbols or [])]
    if a.rss_file:
        queries = [("RSS SNAPSHOT", None)]
    succeeded = 0
    failed = 0
    cutoff = now_ist() - timedelta(hours=a.hours)
    new_seen = set(seen)

    for label, q in queries:
        try:
            if a.rss_file:
                with open(a.rss_file, encoding="utf-8-sig") as f:
                    items = parse_rss(f.read())
            else:
                items = fetch(q, a.hours)
            succeeded += 1
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("[%s] feed UNAVAILABLE: %s" % (label, e), file=sys.stderr)
            continue
        items = [i for i in items if i["when"] is None or i["when"] >= cutoff]
        items.sort(key=lambda i: i["when"] or cutoff, reverse=True)
        fresh = [i for i in items if a.all or i["link"] not in seen]
        print("\n== %s: %d new of %d in last %dh ==" % (label, len(fresh), len(items), a.hours))
        for i in fresh[:a.limit]:
            tg = tag(i["title"])
            flag = "!" if HIGH & set(tg) else " "
            ts = i["when"].strftime("%a %H:%M") if i["when"] else "--:--"
            print("%s %s IST  %-6s %-15s [%s]  %s  (%s)" % (flag, ts, impact(tg), verification(i["title"], i["source"]),
                                                           ",".join(tg) or "-", i["title"], i["source"]))
            print("      " + i["link"])
        for i in items:
            new_seen.add(i["link"])
        if not fresh:
            print("nothing new")

    if not succeeded:
        sys.exit("DATA UNAVAILABLE: no news feed could be read; no conclusion about headlines.")
    if failed:
        print("PARTIAL: %d feeds unavailable; coverage incomplete." % failed)
    exp = upcoming_expiries("NIFTY", n=1)[0]["date"]
    print("\nEvent calendar: next Nifty weekly expiry %s; Sensex weekly is Thursday; Bank Nifty is monthly only." % exp)
    print("DATA: %s; times are IST. Impact (HIGH/MEDIUM/LOW) " %
          ("SNAPSHOT/OFFLINE user-supplied RSS XML (not live)" if a.rss_file else "headlines from Google News (India edition), as published") +
          "comes from keyword tags. SPECULATIVE / UNCONFIRMED / PRIMARY-SOURCE? are wording-and-publisher "
          "heuristics, NOT fact checks: open the story, and for exchange or regulator news open the primary "
          "filing, before calling anything verified.")
    print("Nothing here is a trade signal.")
    if not a.dry_run:
        jsave(state_path, {"seen": sorted(new_seen)[-2000:]})


if __name__ == "__main__":
    main()
