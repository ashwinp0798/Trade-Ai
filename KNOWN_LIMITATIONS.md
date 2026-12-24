# Known limitations

- Remote repository scripts exist; exact cause of prior marketplace runtime resource omission is
  unconfirmed. New manifests and archives have local structural tests, not a verified marketplace install.
- Actual FYERS connector access not available in the development execution session. Adapter tested only
  with mocked/synthetic shape; provider wrappers may need explicit extraction by host.
- Historical Dec 23, 2026 NIFTY data was not supplied here. Synthetic regressions are not verified market data.
- Calendar, lot sizes, charges and universe snapshots are not historical master data; confirm with
  date-appropriate exchange/broker sources. Explicit historical lot and charge assumptions required.
- Chain completeness is an assertion from provider metadata/host, not independently verified. Partial
  chain cannot justify whole-chain metrics. Single option OHLCV cannot reconstruct a chain.
- Live/paper orchestrator operates on supplied saved snapshots, not continuously streaming quotes.
  It does not autonomously select trades/strikes or submit orders.
- Historical replay models single-session long-option fills from 5-minute OHLCV. First next open must
  meet limit; stops have priority where candle path ambiguous. No queue/market-depth model or tick precision.
- Historical prior-risk ledger optional for isolated single-case runs; no portfolio-aware multi-session backtester.
- Monte Carlo frequencies are theoretical, not market forecasts. Diversity threshold is a configurable
  heuristic, not statistical significance. Underlying-return sampling ignores many real effects.
- News fallback is caller-provided HTTPS RSS; relevance/coverage can differ. Article publication time
  cannot prove no later edits. DNS and unavailable sources are not code defects.
- Windows compatibility covered by authored CI matrix, not executed locally. Official Claude CLI validator
  and actual ChatGPT/Claude import have not been run here.

RC2: user-reported unique scanner check passed; existing unversioned installations reported engine 1.2.0.
The exact cache/import cause remains unconfirmed. Versioned standalone packages avoid the naming collision,
but other host installs and the real FYERS raw response handoff remain unverified.

## RC3 unified QA clarification (2026-12-24)

- Read-only FYERS MCP access was available during this QA run, although direct market-network access from the local Python container was not. Current chain/quotes and index candles were accessible, but repeated expired-option candle retrieval still returned `Invalid input`. Earlier bullets refer to older test environments.
- Saved JSON news now refuses a snapshot created after the historical analysis as-of; this does not establish that the available news feed captured every contemporaneous item or that articles were not edited later.
- Cross-plugin synthetic tests have passed, but one uninterrupted full-suite run with the seven additional tests has not been verified, and RC3 remote CI/host imports remain outstanding.
