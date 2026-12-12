"""Creator Intelligence: learns what makes top creators' content work and writes a playbook the agents follow.
Sources (all legitimate): your uploaded screenshots/recordings, TikTok links via TikTok's public oEmbed,
creator names researched on the web, and your own best-performing posts."""
import json
import re
import subprocess
import time
from pathlib import Path
import httpx
from PIL import Image
from .. import db, llm
from ..config import DATA

INSP = DATA / "inspiration"
INSP.mkdir(parents=True, exist_ok=True)

# Expert defaults used until the brand has its own learned playbook.
DEFAULT = {
    "summary": "Built-in best practices from top educational/tech creators (MKBHD-style clarity, Tech Burner energy, "
               "news-explainer pages, top African creators): one idea per slide, huge type, real visuals, fast beats.",
    "hook_formulas": [
        "Shock fact + you: 'Simu yako inaweza kudukuliwa kwa kufungua website TU'",
        "Curiosity gap: 'Hii ndiyo sababu ... (hakuna anayekuambia)'",
        "Direct benefit: 'Njia 3 za kutumia AI kupata pesa leo'",
        "Warning: 'USIFANYE hivi kwenye M-Pesa yako'",
        "Number + timeframe: 'Ndani ya sekunde 30 utajua ...'",
    ],
    "carousel_structure": [
        "Slide 1: hook only (max 8 words) + strong visual; must create a curiosity gap",
        "Slide 2: the context in one line + real image/screenshot",
        "Middle slides: one idea each - stat, steps, comparison or warning layout",
        "Second-last: the 'so what' for the viewer (what to do now)",
        "Last: save/share reason + comment keyword CTA",
    ],
    "slide_text_rules": ["Heading max 6 words", "Body max 16 words", "Never more than 2 short lines of body",
                         "Use numbers and concrete nouns, not abstract words", "Swahili first, keep English tech words"],
    "video_rules": ["First 1.5 s = the hook spoken AND on screen", "New visual every 2-4 seconds (one sentence per scene)",
                    "Word-by-word captions", "Show the real thing (screenshot/news image) within the first 5 s",
                    "30-45 seconds total", "End with a loop-back line or a question that drives comments"],
    "design_rules": ["High contrast, max 2 brand colours + white", "One focal point per slide", "Big numbers for stats",
                     "Real screenshots in rounded cards with shadow", "Consistent brand corner tag on every slide"],
    "caption_rules": ["First line repeats the hook with an emoji", "3-5 short lines of value", "Ask a question",
                      "Comment-keyword CTA", "5-8 focused hashtags mixing Swahili and English"],
    "cta_patterns": ["Comment 'LINK' nikutumie DM", "Save hii utaihitaji baadaye", "Tag rafiki anayehitaji kujua hii"],
    "speaking_style": ["Talk like a smart friend, not a teacher: 'you', short sentences, contractions",
                       "Open mid-action, never with 'Hello guys, welcome back'", "Energy up on the key word of each sentence",
                       "One idea per sentence; pause before the reveal"],
    "explanation_techniques": ["Problem -> why it matters to YOU -> what to do (3 beats)",
                               "Use a local everyday analogy (M-Pesa, daladala, bando) to explain the tech",
                               "Show, don't tell: put the real screenshot on screen while explaining",
                               "Give the number, then make it concrete ('that's like everyone in Dar, 50 times')"],
    "virality_tactics": ["Hook in the first 1.5 s with a pattern interrupt", "Open loop: tease the best tip for the end",
                         "Rewatch bait: fast pacing + a final line that loops into the first",
                         "Comment bait: ask a simple either/or question", "Save bait: steps/checklists people want later",
                         "Share bait: 'tag someone who still uses an old phone'"],
    "script_templates": ["HOOK (shock/benefit) -> CONTEXT (1 line) -> 3 FAST POINTS -> WHAT TO DO -> CTA question",
                         "MYTH -> TRUTH -> PROOF (screenshot/number) -> TIP -> CTA",
                         "'Stop doing X' -> why it's bad -> do Y instead -> how in 3 steps -> CTA"],
    "avoid": ["Walls of text", "Same layout on every slide", "Slow scenes longer than 5 s", "Clickbait the content doesn't pay off",
              "Robotic textbook Swahili"],
    "examples": [],
}

SCHEMA = {
    "type": "object",
    "properties": {k: {"type": "array", "items": {"type": "string"}} for k in
                   ["hook_formulas", "speaking_style", "explanation_techniques", "virality_tactics", "script_templates",
                    "carousel_structure", "slide_text_rules", "video_rules", "design_rules",
                    "caption_rules", "cta_patterns", "avoid", "examples"]} | {"summary": {"type": "string"}},
    "required": ["summary", "hook_formulas", "speaking_style", "explanation_techniques", "virality_tactics", "script_templates",
                 "carousel_structure", "slide_text_rules", "video_rules", "design_rules",
                 "caption_rules", "cta_patterns", "avoid", "examples"],
    "additionalProperties": False,
}


def get(bid) -> dict:
    return db.kv_get(f"playbook:{bid}") or DEFAULT


def as_prompt(pb: dict) -> str:
    out = [f"CREATOR PLAYBOOK (learned from top creators - follow it): {pb.get('summary', '')}"]
    for k in ["hook_formulas", "speaking_style", "explanation_techniques", "virality_tactics", "script_templates",
              "carousel_structure", "slide_text_rules", "video_rules", "design_rules", "caption_rules",
              "cta_patterns", "avoid", "examples"]:
        if pb.get(k):
            out.append(f"{k.replace('_', ' ').upper()}:\n- " + "\n- ".join(pb[k][:12]))
    return "\n".join(out)


# ---------- adding inspiration ----------
def _frames(video: Path, dest: Path, n=4):
    paths = []
    try:
        dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", video],
                                   capture_output=True, text=True).stdout.strip() or 8)
    except ValueError:
        dur = 8
    for i in range(n):
        t = min(dur * (0.05 + i * 0.25), max(dur - 0.2, 0))
        p = dest / f"{video.stem}_f{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", f"{t:.2f}", "-i", video, "-frames:v", "1",
                        "-vf", "scale=720:-1", p])
        if p.exists():
            paths.append(str(p))
    return paths


def add_upload(bid, filename, data: bytes, note=""):
    d = INSP / f"b{bid}" / f"u{int(time.time() * 1000)}"
    d.mkdir(parents=True, exist_ok=True)
    ext = Path(filename).suffix.lower()
    f = d / ("file" + ext)
    f.write_bytes(data)
    transcript = None
    if ext in (".mp4", ".mov", ".m4v", ".webm"):
        media = _frames(f, d, n=6)
        try:
            from .transcribe import transcribe
            transcript = transcribe(str(f))[:6000] or None
        except Exception as e:
            db.log("creator-intel", f"transcription failed: {e}", "warn", bid)
    else:
        im = Image.open(f).convert("RGB")
        im.thumbnail((1080, 1920))
        p = d / "image.jpg"
        im.save(p, quality=88)
        media = [str(p)]
        if f != p:
            f.unlink(missing_ok=True)
    return db.ex("INSERT INTO inspiration(brand_id,kind,ref,title,media,notes,transcript,created) VALUES(?,?,?,?,?,?,?,?)",
                 (bid, "upload", filename, filename, json.dumps(media), note, transcript, time.time()))


def add_tiktok(bid, url, note=""):
    """TikTok's official public oEmbed endpoint: title, author and cover image of a public video."""
    r = httpx.get("https://www.tiktok.com/oembed", params={"url": url}, timeout=20,
                  headers={"User-Agent": "Mozilla/5.0"})
    j = r.json()
    if "thumbnail_url" not in j:
        raise RuntimeError("TikTok didn't return this video - is the link public?")
    d = INSP / f"b{bid}" / f"t{int(time.time() * 1000)}"
    d.mkdir(parents=True, exist_ok=True)
    img = httpx.get(j["thumbnail_url"], timeout=30, follow_redirects=True).content
    p = d / "cover.jpg"
    p.write_bytes(img)
    title = f"@{j.get('author_unique_id') or j.get('author_name')}: {j.get('title', '')}"[:300]
    return db.ex("INSERT INTO inspiration(brand_id,kind,ref,title,media,notes,created) VALUES(?,?,?,?,?,?,?)",
                 (bid, "tiktok", url, title, json.dumps([str(p)]), note, time.time()))


def add_creator(bid, name, note=""):
    return db.ex("INSERT INTO inspiration(brand_id,kind,ref,title,media,notes,created) VALUES(?,?,?,?,?,?,?)",
                 (bid, "creator", name.strip(), name.strip(), "[]", note, time.time()))


# ---------- learning ----------
def study(bid) -> dict:
    """Analyse all inspiration (images via vision, creators via web research) + own best posts -> playbook."""
    b = db.brand(bid)
    items = db.q("SELECT * FROM inspiration WHERE brand_id=? ORDER BY id DESC LIMIT 40", (bid,))
    lines, n_img = [], 0
    for it in items:
        media = json.loads(it["media"] or "[]")[:6]
        n_img += len(media)
        lines.append(f"- [{it['kind']}] {it['title']} {('(owner note: ' + it['notes'] + ')') if it['notes'] else ''}"
                     + (("\n  images: " + ", ".join(media)) if media else "")
                     + (("\n  WHAT THEY SAY (transcript): " + it["transcript"][:2500]) if it.get("transcript") else ""))
    best = db.q("""SELECT c.plan, MAX(s.likes)+2*MAX(s.comments)+3*MAX(s.shares)+3*MAX(s.saves)+5*MAX(s.follows) e
                   FROM content c JOIN stats s ON s.content_id=c.id WHERE c.brand_id=? GROUP BY c.id ORDER BY e DESC LIMIT 3""", (bid,))
    own = "\n".join(f"- our post '{json.loads(r['plan'])['title_sw']}' scored {r['e']}" for r in best if r["plan"])
    creators = [it["title"] for it in items if it["kind"] == "creator"]
    prompt = f"""Brand: {b['name']} ({b['handle']}). Niche: {b['niche']}. Audience: {b['audience']}. Language: Tanzanian Swahili.

INSPIRATION THE OWNER LOVES:
{chr(10).join(lines) or '(none yet)'}

{('OUR OWN BEST POSTS:' + chr(10) + own) if own else ''}

Task: work out exactly WHY the best content works and turn it into a concrete playbook our agents can follow.
1. Open and study every image file listed above with the Read tool (they are post screenshots, carousel slides, video frames, covers).
   Look at: hook wording, words per slide, text size/hierarchy, layouts, use of photos/screenshots/faces, colour, pacing, CTA.
2. Study every transcript: HOW they speak (tone, sentence length, energy, slang, how they open, how they talk to the viewer),
   HOW they explain (structure, analogies, examples, proof), and the virality mechanics (hooks, open loops, rewatch/comment/save/share bait).
3. {('Research these creators on the web - their formats, the way they speak and explain, their best-performing videos and why they went viral: ' + ', '.join(creators)) if creators else 'Use web search to check what top creators in this niche are doing that works right now (formats, speaking style, hooks, virality tactics).'}
4. Write the playbook. Be specific and copyable (speaking_style / explanation_techniques / virality_tactics / script_templates
   must capture how the best creators talk and structure videos): hook formulas as fill-in templates written in Swahili, exact slide-by-slide
   structures, hard text limits, video pacing in seconds, design rules we can implement (layouts, number slides, screenshots),
   caption + CTA patterns, things to avoid. In "examples" put 5-8 short concrete before/after or model lines in Swahili.
Keep every rule short (one line)."""
    pb = llm.vision_json(prompt, "You are a world-class social media creative director and content strategist who has grown "
                                 "educational accounts to millions of followers. You are precise and practical.",
                         SCHEMA, dirs=[INSP, DATA / "media"], web=True)
    pb["learned_from"] = {"items": len(items), "images": n_img, "creators": creators, "t": time.time()}
    db.kv_set(f"playbook:{bid}", pb)
    db.log("creator-intel", f"playbook updated from {len(items)} inspirations ({n_img} images)", brand_id=bid)
    return pb


DESIGN_SCHEMA = {
    "type": "object",
    "properties": {
        "trends": {"type": "array", "items": {"type": "string"}},
        "carousel_ideas": {"type": "array", "items": {"type": "string"}},
        "animation_ideas": {"type": "array", "items": {"type": "string"}},
        "palettes": {"type": "array", "items": {"type": "string"}},
        "typography": {"type": "array", "items": {"type": "string"}},
        "sources": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["trends", "carousel_ideas", "animation_ideas", "palettes", "typography", "sources"],
    "additionalProperties": False,
}


def design_research(bid, focus: str = "") -> dict:
    """Design Research agent: studies public design galleries (Dribbble, Behance, Pinterest, Awwwards, Motion Array,
    Mobbin, Instagram design accounts) for current carousel + motion trends and turns them into rules we can build."""
    b = db.brand(bid)
    prompt = f"""Brand: {b['name']} - niche: {b['niche']}. Brand colours: {b['primary_color']}, {b['dark_color']}, {b['accent_color']}.
Focus from the owner: {focus or 'educational Instagram carousels and short explainer videos (Reels/TikTok)'}.

Research (web search + read public pages; do not copy any specific design) what top designers are doing RIGHT NOW on
Dribbble, Behance, Pinterest, Awwwards, Motion Array / Envato, Mobbin and well-known carousel/motion-design accounts:
- carousel layouts and slide systems that look premium and get saved/shared
- motion-graphics / kinetic-typography techniques for faceless explainer videos (transitions, text animation, pacing)
- colour usage, typography, depth/shadows, grids
Then translate it into ideas that can be produced by code (Pillow + ffmpeg): describe each idea concretely (layout, sizes,
positions, animation timing). In "sources" list the pages you used (URLs)."""
    res = llm.vision_json(prompt, "You are a senior motion and brand designer who researches design trends and explains them as "
                                  "buildable specs.", DESIGN_SCHEMA, web=True)
    pb = dict(get(bid))
    pb["design_research"] = res | {"t": time.time(), "focus": focus}
    pb["design_rules"] = list(dict.fromkeys((pb.get("design_rules") or []) + res["carousel_ideas"][:4]))[:14]
    pb["video_rules"] = list(dict.fromkeys((pb.get("video_rules") or []) + res["animation_ideas"][:4]))[:14]
    db.kv_set(f"playbook:{bid}", pb)
    db.log("design-research", f"design research done ({len(res['sources'])} sources)", brand_id=bid)
    return res
