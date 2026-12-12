"""Official 'Connect' links (OAuth). The software owner registers ONE Meta app and ONE TikTok app
(client id/secret in Settings → Developer apps); after that every user/brand just clicks Connect and logs in."""
import secrets
import time
import urllib.parse
import httpx
from . import db
from .config import env

IG_SCOPES = "instagram_business_basic,instagram_business_content_publish,instagram_business_manage_comments,instagram_business_manage_messages"
TT_SCOPES = "user.info.basic,video.publish,video.upload"


def _redirect(platform):
    return f"{env('PUBLIC_BASE_URL').rstrip('/')}/oauth/{platform}/callback"


def available(platform):
    if not env("PUBLIC_BASE_URL"):
        return False
    return bool(env("META_APP_ID") and env("META_APP_SECRET")) if platform == "instagram" else \
        bool(env("TIKTOK_CLIENT_KEY") and env("TIKTOK_CLIENT_SECRET"))


def start_url(platform, brand_id):
    state = secrets.token_urlsafe(16)
    db.kv_set(f"oauth:{state}", {"brand_id": brand_id, "platform": platform, "t": time.time()})
    if platform == "instagram":
        return "https://www.instagram.com/oauth/authorize?" + urllib.parse.urlencode({
            "client_id": env("META_APP_ID"), "redirect_uri": _redirect("instagram"), "response_type": "code",
            "scope": IG_SCOPES, "state": state, "enable_fb_login": "0", "force_authentication": "1"})
    return "https://www.tiktok.com/v2/auth/authorize/?" + urllib.parse.urlencode({
        "client_key": env("TIKTOK_CLIENT_KEY"), "redirect_uri": _redirect("tiktok"), "response_type": "code",
        "scope": TT_SCOPES, "state": state})


def _save(brand_id, platform, **kw):
    db.ex("""INSERT INTO accounts(brand_id,platform,mode,username,token,refresh_token,expires,user_id,page_id,created)
             VALUES(?,?,?,?,?,?,?,?,?,?) ON CONFLICT(brand_id,platform) DO UPDATE SET mode=excluded.mode,
             username=excluded.username, token=excluded.token, refresh_token=excluded.refresh_token,
             expires=excluded.expires, user_id=excluded.user_id, page_id=excluded.page_id""",
          (brand_id, platform, "api", kw.get("username"), kw.get("token"), kw.get("refresh_token"), kw.get("expires"),
           kw.get("user_id"), kw.get("page_id"), time.time()))


def finish(platform, code, state):
    st = db.kv_get(f"oauth:{state}")
    if not st or st["platform"] != platform or time.time() - st["t"] > 1800:
        raise RuntimeError("This login link expired - press Connect again.")
    bid = st["brand_id"]
    if platform == "instagram":
        r = httpx.post("https://api.instagram.com/oauth/access_token", timeout=30, data={
            "client_id": env("META_APP_ID"), "client_secret": env("META_APP_SECRET"), "grant_type": "authorization_code",
            "redirect_uri": _redirect("instagram"), "code": code}).json()
        if "access_token" not in r:
            raise RuntimeError(f"Instagram said: {r.get('error_message') or r}")
        long = httpx.get("https://graph.instagram.com/access_token", timeout=30, params={
            "grant_type": "ig_exchange_token", "client_secret": env("META_APP_SECRET"),
            "access_token": r["access_token"]}).json()
        token = long.get("access_token", r["access_token"])
        me = httpx.get("https://graph.instagram.com/me", timeout=30,
                       params={"fields": "user_id,username", "access_token": token}).json()
        _save(bid, "instagram", token=token, user_id=str(me.get("user_id") or r.get("user_id")),
              username=me.get("username"), expires=time.time() + long.get("expires_in", 3600))
        return me.get("username")
    r = httpx.post("https://open.tiktokapis.com/v2/oauth/token/", timeout=30, data={
        "client_key": env("TIKTOK_CLIENT_KEY"), "client_secret": env("TIKTOK_CLIENT_SECRET"), "code": code,
        "grant_type": "authorization_code", "redirect_uri": _redirect("tiktok")}).json()
    if "access_token" not in r:
        raise RuntimeError(f"TikTok said: {r.get('error_description') or r}")
    info = httpx.get("https://open.tiktokapis.com/v2/user/info/?fields=display_name,username", timeout=30,
                     headers={"Authorization": f"Bearer {r['access_token']}"}).json().get("data", {}).get("user", {})
    _save(bid, "tiktok", token=r["access_token"], refresh_token=r.get("refresh_token"), user_id=r.get("open_id"),
          username=info.get("username") or info.get("display_name"), expires=time.time() + r.get("expires_in", 86400))
    return info.get("username") or info.get("display_name")


def refresh_instagram_tokens():
    """Long-lived IG tokens last 60 days; refresh any older than 7 days."""
    for a in db.q("SELECT * FROM accounts WHERE platform='instagram' AND mode='api' AND token LIKE 'IG%'"):
        if a["expires"] and a["expires"] - time.time() < 50 * 86400:
            r = httpx.get("https://graph.instagram.com/refresh_access_token", timeout=30,
                          params={"grant_type": "ig_refresh_token", "access_token": a["token"]}).json()
            if r.get("access_token"):
                db.ex("UPDATE accounts SET token=?, expires=? WHERE id=?",
                      (r["access_token"], time.time() + r.get("expires_in", 5184000), a["id"]))
