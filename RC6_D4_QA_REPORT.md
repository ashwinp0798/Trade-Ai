# Trade-Ai v1.3.0-rc6 — D4 QA (2026-12-25)

Scope: local D1–D4 checkpoint; D5 remains pending. No GitHub changes, merges, release publication, real orders, or risk-setting changes. All new D4 tests use synthetic inputs.

## Reproduction
Generated a genuine planner CLI output from synthetic price inputs (NIFTY CE, expiry 2026-12-29, strike 24000, entry 20, stop 15, target 30, lot 65, as-of 2026-12-23 10:00 IST). The planner returned PASS within its Rs 1000 rule-check cap (not a trading recommendation). Invoking Time Machine with --risk-plan and that same --as-of, without --replay-until or option candles, returned exit 2:
    option replay requires --as-of and --replay-until
This was misleading because --as-of was already supplied.

## Fix
- Identify replay mode by explicitly supplied replay-only flags (--risk-plan, --option-bars, --option-symbol, --replay-until, --option-interval); Monte Carlo is default when none are present.
- Validate missing replay timestamps and candle inputs by name before preparing a run or writing results. For the reproduced command, exit 2 now identifies only --replay-until as a missing mandatory timestamp, and lists missing --option-bars/--option-symbol for a non-BLOCK replay. No new run directory is created.
- With both timestamps, a non-BLOCK replay requires option candles, exact symbol and positive lot. A matching BLOCK plan returns zero modeled executed P&L without option candles/lot. An unapproved replay is hypothetical only. Live or invalid plans are rejected; matching contract, entry, stop, target, lot, quantity and risk-config checks remain.
- Explicit Monte Carlo-only flags --source, --bars-csv, --bars-json, --iv, --start and --scenarios are rejected in replay rather than silently ignored. Default Monte Carlo source remains Yahoo; default replay interval remains 5m.
- CLI help and both relevant skill instructions clarify which mode uses risk_plan.json. Planner prints the output path and whether it is eligible for historical replay. No change to option-candle replay calculations or DEFAULT_CONFIG (verified identical to RC5 by parsed values; max_loss_per_trade Rs 1000).

## Tests
- New D4 suite: 15/15 PASS (missing arguments, replay-only flags, conflicting flags, valid handoff, live plan rejection, BLOCK result, hypothetical mode, mismatch, default model and help).
- Final full regression suite: 192/192 PASS (all D1–D4 regression cases).
- 24/24 installation ZIPs and both marketplace catalogs locally validated.
- Extracted combined Claude and OpenAI ZIPs separately passed three functional scenarios each: precise missing-cutoff rejection, approved modeled replay, BLOCK handoff yielding zero executed P&L. No broker execution; hosted installation is not claimed.
- Remote CI and fresh hosted RC6 acceptance NOT EXECUTED. D5 pending.

Retain RC6 identity; push complete verified RC6 only after all confirmed defects are addressed per owner instruction.
