# Trade-Ai v1.3.0-rc5 — release candidate

Indian market analysis toolkit for ChatGPT, Claude and local Python. Five skills:
Scanner, News, Options, Plan, Time Machine. Analysis, simulation and paper workflows only;
no automatic broker orders. This is not investment advice or SEBI-registered research.

## Install
See [INSTALL.md](INSTALL.md) for Windows-friendly instructions, standalone skill uploads,
Claude marketplace and OpenAI/Codex marketplace. Prefer the standalone skill ZIPs until
marketplace execution has been confirmed on your own account.

## Source layout
- `scripts/`: canonical Python engine and data contract. Python 3.8+ standard library only.
- `skills/`: canonical SKILL.md instructions, generated self-contained script copies.
- `plugins/claude/`, `plugins/openai/`: generated complete and individual plugin packages.
- `.claude-plugin/marketplace.json` and `.agents/plugins/marketplace.json`: marketplace catalogs.
- `tools/`: builder, archive validator, FYERS history-file adapter and orchestrator.
- `tests/`: offline unit, isolated integration, network-failure and synthetic historical regression tests.

## Build and verify (PowerShell or Bash)

```text
python tools/build_skills.py --zip-dir dist
python -m unittest discover -s tests -v
python tools/validate_archives.py dist
```

Edit only canonical scripts and SKILL.md, then regenerate and commit the generated trees.
Do not edit generated plugin copies individually. No pip install required.
The release workflow prepares downloadable CI artifacts; it does not publish a release.

## Workflow
Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report.
Use isolated run directories to avoid stale state. No trade recommendation is inferred from missing data.
Use `tools/workflow.py REQUEST.json --config CONFIG.json --output NEW_DIRECTORY`.
Input details: [data format](scripts/india-common/data_format.md) and [examples](WORKFLOW.md).
For hosts with FYERS MCP, use read-only market data tools, save actual tool output, then normalize it.
Scripts never directly invoke MCP or place orders.

## Compatibility and safety
Historical analysis requires timezone-aware as-of and actual archived inputs. Use explicit historical lot
sizes, validated contract details and contemporary costs/rules. Simulations are NOT actual historical option trades.
Candle replay uses modeled fills, conservative ambiguous-bar ordering and no intrabar price certainty.
See [MIGRATION.md](MIGRATION.md), [CHANGELOG.md](CHANGELOG.md), and [KNOWN_LIMITATIONS.md](KNOWN_LIMITATIONS.md).

## Claude Code
`/plugin marketplace add ashwinp0798/Trade-Ai`
`/plugin install india-trader-ai@india-trader-marketplace`

Use the reviewed development branch or a candidate tag when testing. Confirm the installed build is 1.3.0-rc5. Do not treat successful package tests as hosted installation approval.
