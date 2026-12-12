"""Creative Director: looks at the finished slides + video frames like a top creator's editor would, scores them
against the playbook, and returns concrete fixes. Pipeline sends weak posts back for one rewrite."""
import json
import subprocess
from pathlib import Path
from .. import llm
from ..config import DATA
from . import playbook

PASS_SCORE = 80
SCHEMA = {
    "type": "object",
    "properties": {
        "score": {"type": "integer", "description": "0-100 overall: would this perform like a top-1% creator post?"},
        "hook": {"type": "integer"}, "clarity": {"type": "integer"}, "design": {"type": "integer"},
        "virality": {"type": "integer"}, "language": {"type": "integer", "description": "naturalness of the language"},
        "notes": {"type": "array", "items": {"type": "string"}, "description": "max 6 short observations"},
        "fix_instructions": {"type": "string", "description": "precise rewrite instructions for the writer (empty if great)"},
    },
    "required": ["score", "hook", "clarity", "design", "virality", "language", "notes", "fix_instructions"],
    "additionalProperties": False,
}


def frames(video: str, out_dir: Path, n=4):
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for i, t in enumerate([1.0, 6.0, 14.0, 24.0][:n]):
        p = out_dir / f"review_{i}.jpg"
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(t), "-i", video, "-frames:v", "1",
                        "-vf", "scale=540:-1", p])
        if p.exists():
            paths.append(str(p))
    return paths


def review(plan: dict, slides: list[str], video: str | None, brand: dict) -> dict:
    vf = frames(video, Path(video).parent) if video else []
    script = "\n".join(f"{i + 1}. {s['voiceover']}" for i, s in enumerate(plan["scenes"]))
    prompt = f"""Review this post for {brand['name']} ({brand['niche']}; audience {brand['audience']}; language code {brand.get('language') or 'sw'}).

Carousel slide images (open each with Read): {', '.join(slides)}
Video frames (open each with Read): {', '.join(vf)}
Video voice-over script:
{script}
Caption:
{plan['caption_sw']}

Judge it like the editor of a top-1% creator: Is slide 1 / the first 1.5 s a real scroll-stopper? One idea per slide?
Readable at phone size? Too much text anywhere? Visual variety (stat, steps, screenshot, photo)? Does the script sound like a
real creator talking (natural, energetic, local) or like a robot/teacher? Open loop, payoff, comment/save/share bait?
Is the language natural for the audience? Any factual over-claim?
Score each 0-100. In fix_instructions write exact changes (which slide/scene, new wording) - empty if it is already great."""
    return llm.vision_json(prompt, "You are a demanding creative director for viral educational content. Be honest and specific.\n\n"
                           + playbook.as_prompt(playbook.get(brand["id"])), SCHEMA, dirs=[DATA / "media"])
