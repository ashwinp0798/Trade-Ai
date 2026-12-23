---
name: india-timemachine
description: "India Time Machine: simulation and scenario analysis for an option BUY before risking money. Runs 10,000 Monte Carlo sessions built from the underlying's own recent 5-minute bars (Nifty, Bank Nifty, Sensex, FinNifty or a stock), reprices the option with Black-Scholes at every bar so time decay is included, replays every past session's actual path, and prints the share of paths that hit target first, stop first, or neither by your flat-by time, in rupees per lot. Also prints a what-if grid of spot move, time passing and IV change. Use for what are the odds, simulate this trade, monte carlo, backtest, will theta kill it, scenario analysis, or after the trade planner passes."
argument-hint: "--index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 --entry 48 --stop 36 --target 72"
---

# India Time Machine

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
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
    --entry 48 --stop 36 --target 72 --start 10:20 --scenarios
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-timemachine/timemachine.py" ... --source synthetic --spot 25728 --vol 0.13   # offline
```

## How it works

1. Pulls the underlying's last 60 days of 5-minute bars (Yahoo: `^NSEI`, `^NSEBANK`, `^BSESN`, `SYMBOL.NS`) and
   keeps each bar's log-return by time of day.
2. Backs out implied volatility from the entry premium so the model starts at the user's price.
3. Walks from the entry time to `flat_by` (default 15:15 IST), drawing a return per slot, moving spot and
   repricing with less time left. Stop and target are checked on the premium at each bar close.
4. Repeats 10,000 times (seed 1, repeatable) and replays each real past session's path on today's contract.
5. `--scenarios` adds a what-if grid: spot move (-1 to +1 percent) x time (now, +1h, flat-by) x IV (unchanged,
   -2, +2 vol points).

## How to present it

- Target first / stop first / neither, and mean, p10, median, p90 per lot in rupees. A near 50-50 result is a
  coin flip: say so. A long option that needs a big early move often shows a stop-first majority even when the
  mean is positive because the wins are larger; show both.
- **Say these are frequencies in a model, not probabilities of what will happen, and not guarantees.**

## Assumptions and limits (always disclose)

- **Underlying history is HISTORICAL** (Yahoo, unofficial, may lag). **Option prices are THEORETICAL
  Black-Scholes**, not historical option quotes: this tool does not have real past option premiums. "Historical
  option repricing" here means real past underlying paths repriced by the model.
- IV is held constant; a real IV crush or spike changes the result a lot. No gaps, halts, spreads, slippage or
  charges. 60 sessions never contained tomorrow's RBI policy, Fed night or budget.
- `--source synthetic` uses made-up normal returns: label it SIMULATED/OFFLINE and say it uses no real history.
- The tool does not verify spot, entry premium, stop or target: they are the user's inputs.
- No buy or sell advice.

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
