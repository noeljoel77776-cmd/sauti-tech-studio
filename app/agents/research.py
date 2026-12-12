"""Researcher + Writer/Creative Director (multi-language, follows the learned creator playbook)."""
from .. import llm
from ..languages import get as lang
from . import playbook

S = {"type": "string"}
SLIDE = {
    "type": "object",
    "properties": {
        "type": {"type": "string", "enum": ["cover", "point", "stat", "steps", "compare", "versus", "warning", "quote", "image", "cta"]},
        "heading": {"type": "string", "description": "max 6 words"},
        "body": {"type": "string", "description": "max 16 words; empty for stat/steps/compare if not needed"},
        "emoji": S,
        "stat": {"type": "string", "description": "for type=stat: the big number e.g. '270M', '3x', '0 TSh'; else empty"},
        "items": {"type": "array", "items": S, "description": "for steps/warning: 2-4 items, max 6 words each; else []"},
        "left_title": S, "left": S, "right_title": S, "right": S,
        "visual": {"type": "string", "enum": ["none", "screenshot", "source_image"],
                   "description": "screenshot = official page/product; source_image = the news photo. Use on cover/image slides."},
    },
    "required": ["type", "heading", "body", "emoji", "stat", "items", "left_title", "left", "right_title", "right", "visual"],
    "additionalProperties": False,
}
SCENE = {
    "type": "object",
    "properties": {
        "voiceover": {"type": "string", "description": "ONE spoken sentence, max 9 words (2-3 s), natural spoken style"},
        "on_screen": {"type": "string", "description": "max 4 words; the key number/keyword - do NOT repeat the spoken words"},
        "emoji": S,
        "visual": {"type": "string", "enum": ["emoji", "stat", "screenshot", "source_image", "text"]},
        "stat": S,
        "animation": {"type": "string", "enum": ["zoom_in", "zoom_out", "pan_left", "pan_right", "pop"]},
    },
    "required": ["voiceover", "on_screen", "emoji", "visual", "stat", "animation"],
    "additionalProperties": False,
}
PLAN_SCHEMA = {
    "type": "object",
    "properties": {
        "safe_to_post": {"type": "boolean"},
        "confidence": {"type": "integer", "description": "0-100 that the facts are correct"},
        "title_sw": {"type": "string", "description": "short catchy title in the content language, max 7 words"},
        "hook_sw": {"type": "string", "description": "scroll-stopping hook line, max 12 words"},
        "slides": {"type": "array", "items": SLIDE, "description": "7-9 slides; first type=cover, last type=cta; vary the types"},
        "scenes": {"type": "array", "items": SCENE, "description": "8-11 scenes, 25-38 s total; scene 1 = the hook"},
        "caption_sw": {"type": "string"},
        "hashtags": {"type": "array", "items": S},
        "cta_keyword": {"type": "string", "description": "ONE uppercase word people comment to get the link"},
        "dm_text_sw": {"type": "string", "description": "friendly DM with {link} placeholder"},
        "resource_url": {"type": "string", "description": "best official URL (product page / source)"},
        "offer_idea": S,
    },
    "required": ["safe_to_post", "confidence", "title_sw", "hook_sw", "slides", "scenes", "caption_sw", "hashtags",
                 "cta_keyword", "dm_text_sw", "resource_url", "offer_idea"],
    "additionalProperties": False,
}

WRITER = """You are the head writer + creative director of {name} ({handle}), a fast-growing {niche} account.
Audience: {audience}. CONTENT LANGUAGE: {lang_name}. Style: {lang_style}
All on-screen text, voice-over, caption and DM are in that language (field names ending in _sw are just names).

{playbook}

HARD RULES (quality bar = top 1% creators):
- Slide 1 (type cover): the hook only, max 8 words, curiosity gap, visual = source_image or screenshot when it helps.
- One idea per slide. Heading max 6 words. Body max 16 words. Never a wall of text.
- Vary layouts: use at least one 'stat' (big number), one 'steps' or 'warning' list, and one 'compare' or 'image' where it fits.
- 'compare' = BAD/OLD (left, gets a red X) vs GOOD/NEW (right, gets a check). For a neutral A-vs-B use 'versus'.
- 'warning' items are ONLY things NOT to do. Put the safe action in a 'steps' or 'point' slide instead.
- No emoji or symbols (arrows, check marks) inside heading/body/items text - emojis go only in the emoji field.
- Every number must be consistent across slides, script and caption; say where a benchmark number comes from.
- Make far-away numbers local (convert dollars to TSh approx., everyday analogies like bajaji vs taxi, bando, M-Pesa).
- The CTA must give a strong reason to comment (a free useful thing in DM), and the keyword must match what the slide says.
- Save-worthy value: concrete steps, numbers, names, what to do now.
- Video: 9-12 scenes, ONE short sentence each (max 9 words, about 2-3 seconds spoken), 25-35 seconds total.
- Scene 1 starts DIRECTLY with the claim - never with a greeting ("Mambo", "Hello guys", "Habari").
- on_screen text must ADD to the voice (the key number/keyword), never repeat the spoken words., new visual each scene, hook in scene 1, show the real thing
  (screenshot/source_image) by scene 2-3, end with a question or comment-keyword CTA. Total 30-45 seconds.
- VOICE-OVER MUST SOUND HUMAN, like a charismatic creator talking to a friend - NOT a robot, news reader or teacher:
  colloquial words and contractions, direct "you", rhetorical questions, small reactions ("Eeh!", "Kweli kabisa", "Wait..."),
  mix very short punchy lines with a slightly longer one, commas and "..." where a person would pause, emphasis words in CAPS
  sparingly. Never read a list robotically; never use formal connectors ("Aidha", "Hivyo basi", "Furthermore").
- Voice-over is read by text-to-speech: write numbers as words, no emojis/hashtags/symbols/abbreviations.
- Keep real brand names (they appear in captions). Avoid jargon (BPO, SaaS, API) in speech - say it in everyday words.
- Truth: only facts supported by the research. If thin or conflicting set safe_to_post=false."""


def research_topic(topic: dict, brand: dict) -> str:
    return llm.research(
        f"Topic: {topic['title']}\nSource: {topic['url']}\nAngle: {topic.get('summary', '')}\n\n"
        f"Research this story for a {brand.get('niche')} creator. Give me: what happened (plain facts, dates, who), "
        f"why it matters for {brand.get('audience')}, how to use it or what to do (if a tool/app), availability/price in Africa if known, "
        "any risks or scams, 3 surprising facts with numbers, and the official link. Under 500 words, bullet points, cite sources.",
        system="You are a careful tech researcher. Verify with web search; prefer official and reputable sources. Mark anything unconfirmed.",
    )


def tighten(plan: dict, max_words: int = 10) -> dict:
    """Hard pacing rule: every scene is ONE short line (~2-3 s). Long lines are split into extra beats."""
    out = []
    for sc in plan["scenes"]:
        words = sc["voiceover"].split()
        if len(words) <= max_words:
            out.append(sc)
            continue
        def split(ws):
            if len(ws) <= max_words:
                return [ws]
            mid = len(ws) / 2
            cuts = [i + 1 for i, w in enumerate(ws[:-2]) if w[-1:] in ",.;:?!" and i >= 2]
            cut = min(cuts, key=lambda i: abs(i - mid)) if cuts else int(mid)
            return split(ws[:cut]) + split(ws[cut:])
        chunks = split(words)
        for k, ch in enumerate(chunks):
            beat = dict(sc)
            beat["voiceover"] = " ".join(ch)
            if k > 0:  # new beat: punchy keyword card instead of repeating the same visual
                key = [w.strip(",.?!:;") for w in ch if any(c.isdigit() for c in w)] or \
                      sorted((w.strip(",.?!:;") for w in ch), key=len, reverse=True)[:1]
                beat.update(visual="text", on_screen=" ".join(key[:3]).upper(), media=None, stat="")
            out.append(beat)
    plan["scenes"] = out
    return plan


def write_plan(topic: dict, notes: str, brand: dict, feedback: str = "") -> dict:
    L = lang(topic.get("language") or brand.get("language"))
    extra = f"\n\nREVISION REQUEST (apply it fully): {feedback}" if feedback else ""
    return tighten(llm.json_call(
        f"Topic: {topic['title']}\n\nRESEARCH NOTES:\n{notes}\n\n"
        "Create the carousel, the animated video script and the growth/monetization package." + extra,
        system=WRITER.format(name=brand["name"], handle=brand["handle"], niche=brand.get("niche") or "tech",
                             audience=brand.get("audience") or "young East Africans", lang_name=L["name"],
                             lang_style=L["style"], playbook=playbook.as_prompt(playbook.get(brand["id"]))),
        schema=PLAN_SCHEMA, effort="high"))
