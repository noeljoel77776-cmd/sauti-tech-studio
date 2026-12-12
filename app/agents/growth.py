"""Growth: ManyChat-style comment keyword -> DM + public reply (official API accounts), stats, best hours."""
import json
import re
import time
from collections import defaultdict
from datetime import datetime
from .. import db
from . import instagram as ig
from . import money

MAX_DMS_PER_HOUR = 150
PUBLIC_REPLIES = ["Nimekutumia DM 📩 angalia inbox!", "Check DM yako 🔥", "Tayari! Iko kwenye DM 📩", "Imetumwa! Angalia inbox 👀"]


def _rules_for(bid, media_id):
    rules = db.q("SELECT * FROM rules WHERE active=1 AND brand_id=?", (bid,))
    c = db.q("SELECT * FROM content WHERE ig_carousel_id=? OR ig_reel_id=?", (media_id, media_id), one=True)
    if c and c["keyword"]:
        rules.insert(0, {"id": None, "keyword": c["keyword"], "dm_text": None, "public_reply": None, "link_code": None,
                         "_content": c})
    return rules


def _dm_text(bid, rule):
    c = rule.get("_content")
    if c:
        plan = json.loads(c["plan"])
        dm = plan.get("dm_text_sw") or "Mambo! Hii hapa link uliyoomba: {link}"
        code = money.make_link(plan.get("resource_url") or "", plan.get("title_sw", "resource"), brand_id=bid)
        text = dm.replace("{link}", money.tracked(code))
        offer = money.match_offer(f"{plan.get('title_sw','')} {plan.get('offer_idea','')} {c.get('caption','')}", bid)
        if offer:
            text += f"\n\nPia angalia hii 👉 {money.tracked(offer['code'])}"
        return text + "\n\nUsisahau ku-follow kwa updates zaidi 🙌"
    text = rule["dm_text"] or "Mambo! Hii hapa link: {link}"
    if rule.get("link_code"):
        text = text.replace("{link}", money.tracked(rule["link_code"]))
    return text


def poll_brand(bid):
    a = db.account(bid, "instagram")
    if not ig.configured(a):
        return 0
    sent_recent = db.q("SELECT COUNT(*) n FROM dms WHERE brand_id=? AND status='sent' AND created>?",
                       (bid, time.time() - 3600), one=True)["n"]
    sent = 0
    for m in ig.recent_media(a, 12):
        try:
            cmts = ig.comments(a, m["id"])
        except ig.IGError as e:
            db.log("growth", f"comments error: {e}", "warn", bid)
            continue
        for c in cmts:
            if db.q("SELECT 1 FROM dms WHERE comment_id=?", (c["id"],), one=True):
                continue
            words = set(re.findall(r"[A-Z0-9]+", (c.get("text") or "").upper()))
            rule = next((r for r in _rules_for(bid, m["id"]) if r["keyword"] and r["keyword"].upper() in words), None)
            if not rule:
                db.ex("INSERT OR IGNORE INTO dms(brand_id,comment_id,username,text,keyword,status,created) VALUES(?,?,?,?,?,?,?)",
                      (bid, c["id"], c.get("username"), c.get("text"), None, "no-match", time.time()))
                continue
            if sent_recent + sent >= MAX_DMS_PER_HOUR:
                return sent
            status = "sent"
            try:
                ig.private_reply(a, c["id"], _dm_text(bid, rule))
                ig.public_reply(a, c["id"], rule.get("public_reply") or PUBLIC_REPLIES[sent % len(PUBLIC_REPLIES)])
                sent += 1
                if rule.get("id"):
                    db.ex("UPDATE rules SET hits=hits+1 WHERE id=?", (rule["id"],))
            except ig.IGError as e:
                status = f"error: {e}"[:200]
                db.log("growth", f"DM to @{c.get('username')} failed: {e}", "warn", bid)
            db.ex("INSERT OR IGNORE INTO dms(brand_id,comment_id,username,text,keyword,status,created) VALUES(?,?,?,?,?,?,?)",
                  (bid, c["id"], c.get("username"), c.get("text"), rule["keyword"], status, time.time()))
    if sent:
        db.log("growth", f"sent {sent} keyword DMs", brand_id=bid)
    return sent


def poll_comments():
    if db.kv_get("paused", False):
        return 0
    return sum(poll_brand(b["id"]) for b in db.q("SELECT id FROM brands WHERE active=1"))


def snapshot_stats():
    for b in db.q("SELECT id FROM brands WHERE active=1"):
        bid = b["id"]
        a = db.account(bid, "instagram")
        if not ig.configured(a):
            continue
        try:
            n = ig.me(a).get("followers_count")
            hist = db.kv_get(f"followers_hist:{bid}", [])
            hist.append([time.time(), n])
            db.kv_set(f"followers_hist:{bid}", hist[-500:])
        except ig.IGError as e:
            db.log("growth", f"account stats failed: {e}", "warn", bid)
        for c in db.q("SELECT * FROM content WHERE brand_id=? AND posted>?", (bid, time.time() - 14 * 86400)):
            for mid in filter(None, [c["ig_carousel_id"], c["ig_reel_id"]]):
                if not mid.isdigit():
                    continue
                s = ig.insights(a, mid)
                db.ex("INSERT INTO stats(brand_id,platform,media_id,content_id,likes,comments,reach,saves,shares,follows,taken)"
                      " VALUES(?, 'instagram',?,?,?,?,?,?,?,?,?)",
                      (bid, mid, c["id"], s.get("likes"), s.get("comments"), s.get("reach"), s.get("saved"),
                       s.get("shares"), s.get("follows"), time.time()))


def best_hours(bid):
    b = db.brand(bid)
    default = [int(h) for h in (b.get("post_hours") or "9,13,19").split(",") if h.strip().isdigit()] or [9, 13, 19]
    rows = db.q("""SELECT c.posted, MAX(s.likes)+2*MAX(s.comments)+3*MAX(s.shares)+3*MAX(s.saves)+5*MAX(s.follows) e
                   FROM stats s JOIN content c ON c.id=s.content_id WHERE s.brand_id=? GROUP BY s.media_id""", (bid,))
    if len(rows) < 6:
        return default
    agg = defaultdict(list)
    for r in rows:
        agg[datetime.fromtimestamp(r["posted"]).hour].append(r["e"] or 0)
    return sorted(sorted(agg, key=lambda h: -sum(agg[h]) / len(agg[h]))[:len(default)])
