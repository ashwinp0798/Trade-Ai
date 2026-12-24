# RC4 multi-timeframe QA — 2026-12-24

Development candidate, engine 1.3.0 / build 1.3.0-rc4. No real orders, no risk-limit changes, no main merge or release.

## Genuine FYERS history
- NIFTY index 22–24 Dec 2026: 1,155 raw 1m rows, 30 zero-volume post-close placeholders excluded, 1,125 regular-session bars.
- Eight active NIFTY 29 Dec 2026 option symbols: 25300PE, 25350PE, 25400CE/PE, 25450CE/PE, 25500CE/PE. Each had 1,170 1m candles over the three sessions, 9,360 in all; explicit contract identity and 15:45 close on non-expiry dates. Symbols confirmed by current FYERS chain only; its prices were not used as historical quotes.
- Actual 2026 daily NIFTY: 243 rows, including two special weekend sessions. 51 full regular-session week buckets, 11 full regular-session months. Partial first week and incomplete December month excluded respectively. Special sessions 1 Feb and 8 Nov excluded from week/month aggregation; regular-session coverage verified against calendar. Daily scan sideways, weekly bullish, neither had a setup at final snapshot; monthly strategy correctly rejected insufficient 25-bar history.
- NSE holiday source: https://nsearchives.nseindia.com/content/circulars/FAOP71777.pdf (2026), https://nsearchives.nseindia.com/content/circulars/FAOP72262.pdf (Jan 15), https://nsearchives.nseindia.com/content/circulars/FAOP78112.pdf (2027). Calendar holiday shift verified by regression.

| Interval | Complete index bars | Opening range | Independent scenarios | Risk blocked |
|---|---:|---:|---:|---:|
| 1m | 1125 | 15m | 9 | 9 |
| 3m | 375 | 15m | 9 | 9 |
| 5m | 225 | 15m | 9 | 9 |
| 10m | 111 | 30m | 9 | 9 |
| 15m | 75 | 15m | 9 | 9 |
| 30m | 36 | 30m | 9 | 9 |
| 60m | 18 | 60m | 9 | 9 |
| Total | — | — | 63 | 63 |

Rules: first completed ORB break, ATM nearest 50 strike and one strike each ITM/OTM; latest option 1m close known at signal; 20% premium stop and 50% target; first next eligible 1m open only if risk approved; unchanged config ₹1,000 risk per trade, 15:15 flat-by. One-lot planned loss at stop incl estimated charges ranged ₹1,118.32–₹2,769.23, based on **conditional** 65 lot (exchange circular FAOP/70616 supports 65, exact contract master not available). 63 blocked; no fills and zero executed P&L, not profitability evidence. No news or historical chain snapshot was used. Same 3 sessions across timeframes, not independent statistical evidence. Different opening ranges for coarse intervals are a confounding variable, not a pure timeframe comparison. No raw market data committed.

## Code changes
Invalid payoff leg/lot rejected, 2027 official NSE holidays, explicit IV unit normalization, range-forming display, historical news/simulation error clarity, interval-aware scanner/adapter/replay/workflow and offline independent scenario harness. Defaults remain 5m scanner/replay, 1d daily, 5m Monte Carlo. Risk limits and execution policy unchanged.

Local validation: 137 automated tests passed; all 24 ZIPs validated (22 extracted standalone/plugin packages, 2 collections), plus both marketplace catalogs. GitHub Actions and actual RC4 hosted imports require independent verification.
