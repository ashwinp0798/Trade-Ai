# Test report

Run on 2026-12-21 in a Linux sandbox (Python 3.12, Claude Code CLI 2.1.353 installed from npm).
Only results that were actually executed are marked PASSED. Everything else is listed under NOT RUN.

## PASSED (executed)

| Check | How | Result |
| --- | --- | --- |
| Offline unit tests | `python3 -m unittest discover -s tests` (run 3 times, with ResourceWarnings as errors) | 81 tests, all OK |
| Original implementation preserved | the original 50 tests, run unchanged after moving files to `scripts/` and before any logic change | 50 / 50 OK |
| `plugin.json` and `marketplace.json` | `claude plugin validate .` | "Validation passed", no warnings |
| All five skills discovered | same validator, and `claude plugin details` | india-news, india-options, india-plan, india-scanner, india-timemachine (namespaced `india-trader-ai:<skill>`) |
| Marketplace add and install | `claude plugin marketplace add <local dir>` then `claude plugin install india-trader-ai@india-trader-marketplace`, `claude plugin list` | added, installed, enabled, version 1.1.0 |
| Skill frontmatter | parsed with PyYAML; names equal directory names, descriptions under 1024 chars | OK |
| Every script path a skill references exists; every documented flag is defined in its script | `tests/test_plugin.py` | OK |
| Scripts run from a copied install path containing spaces | all five tools run via `python3 "<root>/scripts/..."`, relative imports intact | OK (offline modes) |
| Python imports | all modules import; standard library only | OK |
| Windows compatibility (static only) | ASCII-only source, explicit file encodings, no POSIX-only calls, no shell, no tzdata dependency, no hard-coded separators | OK |

## FAILED during development (fixed)

- A test priced a model chain at 10:20 but read the real clock, so it failed after market hours. Fixed; the test
  is now clock-independent.
- An unquoted `: ` in a skill description would have been invalid YAML. All descriptions are quoted.
- A misaligned NSE CSV was once parsed silently into garbage. The parser now rejects it (earlier release).

## NOT RUN (cannot be claimed as passed)

- **Install from GitHub.** Nothing from this work has been pushed; the build environment has no write access to
  `ashwinp0798/Trade-Ai`. The local-directory marketplace install above passed; the GitHub install can only be
  confirmed after you push.
- **Windows execution.** Only static checks were possible.
- **Live data.** NSE, Yahoo Finance and Google News were unreachable from the sandbox, so the NSE chain fetch,
  Yahoo bars (scanner, Time Machine), Google News RSS and NSE F&O lot-file download were not exercised live.
  Their parsers are covered by offline fixtures only.
- **Interactive slash-command invocation and model behaviour.** The CLI confirms the skills are registered;
  typing them in a live session and checking that Claude follows the instructions was not possible without a
  logged-in session.
- Anthropic's plugin-directory safety scan and policy review (the validator says it does not run them).
