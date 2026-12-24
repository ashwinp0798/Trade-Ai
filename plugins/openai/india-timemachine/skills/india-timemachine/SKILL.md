---
name: india-timemachine
description: "India Time Machine: simulation and scenario analysis for an option BUY before risking money. Runs 10,000 Monte Carlo sessions built from the underlying's own recent 5-minute bars (Nifty, Bank Nifty, Sensex, FinNifty or a stock), reprices the option with Black-Scholes at every bar so time decay is included, replays every past session's actual path, and prints the share of paths that hit target first, stop first, or neither by your flat-by time, in rupees per lot. Also prints a what-if grid of spot move, time passing and IV change. Use for what are the odds, simulate this trade, monte carlo, backtest, will theta kill it, scenario analysis, or after the trade planner passes."
argument-hint: "--index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD --entry 48 --stop 36 --target 72"
---

# India Time Machine

## How to run it (read this first)

This skill includes its own executable and shared data. It does NOT run by itself: use the available Python/code execution tool (Bash when available). Python 3.8+ is required; no pip packages. Live fetches require permitted internet access.

1. Locate the actual directory containing this skill's loaded `SKILL.md` (whether installed from a marketplace, uploaded as a ZIP, or used from Claude Code). Its executable is `scripts/india-timemachine/timemachine.py` relative to that directory. Do not use another similarly named plugin or assume a fixed install path.
2. Confirm the executable and `scripts/india-common/inlib.py` and `scripts/india-common/data/instruments.json` exist there. If not, report missing resources and stop; do not reconstruct the engine from memory. If the marketplace only exposes SKILL.md, use the individual self-contained skill ZIP from this release.
3. Check Python once (`python3 --version`, or `python --version` / `py -3 --version` on Windows). Run `scripts/india-common/diagnose.py` from this skill using its real path for offline package checks; add `--network` only to test permitted connectivity.
4. In the Bash examples below, set SKILL_DIR to the actual absolute skill directory first. If using another execution tool or PowerShell, substitute the real quoted executable path directly. No Claude-specific environment variable is required.
5. Keep the same writable working directory across all five skills in a session, or set TRADER_DIR to the same absolute writable location for every invocation. The default is `trader/` under the working directory. Do not write state inside an installed skill. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: use --source synthetic with explicit --spot and --vol, only when the user accepts a hypothetical model. Never equate synthetic output with real history; for uploaded historical 5-minute OHLCV CSV use --source csv --bars-csv FILE.

## v1.3.0 structured handoff and historical safety

Use a new writable run directory (or a common TRADER_DIR) for this workflow. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

Use --as-of ISO_TIMESTAMP --lot VERIFIED_LOT for historical simulations; prior-session training data only. For actual-candle replay supply --option-bars FILE --option-symbol SYMBOL --replay-until ISO_TIMESTAMP --risk-plan FILE and identical contract/entry/stop/target/lot. The risk plan must be from india-plan. OHLC fills are assumed, not actual execution; ambiguous bars use stop first. Without a plan this is hypothetical only. Set --option-interval to the saved option-candle interval (1m/3m/5m/10m/15m/30m/60m); the default is 5m. Replay cutoff aligns to the 09:15 session grid; Monte Carlo still uses 5-minute return slots.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace YYYY-MM-DD with a verified contract expiry and example numbers with explicitly supplied or sourced inputs.

```bash
python3 "${SKILL_DIR}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD \
    --entry 48 --stop 36 --target 72 --start 10:20 --scenarios
python3 "${SKILL_DIR}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD --entry 48 --stop 36 --target 72 --start 10:20 --source synthetic --spot 25728 --vol 0.13   # offline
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

## Offline historical bars

Use `--source csv --bars-csv FILE` with actual completed five-minute historical observations and columns `symbol,timestamp,open,high,low,close,volume`; timestamps must have explicit timezone offsets. The contract, current spot and entry premium must be supplied separately. Never present model premiums as actual historical option quotes.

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
