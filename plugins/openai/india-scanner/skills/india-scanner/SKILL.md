---
name: india-scanner
description: "India chart scanner for NSE and BSE. Scans Nifty 50, Bank Nifty constituents, NSE F&O stocks or a custom list for 20-day breakouts and breakdowns, 20-day-average reclaims, oversold (RSI) and oversold bounces, bullish/bearish/sideways market structure, and the 15-minute opening-range breakout from 09:15 IST, with illustrative entry, stop-loss and target levels. Use when the user says scan the market, find setups, what is breaking out, opening range breakout, ORB, oversold stocks, build a watchlist, Nifty or Bank Nifty stocks to watch, F&O stocks, pre-market scan, bullish or bearish stocks, or at the start of an Indian trading day before news, options or planning."
argument-hint: "[nifty50|banknifty|fno]"
---

# India Scanner

Finds chart setups in Indian stocks and indices, then hands leads to `/india-trader-ai:india-news`,
`/india-trader-ai:india-options` and `/india-trader-ai:india-plan`.

## How to run it (read this first)

This skill includes its own executable and shared data. It does NOT run by itself: use the available Python/code execution tool (Bash when available). Python 3.8+ is required; no pip packages. Live fetches require permitted internet access.

1. Locate the actual directory containing this skill's loaded `SKILL.md` (whether installed from a marketplace, uploaded as a ZIP, or used from Claude Code). Its executable is `scripts/india-scanner/scan.py` relative to that directory. Do not use another similarly named plugin or assume a fixed install path.
2. Confirm the executable and `scripts/india-common/inlib.py` and `scripts/india-common/data/instruments.json` exist there. If not, report missing resources and stop; do not reconstruct the engine from memory. If the marketplace only exposes SKILL.md, use the individual self-contained skill ZIP from this release.
3. Check Python once (`python3 --version`, or `python --version` / `py -3 --version` on Windows). Run `scripts/india-common/diagnose.py` from this skill using its real path for offline package checks; add `--network` only to test permitted connectivity.
4. In the Bash examples below, set SKILL_DIR to the actual absolute skill directory first. If using another execution tool or PowerShell, substitute the real quoted executable path directly. No Claude-specific environment variable is required.
5. Set TRADER_DIR to the same absolute writable directory outside all installed skills/plugins and the source checkout for every invocation. The fallback `trader/` under a working directory is allowed only outside code trees for non-historical commands. If the host starts inside the installed skill, state writes fail closed without an external directory. Keep your existing live config and ledger together; never silently switch risk state. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: `universe nifty50` and `universe banknifty` return bundled SNAPSHOT lists only. Daily/ORB and F&O download require data; if Yahoo/NSE fails, report unavailable, not zero setups. With a user-provided OHLCV CSV, use --bars-csv FILE; do not invent bars.

## v1.3.0 structured handoff and historical safety

For every --as-of workflow, set TRADER_DIR explicitly to a fresh absolute external run directory (copy only the reviewed config/reference files; never the live ledger or old outputs). All stages share one as-of. Existing historical result files are never overwritten; reruns use a new directory. Do not use a historical run directory for live state writes. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

Use --bars-json FILE and --as-of ISO_TIMESTAMP for historical scanner runs; use a complete opening range. The signal_at timestamp is candle CLOSE, not the displayed start time. No future/incomplete bars are eligible. Saved candles support --interval 1m/3m/5m/10m/15m/30m/60m for ORB; --minutes must be a positive multiple of the interval (e.g. 30 for 10m/30m and 60 for 60m). For daily setups use --interval 1d/1w/1mo, requiring 25 completed bars; do not fabricate missing periods. The FYERS adapter supports --aggregate-to from compatible base bars; exclude incomplete terminal buckets. Defaults and Yahoo behavior are unchanged.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace example inputs with the user’s actual requested symbols and parameters.

```bash
python3 "${SKILL_DIR}/scripts/india-scanner/scan.py" universe nifty50           # list a universe (snapshot)
python3 "${SKILL_DIR}/scripts/india-scanner/scan.py" universe fno               # download NSE's F&O list with lot sizes
python3 "${SKILL_DIR}/scripts/india-scanner/scan.py" daily --universe nifty50   # daily-bar setups, structure, levels
python3 "${SKILL_DIR}/scripts/india-scanner/scan.py" orb --universe banknifty --at 10:15
python3 "${SKILL_DIR}/scripts/india-scanner/scan.py" orb --symbols NIFTY BANKNIFTY SENSEX
```

## What it computes

- `daily`: breakout20 / breakdown20 (close beyond the prior 20 sessions' high / low), reclaim20, oversold
  (RSI14 under 30), oversold-bounce, volume vs 20-day average, and **market structure**: bullish when the latest
  10 sessions make a higher swing high and low than the 10 before AND price is above a rising 20-day average;
  bearish for the mirror image; otherwise sideways.
- **Illustrative levels** for a directional setup: entry = last close, stop = 1.5 x ATR14 away, target = 2R.
  These come from the rule; they are not a recommendation. Say so every time.
- `orb`: opening range = first 15 minutes by default from 09:15 IST. LONG trigger = first completed selected-interval bar that
  CLOSES above the range high; SHORT = closes below the low. Stop = range midpoint, target = 2R.
- Symbols map to Yahoo as `SYMBOL.NS`; indices to `^NSEI`, `^NSEBANK`, `^BSESN`. Results go to
  `watchlist.json` in the external run directory.
- Always report the last completed candle start and completion time for every evaluated symbol,
  including no-setup/no-trigger results, using `evaluated_bars`. Keep unavailable symbols separate.

## Rules

- **Data is HISTORICAL/possibly delayed** (Yahoo Finance, unofficial). During market hours the last daily bar
  may be a partial session. Say that and tell the user to confirm on their broker.
- **Universe lists are a snapshot** typed from memory of the 2025 index lists; membership changes twice a year
  and companies get renamed or demerged. Verify against NSE's index factsheet or pass `--symbols`.
  `universe fno` is NSE's own list.
- A scan hit is a lead, not a signal. Never say a stock "will" do anything.
- For a bearish setup this plugin sizes only BUYING puts, never shorting or selling options.
- Give every idea with entry, stop, target, risk/reward and what would invalidate it.

## Offline CSV

Provide a CSV with columns `symbol,timestamp,open,high,low,close,volume`, ISO-8601 timestamps with explicit time zone (or dates for daily bars), actual historical observations and the correct symbol. Run daily or orb with `--symbols SYMBOL --bars-csv FILE`; use daily bars for daily and completed five-minute bars for orb. Label results SNAPSHOT/HISTORICAL, not live.

## Data integrity (applies to every answer)

- **Never invent a live price, premium, OI, IV, lot size, charge rate or date.** If it was not in a tool
  result, a user message or a source you opened, say it is unavailable.
- **Label every datum**: LIVE (fetched now, say the time), DELAYED, HISTORICAL, SNAPSHOT (user file), OFFLINE,
  SIMULATED, or THEORETICAL (model price). State the source and the as-of time next to it.
- **Separate facts, calculations and assumptions.** Say which is which.
- **Contract rules go stale.** Lot sizes, expiry days, trading hours and charge rates come from the dated
  `rules_banner` the tools print. Repeat that date and source, and tell the user to confirm on the NSE/BSE
  circular or their broker. If the date is more than 30 days old, call it stale.
- **Simulated results are frequencies in a model, never promises.**
- **Always give risk/reward and maximum loss** for any trade idea. Never place or promise to place a trade.
- Not SEBI-registered advice. Never claim to be a SEBI-registered investment adviser or research analyst.

## Risk disclosure

Derivatives trading in India carries a high risk of loss. SEBI's own studies found that most individual F&O
traders lose money. Options can expire worthless, and short options can lose far more than the premium. This
plugin is education and analysis software, not investment advice and not SEBI-registered research or advice.
It never connects to a broker and never places an order. Decide for yourself, and speak to a SEBI-registered
adviser if you need advice. F&O income is taxed as business income: ask a chartered accountant.
