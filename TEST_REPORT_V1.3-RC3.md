# Trade-Ai 1.3.0 RC3 — genuine FYERS integration pilot (2026-12-24)

A read-only FYERS MCP tool became available in the ChatGPT development session. Tool text was transferred programmatically into local files without model transcription or fabricated candles. Raw market data is kept outside Git; hashes below identify the saved responses.

| Test | Result |
|---|---|
| FYERS quote | Successful, code 200. Quote timestamp is 05:30 IST (date marker possible; not verified live tick). |
| Index history | 77 rows, raw SHA256 `318c87533407883fef856aeaec6b038fa51c12032351abda18151ce3a7749d54`. |
| Index adapter RC2 | Exit 0, 75 rows; excluded two zero-volume closing artifacts at 15:30 and 15:35. |
| Scanner at 10:24 / 10:25 IST | Waiting before close, SHORT trigger after completed bar; bar start 10:20, known 10:25, price 25337.55, range 25448.30 / 25354.60. |
| Historical option chain | Request using decision epoch returned "Please provide valid expiry" (provider status error). Expiry parameter returned current chain; used only for contract identifiers, never historical prices/OI. |
| Genuine 25350 CE/PE history, expiring 29 Dec | 78 rows each. RC2 adapter failed closed on nonzero 15:30+ volumes. RC3 session-aware adapter accepted all 78 at 15:45. |
| Partial historical premiums | From completed 10:20 candles (known 10:25): CE 153.30, PE 142.90. JSON source explicitly states candle closes, not provider snapshot. Chain and summary exited 0, skipped PCR/OI walls/max pain. |
| Planner | Default config, historical test lot 65 from bundled instrument reference, entry 142.90, default 30% stop/2R. Exit 1 VALID BLOCK: estimated one-lot stop loss with charges 2845.77 vs 1000 limit, zero approved lots. No settings overridden. Historical lot size not independently verified against the exact contract master. |
| Risk-blocked historical replay | Exit 0, RISK_BLOCKED, zero executed P&L and quantity. |
| Separate hypothetical replay | Exit 0, NO_FILL (first next candle open above submitted limit); no actual execution. No valid approval/fill on this scenario; successful filled real-candle replay not established. |
| Historical news | Exit 2 as designed when no saved historical input provided; genuine news unavailable for this replay. |
| Full regression | 115 tests passed after rebuilding bundles; initial bundle sync mismatch was corrected by rebuilding. Includes synthetic and mocked tests, not a measure of profitability. |
| Archive validator | 22 installable ZIPs, both collection ZIPs and marketplace catalogs validated. Local extraction/CLI and manifest checks only, not live marketplace install. |

Option raw SHA256 CE: `8b1d2faa7eecf339dec7be1b63adafd29aebe7a7388a41b8ab2f35de5b81bb30`.
PE: `5138b9d2d5e9691903aff370f127dc5937b02f50557d481631eae0ecb2f95dc6`.

## Confirmed defects corrected

1. The RC2 adapter treated all five-minute bars at or after 15:30 as outside its continuous session. NSE/FAOP/77356 (6 Nov 2026) and go-live circular NSE/FAOP/77753 (effective 7 Dec 2026) extend NSE index derivatives through 15:45 except expiring index contracts on expiry day. The new rule is scoped to recognized explicit NSE index-option symbols and explicit expiry; unknown instruments keep the conservative cutoff. Cash/index ORB continuous-session handling and configured risk flat-by are unchanged. Broader instrument/session calendar coverage requires further verification.
2. Scanner stdout mislabeled JSON as CSV, showed bar start as ambiguous "time", and counted waiting rows under --all as triggers. Corrected display labels and count. Structured signal_at already used the bar close. Option stdout now displays its input provenance.

References:
- https://nsearchives.nseindia.com/content/circulars/FAOP77753.pdf
- https://nsearchives.nseindia.com/web/mediaattachment/2026-11/FAQs_for_CM_and_FO_FOR_CAS_2.0_20261109152618.pdf (questions 13–15)

## Remaining gates

Authentic historical complete chain and news snapshot, genuine approved filled replay, sufficient diverse historical sessions for statistically meaningful simulation, installation of RC3 in user hosts, live marketplace installation, remote CI on RC3, approval before merge/release. No order tools used. No public release or main branch changes.
