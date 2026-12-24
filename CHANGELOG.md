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
