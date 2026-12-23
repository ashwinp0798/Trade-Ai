# India Trader AI

A Claude Web/Desktop and Claude Code skill package (v1.2.0; cloud compatibility requires installation testing) for the Indian market: NSE and BSE, Nifty, Bank Nifty, FinNifty, Midcap Nifty, Sensex and
F&O options, with an ITM / ATM / OTM view of every strike. Inspired by the US
[day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill), rebuilt for India: lots instead of
shares, weekly and monthly expiries, rupees, IST, NSE/BSE holidays, STT and the 15:45 F&O close.

**It analyses. It never places orders**, has no broker connection and holds no keys.
**Not SEBI-registered investment advice.** See [Risk disclosure](#risk-disclosure).

## Update or install on Claude Web / Desktop

1. Back up any local changes. Update the GitHub repository using this release; the marketplace name and plugin
   name stay the same. In GitHub Desktop, create a new branch from main, copy the extracted repository contents
   (including .claude-plugin and .gitignore) over your clone, commit and push, then review and merge the PR.
2. In Claude, update/sync the existing Trade-Ai marketplace (or remove and re-add the plugin if no update is
   offered). Confirm the version is 1.2.0, then start a new conversation.
3. Ask Claude to load each skill and run its bundled scripts/india-common/diagnose.py with an actual path.
   A skill listing alone is not evidence of execution. Test with the offline commands below first.
4. If the marketplace still exposes only SKILL.md, disable the marketplace version to avoid duplicate skills.
   Extract the separate individual skill ZIP bundle, then upload each of its five ZIPs via Plugins > Add >
   Upload plugin (or Customize > Skills > Upload a skill, depending on the interface). Do not upload the
   outer ZIP that contains the five individual ZIPs. Enable code execution and start a fresh chat.

Custom skills with scripts/resources and ZIP upload are documented by Anthropic:
https://support.claude.com/en/articles/12512198-how-to-create-custom-skills
and https://support.claude.com/en/articles/12512180-use-skills-in-claude .
Neither a successful upload nor the local tests guarantee cloud execution or network access.

## Install in Claude Code (3 steps)

1. Install [Claude Code](https://code.claude.com) and open it in any folder (type `claude` in a terminal).
2. Register this marketplace, then install the plugin:

```text
/plugin marketplace add ashwinp0798/Trade-Ai

/plugin install india-trader-ai@india-trader-marketplace
```

3. Type `/india` and pick a skill from the list. If nothing shows, restart Claude Code.

Same thing from a normal terminal (no Claude session needed):

```bash
claude plugin marketplace add ashwinp0798/Trade-Ai
claude plugin install india-trader-ai@india-trader-marketplace
claude plugin list
```

Update later with `claude plugin marketplace update india-trader-marketplace` then
`claude plugin update india-trader-ai@india-trader-marketplace`. Remove with
`claude plugin uninstall india-trader-ai`.

## The five skills

Claude Code puts every plugin skill under the plugin's name, so the slash commands are the **prefixed** forms
below. You can also just ask in plain words ("scan Bank Nifty for opening-range breakouts") and Claude picks the
skill from its description.

| Slash command | What it does |
| --- | --- |
| `/india-trader-ai:india-scanner` | Nifty 50, Bank Nifty and F&O stocks: 20-day breakout/breakdown, 20-DMA reclaim, oversold, 15-minute opening-range breakout, bullish/bearish/sideways structure, illustrative entry / stop / target. |
| `/india-trader-ai:india-news` | Market and stock headlines (RBI, FII/DII, results, SEBI, crude, global), ranked HIGH/MEDIUM/LOW impact and labelled SPECULATIVE / UNCONFIRMED / PRIMARY-SOURCE?. |
| `/india-trader-ai:india-options` | Expiries, option chain, **ITM3 to OTM3 ladder** for calls and puts: premium, intrinsic vs time value, IV, delta, gamma, vega, theta per lot, cost per lot, breakeven; ATM straddle, PCR, OI walls, max pain, Black-Scholes calculator, spread / straddle / condor payoff. |
| `/india-trader-ai:india-plan` | Stop and target on the premium, reward:risk, lots sized to your max loss (charges included), estimated brokerage and statutory charges, PASS/BLOCK against your limits, expiry and physical-settlement warnings, a manual order ticket. |
| `/india-trader-ai:india-timemachine` | 10,000 Monte Carlo sessions plus a replay of past sessions, repricing the option every 5 minutes: share of paths hitting target first, stop first, or neither; what-if grid for spot move x time x IV. |

## Example workflow

```text
/india-trader-ai:india-scanner      scan Bank Nifty stocks for opening-range breakouts at 10:15
/india-trader-ai:india-news         news on HDFC Bank and SBI in the last 12 hours
/india-trader-ai:india-options      Nifty weekly expiry: show the ITM3 to OTM3 call ladder
/india-trader-ai:india-plan         plan a Nifty 25800 CE buy at 48 with stop 36, my max loss is Rs 1,000
/india-trader-ai:india-timemachine  what are the odds that trade hits 72 before 36?
```

Then you decide, and place any order yourself in your broker's app.

## How it works (and what must be installed)

Each skill now contains its own `scripts/<skill>/` executable and `scripts/india-common/` utilities and
data. They are synchronized from the canonical root `scripts/` implementation with `python tools/build_skills.py`.
No Claude-specific environment variable is required. Claude must locate the loaded SKILL.md directory and
invoke the real script path with the available code-execution tool.

- Python 3.8+, standard library only. No pip installation.
- Internet access is needed for live data; policy restrictions cannot be bypassed by this package.
- Keep a consistent writable working directory or set TRADER_DIR to one common absolute writable directory
  so tools share state. Cloud files may disappear between sessions.
- Do not run the planner's --commit or record commands without explicit user consent.

### Offline capabilities

| Skill | Offline path |
| --- | --- |
| Scanner | Built-in index universe snapshots; daily/ORB via user-supplied OHLCV CSV |
| News | User-provided RSS XML; an empty or failed feed is not evidence of no news |
| Options | NSE CSV snapshot with explicit spot, or theoretical model with explicit spot/IV |
| Planner | User-supplied inputs and risk limits; no orders |
| Time Machine | User-provided historical 5-minute OHLCV CSV or explicitly synthetic model |

CSV header: `symbol,timestamp,open,high,low,close,volume`. Use ISO-8601 timestamps with explicit
timezone offsets (daily data also accepts YYYY-MM-DD); five-minute bar start times for intraday inputs.
Use the same symbol string as the command and real data from an authorized source; the package does not
authenticate the export or prove its completeness. Never label user snapshots or model output LIVE.
The scanner's --bars-csv and Time Machine's --source csv --bars-csv are new in v1.2.0; news uses --rss-file.

### Diagnostic prompt for Claude

> Load each India Trader AI skill in turn. Find the actual directory of its SKILL.md; inspect the bundled
> script and data paths inside that directory. Run scripts/india-common/diagnose.py via Python using its
> absolute path and run the skill's own executable with --help. Use only India Trader AI files. Report
> actual exit codes and stdout; do not fabricate outputs. Do not run live fetches yet. Then test an offline
> model option chain from explicitly hypothetical numbers. Report if resources are still missing.

For local development, run `python scripts/india-common/diagnose.py` from the repo root. With --network
it checks HTTP reachability of official data hosts, not API correctness or price freshness.

## Data sources

| Data | Source | Label |
| --- | --- | --- |
| Option chain | NSE website, or the CSV you download from NSE's option-chain page | LIVE/near-live, or SNAPSHOT |
| Option chain (offline) | Black-Scholes model | THEORETICAL, not quotes |
| Prices and bars | Yahoo Finance (unofficial, free), or user OHLCV CSV | HISTORICAL / possibly delayed / SNAPSHOT |
| News | Google News India (RSS), or user RSS XML | headlines as published, IST / SNAPSHOT |
| Lot sizes, expiry days, hours | `scripts/india-common/data/instruments.json` | dated and sourced (see below) |
| Trading holidays | `scripts/india-common/data/holidays.json` | NSE circular, 2027 not yet shipped |
| Index members | `universe.json` | SNAPSHOT typed from memory: verify |

**Contract rules are dated.** Lot sizes (Nifty 65, Bank Nifty 30, FinNifty 60, Midcap Nifty 120, Sensex 20),
expiry days (Nifty weekly Tuesday, Sensex weekly Thursday, others monthly) and the 7 Dec 2026 hours change were
checked on 2026-12-21 from exchange/broker summaries. Every tool prints that as-of date and its sources, and
flags it STALE after 30 days. The exchanges revise these: confirm on the NSE/BSE circular or with your broker.
One source says the Sensex lot becomes 25 from the Jan 2027 contracts. Charge rates (STT, exchange, stamp) are
estimates: use your broker's calculator.

## Configuration

Create `trader/config.json` in your working folder to set your own limits (these are the defaults; replace them
with yours):

```json
{"capital": 100000, "max_loss_per_trade": 1000, "daily_loss_limit": 2000, "max_trades_per_day": 3,
 "min_reward_risk": 1.5, "position_cap_pct": 50, "entry_start": "09:30", "entry_end": "14:30",
 "flat_by": "15:15", "min_premium": 5.0, "rate": 0.06}
```

Override a lot size or expiry day in `trader/instruments.json`, and add holidays in `trader/holidays.json`
(`{"2027": ["YYYY-MM-DD"]}`).

## Testing

Run `python tools/build_skills.py` after changing canonical scripts. Generate individual ZIPs with
`python tools/build_skills.py --zip-dir dist`. The tests ensure each packaged copy is synchronized.

```bash
python3 -m unittest discover -s tests -v         # offline tests, no network
claude plugin validate .                          # the official manifest and layout check
```

Results from the last run are in [TEST_REPORT.md](TEST_REPORT.md).

## Repository layout

```text
.claude-plugin/plugin.json, marketplace.json
skills/<skill>/SKILL.md, scripts/<skill>/, scripts/india-common/ (self-contained copies)
scripts/india-common/ (inlib.py, data/*.json)   scripts/india-*/ (scan.py, news.py, options.py, plan.py, timemachine.py)
tools/build_skills.py    tests/    assets/icon.png    README.md    LICENSE    TEST_REPORT.md
```

## Known limitations

- **Live fetchers are not proven against the live sites.** NSE, Yahoo and Google News could not be reached from
  the build environment, so those fetchers follow the known formats but were not exercised live. NSE often
  blocks scripts: the CSV route (`--source csv`) is the dependable one. If a fetcher fails, Claude should say
  so rather than fill in numbers.
- **Option history is modelled.** The Time Machine reprices real past *underlying* paths with Black-Scholes; it
  has no real historical option quotes. IV is held constant. No gaps, spreads, slippage or charges.
- **Simulation percentages are frequencies in a model**, not probabilities of what will happen.
- **Buying options only.** Selling and spreads are not sized; margin is not modelled.
- **News labels are heuristics**, not fact checks. Nothing is "verified" until the primary source is opened.
- **Windows:** checked statically (ASCII source, explicit encodings, no POSIX-only calls, no tzdata needed) but
  not executed on Windows in the build environment.
- **Slash commands are prefixed** (`/india-trader-ai:india-options`) by Claude Code's design.

## Risk disclosure

Trading derivatives is high risk. SEBI's own studies found that most individual F&O traders lose money. Options
can expire worthless, short options can lose far more than the premium, and a stop-loss does not protect against
gaps or fast markets. This plugin is educational analysis software. It is **not** investment advice, not
SEBI-registered research or advice, and not a recommendation to buy or sell anything. Simulations are not
predictions or guarantees. You alone decide and bear the result; consult a SEBI-registered adviser if you need
advice. F&O profits and losses are taxed as business income: ask a chartered accountant.

MIT licensed.
