---
name: india-news
description: "India market news monitor. Pulls Indian market and stock-specific headlines (Google News India), tags them (results, RBI, FII/DII flows, crude and global cues, SEBI and USFDA regulatory, macro, deals, F&O ban or halt, IPO, broker ratings), ranks market impact HIGH/MEDIUM/LOW, labels each item SPECULATIVE, UNCONFIRMED or PRIMARY-SOURCE? and shows only what is new in IST. Use when the user asks for market news, why Nifty or Sensex is moving, news on a stock, RBI or SEBI announcements, FII DII activity, corporate results, crude or global market developments, a morning briefing, or before options analysis and trade planning."
argument-hint: "[--symbols RELIANCE INFY]"
---

# India News

## How to run it (read this first)

This skill includes its own executable and shared data. It does NOT run by itself: use the available Python/code execution tool (Bash when available). Python 3.8+ is required; no pip packages. Live fetches require permitted internet access.

1. Locate the actual directory containing this skill's loaded `SKILL.md` (whether installed from a marketplace, uploaded as a ZIP, or used from Claude Code). Its executable is `scripts/india-news/news.py` relative to that directory. Do not use another similarly named plugin or assume a fixed install path.
2. Confirm the executable and `scripts/india-common/inlib.py` and `scripts/india-common/data/instruments.json` exist there. If not, report missing resources and stop; do not reconstruct the engine from memory. If the marketplace only exposes SKILL.md, use the individual self-contained skill ZIP from this release.
3. Check Python once (`python3 --version`, or `python --version` / `py -3 --version` on Windows). Run `scripts/india-common/diagnose.py` from this skill using its real path for offline package checks; add `--network` only to test permitted connectivity.
4. In the Bash examples below, set SKILL_DIR to the actual absolute skill directory first. If using another execution tool or PowerShell, substitute the real quoted executable path directly. No Claude-specific environment variable is required.
5. Set TRADER_DIR to the same absolute writable directory outside all installed skills/plugins and the source checkout for every invocation. The fallback `trader/` under a working directory is allowed only outside code trees for non-historical commands. If the host starts inside the installed skill, state writes fail closed without an external directory. Keep your existing live config and ledger together; never silently switch risk state. Cloud state may not survive a new conversation.
6. Check the exit code, stderr and output. Report actual output; never fill gaps from memory or claim execution if no tool ran. A nonzero exit or unavailable source is not a successful live result. Never bypass network policy.
7. Offline: use --rss-file FILE with a user-supplied RSS XML snapshot, or use a permitted web search separately and cite it. If all feeds fail, report unavailable, not "no news". Do not update the seen list on failure.

## v1.3.0 structured handoff and historical safety

For every --as-of workflow, set TRADER_DIR explicitly to a fresh absolute external run directory (copy only the reviewed config/reference files; never the live ledger or old outputs). All stages share one as-of. Existing historical result files are never overwritten; reruns use a new directory. Do not use a historical run directory for live state writes. Never reuse stale output from a failed command. Call FYERS MCP in the host only if it is available and authorized; save its unmodified history response as JSON using the actual tool output. The Python scripts cannot call MCP tools. Run the bundled scripts/india-common/fyers_adapter.py with the captured file, output path, exact request symbol, interval and timezone-aware as-of. For options include expiry, kind and strike. Do not reconstruct absent rows or convert a quote into a candle. JSON envelope details are in scripts/india-common/data_format.md.

Use --as-of ISO_TIMESTAMP with --rss-file or --news-json FILE for historical news. Undated or future headlines are excluded; stale items are not current. Optional --fallback-rss-url HTTPS_URL is an explicitly selected broad feed, not an equivalent query. Do not bypass network restrictions.

For unified analysis, execute Scanner -> News -> Options -> Risk Planner -> Historical Replay -> Final Report. Stop on missing required data; risk BLOCK is a valid result and actual executed P&L stays zero. Live and paper results are analysis only. If the host does not expose bundled scripts, stop and use the standalone skill ZIP instead. Verify the installed executable with --help and the diagnostic before performing analysis.

## Commands

Replace example inputs with the user’s actual requested symbols and parameters.

```bash
python3 "${SKILL_DIR}/scripts/india-news/news.py"                                   # market headlines, last 24h
python3 "${SKILL_DIR}/scripts/india-news/news.py" --hours 12 --symbols RELIANCE "HDFC Bank" SBIN
python3 "${SKILL_DIR}/scripts/india-news/news.py" --all --dry-run                   # show seen items again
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

## Offline RSS

Use `--rss-file FILE --all --dry-run` with a user-supplied RSS XML file. The timestamp filter still applies; a stale file is not live news.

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
