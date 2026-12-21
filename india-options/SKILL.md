---
name: india-options
description: 'India Options Desk. Option chain, ITM / ATM / OTM strike ladder, OI summary and payoff for Nifty, Bank Nifty, Sensex, FinNifty, Midcap Nifty and NSE F&O stocks. Lists upcoming expiries with the 2026 rules (Nifty weekly Tuesday, Sensex weekly Thursday, Bank Nifty monthly only, holiday shifts), loads the chain from NSE or an NSE CSV (or builds a Black-Scholes model chain offline), shows each call and put from ITM3 to OTM3 with premium, intrinsic vs time value, IV, delta, theta per lot per day, cost per lot and breakeven, plus ATM straddle, PCR, highest-OI strikes and max pain, a Black-Scholes calculator, and expiry payoff for spreads, straddles and condors. Use when the user says "option chain", "which strike", "ITM ATM OTM", "call or put", "Nifty option", "Bank Nifty expiry", "Sensex option", "F&O", "PCR", "max pain", "straddle", "what is the premium", "breakeven", "lot size", "when does it expire", or before /india-plan.'
argument-hint: "[NIFTY|BANKNIFTY|SENSEX|stock]"
---

# india-options

The strike you pick decides how much you pay, how fast time eats it, and how far the
index must move. This skill puts every strike side by side, in rupees per lot, so the
choice is arithmetic and not a guess.

Tool (Python 3.8+, standard library, no keys). Copy ALL the `india-*` folders together,
because the tools share `india-common/`:

```bash
python3 "${CLAUDE_SKILL_DIR}/options.py" expiries NIFTY
python3 "${CLAUDE_SKILL_DIR}/options.py" chain NIFTY --source nse               # live from NSE (often blocked)
python3 "${CLAUDE_SKILL_DIR}/options.py" chain NIFTY --source csv --csv oc.csv --spot 25728
python3 "${CLAUDE_SKILL_DIR}/options.py" chain NIFTY --source model --spot 25728 --iv 13   # THEORETICAL
python3 "${CLAUDE_SKILL_DIR}/options.py" ladder -n 3
python3 "${CLAUDE_SKILL_DIR}/options.py" summary
python3 "${CLAUDE_SKILL_DIR}/options.py" price --kind CE --spot 25728 --strike 25800 --expiry 2026-12-22 --iv 13 --index NIFTY
python3 "${CLAUDE_SKILL_DIR}/options.py" payoff --legs "BUY CE 25700 130; SELL CE 25900 60" --index NIFTY
```

## Index facts the tool uses (checked 2026-12-21; the exchanges revise them)

| index | exchange | lot | expiry |
| --- | --- | --- | --- |
| Nifty 50 | NSE | 65 | weekly Tuesday + monthly (last Tuesday) |
| Bank Nifty | NSE | 30 | monthly only (last Tuesday) |
| FinNifty | NSE | 60 | monthly only |
| Midcap Nifty | NSE | 120 | monthly only |
| Sensex | BSE | 20 | weekly Thursday + monthly (last Thursday) |

An expiry on a trading holiday moves to the previous trading day (the tool applies
`india-common/data/holidays.json`; 2027 is empty until NSE publishes it, so add it in
`trader/holidays.json`). One source says the Sensex lot becomes 25 from the Jan 2027
contracts: confirm against the BSE circular. Override anything in `trader/instruments.json`.

From 7 Dec 2026 NSE F&O trades until 15:45, but index contracts expiring that day stop at
15:30 and settle on the 15:00 to 15:30 VWAP.

## ITM, ATM, OTM

Labels are strike-based, as on an Indian option chain. ATM is the strike nearest spot;
ITM1 / OTM1 is one strike step away (50 on Nifty, 100 on Bank Nifty and Sensex).

- Call: strikes below spot are ITM, above are OTM. Put: the reverse.
- ITM costs more, mostly intrinsic value, delta near 0.6 to 0.8, decays less in percentage terms.
- ATM is the most time value and the highest gamma.
- OTM is cheap per lot but all time value: it needs a bigger move just to break even, and it
  can expire worthless. A far-OTM weekly is closer to a lottery ticket than a trade.

## What it reads and writes

- `trader/chain.json`: spot, expiry, source, strike step, lot, and every strike's CE/PE
  (ltp, OI, change in OI, volume, IV, bid, ask).
- `--source nse` calls NSE's option-chain endpoints with a browser-like cookie session. NSE
  blocks scripts often. If it fails, download the CSV from NSE's option-chain page and use
  `--source csv`. `--source model` is the offline fallback: prices are THEORETICAL.

## The rules

- **Say the source.** A `model` chain is not a market quote. Say so every time the ladder is shown.
- **Rupees per lot, not points.** Show cost per lot, breakeven, theta per lot per day.
- **Index options are European and cash-settled. Stock options are PHYSICALLY settled** in
  India: an ITM stock option held to expiry becomes a delivery obligation with heavy margin.
  Say it whenever a stock option is discussed.
- **Selling is not sized here.** Short options carry margin and open-ended loss. `payoff`
  shows the shape; the broker's margin calculator shows the margin.
- **OI, PCR and max pain are context.** They are not predictions and price goes through them.
- **No picks.** Show the trade-offs between strikes. Never say which one to buy.

## Steps

1. `expiries` for the index; pick the expiry (weekly options on expiry day lose value fastest).
2. `chain` (real if possible), then `ladder`, then `summary`.
3. Write the brief: spot and expiry, the straddle (what the market prices), the ITM / ATM / OTM
   trade-off in rupees per lot, breakevens versus the straddle, and any expiry-day warning.
4. Hand a chosen strike and premium to `/india-plan`.

## Safety

Education and tooling, not investment advice and not SEBI-registered advice. F&O is high risk:
SEBI's own studies found that most individual F&O traders lose money. Nothing here places an order.
