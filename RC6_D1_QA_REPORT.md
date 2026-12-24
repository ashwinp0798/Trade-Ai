# Trade-Ai v1.3.0-rc6 — D1 QA (2026-12-24)

Scope: fix D1 only, based on RC5. No GitHub changes, merges, publishing, real orders or risk-setting changes. No genuine market data used in these new D1 tests.

## Reproduction
Synthetic 10,000 paths, NIFTY CE, spot/strike 24000, entry 20, stop 15, target 30, lot 65, as-of 2026-12-21 10:00 IST, expiry 2026-12-29, explicit IV 14%. These are test assumptions, not verified option contract values.
- RC5 explicit IV: exit 0, 100% target first, mean gross +Rs 12,931, mean R +39.79.
- RC5 inferred IV: exit 1, entry premium can't be explained.
- RC6 explicit IV: exit 1, entry 20.00 inconsistent with model 217.77, allowed difference 0.20. No new simulation JSON.
- RC6 inferred IV: exit 1, entry premium can't be explained. No new simulation JSON.

## Fix
Check supplied IV and entry model consistency (allowed absolute premium difference max(Rs 0.05, 1% of entry); model entry must be strictly between stop and target). Reject non-positive/non-finite input IV. For theoretical simulation and repriced underlying-path replay, summarize the idealized exact stop/target barrier fill when crossed at a 5-minute close. Flat exits use the model close. Gross results before charges/slippage, no gap losses modeled. The uncapped scenario grid is separately labeled mark-to-model. Actual option-candle replay and shared risk configuration are byte-identical to RC5. This is not an estimate of actual trade execution.

## Test results
- New D1 regression suite: 8/8 PASS. Controlled target overshoot: +Rs 650 gross per lot, +2R. Controlled stop overshoot: -Rs 325 gross per lot, -1R. Flat and mixed outcomes, IV tolerance, invalid IV and valid explicit/inferred IV tested.
- Full unittest suite: 153/153 PASS (including 8 new D1 tests). The three previously arbitrary explicit-IV synthetic fixtures now infer IV from their supplied entry, keeping their original test purpose.
- 24 installation ZIPs validated (22 individual/combined platform/standalone archives and two collections), both marketplace source catalogs passed local checks.
- Both extracted combined OpenAI and Claude archives separately executed the original invalid input (correct rejection) and 10,000 synthetic valid-input paths (strike 24500, inferred IV; mean gross +Rs 110.80, mean R +0.341; all percentiles within idealized -325/+650 boundaries). This is extracted package execution, NOT hosted installation.
- Hosted RC6 acceptance, remote CI, D2–D5 and genuine market outcomes NOT EXECUTED in this phase. Not a final release. No P&L net of charges asserted.

## Reproduction commands
From the source root:
```sh
python tools/build_skills.py --zip-dir dist
python -m unittest discover -s tests -v
python tools/validate_archives.py dist
```
