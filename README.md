# X Signal Dashboard

Live site (no install): [lawrencekenshin.github.io/x-signal-dashboard](https://lawrencekenshin.github.io/x-signal-dashboard/)

Trader Lens: […/traders-analysis/](https://lawrencekenshin.github.io/x-signal-dashboard/traders-analysis/)

Those pages read the committed `data.json` files. After a refresh on this Mac, run `./publish.sh` to push the new data and keep the public site current.

## Local copy

A local dashboard with six sections: **US Stocks & Macro**, **Geopolitics & Conflicts**, **Crypto**, **AI & Tech**, **Elon Musk**, and **Traders**. Each one shows recent posts from a curated list of high-trust X accounts, ranked by engagement, with a link to every post on x.com and a **rough** sentiment gauge.

## Start
```bash
cd ~/x-signal-dashboard
python3 server.py          # serves http://localhost:8788  (PORT=9000 python3 server.py to change)
# or in background:
nohup python3 server.py > server.log 2>&1 &
```
Open http://localhost:8788. It uses the Python standard library only, so there's nothing to install. (Port 8787 was already in use on this Mac, so the default is 8788.)

Stop it with `pkill -f "x-signal-dashboard/server.py"` or `kill $(lsof -t -iTCP:8788 -sTCP:LISTEN)`.

## Files
- `accounts.json`: the curated sources per section, with a one-line reason for each. Edit this to add or remove accounts.
- `raw/<section>.json`: post rows `[handle, id, created_at, likes, reposts, replies, quotes, bookmarks, impressions, text]`.
- `build.py`: turns raw/ into `data.json` and scores sentiment.
- `data.json`: what the page reads.
- `fetch_live.py`: optional live refresh through the official X API.
- `refresh.sh`: runs the live fetch if a token is set, otherwise just rebuilds data.json.

## Refresh
```bash
./refresh.sh
```
- **Without a token**, this rebuilds `data.json` from `raw/*.json`. You'd do this after editing raw files or accounts.json. It doesn't fetch anything new.
- **For a real live refresh**, you need an X API v2 bearer token (developer.x.com):
  ```bash
  export X_BEARER_TOKEN=...   # your own token
  ./refresh.sh                # pulls the last 7 days of original posts for every account in accounts.json
  ```
  `POSTS_PER_ACCOUNT=5` (default) controls volume. The live pull isn't filtered for off-topic posts. Optional cron job, every 3h: `0 */3 * * * cd ~/x-signal-dashboard && X_BEARER_TOKEN=... ./refresh.sh`

## Initial data
Pulled 2026-11-28 07:15 Taipei time (2026-11-27 23:15 UTC) through Grok Bot's X connection. It covers recent original posts (no replies or reposts) from Nov 21–27, 2026. Off-topic posts like holiday greetings, sports and bare links were filtered out by hand. No posts or numbers were made up. Every metric comes from X at the time of the pull.

## Sentiment: a rough read, not a signal
Each post gets a VADER compound score from -1 to +1, based on its text only. Non-English posts aren't scored. The section score is a log-engagement-weighted mean of those scores. VADER is a general-purpose lexicon: it misses sarcasm, finance jargon ("hike", "hot data") and conflict context. Use it as a mood indicator and nothing more. It isn't investment advice.


## AI & Tech and the Elon tab
The AI & Tech section tracks 24 lab, research, and industry accounts. `@elonmusk` has his own fifth tab so his volume doesn't crowd that feed. Only posts matching his `topic_filter` in `accounts.json` (AI/tech, markets/economy, geopolitics) are kept; `build.py` and `fetch_live.py` apply it on every run. Short quote-tweets only pass if the stored text still matches a topic keyword. His tab (and the Elon column on the All view) has an in-page topic filter: All / AI / Markets / Geo.

## Traders
The sixth section tracks individual traders and analysts (championship winners, Market Wizards interviewees, published technicians, research shops, and Taiwan/Korea market voices). Each account in `accounts.json` has a `style` tag (`momentum`, `technical`, `macro`, `breadth`, `sentiment`, `fx`, `vol`, `crypto`, or `news`) and optional `region` / `wizard` / `usic` flags used by the in-page filters. News and media outlets in that list are tagged `category: media` and render in a News & Media block below the trader signals; they are excluded from the Traders tab mood score and from Trader Lens stance, consensus, mentions, and call scoring. High-signal accounts can set `priority` and `include_replies` with a higher `max_posts` so `fetch_live.py` paginates the 7-day window and keeps substantive replies. Promo, ad, and off-topic posts are dropped when the feed is built. Tickers like `$NVDA` are highlighted in the post text.
