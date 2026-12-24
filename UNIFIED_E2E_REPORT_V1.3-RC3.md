# Trade-Ai v1.3.0 RC3 — unified end-to-end QA addendum

Date: 2026-12-24 IST. Candidate derived from `Trade-Ai-v1.3.0-rc3-source.zip` in the project Library. All local workflow fixtures in this addendum are SYNTHETIC. **No real-money orders, cancellations, or modifications.** Existing v1.2.0 stable branch was not changed.

## New verified work

- Original RC3 baseline automated run: 116/116 tests passed.
- Discovered and reproduced historical news look-ahead defect: a future-as-of (10:30 IST) saved news snapshot could be processed for a 10:00 IST analysis and flow through to `REPLAY_COMPLETE`. A headline published at 09:00 did not make the 10:30 snapshot contemporaneously available.
- Corrected `scripts/india-news/news.py`: reject any saved JSON news snapshot with `snapshot.as_of > analysis.as_of`. Unavailable input remains explicitly unavailable; no synthetic fallback or future fact may replace it.
- Added focused unit regression `test_news_future_snapshot_rejected`; after regenerating skills and plugins, the then-current suite passed 117/117.
- Added seven dedicated synthetic end-to-end tests in `tests/test_workflow_e2e.py`. The new seven tests passed independently; a later combined run did not complete under execution limits and is not represented as passing.

### Unified synthetic workflow matrix

| Case | Observed status | Result |
|---|---|---|
| Scanner → news → options → planner → option-candle replay | REPLAY_COMPLETE | Five stage exit codes 0. One **hypothetical/synthetic** modeled loss of Rs 831.90; not a live or historically observed trading result. |
| Existing Rs 1,000 risk gate exceeded | RISK_BLOCKED | Zero approved quantity; replay not started; executed P&L = 0. |
| Missing saved historical news | NEWS_UNAVAILABLE | Fail closed after news stage. |
| Saved news snapshot timestamp after analysis as-of | NEWS_UNAVAILABLE after fix | Look-ahead prevented; regression passed. |
| Saved option-chain snapshot older than five minutes | CHAIN_UNAVAILABLE_OR_STALE | No planner/replay. |
| Scanner finds no trigger | NO_SIGNAL | No downstream stages. |
| Option candle file absent | REPLAY_UNAVAILABLE | No invented fill or P&L. |

Offline mode uses artificial fixtures and demonstrates integration, not a profitable strategy.

## Packaging and connector evidence

- Build script `python tools/build_skills.py --zip-dir /mnt/data/trade_rc3_packages` exited 0 after code correction.
- Independent check: 24 ZIPs passed archive CRC/integrity, unique/path-safe entries and embedded plugin version checks; both marketplace catalogs contained six existing plugin paths; full OpenAI and Claude bundles each contained five modules.
- A standalone extracted `india-news.zip` archive CLI/integrity check passed. Full `tools/validate_archives.py` did not finish under execution limits; it is not a release-passing gate.
- Read-only FYERS quote, 5-minute index candles, current option chain, historical expiry discovery and expired contract catalog returned data successfully.
- Exact previously known expired NIFTY option request (`NSE:NIFTY26D1526000CE`, 2026-12-09) still failed `request failed: Invalid input`. Do not count as a Python defect or infer missing ITM/OTM outcomes.
- Remote `develop/v1.3.0` was confirmed on GitHub as RC2 SHA `c09d4655e08d0f25cf1aa911046e2d4f86a3d2dd` and its most recent successful Actions run corresponds to RC2. **No RC3 commit, RC3 CI run, merge or release was made.**

## Remaining gates

- Complete one uninterrupted combined automated test run on the corrected candidate (the 117-test run and seven additional tests passed separately).
- Complete full extracted-CLI archive validator and official host marketplace installation tests.
- Revalidate genuine historical news as-of provenance and multi-session option strikes when FYERS access returns.
- Check exact historical contract lot sizes and any live/paper broker risk ledgers before decision use.
- Run verified paper-only current snapshots and confirm no broker orders are placed.
- Publish this tested local candidate to `develop/v1.3.0` only, then run RC3 GitHub Actions. Do not touch `main` or create a release until explicit approval.

## Phase 3 local verification (2026-12-24 IST)

The restored corrected unified QA source archive was verified against its recorded SHA-256 (`4fb4183c941cf0ca8d8aa15eaf5abc02832701fa745b4938608d12f714a83e99`). On Python 3.12.16, the uninterrupted `python -m unittest discover -s tests -v` run completed successfully: **124 tests passed** (including seven synthetic workflow tests). `python tools/build_skills.py --zip-dir dist` and `python tools/validate_archives.py dist` both exited zero. All 22 individually installable archives passed isolated CLI execution and source comparison; two collection archives and both marketplace catalogs passed validation. The package rebuild changed no source archive files. The default risk cap remains Rs 1,000. No broker write operations were performed. These results supersede the earlier local timeout notes above; genuine data and host installation limitations remain open. GitHub CI is a separate verification gate.
