## v1.3.0 RC6 — D1–D5 development candidate, 2026-12-24/25

- Reject inconsistent explicit or inferred IV/entry model prices before simulation.
- Theoretical Monte Carlo and underlying-path replay use idealized barrier fills for stop/target P&L and model close for flat exits; explicitly gross before charges and slippage. Actual option-candle replay is unchanged.
- D2: validate requested lots per instrument against the effective dated instrument or cached stock-lot table. Reject mismatches and missing references unless the caller explicitly supplies a contract-specific override and source; preserve the exception in the plan. Workflow forwards only explicit opt-ins.
- D3: enforce external state paths, reject relative/inside-code state and preserve prior historical outputs with an as-of run marker and exclusive writes; validate workflow output location and display the resolved state directory in diagnostics.
- D4: distinguish Monte Carlo from option-candle replay, identify the mode-selecting flags and exact missing arguments before state writes. Clarify planner handoff, retain BLOCK and hypothetical replay semantics. Explicit conflicting model-only flags are refused.
- D5: show the last completed candle start and end for all successfully evaluated symbols, even when no setups or ORB triggers are returned. Preserve a separate evaluated_bars audit in watchlist.json.
- CI: descriptive functional checks, full platform regression checks and named package validation steps.
- No risk configuration change; fresh hosted installation and functional testing remain pending.

## v1.3.0 RC5 — packaging candidate, 2026-12-24

- Generate complete OpenAI listing metadata for the full plugin and every individual module; validate mandatory non-blank text, supported category, capabilities, text limits and optional HTTPS links.
- Expose the candidate version in manifest versions, OpenAI display names, plugin ZIP filenames, standalone collection names, versioned skill identities and diagnostics.
- Preserve plugin IDs and trading behavior; no risk configuration changes. Hosted installation remains a separate acceptance test.

## v1.3.0 RC4 — development candidate, 2026-12-24

- Saved-data scanner and option replay support 1/3/5/10/15/30/60-minute bars; daily/weekly/monthly scanner and session-aligned aggregation with incomplete-bucket exclusion.
- Updated official 2026 and 2027 NSE F&O regular-session holidays; unknown automatic expiry years fail closed.
- Invalid payoff sides, leg inputs and lot sizes rejected; explicit structured IV units; visible forming range; clearer historical news and simulation validation.
- Independent offline multi-timeframe ORB/ITM/ATM/OTM harness; genuine FYERS QA results in RC4_STATUS.md. No risk configuration changes.

## v1.3.0 RC3 — local candidate, 2026-12-24

- Unified workflow QA addendum: fail-closed future-as-of saved-news rejection, one unit regression and seven isolated synthetic cross-plugin tests. See `UNIFIED_E2E_REPORT_V1.3-RC3.md`.

- Preserve valid non-expiring NSE index-option candles through 15:45 IST from 2026-12-07, retaining the 15:30 expiry-day cutoff and conservative unknown-contract handling.
- Display scanner bar start separately from signal availability; correct JSON input and trigger-count labels. Display option input provenance.
- Genuine FYERS-to-Python integration and risk-blocked replay validated; see TEST_REPORT_V1.3-RC3.md.

# Changelog

## 1.3.0 release candidate
- Strict timezone-aware as-of processing and a versioned JSON candle/chain/news boundary.
- No missing OHLCV substitution; complete bar and opening-range validation.
- Historical options clock, snapshot-based Greeks, partial OI metrics suppression.
- Structured risk approval/rejection; explicit lot, configurable slippage/charges, protected historical ledger.
- Actual option OHLCV replay with stop/target/time exits, conservative ambiguity, gap and no-fill assumptions.
- Theoretical Monte Carlo kept separate; low-diversity evidence warnings.
- Historical news filtering and explicit RSS fallback.
- File-based FYERS adapter, isolated saved-snapshot orchestrator.
- Marketplace packages for Claude and OpenAI; five standalone ZIPs; separate full and individual plugins.
- Candidate CI and offline regression/archive tests.

## 1.2.0
Stable source snapshot preserved on separate baseline branch. No stable release overwritten.

## 1.3.0 RC2
- Added separately named -v130 standalone skills to diagnose/avoid older installation identity collisions.
- Added explicit build marker 1.3.0-rc2.
- FYERS adapter handles the reported 15:30/15:35 IST zero-volume placeholders with audited exclusion;
  nonzero-volume post-close and other out-of-session rows still fail closed.
- Explicit NIFTY FYERS index alias, retaining provider request symbol in normalized metadata.
- Added synthetic 77-row session regression and versioned ZIP execution validation.
- CI excludes unavailable Python 3.8 on ubuntu-latest; Windows Python 3.8 remains tested.
