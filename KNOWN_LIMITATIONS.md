# Known limitations

## RC5 (2026-12-24)
- RC4 hosted OpenAI import exposed missing mandatory listing metadata. RC5 fixes this in the generator and adds offline validation against documented requirements. Hosted OpenAI import and actual module execution must still be tested on an eligible account.
- RC5 is a packaging-only candidate; engine logic and risk configuration are unchanged. RC4 market-data and replay limitations below remain applicable.

## RC4 (2026-12-24)
- Actual FYERS MCP index and active option candles were obtained in host QA, then handed unchanged to the offline Python adapter. The Python scripts do not authenticate to FYERS. Expired history previously returned provider errors; no workaround fabricates history.
- Genuine 22–24 December NIFTY comparison covers seven intraday intervals, 63 independent ATM/ITM1/OTM1 cases. All were blocked under the default ₹1,000 risk limit. No genuine risk-approved fill or realized P&L established; source lot 65 supported by NSE/FAOP/70616 but exact contract master not obtained.
- The daily-to-weekly/monthly aggregator uses verified 2026/2027 NSE regular sessions, not complete historical exchange-session metadata; 2026 special weekend sessions are explicitly excluded from weekly/monthly. BSE calendar not independently verified. Unknown expiry calendar years are not projected; explicit historical expiry and lot still required.
- Weekly scanner tested on 51 completed weekly bars. Monthly aggregation tested on 11 completed bars; insufficient for 25-bar strategy. Daily/weekly/monthly are trend scans, not long-horizon option holding simulations.
- Historical option-chain snapshots and genuine historical news coverage remain unverified. Individual option OHLCV is not a full chain. Provider completeness assertion is not independently verified; partial chain cannot justify whole-chain metrics. News article publication time cannot prove no later edits.
- Live/paper workflow accepts saved snapshots and does not stream or submit orders. Isolated replay models one session, first eligible open only, stop-first ambiguity, and gaps; not a queue/market-depth or tick fill model. Stops can exceed planned risk. Independent scenarios are not a shared portfolio.
- Monte Carlo remains theoretical 5m return sampling; no statistical reliability or profit guarantee. Charges and contract rules need date-specific verification.
- RC3 GitHub marketplace was user-tested on Claude; RC4 structural package validation and extracted CLI tests are not a fresh ChatGPT/Claude hosted install. Test actual installation separately. Remote CI is distinct from local regression tests.
