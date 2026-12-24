---
name: india-options
description: "India options desk for Nifty, Bank Nifty, Sensex, FinNifty, Midcap Nifty and NSE F&O stocks. Lists expiries with weekly/monthly rules and holiday shifts, loads an option chain from NSE, an NSE CSV or an offline Black-Scholes model, and shows the ITM3 to OTM3 strike ladder for calls and puts with premium, intrinsic vs time value, implied volatility, delta, gamma, vega, theta per lot, cost per lot and breakeven, plus ATM straddle, put-call ratio, open-interest walls, max pain, a Black-Scholes calculator, and expiry payoff for spreads, straddles and condors. Use for option chain, which strike, ITM ATM OTM, call or put, Greeks, PCR, max pain, straddle, expiry, lot size or breakeven questions."
argument-hint: "[NIFTY|BANKNIFTY|SENSEX|stock]"
---

# India Options Desk

The strike decides how much you pay, how fast time eats it, and how far the index must move. This puts every
strike side by side in rupees per lot.

## How to run it (read this first)

This skill includes its own executable and shared data. It does NOT run by itself: use the available Python/code execution tool (Bash when available). Python 3.8+ is required; no pip packages. Live fetches require permitted internet access.

1. Locate the actual directory containing this skill's loaded `SKILL.md` (whether installed from a marketplace, uploaded as a ZIP, or used from Claude Code). Its executable is `scripts/india-options/options.py` relative to that directory. Do not use another similarly named plugin or assume a fixed install path.
2. Confirm the executable and `scripts/india-common/inlib.py` and `scripts/india-common/data/instruments.json` exist there. If not, report missing resources and stop; do not reconstruct the engine from memory. If the marketplace only exposes SKILL.md, use the individual self-contained skill ZIP from this release.
3. Check Python once (`python3 --version`, or `python --version` / `py -3 --version` on Windows). Run `scripts/india-common/diagnose.py` from this skill using its real path for offline package checks; add `--network` only to test permitted connectivity.
4. In the Bash examples below, set SKILL_DIR to the actual absolute skill directory first. If using another execution tool or PowerShell, substitute the real quoted executable path directly. No Claude-specific environment variable is required.
5. Set TRADER_DIR to the same absolute writable directory outside all installed skills/plugins and the source checkout for every invocation. The fallback `trader/` under a working directory is allowed only outside code trees for non-historical commands. If the host starts inside the installed skill, state writes fail closed without an external directory. Keep your existing live config and ledger together; never silently switch risk state. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: use --source csv --csv FILE --spot X with a user-supplied snapshot or --source model --spot X --iv Y for THEORETICAL prices. Both need an explicit spot; never assume a quote or silently substitute model prices.

## v1.3.0 structured handoff and historical safety

For every --as-of workflow, set TRADER_DIR explicitly to a fresh absolute external run directory (copy only the reviewed config/reference files; never the live ledger or old outputs). All stages share one as-of. Existing historical result files are never overwritten; reruns use a new directory. Do not use a historical run directory for live state writes. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

Use chain --source json --json FILE --as-of ISO_TIMESTAMP --lot VERIFIED_LOT, or CSV with an explicit export time and expiry. JSON option_chain and single-contract candles are distinct; never infer a full chain from candles. PCR and max pain require declared complete strike coverage and nonmissing OI. Model is hypothetical; unknown timestamp means no Greeks.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace YYYY-MM-DD with a verified contract expiry and example numbers with explicitly supplied or sourced inputs.

```bash
python3 "${SKILL_DIR}/scripts/india-options/options.py" expiries NIFTY
python3 "${SKILL_DIR}/scripts/india-options/options.py" chain NIFTY --source nse                # live from NSE (often blocked)
python3 "${SKILL_DIR}/scripts/india-options/options.py" chain NIFTY --source csv --csv oc.csv --spot 25728.55
python3 "${SKILL_DIR}/scripts/india-options/options.py" chain NIFTY --source model --spot 25728.55 --iv 13   # THEORETICAL
python3 "${SKILL_DIR}/scripts/india-options/options.py" ladder -n 3 --greeks
python3 "${SKILL_DIR}/scripts/india-options/options.py" summary
python3 "${SKILL_DIR}/scripts/india-options/options.py" price --kind CE --spot 25728 --strike 25800 --expiry YYYY-MM-DD --iv 13 --index NIFTY
python3 "${SKILL_DIR}/scripts/india-options/options.py" payoff --legs "BUY CE 25700 130; SELL CE 25900 60" --index NIFTY
```

Legs for `payoff`: `BUY|SELL CE|PE STRIKE PREMIUM [LOTS]`, separated by `;`. A straddle is a CE and a PE at the
same strike; a condor is four legs. The tool shows breakevens, max profit and max loss at expiry.

## Index facts the tool uses

Lot sizes and expiry days are in `scripts/india-common/data/instruments.json` with an as-of date and sources,
and the tools print that line. As of 2026-12-21: Nifty lot 65 (weekly Tuesday, monthly last Tuesday), Bank Nifty
30 (monthly only, last Tuesday), FinNifty 60 and Midcap Nifty 120 (monthly only), Sensex 20 (weekly Thursday,
monthly last Thursday). An expiry on a holiday moves to the previous trading day. One source says the Sensex lot
becomes 25 from the Jan 2027 contracts. From 7 Dec 2026 NSE F&O trades till 15:45 and index contracts expiring
that day stop at 15:30, settled on the 15:00 to 15:30 VWAP. **The exchanges revise these: always tell the user
the as-of date and to confirm on the circular.** 2027 holidays are not shipped; add them to
`trader/holidays.json` when NSE publishes them.

## ITM, ATM, OTM

Labels are strike-based as on an Indian chain: ATM is the strike nearest spot; ITM1/OTM1 is one step away
(50 on Nifty, 100 on Bank Nifty and Sensex). Calls: strikes below spot are ITM. Puts: the reverse. ITM costs
more (mostly intrinsic value, delta about 0.6 to 0.8); ATM has the most time value and gamma; OTM is cheap per
lot but all time value and needs a bigger move just to break even.

## Data labels (say them every time)

- `--source nse`: LIVE/near-live as of the chain's `asof` time. NSE often blocks scripts; if it fails, say so.
- `--source csv`: a SNAPSHOT from the user's NSE export; its age is unknown unless the user says.
- `--source model`: THEORETICAL Black-Scholes prices, NOT market quotes. Never describe them as live.
- Greeks, IV and breakevens are CALCULATIONS (Black-Scholes, 6 percent rate, no dividends), not exchange data.
  Implied volatility is backed out of the premium in the chain.

## Rules

- **Rupees per lot, not points.** Show cost per lot, breakeven, theta per lot per day.
- **Index options are European and cash-settled. Stock options are PHYSICALLY settled** in India: an ITM stock
  option held to expiry becomes a delivery obligation with heavy margin. Say it for every stock option.
- **Selling is not sized here.** Short options carry margin and open-ended loss: `payoff` shows the shape, the
  broker's margin calculator shows the margin.
- **OI, PCR and max pain are context, not predictions.** Price goes through them.
- **No picks.** Show trade-offs between strikes, with max loss for each. Never say which to buy.
- Expiry day: time value melts fastest; flag it.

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

For structured option-chain JSON, IV values are percent unless the envelope explicitly declares iv_unit="fraction". The normalized chain stores percent; do not infer units from value magnitude.
