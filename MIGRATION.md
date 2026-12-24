# Migrate from v1.2.0

Keep the original ZIPs and existing trader state backed up. Test v1.3.0 in a new directory and
disable old plugins during testing. Existing CSV columns and basic strategy commands are supported.
Historical runs now use explicit --as-of with timezone offset; options chain must have a matching
expiry and historical lot should be explicit. Old saved chain records without observation timestamp
no longer produce historical Greeks. Rebuild chain snapshots. Never treat old data as live.
Use structured risk_plan.json rather than order.json for replay. Historical state is isolated
unless --day-state is supplied. The real order log is not modified by historical replay.
Config adds slippage_per_unit (default 0; use an explicit documented assumption during replay).
No automatic upgrade or replacement of live trade records. To roll back, re-enable the preserved
v1.2.0 skill packages and use the original state directory.

RC6 D3: state inside installed skills/plugins or a source checkout is refused. Preserve existing
config.json, instrument overrides and trade ledger; back them up and explicitly select a reviewed
external live TRADER_DIR. The tool does not auto-migrate or silently change risk limits. For
historical analysis, create a separate, fresh external TRADER_DIR with the reviewed config and
references; do not copy the live ledger or old results. Supply --day-state separately if appropriate.
Result filenames are unchanged, but a historical run is tied to one as-of and existing outputs
cannot be overwritten. A new run directory is required for reruns.
