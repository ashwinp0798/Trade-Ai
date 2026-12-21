---
name: india-timemachine
description: 'India Time Machine. Replays the rest of the session for an option BUY before you risk a rupee: 10,000 simulated sessions built from the underlying''s own 5-minute bars at the same time of day (Nifty, Bank Nifty, Sensex, FinNifty or a stock), repricing the option with Black-Scholes at every bar so time decay is included, plus a replay of every past session''s real path. Prints the odds of target first, stop first or neither by your flat-by time, the spread of outcomes in rupees per lot, mean R and a plain verdict. Use when the user says "what are the odds", "simulate this trade", "monte carlo", "backtest this setup", "is this a coin flip", "will theta kill it", "how often does this hit target", or after /india-plan passes, before placing the order.'
argument-hint: "--index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 --entry 48 --stop 36 --target 72"
---

# india-timemachine

```bash
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
    --entry 48 --stop 36 --target 72 --start 10:20
python3 "${CLAUDE_SKILL_DIR}/timemachine.py" ... --source synthetic --spot 25728 --vol 0.13   # offline
```

## How it works

1. Pulls the underlying's last 60 days of 5-minute bars (Yahoo: `^NSEI`, `^NSEBANK`, `^BSESN`,
   `SYMBOL.NS`) and keeps each bar's log-return by time of day.
2. Backs out the implied volatility from your entry premium, so the model starts at your price.
3. Walks from the entry time to `flat_by` (default 15:15 IST). Each step draws a return for that
   time slot, moves spot, and reprices the option with less time left. Stop and target are checked
   on the premium at every bar close.
4. Repeats 10,000 times (seed 1, so anyone can repeat it), and also replays each real past session
   path on today's contract.

## How to read it

- Target first / stop first / neither, and mean, p10, median, p90 per lot in rupees.
- A near 50-50 result is a coin flip: say it. An option BUY that needs a big move early in the
  session, with the clock running down, often shows a stop-first majority even when the mean is
  positive, because the wins are bigger than the losses. Show both.
- Rerun with the stop and target moved to see what a wider stop or a nearer target does.

## Rules

- **It is a simulation, not a prediction.** The past 60 days never contained tomorrow's RBI policy,
  Fed night, budget or a global sell-off.
- **IV is held constant.** An IV crush after an event (or a spike) changes the result a lot; say so.
- **No gaps, halts, slippage or charges.** Weekly options near expiry also have wide spreads.
- **Say the data source.** `--source synthetic` uses made-up normal returns and must be labelled so.
- No buy or sell advice.

## Safety

Education and tooling, not advice. Nothing here places an order.
