# Structured workflow example

Prepare real exported/provider-supplied files according to scripts/india-common/data_format.md.
Use a request JSON with mode historical, live or paper; symbol, as_of, underlying_candles,
news, chain, lot, strike, stop, target. For replay add option_candles, option_symbol and replay_until.
All file paths are relative to the request file. For live/paper also supply day_state file with date,
trades, realised and open (list of trade ids and risk amounts). The workflow analyzes saved snapshots,
not a background live feed. Historical prior-risk ledger is optional and absent means isolated scenario.
Strike, stop, target and historical lot must be provided by the caller, never automatically optimized. A lot mismatch (or missing reference) blocks at the risk planner. Only for a confirmed contract-specific exception, explicitly set `allow_lot_override: true` and a nonblank `lot_source` describing the source in the request. The planner records the exception as user-attested and applies the unchanged risk limits; do not set these fields automatically.

Example request shape (illustrative placeholders, not actual market data):

```json
{
  "mode": "historical",
  "symbol": "NIFTY",
  "as_of": "2026-12-23T10:00:00+05:30",
  "underlying_candles": "underlying.json",
  "news": "news.json",
  "chain": "chain.json",
  "lot": 65,
  "strike": 25000,
  "stop": 36,
  "target": 72,
  "option_candles": "option.json",
  "option_symbol": "EXACT_PROVIDER_CONTRACT",
  "replay_until": "2026-12-23T15:15:00+05:30"
}
```
Values above are synthetic examples; replace with actual input and verified historical specifications.
Run `python tools/workflow.py request.json --config risk-config.json --output run-001`.
Output: run-001/report.json and individual structured stage files. A risk BLOCK sets executed_pnl=0.
Approved replay uses modeled fills only; zero trade execution at broker. The planner's risk_plan.json is only passed to option-candle replay (not Monte Carlo); direct Time Machine CLI replay requires both timestamps, exact option symbol, option candles and verified lot for non-BLOCK replay. A matching BLOCK can return zero without candles.
New output directory outside installed code/source checkout required; inspect status and stage exit codes, not just process exit code. Each as-of run uses the same absolute TRADER_DIR and records .trade-ai-run.json; historical output files cannot overwrite prior results. Use a new directory for retries with the same output or a different as-of.
Create a risk-config.json using keys from DEFAULT_CONFIG in scripts/india-common/inlib.py.
Empty {} uses the bundled assumptions; review and explicitly set risk limits and historically appropriate charges.

## FYERS handoff
In the host, save the read-only history response to raw.json, then:
`python tools/convert_fyers.py raw.json normalized.json --symbol EXACT_REQUEST_SYMBOL --as-of ISO_TIMESTAMP`
For options add --expiry YYYY-MM-DD --kind CE/PE --strike STRIKE. No credentials in files or chat.
If connected host cannot pass a tool result into the file system, export the response or report unavailable.

### RC4 interval controls
Optional request fields: `scanner_interval` (default 5m), `opening_range_minutes` (default 15, positive multiple of scanner interval), `option_interval` (default 5m). Supply matching saved candle datasets. Scanner and execution intervals may differ. `tools/backtest_timeframes.py REQUEST OUTPUT` is a separate offline independent ORB scenario comparison; it does not simulate a shared portfolio or historical news/chain.
