---
name: india-news
description: 'India Market News Monitor. Pulls Indian market headlines from Google News (India edition) for the index or for the stocks you watch, tags each (results, RBI, FII/DII flows, crude, global cues, SEBI and USFDA regulatory, macro, deals, F&O ban or halt, IPO, broker ratings), flags the high-impact ones, shows only what is new since the last check in IST, and lists the next Nifty expiry as an event. Use when the user says "any news", "why is Nifty falling", "why is the market down", "what moved Sensex", "news on Reliance", "market news today", "morning briefing", "pre-market", "did anything break", "check the news on my watchlist", or before /india-options and /india-plan.'
argument-hint: "[--symbols RELIANCE INFY]"
---

# india-news

```bash
python3 "${CLAUDE_SKILL_DIR}/news.py"                                  # market headlines, last 24h
python3 "${CLAUDE_SKILL_DIR}/news.py" --hours 12 --symbols RELIANCE "HDFC Bank" SBIN
python3 "${CLAUDE_SKILL_DIR}/news.py" --all --dry-run                  # show seen items again
```

Reads Google News RSS only (no keys). `trader/state/news_in.json` remembers what was shown.
`!` marks results, RBI, regulatory and ban/halt items.

## Rules

- **Headlines are leads, not facts.** Before saying something happened, open the story (use web_fetch
  on the link) and read it. If it is paywalled or unreadable, say so.
- **Name the source and link every claim.** Google News gives the publisher; show it.
- **Say what it touches** (the stock, the index, the sector) and what the tag means for an option
  holder: an event inside the trade (results tonight, RBI decision, a Fed night, expiry day) can gap
  the underlying and crush or spike IV, and a stop does not protect against a gap.
- **Filings and exchange notices beat headlines.** For a company, check BSE/NSE corporate
  announcements on the exchange sites when it matters. A stock in the F&O ban list cannot take new
  positions; check NSE's list.
- **Say when nothing is new** instead of padding.
- No predictions and no buy/sell calls.

## Safety

Education and tooling, not advice. Nothing here places an order.
