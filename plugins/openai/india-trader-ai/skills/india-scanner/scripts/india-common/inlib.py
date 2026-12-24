#!/usr/bin/env python3
"""Shared helpers for the India trader skills. Standard library only (Python 3.8+).

Holds: IST time, NSE/BSE calendar and F&O expiry rules, Black-Scholes pricing,
ITM/ATM/OTM labels, config, and best-effort Yahoo / NSE fetchers.
"""
import csv
import gzip
import io
import json
import math
import os
import time
import http.cookiejar
import urllib.parse
import urllib.request
from pathlib import Path
from datetime import date, datetime, time as dtime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data")
UA = ("Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36")

DEFAULT_CONFIG = {
    "slippage_per_unit": 0.0,      # assumed adverse premium per fill
    "rate": 0.06,                 # risk-free rate used in Black-Scholes (repo is about 6%)
    "div_yield": 0.0,
    "capital": 100000,            # Rs
    "max_loss_per_trade": 1000,   # Rs, measured at the stop, charges included
    "daily_loss_limit": 2000,     # Rs
    "max_trades_per_day": 3,
    "min_reward_risk": 1.5,
    "position_cap_pct": 50,       # max premium outlay as % of capital
    "entry_start": "09:30",       # no new entries before this (IST)
    "entry_end": "14:30",         # none after this
    "flat_by": "15:15",           # square off by this time (IST)
    "min_premium": 5.0,           # below this a warning: lottery ticket
    "costs_as_of": "rates below are ESTIMATES from web sources read 2026-12-21; they change: use your broker's charge calculator",
    # Rough cost model. Rates change: confirm with your broker's charge calculator.
    "costs": {
        "brokerage_per_order": 20.0,
        "stt_sell_pct": 0.10,     # on option premium, sell side (check current rate)
        "exch_txn_pct": 0.035,    # both sides, on premium turnover
        "sebi_pct": 0.0001,
        "stamp_buy_pct": 0.003,
        "gst_pct": 18.0,          # on brokerage + exchange + SEBI charges
    },
}

ALIASES = {"NIFTY50": "NIFTY", "NIFTY 50": "NIFTY", "NIFTYBANK": "BANKNIFTY",
           "BANK NIFTY": "BANKNIFTY", "NIFTY BANK": "BANKNIFTY", "BANK": "BANKNIFTY",
           "NIFTYFINSERVICE": "FINNIFTY", "FIN NIFTY": "FINNIFTY"}
WEEKDAY = {"MON": 0, "TUE": 1, "WED": 2, "THU": 3, "FRI": 4}
DAYNAME = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


# ---------- files and config ----------

STATE_MARKER = ".trade-ai-run.json"
RUN_OUTPUTS = ("watchlist.json", "news.json", "chain.json", "risk_plan.json",
               "order.json", "replay.json", "simulation.json", "state/day.json",
               "state/news_in.json")


def validate_state_path(path):
    """Return an absolute path outside installed skills/plugins and source trees."""
    raw = Path(os.path.abspath(os.path.expanduser(os.fspath(path))))
    resolved = raw.resolve()
    code_root = Path(HERE).resolve().parents[1]
    protected = [code_root]
    if os.name != "nt":
        protected.append(Path("/mnt/skills"))
    for key in ("CLAUDE_PLUGIN_ROOT", "CLAUDE_SKILL_DIR"):
        val = os.environ.get(key)
        if val and Path(val).is_absolute():
            protected.append(Path(val).resolve())
    for candidate in (raw, resolved):
        for parent in (candidate, *candidate.parents):
            if parent in protected or (
                (parent / "SKILL.md").is_file() and (parent / "scripts").is_dir()
            ) or any((parent / marker).is_file() for marker in (
                ".claude-plugin/plugin.json", ".claude-plugin/marketplace.json",
                ".codex-plugin/plugin.json", ".agents/plugins/marketplace.json"
            )):
                raise ValueError("STATE DIRECTORY: refusing state inside installed skill/plugin or source tree: %s. "
                                 "Set TRADER_DIR to an absolute writable directory outside it." % candidate)
    return resolved


def tdir():
    supplied = os.environ.get("TRADER_DIR")
    if supplied is not None:
        if not supplied.strip() or not Path(supplied).expanduser().is_absolute():
            raise ValueError("STATE DIRECTORY: TRADER_DIR must be a nonblank absolute writable directory")
        path = supplied
    else:
        path = Path.cwd() / "trader"
    result = validate_state_path(path)
    if result.exists() and not result.is_dir():
        raise ValueError("STATE DIRECTORY: not a directory: %s" % result)
    return str(result)


def tpath(*parts):
    root = Path(tdir())
    dest = validate_state_path(root.joinpath(*parts))
    if dest != root and root not in dest.parents:
        raise ValueError("STATE DIRECTORY: state path escapes TRADER_DIR: %s" % dest)
    return str(dest)


def jload(path, default=None):
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def jsave(path, obj, *, exclusive=False):
    path = validate_state_path(path)
    # Serialize before opening so a serialization failure cannot truncate a result.
    payload = json.dumps(obj, indent=2, ensure_ascii=False, default=str)
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        with path.open("x" if exclusive else "w", encoding="utf-8") as f:
            f.write(payload)
    except FileExistsError:
        if exclusive:
            raise ValueError("STATE DIRECTORY: historical result already exists: %s. "
                             "Use a new TRADER_DIR; existing result preserved." % path)
        raise


def prepare_run(historical_at=None):
    """Bind historical writers to a fresh external run directory and one as-of."""
    root = tdir()
    marker = Path(tpath(STATE_MARKER))
    if historical_at is None:
        if marker.exists():
            raise ValueError("STATE DIRECTORY: historical run cannot be used for live state writes. "
                             "Select your normal external TRADER_DIR.")
        return root
    if "TRADER_DIR" not in os.environ:
        raise ValueError("STATE DIRECTORY: --as-of output requires explicit absolute TRADER_DIR "
                         "for a fresh historical run outside the installed plugin")
    record = {"mode": "historical", "as_of": historical_at.astimezone(IST).isoformat()}
    if marker.exists():
        if jload(marker) != record:
            raise ValueError("STATE DIRECTORY: run is bound to another as-of (or invalid marker). "
                             "Choose a new TRADER_DIR; existing results preserved.")
    else:
        existing = [name for name in RUN_OUTPUTS if Path(tpath(*name.split("/"))).exists()]
        if existing:
            raise ValueError("STATE DIRECTORY: historical run cannot reuse existing state/results (%s). "
                             "Choose a new TRADER_DIR; existing results preserved." % ", ".join(existing))
        jsave(marker, record, exclusive=True)
    return root


def config():
    cfg = json.loads(json.dumps(DEFAULT_CONFIG))
    path = tpath("config.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        if not isinstance(user, dict):
            raise ValueError("invalid risk configuration")
    else:
        user = {}
    for k, v in user.items():
        if isinstance(v, dict) and isinstance(cfg.get(k), dict):
            cfg[k].update(v)
        else:
            cfg[k] = v
    return cfg


def now_ist():
    return datetime.now(IST)


def parse_hhmm(s):
    h, m = s.split(":")
    return dtime(int(h), int(m))


# ---------- instruments, holidays, expiries ----------

def instruments():
    base = jload(os.path.join(DATA, "instruments.json"), {}) or {}
    base.update(jload(tpath("instruments.json"), {}) or {})
    return base


def rules_meta():
    m = jload(os.path.join(DATA, "instruments.json"), {}) or {}
    return m.get("_as_of"), m.get("_sources", [])


def rules_banner(today=None):
    """One line saying where the lot/expiry rules came from and how old they are."""
    as_of, srcs = rules_meta()
    today = today or now_ist().date()
    if not as_of:
        return "Contract rules: no 'as of' date recorded. VERIFY lot sizes and expiry days with the exchange."
    try:
        age = (today - date.fromisoformat(as_of)).days
    except ValueError:
        age = None
    msg = "Contract rules (lot sizes, expiry days) as of %s" % as_of
    if srcs:
        msg += ", from: " + "; ".join(srcs)
    if age is not None and age < 0:
        msg += ". POST-DATES analysis: historical contract rules need separate confirmation."
    elif age is not None and age > 30:
        msg += ". STALE (%d days old): verify with the current NSE/BSE circular before relying on it." % age
    else:
        msg += ". The exchanges revise these: confirm before trading."
    return msg


def fno_lots():
    """Stock F&O lot sizes cached by `scan.py universe fno` (empty if never fetched)."""
    return jload(tpath("state", "fno_lots.json"), {}) or {}


def instrument(name):
    n = name.strip().upper()
    n = ALIASES.get(n, n)
    ins = instruments()
    if n in ins and not n.startswith("_"):
        d = dict(ins[n])
        d["name"] = n
        d["is_index"] = True
        return d
    lots = fno_lots()
    return {"name": n, "is_index": False, "exchange": "NSE", "yahoo": n + ".NS",
            "nse_symbol": n, "lot": lots.get(n), "step": None, "weekly": False,
            "expiry_weekday": "TUE"}


def holidays():
    h = jload(os.path.join(DATA, "holidays.json"), {}) or {}
    h.update({k: v for k, v in (jload(tpath("holidays.json"), {}) or {}).items()})
    out = set()
    for k, v in h.items():
        if isinstance(v, list):
            out.update(v)
    return out


def calendar_known(d):
    """Bundled NSE regular-session calendars or explicit user-supplied year."""
    h = jload(os.path.join(DATA, "holidays.json"), {}) or {}
    h.update(jload(tpath("holidays.json"), {}) or {})
    values = h.get(str(d.year))
    try:
        return isinstance(values, list) and bool(values) and all(date.fromisoformat(v).year == d.year for v in values)
    except (TypeError, ValueError):
        return False


def is_trading_day(d):
    return d.weekday() < 5 and d.isoformat() not in holidays()


def roll_back(d):
    """Expiry on a holiday moves to the previous trading day."""
    while not is_trading_day(d):
        d -= timedelta(days=1)
    return d


def next_trading_day(d):
    d += timedelta(days=1)
    while not is_trading_day(d):
        d += timedelta(days=1)
    return d


def last_weekday_of_month(y, m, wd):
    d = date(y + (m == 12), m % 12 + 1, 1) - timedelta(days=1)
    while d.weekday() != wd:
        d -= timedelta(days=1)
    return d


def upcoming_expiries(index, frm=None, n=6):
    """Next n expiries as dicts: date, kind (weekly/monthly), raw (before holiday shift)."""
    inst = instrument(index)
    frm = frm or now_ist().date()
    wd = WEEKDAY[inst.get("expiry_weekday", "TUE")]
    raws = set()
    if inst.get("weekly"):
        d = frm - timedelta(days=7)
        for _ in range((n + 3) * 7):
            if d.weekday() == wd:
                raws.add(d)
            d += timedelta(days=1)
    y, m = frm.year, frm.month
    for _ in range(n + 3):
        raws.add(last_weekday_of_month(y, m, wd))
        y, m = y + (m == 12), m % 12 + 1
    out = {}
    for raw in raws:
        if not calendar_known(raw):
            continue
        real = roll_back(raw)
        if not calendar_known(real) or real < frm:
            continue
        monthly = raw == last_weekday_of_month(raw.year, raw.month, wd)
        out[real] = {"date": real, "raw": raw, "kind": "monthly" if monthly else "weekly",
                     "shifted": real != raw}
    if not out:
        raise ValueError("expiry calendar unavailable for requested year; provide verified holidays")
    return [out[k] for k in sorted(out)][:n]


def years_to(expiry, now=None):
    """Calendar-year fraction to 15:30 IST on the expiry date."""
    now = now or now_ist()
    end = datetime.combine(expiry, dtime(15, 30), tzinfo=IST)
    return max((end - now).total_seconds(), 0.0) / (365.0 * 86400.0)


def session_state(now=None):
    now = now or now_ist()
    if not is_trading_day(now.date()):
        return "closed (holiday/weekend)"
    t = now.time()
    if t < dtime(9, 0):
        return "closed (before pre-open)"
    if t < dtime(9, 15):
        return "pre-open"
    if t < dtime(15, 30):
        return "open"
    if t < dtime(15, 45):
        return "close window (F&O till 15:45; expiring index contracts stop 15:30)"
    return "closed"


# ---------- Black-Scholes ----------

def _N(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _n(x):
    return math.exp(-0.5 * x * x) / math.sqrt(2.0 * math.pi)


def bs_price(S, K, T, r, q, sig, kind):
    if T <= 0 or sig <= 0:
        return max(S - K, 0.0) if kind == "CE" else max(K - S, 0.0)
    sq = sig * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sig * sig) * T) / sq
    d2 = d1 - sq
    if kind == "CE":
        return S * math.exp(-q * T) * _N(d1) - K * math.exp(-r * T) * _N(d2)
    return K * math.exp(-r * T) * _N(-d2) - S * math.exp(-q * T) * _N(-d1)


def bs_greeks(S, K, T, r, q, sig, kind):
    """delta, gamma, vega (per 1 vol point), theta (per calendar day)."""
    if T <= 0 or sig <= 0:
        itm = (S > K) if kind == "CE" else (S < K)
        return {"delta": (1.0 if kind == "CE" else -1.0) if itm else 0.0,
                "gamma": 0.0, "vega": 0.0, "theta": 0.0}
    sq = sig * math.sqrt(T)
    d1 = (math.log(S / K) + (r - q + 0.5 * sig * sig) * T) / sq
    d2 = d1 - sq
    eq, er = math.exp(-q * T), math.exp(-r * T)
    gamma = eq * _n(d1) / (S * sq)
    vega = S * eq * _n(d1) * math.sqrt(T) / 100.0
    common = -(S * eq * _n(d1) * sig) / (2.0 * math.sqrt(T))
    if kind == "CE":
        delta = eq * _N(d1)
        theta = common - r * K * er * _N(d2) + q * S * eq * _N(d1)
    else:
        delta = eq * (_N(d1) - 1.0)
        theta = common + r * K * er * _N(-d2) - q * S * eq * _N(-d1)
    return {"delta": delta, "gamma": gamma, "vega": vega, "theta": theta / 365.0}


def implied_vol(price, S, K, T, r, q, kind):
    """Bisection. Returns None when price is outside what the model can explain."""
    if price is None or price <= 0 or T <= 0:
        return None
    lo, hi = 0.01, 5.0
    if bs_price(S, K, T, r, q, lo, kind) - price > 0:
        return None
    if bs_price(S, K, T, r, q, hi, kind) - price < 0:
        return None
    for _ in range(100):
        mid = 0.5 * (lo + hi)
        if bs_price(S, K, T, r, q, mid, kind) > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# ---------- ITM / ATM / OTM ----------

def atm_strike(spot, step):
    return round(spot / step) * step


def moneyness(kind, strike, spot, step):
    """Strike-based label used on Indian option chains: ATM, ITM1.., OTM1.."""
    k = int(round((strike - atm_strike(spot, step)) / step))
    if k == 0:
        return "ATM"
    if kind == "CE":
        return "ITM%d" % (-k) if k < 0 else "OTM%d" % k
    return "ITM%d" % k if k > 0 else "OTM%d" % (-k)


def infer_step(strikes, spot):
    near = sorted(sorted(strikes), key=lambda s: abs(s - spot))[:12]
    near.sort()
    diffs = [round(b - a, 4) for a, b in zip(near, near[1:]) if b - a > 0]
    if not diffs:
        return 50.0
    return max(set(diffs), key=diffs.count)


def round_tick(x, tick=0.05):
    return round(round(x / tick) * tick, 2)


# ---------- charges (rough estimate) ----------

def charges(buy_value, sell_value, cfg=None):
    c = (cfg or config())["costs"]
    brokerage = 2 * c["brokerage_per_order"]
    stt = sell_value * c["stt_sell_pct"] / 100.0
    exch = (buy_value + sell_value) * c["exch_txn_pct"] / 100.0
    sebi = (buy_value + sell_value) * c["sebi_pct"] / 100.0
    stamp = buy_value * c["stamp_buy_pct"] / 100.0
    gst = (brokerage + exch + sebi) * c["gst_pct"] / 100.0
    return brokerage + stt + exch + sebi + stamp + gst


# ---------- network ----------

def _read(resp):
    data = resp.read()
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return data


def http_get(url, headers=None, timeout=20):
    h = {"User-Agent": UA}
    h.update(headers or {})
    req = urllib.request.Request(url, headers=h)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return _read(r)


def yahoo_bars(symbol, interval="5m", rng="60d"):
    """OHLCV bars from Yahoo's chart endpoint (unofficial, can lag or rate-limit).
    Times are returned in IST."""
    url = "https://query1.finance.yahoo.com/v8/finance/chart/%s?interval=%s&range=%s" % (
        urllib.parse.quote(symbol), interval, rng)
    j = json.loads(http_get(url).decode("utf-8"))
    res = (j.get("chart", {}).get("result") or [None])[0]
    if not res:
        raise RuntimeError("Yahoo returned no data for %s" % symbol)
    ts = res.get("timestamp") or []
    q = res["indicators"]["quote"][0]
    bars = []
    for i, t in enumerate(ts):
        c = q["close"][i]
        if c is None:
            continue
        o, h, l, v = (q[k][i] for k in ("open", "high", "low", "volume"))
        if any(x is None for x in (o, h, l, v)):
            continue
        bars.append({"t": datetime.fromtimestamp(t, IST), "o": o, "h": h, "l": l, "c": c, "v": v})
    return bars


def nse_json(url, warm="https://www.nseindia.com/option-chain"):
    """GET JSON from nseindia.com. NSE needs a browser-like session cookie and often
    blocks scripts, so treat failure as normal and use the CSV or model fallback."""
    cj = http.cookiejar.CookieJar()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    hdr = {"User-Agent": UA, "Accept": "application/json,text/plain,*/*",
           "Accept-Language": "en-US,en;q=0.9", "Referer": warm}
    op.open(urllib.request.Request(warm, headers=hdr), timeout=20).read()
    time.sleep(1.0)
    with op.open(urllib.request.Request(url, headers=hdr), timeout=20) as r:
        return json.loads(_read(r).decode("utf-8"))


def fetch_fno_lots():
    """NSE's F&O lot-size file -> {SYMBOL: lot}. Best effort, cached by the scanner."""
    raw = http_get("https://nsearchives.nseindia.com/content/fo/fo_mktlots.csv",
                   {"Referer": "https://www.nseindia.com/"}).decode("utf-8", "ignore")
    out = {}
    for row in csv.reader(io.StringIO(raw)):
        if len(row) < 3 or row[1].strip().upper() in ("SYMBOL", ""):
            continue
        try:
            out[row[1].strip().upper()] = int(row[2].strip())
        except ValueError:
            continue
    return out


# ---------- small stats ----------

def mean(xs):
    xs = list(xs)
    return sum(xs) / len(xs) if xs else 0.0


def percentile(xs, p):
    xs = sorted(xs)
    if not xs:
        return 0.0
    k = (len(xs) - 1) * p / 100.0
    f, c = int(math.floor(k)), int(math.ceil(k))
    return xs[f] if f == c else xs[f] + (xs[c] - xs[f]) * (k - f)


def table(rows, cols):
    """Plain-text table. cols = [(header, key, width, align)]."""
    def cell(v, w, a):
        s = "" if v is None else str(v)
        return s.ljust(w) if a == "l" else s.rjust(w)
    lines = ["  ".join(cell(h, w, a) for h, _, w, a in cols)]
    lines.append("  ".join("-" * w for _, _, w, _ in cols))
    for r in rows:
        lines.append("  ".join(cell(r.get(k), w, a) for _, k, w, a in cols))
    return "\n".join(lines)


def read_bars_csv(path, symbol, daily=False):
    """Backward-compatible entry point for validated CSV or structured JSON."""
    from dataio import read_candles
    return read_candles(path, symbol, daily)
