"""Designer: Instagram carousel (1080x1350). Styles: bold | clean | news.
Slide layouts: cover, point, stat, steps, compare, warning, quote, image, cta. Uses real screenshots / news images."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from .design import (Theme, gradient, decorate, fit_text, draw_lines, emoji_img, font, pill,
                     FONT_BOLD, FONT_SEMI, FONT_REG)

W, H = 1080, 1350
M = 84
STYLES = ["bold", "clean", "news"]
RED = (232, 72, 72)
SYM = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"


def _palette(t: Theme):
    if t.carousel_style == "clean":
        return dict(bg=lambda i: Image.new("RGB", (W, H), t.light), title=t.dark, head=t.primary, body=(45, 52, 70),
                    muted=(115, 122, 140), card=(255, 255, 255), card_ink=t.dark, line=(225, 230, 240))
    if t.carousel_style == "news":
        return dict(bg=lambda i: Image.new("RGB", (W, H), (13, 15, 21)), title=t.white, head=t.accent, body=(222, 226, 234),
                    muted=(150, 156, 168), card=(28, 31, 40), card_ink=t.white, line=(48, 52, 64))
    return dict(bg=lambda i: decorate(gradient(W, H, t.primary, t.dark), i, t.accent), title=t.white, head=t.accent,
                body=(240, 244, 252), muted=(200, 210, 232), card=(255, 255, 255, 30), card_ink=t.white, line=(255, 255, 255, 50))


def cover_crop(im, w, h):
    return ImageOps.fit(im.convert("RGB"), (w, h), Image.LANCZOS, centering=(0.5, 0.35))


def _shadow_card(base, box, radius=34, blur=28, alpha=110):
    x0, y0, x1, y1 = map(int, box)
    sh = Image.new("RGBA", base.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle((x0, y0 + 16, x1, y1 + 16), radius, fill=(0, 0, 0, alpha))
    sh = sh.filter(ImageFilter.GaussianBlur(blur))
    base.paste(sh, (0, 0), sh)


def paste_rounded(base, im, xy, radius=28):
    mask = Image.new("L", im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, im.width, im.height), radius, fill=255)
    base.paste(im, xy, mask)


def browser_card(base, shot_path, box, site, t: Theme):
    """Screenshot inside a browser-window card with shadow."""
    x0, y0, x1, y1 = box = tuple(map(int, box))
    w, h = x1 - x0, y1 - y0
    _shadow_card(base, box)
    card = Image.new("RGB", (w, h), (255, 255, 255))
    d = ImageDraw.Draw(card)
    d.rectangle((0, 0, w, 64), fill=(238, 240, 245))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse((24 + i * 30, 23, 42 + i * 30, 41), fill=c)
    d.rounded_rectangle((130, 14, w - 30, 50), 18, fill=(255, 255, 255))
    d.text((150, 32), (site or "")[:40], font=font(FONT_SEMI, 24), fill=(90, 96, 110), anchor="lm")
    shot = ImageOps.fit(Image.open(shot_path).convert("RGB"), (w, h - 64), Image.LANCZOS, centering=(0.5, 0.0))
    card.paste(shot, (0, 64))
    paste_rounded(base, card, (x0, y0), 30)


def photo_card(base, img_path, box, credit, t: Theme):
    x0, y0, x1, y1 = box = tuple(map(int, box))
    _shadow_card(base, box)
    im = cover_crop(Image.open(img_path), x1 - x0, y1 - y0)
    paste_rounded(base, im, (x0, y0), 30)
    if credit:
        d = ImageDraw.Draw(base, "RGBA")
        f = font(FONT_SEMI, 22)
        tw = d.textlength(f"Picha: {credit}", font=f)
        d.rounded_rectangle((x1 - tw - 40, y1 - 52, x1 - 14, y1 - 14), 14, fill=(0, 0, 0, 150))
        d.text((x1 - 27, y1 - 33), f"Picha: {credit}", font=f, fill=(255, 255, 255), anchor="rm")


def _m(s, kinds):
    m = s.get("media") or {}
    return m if m.get("kind") in kinds and m.get("path") and Path(m["path"]).exists() else None


def icon_or_emoji(s, size):
    m = _m(s, ("icon", "logo"))
    if m:
        try:
            im = Image.open(m["path"]).convert("RGBA")
            im.thumbnail((size, size), Image.LANCZOS)
            return im
        except Exception:
            pass
    return emoji_img(s.get("emoji"), size)


def _asset(s, assets):
    m = _m(s, ("photo",))
    if m:
        assets["_credit"] = m.get("credit")
        return "photo", m["path"]
    v = s.get("visual", "none")
    if v == "screenshot" and assets.get("screenshot"):
        return "screenshot", assets["screenshot"]
    if v == "source_image" and assets.get("source_image"):
        return "source_image", assets["source_image"]
    if v != "none":  # asked for a visual but that one is missing -> use whichever exists
        for k in ("source_image", "screenshot"):
            if assets.get(k):
                return k, assets[k]
    return None, None


def _visual(base, kind, path, box, assets, t):
    if kind == "screenshot":
        browser_card(base, path, box, assets.get("site"), t)
    elif kind == "photo":
        photo_card(base, path, box, assets.get("_credit"), t)
    else:
        photo_card(base, path, box, assets.get("source_name"), t)


def _frame(img, d, t, P, i, n):
    logo = t.logo_img(60)
    if logo:
        img.paste(logo, (M, 62), logo)
    else:
        pill(d, (M, 66), t.name[:22], font(FONT_BOLD, 28), t.dark, t.accent)
    # progress dots
    dots_w = n * 22
    x = W - M - dots_w
    for k in range(n):
        d.rounded_rectangle((x + k * 22, 84, x + k * 22 + (16 if k != i else 16), 92), 4,
                            fill=t.accent if k == i else (P["muted"] if t.carousel_style != "bold" else (255, 255, 255, 90)))
    d.text((M, H - 74), t.handle, font=font(FONT_SEMI, 30), fill=P["muted"])
    if i < n - 1:
        d.text((W - M, H - 74), "SWIPE  →", font=font(FONT_BOLD, 30), fill=P["head"], anchor="ra")
    if t.carousel_style == "news":
        d.rectangle((0, 0, W, 12), fill=t.accent)
    if t.carousel_style == "clean":
        d.rectangle((0, 0, 18, H), fill=t.primary)


def render(plan: dict, out_dir: Path, theme: Theme, assets: dict | None = None) -> list[str]:
    assets = assets or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("slide_*.jpg"):
        old.unlink()
    t, P = theme, _palette(theme)
    slides = plan["slides"]
    n = len(slides)
    paths = []
    for i, s in enumerate(slides):
        typ = s.get("type") or ("cover" if i == 0 else "cta" if i == n - 1 else "point")
        if i == 0:
            typ = "cover"
        img = P["bg"](i).convert("RGB")
        d = ImageDraw.Draw(img, "RGBA")
        kind, apath = _asset(s, assets) if typ in ("cover", "image") else (None, None)
        if typ == "cover" and kind is None and i == 0:
            kind, apath = _asset({"visual": "source_image"}, assets)
        cw = W - 2 * M
        if typ == "cover":
            if kind:
                # full-bleed image top, title below
                hero = cover_crop(Image.open(apath), W, 760) if kind in ("source_image", "photo") else None
                if hero:
                    img.paste(hero, (0, 0))
                    fade = Image.new("RGBA", (W, 760), (0, 0, 0, 0))
                    fd = ImageDraw.Draw(fade)
                    base_col = P["bg"](0).getpixel((W // 2, 900))[:3]
                    for y in range(380, 760):
                        fd.line((0, y, W, y), fill=base_col + (int(255 * ((y - 380) / 380) ** 1.4),))
                    img.paste(fade, (0, 0), fade)
                    cred = assets.get("_credit") if kind == "photo" else assets.get("source_name")
                    if cred:
                        d.text((W - M, 700), f"Picha: {cred}", font=font(FONT_SEMI, 22),
                               fill=(255, 255, 255, 200), anchor="ra")
                    y0 = 760
                else:
                    browser_card(img, apath, (M, 170, W - M, 700), assets.get("site"), t)
                    y0 = 750
                f, lines, size = fit_text(d, (plan.get("title_sw") or s["heading"]).upper(), FONT_BOLD, cw, 300, start=104, minimum=56)
                y = draw_lines(d, (M, y0), lines, f, size, fill=P["title"], spacing=1.05)
                f2, l2, s2 = fit_text(d, plan.get("hook_sw") or s["body"], FONT_SEMI, cw - 20, 150, start=46, minimum=30)
                draw_lines(d, (M + 10, y + 34), l2, f2, s2, fill=t.dark, highlight=t.accent, spacing=1.4)
            else:
                em = icon_or_emoji(s, 190)
                if em:
                    img.paste(em, mask=em, box=(M, 210))
                f, lines, size = fit_text(d, (plan.get("title_sw") or s["heading"]).upper(), FONT_BOLD, cw, 520, start=124, minimum=60)
                y = draw_lines(d, (M, 450), lines, f, size, fill=P["title"], spacing=1.05)
                f2, l2, s2 = fit_text(d, plan.get("hook_sw") or s["body"], FONT_SEMI, cw - 20, 240, start=54, minimum=32)
                draw_lines(d, (M + 10, y + 44), l2, f2, s2, fill=t.dark, highlight=t.accent, spacing=1.4)
        elif typ == "stat":
            ic = _m(s, ("icon", "logo"))
            if ic:
                em = icon_or_emoji(s, 120)
                img.paste(em, mask=em, box=(W - M - em.width, 150))
            sf, sl, ss = fit_text(d, s.get("stat") or "!", FONT_BOLD, cw, 360, start=330, minimum=120, spacing=1.0)
            y = draw_lines(d, (M, 230), sl, sf, ss, fill=t.accent, spacing=1.0)
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 220, start=78, minimum=44)
            y = draw_lines(d, (M, y + 40), hl, hf, hs, fill=P["title"], spacing=1.08)
            if s.get("body"):
                bf, bl, bs = fit_text(d, s["body"], FONT_REG, cw, 300, start=48, minimum=32)
                draw_lines(d, (M, y + 40), bl, bf, bs, fill=P["body"], spacing=1.32)
        elif typ in ("steps", "warning"):
            warn = typ == "warning"
            y = 200
            em = icon_or_emoji(s if (s.get("media") or s.get("emoji")) else {"emoji": "⚠️" if warn else ""}, 110)
            if em:
                img.paste(em, mask=em, box=(M, y))
                y += 140
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 230, start=84, minimum=46)
            y = draw_lines(d, (M, y), hl, hf, hs, fill=RED if warn and t.carousel_style == "clean" else P["head"], spacing=1.06) + 40
            items = [x for x in (s.get("items") or []) if x][:4] or ([s["body"]] if s.get("body") else [])
            room = (H - 170 - y) / max(len(items), 1)
            for k, it in enumerate(items):
                box = (M, y, W - M, y + room - 22)
                d.rounded_rectangle(box, 26, fill=P["card"] if t.carousel_style != "bold" else (255, 255, 255, 28),
                                    outline=P["line"], width=2)
                cx, cy = M + 62, (box[1] + box[3]) / 2
                d.ellipse((cx - 36, cy - 36, cx + 36, cy + 36), fill=RED if warn else t.accent)
                d.text((cx, cy), "✕" if warn else str(k + 1), font=font(SYM if warn else FONT_BOLD, 40),
                       fill=(255, 255, 255) if warn else t.dark, anchor="mm")
                f, ls, sz = fit_text(d, it, FONT_SEMI, cw - 170, room - 60, start=46, minimum=28)
                th = len(ls) * sz * 1.2
                draw_lines(d, (M + 130, cy - th / 2), ls, f, sz, fill=P["card_ink"] if t.carousel_style != "bold" else t.white, spacing=1.2)
                y += room
        elif typ == "compare":
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 220, start=84, minimum=46)
            y = draw_lines(d, (M, 200), hl, hf, hs, fill=P["head"], spacing=1.06) + 50
            colw = (cw - 30) / 2
            for k, (tt, body, good) in enumerate([(s.get("left_title") or "Kabla", s.get("left") or "", False),
                                                  (s.get("right_title") or "Sasa", s.get("right") or "", True)]):
                x0 = M + k * (colw + 30)
                box = (x0, y, x0 + colw, H - 170)
                d.rounded_rectangle(box, 30, fill=(t.accent if good else (P["card"] if t.carousel_style != "bold" else (255, 255, 255, 26))),
                                    outline=None if good else P["line"], width=2)
                ink = t.dark if good else (P["card_ink"] if t.carousel_style != "bold" else t.white)
                d.text((x0 + 34, y + 40), "✓" if good else "✕", font=font(SYM, 46), fill=ink)
                tf, tl, ts = fit_text(d, tt, FONT_BOLD, colw - 120, 110, start=42, minimum=28)
                draw_lines(d, (x0 + 90, y + 42), tl, tf, ts, fill=ink, spacing=1.1)
                f, ls, sz = fit_text(d, body, FONT_SEMI, colw - 68, box[3] - y - 170, start=48, minimum=28)
                draw_lines(d, (x0 + 34, y + 130), ls, f, sz, fill=ink, spacing=1.3)
        elif typ == "versus":
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 220, start=84, minimum=46)
            y = draw_lines(d, (M, 200), hl, hf, hs, fill=P["head"], spacing=1.06) + 50
            colw = (cw - 30) / 2
            for k, (tt, body) in enumerate([(s.get("left_title") or "A", s.get("left") or ""),
                                            (s.get("right_title") or "B", s.get("right") or "")]):
                x0 = M + k * (colw + 30)
                box = (x0, y, x0 + colw, H - 170)
                d.rounded_rectangle(box, 30, fill=P["card"] if t.carousel_style != "bold" else (255, 255, 255, 26),
                                    outline=t.accent if k == 0 else P["line"], width=4 if k == 0 else 2)
                ink = P["card_ink"] if t.carousel_style != "bold" else t.white
                tf, tl, ts = fit_text(d, tt, FONT_BOLD, colw - 68, 120, start=52, minimum=30)
                yy = draw_lines(d, (x0 + 34, y + 40), tl, tf, ts, fill=t.accent if t.carousel_style != "clean" else t.primary, spacing=1.1)
                f, ls, sz = fit_text(d, body, FONT_SEMI, colw - 68, box[3] - yy - 60, start=46, minimum=28)
                draw_lines(d, (x0 + 34, yy + 24), ls, f, sz, fill=ink, spacing=1.3)
            cx, cy = W / 2, y
            d.ellipse((cx - 46, cy - 46, cx + 46, cy + 46), fill=t.accent, outline=t.dark, width=6)
            d.text((cx, cy), "VS", font=font(FONT_BOLD, 36), fill=t.dark, anchor="mm")
        elif typ == "quote":
            d.text((M - 10, 170), "“", font=font(FONT_BOLD, 300), fill=t.accent)
            qf, ql, qs = fit_text(d, s.get("body") or s["heading"], FONT_BOLD, cw, 640, start=82, minimum=44)
            y = draw_lines(d, (M, 470), ql, qf, qs, fill=P["title"], spacing=1.18)
            if s.get("body"):
                d.text((M, y + 40), "— " + s["heading"], font=font(FONT_SEMI, 40), fill=P["head"])
        elif typ == "image" and kind:
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 200, start=80, minimum=44)
            y = draw_lines(d, (M, 180), hl, hf, hs, fill=P["head"], spacing=1.06) + 30
            _visual(img, kind, apath, (M, y, W - M, y + 640), assets, t)
            d = ImageDraw.Draw(img, "RGBA")
            if s.get("body"):
                bf, bl, bs = fit_text(d, s["body"], FONT_REG, cw, H - (y + 680) - 120, start=46, minimum=30)
                draw_lines(d, (M, y + 690), bl, bf, bs, fill=P["body"], spacing=1.3)
        elif typ == "cta":
            em = icon_or_emoji(s if (s.get("media") or s.get("emoji")) else {"emoji": "📩"}, 130)
            y = 210
            if em:
                img.paste(em, mask=em, box=(M, y))
                y += 170
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 260, start=88, minimum=48)
            y = draw_lines(d, (M, y), hl, hf, hs, fill=P["head"], spacing=1.06)
            if s.get("body"):
                bf, bl, bs = fit_text(d, s["body"], FONT_REG, cw, 200, start=46, minimum=30)
                y = draw_lines(d, (M, y + 26), bl, bf, bs, fill=P["body"], spacing=1.3)
            box = (M, y + 50, W - M, y + 230)
            _shadow_card(img, box, 36, 20, 90)
            d = ImageDraw.Draw(img, "RGBA")
            d.rounded_rectangle(box, 36, fill=t.accent)
            d.text((W / 2, box[1] + 62), "COMMENT", font=font(FONT_SEMI, 34), fill=t.dark, anchor="mm")
            d.text((W / 2, box[1] + 122), f"“{plan['cta_keyword'].upper()}”", font=font(FONT_BOLD, 76), fill=t.dark, anchor="mm")
            row = ["🔖 SAVE", "📤 SHARE", "➕ FOLLOW"]
            for k, lab in enumerate(row):
                cx = M + 60 + k * 230
                d.text((cx, box[3] + 70), lab.split()[1], font=font(FONT_BOLD, 30), fill=P["muted"], anchor="mm")
                em2 = emoji_img(lab.split()[0], 54)
                if em2:
                    img.paste(em2, mask=em2, box=(int(cx - 27), int(box[3] + 100)))
        elif typ in ("point", "image") and _m(s, ("photo",)):
            pm = _m(s, ("photo",))
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 220, start=84, minimum=46)
            y = draw_lines(d, (M, 190), hl, hf, hs, fill=P["head"], spacing=1.06)
            if s.get("body"):
                bf, bl, bs = fit_text(d, s["body"], FONT_REG, cw, 200, start=48, minimum=30)
                y = draw_lines(d, (M, y + 26), bl, bf, bs, fill=P["body"], spacing=1.3)
            photo_card(img, pm["path"], (M, int(y + 40), W - M, H - 150), pm.get("credit"), t)
            d = ImageDraw.Draw(img, "RGBA")
        else:  # point (and image without asset)
            y = 210
            em = icon_or_emoji(s, 130)
            if em:
                img.paste(em, mask=em, box=(M, y))
                y += 170
            hf, hl, hs = fit_text(d, s["heading"], FONT_BOLD, cw, 320, start=90, minimum=48)
            y = draw_lines(d, (M, y), hl, hf, hs, fill=P["head"], spacing=1.06)
            d.rounded_rectangle((M, y + 30, M + 120, y + 40), 5, fill=t.accent if t.carousel_style != "bold" else t.white)
            bf, bl, bs = fit_text(d, s.get("body") or "", FONT_REG, cw, H - y - 330, start=56, minimum=32)
            draw_lines(d, (M, y + 80), bl, bf, bs, fill=P["body"], spacing=1.32)
        d = ImageDraw.Draw(img, "RGBA")
        _frame(img, d, t, P, i, n)
        p = out_dir / f"slide_{i + 1:02d}.jpg"
        img.convert("RGB").save(p, quality=93)
        paths.append(str(p))
    return paths
