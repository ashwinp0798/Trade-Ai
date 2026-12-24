# Trade-Ai v1.3.0-rc6 — D3 QA (2026-12-25)

Scope: local D1–D3 checkpoint. No GitHub changes, merges, publishing, real orders, or changes to configured risk limits. New D3 tests use synthetic saved inputs.

## Reproduction against RC6 D1–D2
From actual extracted OpenAI combined plugin, with each module's script directory as the working directory, no TRADER_DIR:
- Scanner ORB as-of command exited 0 and wrote scripts/india-scanner/trader/watchlist.json.
- Repeating with a different as-of exited 0 and changed the previous watchlist bytes.
- Planner as-of command exited 0 and wrote scripts/india-plan/trader/risk_plan.json.
- Repeating these commands with explicit absolute external TRADER_DIR succeeded and redirected the output even before the fix.

## Fix
- Resolve and validate state paths. No writes within installed skills, plugin roots, host /mnt/skills, or source checkout. Reject relative/blank explicit TRADER_DIR, paths escaping the run directory, and symlink routes into code. Refuse rather than silently selecting a new risk configuration or live ledger. Normal nonhistorical external cwd/trader fallback is retained. Entrypoints avoid generating Python bytecode in package directories.
- Every state-writing --as-of command requires explicit external TRADER_DIR. A .trade-ai-run.json marker binds the directory to one normalized IST as-of. Existing result/live state prevents a historical run from reusing it. Same-as-of stages share the directory, but result writes are exclusive (no overwrite; use a fresh directory for reruns). Live state writes into marked historical directories are refused.
- Diagnostic reports resolved directory. Workflow rejects output inside code; offline converter/report paths are also guarded. Existing risk configuration and ledger are not auto-migrated. Historical filenames are unchanged.
- The first package-validation attempt correctly rejected the validator's old internal temp state location. Updated validation harness to use a package extraction directory and separate state sibling; rerun passed.

## Evidence
- 11 new tests PASS: all five installed-module default path refusal and package hash preservation; external shared historical state and read-only ladder; repeated historical outputs in all five modules and option-candle replay; differing as-of; prior live outputs; bad paths and symlink; historical-to-live rejection; normal external default config preserved; no silent legacy config migration.
- Full unittest suite 177/177 PASS, including D1 and D2 regressions. D1 explicit/inferred comparison now uses separate historical run directories with unchanged numerical checks.
- 24/24 installation ZIPs and both marketplace catalogs PASS on rerun. Both extracted combined Claude and OpenAI packages separately executed scanner/planner: default inside package refused, explicit external state accepted, repeat refused with prior bytes unchanged. Installed archive trees were byte-identical before and after.
- DEFAULT_CONFIG compared by parsed values against RC5: identical; max_loss_per_trade remains Rs 1000. No use of real market inputs or orders during D3 reproduction/tests.
- Hosted RC6 installation/functional acceptance and remote CI NOT EXECUTED. Cloud output persistence is host-dependent. D4–D5 remain pending. Retain RC6 identity; owner requested pushing complete verified changes only after all confirmed defects are fixed.
