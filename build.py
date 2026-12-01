#!/usr/bin/env python3
"""Build data.json from raw/<section>.json files (rows: [handle,id,created_at,likes,reposts,replies,quotes,bookmarks,impressions,text]).
Scores a ROUGH sentiment with VADER (falls back to a tiny keyword lexicon if VADER isn't installed)."""
import json, os, re, sys, datetime, math
HERE = os.path.dirname(os.path.abspath(__file__))
SECTIONS = {"macro": "US Stocks & Macro", "geopolitics": "Geopolitics & Conflicts", "crypto": "Crypto", "aitech": "AI & Tech", "elon": "Elon Musk", "traders": "Traders"}

MEDIA_CATEGORIES = {"media", "news"}


def is_media_account(account):
    if not account:
        return False
    cat = (account.get("category") or "").strip().lower()
    if cat in MEDIA_CATEGORIES:
        return True
    return (account.get("style") or "").strip().lower() == "news"


try:
    from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
    _sia = SentimentIntensityAnalyzer(); METHOD = "VADER (vaderSentiment)"
    def score(t): return _sia.polarity_scores(t)["compound"]
except Exception:
    POS = set("rally rallies gain gains strong strengthened beat jumped rise rose higher bull bullish support floor record optimism growth hardened safest aligned".split())
    NEG = set("fall falls fell decline selloff bear bearish risk crisis war strike strikes shortage delay corrupt breach crash weak worse slow tightening hot fear inaccurate".split())
    METHOD = "keyword lexicon (VADER not installed)"
    def score(t):
        w = re.findall(r"[a-z]+", t.lower()); p = sum(x in POS for x in w); n = sum(x in NEG for x in w)
        return 0.0 if p + n == 0 else round((p - n) / (p + n), 3)

def is_english(t):
    letters = [c for c in t if c.isalpha()]
    return bool(letters) and sum(c.isascii() for c in letters) / len(letters) > 0.8

def label(v):
    return "Positive tone" if v >= 0.15 else "Negative tone" if v <= -0.15 else "Mixed / neutral"


def load_translations():
    path = os.path.join(HERE, "raw", "translations.json")
    if os.path.exists(path):
        try:
            return json.load(open(path, encoding="utf-8"))
        except Exception:
            return {}
    return {}

TRANSLATIONS = load_translations()


def _norm(t):
    return (t or "").lower()

def classify_topics(text, filt):
    """Return topic tags that match the account's topic_filter (word-boundary when the keyword is >3 chars)."""
    if not filt: return []
    blob = _norm(text)
    tags = []
    for topic, kws in (filt.get("topics") or {}).items():
        for kw in kws:
            k = kw.lower()
            if (re.search(r"(?<!\w)" + re.escape(k) + r"(?!\w)", blob) if len(k) > 3 else k in blob):
                tags.append(topic); break
    return tags

def passes_topic_filter(text, filt):
    if not filt: return True
    blob = _norm(text)
    for ex in filt.get("exclude_any") or []:
        e = ex.lower()
        if re.search(r"(?<!\w)" + re.escape(e) + r"(?!\w)", blob):
            return False
    return bool(classify_topics(text, filt))


def is_promo(text, account):
    """Drop promo only for accounts with exclude_promo set. Phrase match, word-bounded."""
    if not account or not account.get("exclude_promo"):
        return False
    filt = account.get("promo_filter") or {}
    blob = _norm(text)
    for ex in filt.get("exclude_any") or []:
        e = (ex or "").lower().strip()
        if not e:
            continue
        if re.search(r"(?<!\w)" + re.escape(e) + r"(?!\w)", blob):
            return True
    return False

def _run_trader_analysis():
    import importlib.util
    path = os.path.join(HERE, "traders-analysis", "analyze.py")
    if not os.path.exists(path):
        return
    try:
        spec = importlib.util.spec_from_file_location("traders_analyze", path)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod.analyze(HERE)
    except Exception as e:
        print("traders-analysis failed:", e, file=sys.stderr)

def build(pulled_at=None, source_note=None):
    accounts = json.load(open(os.path.join(HERE, "accounts.json")))
    out = {"generated_at": pulled_at or datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
           "sentiment_method": METHOD + " — ROUGH, text-only, not investment advice",
           "source_note": source_note or "", "sections": []}
    for key, title in SECTIONS.items():
        path = os.path.join(HERE, "raw", key + ".json")
        rows = json.load(open(path)) if os.path.exists(path) else []
        prof = {a["handle"]: a for a in accounts.get(key, [])}
        posts = []
        for row in rows:
            h, pid, ts, lk, rt, rp, qt, bm, imp, text = row[:10]
            extra = row[10] if len(row) > 10 and isinstance(row[10], dict) else {}
            pa = prof.get(h, {})
            tr = TRANSLATIONS.get(str(pid)) or {}
            original = extra.get("original_text") or tr.get("original")
            lang = extra.get("lang") or tr.get("lang")
            translated = bool(extra.get("translated"))
            if tr.get("en") and original and not is_english(original if original else ""):
                text = tr["en"]
                translated = True
                lang = lang or tr.get("lang")
            elif tr.get("en") and not is_english(text):
                original = original or text
                text = tr["en"]
                translated = True
                lang = lang or tr.get("lang")
            filt = pa.get("topic_filter")
            if filt and not passes_topic_filter(text, filt):
                continue
            if is_promo(text, pa):
                continue
            topics = classify_topics(text, filt) if filt else (extra.get("topics") if extra else None)
            if not topics and len(row) > 10 and not isinstance(row[10], dict):
                topics = row[10]
            eng = lk + 2 * rt + rp + qt + bm
            s = round(score(text), 3) if is_english(text) else None
            rec = {"author": h, "name": pa.get("name", h), "avatar": pa.get("avatar", ""), "verified": pa.get("verified", False), "id": pid, "url": f"https://x.com/{h}/status/{pid}", "created_at": ts,
                   "likes": lk, "reposts": rt, "replies": rp, "quotes": qt, "bookmarks": bm, "impressions": imp,
                   "engagement": eng, "text": text, "sentiment": s}
            if topics: rec["topics"] = topics
            if pa.get("style"): rec["style"] = pa["style"]
            if pa.get("region"): rec["region"] = pa["region"]
            if pa.get("wizard"): rec["wizard"] = True
            if pa.get("usic"): rec["usic"] = True
            if is_media_account(pa) or pa.get("category"):
                rec["category"] = pa.get("category") or "media"
            if translated:
                rec["translated"] = True
                if lang: rec["lang"] = lang
                if original: rec["original_text"] = original
            posts.append(rec)
        posts.sort(key=lambda p: p["engagement"], reverse=True)
        score_pool = posts
        if key == "traders":
            score_pool = [p for p in posts if (p.get("category") or "").lower() not in MEDIA_CATEGORIES and (p.get("style") or "").lower() != "news"]
        scored = [p for p in score_pool if p["sentiment"] is not None]
        # log-engagement-weighted average (so one viral post can't dominate)
        wts = [math.log1p(p["engagement"]) for p in scored]
        avg = round(sum(p["sentiment"] * w for p, w in zip(scored, wts)) / (sum(wts) or 1), 3) if scored else 0.0
        pos = sum(p["sentiment"] >= 0.05 for p in scored); neg = sum(p["sentiment"] <= -0.05 for p in scored)
        handles_with_posts = sorted({p["author"] for p in score_pool})
        out["sections"].append({"key": key, "title": title, "posts": posts,
            "sentiment": {"score": avg, "label": label(avg), "positive": pos, "negative": neg,
                          "neutral": len(scored) - pos - neg, "unscored_non_english": len(score_pool) - len(scored)},
            "sources": [dict(a, url=f"https://x.com/{a['handle']}", posts_in_feed=sum(p["author"] == a["handle"] for p in posts))
                        for a in accounts.get(key, [])],
            "authors_with_posts": handles_with_posts})
    json.dump(out, open(os.path.join(HERE, "data.json"), "w"), ensure_ascii=False, indent=1)
    _run_trader_analysis()
    return out

if __name__ == "__main__":
    args = sys.argv[1:3]
    if not args and os.path.exists(os.path.join(HERE, "data.json")):
        old = json.load(open(os.path.join(HERE, "data.json")))  # keep the real pull time when only rebuilding
        args = [old.get("generated_at"), old.get("source_note")]
    o = build(*args)
    for s in o["sections"]:
        print(s["title"], len(s["posts"]), "posts; sentiment", s["sentiment"])
