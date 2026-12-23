---
name: india-options
description: "India options desk for Nifty, Bank Nifty, Sensex, FinNifty, Midcap Nifty and NSE F&O stocks. Lists expiries with weekly/monthly rules and holiday shifts, loads an option chain from NSE, an NSE CSV or an offline Black-Scholes model, and shows the ITM3 to OTM3 strike ladder for calls and puts with premium, intrinsic vs time value, implied volatility, delta, gamma, vega, theta per lot, cost per lot and breakeven, plus ATM straddle, put-call ratio, open-interest walls, max pain, a Black-Scholes calculator, and expiry payoff for spreads, straddles and condors. Use for option chain, which strike, ITM ATM OTM, call or put, Greeks, PCR, max pain, straddle, expiry, lot size or breakeven questions."
argument-hint: "[NIFTY|BANKNIFTY|SENSEX|stock]"
---

# India Options Desk

The strike decides how much you pay, how fast time eats it, and how far the index must move. This puts every
strike side by side in rupees per lot.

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
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" expiries NIFTY
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" chain NIFTY --source nse                # live from NSE (often blocked)
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" chain NIFTY --source csv --csv oc.csv --spot 25728.55
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" chain NIFTY --source model --spot 25728.55 --iv 13   # THEORETICAL
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" ladder -n 3 --greeks
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" summary
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" price --kind CE --spot 25728 --strike 25800 --expiry 2026-12-22 --iv 13 --index NIFTY
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-options/options.py" payoff --legs "BUY CE 25700 130; SELL CE 25900 60" --index NIFTY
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
