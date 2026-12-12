"""Greenlight agent: quality checks BEFORE anything is generated or rendered.
  1. topic_gate  - is this topic worth making? (trend strength, audience fit, freshness, hook potential, risk)
  2. hook agent  - writes 7 hooks with proven formulas, scores them, applies the strongest
  3. script_gate - scores the written script (hook, clarity, virality, accuracy, human sound) before visuals/render"""
from .. import llm
from . import playbook
from ..languages import get as lang

TOPIC_MIN = 60
SCRIPT_MIN = 80

TOPIC_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"}, "trend": {"type": "integer"}, "audience_fit": {"type": "integer"},
        "freshness": {"type": "integer"}, "hook_potential": {"type": "integer"},
        "risk": {"type": "integer", "description": "0 = safe, 100 = very risky (misinformation, sensitive, legal)"},
        "verdict": {"type": "string", "enum": ["go", "maybe", "skip"]},
        "reason": {"type": "string"}, "best_angle": {"type": "string"},
    },
    "required": ["score", "trend", "audience_fit", "freshness", "hook_potential", "risk", "verdict", "reason", "best_angle"],
    "additionalProperties": False,
}
SCRIPT_SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer"}, "hook": {"type": "integer"}, "clarity": {"type": "integer"},
        "virality": {"type": "integer"}, "accuracy": {"type": "integer"}, "language": {"type": "integer"},
        "human_sound": {"type": "integer", "description": "0-100: does the voice-over sound like a real person talking (not a robot/teacher)?"},
        "notes": {"type": "array", "items": {"type": "string"}},
        "fixes": {"type": "string", "description": "exact rewrite instructions; empty if ready"},
    },
    "required": ["score", "hook", "clarity", "virality", "accuracy", "language", "human_sound", "notes", "fixes"],
    "additionalProperties": False,
}
HOOK_SCHEMA = {
    "type": "object",
    "properties": {
        "candidates": {"type": "array", "items": {"type": "object", "properties": {
            "formula": {"type": "string"}, "spoken": {"type": "string", "description": "first spoken line, max 9 words, no greeting"},
            "on_screen": {"type": "string", "description": "max 6 words, punchy"}, "score": {"type": "integer"}},
            "required": ["formula", "spoken", "on_screen", "score"], "additionalProperties": False}},
        "best": {"type": "integer", "description": "index of the strongest candidate"},
        "title": {"type": "string", "description": "cover title for the carousel, max 7 words, matches the best hook"},
        "hook_line": {"type": "string", "description": "cover sub-line, max 12 words"},
        "loop_line": {"type": "string", "description": "a last spoken line that pays off the hook / loops back, max 16 words"},
    },
    "required": ["candidates", "best", "title", "hook_line", "loop_line"], "additionalProperties": False,
}


def topic_gate(topic, brand):
    return llm.json_call(
        f"Brand: {brand['name']} - niche {brand['niche']}; audience {brand['audience']}.\n"
        f"Candidate topic: {topic['title']}\nSource: {topic.get('source')} {topic.get('url')}\nAngle: {topic.get('summary') or ''}\n\n"
        "Should we spend effort making a carousel + video on this? Score 0-100 each: trend (is it hot NOW), audience_fit, "
        "freshness (not already overdone), hook_potential (can it stop the scroll), risk (higher = riskier). "
        "score = overall worth-making. verdict go (>=70) / maybe / skip (<60 or risky). Give the best angle in one line.",
        "You are a ruthless content strategist who only greenlights topics that can grow the account.", TOPIC_SCHEMA, effort="low")


def best_hook(plan, topic, notes, brand):
    L = lang(topic.get("language") or brand.get("language"))
    pb = playbook.get(brand["id"])
    res = llm.json_call(
        f"Topic: {topic['title']}\nLanguage: {L['name']} - {L['style']}\nCurrent first line: {plan['scenes'][0]['voiceover']}\n"
        f"Key facts:\n{notes[:2500]}\n\nHOOK FORMULAS THAT WORK:\n- " + "\n- ".join(pb.get("hook_formulas", [])[:8]) +
        "\n\nWrite 7 different hooks (each a different formula: shock stat, curiosity gap, direct benefit, warning, "
        "contrarian, question, story/POV). The first word must already be the claim - NO greeting (no 'Mambo', 'Habari', 'Hey guys'). Max 9 spoken words. Must be TRUE to the facts, spoken naturally like a creator (not clickbait the video "
        "can't pay off), scroll-stopping within 1.5 seconds. Score each 0-100 honestly and pick the best. "
        "Also write the loop_line: the final spoken line that pays off the hook and invites a comment.",
        "You are the best hook writer on short-form video. You write in the requested language.", HOOK_SCHEMA, effort="medium")
    b = res["candidates"][max(0, min(res["best"], len(res["candidates"]) - 1))]
    plan["scenes"][0]["voiceover"], plan["scenes"][0]["on_screen"] = b["spoken"], b["on_screen"]
    plan["title_sw"], plan["hook_sw"] = res["title"], res["hook_line"]
    if res.get("loop_line") and len(plan["scenes"]) > 2:
        plan["scenes"][-1]["voiceover"] = res["loop_line"]
    plan["hook_candidates"] = res["candidates"]
    from .research import tighten
    return tighten(plan)


def script_gate(plan, brand, topic):
    L = lang(topic.get("language") or brand.get("language"))
    slides = "\n".join(f"{i + 1}. [{s['type']}] {s['heading']} | {s['body']} {s.get('stat') or ''} {' / '.join(s.get('items') or [])}"
                       for i, s in enumerate(plan["slides"]))
    script = "\n".join(f"{i + 1}. {s['voiceover']}   [screen: {s['on_screen']}]" for i, s in enumerate(plan["scenes"]))
    return llm.json_call(
        f"Language: {L['name']}. Audience: {brand['audience']}.\n\nCAROUSEL:\n{slides}\n\nVIDEO SCRIPT:\n{script}\n\nCAPTION:\n{plan['caption_sw']}\n\n"
        "Score before we spend time rendering. ALL scores are 0-100. human_sound: read the script out loud in your head - does it sound like a real, "
        "charismatic creator talking to a friend (natural rhythm, reactions, questions, direct 'you'), or like a robot / news "
        "reader / teacher? Check facts are consistent. In fixes, give exact line-by-line rewrites.",
        "You are a tough script editor for viral short-form video.\n\n" + playbook.as_prompt(playbook.get(brand["id"])),
        SCRIPT_SCHEMA, effort="medium")
