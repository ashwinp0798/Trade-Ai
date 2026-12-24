---
name: india-plan
description: "India trade planner and risk check for BUYING options. Takes the contract and the premium you plan to pay, sets stop-loss and target on the premium, computes reward-to-risk, sizes whole lots so the loss at the stop (charges included) fits your maximum loss per trade, estimates brokerage, STT and other charges, and prints PASS or BLOCK against your limits: entry window, trades per day, daily loss limit, holidays, expiry-day, far-OTM and physical-settlement warnings. Writes a manual order ticket and never places an order. Use for how many lots, size this trade, stop loss, target, risk reward, max loss, can I take this trade, check my trade, or position sizing."
argument-hint: "--index NIFTY --kind CE --entry 48"
---

# India Trade Planner

For an option buyer the stop, the size and the limits are one decision, so one tool does all three.

## How to run it (read this first)

This skill includes its own executable and shared data. It does NOT run by itself: use the available Python/code execution tool (Bash when available). Python 3.8+ is required; no pip packages. Live fetches require permitted internet access.

1. Locate the actual directory containing this skill's loaded `SKILL.md` (whether installed from a marketplace, uploaded as a ZIP, or used from Claude Code). Its executable is `scripts/india-plan/plan.py` relative to that directory. Do not use another similarly named plugin or assume a fixed install path.
2. Confirm the executable and `scripts/india-common/inlib.py` and `scripts/india-common/data/instruments.json` exist there. If not, report missing resources and stop; do not reconstruct the engine from memory. If the marketplace only exposes SKILL.md, use the individual self-contained skill ZIP from this release.
3. Check Python once (`python3 --version`, or `python --version` / `py -3 --version` on Windows). Run `scripts/india-common/diagnose.py` from this skill using its real path for offline package checks; add `--network` only to test permitted connectivity.
4. In the Bash examples below, set SKILL_DIR to the actual absolute skill directory first. If using another execution tool or PowerShell, substitute the real quoted executable path directly. No Claude-specific environment variable is required.
5. Set TRADER_DIR to the same absolute writable directory outside all installed skills/plugins and the source checkout for every invocation. The fallback `trader/` under a working directory is allowed only outside code trees for non-historical commands. If the host starts inside the installed skill, state writes fail closed without an external directory. Keep your existing live config and ledger together; never silently switch risk state. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: the planner can calculate with user-supplied contract, premium and risk limits. A PASS is only a rule check, not approval to trade. Never run --commit or record without explicit user consent; omit --commit for a diagnostic.

## v1.3.0 structured handoff and historical safety

For every --as-of workflow, set TRADER_DIR explicitly to a fresh absolute external run directory (copy only the reviewed config/reference files; never the live ledger or old outputs). All stages share one as-of. Existing historical result files are never overwritten; reruns use a new directory. Do not use a historical run directory for live state writes. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

Use size --as-of ISO_TIMESTAMP --lot VERIFIED_HISTORICAL_LOT for replay. The lot must match the selected instrument's dated reference unless explicitly overridden. For a confirmed contract-specific exception (including an uncached stock), use --lot ACTUAL_LOT --allow-lot-override --lot-source SOURCE, where SOURCE identifies the exact contract's lot evidence. Never supply the override automatically to bypass a BLOCK; get explicit user confirmation. An exception is user-attested, not independently verified by the script. risk_plan.json records approved_lots, approved_qty, lot_validation (requested/reference lot, status, override and source), and rejection, including zero executed P&L. Use --day-state FILE for an explicit same-date risk ledger; an isolated historical run is not live trade approval. The printed risk_plan.json path is for Time Machine's actual option-candle replay, not Monte Carlo. Replay requires --as-of and --replay-until; for a non-BLOCK plan also provide exact option candles, symbol and verified lot. For Monte Carlo, omit --risk-plan and other replay-only flags and use the planner's numeric contract and levels directly. A BLOCK remains blocked; do not attempt to bypass it through simulation. Never commit historical trades.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace YYYY-MM-DD with a verified contract expiry and example numbers with explicitly supplied or sourced inputs.

```bash
python3 "${SKILL_DIR}/scripts/india-plan/plan.py" size --index NIFTY --kind CE --strike 25800 --expiry YYYY-MM-DD \
    --spot 25728 --entry 48 --stop 36 --rr 2
python3 "${SKILL_DIR}/scripts/india-plan/plan.py" size --index BANKNIFTY --kind PE --entry 300 --stop-pct 25 --max-lots 1
python3 "${SKILL_DIR}/scripts/india-plan/plan.py" record --id 1 --pnl -832
python3 "${SKILL_DIR}/scripts/india-plan/plan.py" status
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
  circular for the exact expiry. Each instrument has its own lot size. For stock options run `scan.py universe fno` to cache the reference. A mismatched or unreferenced explicit lot is BLOCK unless the user explicitly approves a sourced exception; the risk limit never changes.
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
