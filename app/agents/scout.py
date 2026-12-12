"""Agent 1 - Trend Scout: finds trending tech topics and ranks them for a Tanzanian/East African audience."""
import time
import urllib.parse
import feedparser
import httpx
from .. import db, llm

UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}
RSS = [
    ("The Verge", "https://www.theverge.com/rss/index.xml"),
    ("TechCrunch", "https://techcrunch.com/feed/"),
    ("Ars Technica", "https://feeds.arstechnica.com/arstechnica/technology-lab"),
    ("TechCabal (Africa)", "https://techcabal.com/feed/"),
    ("Google Trends TZ", "https://trends.google.com/trending/rss?geo=TZ"),
]
SUBREDDITS = ["technology", "artificial", "gadgets", "Android", "apple"]


def _hn():
    out = []
    try:
        r = httpx.get("https://hn.algolia.com/api/v1/search?tags=front_page&hitsPerPage=30", headers=UA, timeout=20)
        for h in r.json().get("hits", []):
            url = h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}"
            out.append({"title": h["title"], "url": url, "source": "Hacker News",
                        "heat": (h.get("points") or 0) + 2 * (h.get("num_comments") or 0)})
    except Exception as e:
        db.log("scout", f"HN failed: {e}", "warn")
    return out


def _reddit():
    out = []
    for sub in SUBREDDITS:
        try:
            f = feedparser.parse(httpx.get(f"https://www.reddit.com/r/{sub}/hot/.rss?limit=15", headers=UA,
                                           timeout=20, follow_redirects=True).text)
            for i, e in enumerate(f.entries[1:15]):
                out.append({"title": e.get("title", ""), "url": e.get("link", ""), "source": f"r/{sub}", "heat": 260 - i * 14})
        except Exception as e:
            db.log("scout", f"reddit {sub} failed: {e}", "warn")
    return out


def _rss():
    out = []
    for name, url in RSS:
        try:
            f = feedparser.parse(httpx.get(url, headers=UA, timeout=20, follow_redirects=True).text)
            for i, e in enumerate(f.entries[:15]):
                out.append({"title": e.get("title", ""), "url": e.get("link", ""), "source": name, "heat": 300 - i * 15})
        except Exception as e:
            db.log("scout", f"rss {name} failed: {e}", "warn")
    return out


RANK_SCHEMA = {
    "type": "object",
    "properties": {"picks": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "index": {"type": "integer"},
            "score": {"type": "integer", "description": "0-100 viral potential for Swahili-speaking tech audience"},
            "angle": {"type": "string", "description": "one-line Swahili-audience angle"},
        },
        "required": ["index", "score", "angle"], "additionalProperties": False}}},
    "required": ["picks"], "additionalProperties": False,
}


def _brand_feeds(brand):
    out = []
    feeds = [f.strip() for f in (brand.get("feeds") or "").splitlines() if f.strip()]
    kw = (brand.get("niche") or "technology").split(":")[0]
    feeds.append("https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": kw + " when:2d", "hl": "en"}))
    for url in feeds:
        try:
            f = feedparser.parse(httpx.get(url, headers=UA, timeout=20, follow_redirects=True).text)
            for i, e in enumerate(f.entries[:15]):
                out.append({"title": e.get("title", ""), "url": e.get("link", ""), "source": f.feed.get("title", "feed")[:30],
                            "heat": 280 - i * 15})
        except Exception as e:
            db.log("scout", f"feed {url[:60]} failed: {e}", "warn")
    return out


DEBATES = ["AI replacing jobs", "AI agents replace software", "AI layoffs", "AI takeover", "SaaS is dead AI",
           "OpenAI vs Google", "AI regulation", "robots humanoid", "AI coding replaces programmers"]


def _debates(brand):
    """Most-discussed debates: Hacker News stories with the most comments + Google News for each focus theme."""
    focus = [f.strip() for f in (brand.get("focus") or "").splitlines() if f.strip()] or DEBATES
    out = []
    week = int(time.time()) - 7 * 86400
    for q in focus[:10]:
        try:
            r = httpx.get("https://hn.algolia.com/api/v1/search", headers=UA, timeout=20, params={
                "query": q, "tags": "story", "numericFilters": f"created_at_i>{week},num_comments>40", "hitsPerPage": 5})
            for h in r.json().get("hits", []):
                out.append({"title": h["title"], "url": h.get("url") or f"https://news.ycombinator.com/item?id={h['objectID']}",
                            "source": f"Debate: {q}"[:30], "heat": 4 * (h.get("num_comments") or 0) + (h.get("points") or 0)})
        except Exception:
            pass
        try:
            f = feedparser.parse(httpx.get("https://news.google.com/rss/search?" + urllib.parse.urlencode({"q": q + " when:3d", "hl": "en"}),
                                           headers=UA, timeout=20, follow_redirects=True).text)
            for i, e in enumerate(f.entries[:4]):
                out.append({"title": e.get("title", ""), "url": e.get("link", ""), "source": f"News: {q}"[:30], "heat": 350 - i * 30})
        except Exception:
            pass
    return out


def run(brand_id: int = 1, limit: int = 8):
    brand = db.brand(brand_id)
    techy = "tech" in (brand.get("niche") or "").lower()
    items = (_hn() + _rss() if techy else []) + _debates(brand) + _brand_feeds(brand)
    seen = {r["url"] for r in db.q("SELECT url FROM topics WHERE brand_id=?", (brand_id,))}
    fresh, titles = [], set()
    for it in sorted(items, key=lambda x: -x["heat"]):
        key = it["title"].lower()[:60]
        if it["url"] and it["url"] not in seen and key not in titles and it["title"]:
            titles.add(key)
            fresh.append(it)
    fresh = fresh[:60]
    if not fresh:
        db.log("scout", "no new candidates")
        return []
    listing = "\n".join(f"{i}. [{x['source']}] {x['title']} (heat {x['heat']})" for i, x in enumerate(fresh))
    res = llm.json_call(
        f"Candidate trending tech stories:\n{listing}\n\nPick the best {limit} for short explainer content.",
        system=(f"You pick topics for a Swahili-language Instagram/TikTok creator. Niche: {brand.get('niche')}. "
                f"Audience: {brand.get('audience')}. Favour practical, surprising, useful stories this audience cares about "
                "(tools they can use, money, jobs, phones, apps, scams to avoid, big launches). "
                "Skip politics, deaths/tragedies, gossip, niche insider drama and anything you cannot explain simply. "
                "Score = how likely it gets shares and follows."),
        schema=RANK_SCHEMA, effort="low")
    added = []
    for p in res["picks"]:
        if 0 <= p["index"] < len(fresh):
            it = fresh[p["index"]]
            db.ex("INSERT OR IGNORE INTO topics(brand_id,title,url,source,score,summary,status,created) VALUES(?,?,?,?,?,?,?,?)",
                  (brand_id, it["title"], it["url"], it["source"], p["score"], p["angle"], "new", time.time()))
            added.append(it["title"])
    db.log("scout", f"found {len(added)} new topics from {len(items)} items", brand_id=brand_id)
    return added
