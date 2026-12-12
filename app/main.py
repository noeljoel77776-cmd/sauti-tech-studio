import csv
import html
import io
import json
import re
import shutil
import threading
import time
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import HTMLResponse, RedirectResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from . import db, pipeline, oauth
from .config import ROOT, MEDIA, DATA, env, reload
from .agents import scout, money, growth, carousel
from .agents import instagram as ig, tiktok
from .agents.design import Theme

app = FastAPI(title="Sauti Studio")
app.mount("/media", StaticFiles(directory=MEDIA), name="media")
STATIC = Path(__file__).parent / "static"
BRANDING = DATA / "branding"
BRANDING.mkdir(parents=True, exist_ok=True)
app.mount("/branding", StaticFiles(directory=BRANDING), name="branding")
(DATA / "inspiration").mkdir(parents=True, exist_ok=True)
app.mount("/inspiration", StaticFiles(directory=DATA / "inspiration"), name="inspiration")

GLOBAL_KEYS = ["PUBLIC_BASE_URL", "META_APP_ID", "META_APP_SECRET", "TIKTOK_CLIENT_KEY", "TIKTOK_CLIENT_SECRET", "PEXELS_API_KEY"]
SECRET = {"META_APP_SECRET", "TIKTOK_CLIENT_SECRET", "PEXELS_API_KEY"}
BRAND_FIELDS = ["name", "handle", "niche", "audience", "language", "voice", "voice_energy", "palette", "focus", "primary_color", "dark_color", "accent_color", "carousel_style",
                "video_style", "feeds", "whatsapp", "posts_per_day", "post_hours", "approval", "active"]
_connecting = {}


@app.on_event("startup")
def _startup():
    db.init()
    pipeline.start_background()
    db.log("system", "Sauti Studio started")


def bg(fn, *a):
    threading.Thread(target=fn, args=a, daemon=True).start()


def _media(p):
    try:
        return "/media/" + Path(p).relative_to(MEDIA).as_posix() if p else None
    except ValueError:
        return None


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:30] or f"brand{int(time.time())}"


@app.get("/favicon.ico")
def favicon():
    from fastapi.responses import FileResponse
    return FileResponse(STATIC / "icon.png", media_type="image/png")


@app.get("/", response_class=HTMLResponse)
def home():
    return (STATIC / "index.html").read_text()


# ---------------- brands ----------------
def _acct_view(bid, platform):
    a = db.account(bid, platform)
    if not a or not a["mode"]:
        return {"connected": False, "mode": None, "username": None}
    return {"connected": True, "mode": a["mode"], "username": a["username"],
            "dm_automation": platform == "instagram" and a["mode"] == "api"}


@app.get("/api/brands")
def brands():
    out = db.q("SELECT * FROM brands ORDER BY id")
    for b in out:
        b["logo_url"] = f"/branding/{Path(b['logo']).name}" if b.get("logo") else None
        b["accounts"] = {p: _acct_view(b["id"], p) for p in ("instagram", "tiktok")}
    return out


@app.post("/api/brands")
def create_brand(body: dict):
    name = (body.get("name") or "").strip()
    if not name:
        raise HTTPException(400, "name required")
    slug = _slug(name)
    if db.q("SELECT 1 FROM brands WHERE slug=?", (slug,), one=True):
        slug += f"-{int(time.time()) % 1000}"
    bid = db.ex("INSERT INTO brands(slug,name,handle,niche,audience,created) VALUES(?,?,?,?,?,?)",
                (slug, name, body.get("handle") or "@" + slug.replace("-", ""), body.get("niche") or "technology",
                 body.get("audience") or "young Tanzanians and East Africans", time.time()))
    update_brand(bid, body)
    return {"id": bid}


@app.put("/api/brands/{bid}")
def update_brand(bid: int, body: dict):
    for k, v in body.items():
        if k in BRAND_FIELDS:
            db.ex(f"UPDATE brands SET {k}=? WHERE id=?", (v, bid))
    return {"ok": True}


@app.delete("/api/brands/{bid}")
def delete_brand(bid: int):
    if db.q("SELECT COUNT(*) n FROM brands", one=True)["n"] <= 1:
        raise HTTPException(400, "You need at least one brand")
    db.ex("DELETE FROM brands WHERE id=?", (bid,))
    db.ex("DELETE FROM accounts WHERE brand_id=?", (bid,))
    return {"ok": True}


@app.post("/api/brands/{bid}/logo")
async def upload_logo(bid: int, file: UploadFile = File(...)):
    ext = Path(file.filename or "logo.png").suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(400, "PNG or JPG please")
    p = BRANDING / f"logo_{bid}_{int(time.time())}{ext}"
    p.write_bytes(await file.read())
    db.ex("UPDATE brands SET logo=? WHERE id=?", (str(p), bid))
    return {"ok": True}


SAMPLE = {"title_sw": "AI Mpya Imetoka Leo", "hook_sw": "Hii itabadilisha jinsi unavyotumia simu yako!", "cta_keyword": "LINK",
          "slides": [{"heading": "", "body": "", "emoji": "🤖", "visual": "title"},
                     {"heading": "Ni nini hiki?", "body": "Msaidizi mpya wa AI unaoweza kukuandikia ujumbe, kutafsiri na kujibu maswali bure.",
                      "emoji": "💡", "visual": "point"},
                     {"heading": "Unataka link?", "body": "Comment neno hapa chini nikutumie DM.", "emoji": "📩", "visual": "cta"}]}


@app.post("/api/brands/{bid}/preview")
def preview(bid: int, body: dict | None = None):
    b = db.brand(bid) | {k: v for k, v in (body or {}).items() if k in BRAND_FIELDS}
    out = MEDIA / "_preview" / str(bid)
    shutil.rmtree(out, ignore_errors=True)
    paths = carousel.render(SAMPLE, out, Theme.from_brand(b))
    return {"slides": [_media(p) + f"?t={time.time()}" for p in paths]}


# ---------------- connect accounts ----------------
@app.post("/api/brands/{bid}/connect/{platform}")
def connect(bid: int, platform: str, body: dict):
    if platform not in ("instagram", "tiktok"):
        raise HTTPException(404)
    mode = body.get("mode", "browser")
    if mode == "api":
        reload()
        if not oauth.available(platform):
            raise HTTPException(400, "Official login needs your developer app keys + Public URL in Settings first.")
        return {"url": oauth.start_url(platform, bid)}
    b = db.brand(bid)

    def run():
        from .agents import browser
        _connecting[(bid, platform)] = "waiting"
        try:
            r = browser.connect(platform, b["slug"])
            if r.get("ok"):
                db.ex("""INSERT INTO accounts(brand_id,platform,mode,username,created) VALUES(?,?,?,?,?)
                         ON CONFLICT(brand_id,platform) DO UPDATE SET mode='browser', username=excluded.username""",
                      (bid, platform, "browser", r.get("username"), time.time()))
                db.log("connect", f"{platform} connected (browser) as {r.get('username')}", brand_id=bid)
                _connecting[(bid, platform)] = "done"
            else:
                _connecting[(bid, platform)] = f"error: {r.get('error')}"
        except Exception as e:
            _connecting[(bid, platform)] = f"error: {e}"
    bg(run)
    return {"started": True}


@app.get("/api/brands/{bid}/connect/{platform}/status")
def connect_status(bid: int, platform: str):
    return {"state": _connecting.get((bid, platform)), **_acct_view(bid, platform)}


@app.post("/api/brands/{bid}/disconnect/{platform}")
def disconnect(bid: int, platform: str):
    a = db.account(bid, platform)
    if a and a["mode"] == "browser":
        try:
            from .agents import browser
            browser.disconnect(platform, db.brand(bid)["slug"])
        except Exception:
            pass
    db.ex("DELETE FROM accounts WHERE brand_id=? AND platform=?", (bid, platform))
    return {"ok": True}


def _page(title, msg):
    return HTMLResponse(f"""<!doctype html><meta name=viewport content="width=device-width,initial-scale=1"><title>{title}</title>
<body style="font-family:-apple-system,Arial;background:#061f52;color:#fff;display:grid;place-items:center;height:90vh;text-align:center">
<div><h1 style="color:#ffcc00">{title}</h1><p>{html.escape(msg)}</p><p>You can close this tab and go back to the studio.</p></div>""")


@app.get("/oauth/{platform}/callback")
def oauth_cb(platform: str, code: str = "", state: str = "", error: str = "", error_description: str = ""):
    if error or not code:
        return _page("Not connected", error_description or error or "No code returned")
    try:
        user = oauth.finish(platform, code, state)
        return _page("Connected ✓", f"{platform.title()} account {user or ''} is connected.")
    except Exception as e:
        return _page("Not connected", str(e))


# ---------------- overview ----------------
@app.get("/api/overview")
def overview(brand: int = 1):
    c = lambda s: db.q("SELECT COUNT(*) n FROM content WHERE brand_id=? AND status=?", (brand, s), one=True)["n"]
    nxt = db.q("SELECT c.id, c.scheduled, c.plan FROM content c WHERE brand_id=? AND status='scheduled' ORDER BY scheduled LIMIT 1",
               (brand,), one=True)
    hist = db.kv_get(f"followers_hist:{brand}", [])
    return {
        "paused": db.kv_get("paused", False),
        "followers": hist[-1][1] if hist else None, "followers_hist": hist[-60:],
        "followers_7d": (hist[-1][1] - next((h[1] for h in hist if h[0] > time.time() - 7 * 86400), hist[-1][1])) if hist else None,
        "topics_new": db.q("SELECT COUNT(*) n FROM topics WHERE brand_id=? AND status='new'", (brand,), one=True)["n"],
        "review": c("review"), "scheduled": c("scheduled"), "posted": c("posted"), "held": c("held"), "failed": c("failed"),
        "in_progress": db.q("SELECT COUNT(*) n FROM content WHERE brand_id=? AND status IN ('researching','writing','designing','animating','publishing')",
                            (brand,), one=True)["n"],
        "dms_sent": db.q("SELECT COUNT(*) n FROM dms WHERE brand_id=? AND status='sent'", (brand,), one=True)["n"],
        "dms_24h": db.q("SELECT COUNT(*) n FROM dms WHERE brand_id=? AND status='sent' AND created>?", (brand, time.time() - 86400), one=True)["n"],
        "clicks": db.q("SELECT COALESCE(SUM(clicks),0) n FROM links WHERE brand_id=?", (brand,), one=True)["n"],
        "leads": db.q("SELECT COUNT(*) n FROM leads WHERE brand_id=?", (brand,), one=True)["n"],
        "best_hours": growth.best_hours(brand),
        "next_post": {"id": nxt["id"], "at": nxt["scheduled"], "title": json.loads(nxt["plan"])["title_sw"]} if nxt else None,
        "accounts": {p: _acct_view(brand, p) for p in ("instagram", "tiktok")},
        "public_url": money.public(),
    }


@app.post("/api/pause")
def pause(body: dict):
    db.kv_set("paused", bool(body.get("paused")))
    db.log("system", "autopilot paused" if body.get("paused") else "autopilot resumed")
    return {"paused": db.kv_get("paused")}


# ---------------- topics ----------------
@app.get("/api/topics")
def topics(brand: int = 1):
    rows = db.q("""SELECT * FROM topics WHERE brand_id=? ORDER BY CASE status WHEN 'new' THEN 0 ELSE 1 END,
                   created DESC, score DESC LIMIT 80""", (brand,))
    for r in rows:
        r["gate"] = json.loads(r["gate"]) if r.get("gate") else None
    return rows


@app.post("/api/scout")
def run_scout(brand: int = 1):
    bg(scout.run, brand)
    return {"ok": True}


@app.post("/api/topics/{tid}/produce")
def produce(tid: int):
    bg(pipeline.produce, tid)
    return {"ok": True}


@app.get("/api/topics/{tid}/check")
def topic_check(tid: int):
    """Greenlight score for a topic (cached)."""
    try:
        return pipeline.check_topic(tid)
    except Exception as e:
        raise HTTPException(500, str(e))


@app.post("/api/topics/check-all")
def topic_check_all(brand: int = 1):
    def run():
        for t in db.q("SELECT id FROM topics WHERE brand_id=? AND status='new' AND gate IS NULL ORDER BY score DESC LIMIT 12", (brand,)):
            try:
                pipeline.check_topic(t["id"])
            except Exception:
                pass
    bg(run)
    return {"ok": True}


@app.post("/api/topics/{tid}/skip")
def skip(tid: int):
    db.ex("UPDATE topics SET status='skipped' WHERE id=?", (tid,))
    return {"ok": True}


@app.post("/api/topics/custom")
def custom_topic(body: dict):
    title = (body.get("title") or "").strip()
    if not title:
        raise HTTPException(400, "title required")
    tid = db.ex("INSERT INTO topics(brand_id,title,url,source,score,summary,status,created,language) VALUES(?,?,?,?,?,?,?,?,?)",
                (body.get("brand", 1), title, body.get("url") or f"custom:{time.time()}", "You", 100,
                 body.get("angle", ""), "new", time.time(), body.get("language") or None))
    bg(pipeline.produce, tid)
    return {"id": tid}


# ---------------- content ----------------
def _content_row(r):
    r["plan"] = json.loads(r["plan"]) if r["plan"] else None
    try:
        r["slides"] = [_media(p) + f"?v={int(r['created'] or 0)}" for p in json.loads(r["carousel"])] if r["carousel"] else []
    except Exception:
        r["slides"] = []
    r["video_url"] = _media(r["video"])
    r["review"] = json.loads(r["review"]) if r.get("review") else None
    r["script_review"] = json.loads(r["script_review"]) if r.get("script_review") else None
    r["qa"] = json.loads(r["qa"]) if r.get("qa") else None
    if r["plan"]:
        for x in r["plan"].get("slides", []) + r["plan"].get("scenes", []):
            if isinstance(x.get("media"), dict):
                x["media"]["url"] = _media(x["media"].get("path"))
    r.pop("research", None)
    r.pop("assets", None)
    return r


@app.get("/api/content")
def content(brand: int = 1, status: str = ""):
    sql = """SELECT c.*, t.title topic, t.url topic_url, t.language topic_language FROM content c LEFT JOIN topics t ON t.id=c.topic_id
             WHERE c.brand_id=?""" + (" AND c.status=?" if status else "") + " ORDER BY c.id DESC LIMIT 80"
    return [_content_row(r) for r in db.q(sql, (brand, status) if status else (brand,))]


@app.get("/api/content/{cid}/research", response_class=PlainTextResponse)
def content_research(cid: int):
    r = db.q("SELECT research FROM content WHERE id=?", (cid,), one=True)
    return (r or {}).get("research") or ""


@app.put("/api/content/{cid}")
def edit_content(cid: int, body: dict):
    """Owner edits text (title, hook, slides, scenes, caption, keyword, dm) then media is re-rendered."""
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    plan = json.loads(c["plan"])
    for k in ("title_sw", "hook_sw", "slides", "scenes", "dm_text_sw", "resource_url"):
        if k in body:
            plan[k] = body[k]
    if body.get("keyword"):
        plan["cta_keyword"] = body["keyword"].strip().upper()
    db.ex("UPDATE content SET plan=?, caption=?, keyword=? WHERE id=?",
          (json.dumps(plan, ensure_ascii=False), body.get("caption", c["caption"]), plan["cta_keyword"].upper(), cid))
    if body.get("rerender", True):
        bg(pipeline.rerender, cid)
    return {"ok": True}


@app.post("/api/content/{cid}/revise")
def revise(cid: int, body: dict):
    if body.get("language"):
        db.ex("UPDATE topics SET language=? WHERE id=(SELECT topic_id FROM content WHERE id=?)", (body["language"], cid))
    bg(pipeline.revise, cid, body.get("feedback", ""))
    return {"ok": True}


@app.post("/api/content/{cid}/translate")
def translate(cid: int, body: dict):
    """Language switch: make a new version of this post in another language (original is kept)."""
    lang = body.get("language")
    from .languages import LANGS
    if lang not in LANGS:
        raise HTTPException(400, "unknown language")
    c = db.q("SELECT c.*, t.title, t.url, t.source, t.summary FROM content c JOIN topics t ON t.id=c.topic_id WHERE c.id=?", (cid,), one=True)
    tid = db.ex("INSERT INTO topics(brand_id,title,url,source,score,summary,status,created,language) VALUES(?,?,?,?,?,?,?,?,?)",
                (c["brand_id"], c["title"], f"{c['url']}#lang={lang}-{int(time.time())}", "You", 100, c["summary"], "new", time.time(), lang))
    new = db.ex("INSERT INTO content(brand_id,topic_id,status,research,created) VALUES(?,?,?,?,?)",
                (c["brand_id"], tid, "writing", c["research"], time.time()))
    bg(pipeline.produce, tid, f"Make this post in {LANGS[lang]['name']}. Same facts and structure, adapted naturally (not a literal translation).", new)
    return {"id": new}


@app.post("/api/content/{cid}/approve")
def approve(cid: int):
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    if c["status"] == "held":
        plan = json.loads(c["plan"])
        plan["safe_to_post"], plan["confidence"] = True, 100
        db.ex("UPDATE content SET plan=?, status='designing', error=NULL WHERE id=?", (json.dumps(plan, ensure_ascii=False), cid))

        def run():
            try:
                pipeline.render_media(cid, plan, c["brand_id"])
                db.ex("UPDATE content SET status='scheduled', scheduled=? WHERE id=?", (pipeline.next_slot(c["brand_id"]), cid))
            except Exception as e:
                db.ex("UPDATE content SET status='failed', error=? WHERE id=?", (str(e)[:500], cid))
        bg(run)
    else:
        db.ex("UPDATE content SET status='scheduled', scheduled=?, error=NULL WHERE id=?", (pipeline.next_slot(c["brand_id"]), cid))
    return {"ok": True}


@app.post("/api/content/{cid}/schedule")
def schedule(cid: int, body: dict):
    db.ex("UPDATE content SET status='scheduled', scheduled=?, error=NULL WHERE id=?", (float(body["at"]), cid))
    return {"ok": True}


@app.post("/api/content/{cid}/unschedule")
def unschedule(cid: int):
    db.ex("UPDATE content SET status='review', scheduled=NULL WHERE id=?", (cid,))
    return {"ok": True}


@app.post("/api/content/{cid}/publish")
def publish(cid: int):
    bg(pipeline.publish, cid)
    return {"ok": True}


@app.delete("/api/content/{cid}")
def delete_content(cid: int):
    shutil.rmtree(MEDIA / f"c{cid:04d}", ignore_errors=True)
    db.ex("DELETE FROM content WHERE id=?", (cid,))
    return {"ok": True}


# ---------------- growth ----------------
@app.get("/api/rules")
def rules(brand: int = 1):
    return db.q("SELECT r.*, l.url link_url FROM rules r LEFT JOIN links l ON l.code=r.link_code WHERE r.brand_id=? ORDER BY r.id DESC", (brand,))


@app.post("/api/rules")
def add_rule(body: dict):
    kw = (body.get("keyword") or "").strip().upper()
    bid = body.get("brand", 1)
    if not kw:
        raise HTTPException(400, "keyword required")
    code = money.make_link(body["link"], kw, "rule", bid) if body.get("link") else None
    db.ex("""INSERT INTO rules(brand_id,keyword,dm_text,public_reply,link_code) VALUES(?,?,?,?,?)
             ON CONFLICT(brand_id,keyword) DO UPDATE SET dm_text=excluded.dm_text, public_reply=excluded.public_reply,
             link_code=excluded.link_code""",
          (bid, kw, body.get("dm_text") or "Mambo! 🙌 Hii hapa link uliyoomba: {link}", body.get("public_reply"), code))
    return {"ok": True}


@app.delete("/api/rules/{rid}")
def del_rule(rid: int):
    db.ex("DELETE FROM rules WHERE id=?", (rid,))
    return {"ok": True}


@app.get("/api/dms")
def dms(brand: int = 1):
    return db.q("SELECT * FROM dms WHERE brand_id=? AND status!='no-match' ORDER BY id DESC LIMIT 100", (brand,))


@app.post("/api/growth/poll")
def poll(brand: int = 1):
    bg(growth.poll_brand, brand)
    return {"ok": True}


# ---------------- money ----------------
@app.get("/api/links")
def links(brand: int = 1):
    rows = db.q("SELECT * FROM links WHERE brand_id=? ORDER BY clicks DESC, id DESC LIMIT 100", (brand,))
    for r in rows:
        r["short"] = money.tracked(r["code"]) if money.public() else f"/l/{r['code']}"
    return rows


@app.post("/api/links")
def add_offer(body: dict):
    if not body.get("url"):
        raise HTTPException(400, "url required")
    code = money.make_link(body["url"], body.get("label") or body["url"], body.get("kind") or "offer",
                           body.get("brand", 1), body.get("price"))
    return {"code": code}


@app.delete("/api/links/{code}")
def del_link(code: str):
    db.ex("DELETE FROM links WHERE code=?", (code,))
    return {"ok": True}


@app.get("/api/leads")
def leads(brand: int = 1):
    return db.q("SELECT * FROM leads WHERE brand_id=? ORDER BY id DESC LIMIT 500", (brand,))


@app.get("/api/leads.csv")
def leads_csv(brand: int = 1):
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["name", "phone", "interest", "source", "date"])
    for r in leads(brand):
        w.writerow([r["name"], r["phone"], r["interest"], r["source"], time.strftime("%Y-%m-%d %H:%M", time.localtime(r["created"]))])
    return StreamingResponse(iter([buf.getvalue()]), media_type="text/csv",
                             headers={"Content-Disposition": "attachment; filename=leads.csv"})


@app.get("/l/{code}")
def go(code: str):
    r = db.q("SELECT url FROM links WHERE code=?", (code,), one=True)
    if not r:
        raise HTTPException(404)
    db.ex("UPDATE links SET clicks=clicks+1 WHERE code=?", (code,))
    return RedirectResponse(r["url"], 302)


def _bio_brand(slug):
    b = db.q("SELECT * FROM brands WHERE slug=?", (slug,), one=True) if slug else db.brand(1)
    if not b:
        raise HTTPException(404)
    return b


@app.get("/bio", response_class=HTMLResponse)
@app.get("/bio/{slug}", response_class=HTMLResponse)
def bio(slug: str = "", ok: int = 0):
    b = _bio_brand(slug)
    t = Theme.from_brand(b)
    hx = lambda c: "#%02x%02x%02x" % c
    e = html.escape
    items = db.q("SELECT id, plan, carousel FROM content WHERE brand_id=? AND status='posted' ORDER BY posted DESC LIMIT 12", (b["id"],))
    offers = db.q("SELECT * FROM links WHERE brand_id=? AND kind='offer' ORDER BY id DESC LIMIT 6", (b["id"],))
    cards = ""
    for it in items:
        p = json.loads(it["plan"])
        code = money.make_link(p.get("resource_url") or "", p.get("title_sw", ""), brand_id=b["id"])
        thumb = _media(json.loads(it["carousel"])[0]) if it["carousel"] else ""
        cards += f'<a class="c" href="/l/{code}"><img src="{thumb}" alt=""><span>{e(p["title_sw"])}</span></a>'
    offer_html = "".join(f'<a class="o" href="/l/{o["code"]}">⭐ {e(o["label"])}{" — " + e(o["price"]) if o.get("price") else ""}</a>' for o in offers)
    wa = re.sub(r"\D", "", b.get("whatsapp") or "")
    wa_html = f'<a class="o wa" href="https://wa.me/{wa}">💬 Chat nami WhatsApp</a>' if wa else ""
    logo = f'<img class="logo" src="/branding/{Path(b["logo"]).name}" alt="">' if b.get("logo") else ""
    thanks = '<div class="ok">Asante! Tutakutumia updates 🙌</div>' if ok else ""
    return f"""<!doctype html><html lang="sw"><meta charset="utf-8"><meta name=viewport content="width=device-width,initial-scale=1">
<title>{e(b['name'])}</title><style>
body{{margin:0;font-family:-apple-system,Arial,sans-serif;background:{hx(t.dark)};color:#fff;padding:28px 16px}}
.w{{max-width:520px;margin:auto}}.logo{{height:72px;display:block;margin:0 auto 10px;border-radius:14px}}
h1{{color:{hx(t.accent)};text-align:center;margin:6px 0 2px}}p.s{{text-align:center;opacity:.8;margin:0 0 18px}}
.o{{display:block;background:{hx(t.accent)};color:{hx(t.dark)};font-weight:800;padding:16px;border-radius:14px;margin:10px 0;text-decoration:none;text-align:center}}
.o.wa{{background:#25d366;color:#fff}}
form{{background:{hx(t.primary)};padding:16px;border-radius:16px;margin:18px 0}}form b{{display:block;margin-bottom:8px}}
input{{width:100%;box-sizing:border-box;padding:12px;border-radius:10px;border:0;margin:5px 0;font-size:16px}}
button{{width:100%;padding:13px;border:0;border-radius:10px;background:{hx(t.accent)};color:{hx(t.dark)};font-weight:800;font-size:16px;margin-top:6px}}
.ok{{background:#13a35a;padding:12px;border-radius:12px;text-align:center;margin:10px 0}}
.g{{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}}
.c{{background:{hx(t.primary)};border-radius:14px;overflow:hidden;color:#fff;text-decoration:none;font-weight:700;font-size:14px}}
.c img{{width:100%;display:block;aspect-ratio:4/5;object-fit:cover}}.c span{{display:block;padding:10px}}</style>
<div class="w">{logo}<h1>{e(b['name'])}</h1><p class="s">{e(b['handle'])} · {e((b.get('niche') or '').split(':')[0])} kwa Kiswahili 🇹🇿</p>
{thanks}{wa_html}{offer_html}
<form method="post" action="/bio/{b['slug']}/lead"><b>📲 Pata updates na offers kwanza (WhatsApp)</b>
<input name="name" placeholder="Jina lako" required maxlength="60"><input name="phone" placeholder="Namba ya WhatsApp, mf. 0712 345 678" required maxlength="20">
<input name="interest" placeholder="Unapenda nini? (hiari)" maxlength="80"><button>Nijulishe</button></form>
<div class="g">{cards}</div></div></html>"""


@app.post("/bio/{slug}/lead")
def bio_lead(slug: str, name: str = Form(...), phone: str = Form(...), interest: str = Form("")):
    b = _bio_brand(slug)
    phone = re.sub(r"[^\d+]", "", phone)[:16]
    if len(phone) >= 9:
        db.ex("INSERT INTO leads(brand_id,name,phone,interest,source,created) VALUES(?,?,?,?,?,?)",
              (b["id"], name[:60], phone, interest[:80], "bio", time.time()))
    return RedirectResponse(f"/bio/{b['slug']}?ok=1", 303)


# ---------------- creator intelligence / design research / languages ----------------
from .agents import playbook as pbk
from .languages import LANGS


def _insp_url(p):
    try:
        return "/inspiration/" + Path(p).relative_to(DATA / "inspiration").as_posix()
    except ValueError:
        return None


@app.get("/api/languages")
def languages():
    return [{"code": k, "name": v["name"]} for k, v in LANGS.items()]


# ---------------- Visual Hunter ----------------
@app.get("/api/visuals/search")
def visuals_search(q: str, kind: str = "photo"):
    from .agents import visuals as vz
    q = q.strip()[:80]
    if not q:
        return []
    return vz.search_photos(q, 8) if kind == "photo" else vz.search_icons(q, kind, 30)


@app.post("/api/content/{cid}/visual")
def set_visual(cid: int, body: dict):
    """body: {target: slide|scene, index, kind: photo|icon|logo|none, candidate?: {...search result}}"""
    from .agents import visuals as vz
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    plan = json.loads(c["plan"])
    seq = plan["slides"] if body["target"] == "slide" else plan["scenes"]
    i = int(body["index"])
    if not 0 <= i < len(seq):
        raise HTTPException(400, "bad index")
    if body.get("kind") == "none":
        seq[i].pop("media", None)
    else:
        try:
            plan = vz.attach(plan, body["target"], i, body["kind"], body["candidate"], db.brand(c["brand_id"]),
                             MEDIA / f"c{cid:04d}" / "visuals")
        except Exception as e:
            raise HTTPException(400, str(e))
    db.ex("UPDATE content SET plan=?, caption=? WHERE id=?", (json.dumps(plan, ensure_ascii=False), pipeline.make_caption(plan), cid))
    if body.get("rerender", True):
        bg(pipeline.rerender, cid)
    m = seq[i].get("media")
    return {"ok": True, "media_url": _media(m["path"]) if m else None}


@app.post("/api/content/{cid}/qa")
def run_qa(cid: int):
    """Run the Video QA agent on a finished post: watch, fix, re-render."""
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)
    prev = c["status"]

    def run():
        plan = pipeline.qa_loop(cid, json.loads(c["plan"]), c["brand_id"], c["video"])
        db.ex("UPDATE content SET status=?, error=NULL WHERE id=?", (prev if prev in ("review", "scheduled") else "review", cid))
    db.ex("UPDATE content SET status='designing', error='video QA: watching the video' WHERE id=?", (cid,))
    bg(run)
    return {"ok": True}


@app.post("/api/content/{cid}/visuals/auto")
def auto_visuals(cid: int):
    """Run the Visual Hunter again for the whole post, then re-render."""
    c = db.q("SELECT * FROM content WHERE id=?", (cid,), one=True)

    def run():
        plan = pipeline.add_visuals(cid, json.loads(c["plan"]), c["brand_id"])
        db.ex("UPDATE content SET plan=?, caption=? WHERE id=?", (json.dumps(plan, ensure_ascii=False), pipeline.make_caption(plan), cid))
        pipeline.rerender(cid)
    db.ex("UPDATE content SET status='designing', error='finding photos, icons + logos' WHERE id=?", (cid,))
    bg(run)
    return {"ok": True}


@app.post("/api/brands/{bid}/voice-sample")
async def voice_sample(bid: int, file: UploadFile = File(...)):
    """Clone a voice: upload 10-30 s of clear speech (your own voice, or one you have permission to use)."""
    raw = BRANDING / f"voice_{bid}_{int(time.time())}{Path(file.filename or 'v.wav').suffix or '.wav'}"
    raw.write_bytes(await file.read())
    out = BRANDING / f"voice_{bid}.wav"
    import subprocess
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", raw, "-t", "30", "-ac", "1", "-ar", "24000",
                        "-af", "highpass=f=70,loudnorm", out])
    raw.unlink(missing_ok=True)
    if r.returncode != 0:
        raise HTTPException(400, "Couldn't read that audio file")
    db.ex("UPDATE brands SET voice_ref=? WHERE id=?", (str(out), bid))
    return {"ok": True}


@app.delete("/api/brands/{bid}/voice-sample")
def voice_sample_delete(bid: int):
    db.ex("UPDATE brands SET voice_ref=NULL WHERE id=?", (bid,))
    return {"ok": True}


@app.get("/api/palettes")
def palettes():
    from .agents.design import PALETTES
    return [{"id": k, "name": (v or {}).get("name", "My brand colours"), **({k2: v[k2] for k2 in ("primary", "dark", "accent", "light")} if v else {})}
            for k, v in PALETTES.items()]


@app.get("/api/voices")
def voices(lang: str = "sw"):
    from .agents.voice import voices_for
    return voices_for(lang)


@app.post("/api/brands/{bid}/voice-preview")
def voice_preview(bid: int, body: dict | None = None):
    from .agents import voice as vc
    from .languages import get as lang
    b = db.brand(bid) | {k: v for k, v in (body or {}).items() if k in ("language", "voice")}
    samples = {"sw": "Mambo vipi! Sikia hii, simu yako inaweza kudukuliwa kwa kufungua website tu.",
               "sheng": "Niaje! Skiza hii, simu yako inaweza hackiwa ukifungua website tu.",
               "en": "Stop scrolling! Your phone can get hacked just by opening a website. Here's how to stay safe.",
               "fr": "Attends! Ton téléphone peut être piraté juste en ouvrant un site web.",
               "es": "¡Espera! Tu teléfono puede ser hackeado solo por abrir una página web.",
               "pt": "Para tudo! O teu telefone pode ser hackeado só por abrir um site."}
    pdir = MEDIA / "_preview" / f"voice_{bid}"
    shutil.rmtree(pdir, ignore_errors=True)
    out = Path(vc.synth_many([samples.get(b.get("language") or "sw", samples["sw"])], pdir, **vc.config_for(b))[0][0])
    mp3 = MEDIA / "_preview" / f"voice_{bid}.mp3"
    import subprocess
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out, mp3])
    return {"url": _media(str(mp3)) + f"?t={time.time()}"}


@app.get("/api/inspiration")
def inspiration(brand: int = 1):
    rows = db.q("SELECT * FROM inspiration WHERE brand_id=? ORDER BY id DESC", (brand,))
    for r in rows:
        r["media_urls"] = [u for u in (_insp_url(p) for p in json.loads(r["media"] or "[]")) if u]
        r.pop("media", None)
    return rows


@app.post("/api/inspiration/upload")
async def insp_upload(brand: int = Form(1), note: str = Form(""), files: list[UploadFile] = File(...)):
    ids = []
    for f in files[:20]:
        ext = Path(f.filename or "").suffix.lower()
        if ext not in (".png", ".jpg", ".jpeg", ".webp", ".mp4", ".mov", ".m4v", ".webm"):
            continue
        data = await f.read()
        ids.append(await __import__("asyncio").to_thread(pbk.add_upload, brand, f.filename, data, note))
    return {"added": len(ids)}


@app.post("/api/inspiration/tiktok")
def insp_tiktok(body: dict):
    try:
        return {"id": pbk.add_tiktok(body.get("brand", 1), body["url"], body.get("note", ""))}
    except Exception as e:
        raise HTTPException(400, str(e))


@app.post("/api/inspiration/creator")
def insp_creator(body: dict):
    if not (body.get("name") or "").strip():
        raise HTTPException(400, "name required")
    return {"id": pbk.add_creator(body.get("brand", 1), body["name"], body.get("note", ""))}


@app.delete("/api/inspiration/{iid}")
def insp_delete(iid: int):
    db.ex("DELETE FROM inspiration WHERE id=?", (iid,))
    return {"ok": True}


def _job(name, bid, fn, *a):
    def run():
        db.kv_set(f"job:{name}:{bid}", {"state": "running", "t": time.time()})
        try:
            fn(*a)
            db.kv_set(f"job:{name}:{bid}", {"state": "done", "t": time.time()})
        except Exception as e:
            db.kv_set(f"job:{name}:{bid}", {"state": f"error: {str(e)[:300]}", "t": time.time()})
            db.log(name, f"failed: {e}", "error", bid)
    bg(run)


@app.get("/api/playbook")
def playbook(brand: int = 1):
    pb = pbk.get(brand)
    return {"playbook": pb, "is_default": db.kv_get(f"playbook:{brand}") is None,
            "jobs": {k: db.kv_get(f"job:{k}:{brand}") for k in ("study", "design")}}


@app.post("/api/playbook/study")
def playbook_study(brand: int = 1):
    _job("study", brand, pbk.study, brand)
    return {"started": True}


@app.post("/api/playbook/design-research")
def playbook_design(body: dict):
    bid = body.get("brand", 1)
    _job("design", bid, pbk.design_research, bid, body.get("focus", ""))
    return {"started": True}


@app.post("/api/playbook/reset")
def playbook_reset(brand: int = 1):
    db.ex("DELETE FROM kv WHERE k=?", (f"playbook:{brand}",))
    return {"ok": True}


# ---------------- settings / checks / logs ----------------
def _read_env():
    vals = {}
    for line in (ROOT / ".env").read_text().splitlines():
        if "=" in line and not line.strip().startswith("#"):
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip()
    return vals


@app.get("/api/settings")
def get_settings():
    vals = _read_env()
    out = {k: (("•••• saved" if vals.get(k) else "") if k in SECRET else vals.get(k, "")) for k in GLOBAL_KEYS}
    out["SCOUT_EVERY_MIN"] = db.kv_get("scout_every_min", 180)
    out["redirects"] = {p: (money.public(f"oauth/{p}/callback") or "(set Public URL first)") for p in ("instagram", "tiktok")}
    return out


@app.post("/api/settings")
def save_settings(body: dict):
    if "SCOUT_EVERY_MIN" in body:
        db.kv_set("scout_every_min", max(30, int(body["SCOUT_EVERY_MIN"] or 180)))
    p = ROOT / ".env"
    lines = p.read_text().splitlines()
    for k, v in body.items():
        if k not in GLOBAL_KEYS or (k in SECRET and (not v or v.startswith("••"))):
            continue
        v = str(v).strip().replace("\n", "")
        for i, line in enumerate(lines):
            if line.split("=", 1)[0].strip() == k:
                lines[i] = f"{k}={v}"
                break
        else:
            lines.append(f"{k}={v}")
    p.write_text("\n".join(lines) + "\n")
    reload()
    return {"ok": True}


@app.get("/api/checks")
def checks(brand: int = 1):
    reload()
    from .llm import status
    out = {"Claude brain": status(), "ffmpeg (video)": "ok" if shutil.which("ffmpeg") else "missing — brew install ffmpeg"}
    for p in ("instagram", "tiktok"):
        a = db.account(brand, p)
        if not a:
            out[p.title()] = "not connected"
        elif a["mode"] == "browser":
            try:
                from .agents import browser
                s = browser.status(p, db.brand(brand)["slug"])
                out[p.title()] = f"ok (browser) {s.get('username') or ''}" if s.get("connected") else "browser login expired — press Connect again"
            except Exception as e:
                out[p.title()] = f"error: {str(e)[:150]}"
        else:
            try:
                out[p.title()] = f"ok (official) @{ig.me(a).get('username')}" if p == "instagram" else \
                    f"ok (official) {tiktok.creator_info(a).get('creator_username', '')}"
            except Exception as e:
                out[p.title()] = f"error: {str(e)[:150]}"
    base = money.public()
    if base:
        try:
            import httpx
            out["Public URL"] = "ok" if httpx.get(base.rstrip("/") + "/api/ping", timeout=10).status_code == 200 else "not reachable"
        except Exception as e:
            out["Public URL"] = f"not reachable: {str(e)[:100]}"
    else:
        out["Public URL"] = "not set (optional — needed for tracked links, bio page and official Instagram posting)"
    return out


@app.get("/api/ping")
def ping():
    return {"ok": True}


@app.get("/api/logs")
def logs(brand: int = 0):
    if brand:
        return db.q("SELECT * FROM logs WHERE brand_id=? OR brand_id IS NULL ORDER BY id DESC LIMIT 150", (brand,))
    return db.q("SELECT * FROM logs ORDER BY id DESC LIMIT 150")


@app.get("/webhook/instagram", response_class=PlainTextResponse)
def verify(request: Request):
    p = request.query_params
    if p.get("hub.verify_token") == env("META_VERIFY_TOKEN", "sautitech-verify"):
        return p.get("hub.challenge", "")
    raise HTTPException(403)


@app.post("/webhook/instagram")
async def hook(request: Request):
    bg(growth.poll_comments)
    return {"ok": True}
