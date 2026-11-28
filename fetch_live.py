#!/usr/bin/env python3
"""OPTIONAL live refresh using the official X API v2. Requires env var X_BEARER_TOKEN.
Pulls recent original posts (no replies/reposts, last 7 days) for every account in accounts.json,
writes raw/<section>.json, then rebuilds data.json. Without the token it exits and leaves data as-is.
Applies each account's optional topic_filter and exclude_promo filter (see accounts.json) after the pull. Off-topic or promo posts from unfiltered accounts are not dropped."""
import json, os, sys, time, datetime, urllib.request, urllib.parse
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get("X_BEARER_TOKEN")
sys.path.insert(0, HERE)
import build
API = "https://api.x.com/2"
def get(path, params):
    req = urllib.request.Request(f"{API}{path}?{urllib.parse.urlencode(params)}", headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=30) as r: return json.load(r)
def main():
    if not TOKEN:
        print("X_BEARER_TOKEN not set — skipping live fetch. Dashboard keeps the existing data.json."); return 1
    acc_path = os.path.join(HERE, "accounts.json"); accounts = json.load(open(acc_path))
    start = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    per = int(os.environ.get("POSTS_PER_ACCOUNT", "5"))
    for sec, lst in accounts.items():
        if sec.startswith("_"): continue
        try:  # refresh names/avatars (one call per section)
            u = get("/users/by", {"usernames": ",".join(a["handle"] for a in lst), "user.fields": "profile_image_url,verified,name"})
            m = {x["username"].lower(): x for x in u.get("data", [])}
            for a in lst:
                x = m.get(a["handle"].lower())
                if x:
                    a.update(id=x["id"], name=x.get("name", a.get("name")), verified=x.get("verified", False),
                             avatar=x.get("profile_image_url", "").replace("_normal.", "_bigger."))
        except Exception as e:
            print(f"  ! profile lookup {sec}: {e}", file=sys.stderr)
        rows = []
        for a in lst:
            try:
                if not a.get("id"):
                    a["id"] = get(f"/users/by/username/{a['handle']}", {})["data"]["id"]
                nmax = int(a.get("max_posts") or (25 if (a.get("topic_filter") or a.get("exclude_promo")) else per))
                pull = min(100, max(nmax * 2, 25) if a.get("exclude_promo") else nmax)
                d = get(f"/users/{a['id']}/tweets", {"max_results": max(5, min(100, pull)), "exclude": "replies,retweets",
                        "start_time": start, "tweet.fields": "created_at,public_metrics"})
                kept = 0
                for t in d.get("data", []):
                    m = t.get("public_metrics", {})
                    text = t["text"]
                    import build as _b
                    filt = a.get("topic_filter")
                    if filt and not _b.passes_topic_filter(text, filt):
                        continue
                    if _b.is_promo(text, a):
                        continue
                    rows.append([a["handle"], t["id"], t["created_at"].replace(".000Z", "Z"), m.get("like_count", 0),
                                 m.get("retweet_count", 0), m.get("reply_count", 0), m.get("quote_count", 0),
                                 m.get("bookmark_count", 0), m.get("impression_count", 0), text])
                    kept += 1
                    if kept >= nmax: break
            except Exception as e:
                print(f"  ! {a['handle']}: {e}", file=sys.stderr)
            time.sleep(1)
        json.dump(rows, open(os.path.join(HERE, "raw", f"{sec}.json"), "w"), ensure_ascii=False)
        print(f"{sec}: {len(rows)} posts")
    json.dump(accounts, open(acc_path, "w"), indent=2)
    sys.path.insert(0, HERE)
    import build
    build.build(None, "Live pull via X API v2 (fetch_live.py), last 7 days. topic_filter applied where set.")
    return 0
if __name__ == "__main__": sys.exit(main())
