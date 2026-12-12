"""TikTok Content Posting API (per-brand account dict). Refreshes the 24h token automatically."""
import os
import time
import httpx
from .. import db
from ..config import env

API = "https://open.tiktokapis.com/v2"


def configured(a):
    return bool(a and a.get("mode") == "api" and a.get("token"))


def _fresh(a):
    if a.get("expires") and a["expires"] - time.time() < 600 and a.get("refresh_token"):
        r = httpx.post(f"{API}/oauth/token/", timeout=30, data={
            "client_key": env("TIKTOK_CLIENT_KEY"), "client_secret": env("TIKTOK_CLIENT_SECRET"),
            "grant_type": "refresh_token", "refresh_token": a["refresh_token"]}).json()
        if r.get("access_token"):
            a.update(token=r["access_token"], refresh_token=r.get("refresh_token", a["refresh_token"]),
                     expires=time.time() + r.get("expires_in", 86400))
            db.ex("UPDATE accounts SET token=?, refresh_token=?, expires=? WHERE id=?",
                  (a["token"], a["refresh_token"], a["expires"], a["id"]))
    return {"Authorization": f"Bearer {a['token']}", "Content-Type": "application/json; charset=UTF-8"}


def _check(r):
    j = r.json()
    if j.get("error", {}).get("code") not in (None, "ok"):
        raise RuntimeError(f"TikTok: {j['error'].get('code')} {j['error'].get('message')}")
    return j.get("data", {})


def creator_info(a):
    return _check(httpx.post(f"{API}/post/publish/creator_info/query/", headers=_fresh(a), timeout=30))


def publish_video(a, path, title):
    info = creator_info(a)
    opts = info.get("privacy_level_options") or ["SELF_ONLY"]
    privacy = "PUBLIC_TO_EVERYONE" if "PUBLIC_TO_EVERYONE" in opts else opts[0]
    size = os.path.getsize(path)
    data = _check(httpx.post(f"{API}/post/publish/video/init/", headers=_fresh(a), timeout=60, json={
        "post_info": {"title": title[:2200], "privacy_level": privacy, "is_aigc": True},
        "source_info": {"source": "FILE_UPLOAD", "video_size": size, "chunk_size": size, "total_chunk_count": 1},
    }))
    with open(path, "rb") as f:
        up = httpx.put(data["upload_url"], content=f.read(), timeout=600, headers={
            "Content-Type": "video/mp4", "Content-Range": f"bytes 0-{size - 1}/{size}"})
    if up.status_code >= 300:
        raise RuntimeError(f"TikTok upload failed {up.status_code}")
    pid = data["publish_id"]
    for _ in range(60):
        st = _check(httpx.post(f"{API}/post/publish/status/fetch/", headers=_fresh(a), json={"publish_id": pid}, timeout=30))
        if st.get("status") == "PUBLISH_COMPLETE":
            return pid
        if st.get("status") == "FAILED":
            raise RuntimeError(f"TikTok publish failed: {st.get('fail_reason')}")
        time.sleep(5)
    return pid
