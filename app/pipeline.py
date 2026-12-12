"""Orchestrator: Scout -> Research -> Write -> Design -> Voice/Animate -> Schedule -> Publish (per brand)."""
import json
import threading
import time
import traceback
from datetime import datetime, timedelta
from pathlib import Path
from . import db, oauth
from .config import MEDIA, reload
from .agents import scout, research, carousel, animator, money, growth, assets as asset_agent, critic, voice, visuals, greenlight, motion, video_qa
from .agents import instagram as ig, tiktok
from .agents.design import Theme

MIN_CONFIDENCE = 70
_busy = threading.Lock()
_pub_lock = threading.Lock()


def _set(cid, **kw):
    db.ex(f"UPDATE content SET {', '.join(f'{k}=?' for k in kw)} WHERE id=?", (*kw.values(), cid))


def media_url(path: str) -> str:
    return money.public("media/" + Path(path).relative_to(MEDIA).as_posix())


def next_slot(bid, after=None):
    """Next free posting time for a brand (best hours, one post per slot)."""
    hours = growth.best_hours(bid)
    taken = {round(r["scheduled"] / 3600) for r in db.q(
        "SELECT scheduled FROM content WHERE brand_id=? AND scheduled IS NOT NULL AND status IN ('scheduled','posted','publishing')",
        (bid,))}
    now = datetime.now()
    start = max(after or now, now + timedelta(minutes=5))
    for day in range(0, 30):
        d = (now + timedelta(days=day)).date()
        for h in hours:
            t = datetime(d.year, d.month, d.day, h)
            if t >= start and round(t.timestamp() / 3600) not in taken:
                return t.timestamp()
    return (now + timedelta(hours=1)).timestamp()


def _finish_ready(cid, bid):
    b = db.brand(bid)
    if b["approval"] == "auto":
        _set(cid, status="scheduled", scheduled=next_slot(bid))
    else:
        _set(cid, status="review")


def get_assets(cid, plan):
    c = db.q("SELECT c.assets, t.url FROM content c LEFT JOIN topics t ON t.id=c.topic_id WHERE c.id=?", (cid,), one=True)
    if c and c["assets"]:
        a = json.loads(c["assets"])
        if a.get("resource_url") == plan.get("resource_url"):
            return a
    a = asset_agent.collect(c["url"] if c else "", plan.get("resource_url") or "", MEDIA / f"c{cid:04d}" / "assets")
    a["resource_url"] = plan.get("resource_url")
    _set(cid, assets=json.dumps(a))
    return a


def add_visuals(cid, plan, bid):
    """Visual Hunter: photos / icons / logos for each slide + scene (best effort)."""
    _set(cid, error="finding photos, icons + logos")
    try:
        plan = visuals.enrich(plan, db.brand(bid), MEDIA / f"c{cid:04d}" / "visuals", log=lambda m: _set(cid, error=m))
        db.log("visuals", f"content {cid}: {sum(1 for x in plan['slides'] + plan['scenes'] if x.get('media'))} visuals added", brand_id=bid)
    except Exception as e:
        db.log("visuals", f"skipped: {e}", "warn", bid)
    return plan


def make_caption(plan):
    cap = plan["caption_sw"].strip() + "\n\n" + " ".join(h if h.startswith("#") else "#" + h for h in plan["hashtags"][:12])
    if plan.get("credits"):
        cap += "\n\n📷 " + "; ".join(plan["credits"][:6])
    return cap


def render_media(cid, plan, bid, progress=None):
    brand = db.brand(bid)
    tl = db.q("SELECT t.language FROM content c JOIN topics t ON t.id=c.topic_id WHERE c.id=?", (cid,), one=True)
    if tl and tl.get("language"):
        brand = brand | {"language": tl["language"]}
    theme = Theme.from_brand(brand)
    out = MEDIA / f"c{cid:04d}"
    if progress:
        progress("collecting screenshots + images")
    assets = get_assets(cid, plan)
    slides = carousel.render(plan, out / "carousel", theme, assets)
    _set(cid, carousel=json.dumps(slides), status="animating")
    db.log("animator", f"carousel ready ({len(slides)} slides); making voice-over + video", brand_id=bid)
    try:
        video, audio = motion.render(plan, out / "video", theme, progress=progress, assets=assets,
                                     voice_cfg=voice.config_for(brand), lang=brand.get("language") or "sw")
    except Exception as e:
        db.log("animator", f"motion engine failed ({e}); using classic animator", "warn", bid)
        video, audio = animator.render(plan, out / "video", theme, progress=progress, assets=assets,
                                       voice_cfg=voice.config_for(brand))
    _set(cid, video=video, audio=audio, error=None)
    return slides, video


def qa_loop(cid, plan, bid, video, passes=1):
    """Video QA agent: watch -> find mistakes -> fix -> re-render (video only)."""
    brand = db.brand(bid)
    for n in range(passes + 1):
        _set(cid, error="video QA: watching the video")
        try:
            qa = video_qa.review(plan, video, brand)
        except Exception as e:
            db.log("video-qa", f"skipped: {e}", "warn", bid)
            return plan
        qa["pass"] = n + 1
        db.ex("UPDATE content SET qa=? WHERE id=?", (json.dumps(qa, ensure_ascii=False), cid))
        db.log("video-qa", f"content {cid} pass {n + 1}: score {qa['score']}, {len(qa['issues'])} issues", brand_id=bid)
        if n == passes or not any(i["severity"] >= 3 for i in qa["issues"]):
            return plan
        plan, changed = video_qa.apply_fixes(plan, qa, brand, MEDIA / f"c{cid:04d}" / "visuals")
        if not changed:
            return plan
        _set(cid, plan=json.dumps(plan, ensure_ascii=False), caption=make_caption(plan), error=f"video QA: fixing {changed} issues")
        _, video = render_media(cid, plan, bid, progress=lambda m: _set(cid, error=m))
    return plan


def quality_loop(cid, topic, notes, plan, bid, slides, video, max_rounds=1):
    """Creative Director reviews; weak posts get one rewrite with its exact fixes."""
    brand = db.brand(bid)
    best = None  # (score, plan, review)
    for rnd in range(max_rounds + 1):
        _set(cid, error="creative director reviewing")
        try:
            rv = critic.review(plan, slides, video, brand)
        except Exception as e:
            db.log("director", f"review skipped: {e}", "warn", bid)
            return plan
        rv["round"] = rnd + 1
        db.log("director", f"content {cid} round {rnd + 1}: score {rv['score']}", brand_id=bid)
        if best is None or rv["score"] >= best[0]:
            best = (rv["score"], plan, rv)
        if rv["score"] >= critic.PASS_SCORE or rnd == max_rounds or not rv["fix_instructions"].strip():
            if best[1] is not plan:  # an earlier version was better -> restore it
                db.log("director", f"keeping round with score {best[0]}", brand_id=bid)
                plan = best[1]
                _set(cid, plan=json.dumps(plan, ensure_ascii=False), caption=make_caption(plan),
                     keyword=plan["cta_keyword"].upper(), status="designing")
                render_media(cid, plan, bid, progress=lambda m: _set(cid, error=m))
            _set(cid, review=json.dumps(best[2], ensure_ascii=False))
            return plan
        _set(cid, status="writing", error=f"improving (score {rv['score']})")
        plan = research.write_plan(topic, notes, brand, feedback=rv["fix_instructions"])
        _set(cid, status="designing")
        plan = add_visuals(cid, plan, bid)
        _set(cid, plan=json.dumps(plan, ensure_ascii=False), caption=make_caption(plan), keyword=plan["cta_keyword"].upper())
        slides, video = render_media(cid, plan, bid, progress=lambda m: _set(cid, error=m))
    return plan


def check_topic(topic_id) -> dict:
    """Greenlight step 1 (cached on the topic)."""
    t = db.q("SELECT * FROM topics WHERE id=?", (topic_id,), one=True)
    if t.get("gate"):
        return json.loads(t["gate"])
    g = greenlight.topic_gate(t, db.brand(t.get("brand_id") or 1))
    db.ex("UPDATE topics SET gate=? WHERE id=?", (json.dumps(g, ensure_ascii=False), topic_id))
    return g


def script_loop(cid, topic, notes, plan, brand, rounds=2):
    """Greenlight step 2: hook agent + script check before any visuals/rendering."""
    bid = brand["id"]
    try:
        _set(cid, error="hook agent: testing 7 hooks")
        plan = greenlight.best_hook(plan, topic, notes, brand)
    except Exception as e:
        db.log("hook", f"skipped: {e}", "warn", bid)
    best = None
    for rnd in range(rounds + 1):
        _set(cid, error="checking script quality")
        try:
            sr = greenlight.script_gate(plan, brand, topic)
        except Exception as e:
            db.log("greenlight", f"script check skipped: {e}", "warn", bid)
            return plan
        sr["round"] = rnd + 1
        db.log("greenlight", f"content {cid} script round {rnd + 1}: {sr['score']} (human sound {sr['human_sound']})", brand_id=bid)
        if best is None or sr["score"] >= best[0]:
            best = (sr["score"], plan, sr)
        if sr["score"] >= greenlight.SCRIPT_MIN or rnd == rounds or not sr["fixes"].strip():
            break
        _set(cid, status="writing", error=f"script {sr['score']}/100 - rewriting")
        plan = research.write_plan(topic, notes, brand, feedback=sr["fixes"])
        try:
            plan = greenlight.best_hook(plan, topic, notes, brand)
        except Exception:
            pass
    _set(cid, script_review=json.dumps(best[2], ensure_ascii=False))
    return best[1]


def produce(topic_id: int, feedback: str = "", cid: int | None = None) -> int:
    topic = db.q("SELECT * FROM topics WHERE id=?", (topic_id,), one=True)
    bid = topic.get("brand_id") or 1
    brand = db.brand(bid)
    if cid is None and not feedback:
        try:
            g = check_topic(topic_id)
            db.log("greenlight", f"topic {g['score']}/100 ({g['verdict']}): {topic['title'][:60]} - {g['reason'][:120]}", brand_id=bid)
            if topic.get("source") != "You" and (g["verdict"] == "skip" or g["score"] < greenlight.TOPIC_MIN):
                db.ex("UPDATE topics SET status='rejected' WHERE id=?", (topic_id,))
                return 0
            if g.get("best_angle") and not topic.get("summary"):
                topic["summary"] = g["best_angle"]
        except Exception as e:
            db.log("greenlight", f"topic check skipped: {e}", "warn", bid)
    db.ex("UPDATE topics SET status='used' WHERE id=?", (topic_id,))
    if cid is None:
        cid = db.ex("INSERT INTO content(brand_id,topic_id,status,created) VALUES(?,?,?,?)",
                    (bid, topic_id, "researching", time.time()))
    try:
        notes = db.q("SELECT research FROM content WHERE id=?", (cid,), one=True).get("research")
        if not notes:
            db.log("research", f"researching: {topic['title']}", brand_id=bid)
            notes = research.research_topic(topic, brand)
        _set(cid, research=notes, status="writing")
        db.log("writer", "writing Swahili carousel + video script", brand_id=bid)
        plan = research.write_plan(topic, notes, brand, feedback)
        plan = script_loop(cid, topic, notes, plan, brand)
        _set(cid, plan=json.dumps(plan, ensure_ascii=False), caption=make_caption(plan), keyword=plan["cta_keyword"].upper())
        if not plan["safe_to_post"] or plan["confidence"] < MIN_CONFIDENCE:
            _set(cid, status="held", error=f"Fact-check not sure (confidence {plan['confidence']}%). Check the research, then approve.")
            db.log("writer", f"content {cid} held by fact-check", "warn", bid)
            return cid
        _set(cid, status="designing")
        plan = add_visuals(cid, plan, bid)
        _set(cid, plan=json.dumps(plan, ensure_ascii=False), caption=make_caption(plan))
        slides, video = render_media(cid, plan, bid, progress=lambda m: _set(cid, error=m))
        plan = qa_loop(cid, plan, bid, video)
        slides = json.loads(db.q("SELECT carousel FROM content WHERE id=?", (cid,), one=True)["carousel"])
        video = db.q("SELECT video FROM content WHERE id=?", (cid,), one=True)["video"]
        plan = quality_loop(cid, topic, notes, plan, bid, slides, video)
        _set(cid, error=None)
        _finish_ready(cid, bid)
        db.log("animator", f"content {cid} ready: {plan['title_sw']}", brand_id=bid)
    except Exception as e:
        _set(cid, status="failed", error=str(e)[:500])
        db.log("pipeline", f"content {cid} failed: {e}\n{traceback.format_exc()[-600:]}", "error", bid)
    return cid


def rerender(cid):
    """After the owner edits text in the dashboard."""
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    plan = json.loads(c["plan"])
    _set(cid, status="designing", error=None)
    try:
        render_media(cid, plan, c["brand_id"], progress=lambda m: _set(cid, error=m))
        if c["status"] == "scheduled" and c["scheduled"]:
            _set(cid, status="scheduled", error=None)
        elif c["status"] in ("review", "designing", "held", "failed"):
            _set(cid, status="review", error=None)
        else:
            _finish_ready(cid, c["brand_id"])
    except Exception as e:
        _set(cid, status="failed", error=str(e)[:500])


def revise(cid, feedback):
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    produce(c["topic_id"], feedback=feedback, cid=cid)


def _ig_post(b, a, c, plan):
    slides = json.loads(c["carousel"])
    if a and a["mode"] == "browser":
        from .agents import browser
        if not c["ig_carousel_id"]:
            browser.post_instagram(slides, None, c["caption"], brand_slug=b["slug"])
            _set(c["id"], ig_carousel_id="web")
        if not c["ig_reel_id"]:
            browser.post_instagram(None, c["video"], c["caption"], brand_slug=b["slug"])
            _set(c["id"], ig_reel_id="web")
        return "posted"
    if not money.public():
        return "skipped: Public URL not set (Instagram downloads media from it)"
    if not c["ig_carousel_id"]:
        _set(c["id"], ig_carousel_id=ig.publish_carousel(a, [media_url(p) for p in slides], c["caption"]))
    if not c["ig_reel_id"]:
        _set(c["id"], ig_reel_id=ig.publish_reel(a, media_url(c["video"]), c["caption"], media_url(slides[0])))
    return "posted"


def _tt_post(b, a, c, plan):
    title = f"{plan['title_sw']} | {plan['hook_sw']} Comment {c['keyword']} kwenye Instagram au link iko bio 🔗 " + \
            " ".join("#" + h.lstrip("#") for h in plan["hashtags"][:5])
    if a["mode"] == "browser":
        from .agents import browser
        browser.post_tiktok(c["video"], title, brand_slug=b["slug"])
        _set(c["id"], tiktok_id="web")
    else:
        _set(c["id"], tiktok_id=tiktok.publish_video(a, c["video"], title))
    return "posted"


def publish(cid: int) -> dict:
    with _pub_lock:
        c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
        b = db.brand(c["brand_id"])
        plan = json.loads(c["plan"])
        res = {}
        _set(cid, status="publishing")
        for platform, fn, done in (("instagram", _ig_post, c["ig_reel_id"]), ("tiktok", _tt_post, c["tiktok_id"])):
            a = db.account(b["id"], platform)
            if done:
                res[platform] = "posted"
            elif not a or a["mode"] not in ("api", "browser"):
                res[platform] = "skipped: not connected"
            else:
                try:
                    res[platform] = fn(b, a, db.q("SELECT * FROM content WHERE id=?", (cid,), one=True), plan)
                except Exception as e:
                    res[platform] = f"error: {str(e)[:200]}"
        posted = any(v == "posted" for v in res.values())
        _set(cid, status="posted" if posted else "failed", posted=time.time() if posted else None,
             error=None if posted else "; ".join(f"{k}: {v}" for k, v in res.items()))
        if plan.get("resource_url"):
            money.make_link(plan["resource_url"], plan["title_sw"], brand_id=b["id"])
        db.log("publisher", f"content {cid}: {res}", brand_id=b["id"])
        return res


# ---------------- autopilot ----------------

def _tick_brand(b):
    bid = b["id"]
    last = db.kv_get(f"last_scout:{bid}", 0)
    if time.time() - last > int(db.kv_get("scout_every_min", 180)) * 60:
        db.kv_set(f"last_scout:{bid}", time.time())
        scout.run(bid)
    due = db.q("SELECT id FROM content WHERE brand_id=? AND status='scheduled' AND scheduled<=? ORDER BY scheduled LIMIT 1",
               (bid, time.time()), one=True)
    if due:
        publish(due["id"])
    queued = db.q("SELECT COUNT(*) n FROM content WHERE brand_id=? AND status IN ('scheduled','review','researching','writing','designing','animating')",
                  (bid,), one=True)["n"]
    if queued < max(1, min(b["posts_per_day"], 3)):
        for t in db.q("SELECT id FROM topics WHERE brand_id=? AND status='new' AND created>? ORDER BY score DESC LIMIT 3",
                      (bid, time.time() - 2 * 86400)):
            if produce(t["id"]):
                break


def autopilot_tick():
    reload()
    if db.kv_get("paused", False) or not _busy.acquire(blocking=False):
        return
    try:
        for b in db.q("SELECT * FROM brands WHERE active=1"):
            try:
                _tick_brand(b)
            except Exception as e:
                db.log("autopilot", f"{b['name']}: {e}", "error", b["id"])
    finally:
        _busy.release()


def _loop(fn, every, name):
    while True:
        try:
            fn()
        except Exception as e:
            db.log(name, f"error: {e}", "error")
        time.sleep(every)


def start_background():
    threading.Thread(target=_loop, args=(autopilot_tick, 60, "autopilot"), daemon=True).start()
    threading.Thread(target=_loop, args=(growth.poll_comments, 60, "growth"), daemon=True).start()
    threading.Thread(target=_loop, args=(growth.snapshot_stats, 3 * 3600, "stats"), daemon=True).start()
    threading.Thread(target=_loop, args=(oauth.refresh_instagram_tokens, 86400, "oauth"), daemon=True).start()
