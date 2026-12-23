---
name: india-scanner
description: "India chart scanner for NSE and BSE. Scans Nifty 50, Bank Nifty constituents, NSE F&O stocks or a custom list for 20-day breakouts and breakdowns, 20-day-average reclaims, oversold (RSI) and oversold bounces, bullish/bearish/sideways market structure, and the 15-minute opening-range breakout from 09:15 IST, with illustrative entry, stop-loss and target levels. Use when the user says scan the market, find setups, what is breaking out, opening range breakout, ORB, oversold stocks, build a watchlist, Nifty or Bank Nifty stocks to watch, F&O stocks, pre-market scan, bullish or bearish stocks, or at the start of an Indian trading day before news, options or planning."
argument-hint: "[nifty50|banknifty|fno]"
---

# India Scanner

Finds chart setups in Indian stocks and indices, then hands leads to `/india-trader-ai:india-news`,
`/india-trader-ai:india-options` and `/india-trader-ai:india-plan`.

## How to run it (read this first)

The Python in `scripts/` is supporting code. It does NOT run by itself: you run it with the Bash tool, and
the user will see a permission prompt. Prerequisites: Python 3.8+ on PATH (`python3` on macOS/Linux; on
Windows try `python` or `py -3`), nothing to pip install, and internet access only for live data.

1. Check Python once: `python3 --version` (then `python --version`, then `py -3 --version`).
2. Run the tool with the real path, quoted because Windows paths can contain spaces.
3. Report the tool's output as it printed it. Never edit its numbers or fill gaps from memory.
4. If Python or the network is unavailable, SAY SO. Then either stop, or do the analysis by hand with web
   search, and label every figure by source and time, mark hand calculations "approximate", and never present
   them as tool output.
5. Files the tools write go to `trader/` in the working directory (set `TRADER_DIR` to change it).

## Commands

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-scanner/scan.py" universe nifty50           # list a universe (snapshot)
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-scanner/scan.py" universe fno               # download NSE's F&O list with lot sizes
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-scanner/scan.py" daily --universe nifty50   # daily-bar setups, structure, levels
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-scanner/scan.py" orb --universe banknifty --at 10:15
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-scanner/scan.py" orb --symbols NIFTY BANKNIFTY SENSEX
```

## What it computes

- `daily`: breakout20 / breakdown20 (close beyond the prior 20 sessions' high / low), reclaim20, oversold
  (RSI14 under 30), oversold-bounce, volume vs 20-day average, and **market structure**: bullish when the latest
  10 sessions make a higher swing high and low than the 10 before AND price is above a rising 20-day average;
  bearish for the mirror image; otherwise sideways.
- **Illustrative levels** for a directional setup: entry = last close, stop = 1.5 x ATR14 away, target = 2R.
  These come from the rule; they are not a recommendation. Say so every time.
- `orb`: opening range = first 15 minutes from 09:15 IST. LONG trigger = first completed 5-minute bar that
  CLOSES above the range high; SHORT = closes below the low. Stop = range midpoint, target = 2R.
- Symbols map to Yahoo as `SYMBOL.NS`; indices to `^NSEI`, `^NSEBANK`, `^BSESN`. Results go to
  `trader/watchlist.json`.

## Rules

- **Data is HISTORICAL/possibly delayed** (Yahoo Finance, unofficial). During market hours the last daily bar
  may be a partial session. Say that and tell the user to confirm on their broker.
- **Universe lists are a snapshot** typed from memory of the 2025 index lists; membership changes twice a year
  and companies get renamed or demerged. Verify against NSE's index factsheet or pass `--symbols`.
  `universe fno` is NSE's own list.
- A scan hit is a lead, not a signal. Never say a stock "will" do anything.
- For a bearish setup this plugin sizes only BUYING puts, never shorting or selling options.
- Give every idea with entry, stop, target, risk/reward and what would invalidate it.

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
