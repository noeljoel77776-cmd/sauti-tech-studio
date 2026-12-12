import json
import sqlite3
import threading
import time
from .config import DB_PATH

_lock = threading.RLock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS brands(
  id INTEGER PRIMARY KEY, slug TEXT UNIQUE, name TEXT, handle TEXT, niche TEXT, audience TEXT,
  primary_color TEXT DEFAULT '#0a3d91', dark_color TEXT DEFAULT '#061f52', accent_color TEXT DEFAULT '#ffcc00',
  carousel_style TEXT DEFAULT 'bold', video_style TEXT DEFAULT 'kinetic', logo TEXT,
  feeds TEXT DEFAULT '', whatsapp TEXT DEFAULT '', posts_per_day INTEGER DEFAULT 3,
  post_hours TEXT DEFAULT '9,13,19', approval TEXT DEFAULT 'auto', active INTEGER DEFAULT 1, created REAL);
CREATE TABLE IF NOT EXISTS accounts(
  id INTEGER PRIMARY KEY, brand_id INTEGER, platform TEXT, mode TEXT, username TEXT,
  token TEXT, refresh_token TEXT, expires REAL, user_id TEXT, page_id TEXT, created REAL,
  UNIQUE(brand_id, platform));
CREATE TABLE IF NOT EXISTS topics(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, title TEXT, url TEXT, source TEXT, score REAL,
  summary TEXT, status TEXT DEFAULT 'new', created REAL, UNIQUE(brand_id, url));
CREATE TABLE IF NOT EXISTS content(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, topic_id INTEGER, status TEXT, plan TEXT, research TEXT,
  carousel TEXT, video TEXT, audio TEXT, caption TEXT, keyword TEXT, error TEXT,
  ig_carousel_id TEXT, ig_reel_id TEXT, tiktok_id TEXT, scheduled REAL, created REAL, posted REAL);
CREATE TABLE IF NOT EXISTS rules(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, keyword TEXT, dm_text TEXT, public_reply TEXT,
  link_code TEXT, active INTEGER DEFAULT 1, hits INTEGER DEFAULT 0, UNIQUE(brand_id, keyword));
CREATE TABLE IF NOT EXISTS dms(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, comment_id TEXT UNIQUE, username TEXT, text TEXT,
  keyword TEXT, status TEXT, created REAL);
CREATE TABLE IF NOT EXISTS links(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, code TEXT UNIQUE, url TEXT, label TEXT, kind TEXT,
  price TEXT, clicks INTEGER DEFAULT 0, created REAL);
CREATE TABLE IF NOT EXISTS leads(
  id INTEGER PRIMARY KEY, brand_id INTEGER, name TEXT, phone TEXT, interest TEXT, source TEXT, created REAL);
CREATE TABLE IF NOT EXISTS stats(
  id INTEGER PRIMARY KEY, brand_id INTEGER DEFAULT 1, platform TEXT, media_id TEXT, content_id INTEGER,
  likes INTEGER, comments INTEGER, reach INTEGER, saves INTEGER, shares INTEGER, follows INTEGER, taken REAL);
CREATE TABLE IF NOT EXISTS logs(id INTEGER PRIMARY KEY, brand_id INTEGER, agent TEXT, msg TEXT, level TEXT, t REAL);
CREATE TABLE IF NOT EXISTS inspiration(
  id INTEGER PRIMARY KEY, brand_id INTEGER, kind TEXT, ref TEXT, title TEXT, media TEXT, notes TEXT, created REAL);
CREATE TABLE IF NOT EXISTS kv(k TEXT PRIMARY KEY, v TEXT);
"""

# columns added after v1 (existing databases get them via ALTER TABLE)
MIGRATIONS = {
    "rules": ["brand_id INTEGER DEFAULT 1"],
    "dms": ["brand_id INTEGER DEFAULT 1"],
    "links": ["brand_id INTEGER DEFAULT 1", "price TEXT"],
    "stats": ["brand_id INTEGER DEFAULT 1"],
    "logs": ["brand_id INTEGER"],
    "brands": ["language TEXT DEFAULT 'sw'", "voice TEXT DEFAULT ''", "voice_ref TEXT", "voice_energy REAL DEFAULT 0.6", "focus TEXT DEFAULT ''", "palette TEXT DEFAULT 'brand'"],
    "inspiration": ["transcript TEXT"],
    "topics": ["brand_id INTEGER DEFAULT 1", "language TEXT", "gate TEXT"],
    "content": ["brand_id INTEGER DEFAULT 1", "scheduled REAL", "assets TEXT", "review TEXT", "script_review TEXT", "qa TEXT"],
}


def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=30)
    c.row_factory = sqlite3.Row
    return c


def init():
    with _lock, conn() as c:
        c.executescript(SCHEMA)
        for table, cols in MIGRATIONS.items():
            have = {r["name"] for r in c.execute(f"PRAGMA table_info({table})")}
            for col in cols:
                if col.split()[0] not in have:
                    c.execute(f"ALTER TABLE {table} ADD COLUMN {col}")
        c.execute("UPDATE content SET status='review' WHERE status='ready'")
        if not c.execute("SELECT 1 FROM brands").fetchone():
            c.execute("INSERT INTO brands(slug,name,handle,niche,audience,created) VALUES(?,?,?,?,?,?)",
                      ("sautitech", "Sauti Tech", "@sautitech", "technology: AI tools, phones, apps, internet, scams, tech jobs",
                       "young Tanzanians and East Africans", time.time()))
        c.commit()


def q(sql, args=(), one=False):
    with _lock, conn() as c:
        rows = [dict(r) for r in c.execute(sql, args).fetchall()]
        c.commit()
        return (rows[0] if rows else None) if one else rows


def ex(sql, args=()):
    with _lock, conn() as c:
        cur = c.execute(sql, args)
        c.commit()
        return cur.lastrowid


def log(agent, msg, level="info", brand_id=None):
    print(f"[{agent}] {msg}", flush=True)
    ex("INSERT INTO logs(brand_id,agent,msg,level,t) VALUES(?,?,?,?,?)", (brand_id, agent, str(msg)[:2000], level, time.time()))


def kv_get(k, default=None):
    r = q("SELECT v FROM kv WHERE k=?", (k,), one=True)
    return json.loads(r["v"]) if r else default


def kv_set(k, v):
    ex("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", (k, json.dumps(v)))


def brand(bid):
    return q("SELECT * FROM brands WHERE id=?", (bid,), one=True)


def account(bid, platform):
    return q("SELECT * FROM accounts WHERE brand_id=? AND platform=?", (bid, platform), one=True)
