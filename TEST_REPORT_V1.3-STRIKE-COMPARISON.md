# Trade-Ai v1.3.0 RC3 — Matched strike comparison QA

Run date: 24 December 2026 IST. No orders placed, modified or cancelled. This is software QA, not an investment recommendation.

## Planned matched validation

Matched comparisons: all ten original Dec 9–22 signals, same expiry, kind, signal confirmation and spot. Relative strikes ATM, ITM1/2 and OTM1/2 using fixed 50-point steps. Each variant has its own isolated hypothetical portfolio; no simultaneous trades and no risk limit changes. Same original default 30% stop, 2R target, buy limit at prior completed option candle close, 65 lot reference (exact historical master not independently established), 15:15 flat-by, no chase, default charges/slippage. Data unavailable is not a rejection or zero P&L; no outcome-based substitutions. ATM uses original saved responses. Other variants fetched only after this plan was fixed. IV/delta are model calculations, not provider Greeks. No real orders.

- 50 listed scenarios over 10 original validation sessions (9–22 Dec), 10 ATM scenarios already validated, 40 new non-ATM scenarios planned across 30 unique expired contracts.
- First two exact listed contracts (NSE:NIFTY26D1525900CE and NSE:NIFTY26D1526050CE, 9 Dec) returned connector error `request failed: Invalid input`. A previously successful exact ATM request (NSE:NIFTY26D1526000CE, 9 Dec) also returned `Invalid input` on this run.
- Index control returned 77 genuine rows; expired ITM chart fallback returned `Invalid symbol provided`. Therefore the expired-option retrieval is blocked, even for a known-good prior request. Underlying data still accessible; cause of error unconfirmed. 2 non-ATM attempts failed and 38 were not attempted following failed control to avoid repeated errors. Do not treat missing data as risk rejections or zero-P&L outcomes.

## Separate known regression: active 29 Dec expiry on 23 Dec

Separate fixed known-regression case: Dec 23, active Dec 29 contracts identified in prior actual FYERS expiry response. Same five relative strikes, same default limits. Not part of matched Dec 9–22 sample.

- Genuine FYERS chart responses provided 78 rows for each of five strikes, 390 rows normalized. Four new raw responses; ATM reused original saved genuine data.
- Historical NIFTY signal confirmation: 10:25 IST, spot 25,337.55, bearish ORB. All prices are closed 10:20–10:25 bars; next opens were used only to test fill, not strike selection.
- Same test parameters: lot reference 65 (exact historical master not independently verified), 30% stop, 2R, max loss ₹1,000 including estimated charges, default zero slippage, no chase, flat 15:15. Greeks are calculated by Black-Scholes from the historical candle premium and spot, not FYERS historical Greeks.

| Variant | Strike PE | Entry premium | Next open | Model IV (%) | Delta | Theta/lot/day (₹) | One-lot risk incl. charges (₹) | Verdict | Executed replay P&L (₹) |
|---|---:|---:|---:|---:|---:|---:|---:|---|---:|
| ITM2 | 25450 | 196.55 | 196.70 | 11.31 | -0.588 | -599.37 | 3897.27 | BLOCK | 0.00 |
| ITM1 | 25400 | 167.85 | 168.15 | 11.28 | -0.536 | -628.25 | 3335.60 | BLOCK | 0.00 |
| ATM | 25350 | 142.90 | 143.45 | 11.34 | -0.483 | -649.52 | 2845.77 | BLOCK | 0.00 |
| OTM1 | 25300 | 120.15 | 120.25 | 11.37 | -0.430 | -654.45 | 2401.65 | BLOCK | 0.00 |
| OTM2 | 25250 | 100.45 | 100.90 | 11.43 | -0.379 | -648.24 | 2016.31 | BLOCK | 0.00 |

All five planner commands returned exit 1, valid risk rejection; all five risk-replay commands exited 0 with RISK_BLOCKED and zero approved lots. All five separate unapproved hypothetical replays returned NO_FILL (next bar open exceeded buy limit). No risk-approved filled trade or meaningful win rate demonstrated. The results are one session, not evidence of which strike category is best.

Options CLI chain, ladder and summary all exited 0. All five labels verified with historical PE subset; source explicitly identified candle closes. PCR, OI walls and max pain correctly skipped. No complete historical chain inferred.

## Provenance (raw payloads kept outside Git)

- NSE:NIFTY26DEC25450PE: `cef39c2d1ffb034dbcd7cc43e2e3912d917b221224d3a0ba988fb0202bf13b14`
- NSE:NIFTY26DEC25400PE: `a28e2763e341b554364ee6dd71352316999fd609163b3257923c89a8a6e3a814`
- NSE:NIFTY26DEC25350PE: `5138b9d2d5e9691903aff370f127dc5937b02f50557d481631eae0ecb2f95dc6`
- NSE:NIFTY26DEC25300PE: `bc3346821bc6d71d1d3b2f1e1a16a70f5b7f1c4b513a65dbda475542e300e53d`
- NSE:NIFTY26DEC25250PE: `10938ffbe435f914975df126f5725443cda52a75ded8229b5b78e2f97de56c04`

## Next steps

Finish matched 10-session comparison when expired-option access is restored; do not loosen risk or select replacement strikes after results. Continue news/unified workflow and host packaging tests independently. No code defect confirmed in this round and no source code changes.
