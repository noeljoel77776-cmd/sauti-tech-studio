"""Animator v2 - viral-style 9:16 explainer: a new visual every scene (emoji bounce, counting stat, screenshot
card, news photo with Ken Burns, kinetic text), word-by-word karaoke captions, punch-in zooms and whip transitions."""
import math
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageOps
from .design import Theme, gradient, decorate, fit_text, draw_lines, emoji_img, font, pill, clean, FONT_BOLD, FONT_SEMI
from . import voice
from .carousel import browser_card
from ..config import ROOT

W, H, FPS = 1080, 1920, 30
GAP = 0.18
STYLES = ["clean", "kinetic", "news"]


def ease_out(t):
    return 1 - (1 - min(max(t, 0), 1)) ** 3


def ease_back(t):
    t = min(max(t, 0), 1)
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def _base(t: Theme, i):
    if t.video_style == "news":
        img = gradient(W, H, (20, 24, 34), (8, 10, 16))
        d = ImageDraw.Draw(img, "RGBA")
        for x in range(0, W, 90):
            d.line((x, 0, x, H), fill=t.primary + (55,), width=2)
        for y in range(0, H, 90):
            d.line((0, y, W, y), fill=t.primary + (55,), width=2)
        return img
    return decorate(gradient(W, H, t.primary, t.dark), i, t.accent)


def _photo_bg(path, t):
    im = ImageOps.fit(Image.open(path).convert("RGB"), (int(W * 1.15), int(H * 1.15)), Image.LANCZOS)
    shade = Image.new("RGBA", im.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shade)
    for y in range(im.height):
        a = int(90 + 140 * (y / im.height) ** 1.5)
        sd.line((0, y, im.width, y), fill=(0, 0, 0, a))
    im.paste(shade, (0, 0), shade)
    return im


def _headline(text, t, maxh=420, start=118):
    layer = Image.new("RGBA", (W, maxh), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    f, lines, size = fit_text(d, text.upper(), FONT_BOLD, W - 140, maxh - 20, start=start, minimum=50)
    y = (maxh - len(lines) * size * 1.08) / 2
    for ln in lines:
        x = (W - d.textlength(ln, font=f)) / 2
        d.text((x, y), ln, font=f, fill=(255, 255, 255), stroke_width=6, stroke_fill=(0, 0, 0, 160))
        y += size * 1.08
    return layer


def _num_parts(stat):
    m = re.match(r"^([^\d]*)([\d.,]+)(.*)$", stat or "")
    if not m:
        return None
    try:
        return m.group(1), float(m.group(2).replace(",", "")), m.group(3), m.group(2)
    except ValueError:
        return None


def _words_timing(text, dur):
    words = text.split()
    weights = [len(w) + 2 for w in words]
    tot = sum(weights) or 1
    acc, out = 0.0, []
    for w, wt in zip(words, weights):
        out.append((w, acc / tot * dur, (acc + wt) / tot * dur))
        acc += wt
    return out


def _caption(d, words, t_now, t: Theme, y_top, max_size_small=False):
    """Karaoke: show the group of up to 4 words around the current word, current word highlighted."""
    if not words:
        return
    cur = next((k for k, (_, a, b) in enumerate(words) if a <= t_now < b), len(words) - 1 if t_now >= words[-1][2] else 0)
    if t_now > words[-1][2] + 0.25:
        return
    # phrase-aware groups: max 3 words, break after punctuation
    groups, g = [], []
    for k, (w, a, b) in enumerate(words):
        g.append(k)
        if len(g) == 3 or w[-1:] in ",.?!:;":
            groups.append(g)
            g = []
    if g:
        groups.append(g)
    gi = next(gg for gg in groups if cur in gg)
    g0 = gi[0]
    group = [(clean(words[k][0], FONT_BOLD).upper(), words[k][1], words[k][2]) for k in gi]
    maxw = W - 140
    for size in ((64, 58, 52, 46, 42) if max_size_small else (80, 72, 64, 56, 50, 44)):
        f = font(FONT_BOLD, size)
        space = d.textlength(" ", font=f)
        widths = [d.textlength(w, font=f) for w, _, _ in group]
        # split into lines that fit
        lines, cur_line, lw = [], [], 0
        for k, wd in enumerate(widths):
            add = wd + (space if cur_line else 0)
            if cur_line and lw + add > maxw:
                lines.append(cur_line)
                cur_line, lw = [k], wd
            else:
                cur_line.append(k)
                lw += add
        lines.append(cur_line)
        if len(lines) <= 2 and all(w <= maxw for w in widths):
            break
    for li, ln in enumerate(lines):
        total = sum(widths[k] for k in ln) + space * (len(ln) - 1)
        x = (W - total) / 2
        y = y_top + li * size * 1.25
        for k in ln:
            w = group[k][0]
            on = g0 + k == cur
            if on:
                l, tp, r, bt = d.textbbox((x, y), w, font=f)
                d.rounded_rectangle((l - 14, tp - 10, r + 14, bt + 12), 16, fill=t.accent)
            d.text((x, y), w, font=f, fill=t.dark if on else (255, 255, 255), stroke_width=0 if on else 5, stroke_fill=(0, 0, 0))
            x += widths[k] + space


def _voice(scenes, out_dir, voice_cfg, progress):
    durs = []
    for i, s in enumerate(scenes):
        d = voice.synth(s["voiceover"], out_dir / f"vo_{i:02d}.wav", **voice_cfg)
        durs.append(max(d + GAP, 1.6))
        if progress:
            progress(f"voice {i + 1}/{len(scenes)}")
    padded = []
    for i in range(len(scenes)):
        p = out_dir / f"vo_pad_{i:02d}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", out_dir / f"vo_{i:02d}.wav",
                        "-af", f"apad=whole_dur={durs[i]:.3f}", "-ar", "24000", "-ac", "1", p], check=True)
        padded.append(p)
    (out_dir / "vo_list.txt").write_text("".join(f"file '{p.name}'\n" for p in padded))
    audio = out_dir / "voiceover.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "vo_list.txt",
                    "-c", "copy", audio], check=True, cwd=out_dir)
    return durs, audio


class Scene:
    def __init__(self, s, i, t: Theme, assets):
        self.s, self.i, self.t = s, i, t
        vis = s.get("visual") or "emoji"
        med = s.get("media") or {}
        if not (med.get("path") and Path(med["path"]).exists()):
            med = {}
        if med.get("kind") == "photo":
            vis = "photo"
        elif med.get("kind") in ("icon", "logo") and vis in ("emoji", "text", "stat"):
            vis = "emoji" if vis != "stat" or not _num_parts(s.get("stat")) else "stat"
        if vis == "source_image" and not assets.get("source_image"):
            vis = "screenshot" if assets.get("screenshot") else "emoji"
        if vis == "screenshot" and not assets.get("screenshot"):
            vis = "source_image" if assets.get("source_image") else "emoji"
        if vis == "stat" and not _num_parts(s.get("stat")):
            vis = "text" if not s.get("emoji") else "emoji"
        self.vis = vis
        if vis == "photo":
            self.base = _photo_bg(med["path"], t)
        else:
            self.base = _photo_bg(assets["source_image"], t) if vis == "source_image" else _base(t, i)
        shot = vis == "screenshot"
        self.head = _headline(s.get("on_screen") or "", t, maxh=300 if shot else 420, start=92 if shot else 118)
        self.emoji = None
        if vis in ("emoji", "text"):
            if med.get("kind") in ("icon", "logo"):
                try:
                    ic = Image.open(med["path"]).convert("RGBA")
                    ic.thumbnail((360, 360), Image.LANCZOS)
                    self.emoji = ic
                except Exception:
                    pass
            if self.emoji is None:
                self.emoji = emoji_img(s.get("emoji"), 360)
        self.card = None
        if vis == "screenshot":
            card = Image.new("RGBA", (W - 120, 760), (0, 0, 0, 0))
            browser_card(card, assets["screenshot"], (0, 0, W - 120, 700), assets.get("site"), t)
            self.card = card
        self.credit = med.get("credit") if vis == "photo" else assets.get("source_name") if vis == "source_image" else None

    def frame(self, tt, dur):
        p = tt / max(dur, 0.01)
        t = self.t
        if self.vis in ("source_image", "photo"):  # Ken Burns
            bw, bh = self.base.size
            z = 1.0 + 0.10 * p
            cw, ch = bw / z / 1.0, bh / z / 1.0
            cw, ch = min(cw, bw), min(ch, bh)
            cx, cy = (bw - cw) / 2 + (bw - cw) * 0.2 * (p - 0.5), (bh - ch) / 2
            fr = self.base.resize((W, H), Image.BILINEAR, box=(cx, cy, cx + cw, cy + ch))
        else:
            fr = self.base.copy()
        d = ImageDraw.Draw(fr, "RGBA")
        if self.vis in ("emoji", "text") and self.emoji is not None:
            k = ease_back(tt / 0.45)
            bob = math.sin(tt * 3.2) * 10
            sz = max(int(360 * k), 1)
            em = self.emoji.resize((max(int(self.emoji.width * sz / 360), 1), max(int(self.emoji.height * sz / 360), 1)), Image.BILINEAR)
            d.ellipse((W / 2 - 260, 560 - 260, W / 2 + 260, 560 + 260), fill=t.accent + (38,))
            fr.paste(em, (int(W / 2 - sz / 2), int(560 - sz / 2 + bob)), em)
            hy = 860
        elif self.vis == "stat":
            pre, val, suf, raw = _num_parts(self.s["stat"])
            k = ease_out(tt / 0.9)
            dec = len(raw.split(".")[1]) if "." in raw else 0
            shown = f"{pre}{val * k:,.{dec}f}{suf}" if k < 1 else self.s["stat"]
            f, lines, size = fit_text(d, shown, FONT_BOLD, W - 120, 420, start=300, minimum=120, spacing=1.0)
            draw_lines(d, (60, 420), lines, f, size, fill=t.accent, align="center", width=W - 120, spacing=1.0)
            hy = 860
        elif self.vis == "screenshot":
            k = ease_out(tt / 0.5)
            y = int(1920 * (1 - k) * 0.35) + 540
            z = 1.0 + 0.05 * p
            card = self.card if z < 1.001 else self.card.resize((int(self.card.width * z), int(self.card.height * z)), Image.BILINEAR)
            fr.paste(card, (int((W - card.width) / 2), y - int((card.height - 760) / 2)), card)
            hy = 190
        else:  # source_image / text
            hy = 760 if self.vis in ("source_image", "photo") else 860
        # headline pop
        k = ease_back(tt / 0.35)
        sc = 0.7 + 0.3 * k
        hl = self.head if sc > 0.999 else self.head.resize((max(int(W * sc), 1), max(int(self.head.height * sc), 1)), Image.BILINEAR)
        fr.paste(hl, (int((W - hl.width) / 2), int(hy + (self.head.height - hl.height) / 2)), hl)
        if self.credit:
            d.text((W - 50, 1330), f"Picha: {self.credit}", font=font(FONT_SEMI, 26), fill=(255, 255, 255, 190), anchor="ra")
        return fr


def render(plan: dict, out_dir: Path, theme: Theme, progress=None, assets=None, voice_cfg=None) -> tuple[str, str]:
    assets = assets or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = plan["scenes"]
    durs, audio = _voice(scenes, out_dir, voice_cfg or {}, progress)
    total = sum(durs)
    video = out_dir / "video.mp4"
    music = ROOT / "assets" / "music.mp3"
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", str(audio)]
    if music.exists():
        cmd += ["-stream_loop", "-1", "-i", str(music), "-filter_complex",
                "[2:a]volume=0.07[m];[1:a][m]amix=inputs=2:duration=first[a]", "-map", "0:v", "-map", "[a]"]
    else:
        cmd += ["-map", "0:v", "-map", "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "160k", "-shortest", "-movflags", "+faststart", str(video)]
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    logo = theme.logo_img(64)
    news = theme.video_style == "news"
    t_global, prev = 0.0, None
    try:
        for i, s in enumerate(scenes):
            sc = Scene(s, i, theme, assets)
            words = _words_timing(s["voiceover"], durs[i] - GAP)
            nf = int(round(durs[i] * FPS))
            for f in range(nf):
                tt = f / FPS
                fr = sc.frame(tt, durs[i])
                # punch-in at scene start
                if f < 8:
                    z = 1.06 - 0.06 * ease_out(f / 8)
                    cw, ch = W / z, H / z
                    fr = fr.resize((W, H), Image.BILINEAR, box=((W - cw) / 2, (H - ch) / 2, (W + cw) / 2, (H + ch) / 2))
                d = ImageDraw.Draw(fr, "RGBA")
                if news:
                    d.rectangle((0, H - 640, W, H - 380), fill=(8, 10, 16, 200))
                    d.rectangle((0, H - 640, 18, H - 380), fill=theme.accent)
                    d.rectangle((0, H - 380, W, H - 320), fill=theme.accent)
                    d.text((36, H - 350), f"{theme.name}  •  {theme.handle}", font=font(FONT_BOLD, 32), fill=theme.dark, anchor="lm")
                    _caption(d, words, tt, theme, H - 615, max_size_small=True)
                else:
                    _caption(d, words, tt, theme, H - 600)
                    d.text((W / 2, H - 200), theme.handle, font=font(FONT_SEMI, 38), fill=(255, 255, 255, 210), anchor="mm")
                if logo:
                    fr.paste(logo, (56, 84), logo)
                else:
                    pill(d, (56, 84), theme.name[:22], font(FONT_BOLD, 32), theme.dark, theme.accent)
                d.rounded_rectangle((56, 54, W - 56, 64), 5, fill=(255, 255, 255, 70))
                d.rounded_rectangle((56, 54, 56 + (W - 112) * ((t_global + tt) / total), 64), 5, fill=theme.accent)
                # whip transition: new scene slides in from the right over the previous one
                if prev is not None and f < 6:
                    k = ease_out((f + 1) / 6)
                    off = int(W * (1 - k))
                    comp = prev.copy()
                    comp.paste(prev.filter(ImageFilter.BoxBlur(12)), (-int(W * k * 0.5), 0))
                    comp.paste(fr, (off, 0))
                    fr = comp
                ff.stdin.write(fr.tobytes())
                last = fr
            prev = last
            t_global += durs[i]
            if progress:
                progress(f"animate {i + 1}/{len(scenes)}")
    finally:
        ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the video")
    return str(video), str(audio)
