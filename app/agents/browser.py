"""Browser-session publisher: post to Instagram + TikTok through a real Chrome window, no developer app/API token.
The user logs in once per platform/brand (connect); the session lives in a persistent Chrome profile under
DATA/browser/<brand>-<platform>. All functions are synchronous and serialised by one module lock, so call them
from a worker thread (not from inside an asyncio event loop)."""
import json
import random
import re
import shutil
import sqlite3
import tempfile
import threading
import time
from pathlib import Path
from ..config import DATA

HEADLESS = False                 # posting in a visible window is far less likely to trip bot detection
LOGIN_TIMEOUT = 600              # seconds the user gets to log in during connect()
UPLOAD_TIMEOUT = 300_000         # ms: a 40 MB video can take a while to upload + process
VIEWPORT = {"width": 1280, "height": 900}
BROWSER_DIR = DATA / "browser"
IG_APP_ID = "936619743392459"   # public web-app id instagram.com sends with its own API calls

# instagram.com/accounts/login/ answers HTTP 429 to cookie-less visits; the home page shows the same login form
LOGIN_URL = {"instagram": "https://www.instagram.com/",
             "tiktok": "https://www.tiktok.com/login"}
AUTH_COOKIES = {"instagram": ("sessionid",), "tiktok": ("sessionid", "sid_tt")}
COOKIE_HOST = {"instagram": "instagram.com", "tiktok": "tiktok.com"}

_lock = threading.Lock()


# ---------------- helpers ----------------

def _platform(p: str) -> str:
    p = (p or "").strip().lower()
    p = {"ig": "instagram", "insta": "instagram", "tt": "tiktok"}.get(p, p)
    if p not in LOGIN_URL:
        raise ValueError(f"unknown platform '{p}' (use instagram or tiktok)")
    return p


def _slug(s: str) -> str:
    return re.sub(r"[^a-z0-9_-]+", "-", (s or "default").lower()).strip("-") or "default"


def profile_dir(platform: str, brand_slug: str = "default") -> Path:
    return BROWSER_DIR / f"{_slug(brand_slug)}-{_platform(platform)}"


def _meta_path(platform, brand_slug) -> Path:
    return profile_dir(platform, brand_slug) / "sauti_meta.json"


def _save_meta(platform, brand_slug, **kw):
    p = _meta_path(platform, brand_slug)
    try:
        meta = json.loads(p.read_text()) if p.exists() else {}
    except Exception:
        meta = {}
    meta.update(kw)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(meta))


def _load_meta(platform, brand_slug) -> dict:
    try:
        return json.loads(_meta_path(platform, brand_slug).read_text())
    except Exception:
        return {}


def _pause(a=0.6, b=1.6):
    time.sleep(random.uniform(a, b))


def _acquire():
    if not _lock.acquire(timeout=LOGIN_TIMEOUT + 300):
        raise RuntimeError("browser is busy with another task; try again in a few minutes")


def logged_in(platform: str, cookies: list[dict]) -> bool:
    """True if the cookie list (Playwright context.cookies() format) holds a live auth cookie for the platform."""
    platform = _platform(platform)
    now = time.time()
    for c in cookies:
        if c.get("name") in AUTH_COOKIES[platform] and COOKIE_HOST[platform] in c.get("domain", "") \
                and c.get("value") and (c.get("expires", -1) in (-1, None) or c["expires"] <= 0 or c["expires"] > now):
            return True
    return False


def _cookie(cookies, name, host):
    for c in cookies:
        if c.get("name") == name and host in c.get("domain", ""):
            return c.get("value")
    return None


class _Session:
    """Context manager: Playwright + persistent Chrome profile (falls back to bundled Chromium)."""

    def __init__(self, platform, brand_slug, headless):
        self.platform, self.brand, self.headless = platform, brand_slug, headless
        self.pw = self.ctx = None

    def __enter__(self):
        from playwright.sync_api import sync_playwright
        udd = profile_dir(self.platform, self.brand)
        udd.mkdir(parents=True, exist_ok=True)
        self.pw = sync_playwright().start()
        kw = dict(user_data_dir=str(udd), headless=self.headless, viewport=VIEWPORT, locale="en-US",
                  args=["--disable-blink-features=AutomationControlled", "--no-first-run",
                        "--no-default-browser-check", f"--window-size={VIEWPORT['width']},{VIEWPORT['height'] + 120}"],
                  ignore_default_args=["--enable-automation"])
        try:
            self.ctx = self.pw.chromium.launch_persistent_context(channel="chrome", **kw)
        except Exception as e_chrome:
            try:
                self.ctx = self.pw.chromium.launch_persistent_context(**kw)
            except Exception as e_bundled:
                self.pw.stop()
                raise RuntimeError(f"could not start Chrome ({e_chrome}); bundled Chromium also failed ({e_bundled}). "
                                   "Install Google Chrome or run: playwright install chromium") from None
        self.ctx.set_default_timeout(30_000)
        if self.headless:   # headless Chrome advertises "HeadlessChrome" (Instagram rejects it): mask it
            try:
                ua = self.ctx.pages[0].evaluate("navigator.userAgent") if self.ctx.pages else ""
                if "Headless" in ua:
                    ua = ua.replace("HeadlessChrome", "Chrome")
                    self.ctx.set_extra_http_headers({"User-Agent": ua})
                    self.ctx.add_init_script(
                        "Object.defineProperty(navigator,'userAgent',{get:()=>%s});" % json.dumps(ua))
            except Exception:
                pass
        return self

    def page(self):
        return self.ctx.pages[0] if self.ctx.pages else self.ctx.new_page()

    def __exit__(self, *exc):
        for fn in (lambda: self.ctx and self.ctx.close(), lambda: self.pw and self.pw.stop()):
            try:
                fn()
            except Exception:
                pass
        return False


def _click_first(page, locators, timeout=4000) -> bool:
    """Click the first visible locator from a list of fallbacks. Returns True if something was clicked."""
    deadline = time.time() + timeout / 1000
    while True:
        for loc in locators:
            try:
                el = loc.first
                if el.is_visible():
                    el.click()
                    return True
            except Exception:
                continue
        if time.time() > deadline:
            return False
        time.sleep(0.4)


def _dismiss(page, rounds=2):
    """Close common interruptions: notifications prompt, save-login prompt, cookie banners, TikTok tours."""
    names = ["Not Now", "Not now", "Allow all cookies", "Decline optional cookies", "Allow all", "Got it"]
    for _ in range(rounds):
        hit = False
        for n in names:
            try:
                b = page.get_by_role("button", name=n, exact=True).first
                if b.is_visible():
                    b.click()
                    hit = True
                    _pause(0.4, 0.9)
            except Exception:
                pass
        if not hit:
            break


def _type_human(page, text):
    """Type like a person: chunks with short random key delays. Emoji/non-ASCII go through insertText."""
    for chunk in re.findall(r"\S+\s*|\s+", text):
        page.keyboard.type(chunk, delay=random.randint(8, 28))
        if random.random() < 0.08:
            time.sleep(random.uniform(0.15, 0.5))


def _fail(page, platform, step, err):
    shot = BROWSER_DIR / f"last_error_{platform}.png"
    try:
        BROWSER_DIR.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(shot))
        where = f" (screenshot: {shot})"
    except Exception:
        where = ""
    name = "Instagram" if platform == "instagram" else "TikTok"
    raise RuntimeError(f"{name} browser post failed at '{step}': {str(err).splitlines()[0][:300]}{where}") from None


# ---------------- connect / status / disconnect ----------------

def _username(platform, ctx, page):
    cookies = ctx.cookies()
    try:
        if platform == "instagram":
            uid = _cookie(cookies, "ds_user_id", "instagram.com")
            if not uid:
                return None
            r = ctx.request.get(f"https://www.instagram.com/api/v1/users/{uid}/info/",
                                headers={"X-IG-App-ID": IG_APP_ID, "X-Requested-With": "XMLHttpRequest"}, timeout=15_000)
            if r.ok:
                return r.json().get("user", {}).get("username") or uid
            return uid
        r = ctx.request.get("https://www.tiktok.com/passport/web/account/info/?aid=1988", timeout=15_000)
        if r.ok:
            name = (r.json().get("data") or {}).get("username")
            if name:
                return name
        page.goto("https://www.tiktok.com/profile", wait_until="domcontentloaded", timeout=30_000)
        page.wait_for_url(re.compile(r"/@[^/?]+"), timeout=15_000)
        m = re.search(r"/@([^/?]+)", page.url)
        return m.group(1) if m else None
    except Exception:
        return None


def connect(platform: str, brand_slug: str = "default") -> dict:
    """Open a visible Chrome window on the login page and wait (≤10 min) until the user has logged in."""
    platform = _platform(platform)
    _acquire()
    try:
        with _Session(platform, brand_slug, headless=False) as s:
            page = s.page()
            page.goto(LOGIN_URL[platform], wait_until="domcontentloaded", timeout=60_000)
            _pause()
            _dismiss(page)
            t0 = time.time()
            while not logged_in(platform, s.ctx.cookies()):
                if time.time() - t0 > LOGIN_TIMEOUT:
                    return {"ok": False, "error": "timed out waiting for login (10 min)"}
                if not s.ctx.pages:
                    return {"ok": False, "error": "login window was closed before logging in"}
                time.sleep(2)
            time.sleep(3)   # let the site finish its post-login redirects / cookie writes
            page = s.page()
            _dismiss(page)
            user = _username(platform, s.ctx, page)
            _save_meta(platform, brand_slug, username=user, connected_at=time.time())
            return {"ok": True, "username": user}
    except Exception as e:
        return {"ok": False, "error": str(e).splitlines()[0][:300]}
    finally:
        _lock.release()


def _profile_cookie_names(platform, brand_slug) -> set:
    """Read auth cookie names straight from the profile's Cookies SQLite (names are not encrypted).
    Works without launching Chrome and while another browser task is running (reads a temp copy)."""
    udd = profile_dir(platform, brand_slug)
    names = set()
    for f in (udd / "Default" / "Network" / "Cookies", udd / "Default" / "Cookies"):
        if not f.exists():
            continue
        with tempfile.TemporaryDirectory() as td:
            tmp = Path(td) / "c.db"
            shutil.copy2(f, tmp)
            con = sqlite3.connect(tmp)
            try:
                # expires_utc: microseconds since 1601-01-01; 0 = session cookie
                now_chrome = int((time.time() + 11644473600) * 1_000_000)
                rows = con.execute("SELECT name FROM cookies WHERE host_key LIKE ? AND (expires_utc=0 OR expires_utc>?)",
                                   (f"%{COOKIE_HOST[platform]}", now_chrome)).fetchall()
                names |= {r[0] for r in rows}
            finally:
                con.close()
    return names


def status(platform: str, brand_slug: str = "default") -> dict:
    """Fast offline check of the saved session (no browser launch). Does not detect server-side logouts."""
    platform = _platform(platform)
    try:
        ok = bool(_profile_cookie_names(platform, brand_slug) & set(AUTH_COOKIES[platform]))
    except Exception:
        ok = False
    return {"connected": ok, "username": _load_meta(platform, brand_slug).get("username") if ok else None}


def disconnect(platform: str, brand_slug: str = "default") -> dict:
    """Forget the session: delete that platform/brand Chrome profile."""
    platform = _platform(platform)
    _acquire()
    try:
        shutil.rmtree(profile_dir(platform, brand_slug), ignore_errors=True)
        return {"ok": True}
    finally:
        _lock.release()


def _require_session(platform, ctx, page):
    if not logged_in(platform, ctx.cookies()):
        raise RuntimeError("not logged in - connect the account first")
    if re.search(r"/(accounts/)?login/?$", page.url.split("?")[0]):
        raise RuntimeError("session expired - reconnect the account")


# ---------------- Instagram ----------------

def _ig_dialog_button(page, name):
    d = page.get_by_role("dialog")
    return [d.get_by_role("button", name=name, exact=True), page.get_by_role("button", name=name, exact=True),
            page.locator(f"div[role=button]:text-is('{name}')"), page.get_by_text(name, exact=True)]


def post_instagram(image_paths: list[str] | None, video_path: str | None, caption: str,
                   brand_slug: str = "default", dry_run: bool = False) -> str:
    """Create a post on instagram.com: carousel (2-10 images) / single image, OR one video (shared as a Reel)."""
    images = [str(Path(p).resolve()) for p in (image_paths or [])][:10]
    if bool(images) == bool(video_path):
        raise ValueError("pass either image_paths or video_path (call twice to post both)")
    files = images or [str(Path(video_path).resolve())]
    for f in files:
        if not Path(f).is_file():
            raise ValueError(f"file not found: {f}")
    caption = (caption or "")[:2200]
    _acquire()
    step = "launch"
    try:
        with _Session("instagram", brand_slug, headless=HEADLESS) as s:
            page = s.page()
            try:
                step = "open instagram"
                page.goto("https://www.instagram.com/", wait_until="domcontentloaded", timeout=60_000)
                _pause(2, 3.5)
                _require_session("instagram", s.ctx, page)
                _dismiss(page)

                step = "click Create"
                if not _click_first(page, [page.get_by_role("link", name="New post"),
                                           page.locator("svg[aria-label='New post']"),
                                           page.get_by_role("link", name="Create"),
                                           page.get_by_text("Create", exact=True)], timeout=15_000):
                    raise RuntimeError("Create / New post button not found")
                _pause()
                # newer UI opens a small menu (Post / Live video / Ad) before the dialog
                _click_first(page, [page.locator("svg[aria-label='Post']"),
                                    page.get_by_role("link", name="Post", exact=True),
                                    page.get_by_text("Post", exact=True)], timeout=2500)

                step = "upload files"
                page.get_by_text(re.compile(r"Select from computer|Drag photos and videos here", re.I)).first \
                    .wait_for(timeout=20_000)
                _pause(0.5, 1.2)
                inp = page.locator("div[role=dialog] input[type=file], form input[type=file]")
                if inp.count() == 0:
                    inp = page.locator("input[type=file]")
                try:
                    inp.last.set_input_files(files, timeout=15_000)
                except Exception:
                    with page.expect_file_chooser(timeout=15_000) as fc:
                        page.get_by_role("button", name="Select from computer").first.click()
                    fc.value.set_files(files)
                _pause(2, 3)
                # "Video posts are now shared as reels" notice
                _click_first(page, [page.get_by_role("button", name="OK", exact=True)], timeout=3000)

                step = "crop"
                page.get_by_role("button", name="Next", exact=True).first.wait_for(timeout=UPLOAD_TIMEOUT)
                if _click_first(page, [page.locator("svg[aria-label='Select crop']"),
                                       page.get_by_role("button", name="Select crop")], timeout=3000):
                    _pause(0.5, 1)
                    _click_first(page, [page.get_by_text("Original", exact=True),
                                        page.locator("svg[aria-label='Photo outline icon']")], timeout=3000)
                    _pause(0.5, 1)

                step = "next (crop -> edit)"
                if not _click_first(page, _ig_dialog_button(page, "Next"), timeout=20_000):
                    raise RuntimeError("Next button not found")
                _pause(1.2, 2.2)
                step = "next (edit -> caption)"
                if not _click_first(page, _ig_dialog_button(page, "Next"), timeout=60_000):
                    raise RuntimeError("second Next button not found")
                _pause(1.2, 2.2)

                step = "caption"
                box = None
                for loc in (page.locator("div[aria-label='Write a caption...'][contenteditable=true]"),
                            page.get_by_role("textbox", name=re.compile(r"Write a caption", re.I)),
                            page.locator("div[role=dialog] div[contenteditable=true]"),
                            page.locator("textarea[aria-label*='caption' i]")):
                    try:
                        loc.first.wait_for(state="visible", timeout=8000)
                        box = loc.first
                        break
                    except Exception:
                        continue
                if box is None:
                    raise RuntimeError("caption box not found")
                box.click()
                _pause(0.4, 0.9)
                if caption:
                    _type_human(page, caption)
                _pause(1, 2)

                share = _ig_dialog_button(page, "Share")
                if dry_run:
                    step = "dry-run check"
                    if not any(_visible(l) for l in share):
                        raise RuntimeError("Share button not found")
                    return "dry-run-ok"

                step = "share"
                if not _click_first(page, share, timeout=15_000):
                    raise RuntimeError("Share button not found")
                step = "wait for confirmation"
                page.get_by_text(re.compile(r"(post|reel) (has been )?shared|your (post|reel) has been shared",
                                            re.I)).first.wait_for(timeout=UPLOAD_TIMEOUT)
                _pause(1.5, 2.5)
                return f"posted {'reel' if video_path else ('carousel' if len(files) > 1 else 'photo')} to Instagram"
            except Exception as e:
                _fail(page, "instagram", step, e)
    finally:
        _lock.release()


def _visible(loc) -> bool:
    try:
        return loc.first.is_visible()
    except Exception:
        return False


# ---------------- TikTok ----------------

TT_UPLOAD = "https://www.tiktok.com/tiktokstudio/upload?from=webapp"


def post_tiktok(video_path: str, caption: str, brand_slug: str = "default", dry_run: bool = False) -> str:
    """Upload one video through TikTok Studio in the browser and publish it with the given caption."""
    video = Path(video_path).resolve()
    if not video.is_file():
        raise ValueError(f"file not found: {video}")
    caption = (caption or "")[:4000]
    _acquire()
    step = "launch"
    try:
        with _Session("tiktok", brand_slug, headless=HEADLESS) as s:
            page = s.page()
            try:
                step = "open TikTok Studio"
                page.goto(TT_UPLOAD, wait_until="domcontentloaded", timeout=60_000)
                _pause(2.5, 4)
                _require_session("tiktok", s.ctx, page)
                _dismiss(page)

                step = "upload file"
                inp = page.locator("input[type=file][accept*='video'], input[type=file]")
                inp.first.wait_for(state="attached", timeout=45_000)
                _pause(0.6, 1.4)
                inp.first.set_input_files(str(video), timeout=30_000)

                step = "wait for upload"
                editor = page.locator("div.public-DraftEditor-content[contenteditable=true], "
                                      "div[contenteditable=true][role=combobox], div[contenteditable=true]").first
                editor.wait_for(state="visible", timeout=UPLOAD_TIMEOUT)
                _pause(1, 2)
                _dismiss(page)   # first-run tours / "Got it"

                step = "caption"
                editor.click()
                _pause(0.3, 0.7)
                page.keyboard.press("Meta+A" if _is_mac() else "Control+A")
                page.keyboard.press("Backspace")
                _pause(0.4, 0.9)
                if caption:
                    _type_human(page, caption)
                    _pause(0.6, 1.2)
                got = (editor.inner_text() or "").strip()
                head = caption.strip().split("\n")[0][:25]
                if head and head not in got:
                    raise RuntimeError(f"caption did not stick (editor shows: {got[:80]!r})")

                step = "wait for processing"
                post_btn = None
                for loc in (page.locator("button[data-e2e=post_video_button]"),
                            page.get_by_role("button", name="Post", exact=True),
                            page.locator("button:has-text('Post'):not(:has-text('Posts'))")):
                    if loc.count():
                        post_btn = loc.first
                        break
                if post_btn is None:
                    raise RuntimeError("Post button not found")
                t0 = time.time()
                while True:   # button stays disabled until the upload finishes
                    dis = post_btn.get_attribute("disabled") is not None or \
                        (post_btn.get_attribute("aria-disabled") or "").lower() == "true" or \
                        (post_btn.get_attribute("data-disabled") or "").lower() == "true"
                    if not dis:
                        break
                    if time.time() - t0 > UPLOAD_TIMEOUT / 1000:
                        raise RuntimeError("upload/processing did not finish in time")
                    time.sleep(2)
                # also wait for an explicit "Uploaded" marker when TikTok shows one
                try:
                    page.get_by_text(re.compile(r"^Uploaded", re.I)).first.wait_for(timeout=20_000)
                except Exception:
                    pass
                _pause(1.5, 3)

                if dry_run:
                    return "dry-run-ok"

                step = "post"
                post_btn.scroll_into_view_if_needed()
                _pause(0.4, 0.9)
                post_btn.click()
                _pause(1.5, 2.5)
                # optional confirmations ("Continue to post?", content-check prompts)
                _click_first(page, [page.get_by_role("button", name="Post now", exact=True),
                                    page.get_by_role("button", name="Continue", exact=True)], timeout=4000)

                step = "wait for confirmation"
                t0 = time.time()
                while time.time() - t0 < UPLOAD_TIMEOUT / 1000:
                    if "/tiktokstudio/content" in page.url or "/tiktokstudio/upload" not in page.url:
                        break
                    if _visible(page.get_by_text(re.compile(
                            r"(video|post) (has been )?(published|uploaded|posted)|Manage your posts", re.I))):
                        break
                    time.sleep(2)
                else:
                    raise RuntimeError("no publish confirmation from TikTok")
                _pause(1.5, 2.5)
                return "posted video to TikTok"
            except Exception as e:
                _fail(page, "tiktok", step, e)
    finally:
        _lock.release()


def _is_mac():
    import sys
    return sys.platform == "darwin"
