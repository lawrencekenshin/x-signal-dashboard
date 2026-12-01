# Trader Lens

A second local dashboard that reads the existing Traders tab — no extra X pull — and shows where the traders agree, what they mention, how each one is leaning, how those leans change over time, and how directional calls line up with later prices.

News and media outlets in `accounts.json` are tagged `category: media` and appear in a News & Media section at the bottom. They are excluded from stance, consensus, mentions, heatmap, and call scoring.

Open it at [http://localhost:8788/traders-analysis/](http://localhost:8788/traders-analysis/) while the Signal Desk server is running (`python3 server.py` in `~/x-signal-dashboard`). A “Trader Lens” link in the main header goes here; “Signal Desk” on this page goes back.

## What it tracks

US indices (S&P, Nasdaq, Dow, Russell, VIX), sectors, single stocks, Bitcoin and Ether, gold, silver, oil, bonds, the US dollar, **and a pinned Taiwan / Korea strip**: TAIEX, TSMC, the Taiwan dollar, KOSPI, Samsung, SK Hynix, and the won. Those names stay visible even when almost nobody mentioned them this week.

## How stance is scored

A transparent keyword/rules classifier looks for bullish and bearish cues (breakout, buyer of, shorting, 50/80 door, “still has work to do”, and so on), respects nearby negation, and attaches each cue to the nearest ticker or market. Mention-only posts (a ticker and a chart, no direction) do not become calls. Low-confidence reads are labelled, and each call shows the reason it was classified. This is not a human reading of every chart, and it will miss sarcasm and some context.

## Prices

Daily closes from Yahoo Finance via `yfinance` (with a public chart-API fallback). US ETFs can lag over long weekends; the as-of date is always shown. Failures display as n/a. The comparison is informal and is not a track record.

## History

Every build writes `history/stance-YYYY-MM-DD.json` in this folder (the machine’s local date, Taipei time on this Mac). The timeline starts with one day and fills in as the 2-hour shift catcher refreshes the desk.

## Rebuild

`analyze.py` is hooked at the end of the parent `build.py`, so `./refresh.sh` and a normal desk rebuild also refresh this page. You can also run:

```
python3 ~/x-signal-dashboard/traders-analysis/analyze.py
```
