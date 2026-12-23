---
name: india-news
description: "India market news monitor. Pulls Indian market and stock-specific headlines (Google News India), tags them (results, RBI, FII/DII flows, crude and global cues, SEBI and USFDA regulatory, macro, deals, F&O ban or halt, IPO, broker ratings), ranks market impact HIGH/MEDIUM/LOW, labels each item SPECULATIVE, UNCONFIRMED or PRIMARY-SOURCE? and shows only what is new in IST. Use when the user asks for market news, why Nifty or Sensex is moving, news on a stock, RBI or SEBI announcements, FII DII activity, corporate results, crude or global market developments, a morning briefing, or before options analysis and trade planning."
argument-hint: "[--symbols RELIANCE INFY]"
---

# India News

## How to run it (read this first)

The Python in `scripts/` is supporting code. It does NOT run by itself: you run it with the Bash tool, and
the user will see a permission prompt. Prerequisites: Python 3.8+ on PATH (`python3` on macOS/Linux; on
Windows try `python` or `py -3`), nothing to pip install, and internet access only for live data.

1. Check Python once: `python3 --version` (then `python --version`, then `py -3 --version`).
2. Run the tool with the real path, quoted because Windows paths can contain spaces.
3. Report the tool's output as it printed it. Never edit its numbers or fill gaps from memory.
4. If Python or the network is unavailable, SAY SO. Then either stop, or do the analysis by hand with web
   search, and label every figure by source and time, mark hand calculations "approximate", and never present
   them as tool output.
5. Files the tools write go to `trader/` in the working directory (set `TRADER_DIR` to change it).

## Commands

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-news/news.py"                                   # market headlines, last 24h
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-news/news.py" --hours 12 --symbols RELIANCE "HDFC Bank" SBIN
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/india-news/news.py" --all --dry-run                   # show seen items again
```

Reads Google News RSS only (no keys). `trader/state/news_in.json` remembers what was shown. A leading `!`
marks results, RBI, regulatory and ban/halt items.

## Verified versus speculation (do this properly)

The script's labels are first-pass heuristics from the wording and publisher, not fact checks:

- `SPECULATIVE`: wording like "may", "likely", "sources said", "in talks", "plans to".
- `UNCONFIRMED`: a media report nobody has checked yet.
- `PRIMARY-SOURCE?`: the publisher looks like an official body (RBI, SEBI, NSE, BSE, PIB, ministry).

To call anything **verified**, open the story with web_fetch, and for exchange or regulator news open the
primary document (RBI press release, SEBI circular, NSE/BSE announcement, company filing). Then say what you
checked and when. If you cannot open it, keep it UNCONFIRMED and say it could not be checked.

## Market impact

HIGH = results, RBI/MPC, SEBI/USFDA/regulatory, F&O ban or halt. MEDIUM = flows, crude, global cues, macro,
deals, IPOs, ratings. LOW = no tag. For an option holder, an event inside the trade (results tonight, RBI
decision, a Fed night, expiry day) can gap the underlying and crush or spike IV, and a stop does not protect
against a gap.

## Rules

- Name the publisher and link every claim. Headlines are leads, not facts.
- Filings beat headlines. Check NSE's F&O ban list when a stock is mentioned as in ban.
- Say when nothing is new instead of padding. No predictions and no buy/sell calls.
- Data label: headlines as published by Google News India, times IST; say how old the newest item is.

## Data integrity (applies to every answer)

- **Never invent a live price, premium, OI, IV, lot size, charge rate or date.** If it was not in a tool
  result, a user message or a source you opened, say it is unavailable.
- **Label every datum**: LIVE (fetched now, say the time), DELAYED, HISTORICAL, SNAPSHOT (user file), OFFLINE,
  SIMULATED, or THEORETICAL (model price). State the source and the as-of time next to it.
- **Separate facts, calculations and assumptions.** Say which is which.
- **Contract rules go stale.** Lot sizes, expiry days, trading hours and charge rates come from the dated
  `rules_banner` the tools print. Repeat that date and source, and tell the user to confirm on the NSE/BSE
  circular or their broker. If the date is more than 30 days old, call it stale.
- **Simulated results are frequencies in a model, never promises.**
- **Always give risk/reward and maximum loss** for any trade idea. Never place or promise to place a trade.
- Not SEBI-registered advice. Never claim to be a SEBI-registered investment adviser or research analyst.

## Risk disclosure

Derivatives trading in India carries a high risk of loss. SEBI's own studies found that most individual F&O
traders lose money. Options can expire worthless, and short options can lose far more than the premium. This
plugin is education and analysis software, not investment advice and not SEBI-registered research or advice.
It never connects to a broker and never places an order. Decide for yourself, and speak to a SEBI-registered
adviser if you need advice. F&O income is taxed as business income: ask a chartered accountant.
