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
5. Set TRADER_DIR to the same absolute writable directory outside all installed skills/plugins and the source checkout for every invocation. The fallback `trader/` under a working directory is allowed only outside code trees for non-historical commands. If the host starts inside the installed skill, state writes fail closed without an external directory. Keep your existing live config and ledger together; never silently switch risk state. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: use --source synthetic with explicit --spot and --vol, only when the user accepts a hypothetical model. Never equate synthetic output with real history; for uploaded historical 5-minute OHLCV CSV use --source csv --bars-csv FILE.

## v1.3.0 structured handoff and historical safety

For every --as-of workflow, set TRADER_DIR explicitly to a fresh absolute external run directory (copy only the reviewed config/reference files; never the live ledger or old outputs). All stages share one as-of. Existing historical result files are never overwritten; reruns use a new directory. Do not use a historical run directory for live state writes. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

**Choose one mode.**

- Monte Carlo / theoretical repricing: omit all replay-only flags (especially `--risk-plan`). Copy the planner's contract, premium, stop, target and verified lot into the command; a simulation does not approve a trade. For historical simulation use `--as-of ISO_TIMESTAMP --lot VERIFIED_LOT --source csv --bars-json FILE` (or --bars-csv); prior-session training data only. Use --source synthetic only for explicitly hypothetical tests.
- Actual option-candle replay: any of `--risk-plan`, `--option-bars`, `--option-symbol`, `--replay-until`, `--option-interval` selects replay. Always supply `--as-of ISO_TIMESTAMP --replay-until ISO_TIMESTAMP`. For a non-BLOCK replay also supply `--option-bars FILE --option-symbol EXACT_PROVIDER_SYMBOL --lot VERIFIED_LOT`, and use `--risk-plan FILE` for risk-approved replay. The saved plan must be from india-plan with matching historical as-of/contract/entry/stop/target/lot and config. Without a plan the replay is hypothetical only. An identity-matched BLOCK plan gives zero executed P&L without option candles or a lot. Do not pass Monte Carlo-only --source, --bars-csv, --bars-json, --iv, --start or --scenarios to replay. Missing replay arguments are listed explicitly before state is written.
- OHLC fills are modeled, not actual execution; ambiguous bars use stop first. Set --option-interval to the saved option-candle interval (1m/3m/5m/10m/15m/30m/60m; default 5m). Replay cutoff aligns to the 09:15 session grid; Monte Carlo still uses 5-minute return slots.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace YYYY-MM-DD with a verified contract expiry and example numbers with explicitly supplied or sourced inputs.

```bash
python3 "${SKILL_DIR}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD \
    --entry 48 --stop 36 --target 72 --start 10:20 --scenarios
python3 "${SKILL_DIR}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD --entry 48 --stop 36 --target 72 --start 10:20 --source synthetic --spot 25728 --vol 0.13   # offline
# Option-candle replay: replace all placeholders with the matching saved historical plan and option data.
python3 "${SKILL_DIR}/scripts/india-timemachine/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD \
    --entry 48 --stop 36 --target 72 --lot VERIFIED_LOT --as-of AS_OF_ISO --replay-until CUTOFF_ISO \
    --risk-plan "${TRADER_DIR}/risk_plan.json" --option-bars OPTION_CANDLES_JSON --option-symbol EXACT_PROVIDER_SYMBOL
```

## How it works

1. Pulls the underlying's last 60 days of 5-minute bars (Yahoo: `^NSEI`, `^NSEBANK`, `^BSESN`, `SYMBOL.NS`) and
   keeps each bar's log-return by time of day.
2. Infers implied volatility from the entry premium, or checks supplied IV against the entry. Rejects inconsistent inputs (maximum difference Rs 0.05 or 1% of entry, whichever is larger; the model entry must also be strictly between stop and target).
3. Walks from the entry time to `flat_by` (default 15:15 IST), drawing a return per slot, moving spot and
   repricing with less time left. Stop and target are checked on the premium at each bar close. Theoretical exits assume idealized fills exactly at the crossed barrier; a flat exit uses the modeled close. These are gross results before charges/slippage, not actual fills.
4. Repeats 10,000 times (seed 1, repeatable) and replays each real past session's path on today's contract.
5. `--scenarios` adds a what-if grid: spot move (-1 to +1 percent) x time (now, +1h, flat-by) x IV (unchanged,
   -2, +2 vol points). The grid shows uncapped mark-to-model valuations, not exit P&L.

## How to present it

- Target first / stop first / neither, and gross mean, p10, median, p90 per lot in rupees. A near 50-50 result is a
  coin flip: say so. A long option that needs a big early move often shows a stop-first majority even when the
  mean is positive because the wins are larger; show both.
- **Say these are frequencies in a model, not probabilities of what will happen, and not guarantees.**

## Assumptions and limits (always disclose)

- **Underlying history is HISTORICAL** (Yahoo, unofficial, may lag). **Option prices are THEORETICAL
  Black-Scholes**, not historical option quotes: this tool does not have real past option premiums. "Historical
  option repricing" here means real past underlying paths repriced by the model.
- IV is held constant; a real IV crush or spike changes the result a lot. No gaps, halts, spreads, slippage or
  charges. Actual stop fills can gap through the stop and incur larger losses. 60 sessions never contained tomorrow's RBI policy, Fed night or budget.
- `--source synthetic` uses made-up normal returns: label it SIMULATED/OFFLINE and say it uses no real history.
- The tool checks entry/IV model consistency but does not independently market-verify spot, entry premium, stop or target.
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
