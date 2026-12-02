#!/usr/bin/env python3
"""Classify trader stances, mention tallies, and call-vs-price from existing desk data.
No X pull. Prices from Yahoo Finance (via yfinance if present, else the public chart API).
"""
from __future__ import annotations
import json, os, re, sys, math, csv, io, time, datetime, urllib.request, urllib.parse, warnings
warnings.filterwarnings("ignore")

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


MEDIA_CATEGORIES = {"media", "news"}


def is_media_account(account):
    """News/media outlets tagged in accounts.json. style=news is a fallback."""
    if not account:
        return False
    cat = (account.get("category") or "").strip().lower()
    if cat in MEDIA_CATEGORIES:
        return True
    return (account.get("style") or "").strip().lower() == "news"


def is_media_handle(handle, media_handles):
    return handle in media_handles



# ---------------------------------------------------------------------------
# Market universe. always=True markets stay visible even with zero mentions.
# group is used to pin Taiwan/Korea and organize the consensus panel.
# ---------------------------------------------------------------------------
MARKETS = [
    # US indices
    {"key":"SPX","label":"S&P 500","group":"us_index","yahoo":"^GSPC","proxy_note":"priced via ^GSPC","always":True,
     "aliases":[r"\$spx\b",r"\$spy\b",r"\bspx\b",r"\bspy\b",r"\bs&p\s*500\b",r"\bs&p\b",r"\bes futures\b",r"\bthe s&p\b"]},
    {"key":"NDX","label":"Nasdaq 100","group":"us_index","yahoo":"^NDX","proxy_note":"priced via ^NDX","always":True,
     "aliases":[r"\$qqq\b",r"\$qqqq\b",r"\$ndx\b",r"\bqqq\b",r"\bndx\b",r"\bnasdaq 100\b",r"\bnasdaq\b",r"\bnaz\b"]},
    {"key":"DJI","label":"Dow Jones","group":"us_index","yahoo":"^DJI","always":True,
     "aliases":[r"\$dia\b",r"\$dji\b",r"\bdow jones\b",r"\bthe dow\b",r"\bdow\b"]},
    {"key":"RUT","label":"Russell 2000","group":"us_index","yahoo":"IWM","proxy_note":"priced via IWM","always":True,
     "aliases":[r"\$iwm\b",r"\$rut\b",r"\biwm\b",r"\brussell 2000\b",r"\brussell\b",r"\bsmall caps?\b"]},
    {"key":"VIX","label":"VIX / vol","group":"us_index","yahoo":"^VIX","always":True,
     "aliases":[r"\$vix\b",r"\$uvxy\b",r"\bvix\b",r"\buvxy\b",r"\bvolatility\b",r"\bfear gauge\b"]},
    # sectors
    {"key":"SEMIS","label":"Semiconductors","group":"sector","yahoo":"SMH","proxy_note":"priced via SMH","always":True,
     "aliases":[r"\$smh\b",r"\$soxx\b",r"\$sox\b",r"\bsmh\b",r"\bsoxx\b",r"\bsox\b",r"\bsemis?\b",r"\bsemiconductors?\b",r"\bchips?\b"]},
    {"key":"BIOTECH","label":"Biotech","group":"sector","yahoo":"XBI","always":False,
     "aliases":[r"\$xbi\b",r"\bxbi\b",r"\bbiotech\b"]},
    {"key":"HOUSING","label":"Homebuilders","group":"sector","yahoo":"XHB","always":False,
     "aliases":[r"\$xhb\b",r"\$itb\b",r"\bhome ?builders?\b",r"\bhome construction\b",r"\bhousing boom\b",r"\bhousing\b"]},
    # featured US stocks (others created on the fly from $TICKER)
    {"key":"NVDA","label":"NVIDIA","group":"stock","yahoo":"NVDA","always":True,
     "aliases":[r"\$nvda\b",r"\bnvidia\b"]},
    {"key":"PANW","label":"Palo Alto","group":"stock","yahoo":"PANW","always":False,
     "aliases":[r"\$panw\b"]},
    # crypto
    {"key":"BTC","label":"Bitcoin","group":"crypto","yahoo":"BTC-USD","always":True,
     "aliases":[r"\$btc\b",r"\$xbt\b",r"\bbitcoin\b",r"\bbtc\b"]},
    {"key":"ETH","label":"Ethereum","group":"crypto","yahoo":"ETH-USD","always":True,
     "aliases":[r"\$eth\b",r"\bethereum\b",r"\beth\b"]},
    # commodities
    {"key":"GOLD","label":"Gold","group":"commodity","yahoo":"GC=F","proxy_note":"priced via GC=F","always":True,
     "aliases":[r"\$gld\b",r"\$gcu\b",r"\bgold\b",r"\bgld\b"]},
    {"key":"SILVER","label":"Silver","group":"commodity","yahoo":"SI=F","proxy_note":"priced via SI=F","always":True,
     "aliases":[r"\$slv\b",r"\$si\b",r"\bsilver\b",r"\bslv\b"]},
    {"key":"OIL","label":"Crude oil","group":"commodity","yahoo":"CL=F","proxy_note":"priced via CL=F","always":True,
     "aliases":[r"\$uso\b",r"\$cl\b",r"\bcrude\b",r"\bwti\b",r"\boil\b",r"\bnat gas\b"]},
    # bonds / USD
    {"key":"BONDS","label":"US bonds (TLT)","group":"bonds","yahoo":"TLT","proxy_note":"priced via TLT","always":True,
     "aliases":[r"\$tlt\b",r"\btlt\b",r"\bbonds?\b",r"\btreasur(?:y|ies)\b",r"\byields?\b"]},
    {"key":"USD","label":"US dollar","group":"fx","yahoo":"DX-Y.NYB","proxy_note":"priced via DXY","always":True,
     "aliases":[r"\$uup\b",r"\$dxy\b",r"\bdxy\b",r"\bus dollar\b",r"\bthe dollar\b",r"\busd\b"]},
    # Taiwan — always visible
    {"key":"TAIEX","label":"TAIEX","group":"taiwan","yahoo":"^TWII","proxy_note":"priced via ^TWII","always":True,
     "aliases":[r"\$twii\b",r"\btaiex\b",r"\btwii\b",r"\btwse\b",r"\btaiwan (?:stock |equity )?market\b",r"\btaiwan\b"]},
    {"key":"TSMC","label":"TSMC","group":"taiwan","yahoo":"TSM","proxy_note":"priced via TSM (ADR)","always":True,
     "aliases":[r"\$tsm\b",r"\btsmc\b",r"\b2330(?:\.tw)?\b",r"\btaiwan semiconductor\b"]},
    {"key":"TWD","label":"Taiwan dollar","group":"taiwan","yahoo":"TWD=X","proxy_note":"USD/TWD","always":True,
     "aliases":[r"\$twd\b",r"\btwd\b",r"\bnt dollar\b",r"\bnew taiwan dollar\b"]},
    # Korea — always visible
    {"key":"KOSPI","label":"KOSPI","group":"korea","yahoo":"^KS11","proxy_note":"priced via ^KS11","always":True,
     "aliases":[r"\$ks11\b",r"\bkospi\b",r"\bkosdaq\b",r"\bkorea (?:stock |equity )?market\b",r"\bsouth korea\b",r"\bkorea\b"]},
    {"key":"SAMSUNG","label":"Samsung Electronics","group":"korea","yahoo":"005930.KS","proxy_note":"priced via 005930.KS","always":True,
     "aliases":[r"\$005930\b",r"\bsamsung electronics\b",r"\bsamsung\b",r"\b005930(?:\.ks)?\b"]},
    {"key":"SKHYNIX","label":"SK Hynix","group":"korea","yahoo":"000660.KS","proxy_note":"priced via 000660.KS","always":True,
     "aliases":[r"\$000660\b",r"\bsk[- ]?hynix\b",r"\bhynix\b",r"\b000660(?:\.ks)?\b"]},
    {"key":"KRW","label":"Korean won","group":"korea","yahoo":"KRW=X","proxy_note":"USD/KRW","always":True,
     "aliases":[r"\$krw\b",r"\bkrw\b",r"\bkorean won\b",r"\bthe won\b"]},
]

# cashtags that should map into a canonical market instead of a raw stock card
CASTAG_CANON = {
    "SPX":"SPX","SPY":"SPX","QQQ":"NDX","QQQQ":"NDX","NDX":"NDX","DIA":"DJI","DJI":"DJI",
    "IWM":"RUT","RUT":"RUT","VIX":"VIX","UVXY":"VIX","SMH":"SEMIS","SOXX":"SEMIS","SOX":"SEMIS",
    "XBI":"BIOTECH","XHB":"HOUSING","ITB":"HOUSING","NVDA":"NVDA","PANW":"PANW",
    "BTC":"BTC","XBT":"BTC","BTCC":"BTC","ETH":"ETH","GLD":"GOLD","SLV":"SILVER","TLT":"BONDS","DXY":"USD","UUP":"USD",
    "TSM":"TSMC","TWD":"TWD","KRW":"KRW",
}

BULL_CUES = [
    (r"\bbullish\b", "said bullish", 2),
    (r"\bi have been a buyer\b", "said they have been a buyer", 3),
    (r"\bbuyer of\b", "said buyer of", 3),
    (r"\bbought\b", "said bought", 3),
    (r"\blong some\b", "said long some", 3),
    (r"\bwould add\b", "said would add", 2),
    (r"\bgoing long\b|\badded long\b|\badd long\b", "talked about going/adding long", 3),
    (r"\bbreakouts?\b|\bbreaking out\b", "mentioned a breakout", 2),
    (r"\bnew (?:52-?week |all-time )?highs?\b", "mentioned new highs", 2),
    (r"\bheld exactly where it had to hold\b", "said price held a key level", 2),
    (r"\bbottoming indication\b|\bbottoming\b", "called a bottoming indication", 2),
    (r"\brelative low\b", "suggested a relative low", 1),
    (r"\brisk-?on\b", "said risk-on", 2),
    (r"\bbounce(?: back)?(?: to)?\b", "described a bounce", 1),
    (r"\bmajor support\b|\bsupport (?:holds?|held|zone)\b", "pointed to support", 1),
    (r"\bcovered (?:the )?shorts\b", "covered shorts (no longer short)", 2),
    (r"\bbuy signal\b", "cited a buy signal", 2),
    (r"\bover-?sold\b", "called the market oversold", 1),
    (r"\bhigher (?:six|6) months later\b", "cited a historical upside follow-through", 1),
    (r"\bnice chart\b", "called the chart constructive", 1),
    (r"\bsentiment washes out\b", "said sentiment is washing out (often a bounce setup)", 1),
    (r"\bcounter-trend swings?\b", "mentioned a likely counter-trend swing", 1),
]

BEAR_CUES = [
    (r"\bbearish\b", "said bearish", 2),
    (r"\bbear market\b", "called a bear market", 2),
    (r"\bshorting\b|\bgoing short\b|\bthe short side\b", "talked about shorting", 3),
    (r"\btrends? remain down\b", "said the trend remains down", 3),
    (r"\bburden of proof remains\b", "said the burden of proof remains on price", 2),
    (r"\bfailing at\b|\bfailed at\b", "said price is failing at a level", 2),
    (r"\bno reason why price cannot go (?:back )?to\b", "gave a downside target", 3),
    (r"\bstill has work to do\b", "said the market still has work to do", 2),
    (r"\bnot the type of sentiment you generally see around bottoms\b", "said sentiment is not typical of bottoms", 2),
    (r"\bbreakdowns?\b|\bbreaking down\b", "mentioned a breakdown", 2),
    (r"\bnew (?:52-?week |all-time )?lows?\b", "mentioned new lows", 2),
    (r"\bnext leg down\b", "mentioned a next leg down", 2),
    (r"\bplunge[d]?\b", "mentioned a plunge", 1),
    (r"\bcrashing\b|\bcrash\b", "said crashing", 2),
    (r"\brisk-?off\b", "said risk-off", 2),
    (r"\bknocking on the 50/?80\b|\b50/80 door\b", "flagged a 50/80-day breakdown risk", 2),
    (r"\bdrawdown\b", "mentioned a drawdown", 1),
    (r"\bunder water\b", "described a trade underwater", 1),
]

NEGATION = re.compile(r"\b(?:not|n't|never|no|hardly|barely)\b", re.I)
CASHTAG = re.compile(r"\$([A-Za-z]{1,6})\b")
# phrases that mean "general US market" when no ticker is named
MARKETWIDE = re.compile(r"\b(?:the (?:stock )?market|this market|equity market|risk assets?)\b", re.I)


def _norm(text: str) -> str:
    t = (text or "").replace("&amp;", "&").replace("&lt;", "<").replace("&gt;", ">")
    t = re.sub(r"https?://\S+", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t


def _compile_aliases(m):
    return [(re.compile(a, re.I), a) for a in m["aliases"]]


for _m in MARKETS:
    _m["_res"] = _compile_aliases(_m)
MARKET_BY_KEY = {m["key"]: m for m in MARKETS}


def find_mentions(text: str):
    """Return list of {key, label, start, end, how}."""
    t = text
    found = []
    occupied = []

    def overlap(a, b):
        return not (a[1] <= b[0] or b[1] <= a[0])

    # canonical alias matches (prefer longer / first listed markets so TSMC beats generic Taiwan? 
    # Actually "taiwan" should map to TAIEX; "tsmc" to TSMC. Separate keys. OK.
    for m in MARKETS:
        for rx, _pat in m["_res"]:
            for mt in rx.finditer(t):
                span = (mt.start(), mt.end())
                # skip if this span already used for the same key
                if any(x["key"] == m["key"] and overlap((x["start"], x["end"]), span) for x in found):
                    continue
                found.append({"key": m["key"], "label": m["label"], "start": span[0], "end": span[1],
                              "how": mt.group(0), "group": m["group"], "yahoo": m.get("yahoo")})

    # leftover cashtags
    for mt in CASHTAG.finditer(t):
        tag = mt.group(1).upper()
        span = (mt.start(), mt.end())
        if any(overlap((x["start"], x["end"]), span) for x in found):
            continue
        canon = CASTAG_CANON.get(tag)
        if canon and canon in MARKET_BY_KEY:
            m = MARKET_BY_KEY[canon]
            if not any(x["key"] == canon and overlap((x["start"], x["end"]), span) for x in found):
                found.append({"key": canon, "label": m["label"], "start": span[0], "end": span[1],
                              "how": mt.group(0), "group": m["group"], "yahoo": m.get("yahoo")})
        else:
            found.append({"key": tag, "label": tag, "start": span[0], "end": span[1],
                          "how": mt.group(0), "group": "stock", "yahoo": tag})
    return found


def _negated(text, start):
    """True if a negation word sits just before this cue.
    Do not slice mid-word: 'cannot' sliced to 'not ...' would be a false hit."""
    lo = max(0, start - 28)
    for mt in NEGATION.finditer(text[lo:start]):
        abs_start = lo + mt.start()
        if abs_start > 0 and re.match(r"[A-Za-z0-9_]", text[abs_start - 1]):
            continue
        return True
    return False


def _context(text, start, end, back=40, fwd=40):
    return text[max(0, start - back):min(len(text), end + fwd)]

def find_cues(text: str):
    cues = []
    for rx, reason, w in BULL_CUES:
        for mt in re.finditer(rx, text, re.I):
            if _negated(text, mt.start()):
                continue
            # "% Bullish" / DSI readings are a label, not the author saying they are bullish
            if re.search(r"bullish", mt.group(0), re.I):
                prev = text[max(0, mt.start()-8):mt.start()]
                if re.search(r"%\s*$|percent\s*$|dsi\s*$", prev, re.I):
                    continue
            # "oversold is a condition, not a signal" / "too soon to call a bottom"
            blob = text.lower()
            if re.search(r"oversold|bottoming|relative low", mt.group(0), re.I):
                if re.search(r"too soon to call a bottom|not a signal", blob):
                    continue
            cues.append({"dir": "bull", "reason": reason, "start": mt.start(), "end": mt.end(), "w": w, "match": mt.group(0)})
    for rx, reason, w in BEAR_CUES:
        for mt in re.finditer(rx, text, re.I):
            if _negated(text, mt.start()):
                continue
            # don't treat "covered the shorts" as a short
            if re.search(r"covered", text[max(0, mt.start()-18):mt.start()+1], re.I) and re.search(r"short", mt.group(0), re.I):
                continue
            ctx = _context(text, mt.start(), mt.end())
            # historical shorting (Livermore 1929, etc.)
            if re.search(r"shorting", mt.group(0), re.I):
                after = text[mt.end():mt.end()+48]
                if re.search(r"\b(?:19|20)\d{2}\b", after) or re.search(r"livermore|made \$", text, re.I):
                    continue
            # "'21-'22 Bear Market" / "extension of the GFC" are references, not a new call
            if re.search(r"bear market", mt.group(0), re.I):
                before = text[max(0, mt.start()-48):mt.start()]
                if re.search(r"(?:19|20)\d{2}|['’]\d{2}|extension of|\bgfc\b|tariff tantrum", before, re.I):
                    continue
            # NYSE/Nasdaq "New Lows" breadth counts are statistics, not a price-breakdown call
            if re.search(r"new lows?", mt.group(0), re.I):
                before = text[max(0, mt.start()-24):mt.start()]
                after = text[mt.end():mt.end()+36]
                if re.search(r"\bnyse\b|\bnl\b|breadth", before + " " + after, re.I):
                    continue
                if re.search(r"on the nasdaq|on the nyse", after, re.I):
                    continue
            cues.append({"dir": "bear", "reason": reason, "start": mt.start(), "end": mt.end(), "w": w, "match": mt.group(0)})
    return cues


def classify_post(text: str):
    raw = _norm(text)
    mentions = find_mentions(raw)
    cues = find_cues(raw)

    # implied US market mention
    if MARKETWIDE.search(raw) and not any(m["key"] in ("SPX", "NDX", "DJI", "RUT") for m in mentions):
        mentions.append({"key": "SPX", "label": "S&P 500", "start": 0, "end": 0, "how": "the market (implied)",
                         "group": "us_index", "yahoo": "^GSPC", "implied": True})

    # attach cues to nearest mention (within 90 chars); else to all mentions if only one; else unattached general
    stances = {}  # key -> {bull, bear, reasons, conf_flag}

    def add(key, label, group, yahoo, direction, reason, weight, how):
        rec = stances.setdefault(key, {"key": key, "label": label, "group": group, "yahoo": yahoo,
                                       "bull": 0, "bear": 0, "reasons": [], "how": []})
        rec[direction] += weight
        if reason not in rec["reasons"]:
            rec["reasons"].append(reason)
        if how and how not in rec["how"]:
            rec["how"].append(how)

    unattached = []
    for c in cues:
        mid = (c["start"] + c["end"]) // 2
        nearest, dist = None, 10**9
        for m in mentions:
            if m["end"] == 0 and m["start"] == 0:
                continue
            d = min(abs(mid - m["start"]), abs(mid - m["end"]))
            if d < dist:
                nearest, dist = m, d
        # a "buy/sell signal for stocks" is about equities, even if VIX is named first
        if re.search(r"for stocks|for the (?:s&p|market)|for equities", text[c["end"]:c["end"]+24], re.I):
            nearest = next((m for m in mentions if m["key"] in ("SPX","NDX")), nearest)
            dist = 0
        if nearest is not None and dist <= 90:
            add(nearest["key"], nearest["label"], nearest["group"], nearest.get("yahoo"),
                "bull" if c["dir"] == "bull" else "bear", c["reason"], c["w"], nearest["how"])
        elif len([m for m in mentions if not m.get("implied")]) == 1:
            m = [x for x in mentions if not x.get("implied")][0]
            add(m["key"], m["label"], m["group"], m.get("yahoo"),
                "bull" if c["dir"] == "bull" else "bear", c["reason"], c["w"], m["how"])
        else:
            unattached.append(c)

    # general cues: apply to implied/general market if present, else to every named index, else skip (keep as reasons only)
    if unattached:
        targets = [m for m in mentions if m["key"] in ("SPX", "NDX") or m.get("implied")]
        if not targets and len(mentions) == 1:
            targets = mentions
        for c in unattached:
            if not targets:
                continue
            for m in targets:
                add(m["key"], m["label"], m["group"], m.get("yahoo"),
                    "bull" if c["dir"] == "bull" else "bear", c["reason"] + " (applied to the broader market in this post)",
                    max(1, c["w"] - 1), m["how"])

    out_stances = []
    for key, rec in stances.items():
        net = rec["bull"] - rec["bear"]
        if rec["bull"] and rec["bear"] and abs(net) <= 1:
            stance, conf = "neutral", "low"
        elif net > 0:
            stance, conf = "bull", ("high" if rec["bull"] >= 2 and rec["bear"] == 0 else "low")
        elif net < 0:
            stance, conf = "bear", ("high" if rec["bear"] >= 2 and rec["bull"] == 0 else "low")
        else:
            stance, conf = "neutral", "low"
        out_stances.append({
            "key": key, "label": rec["label"], "group": rec["group"], "yahoo": rec["yahoo"],
            "stance": stance, "confidence": conf, "reasons": rec["reasons"],
            "how": rec["how"], "bull_score": rec["bull"], "bear_score": rec["bear"],
        })

    mention_keys = []
    seen = set()
    for m in mentions:
        if m["key"] in seen:
            continue
        seen.add(m["key"])
        mention_keys.append({"key": m["key"], "label": m["label"], "group": m["group"],
                             "yahoo": m.get("yahoo"), "how": m["how"]})

    return {"mentions": mention_keys, "stances": out_stances, "cues": [
        {"dir": c["dir"], "reason": c["reason"], "match": c["match"]} for c in cues
    ]}


# ------------------------------ prices -------------------------------------

def _yahoo_chart_api(symbol, rng="2mo"):
    url = ("https://query2.finance.yahoo.com/v8/finance/chart/"
           + urllib.parse.quote(symbol, safe="") + f"?range={rng}&interval=1d")
    req = urllib.request.Request(url, headers={
        "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
        "Accept": "application/json",
    })
    with urllib.request.urlopen(req, timeout=15) as r:
        payload = json.load(r)
    res = (payload.get("chart") or {}).get("result") or []
    if not res:
        return []
    ts = res[0].get("timestamp") or []
    closes = (((res[0].get("indicators") or {}).get("quote") or [{}])[0].get("close") or [])
    rows = []
    for t, c in zip(ts, closes):
        if c is None:
            continue
        day = datetime.datetime.utcfromtimestamp(int(t)).strftime("%Y-%m-%d")
        rows.append((day, float(c)))
    return rows


def _yahoo_yfinance(symbols):
    try:
        import yfinance as yf
    except Exception:
        return {}
    out = {}
    try:
        df = yf.download(" ".join(symbols), period="2mo", interval="1d",
                         group_by="ticker", auto_adjust=True, threads=False, progress=False)
    except Exception as e:
        print("yfinance batch failed:", e, file=sys.stderr)
        return out
    if df is None or df.empty:
        return out
    nlev = getattr(df.columns, "nlevels", 1)
    for s in symbols:
        try:
            series = df[s]["Close"] if nlev > 1 else df["Close"]
            series = series.dropna()
            rows = [(idx.strftime("%Y-%m-%d"), float(val)) for idx, val in series.items()]
            if rows:
                out[s] = rows
        except Exception:
            continue
    return out


def load_prices(symbols, cache_path):
    cache = {}
    if os.path.exists(cache_path):
        try:
            cache = json.load(open(cache_path))
        except Exception:
            cache = {}
    today = datetime.date.today().isoformat()
    have = {}
    missing = []
    for s in symbols:
        entry = cache.get(s) or {}
        if entry.get("day") == today and entry.get("rows"):
            have[s] = [(r[0], r[1]) for r in entry["rows"]]
        else:
            missing.append(s)
    if missing:
        fetched = _yahoo_yfinance(missing)
        still = [s for s in missing if s not in fetched]
        for s in still:
            try:
                rows = _yahoo_chart_api(s)
                if rows:
                    fetched[s] = rows
                time.sleep(0.25)
            except Exception as e:
                print(f"price fail {s}: {e}", file=sys.stderr)
        for s, rows in fetched.items():
            have[s] = rows
            cache[s] = {"day": today, "rows": rows, "source": "yahoo"}
        os.makedirs(os.path.dirname(cache_path), exist_ok=True)
        json.dump(cache, open(cache_path, "w"))
    return have


def close_on_or_before(rows, day):
    prev = None
    for d, c in rows:
        if d <= day:
            prev = (d, c)
        else:
            break
    return prev


def last_close(rows):
    return rows[-1] if rows else None


# ------------------------------ assemble -----------------------------------

def _lean_from_counts(bull, bear):
    if bull == 0 and bear == 0:
        return None
    if bull > bear:
        return "bull"
    if bear > bull:
        return "bear"
    return "neutral"


def analyze(root=None):
    root = root or ROOT
    out_dir = os.path.join(root, "traders-analysis")
    os.makedirs(os.path.join(out_dir, "history"), exist_ok=True)

    accounts = json.load(open(os.path.join(root, "accounts.json")))
    all_accounts = accounts.get("traders") or []
    traders = [a for a in all_accounts if not is_media_account(a)]
    media_accounts = [a for a in all_accounts if is_media_account(a)]
    media_handles = {a["handle"] for a in media_accounts}
    desk = json.load(open(os.path.join(root, "data.json")))
    section = next((s for s in desk["sections"] if s["key"] == "traders"), None)
    posts_all = (section or {}).get("posts") or []
    posts_in = [p for p in posts_all if p.get("author") not in media_handles]
    media_posts_in = [p for p in posts_all if p.get("author") in media_handles]

    classified = []
    for p in posts_in:
        c = classify_post(p.get("text") or "")
        rec = {
            "id": p["id"], "url": p.get("url") or f"https://x.com/{p['author']}/status/{p['id']}",
            "author": p["author"], "name": p.get("name") or p["author"],
            "avatar": p.get("avatar") or "", "style": p.get("style") or "", "region": p.get("region") or "", "wizard": bool(p.get("wizard")), "usic": bool(p.get("usic")),
            "created_at": p["created_at"], "text": p.get("text") or "",
            "engagement": p.get("engagement") or 0,
            "mentions": c["mentions"], "stances": c["stances"], "cues": c["cues"],
        }
        classified.append(rec)

    # prices for canonical + dynamic stocks
    symbols = []
    for m in MARKETS:
        if m.get("yahoo"):
            symbols.append(m["yahoo"])
    for rec in classified:
        for m in rec["mentions"] + rec["stances"]:
            y = m.get("yahoo")
            if y and y not in symbols and re.match(r"^[A-Z0-9^.=-]{1,12}$", y):
                symbols.append(y)
    # always include local TSMC share too
    if "2330.TW" not in symbols:
        symbols.append("2330.TW")
    prices = load_prices(symbols, os.path.join(out_dir, "price-cache.json"))

    def px_lookup(yahoo, day=None):
        rows = prices.get(yahoo) or []
        if not rows:
            return None
        if day is None:
            got = last_close(rows)
        else:
            got = close_on_or_before(rows, day[:10])
        if not got:
            return None
        return {"date": got[0], "close": round(got[1], 4)}

    # calls vs price (directional only)
    calls = []
    for rec in classified:
        day = (rec["created_at"] or "")[:10]
        for s in rec["stances"]:
            if s["stance"] not in ("bull", "bear"):
                continue
            yahoo = s.get("yahoo")
            then = px_lookup(yahoo, day) if yahoo else None
            now = px_lookup(yahoo, None) if yahoo else None
            move = None
            aligned = None
            if then and now and then["close"]:
                move = round((now["close"] - then["close"]) / then["close"] * 100, 2)
                if s["stance"] == "bull":
                    aligned = True if move > 0.15 else (False if move < -0.15 else None)
                else:
                    aligned = True if move < -0.15 else (False if move > 0.15 else None)
            mdef = MARKET_BY_KEY.get(s["key"], {})
            calls.append({
                "post_id": rec["id"], "url": rec["url"], "author": rec["author"], "name": rec["name"],
                "avatar": rec["avatar"], "created_at": rec["created_at"],
                "key": s["key"], "label": s["label"], "group": s["group"],
                "stance": s["stance"], "confidence": s["confidence"],
                "reasons": s["reasons"], "yahoo": yahoo,
                "proxy_note": mdef.get("proxy_note") or (f"priced via {yahoo}" if yahoo else None),
                "price_then": then, "price_now": now, "pct": move, "aligned": aligned,
                "excerpt": rec["text"][:240],
            })

    # per-trader aggregation
    by_trader = {a["handle"]: {
        "handle": a["handle"], "name": a.get("name") or a["handle"],
        "avatar": a.get("avatar") or "", "style": a.get("style") or "", "region": a.get("region") or "",
        "wizard": bool(a.get("wizard")), "usic": bool(a.get("usic")),
        "why": a.get("why") or "", "url": f"https://x.com/{a['handle']}",
        "posts": 0, "mentions": {}, "markets": {}, "post_ids": [],
    } for a in traders}

    for rec in classified:
        t = by_trader.setdefault(rec["author"], {
            "handle": rec["author"], "name": rec["name"], "avatar": rec["avatar"],
            "style": rec.get("style") or "", "region": rec.get("region") or "", "wizard": bool(rec.get("wizard")), "usic": bool(rec.get("usic")), "why": "", "url": f"https://x.com/{rec['author']}",
            "posts": 0, "mentions": {}, "markets": {}, "post_ids": [],
        })
        t["posts"] += 1
        t["post_ids"].append(rec["id"])
        for m in rec["mentions"]:
            t["mentions"][m["key"]] = t["mentions"].get(m["key"], 0) + 1
        for s in rec["stances"]:
            slot = t["markets"].setdefault(s["key"], {
                "key": s["key"], "label": s["label"], "group": s["group"],
                "bull": 0, "bear": 0, "neutral": 0, "latest": None, "reasons": [],
            })
            slot[s["stance"] if s["stance"] in ("bull", "bear", "neutral") else "neutral"] += 1
            if s["reasons"]:
                for rsn in s["reasons"]:
                    if rsn not in slot["reasons"]:
                        slot["reasons"].append(rsn)
            created = rec["created_at"]
            if slot["latest"] is None or created > slot["latest"]["created_at"]:
                slot["latest"] = {"stance": s["stance"], "confidence": s["confidence"],
                                  "created_at": created, "id": rec["id"], "url": rec["url"]}
        t["name"] = rec["name"] or t["name"]
        t["avatar"] = rec["avatar"] or t["avatar"]

    # finalize leans
    trader_out = []
    for a in traders:
        t = by_trader[a["handle"]]
        markets = []
        for k, slot in t["markets"].items():
            lean = _lean_from_counts(slot["bull"], slot["bear"]) or "neutral"
            markets.append({**slot, "lean": lean})
        markets.sort(key=lambda x: -(x["bull"] + x["bear"]))
        trader_out.append({
            "handle": t["handle"], "name": t["name"], "avatar": t["avatar"], "style": t["style"], "region": t.get("region") or "", "wizard": bool(t.get("wizard")), "usic": bool(t.get("usic")),
            "why": t["why"], "url": t["url"], "posts": t["posts"],
            "mentions": t["mentions"], "markets": markets,
        })

    # consensus per market
    mention_counts = {}  # key -> {traders:set, n, label, group}
    for rec in classified:
        for m in rec["mentions"]:
            slot = mention_counts.setdefault(m["key"], {"key": m["key"], "label": m["label"], "group": m["group"],
                                                        "n": 0, "traders": set(), "yahoo": m.get("yahoo")})
            slot["n"] += 1
            slot["traders"].add(rec["author"])

    consensus = []
    # union of always-on markets + anything mentioned
    keys = [m["key"] for m in MARKETS] + [k for k in mention_counts if k not in MARKET_BY_KEY]
    seenk = set()
    for key in keys:
        if key in seenk:
            continue
        seenk.add(key)
        meta = MARKET_BY_KEY.get(key, {"key": key, "label": key, "group": "stock", "yahoo": key, "always": False})
        bulls, bears, neus = [], [], []
        reasons = []
        for t in trader_out:
            slot = next((m for m in t["markets"] if m["key"] == key), None)
            if not slot:
                continue
            entry = {"handle": t["handle"], "name": t["name"], "avatar": t["avatar"], "lean": slot["lean"]}
            if slot["lean"] == "bull":
                bulls.append(entry)
            elif slot["lean"] == "bear":
                bears.append(entry)
            else:
                neus.append(entry)
            reasons.extend(slot.get("reasons") or [])
        mc = mention_counts.get(key, {"n": 0, "traders": set(), "label": meta["label"], "group": meta.get("group")})
        n_dir = len(bulls) + len(bears)
        n_all = n_dir + len(neus)
        score = round((len(bulls) - len(bears)) / (n_all or 1), 3)
        flag = None
        if n_dir >= 3 and abs(score) >= 0.5:
            flag = "crowded"
        if (len(bulls) >= 2 and len(bears) >= 2) or (n_dir >= 3 and abs(score) <= 0.25):
            flag = "split" if flag is None else flag
        px = px_lookup(meta.get("yahoo"))
        consensus.append({
            "key": key, "label": meta.get("label", key), "group": meta.get("group", "stock"),
            "always": bool(meta.get("always")), "yahoo": meta.get("yahoo"),
            "proxy_note": meta.get("proxy_note"),
            "mentions": mc["n"], "traders_mentioning": len(mc["traders"]),
            "bull": len(bulls), "bear": len(bears), "neutral": len(neus),
            "bulls": bulls, "bears": bears, "neutrals": neus,
            "score": score, "flag": flag, "price": px,
        })

    # heatmap: traders with posts x top mentioned keys + always TW/KR
    top_keys = sorted(mention_counts.values(), key=lambda x: -x["n"])
    heat_keys = []
    for k in ("TAIEX", "KOSPI", "TSMC", "SAMSUNG", "SKHYNIX"):
        if k not in [x["key"] if isinstance(x, dict) and "n" in x else x for x in heat_keys]:
            heat_keys.append(k)
    for slot in top_keys:
        if slot["key"] not in heat_keys:
            heat_keys.append(slot["key"])
        if len(heat_keys) >= 18:
            break
    # labels
    heat_cols = []
    for k in heat_keys:
        meta = MARKET_BY_KEY.get(k, {"label": k, "group": "stock"})
        heat_cols.append({"key": k, "label": meta.get("label", k), "group": meta.get("group", "stock")})

    heatmap = []
    for t in trader_out:
        row = {"handle": t["handle"], "name": t["name"], "avatar": t["avatar"], "style": t["style"], "region": t.get("region") or "", "wizard": bool(t.get("wizard")), "usic": bool(t.get("usic")), "cells": []}
        for col in heat_cols:
            n = (t["mentions"] or {}).get(col["key"], 0)
            slot = next((m for m in t["markets"] if m["key"] == col["key"]), None)
            row["cells"].append({"key": col["key"], "n": n, "lean": (slot or {}).get("lean")})
        heatmap.append(row)

    # history snapshot
    today = datetime.date.today().isoformat()
    snap = {
        "date": today,
        "generated_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "markets": {c["key"]: {"bull": c["bull"], "bear": c["bear"], "neutral": c["neutral"],
                               "score": c["score"], "mentions": c["mentions"],
                               "traders": {e["handle"]: "bull" for e in c["bulls"]} |
                                          {e["handle"]: "bear" for e in c["bears"]} |
                                          {e["handle"]: "neutral" for e in c["neutrals"]}}
                    for c in consensus},
        "traders": {t["handle"]: {"posts": t["posts"],
                                  "markets": {m["key"]: m["lean"] for m in t["markets"]}}
                    for t in trader_out},
    }
    snap_path = os.path.join(out_dir, "history", f"stance-{today}.json")
    json.dump(snap, open(snap_path, "w"), indent=1)

    # series from all snapshots
    series = []
    hist_dir = os.path.join(out_dir, "history")
    for fn in sorted(os.listdir(hist_dir)):
        if not (fn.startswith("stance-") and fn.endswith(".json")):
            continue
        try:
            s = json.load(open(os.path.join(hist_dir, fn)))
            series.append({"date": s.get("date"), "markets": s.get("markets") or {}})
        except Exception:
            continue
    json.dump({"days": series}, open(os.path.join(hist_dir, "series.json"), "w"), indent=1)

    # mention ranking
    mentions_rank = sorted(
        [{"key": v["key"], "label": v["label"], "group": v["group"], "n": v["n"],
          "traders": len(v["traders"])} for v in mention_counts.values()],
        key=lambda x: (-x["n"], x["key"])
    )

    price_status = {
        "source": "Yahoo Finance daily closes (yfinance, fallback query2 chart API). Keyless, unofficial.",
        "disclaimer": "Early and informal — not a track record. Failed lookups show n/a. Weekend/holiday dates use the prior session close.",
        "as_of": {},
        "failures": [s for s in symbols if s not in prices or not prices[s]],
        "ok": [s for s in symbols if s in prices and prices[s]],
    }
    for s, rows in prices.items():
        if rows:
            price_status["as_of"][s] = {"date": rows[-1][0], "close": round(rows[-1][1], 4)}

    generated = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    out = {
        "generated_at": generated,
        "source_note": (
            "Built from the existing Traders desk posts (no new X pull). "
            "Stance is a transparent keyword/rules classifier — not a human reading of every chart. "
            "Low-confidence and mention-only items are labelled. "
            "News and media accounts are listed in a separate section and are not included in trader stance, consensus, mentions, or call scoring. "
            "History starts today and grows with each refresh."
        ),
        "history_days": len(series),
        "history_start": series[0]["date"] if series else today,
        "history_short": len(series) < 5,
        "traders": trader_out,
        "posts": classified,
        "media": {
            "accounts": [
                {
                    "handle": a["handle"],
                    "name": a.get("name") or a["handle"],
                    "avatar": a.get("avatar") or "",
                    "style": a.get("style") or "news",
                    "region": a.get("region") or "",
                    "why": a.get("why") or "",
                    "url": f"https://x.com/{a['handle']}",
                    "posts": sum(1 for p in media_posts_in if p.get("author") == a["handle"]),
                    "category": a.get("category") or "media",
                }
                for a in media_accounts
            ],
            "posts": [
                {
                    "id": p["id"],
                    "url": p.get("url") or f"https://x.com/{p['author']}/status/{p['id']}",
                    "author": p["author"],
                    "name": p.get("name") or p["author"],
                    "avatar": p.get("avatar") or "",
                    "style": p.get("style") or "news",
                    "region": p.get("region") or "",
                    "created_at": p["created_at"],
                    "text": p.get("text") or "",
                    "engagement": p.get("engagement") or 0,
                    "category": "media",
                    "translated": bool(p.get("translated")),
                    "lang": p.get("lang") or "",
                    "original_text": p.get("original_text") or "",
                }
                for p in sorted(media_posts_in, key=lambda x: x.get("created_at") or "", reverse=True)
            ],
        },
        "consensus": consensus,
        "mentions": mentions_rank,
        "heatmap": {"columns": heat_cols, "rows": heatmap},
        "calls": calls,
        "timeline": series,
        "price": price_status,
        "groups": [
            {"id": "taiwan", "label": "Taiwan"},
            {"id": "korea", "label": "Korea"},
            {"id": "us_index", "label": "US indices"},
            {"id": "sector", "label": "Sectors"},
            {"id": "stock", "label": "Single stocks"},
            {"id": "crypto", "label": "Crypto"},
            {"id": "commodity", "label": "Commodities"},
            {"id": "bonds", "label": "Bonds"},
            {"id": "fx", "label": "USD / FX"},
        ],
        "desk_updated": desk.get("generated_at"),
    }
    dest = os.path.join(out_dir, "data.json")
    json.dump(out, open(dest, "w"), ensure_ascii=False, indent=1)
    print(f"traders-analysis: {len(traders)} trader accounts / {len(classified)} posts, "
          f"{len(media_accounts)} media accounts / {len(media_posts_in)} posts, "
          f"{len(calls)} directional calls, "
          f"{len(price_status['ok'])} prices ok, {len(price_status['failures'])} failed, "
          f"history {len(series)}d -> {dest}")
    return out


if __name__ == "__main__":
    root = sys.argv[1] if len(sys.argv) > 1 else ROOT
    o = analyze(root)
    # quick report
    print("\nMENTIONS")
    for m in o["mentions"][:15]:
        print(f"  {m['n']:3d}  {m['label']} ({m['key']})  {m['traders']} traders")
    print("\nCONSENSUS (directional)")
    for c in o["consensus"]:
        if c["bull"] + c["bear"] + c["mentions"] == 0 and not c.get("always"):
            continue
        if c["bull"] + c["bear"] + c["mentions"] == 0:
            print(f"  {c['label']:22s}  no mentions this week  flag={c['flag']}  px={c.get('price')}")
            continue
        print(f"  {c['label']:22s}  {c['score']:+.2f}  bull={c['bull']} bear={c['bear']} neu={c['neutral']}  "
              f"mentions={c['mentions']}  {c['flag'] or ''}")
    print("\nCALLS")
    for c in o["calls"][:20]:
        print(f"  {c['created_at'][:10]} @{c['author']:16s} {c['stance']:4s} {c['label']:18s} "
              f"pct={c['pct']} aligned={c['aligned']}  {', '.join(c['reasons'][:2])}")
