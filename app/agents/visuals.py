"""Visual Hunter agent: finds high-quality photos, icons and brand logos for each slide/scene.
Sources (no API key, licences that allow commercial use):
  photos  - Openverse (CC licences filtered to commercial+modification), Wikimedia Commons (free licences only),
            optional Pexels (if PEXELS_API_KEY is set in Settings)
  icons   - Iconify open-source sets (Fluent Emoji 3D-style colour icons, Phosphor, Tabler, Solar)
  logos   - Iconify 'logos' + 'simple-icons' (company / app logos, CC0)
Claude plans what visual each slide needs, then looks at candidate thumbnails and picks the best match."""
import hashlib
import json
import re
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
from PIL import Image, ImageStat
from .. import db, llm
from ..config import env, MEDIA

UA = {"User-Agent": "SautiStudio/2.0 (content tool; image search)"}
ICON_SETS = {"icon": "fluent-emoji-flat,fluent-emoji,ph,tabler,solar,mdi", "logo": "logos,simple-icons"}
BAD_LICENSE = re.compile(r"\b(nc|nd|non-?commercial|no ?derivs|fair use|non-free|all rights reserved)\b", re.I)


# ---------------- search ----------------
def _openverse(q, n):
    try:
        r = httpx.get("https://api.openverse.org/v1/images/", headers=UA, timeout=20, params={
            "q": q, "license_type": "commercial,modification", "size": "large", "page_size": n, "mature": "false"})
        out = []
        for it in r.json().get("results", []):
            if (it.get("width") or 0) < 1200:
                continue
            out.append({"id": "ov:" + it["id"], "source": "Openverse", "url": it["url"], "thumb": it.get("thumbnail") or it["url"],
                        "width": it.get("width"), "height": it.get("height"),
                        "license": f"CC {it.get('license', '').upper()} {it.get('license_version') or ''}".strip(),
                        "credit": (it.get("creator") or "unknown")[:40], "landing": it.get("foreign_landing_url"),
                        "title": it.get("title") or ""})
        return out
    except Exception:
        return []


def _wikimedia(q, n):
    try:
        r = httpx.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=20, params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
            "gsrsearch": f"{q} filetype:bitmap", "gsrlimit": n * 2, "prop": "imageinfo",
            "iiprop": "url|size|extmetadata", "iiurlwidth": 2560})
        out = []
        for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
            ii = (p.get("imageinfo") or [{}])[0]
            meta = ii.get("extmetadata", {})
            lic = (meta.get("LicenseShortName", {}) or {}).get("value", "")
            if not lic or BAD_LICENSE.search(lic) or (ii.get("width") or 0) < 1200:
                continue
            artist = re.sub("<[^>]+>", "", (meta.get("Artist", {}) or {}).get("value", "")).strip()[:40] or "Wikimedia"
            out.append({"id": "wm:" + str(p["pageid"]), "source": "Wikimedia Commons", "url": ii.get("thumburl") or ii["url"],
                        "thumb": (ii.get("thumburl") or ii["url"]).replace("2560px", "400px"),
                        "width": ii.get("width"), "height": ii.get("height"), "license": lic, "credit": artist,
                        "landing": ii.get("descriptionurl"), "title": p.get("title", "").replace("File:", "")})
        return out[:n]
    except Exception:
        return []


def _pexels(q, n):
    key = env("PEXELS_API_KEY")
    if not key:
        return []
    try:
        r = httpx.get("https://api.pexels.com/v1/search", headers={"Authorization": key}, timeout=20,
                      params={"query": q, "per_page": n, "size": "large"})
        return [{"id": f"px:{p['id']}", "source": "Pexels", "url": p["src"]["original"], "thumb": p["src"]["medium"],
                 "width": p["width"], "height": p["height"], "license": "Pexels License", "credit": p["photographer"][:40],
                 "landing": p["url"], "title": p.get("alt") or ""} for p in r.json().get("photos", [])]
    except Exception:
        return []


def search_photos(q, n=8):
    with ThreadPoolExecutor(3) as ex:
        res = list(ex.map(lambda f: f(q, n), (_pexels, _wikimedia, _openverse)))
    out = [c for lst in res for c in lst]
    out.sort(key=lambda c: -min(c.get("width") or 0, c.get("height") or 0))
    return out[: n * 2]


def _iconify(q, kind):
    try:
        r = httpx.get("https://api.iconify.design/search", headers=UA, timeout=20,
                      params={"query": q, "limit": 64, "prefixes": ICON_SETS.get(kind, ICON_SETS["icon"])})
        return r.json().get("icons", [])
    except Exception:
        return []


def _rank(i, kind):
    pre, name = i.split(":", 1)
    if kind == "logo":
        return (0 if pre == "logos" and name.endswith("-icon") else 1 if pre == "logos" else 2, len(name))
    order = {"fluent-emoji-flat": 0, "fluent-emoji": 1, "solar": 2, "ph": 3, "tabler": 4, "mdi": 5}
    style = 0 if pre.startswith("fluent") else (0 if name.endswith(("-bold", "-fill", "-bold-duotone")) else 1)
    return (order.get(pre, 9), style, len(name))


def search_icons(q, kind="icon", n=24):
    icons = _iconify(q, kind)
    if not icons:  # Iconify matches single words best
        for w in sorted(re.findall(r"[a-zA-Z0-9]+", q), key=len, reverse=True):
            icons = _iconify(w, kind)
            if icons:
                break
    if kind == "logo":  # a logo must actually be that brand
        key = re.sub(r"[^a-z0-9]", "", q.lower())
        icons = [i for i in icons if key and key in re.sub(r"[^a-z0-9]", "", i.split(":", 1)[1])]
        if not icons:
            return search_icons(q, "icon", n)
    icons = sorted(dict.fromkeys(icons), key=lambda i: _rank(i, kind))[:n]
    return [{"id": i, "source": "Iconify", "kind": kind, "thumb": f"https://api.iconify.design/{i.replace(':', '/')}.svg?height=96",
             "license": "open-source (Iconify)", "credit": i.split(":")[0]} for i in icons]


# ---------------- download ----------------
def _ok_image(p):
    im = Image.open(p).convert("L").resize((96, 96))
    return ImageStat.Stat(im).stddev[0] > 14


def fetch_photo(c, out_dir: Path) -> str | None:
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"photo_{hashlib.md5(c['id'].encode()).hexdigest()[:10]}.jpg"
    if p.exists():
        return str(p)
    try:
        r = httpx.get(c["url"], headers=UA, timeout=60, follow_redirects=True)
        r.raise_for_status()
        tmp = p.with_suffix(".tmp")
        tmp.write_bytes(r.content)
        im = Image.open(tmp).convert("RGB")
        tmp.unlink()
        if min(im.size) < 700:
            return None
        im.thumbnail((2600, 2600))
        im.save(p, quality=92)
        return str(p) if _ok_image(p) else None
    except Exception:
        return None


def fetch_icon(icon_id: str, out_dir: Path, color: str | None = None, size=600) -> str | None:
    import resvg_py
    out_dir.mkdir(parents=True, exist_ok=True)
    p = out_dir / f"icon_{re.sub(r'[^a-z0-9]+', '_', icon_id.lower())}_{(color or 'orig').strip('#')}.png"
    if p.exists():
        return str(p)
    try:
        params = {"height": size}
        if color:
            params["color"] = color
        svg = httpx.get(f"https://api.iconify.design/{icon_id.replace(':', '/')}.svg", params=params, headers=UA, timeout=20).text
        if "<svg" not in svg:
            return None
        png = resvg_py.svg_to_bytes(svg_string=svg, width=size)
        p.write_bytes(bytes(png))
        return str(p)
    except Exception:
        return None


# ---------------- AI planning + picking ----------------
PLAN_SCHEMA = {
    "type": "object",
    "properties": {"items": {"type": "array", "items": {
        "type": "object",
        "properties": {
            "target": {"type": "string", "enum": ["slide", "scene"]},
            "index": {"type": "integer"},
            "kind": {"type": "string", "enum": ["video", "photo", "icon", "logo", "none"]},
            "query": {"type": "string", "description": "short ENGLISH search query, 1-4 words, concrete & visual"},
        },
        "required": ["target", "index", "kind", "query"], "additionalProperties": False}}},
    "required": ["items"], "additionalProperties": False,
}
PICK_SCHEMA = {
    "type": "object",
    "properties": {"picks": {"type": "array", "items": {
        "type": "object",
        "properties": {"slot": {"type": "integer"}, "choice": {"type": "integer", "description": "candidate number, -1 if none fits"}},
        "required": ["slot", "choice"], "additionalProperties": False}}},
    "required": ["picks"], "additionalProperties": False,
}


def _plan(plan, brand):
    sl = "\n".join(f"slide {i}: [{s.get('type')}] {s.get('heading')} - {s.get('body')} {s.get('stat') or ''}" for i, s in enumerate(plan["slides"]))
    sc = "\n".join(f"scene {i}: {s.get('on_screen')} - {s.get('voiceover')}" for i, s in enumerate(plan["scenes"]))
    return llm.json_call(
        f"Post: {plan['title_sw']}\n\nSLIDES:\n{sl}\n\nVIDEO SCENES:\n{sc}\n\n"
        "Choose a visual for each slide and scene so the post looks like a top creator made it:\n"
        "- 'logo' when a company/app/product is named (query = the brand name, e.g. 'openai', 'whatsapp', 'apple').\n"
        "- 'video' (VIDEO SCENES ONLY) for real-world action that looks great moving: people working, robots, city, typing, "
        "factories, phones in hands - use it for 3-5 scenes, especially scene 0 (the hook).\n"
        "- 'photo' for real-world scenes on slides (and scenes if a moving clip is unlikely) - the cover slide should be a photo.\n"
        "- 'icon' for abstract ideas - the icon must LITERALLY depict the idea (stock crash -> 'chart decreasing', "
        "job loss -> 'person leaving', money saved -> 'money bag', danger -> 'warning'); use 1-2 plain English words.\n"
        "- Never pick a visual that is only loosely related; a viewer must 'get it' in half a second.\n"
        "- 'none' ONLY for cta slides and pure big-number stat slides; every other slide/scene needs a visual.\n"
        "Don't repeat the same query. Queries in English, concrete and searchable.",
        "You are a photo editor and art director for a viral educational account.", PLAN_SCHEMA, effort="low")["items"]


def _pick(slots, out_dir):
    """Download thumbnails of candidates and let Claude look at them to choose the best one per slot."""
    tdir = out_dir / "thumbs"
    tdir.mkdir(parents=True, exist_ok=True)
    lines = []

    def thumb(args):
        si, ci, c = args
        p = tdir / f"s{si}_c{ci}.jpg"
        try:
            r = httpx.get(c["thumb"], headers=UA, timeout=20, follow_redirects=True)
            im = Image.open(__import__("io").BytesIO(r.content)).convert("RGB")
            im.thumbnail((360, 360))
            im.save(p, quality=80)
            return si, ci, str(p)
        except Exception:
            return si, ci, None

    jobs = [(si, ci, c) for si, s in enumerate(slots) for ci, c in enumerate(s["cands"][:4])]
    with ThreadPoolExecutor(8) as ex:
        got = list(ex.map(thumb, jobs))
    paths = {(si, ci): p for si, ci, p in got if p}
    for si, s in enumerate(slots):
        cs = [f"   candidate {ci}: {paths[(si, ci)]} ({c.get('title', '')[:60]})" for ci, c in enumerate(s["cands"][:4]) if (si, ci) in paths]
        what = "a VIDEO clip (these are preview frames)" if s.get("video") else "a photo"
        lines.append(f"slot {si}: needs {what} of '{s['query']}' for: {s['context'][:120]}\n" + "\n".join(cs))
    if not paths:
        return {}
    res = llm.vision_json(
        "Pick the best photo for each slot. Open every candidate image with Read. Prefer: relevant, sharp, modern, "
        "good composition, no watermarks/text overlays, no ugly or dated look, works as a social media visual. "
        "choice = -1 if none is good.\n\n" + "\n\n".join(lines),
        "You are a demanding photo editor.", PICK_SCHEMA, dirs=[MEDIA])
    return {p["slot"]: p["choice"] for p in res["picks"]}


def enrich(plan: dict, brand: dict, out_dir: Path, log=None) -> dict:
    """Fill plan.slides[i].media / plan.scenes[i].media with downloaded visuals + credits."""
    items = _plan(plan, brand)
    accent = brand.get("accent_color") or "#ffcc00"
    slots, credits = [], {}
    for it in items:
        seq = plan["slides"] if it["target"] == "slide" else plan["scenes"]
        if not (0 <= it["index"] < len(seq)) or it["kind"] == "none" or not it["query"].strip():
            continue
        if it["kind"] in ("icon", "logo"):
            cands = search_icons(it["query"], it["kind"], 6)
            if not cands and it["kind"] == "logo":
                cands = search_icons(it["query"], "icon", 6)
            path = None
            for c in cands:
                path = fetch_icon(c["id"], out_dir, None if it["kind"] == "logo" or c["id"].startswith("fluent") else accent)
                if path:
                    seq[it["index"]]["media"] = {"kind": it["kind"], "path": path, "id": c["id"], "credit": "", "license": c["license"]}
                    break
        elif it["kind"] == "video" and it["target"] == "scene":
            cands = [c for c in search_videos(it["query"], 4) if c.get("thumb")]
            if cands:
                ctx = seq[it["index"]].get("on_screen") or ""
                slots.append({"it": it, "query": it["query"], "context": ctx, "cands": cands, "video": True})
            else:
                it["kind"] = "photo"
                cands = search_photos(it["query"], 6)
                if cands:
                    slots.append({"it": it, "query": it["query"], "context": seq[it["index"]].get("on_screen") or "", "cands": cands})
        else:
            cands = search_photos(it["query"], 6)
            if cands:
                ctx = seq[it["index"]].get("heading") or seq[it["index"]].get("on_screen") or ""
                slots.append({"it": it, "query": it["query"], "context": ctx, "cands": cands})
    if slots:
        if log:
            log(f"picking best of {sum(len(s['cands'][:4]) for s in slots)} photos")
        try:
            picks = _pick(slots, out_dir)
        except Exception:
            picks = {i: 0 for i in range(len(slots))}
        for si, s in enumerate(slots):
            ch = picks.get(si, 0)
            if ch is None or ch < 0:
                continue
            order = [ch] + [k for k in range(len(s["cands"])) if k != ch]
            for k in order[:3]:
                c = s["cands"][k]
                path = fetch_video(c, out_dir) if s.get("video") else fetch_photo(c, out_dir)
                if path:
                    it = s["it"]
                    seq = plan["slides"] if it["target"] == "slide" else plan["scenes"]
                    seq[it["index"]]["media"] = {"kind": "video" if s.get("video") else "photo", "path": path, "id": c["id"],
                                                 "credit": c["credit"], "license": c["license"], "source": c["source"],
                                                 "landing": c.get("landing")}
                    credits[c["id"]] = f"{c['credit']} ({c['license']}, {c['source']})"
                    break
    plan["credits"] = list(credits.values())
    return plan


def attach(plan, target, index, kind, cand, brand, out_dir: Path):
    """Manually set a visual (from the editor's search)."""
    seq = plan["slides"] if target == "slide" else plan["scenes"]
    if kind == "photo":
        path = fetch_photo(cand, out_dir)
        media = {"kind": "photo", "path": path, "id": cand["id"], "credit": cand.get("credit", ""),
                 "license": cand.get("license", ""), "source": cand.get("source"), "landing": cand.get("landing")}
    else:
        path = fetch_icon(cand["id"], out_dir, None if kind == "logo" or cand["id"].startswith("fluent") else brand.get("accent_color"))
        media = {"kind": kind, "path": path, "id": cand["id"], "credit": "", "license": cand.get("license", "")}
    if not path:
        raise RuntimeError("Couldn't download that image - try another one")
    seq[index]["media"] = media
    if kind == "photo":
        plan.setdefault("credits", [])
        line = f"{media['credit']} ({media['license']}, {media['source']})"
        if line not in plan["credits"]:
            plan["credits"].append(line)
    return plan


# ---------------- B-roll video ----------------
def _pexels_videos(q, n):
    key = env("PEXELS_API_KEY")
    if not key:
        return []
    try:
        r = httpx.get("https://api.pexels.com/videos/search", headers={"Authorization": key}, timeout=20,
                      params={"query": q, "per_page": n, "size": "medium"})
        out = []
        for v in r.json().get("videos", []):
            files = sorted([f for f in v.get("video_files", []) if f.get("file_type") == "video/mp4" and (f.get("height") or 0) >= 720],
                           key=lambda f: abs((f.get("height") or 0) - 1920))
            if not files or (v.get("duration") or 0) < 3:
                continue
            out.append({"id": f"pxv:{v['id']}", "source": "Pexels", "url": files[0]["link"], "thumb": v.get("image"),
                        "width": files[0].get("width"), "height": files[0].get("height"), "duration": v.get("duration"),
                        "license": "Pexels License", "credit": (v.get("user") or {}).get("name", "Pexels")[:40],
                        "landing": v.get("url"), "title": q})
        return out
    except Exception:
        return []


def _wikimedia_videos(q, n):
    try:
        r = httpx.get("https://commons.wikimedia.org/w/api.php", headers=UA, timeout=25, params={
            "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
            "gsrsearch": f"{q} filetype:video", "gsrlimit": n * 2, "prop": "videoinfo|imageinfo",
            "viprop": "derivatives|size|extmetadata", "iiprop": "url", "iiurlwidth": 480})
        out = []
        for p in (r.json().get("query", {}).get("pages", {}) or {}).values():
            vi = (p.get("videoinfo") or [{}])[0]
            ii = (p.get("imageinfo") or [{}])[0]
            meta = vi.get("extmetadata", {})
            lic = (meta.get("LicenseShortName", {}) or {}).get("value", "")
            if not lic or BAD_LICENSE.search(lic) or (vi.get("height") or 0) < 480:
                continue
            ders = [d for d in vi.get("derivatives", []) if "720p" in d.get("transcodekey", "") or "480p" in d.get("transcodekey", "")]
            if not ders:
                continue
            d = sorted(ders, key=lambda d: "720p" not in d.get("transcodekey", ""))[0]
            artist = re.sub("<[^>]+>", "", (meta.get("Artist", {}) or {}).get("value", "")).strip()[:40] or "Wikimedia"
            out.append({"id": "wmv:" + str(p["pageid"]), "source": "Wikimedia Commons", "url": d["src"], "thumb": ii.get("thumburl"),
                        "width": vi.get("width"), "height": vi.get("height"), "license": lic, "credit": artist,
                        "landing": vi.get("descriptionurl") or ii.get("descriptionurl"), "title": p.get("title", "").replace("File:", "")})
        return out[:n]
    except Exception:
        return []


def search_videos(q, n=6):
    return (_pexels_videos(q, n) + _wikimedia_videos(q, n))[: n * 2]


def fetch_video(c, out_dir: Path, seconds=6.0) -> str | None:
    """Download a clip and turn it into a 1080x1920, 30 fps, all-keyframe 6 s B-roll (fast, exact seeking)."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"broll_{hashlib.md5(c['id'].encode()).hexdigest()[:10]}.mp4"
    if out.exists():
        return str(out)
    raw = out.with_suffix(".src")
    try:
        with httpx.stream("GET", c["url"], headers=UA, timeout=120, follow_redirects=True) as r:
            r.raise_for_status()
            size = 0
            with open(raw, "wb") as f:
                for chunk in r.iter_bytes(1 << 16):
                    f.write(chunk)
                    size += len(chunk)
                    if size > 120 * 1024 * 1024:
                        break
        dur = float(subprocess_run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(raw)]) or 0)
        start = max(0.0, min(dur * 0.25, dur - seconds - 0.5)) if dur > seconds + 1 else 0.0
        ok = __import__("subprocess").run([
            "ffmpeg", "-y", "-loglevel", "error", "-ss", f"{start:.2f}", "-i", str(raw), "-t", str(seconds), "-an",
            "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,format=yuv420p",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-g", "1", "-movflags", "+faststart", str(out)]).returncode == 0
        raw.unlink(missing_ok=True)
        return str(out) if ok and out.exists() else None
    except Exception:
        raw.unlink(missing_ok=True)
        return None


def subprocess_run(cmd):
    return __import__("subprocess").run(cmd, capture_output=True, text=True).stdout.strip()
