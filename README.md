# India Trader AI

A Claude Code plugin for the Indian market: NSE and BSE, Nifty, Bank Nifty, FinNifty, Midcap Nifty, Sensex and
F&O options, with an ITM / ATM / OTM view of every strike. Inspired by the US
[day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill), rebuilt for India: lots instead of
shares, weekly and monthly expiries, rupees, IST, NSE/BSE holidays, STT and the 15:45 F&O close.

**It analyses. It never places orders**, has no broker connection and holds no keys.
**Not SEBI-registered investment advice.** See [Risk disclosure](#risk-disclosure).

## Install (3 steps)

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

The skills are instructions for Claude. The Python in `scripts/` does the arithmetic (Black-Scholes, lot sizing,
expiry rules, simulation). **Python does not run by itself**: Claude runs it through its Bash tool, and Claude
Code asks your permission first.

- **Needed for the calculations:** Python 3.8 or newer on your PATH. Nothing to `pip install` (standard library
  only). macOS/Linux use `python3`; on Windows Claude tries `python` and `py -3`.
- **Needed for live data:** internet access. Without it the tools say so and the offline modes still work.
- **If Python is missing:** Claude must say so and must not pretend the numbers came from the tool.

Files the tools create (chain, watchlist, order ticket, day limits) go in a `trader/` folder in the folder where
you started Claude. Set `TRADER_DIR` to move it.

## Data sources

| Data | Source | Label |
| --- | --- | --- |
| Option chain | NSE website, or the CSV you download from NSE's option-chain page | LIVE/near-live, or SNAPSHOT |
| Option chain (offline) | Black-Scholes model | THEORETICAL, not quotes |
| Prices and bars | Yahoo Finance (unofficial, free) | HISTORICAL / possibly delayed |
| News | Google News India (RSS) | headlines as published, IST |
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

```bash
python3 -m unittest discover -s tests -v         # offline tests, no network
claude plugin validate .                          # the official manifest and layout check
```

Results from the last run are in [TEST_REPORT.md](TEST_REPORT.md).

## Repository layout

```text
.claude-plugin/plugin.json, marketplace.json
skills/india-scanner|news|options|plan|timemachine/SKILL.md
scripts/india-common/ (inlib.py, data/*.json)   scripts/india-*/ (scan.py, news.py, options.py, plan.py, timemachine.py)
tests/    assets/icon.png    README.md    LICENSE    TEST_REPORT.md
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
