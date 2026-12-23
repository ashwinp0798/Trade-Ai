# India Trader AI v1.2.0 — test report (2026-12-23)

Source: user-provided Trade-Ai-main.zip, Git commit eee820baba563cb0af6979eb777016f05e65327d.
Environment: Linux, Python 3.12.16. No Claude CLI or authenticated Claude session was available.

## Verified

- Original repository: all 81 offline tests passed before changes.
- Updated repository: all 93 offline tests passed (81 existing cases, including updated packaging assertions, plus 12 new cases).
- Each of the five skills was copied to its own independent directory containing spaces, without the plugin root,
  and invoked by absolute Python path with Claude-specific environment variables unset. All five --help and
  offline diagnostic checks passed; shared JSON and pricing engine were accessible.
- Each packaged engine and shared resource matches its canonical source byte for byte.
- Scanner: snapshot universe and user-provided daily CSV executed; simulated DNS failure explicitly reported
  unavailable and did not overwrite a watchlist.
- News: user RSS snapshot parsed; simulated network failure returned nonzero status.
- Options: offline model chain and ladder executed; missing spot rejected rather than attempting network.
- Planner: status ran from isolated skill; original unit tests cover sizing/limits.
- Time Machine: synthetic and CSV history simulations executed using test fixtures.
- Existing data integrity and static portability checks passed.
- No network was needed for any test. Fixture values are test data, not financial market quotes.

## Not verified

- Claude Web/Desktop marketplace installation or standalone skill upload after these changes.
- Official Claude Code validator or actual login/session; the previous v1.1.0 results are in TEST_REPORT_V1.1.md.
- Actual Windows execution or Python 3.8 execution; only static checks and Linux 3.12 execution performed.
- Real NSE, Yahoo, Google News data connectivity or correct live provider responses.
- Current market rules, fees and instrument values: carried over from the input release and not independently
  fact-checked. Confirm with the exchange/broker; do not treat default risk limits as user-approved.

## Compatibility notes

The underlying calculations were retained. Scripts now travel with each skill, with extra offline input
options and explicit network errors. Claude might still strip supporting resources in a marketplace install;
the five separate skill ZIPs are a second installation route. Neither packaging approach can alter the
host's network permissions. Cloud working state may be ephemeral.
