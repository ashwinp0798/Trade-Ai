# Trade-Ai v1.3.0 RC3 — Genuine historical backtest QA

Run date: 24 December 2026 (IST). Source: read-only FYERS MCP, with programmatic transfer of original response text to Python. No orders placed, modified or cancelled. This is software QA, not an investment recommendation.

## Scope and fixed protocol

Protocol fixed before retrieving validation option premiums or outcomes:
31 observed sessions: first 20 (Nov 9-Dec 8) simulation pool; next 10 (Dec 9-22) validation; Dec 23 existing regression only, not new holdout.
One first completed 15-minute ORB breakout per session. Signal is known only on bar close; no new trade outside configured 09:30-14:30.
Closest 50-point ATM strike using existing atm_strike; CE for long, PE for short; nearest listed expiry on or after signal date; no substitutions for missing contract/data.
Buy limit = actual preceding completed option candle close at signal; planner default 30% stop and 2R target, lot reference 65 (contract-specific verification outstanding), default risk/charge/slippage configuration. No overriding constraints. Entry first eligible candle open at or below buy limit; no later chase. Flat by configured 15:15 IST. Risk rejects zero execution P&L; missing data excluded from P&L and separately counted. Baseline slippage 0 from config; separate hypothetical sensitivity, if appropriate, with unchanged risk limits. No actual orders. No profitability claims.
Separate coverage-only QA: all five observed earlier expiry-day signals, fixed two 50-point strikes OTM from signal ATM, unchanged planner defaults and buy-limit rule. No substitutions or result-based changes.

## Index data and scanner

- Range 9 November–23 December 2026; 31 observed complete sessions, 2,351 input candles, 2,325 normalized (75 per session), 26 zero-volume post-continuous-session index placeholders excluded.
- Index raw SHA-256: `6ae7d6e05941a19000e367b0b019f16761d8412e6a56a80c8eb4dd33b542b3fb`.
- 15 long and 16 short first ORB triggers; each of 31 was waiting one minute before confirmation and had the matching signal at its confirmation time. Scanner commands exited 0.
- 20 prior sessions (9 Nov–8 Dec), 10 fixed validation sessions (9–22 Dec), 23 Dec known regression (excluded from new holdout).
- All 10 exact contracts matched FYERS expired-contract catalogs, all 774 option candles normalized. Two expiry days have 75 candles; other eight have 78. Both column order and symbol/resolution identities verified. No current chain prices used.
- Lot 65 is the bundled historical reference and all returned option volumes are divisible by 65; this is supporting consistency, not an independent contract-master verification. Costs are estimates.

## Validation results: actual option candles and unchanged risk gate

| Date | Confirmation IST | Option | Expiry | Entry premium | Estimated one-lot stop loss incl. charges | Approval | Executed replay P&L |
|---|---|---|---|---:|---:|---|---:|
| 2026-12-09 | 09:40 | 26000 CE | 2026-12-15 | 230.30 | 4560.17 | BLOCK: 0 lots | 0.00 |
| 2026-12-10 | 13:10 | 25800 PE | 2026-12-15 | 128.70 | 2568.20 | BLOCK: 0 lots | 0.00 |
| 2026-12-11 | 09:35 | 25700 CE | 2026-12-15 | 168.50 | 3348.66 | BLOCK: 0 lots | 0.00 |
| 2026-12-14 | 09:40 | 25900 PE | 2026-12-15 | 110.05 | 2202.46 | BLOCK: 0 lots | 0.00 |
| 2026-12-15 | 09:35 | 25950 PE | 2026-12-15 | 69.25 | 1405.65 | BLOCK: 0 lots | 0.00 |
| 2026-12-16 | 09:40 | 25750 PE | 2026-12-22 | 175.65 | 3489.07 | BLOCK: 0 lots | 0.00 |
| 2026-12-17 | 09:35 | 25500 PE | 2026-12-22 | 162.35 | 3227.83 | BLOCK: 0 lots | 0.00 |
| 2026-12-18 | 10:50 | 25750 CE | 2026-12-22 | 130.85 | 2610.65 | BLOCK: 0 lots | 0.00 |
| 2026-12-21 | 10:10 | 25600 PE | 2026-12-22 | 92.55 | 1859.58 | BLOCK: 0 lots | 0.00 |
| 2026-12-22 | 09:45 | 25450 PE | 2026-12-22 | 56.65 | 1157.48 | BLOCK: 0 lots | 0.00 |

**Ten signals, ten valid risk blocks (planner exit 1), ten RISK_BLOCKED replays (exit 0), zero approved/executed trades.** Configured maximum loss ₹1,000; risk range ₹1,157.48–₹4,560.17. No automatic risk overrides. ₹0 executed P&L is no-trade outcome; win rate/expectancy/profit factor not estimable.

## Separate hypothetical candle replay (not risk-approved)

All ten commands exited 0 without risk-plan input for coverage only. Nine NO_FILL; one modeled fill on 21 Dec: stop_gap, hypothetical net P&L -₹1,917.98. Never include this in executed P&L. Separate sensitivity with ₹1 adverse slippage per unit changed the 21 Dec hypothetical first-open fill into NO_FILL. No risk limits changed. No genuine approved filled trade observed. Stop/target/ambiguity/time exits remain covered by automated fixtures; not all outcomes were observed in this real sample.

## Monte Carlo: theoretical option prices only

Fixed first validation signal (9 Dec 09:40), 20 distinct earlier complete sessions, seed 1, 10,000 paths. Input data trimmed to 8 Dec independently reproduced exactly the same metrics as the full history; no decision-day or future sessions used.
- Target first 8.66%, stop first 32.08%, neither 59.26%. Model mean per lot before charges ₹-9.31. Not actual trade outcomes or calibrated forward probabilities.
- Minimum configured sample threshold met; 20 sessions are still a small sample and not evidence of profitability.

## Extra coverage-only scenarios

All five fixed earlier expiry-day OTM requests (9, 17, 23 Nov and 1, 8 Dec) returned FYERS “request failed: Invalid input”; no approved trade or result assumed. Four missing responses after an initial local report parsing error were re-requested once and saved, all failed. No substitutions. Earlier index data is valid; reason for FYERS options error unconfirmed.

## Code improvements and verification

- Added exact column-order and resolution metadata validation to FYERS adapter; 10 genuine payloads re-normalized identically. Unknown/reordered metadata fails closed. Legacy six-column chart responses still supported.
- Corrected simulation display of JSON versus CSV provenance; retained identical model metrics.
- Full offline suite: 116/116 tests passed, 22 installable archives plus both outer collections and marketplace source catalogs validated again. RC3 remains local; no remote CI, real host installation or marketplace test for these changes.

## Remaining gates

Historical full-chain snapshot unavailable; historical news not provided; approved filled replay against genuine data not demonstrated; exact historical lot master not independently verified. Historical simulation is distinct from actual option-candle replay. Need unified workflow testing, host and GitHub marketplace validation, remote CI and release approval. No orders placed.

## Raw option response SHA-256 (data not included)

- 2026-12-09 NSE:NIFTY26D1526000CE: `c5bee5fbf3538d9a933dfd723a179e6524e7a13468335f6a667c218aa3d0ddb8`
- 2026-12-10 NSE:NIFTY26D1525800PE: `b5151663e988b25d92924e22f657ce27c197e5f33c87b683a89f62711d6cd8e3`
- 2026-12-11 NSE:NIFTY26D1525700CE: `f3f7c092a0b03d53e7c6de8d7b1509bfaf3529d7d964b829577f2ad33d0ce181`
- 2026-12-14 NSE:NIFTY26D1525900PE: `85516bb9602cadb540375fb022742ae54d8a2837818a166c2210dcfce36b06d0`
- 2026-12-15 NSE:NIFTY26D1525950PE: `026e6946973c36e0caafb238934967038dc8c3e9332aa6a72366b591a1282d9b`
- 2026-12-16 NSE:NIFTY26D2225750PE: `fb720a3a3f7bdac515fbc374479eff0ab3579502996f2aadc1693b957055fd51`
- 2026-12-17 NSE:NIFTY26D2225500PE: `12dd33b579b6f4920819c9f344d4219b5a4e0032eb02f63c4e6c64ccf051ff48`
- 2026-12-18 NSE:NIFTY26D2225750CE: `76d03e27a45a7816124439558446951d370bf43361370980f6467a9dec6097a5`
- 2026-12-21 NSE:NIFTY26D2225600PE: `30912ed4392b85fa1ea5fc70d17144cf77174402751df0f37655e58965930c7a`
- 2026-12-22 NSE:NIFTY26D2225450PE: `5cd02d834cc9dd0bdb73746c5315856bc6db0caed274c5c2c7c9ea37468773f2`
