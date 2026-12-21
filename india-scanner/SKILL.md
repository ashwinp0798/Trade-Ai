---
name: india-scanner
description: 'India Chart Scanner. Scans Nifty 50, Bank Nifty constituents, NSE F&O stocks or your own list for setups using free Yahoo Finance bars: 20-day breakout, reclaim of the 20-day average, oversold (RSI), oversold bounce, volume vs average, and the 15-minute opening-range breakout from 09:15 IST (long and short triggers). Writes trader/watchlist.json. Use when the user says "scan the market", "find setups", "what is breaking out", "opening range breakout", "ORB", "oversold stocks", "build my watchlist", "which Nifty stocks", "F&O stocks to watch", "pre-market scan", or at the start of an Indian trading day before /india-news and /india-options.'
argument-hint: "[nifty50|banknifty|fno]"
---

# india-scanner

Tool (standard library, no keys; copy all `india-*` folders together):

```bash
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe nifty50            # list a universe
python3 "${CLAUDE_SKILL_DIR}/scan.py" universe fno                # download NSE's F&O list with lot sizes
python3 "${CLAUDE_SKILL_DIR}/scan.py" daily --universe nifty50    # pre-market: daily-bar setups
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --universe banknifty --at 10:15
python3 "${CLAUDE_SKILL_DIR}/scan.py" orb --symbols NIFTY BANKNIFTY SENSEX   # the indices themselves
```

## What it does

- `daily`: breakout20 (close above the prior 20 sessions' high), reclaim20, oversold (RSI14 under
  30), oversold-bounce, plus the day's volume versus its 20-day average.
- `orb`: opening range is the first 15 minutes from 09:15 IST. LONG trigger = the first completed
  5-minute bar that CLOSES above the range high; SHORT trigger = closes below the low.
- Symbols map to Yahoo as `SYMBOL.NS`; indices map to `^NSEI`, `^NSEBANK`, `^BSESN`.
- `trader/watchlist.json` feeds `/india-news` and the rest.

## Rules

- **The universe lists are a snapshot** typed from memory of the 2025 index lists. Index members
  change twice a year and companies get renamed or demerged (Tata Motors is left out for that
  reason). Verify against NSE's factsheet or pass `--symbols`. `universe fno` is the live list.
- **Yahoo data is free and unofficial**: it can lag, skip bars or rate-limit. Check against the
  broker before acting. The scan reads 5-minute bars, not ticks.
- **A scan hit is a lead, not a signal.** Check news and the option chain next.
- **A SHORT trigger is a bearish read.** The pack only sizes BUYING options, so that means looking
  at puts, with the same rules.
- Never say a stock "will" do anything.

## Safety

Education and tooling, not advice. Nothing here places an order.
