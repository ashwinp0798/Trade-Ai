---
name: india-plan
description: "India trade planner and risk check for BUYING options. Takes the contract and the premium you plan to pay, sets stop-loss and target on the premium, computes reward-to-risk, sizes whole lots so the loss at the stop (charges included) fits your maximum loss per trade, estimates brokerage, STT and other charges, and prints PASS or BLOCK against your limits: entry window, trades per day, daily loss limit, holidays, expiry-day, far-OTM and physical-settlement warnings. Writes a manual order ticket and never places an order. Use for how many lots, size this trade, stop loss, target, risk reward, max loss, can I take this trade, check my trade, or position sizing."
argument-hint: "--index NIFTY --kind CE --entry 48"
---

# India Trade Planner

For an option buyer the stop, the size and the limits are one decision, so one tool does all three.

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
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-plan/plan.py" size --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
    --spot 25728 --entry 48 --stop 36 --rr 2 --commit
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-plan/plan.py" size --index BANKNIFTY --kind PE --entry 300 --stop-pct 25 --max-lots 1
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-plan/plan.py" record --id 1 --pnl -832
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-plan/plan.py" status
```

Exit code 0 = PASS, 1 = BLOCK. `--commit` records the trade for the day's limits.

## The user's limits (`trader/config.json`; defaults shown)

```json
{"capital": 100000, "max_loss_per_trade": 1000, "daily_loss_limit": 2000, "max_trades_per_day": 3,
 "min_reward_risk": 1.5, "position_cap_pct": 50, "entry_start": "09:30", "entry_end": "14:30",
 "flat_by": "15:15", "min_premium": 5.0}
```

**Ask for the user's real capital and loss limits before sizing.** The defaults are placeholders, not theirs.
Also ask where the premium, spot and expiry come from: the tool only checks what it is given and has not
validated them against a live quote. Say so.

## Rules

- **Lots, not shares.** Lot sizes come from `instruments.json` with an as-of date (printed). Confirm on the
  circular. For stock options run `scan.py universe fno` or pass `--lot`.
- **Loss at the stop includes charges.** If one lot risks more than the max loss the answer is BLOCK, not a
  smaller order.
- **Charges are an ESTIMATE** from rates in the config (brokerage, STT on the sell side, exchange, SEBI, stamp,
  GST). STT and exchange rates change: tell the user to check the broker's calculator and edit `costs`.
- **Stops are on the premium** and are a plan, not a guarantee: gaps and fast moves fill past them. Many brokers
  no longer offer bracket orders, so the stop is a separate order after the entry fills.
- **BUY only.** Selling and spreads are refused here (margin, open-ended loss).
- **Expiry day**: index contracts expiring that day stop at 15:30 (settled on the 15:00 to 15:30 VWAP since
  7 Dec 2026). The default entry window ends 14:30 and `flat_by` is 15:15.
- **Stock options are physically settled**: never carry an ITM stock option into expiry.
- The ticket in `trader/order.json` is **manual**. Only the user places an order, in their own broker app.
- Report entry, stop, target, R:R, lots, max loss at the stop and the PASS/BLOCK reasons in plain words.
- After a trade, `record --pnl` so the daily limit stays true. Before an entry, run `india-timemachine`.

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
