---
name: india-plan
description: 'India Trade Planner and Risk Check for BUYING options. Takes the contract (Nifty, Bank Nifty, Sensex, FinNifty or an F&O stock) and the premium you plan to pay, sets the stop and target on the premium, sizes the position in LOTS so the loss at the stop (charges included) fits your max loss per trade, and prints PASS or BLOCK with the reason: stop too tight, reward:risk below your minimum, position cap, trades per day, daily loss limit, entry window (default 09:30-14:30 IST), market closed or holiday, expired contract, expiry-day and physical-settlement warnings, far-OTM warnings. Estimates brokerage, STT, exchange, GST and stamp charges, and writes a manual order ticket (nothing is sent). Use when the user says "how many lots", "size this trade", "where is my stop", "stop loss", "target", "risk reward", "max loss", "can I take this trade", "check my trade", "is this safe", "my rules", or after /india-options.'
argument-hint: "--index NIFTY --kind CE --entry 48"
---

# india-plan

One tool does what the US pack splits across exit, budget and risk: it sets the stop, sizes the
lots and checks your limits, because for an option buyer these are one decision.

```bash
python3 "${CLAUDE_SKILL_DIR}/plan.py" size --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
    --spot 25728 --entry 48 --stop 36 --rr 2 --commit
python3 "${CLAUDE_SKILL_DIR}/plan.py" size --index BANKNIFTY --kind PE --entry 300 --stop-pct 25 --max-lots 1
python3 "${CLAUDE_SKILL_DIR}/plan.py" record --id 1 --pnl -832     # close a trade, update the day
python3 "${CLAUDE_SKILL_DIR}/plan.py" status
```

Exit code 0 = PASS, 1 = BLOCK.

## Your limits (`trader/config.json`; defaults shown)

```json
{"capital": 100000, "max_loss_per_trade": 1000, "daily_loss_limit": 2000, "max_trades_per_day": 3,
 "min_reward_risk": 1.5, "position_cap_pct": 50, "entry_start": "09:30", "entry_end": "14:30",
 "flat_by": "15:15", "min_premium": 5.0}
```

Ask the user for their real numbers before sizing; never assume a capital or a loss limit is theirs.

## The rules

- **Lots, not shares.** Quantity is always a whole number of lots. Lot sizes: Nifty 65, Bank Nifty 30,
  Sensex 20, FinNifty 60, Midcap Nifty 120 (checked 2026-12-21; confirm). For stock options run
  `scan.py universe fno` or pass `--lot`.
- **Loss at the stop includes charges.** If even one lot risks more than the max loss, the answer is a
  plain BLOCK, not a smaller order. The tool does not quietly resize the rule.
- **Stops are on the premium** and are a plan, not a guarantee: fast moves and gaps fill past them.
- **BUY only.** Selling and spreads are refused here: margin and open-ended loss are out of scope.
- **Expiry day.** Index contracts expiring that day stop trading at 15:30 (settled on the 15:00-15:30
  VWAP since 7 Dec 2026). The entry window ends 14:30 by default and `flat_by` is 15:15.
- **Stock options are physically settled.** Never carry an ITM stock option into expiry.
- **Charges are an estimate.** STT, exchange and stamp rates change; check the broker's calculator and
  edit `costs` in the config.
- **The ticket is manual.** `trader/order.json` is for the user to place in their own broker app. Many
  brokers no longer offer bracket orders, so the stop-loss is a separate order after the entry fills.
- **No predictions, no "buy".** Report PASS or BLOCK and why.

## Steps

1. Get contract, premium and the user's limits. Run `size`.
2. Read every WARN and BLOCK aloud, in plain words.
3. On PASS, show the ticket. Only the user places it. `--commit` records it for the day's limits.
4. After the trade, `record --pnl` so the daily limit stays true.
5. Before an entry you like, run `/india-timemachine` on the same plan.

## Safety

Education and tooling, not advice. This skill never places an order and holds no broker keys.
