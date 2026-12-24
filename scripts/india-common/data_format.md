# trade-ai/1 data contract (v1.3.0)

JSON envelopes require schema="trade-ai/1", kind, source, as_of (ISO-8601 with a timezone offset).
Timestamps are converted to IST. Source labels are assertions by the supplying host, not verified signatures.
Never label test data as market data. Never invent missing rows or values.

## Candles
kind="candles", symbol (exact request symbol), interval="5m" or "1d",
timestamp_kind="bar_start", rows=[{symbol,timestamp,open,high,low,close,volume}].
Optional contract={expiry:"YYYY-MM-DD",kind:"CE" or "PE",strike:number} is REQUIRED for option replay.
5-minute candles must align to the session and be complete by dataset as_of.
CSV accepts the same row columns; for option replay CSV also requires expiry,kind,strike columns.
Daily date-only CSV timestamps are allowed. The daily bar completes at 15:30 IST.
CSV has no embedded verified snapshot time; the caller must supply the actual provenance.

## Option chain
kind="option_chain", symbol (underlying), expiry, spot, rows=[{strike,CE:{ltp,oi,iv,bid,ask},PE:{...}}].
Omit unavailable fields rather than inventing zero. expected_strikes (optional) must be the provider's
complete strike list for that same expiry/time; never use the returned subset as the expected list.
PCR/max pain skipped if complete coverage or OI not established. The host's assertion is not independently verified.
Individual option candles are not a chain. IV and Greeks calculated by the engine are model-derived.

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
For the reported FYERS NIFTY session shape, zero-volume rows at 15:30 and 15:35 IST are excluded and listed in normalization metadata; other off-session rows or nonzero-volume post-close rows are rejected. Regular-session zero-volume index candles are retained. NSE:NIFTY50-INDEX maps to NIFTY while source_symbol retains the provider request. This behavior is covered by synthetic tests, not yet verified against the actual saved response.
No real FYERS integration has been verified in the development environment.

## Risk and replay
risk_plan.json includes trade-ai/1, kind=risk_plan, contract, as_of, verdict and approved_qty.
BLOCK is valid and sets executed_pnl=0. Replay checks approved input/config identity before modeling fills.
For an approved replay executed_pnl means simulated executed P&L; broker_execution=false.
