# trade-ai/1 data contract (v1.3.0)

JSON envelopes require schema="trade-ai/1", kind, source, as_of (ISO-8601 with a timezone offset).
Timestamps are converted to IST. Source labels are assertions by the supplying host, not verified signatures.
Never label test data as market data. Never invent missing rows or values.

## Candles
kind="candles", symbol (exact request symbol), interval one of "1m", "3m", "5m", "10m", "15m", "30m", "60m", "1d", "1w", "1mo",
timestamp_kind="bar_start", rows=[{symbol,timestamp,open,high,low,close,volume}].
Optional contract={expiry:"YYYY-MM-DD",kind:"CE" or "PE",strike:number} is REQUIRED for option replay.
Intraday candles align to 09:15 IST (not clock-hour boundaries) and must complete by dataset as_of; shorter terminal buckets are excluded. Non-5m scanner inputs must be saved data. Weekly/monthly use Monday/month-start timestamps and complete regular-session dates from a verified NSE calendar. Derive with --aggregate-to from a compatible intraday divisor or daily bars; partial periods and known special sessions (2026-02-01 and 2026-11-08) are recorded as exclusions. Missing interior bars/periods fail closed.
CSV accepts the same row columns; for option replay CSV also requires expiry,kind,strike columns.
Daily date-only CSV timestamps are allowed. The daily bar completes at 15:30 IST.
CSV has no embedded verified snapshot time; the caller must supply the actual provenance.

## Scanner watchlist
`watchlist.json` keeps `items` as setup/trigger rows (or all rows with --all).
`evaluated_bars` contains {symbol,bar_asof,bar_end} for each successfully evaluated symbol,
independent of the setup filter. bar_asof is the candle start; bar_end is when it completed.
The signal_at timestamp is separate; unavailable symbols are listed separately.

## Option chain
kind="option_chain", symbol (underlying), expiry, spot, rows=[{strike,CE:{ltp,oi,iv,bid,ask},PE:{...}}].
Omit unavailable fields rather than inventing zero. expected_strikes (optional) must be the provider's
complete strike list for that same expiry/time; never use the returned subset as the expected list.
PCR/max pain skipped if complete coverage or OI not established. The host's assertion is not independently verified.
Individual option candles are not a chain. IV and Greeks calculated by the engine are model-derived. Provider IV must be percent (default), or declare envelope iv_unit="fraction" for conversion; normalized output is percent.

## News
kind="news", items=[{title,link,source,published_at}]. Undated headlines are excluded.
Publication timestamp does not prove that a headline was unrevised at an earlier date.

## FYERS bridge
Save the exact successful history response, with s="ok" and candles=[[epoch_seconds,O,H,L,C,V],...],
to a local JSON file. If the MCP result is wrapped, extract the actual response object, not invented values.
Run fyers_adapter.py INPUT OUTPUT --symbol EXACT_REQUEST_SYMBOL --as-of ISO --interval 5m.
When requesting an option contract, also supply --expiry DATE --kind CE/PE --strike NUMBER.
The response may not echo the symbol; the host is responsible for binding the request metadata.
This is a file handoff, not an authenticated MCP client. If the host cannot save the actual output, ask for an export.
For the reported FYERS NIFTY session shape, zero-volume rows at 15:30 and 15:35 IST are excluded and listed in normalization metadata; other off-session rows or nonzero-volume post-close rows are rejected. Regular-session zero-volume index candles are retained. NSE:NIFTY50-INDEX maps to NIFTY while source_symbol retains the provider request. For 1m NIFTY only, observed zero-volume 15:30–15:39 placeholders are also excluded. RC4 genuine FYERS samples verified the 1m exclusion, non-expiring active options through 15:45 and session-aligned aggregation.

## Risk and replay
risk_plan.json includes trade-ai/1, kind=risk_plan, contract, as_of, verdict and approved_qty. The lot_validation object records requested_lot, reference_lot, status (reference_default, reference_match, explicit_override or rejected), override_requested, source and independently_verified (false; a table match is not exact contract-master verification). A mismatched/unknown lot without an explicitly sourced exception blocks approval.
BLOCK is valid and sets executed_pnl=0; broker_execution=false. Actual-candle replay supports --option-interval (default 5m); Monte Carlo remains 5m. Replay checks approved input/config identity before modeling fills.
For an approved replay executed_pnl means simulated executed P&L; broker_execution=false. Time Machine's --risk-plan is replay-only, not a Monte Carlo argument. Replay selection requires --as-of and --replay-until; non-BLOCK replay also needs --option-bars, --option-symbol and --lot. A matching BLOCK plan does not need candle inputs and remains a zero-P&L block. Without a plan replay is hypothetical, not risk-approved. Invalid or missing arguments fail before creating a new run output.

## State isolation (RC6)
All as-of writers require explicit absolute TRADER_DIR outside installed skills/plugins and source
checkout. The .trade-ai-run.json marker binds the run to one normalized IST as-of. Result filenames
stay unchanged for the handoff; each historical output is create-only. A directory with existing
live/legacy results cannot become a fresh historical run and live state writes cannot use a
historical directory. A failed/repeated stage must not cause a prior output to be consumed. Set
a new directory for a new run and explicitly supply its risk configuration.
