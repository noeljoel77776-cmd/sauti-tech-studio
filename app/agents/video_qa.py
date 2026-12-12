"""Video QA agent: WATCHES the finished video like an editor and fixes its own mistakes.
 - samples a frame every ~1.5 s (contact sheets with timestamps) and listens to the voice-over (local Whisper)
 - compares what is SAID with the script (catches mispronounced / garbled lines)
 - compares the look with the owner's inspiration references (Learn library: saved Instagram / Pinterest / TikTok posts)
   and the design-research notes
 - returns timestamped issues with concrete fixes; pipeline applies them and re-renders."""
import difflib
import json
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw
from .. import db, llm
from ..config import DATA, MEDIA
from . import playbook
from .design import font, FONT_BOLD

ISSUE = {
    "type": "object",
    "properties": {
        "t": {"type": "number", "description": "seconds"}, "scene": {"type": "integer", "description": "scene index (0-based), -1 if global"},
        "type": {"type": "string", "enum": ["text_overlap", "cut_off_text", "blank_or_ugly", "irrelevant_visual", "too_much_text",
                                           "voice_unclear", "caption_sync", "pacing", "hook_weak", "inconsistent_style", "other"]},
        "severity": {"type": "integer", "description": "1-5"},
        "problem": {"type": "string"},
        "fix_action": {"type": "string", "enum": ["rewrite_line", "shorten_screen_text", "new_visual", "none"]},
        "new_text": {"type": "string", "description": "for rewrite_line / shorten_screen_text"},
        "visual_query": {"type": "string", "description": "for new_visual: short English photo search query"},
    },
    "required": ["t", "scene", "type", "severity", "problem", "fix_action", "new_text", "visual_query"],
    "additionalProperties": False,
}
SCHEMA = {
    "type": "object",
    "properties": {"score": {"type": "integer"}, "verdict": {"type": "string"},
                   "issues": {"type": "array", "items": ISSUE},
                   "vs_references": {"type": "string", "description": "how it compares to the references, what to borrow"}},
    "required": ["score", "verdict", "issues", "vs_references"], "additionalProperties": False,
}


def contact_sheets(video, out_dir: Path, every=1.5, per=6):
    out_dir.mkdir(parents=True, exist_ok=True)
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                               capture_output=True, text=True).stdout.strip() or 0)
    every = max(every, dur / 36)
    times = [round(x * every, 2) for x in range(int(dur / every) + 1)][:37]
    frames = []
    for t in times:
        p = out_dir / f"qa_{t:06.2f}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", video, "-frames:v", "1", "-vf", "scale=300:-1", p])
        if p.exists():
            frames.append((t, p))
    sheets = []
    for k in range(0, len(frames), per):
        group = frames[k:k + per]
        sheet = Image.new("RGB", (300 * len(group), 533 + 44), (20, 20, 20))
        d = ImageDraw.Draw(sheet)
        for j, (t, p) in enumerate(group):
            sheet.paste(Image.open(p), (300 * j, 44))
            d.text((300 * j + 10, 8), f"{t:.1f}s", font=font(FONT_BOLD, 26), fill=(255, 220, 0))
        sp = out_dir / f"sheet_{k // per}.jpg"
        sheet.save(sp, quality=85)
        sheets.append(str(sp))
    return sheets, dur


def voice_check(plan, vdir: Path):
    """Transcribe each scene's clip and compare with the script; low similarity = unclear / mispronounced."""
    from .transcribe import transcribe
    out = []
    for i, s in enumerate(plan["scenes"]):
        wav = vdir / f"vo_{i:02d}.wav"
        if not wav.exists():
            continue
        heard = transcribe(str(wav))
        norm = lambda x: re.sub(r"[^a-z0-9 ]", "", x.lower())
        sim = difflib.SequenceMatcher(None, norm(s["voiceover"]), norm(heard)).ratio()
        out.append({"scene": i, "script": s["voiceover"], "heard": heard, "similarity": round(sim, 2)})
    return out


def review(plan, video, brand):
    vdir = Path(video).parent
    sheets, dur = contact_sheets(video, vdir / "qa")
    vc = voice_check(plan, vdir)
    refs = []
    for it in db.q("SELECT media FROM inspiration WHERE brand_id=? ORDER BY id DESC LIMIT 12", (brand["id"],)):
        refs += json.loads(it["media"] or "[]")[:1]
    refs = [r for r in refs if Path(r).exists()][:6]
    pb = playbook.get(brand["id"])
    scenes = "\n".join(f"{i}. screen='{s.get('on_screen')}' voice='{s['voiceover']}'" for i, s in enumerate(plan["scenes"]))
    voice_lines = "\n".join(f"scene {v['scene']}: similarity {v['similarity']} | script: {v['script']} | heard: {v['heard']}" for v in vc)
    prompt = f"""Watch this {dur:.0f}s short video like a top editor. Open each contact sheet with Read (frames every 1.5 s, timestamps in yellow):
{chr(10).join(sheets)}

SCENES (0-based):
{scenes}

VOICE CHECK (speech-to-text of each scene vs the script; similarity < 0.6 means the viewer can't understand it):
{voice_lines}

REFERENCES the owner loves (saved from Instagram / Pinterest / TikTok) - open them with Read and compare style/quality:
{chr(10).join(refs) or '(none saved yet)'}
Design research notes: {json.dumps((pb.get('design_research') or {}).get('animation_ideas', [])[:5], ensure_ascii=False)}

Find every mistake a viewer would notice: overlapping or cut-off text, blank/ugly/irrelevant frames, too much text,
unclear voice lines, captions out of sync, slow pacing, weak hook, inconsistent style. For each give the scene index and a
concrete fix: rewrite_line (simpler, easier-to-pronounce spoken line in the same language), shorten_screen_text (max 5 words),
or new_visual (English photo search query). Score the video 0-100 vs the references."""
    res = llm.vision_json(prompt, "You are a meticulous video editor and QA lead for viral short-form content.", SCHEMA,
                          dirs=[MEDIA, DATA / "inspiration"])
    res["voice_check"] = vc
    return res


def apply_fixes(plan, qa, brand, out_dir: Path):
    """Apply the agent's fixes to the plan. Returns (plan, changed)."""
    from . import visuals
    changed = 0
    for iss in sorted(qa.get("issues", []), key=lambda x: -x["severity"]):
        i = iss["scene"]
        if not (0 <= i < len(plan["scenes"])) or iss["severity"] < 2:
            continue
        sc = plan["scenes"][i]
        if iss["fix_action"] == "rewrite_line" and iss["new_text"].strip():
            sc["voiceover"] = iss["new_text"].strip()
            changed += 1
        elif iss["fix_action"] == "shorten_screen_text" and iss["new_text"].strip():
            sc["on_screen"] = " ".join(iss["new_text"].split()[:6])
            changed += 1
        elif iss["fix_action"] == "new_visual" and iss["visual_query"].strip():
            for c in visuals.search_photos(iss["visual_query"], 4):
                path = visuals.fetch_photo(c, out_dir)
                if path:
                    sc["media"] = {"kind": "photo", "path": path, "id": c["id"], "credit": c["credit"], "license": c["license"],
                                   "source": c["source"]}
                    plan.setdefault("credits", []).append(f"{c['credit']} ({c['license']}, {c['source']})")
                    changed += 1
                    break
    return plan, changed
