#!/usr/bin/env python3
"""OPTIONAL live refresh using the official X API v2. Requires env var X_BEARER_TOKEN.
Pulls posts from the last 7 days for every account in accounts.json, writes raw/<section>.json,
then rebuilds data.json. Without the token it exits and leaves data as-is.

Default pull is original posts only (replies and reposts excluded). Accounts may set:
  max_posts: cap on how many posts are kept after filters (default POSTS_PER_ACCOUNT or 5)
  include_replies / priority: also keep substantive replies; paginate through the 7-day window
  topic_filter / exclude_promo: applied after the pull (see accounts.json)

Off-topic or promo posts from unfiltered accounts are not dropped.
"""
import json, os, sys, time, datetime, urllib.request, urllib.parse, re
HERE = os.path.dirname(os.path.abspath(__file__))
TOKEN = os.environ.get("X_BEARER_TOKEN")
sys.path.insert(0, HERE)
import build
API = "https://api.x.com/2"

def get(path, params):
    req = urllib.request.Request(f"{API}{path}?{urllib.parse.urlencode(params)}", headers={"Authorization": f"Bearer {TOKEN}"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def post_text(t):
    nt = t.get("note_tweet") or t.get("note_post") or {}
    if isinstance(nt, dict) and nt.get("text"):
        return nt["text"]
    return t.get("text") or ""

def is_reply(t):
    refs = t.get("referenced_tweets") or t.get("referenced_posts") or []
    if any((r.get("type") == "replied_to") for r in refs):
        return True
    return bool(t.get("in_reply_to_user_id"))

def is_substantive(text, reply):
    """Keep all originals. Drop very short or empty reply acknowledgements."""
    if not reply:
        return True
    body = re.sub(r"^(?:@[A-Za-z0-9_]+\s+)+", "", text or "").strip()
    if len(body) < 28:
        return False
    if re.fullmatch(r"[\W\d_]+", body):
        return False
    if re.fullmatch(r"(thanks|thank you|thx|lol|lmao|yes|no|true|agreed|exactly|ok|okay|nice|well done.?|did just that)[!?.]*", body.lower()):
        return False
    return True


def pull_account(a, start, per):
    """Return up to nmax filtered rows for one account, paginating when needed."""
    nmax = int(a.get("max_posts") or (25 if (a.get("topic_filter") or a.get("exclude_promo")) else per))
    include_replies = bool(a.get("include_replies") or a.get("priority"))
    if a.get("exclude_promo"):
        page_size = min(100, max(nmax * 2, 25))
    elif include_replies:
        page_size = min(100, max(nmax, 25))
    else:
        page_size = min(100, max(nmax, 5))
    exclude = "retweets" if include_replies else "replies,retweets"
    params = {
        "max_results": max(5, page_size),
        "exclude": exclude,
        "start_time": start,
        "tweet.fields": "created_at,public_metrics,text,note_tweet,in_reply_to_user_id,referenced_tweets",
    }
    rows = []
    token = None
    while len(rows) < nmax:
        if token:
            params["pagination_token"] = token
        elif "pagination_token" in params:
            del params["pagination_token"]
        d = get(f"/users/{a['id']}/tweets", params)
        batch = d.get("data") or []
        if not batch:
            break
        for t in batch:
            text = post_text(t)
            filt = a.get("topic_filter")
            if filt and not build.passes_topic_filter(text, filt):
                continue
            if build.is_promo(text, a):
                continue
            if include_replies and not is_substantive(text, is_reply(t)):
                continue
            m = t.get("public_metrics") or {}
            rows.append([
                a["handle"], t["id"], t["created_at"].replace(".000Z", "Z"),
                m.get("like_count", 0), m.get("retweet_count", 0), m.get("reply_count", 0),
                m.get("quote_count", 0), m.get("bookmark_count", 0), m.get("impression_count", 0),
                text,
            ])
            if len(rows) >= nmax:
                break
        token = (d.get("meta") or {}).get("next_token")
        if not token:
            break
        time.sleep(0.4)
    return rows


def main():
    if not TOKEN:
        print("X_BEARER_TOKEN not set — skipping live fetch. Dashboard keeps the existing data.json."); return 1
    acc_path = os.path.join(HERE, "accounts.json"); accounts = json.load(open(acc_path))
    start = (datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
    per = int(os.environ.get("POSTS_PER_ACCOUNT", "5"))
    for sec, lst in accounts.items():
        if sec.startswith("_"):
            continue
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
                got = pull_account(a, start, per)
                rows.extend(got)
            except Exception as e:
                print(f"  ! {a['handle']}: {e}", file=sys.stderr)
            time.sleep(1)
        json.dump(rows, open(os.path.join(HERE, "raw", f"{sec}.json"), "w"), ensure_ascii=False)
        print(f"{sec}: {len(rows)} posts")
    json.dump(accounts, open(acc_path, "w"), indent=2)
    sys.path.insert(0, HERE)
    import build as _build
    _build.build(None, "Live pull via X API v2 (fetch_live.py), last 7 days. topic_filter applied where set.")
    return 0
if __name__ == "__main__":
    sys.exit(main())
