# Trade-Ai v1.3.0-rc6 — D5 and consolidated QA (2026-12-25)

## Scanner defect D5
Previously the scanner printed the last candle timestamp only for returned setup rows; filtering out a no-setup daily or waiting ORB result also removed timestamp evidence. Both daily and ORB scans now print the last successfully evaluated completed candle start and completion time regardless of setup status. The watchlist retains an independent evaluated_bars array; items and unavailable semantics are preserved. An ORB trigger's signal_at remains distinct from the latest completed candle. No trading rule or risk setting was changed.

## Local verification
Synthetic tests, Python 3.12.16 on Linux:
- Scanner D5: 5/5 new tests pass (daily cutoff, 5m waiting and future breakout exclusion, 3m cutoff, partial symbol results, trigger timestamp separation). The unified no-signal test also asserts that the report retains the candle audit.
- All 197 automated regression tests pass, including D1–D5.
- All 22 direct-install ZIPs and 2 collection ZIPs, extracted CLI checks and both marketplace catalogs pass archive validation.
- All six named GitHub Actions functional test selections ran locally: scanner 28, news/options 24, risk planner 24, Time Machine 28, data integrity/workflow 56, plugin packaging 37 (197 total).
- The full per-platform regression/ZIP matrix retains Ubuntu 3.12 and Windows 3.8/3.12; actual remote execution is a separate check.
- RC5 and RC6 DEFAULT_CONFIG values compared via Python AST and are identical; max_loss_per_trade remains INR 1000. No broker orders.
- No fresh genuine market data or hosted ChatGPT/Claude installation is asserted. See earlier RC6 D1–D4 reports for their separate verification details.

## GitHub checks
Six functional domain names describe the areas tested. The three compatibility jobs retain the full automated suite and package validation on their original platforms. The manually dispatched candidate build is non-publishing. Changing check display names may require the repository owner to update any branch-protection required-check selections; no protection settings were modified.
