# Trade-Ai v1.3.0-rc6 — D2 QA (2026-12-25)

Scope: D1 + D2 local development checkpoint. D3–D5 pending. No GitHub updates, changes to risk configuration, real orders, or hosted RC6 installation. All new D2 tests use synthetic price inputs, not live market or actual contract-master data.

## Reproduce D2
With NIFTY, entry 20, stop 15, target 30, lot 1, synthetic strike/expiry, test time 2026-12-21 10:00 IST:
- Before D2: exit 0, PASS, 189 lots / 189 quantity, modeled stop loss Rs 997.89.
- After D2: exit 1, BLOCK, reference lot 65, requested lot 1, approved quantity 0, executed P&L 0, no new manual order ticket.

## Design
Validate the explicit lot against the selected instrument's effective dated reference (bundled instruments.json, user-selected instruments.json, or cached stock-lot reference). No common lot size is assumed. Historical mode still needs an explicit lot. Nonpositive/noninteger lots are rejected. Unknown or mismatched lots fail closed unless the caller explicitly supplies --allow-lot-override and nonblank --lot-source with the exact contract evidence. The source is user-attested and not verified by Python. Valid overrides still undergo all existing loss, position, timing and day-state checks. risk_plan.json records the decision, reference, requested lot and exception provenance. The workflow passes through only explicit override opt-ins. No modification to bundled lot values or inlib.py risk configuration. The dated reference is not a live contract master.

## Regression and functional evidence
- 11 new planner tests PASS (including all five index defaults and matching/mismatched input per index, cross-index mismatches, aliases, historical explicit requirement, invalid values, overrides, risk cap, cached and unknown stock lot handling, existing local instrument table). One old stock fixture now explicitly identifies its synthetic override source.
- 2 additional unified workflow tests PASS: mismatch stops before replay; explicitly sourced historical exception passes only under normal risk checks.
- Full suite: 166/166 PASS, including all 8 D1 tests.
- 24 installation ZIPs and both marketplace catalogs: local validation PASS.
- Extracted combined Claude and ChatGPT packages each passed 5 targeted planner invocations (NIFTY 1 BLOCK, NIFTY 65 PASS, BANKNIFTY 30 PASS, SENSEX 20 PASS, SENSEX 65 BLOCK).
- Using the same synthetic price/risk inputs, the unmodified repository table produced:

| Index | Reference lot | Requested lot | Approved qty | Result |
| --- | ---: | ---: | ---: | --- |
| NIFTY | 65 | 1 | 0 | BLOCK |
| NIFTY | 65 | 65 | 130 | PASS |
| BANKNIFTY | 30 | 30 | 180 | PASS |
| SENSEX | 20 | 20 | 180 | PASS |
| FINNIFTY | 60 | 60 | 180 | PASS |
| MIDCPNIFTY | 120 | 120 | 120 | PASS |
| BANKNIFTY | 30 | 65 | 0 | BLOCK |
| SENSEX | 20 | 65 | 0 | BLOCK |

The numeric results are synthetic software validation, not executable trade recommendations. The Rs 1000 configured per-trade cap remains unchanged. Hosted RC6 acceptance and remote CI are not executed.

## Next
D3–D5, final regression and hosted acceptance, then push the complete RC6 after all confirmed defects fixed per owner instructions. No main merge or release publishing.
