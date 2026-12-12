"""Animator v3 - professional motion graphics. Scenes are built in HTML/CSS with GSAP (app/motion/engine.js),
filmed frame-by-frame in headless Chrome at 1080x1920/30fps, with word-synced captions and sound design."""
import base64
import json
import subprocess
from pathlib import Path
from ..config import ROOT
from . import voice
from .design import Theme

MOTION = ROOT / "app" / "motion"
FPS = 30
KICKER = {"sw": "SIKIA HII", "sheng": "SKIZA HII", "en": "WAIT FOR IT", "fr": "ÉCOUTE ÇA", "es": "ESCUCHA ESTO",
          "pt": "OLHA ISSO"}


def _hex(c):
    return "#%02x%02x%02x" % tuple(c)


def _kind(s, assets):
    m = s.get("media") or {}
    ok = m.get("path") and Path(m["path"]).exists()
    if ok and m.get("kind") == "video":
        return "broll", m["path"], "video", m.get("credit")
    if ok and m.get("kind") == "photo":
        return "photo", m["path"], "photo", m.get("credit")
    vis = s.get("visual") or "emoji"
    if vis == "stat" and any(ch.isdigit() for ch in (s.get("stat") or "")):
        return "stat", None, None, None
    if vis == "screenshot" and assets.get("screenshot"):
        return "screenshot", assets["screenshot"], "shot", None
    if vis == "source_image" and assets.get("source_image"):
        return "photo", assets["source_image"], "photo", assets.get("source_name")
    if ok and m.get("kind") in ("icon", "logo"):
        return "icon", m["path"], m["kind"], None
    if vis == "text":
        return "text", None, None, None
    return "icon", None, None, None


def _words(text, wav, dur):
    """Exact word timings from Whisper on the generated clip; falls back to proportional timing."""
    script = text.split()
    try:
        from .transcribe import word_times
        wt = word_times(str(wav))
        if wt and abs(len(wt) - len(script)) <= max(2, len(script) // 4):
            # map script words onto recognised timings by position (keeps the script's spelling)
            out, last = [], 0.0
            for i, w in enumerate(script):
                j = min(int(i * len(wt) / len(script)), len(wt) - 1)
                a = max(wt[j][0], last + 0.06)  # strictly increasing starts
                out.append([w, round(a, 3), round(max(wt[j][1], a + 0.1), 3)])
                last = a
            return out
    except Exception:
        pass
    weights = [len(w) + 2 for w in script]
    tot, acc, out = sum(weights) or 1, 0, []
    for w, wg in zip(script, weights):
        out.append([w, acc / tot * dur, (acc + wg) / tot * dur])
        acc += wg
    return out


def _audio(scenes, out_dir, voice_cfg, progress):
    texts = [s["voiceover"] for s in scenes]
    wavs = voice.synth_many(texts, out_dir, **voice_cfg)
    # self-check: if speech-to-text can't match a line (duplicated / garbled words), generate it again with another seed
    try:
        import difflib, re as _re, shutil
        from .transcribe import transcribe
        norm = lambda x: _re.sub(r"[^a-z0-9 ]", "", x.lower())
        for attempt in range(2):
            bad = [i for i, (w, d) in enumerate(wavs)
                   if difflib.SequenceMatcher(None, norm(texts[i]), norm(transcribe(w))).ratio() < 0.72]
            if not bad:
                break
            if progress:
                progress(f"re-recording {len(bad)} unclear line(s)")
            redo = voice.synth_many([texts[i] for i in bad], out_dir / f"retry{attempt}", seed=4321 + 97 * attempt,
                                    **{k: v for k, v in (voice_cfg or {}).items() if k != "seed"})
            for i, (w, d) in zip(bad, redo):
                dst = out_dir / f"vo_{i:02d}.wav"
                shutil.copy(w, dst)
                wavs[i] = (str(dst), d)
    except Exception:
        pass
    durs, words = [], []
    for i, (s, (wav, d)) in enumerate(zip(scenes, wavs)):
        gap = 0.16 if s["voiceover"].rstrip().endswith((",", "...")) else 0.26
        durs.append(max(d + gap, 1.5))
        words.append(_words(s["voiceover"], wav, d))
        if progress:
            progress(f"voice timing {i + 1}/{len(scenes)}")
    padded = []
    for i, (wav, _) in enumerate(wavs):
        p = out_dir / f"vo_pad_{i:02d}.wav"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav, "-af", f"apad=whole_dur={durs[i]:.3f}",
                        "-ar", "24000", "-ac", "1", p], check=True)
        padded.append(p)
    (out_dir / "vo_list.txt").write_text("".join(f"file '{p.name}'\n" for p in padded))
    vo = out_dir / "voiceover.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", "vo_list.txt", "-c", "copy", vo],
                   check=True, cwd=out_dir)
    return durs, words, vo


def _mix(vo, starts, total, out_dir):
    """Voice + sound design (impact on the hook, whoosh on every cut, pop on the CTA) + optional music."""
    sfx = MOTION / "sfx"
    inputs, filters, n = ["-i", str(vo)], [], 1
    events = [("impact", 0.0)] + [("whoosh", max(t - 0.22, 0)) for t in starts[1:]] + [("pop", starts[-1] + 0.25)]
    for name, t in events:
        inputs += ["-i", str(sfx / f"{name}.wav")]
        vol = {"impact": 0.9, "whoosh": 0.35, "pop": 0.5}[name]
        filters.append(f"[{n}:a]adelay={int(t * 1000)}|{int(t * 1000)},volume={vol}[s{n}]")
        n += 1
    music = ROOT / "assets" / "music.mp3"
    if music.exists():
        inputs += ["-stream_loop", "-1", "-i", str(music)]
        filters.append(f"[{n}:a]volume=0.07,atrim=0:{total:.2f}[m]")
        mix_in = "[0:a]" + "".join(f"[s{k}]" for k in range(1, n)) + "[m]"
        cnt = n + 1
    else:
        mix_in = "[0:a]" + "".join(f"[s{k}]" for k in range(1, n))
        cnt = n
    filters.append(f"{mix_in}amix=inputs={cnt}:duration=first:normalize=0,alimiter=limit=0.95[out]")
    out = out_dir / "mix.wav"
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *inputs, "-filter_complex", ";".join(filters), "-map", "[out]",
                    "-t", f"{total:.2f}", "-ar", "44100", out], check=True)
    return out


def render(plan: dict, out_dir: Path, theme: Theme, progress=None, assets=None, voice_cfg=None, lang="sw", cta=True):
    from playwright.sync_api import sync_playwright
    assets = assets or {}
    out_dir.mkdir(parents=True, exist_ok=True)
    scenes = plan["scenes"]
    durs, words, vo = _audio(scenes, out_dir, voice_cfg or {}, progress)
    starts, t = [], 0.0
    for d in durs:
        starts.append(round(t, 3))
        t += d
    total = round(t, 3)
    data_scenes = []
    for i, s in enumerate(scenes):
        kind, path, mkind, credit = _kind(s, assets)
        data_scenes.append({"start": starts[i], "dur": durs[i], "kind": kind, "on_screen": s.get("on_screen") or "",
                            "emoji": s.get("emoji") or "", "stat": s.get("stat") or "", "words": words[i],
                            "media": Path(path).as_uri() if path else None, "mkind": mkind, "credit": credit,
                            "site": assets.get("site")})
    data = {"total": total, "scenes": data_scenes, "style": theme.video_style, "kicker": KICKER.get(lang, "SIKIA HII"),
            "keyword": plan.get("cta_keyword", "").upper(), "cta": cta,
            "ticker": f"  {theme.name}  •  {plan.get('title_sw', '')}  •  {theme.handle}  ",
            "theme": {"primary": _hex(theme.primary), "dark": _hex(theme.dark), "accent": _hex(theme.accent),
                      "name": theme.name, "handle": theme.handle,
                      "logo": Path(theme.logo).as_uri() if theme.logo else None}}
    mix = _mix(vo, starts, total, out_dir)
    video = out_dir / "video.mp4"
    ff = subprocess.Popen(["ffmpeg", "-y", "-loglevel", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg",
                           "-i", "-", "-i", str(mix), "-map", "0:v", "-map", "1:a", "-c:v", "libx264", "-preset", "medium",
                           "-crf", "18", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest",
                           "-movflags", "+faststart", str(video)], stdin=subprocess.PIPE)
    nframes = int(total * FPS)
    try:
        with sync_playwright() as p:
            try:
                b = p.chromium.launch(channel="chrome", headless=True, args=["--allow-file-access-from-files"])
            except Exception:
                b = p.chromium.launch(headless=True, args=["--allow-file-access-from-files"])
            pg = b.new_page(viewport={"width": 1080, "height": 1920}, device_scale_factor=1)
            pg.goto((MOTION / "template.html").as_uri())
            pg.evaluate("d => SAUTI.load(d)", data)
            pg.wait_for_timeout(400)
            cdp = pg.context.new_cdp_session(pg)
            for f in range(nframes):
                pg.evaluate(f"SAUTI.seek({f / FPS:.4f})")  # returns a promise when B-roll clips must be seeked
                shot = cdp.send("Page.captureScreenshot", {"format": "jpeg", "quality": 92, "optimizeForSpeed": True})
                ff.stdin.write(base64.b64decode(shot["data"]))
                if progress and f % 90 == 0:
                    progress(f"filming motion graphics {int(100 * f / nframes)}%")
            b.close()
    finally:
        ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("ffmpeg failed while encoding the motion video")
    (out_dir / "motion_data.json").write_text(json.dumps(data, ensure_ascii=False))
    return str(video), str(mix)
