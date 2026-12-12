"""Drawing helpers + brand themes."""
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

FONT_BOLD = "/System/Library/Fonts/Supplemental/Arial Black.ttf"
FONT_SEMI = "/System/Library/Fonts/Supplemental/Arial Bold.ttf"
FONT_REG = "/System/Library/Fonts/Supplemental/Arial.ttf"
EMOJI = "/System/Library/Fonts/Apple Color Emoji.ttc"


def hex2rgb(h, default=(10, 61, 145)):
    try:
        h = h.strip().lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))
    except Exception:
        return default


# Curated palettes (primary, dark, accent, light) - designed for contrast and a premium look
PALETTES = {
    "brand": None,  # use the brand's own colours
    "midnight": {"name": "Midnight Neon", "primary": "#4f46e5", "dark": "#0b1020", "accent": "#22d3ee", "light": "#f4f6ff"},
    "lime": {"name": "Acid Lime", "primary": "#1f2430", "dark": "#0a0b0d", "accent": "#c6f432", "light": "#f5f7ee"},
    "sunset": {"name": "Sunset", "primary": "#e11d48", "dark": "#1a0f14", "accent": "#fbbf24", "light": "#fff6ef"},
    "ocean": {"name": "Deep Ocean", "primary": "#0e7490", "dark": "#04151f", "accent": "#5eead4", "light": "#effcfa"},
    "royal": {"name": "Royal", "primary": "#7c3aed", "dark": "#120a24", "accent": "#f0abfc", "light": "#faf5ff"},
    "editorial": {"name": "Editorial", "primary": "#2b2b2b", "dark": "#111111", "accent": "#ff5a1f", "light": "#f5f1ea"},
}


@dataclass
class Theme:
    primary: tuple
    dark: tuple
    accent: tuple
    name: str
    handle: str
    carousel_style: str = "bold"
    video_style: str = "kinetic"
    logo: str | None = None
    white: tuple = (255, 255, 255)
    light: tuple = (246, 248, 252)

    @classmethod
    def from_brand(cls, b):
        pal = PALETTES.get(b.get("palette") or "brand")
        prim, dark, acc = (pal["primary"], pal["dark"], pal["accent"]) if pal else \
            (b.get("primary_color") or "#0a3d91", b.get("dark_color") or "#061f52", b.get("accent_color") or "#ffcc00")
        t = cls(hex2rgb(prim), hex2rgb(dark, (6, 31, 82)), hex2rgb(acc, (255, 204, 0)), (b.get("name") or "Brand").upper(),
                b.get("handle") or "", b.get("carousel_style") or "bold", b.get("video_style") or "kinetic",
                b.get("logo") if b.get("logo") and Path(b["logo"]).exists() else None)
        if pal:
            t.light = hex2rgb(pal["light"])
        return t

    def logo_img(self, h):
        if not self.logo:
            return None
        try:
            im = Image.open(self.logo).convert("RGBA")
            return im.resize((int(im.width * h / im.height), h), Image.LANCZOS)
        except Exception:
            return None


@lru_cache(maxsize=64)
def font(path, size):
    return ImageFont.truetype(path, size)


@lru_cache(maxsize=16)
def _cmap(path):
    from fontTools.ttLib import TTFont
    try:
        return set(TTFont(path, fontNumber=0, lazy=True).getBestCmap().keys())
    except Exception:
        return set()


SYMBOLS = {"→": "->", "←": "<-", "≠": "si", "≈": "~", "✓": "", "✔": "", "✕": "", "✖": "", "×": "x", "•": "-", "…": "...",
           "‑": "-", "–": "-", "—": "-", "“": '"', "”": '"', "‘": "'", "’": "'"}


def clean(text, path=FONT_BOLD):
    """Replace/remove characters the font cannot draw (prevents empty boxes): symbols mapped, emoji dropped."""
    if not text:
        return ""
    cm = _cmap(path)
    out = []
    for ch in str(text):
        if ord(ch) in cm or ch in " \n":
            out.append(ch)
        elif ch in SYMBOLS:
            out.append(SYMBOLS[ch])
        # else: emoji / unsupported glyph -> drop
    return "\n".join(" ".join(line.split()) for line in "".join(out).split("\n")).strip()


def gradient(w, h, top, bottom):
    base = Image.new("RGB", (w, h), top)
    grad = Image.linear_gradient("L").resize((w, h))
    return Image.composite(Image.new("RGB", (w, h), bottom), base, grad)


def decorate(img, seed, accent, white=(255, 255, 255)):
    d = ImageDraw.Draw(img, "RGBA")
    w, h = img.size
    r = int(w * 0.35)
    if seed % 2 == 0:
        d.ellipse((w - r * 1.2, -r * 0.6, w + r * 0.8, r * 1.4), fill=accent + (40,))
        d.ellipse((-r, h - r * 0.9, r * 0.9, h + r), fill=accent + (28,))
    else:
        d.ellipse((-r * 0.8, -r * 0.8, r * 1.0, r * 1.0), fill=accent + (36,))
        d.ellipse((w - r, h - r * 1.1, w + r, h + r * 0.6), fill=white + (18,))
    for x in range(60, w, 70):
        for y in range(60, int(h * 0.12), 70):
            d.ellipse((x, y, x + 6, y + 6), fill=white + (35,))
    return img


def wrap(draw, text, fnt, max_w):
    if "\n" in text:
        return [l for para in text.split("\n") for l in (wrap(draw, para, fnt, max_w) or [""])]
    words, lines, cur = text.split(), [], ""
    for wd in words:
        t = (cur + " " + wd).strip()
        if draw.textlength(t, font=fnt) <= max_w:
            cur = t
        else:
            if cur:
                lines.append(cur)
            cur = wd
    if cur:
        lines.append(cur)
    return lines


def fit_text(draw, text, path, max_w, max_h, start=120, minimum=36, spacing=1.18):
    text = clean(text, path)
    size = start
    while size >= minimum:
        f = font(path, size)
        lines = wrap(draw, text, f, max_w)
        if len(lines) * size * spacing <= max_h and all(draw.textlength(l, font=f) <= max_w for l in lines):
            return f, lines, size
        size -= 4
    f = font(path, minimum)
    return f, wrap(draw, text, f, max_w), minimum


def draw_lines(draw, xy, lines, fnt, size, fill, spacing=1.18, align="left", width=None, highlight=None):
    x, y = xy
    for ln in lines:
        lx = x
        if align == "center" and width:
            lx = x + (width - draw.textlength(ln, font=fnt)) / 2
        if highlight:
            l, t, r, b = draw.textbbox((lx, y), ln, font=fnt)
            draw.rounded_rectangle((l - 16, t - 10, r + 16, b + 12), 14, fill=highlight)
        draw.text((lx, y), ln, font=fnt, fill=fill)
        y += size * spacing
    return y


@lru_cache(maxsize=256)
def _emoji160(ch):
    f = ImageFont.truetype(EMOJI, 160)
    im = Image.new("RGBA", (200, 200), (0, 0, 0, 0))
    ImageDraw.Draw(im).text((100, 100), ch, font=f, embedded_color=True, anchor="mm")
    bbox = im.getbbox()
    return im.crop(bbox) if bbox else None


def emoji_img(ch, size):
    try:
        im = _emoji160(ch or "")
        return im.resize((size, size), Image.LANCZOS) if im else None
    except Exception:
        return None


def pill(draw, xy, text, fnt, fg, bg, pad=(26, 12)):
    x, y = xy
    tw = draw.textlength(text, font=fnt)
    h = fnt.size + pad[1] * 2
    draw.rounded_rectangle((x, y, x + tw + pad[0] * 2, y + h), h // 2, fill=bg)
    draw.text((x + pad[0], y + pad[1] - 2), text, font=fnt, fill=fg)
    return x + tw + pad[0] * 2
