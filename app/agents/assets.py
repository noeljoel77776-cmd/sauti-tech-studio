"""Visual assets for a post: a clean screenshot of the official page/product and the article's preview image."""
import re
import threading
from pathlib import Path
import httpx
from PIL import Image

UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
_lock = threading.Lock()


def _og_image(url):
    try:
        r = httpx.get(url, headers={"User-Agent": UA}, timeout=20, follow_redirects=True)
        m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]+content=["\']([^"\']+)', r.text, re.I) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+(?:property|name)=["\'](?:og:image|twitter:image)', r.text, re.I)
        return httpx.URL(str(r.url)).join(m.group(1).replace("&amp;", "&")).__str__() if m else None
    except Exception:
        return None


def _download_image(url, out: Path):
    r = httpx.get(url, headers={"User-Agent": UA}, timeout=30, follow_redirects=True)
    r.raise_for_status()
    tmp = out.with_suffix(".tmp")
    tmp.write_bytes(r.content)
    im = Image.open(tmp).convert("RGB")
    if im.width < 400:
        tmp.unlink()
        return None
    im.thumbnail((1400, 1400))
    im.save(out, quality=90)
    tmp.unlink()
    return str(out)


def _host(url):
    m = re.match(r"https?://(?:www\.)?([^/]+)", url or "")
    return m.group(1) if m else ""


def screenshot(url, out: Path):
    """Screenshot the top of a web page (official product/source page) in a clean desktop viewport."""
    from playwright.sync_api import sync_playwright
    with _lock, sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="chrome", headless=True)
        except Exception:
            b = p.chromium.launch(headless=True)
        try:
            pg = b.new_page(viewport={"width": 1280, "height": 860}, device_scale_factor=1.5, user_agent=UA, locale="en-US")
            pg.goto(url, wait_until="domcontentloaded", timeout=30000)
            try:
                pg.wait_for_load_state("networkidle", timeout=8000)
            except Exception:
                pass
            pg.wait_for_timeout(2500)
            for txt in ("Accept all", "Accept", "I agree", "Agree", "Got it", "OK", "Allow all", "Reject all"):
                try:
                    btn = pg.get_by_role("button", name=re.compile(f"^{txt}", re.I)).first
                    if btn.is_visible(timeout=300):
                        btn.click(timeout=1000)
                        pg.wait_for_timeout(600)
                        break
                except Exception:
                    pass
            title = (pg.title() or "").lower()
            body = (pg.inner_text("body", timeout=3000) or "")[:3000].lower()
            bad = ["internal server error", "access denied", "just a moment", "verify you are human", "forbidden",
                   "not found", "403", "404", "500", "captcha", "enable javascript", "unusual traffic", "are you a robot"]
            if any(b in title for b in bad) or len(body.strip()) < 120 or any(b in body[:400] for b in bad[:9]):
                raise RuntimeError("page blocked or error page")
            pg.screenshot(path=str(out), type="jpeg", quality=88)
            return str(out)
        finally:
            b.close()


def _is_blank(path):
    from PIL import ImageStat
    im = Image.open(path).convert("L").resize((160, 110))
    st = ImageStat.Stat(im)
    hist = im.histogram()
    top = max(hist) / sum(hist)
    return st.stddev[0] < 18 or top > 0.82  # almost uniform = blank/black/mostly-empty page


def collect(topic_url: str, resource_url: str, out_dir: Path) -> dict:
    """Returns {"screenshot": path|None, "source_image": path|None, "source_name": str, "site": str}."""
    out_dir.mkdir(parents=True, exist_ok=True)
    res = {"screenshot": None, "source_image": None, "source_name": _host(topic_url), "site": _host(resource_url)}
    if topic_url and topic_url.startswith("http"):
        og = _og_image(topic_url)
        if og:
            try:
                res["source_image"] = _download_image(og, out_dir / "source.jpg")
            except Exception:
                pass
    targets = [u for u in (resource_url, topic_url) if u and u.startswith("http")]
    for target in dict.fromkeys(targets):
        try:
            shot = screenshot(target, out_dir / "screenshot.jpg")
            if shot and not _is_blank(shot):
                res["screenshot"], res["site"] = shot, _host(target)
                break
        except Exception:
            pass
    if not res["screenshot"]:
        (out_dir / "screenshot.jpg").unlink(missing_ok=True)
    if not res["source_image"] and resource_url and resource_url.startswith("http"):
        og = _og_image(resource_url)
        if og:
            try:
                res["source_image"] = _download_image(og, out_dir / "source.jpg")
                res["source_name"] = _host(resource_url)
            except Exception:
                pass
    if res["source_image"] and _is_blank(res["source_image"]):
        res["source_image"] = None
    return res
