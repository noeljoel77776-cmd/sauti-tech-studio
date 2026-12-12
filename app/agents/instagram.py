"""Instagram official API (per-brand account dict: token, user_id, page_id).
Tokens from 'Instagram API with Instagram Login' (start with IG) use graph.instagram.com."""
import time
import httpx
from ..config import env


class IGError(RuntimeError):
    pass


def _host(a):
    return "https://graph.instagram.com" if (a.get("token") or "").startswith("IG") else "https://graph.facebook.com"


def _url(a, path):
    return f"{_host(a)}/{env('META_GRAPH_VERSION', 'v23.0')}/{path.lstrip('/')}"


def configured(a):
    return bool(a and a.get("mode") == "api" and a.get("token") and a.get("user_id"))


def _req(a, method, path, **params):
    params["access_token"] = a["token"]
    r = httpx.request(method, _url(a, path), params=params if method == "GET" else None,
                      data=params if method != "GET" else None, timeout=60)
    j = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in j:
        raise IGError(j.get("error", {}).get("message", r.text[:300]))
    return j


def _json_post(a, path, payload):
    r = httpx.post(_url(a, path), params={"access_token": a["token"]}, json=payload, timeout=60)
    j = r.json() if r.content else {}
    if r.status_code >= 400 or "error" in j:
        raise IGError(j.get("error", {}).get("message", r.text[:300]))
    return j


def me(a):
    return _req(a, "GET", a["user_id"], fields="username,followers_count,media_count")


def _wait(a, container, timeout=600):
    t0 = time.time()
    while time.time() - t0 < timeout:
        st = _req(a, "GET", container, fields="status_code").get("status_code")
        if st == "FINISHED":
            return
        if st in ("ERROR", "EXPIRED"):
            raise IGError(f"media container {st}")
        time.sleep(5)
    raise IGError("timed out waiting for Instagram to process media")


def publish_carousel(a, image_urls, caption):
    kids = [_req(a, "POST", f"{a['user_id']}/media", image_url=u, is_carousel_item="true")["id"] for u in image_urls[:10]]
    for k in kids:
        _wait(a, k, 120)
    cont = _req(a, "POST", f"{a['user_id']}/media", media_type="CAROUSEL", children=",".join(kids), caption=caption)["id"]
    _wait(a, cont, 180)
    return _req(a, "POST", f"{a['user_id']}/media_publish", creation_id=cont)["id"]


def publish_reel(a, video_url, caption, cover_url=None):
    params = dict(media_type="REELS", video_url=video_url, caption=caption, share_to_feed="true")
    if cover_url:
        params["cover_url"] = cover_url
    cont = _req(a, "POST", f"{a['user_id']}/media", **params)["id"]
    _wait(a, cont, 900)
    return _req(a, "POST", f"{a['user_id']}/media_publish", creation_id=cont)["id"]


def recent_media(a, limit=15):
    return _req(a, "GET", f"{a['user_id']}/media", fields="id,caption,timestamp", limit=limit).get("data", [])


def comments(a, media_id):
    return _req(a, "GET", f"{media_id}/comments", fields="id,text,username,timestamp", limit=50).get("data", [])


def private_reply(a, comment_id, text):
    payload = {"recipient": {"comment_id": comment_id}, "message": {"text": text}}
    if _host(a).endswith("instagram.com") or not a.get("page_id"):
        return _json_post(a, f"{a['user_id']}/messages", payload)
    return _json_post(a, f"{a['page_id']}/messages", payload)


def public_reply(a, comment_id, text):
    return _req(a, "POST", f"{comment_id}/replies", message=text)


def insights(a, media_id):
    out = {}
    for metric in ("reach", "likes", "comments", "saved", "shares", "follows"):
        try:
            d = _req(a, "GET", f"{media_id}/insights", metric=metric).get("data", [])
            out[metric] = d[0]["values"][0]["value"] if d else 0
        except IGError:
            out[metric] = None
    return out
