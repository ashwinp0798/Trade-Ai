# India Trader skill pack

Claude skills for the Indian market: NSE and BSE, Nifty, Bank Nifty, Sensex, and F&O options with an
ITM / ATM / OTM view of every strike. It is modelled on the US
[day-trader-skill](https://github.com/Jakeschincariol/day-trader-skill) idea (scan, check news, plan,
size, simulate) but rebuilt for India: lots instead of shares, weekly and monthly expiries, rupees,
IST, NSE/BSE holidays, STT and the new 15:45 F&O close.

Free, no signup, no API key. Plain Python 3.8+ (standard library only). **Nothing in this pack can
place an order.** It has no broker connection and holds no keys.

## The five skills

| command | job | what it does |
| --- | --- | --- |
| `/india-scanner` | Chart Scanner | Nifty 50 / Bank Nifty / F&O stocks: 20-day breakout, 20-DMA reclaim, oversold, 15-minute opening-range breakout from 09:15 IST. |
| `/india-news` | News Monitor | Google News (India) headlines for the index or your stocks, tagged RBI / results / FII / crude / global / SEBI / USFDA / ban, only what is new. |
| `/india-options` | Options Desk | Expiries, option chain (NSE, NSE CSV, or offline Black-Scholes model), **ITM3 to OTM3 ladder** for calls and puts with premium, intrinsic vs time value, IV, delta, theta per lot per day, cost per lot and breakeven; ATM straddle, PCR, OI walls, max pain; Black-Scholes calculator; expiry payoff for spreads, straddles and condors. |
| `/india-plan` | Planner + Risk | Stop and target on the premium, lots sized to your max loss (charges included), PASS or BLOCK against your limits, entry window, holidays, expiry-day and physical-settlement warnings, estimated charges, a manual order ticket. |
| `/india-timemachine` | Time Machine | 10,000 simulated sessions plus a replay of every past session on today's contract, repricing the option each 5 minutes so theta is included: odds of target first, stop first, or neither. |

## Install

Copy **all** the `india-*` folders together (they share `india-common/`):

```
cp -r india-* ~/.claude/skills/            # Claude Code, global
# or as a project: copy them into <repo>/.claude/skills/
```

Claude.ai: upload each `india-*` skill, keep `india-common` beside them. No skills support at all?
Paste a `SKILL.md` into a chat and it works as a mode; you lose the Python tools.

Everything lands in a `trader/` folder in your working directory (override with `TRADER_DIR`).

## A session

```
/india-scanner        scan.py orb --universe banknifty --at 10:15
/india-news           news.py --symbols HDFCBANK SBIN
/india-options        options.py expiries NIFTY
                      options.py chain NIFTY --source csv --csv oc.csv --spot 25728.55
                      options.py ladder -n 3        # ITM3 ... ATM ... OTM3, calls and puts
                      options.py summary            # straddle, PCR, OI walls, max pain
/india-plan           plan.py size --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
                          --spot 25728 --entry 48 --stop 36 --rr 2 --commit
/india-timemachine    timemachine.py --index NIFTY --kind CE --strike 25800 --expiry 2026-12-22 \
                          --entry 48 --stop 36 --target 72 --start 10:20
```

Then you decide, and place the order yourself in your broker's app.

## India specifics built in (checked 2026-12-21; exchanges revise these)

- Lots: Nifty 65, Bank Nifty 30, FinNifty 60, Midcap Nifty 120, Sensex 20.
- Expiries: Nifty weekly on **Tuesday**, Sensex weekly on **Thursday**, Bank Nifty / FinNifty /
  Midcap Nifty **monthly only** (last Tuesday). An expiry on a holiday moves to the previous trading day.
- From 7 Dec 2026: F&O trades till 15:45; index contracts expiring that day stop at 15:30 and settle on
  the 15:00 to 15:30 VWAP; the cash market has a 10-minute closing auction (15:30 to 15:40).
- Index options are European and cash-settled. **Stock options are physically settled.**
- One source says the Sensex lot becomes 25 from the Jan 2027 contracts; confirm with the BSE circular.
- 2027 holidays are not shipped: add them to `trader/holidays.json` once NSE publishes the list.

Override any lot, step or expiry day in `trader/instruments.json`; set your own limits in
`trader/config.json` (see `india-plan/SKILL.md`).

## Honest limits

- **Live data paths are untested against the real sites.** The build environment could not reach
  nseindia.com, Yahoo or Google News, so those fetchers (NSE option chain, Yahoo bars, Google News RSS,
  NSE F&O lot file) are written to the known formats but not exercised live. Everything else (expiry
  rules, Black-Scholes, ITM/ATM/OTM labels, CSV parsing, sizing, the simulator, news tags, scanner
  rules) is covered by 50 offline tests. If a fetcher breaks, tell Claude what it printed.
- **NSE blocks scripts often.** The reliable route is NSE's own CSV download from its option-chain page
  (`--source csv`). `--source model` is a theoretical chain for learning, labelled as such.
- **Yahoo is free and unofficial**: it can lag, skip bars or rate-limit.
- **Index lists are a snapshot** typed from memory. Verify before relying on them.
- **The Time Machine holds IV constant** and ignores gaps, spreads and charges.
- **Charges are an estimate.** STT and exchange rates change: check your broker's calculator.
- **Margin is not modelled.** Selling options is not sized here at all.

## Fine print

**Not investment advice, and not SEBI-registered research or advice.** This is software that reads
public data and does arithmetic. It cannot see the future. F&O is high risk: SEBI's own studies found
that most individual F&O traders lose money. You can lose more than you expect, quickly. Decide for
yourself and talk to a SEBI-registered adviser if you need advice. Not tax advice either: F&O income is
business income under Indian tax rules, so talk to a chartered accountant.

## Tests

```
python3 -m unittest discover -s tests -v
```

## Files

```
india-common/       inlib.py (calendar, expiries, Black-Scholes, fetchers), data/{instruments,holidays,universe}.json
india-scanner/      SKILL.md, scan.py
india-news/         SKILL.md, news.py
india-options/      SKILL.md, options.py
india-plan/         SKILL.md, plan.py
india-timemachine/  SKILL.md, timemachine.py
tests/              test_all.py (offline)
```

MIT. Change it however you like.
