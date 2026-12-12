"""Monetization: tracked links (click counting), offer matching, link-in-bio, WhatsApp lead capture."""
import re
import secrets
import time
from .. import db
from ..config import env


def public(path=""):
    base = env("PUBLIC_BASE_URL").rstrip("/")
    return f"{base}/{path.lstrip('/')}" if base else ""


def make_link(url, label, kind="resource", brand_id=1, price=None):
    row = db.q("SELECT code FROM links WHERE url=? AND kind=? AND brand_id=?", (url, kind, brand_id), one=True)
    if row:
        return row["code"]
    code = secrets.token_urlsafe(4).replace("-", "x").replace("_", "y")
    db.ex("INSERT INTO links(brand_id,code,url,label,kind,price,created) VALUES(?,?,?,?,?,?,?)",
          (brand_id, code, url, label, kind, price, time.time()))
    return code


def tracked(code):
    pub = public(f"l/{code}")
    if pub:
        return pub
    r = db.q("SELECT url FROM links WHERE code=?", (code,), one=True)
    return r["url"] if r else ""


def match_offer(text, brand_id=1):
    words = set(re.findall(r"[a-z0-9]+", text.lower()))
    best, score = None, 0
    for o in db.q("SELECT * FROM links WHERE kind='offer' AND brand_id=?", (brand_id,)):
        s = len(words & set(re.findall(r"[a-z0-9]+", o["label"].lower())))
        if s > score:
            best, score = o, s
    return best
