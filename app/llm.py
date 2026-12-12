"""Brain = Claude Code itself (your normal Claude login/subscription). No API key needed.
Each step runs `claude -p` headless; research may use WebSearch/WebFetch; answers come back as schema-checked JSON."""
import json
import shutil
import subprocess
from pathlib import Path
from .config import DATA

WORKDIR = DATA / "claude_work"
WORKDIR.mkdir(parents=True, exist_ok=True)


def claude_bin():
    return shutil.which("claude") or str(Path.home() / ".local/bin/claude")


def _run(prompt, system, schema=None, tools="", timeout=900, dirs=()):
    cmd = [claude_bin(), "-p", prompt, "--output-format", "json", "--no-session-persistence",
           "--strict-mcp-config", "--append-system-prompt", system, "--tools", tools]
    for d in dirs:
        cmd += ["--add-dir", str(d)]
    if tools:
        cmd += ["--allowedTools", tools]
    if schema:
        cmd += ["--json-schema", json.dumps(schema)]
    p = subprocess.run(cmd, cwd=WORKDIR, capture_output=True, text=True, timeout=timeout)
    try:
        out = json.loads(p.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"Claude Code failed: {(p.stderr or p.stdout)[-400:]}")
    if out.get("is_error") or out.get("subtype") != "success":
        raise RuntimeError(f"Claude Code error: {str(out.get('result') or out.get('subtype'))[:400]}")
    return out


def research(prompt: str, system: str, max_searches: int = 6) -> str:
    out = _run(prompt + f"\n\nUse at most {max_searches} web searches. Reply with the research notes only.",
               system, tools="WebSearch,WebFetch", timeout=1200)
    return out.get("result", "")


def json_call(prompt: str, system: str, schema: dict, effort: str = "high") -> dict:
    out = _run(prompt, system, schema=schema)
    data = out.get("structured_output")
    if data is None:
        data = json.loads(out.get("result", "{}"))
    return data


def vision_json(prompt: str, system: str, schema: dict, dirs=(), web=False, timeout=1500) -> dict:
    """Like json_call, but Claude may open image files (Read) under `dirs` and optionally search the web."""
    tools = "Read,Glob" + (",WebSearch,WebFetch" if web else "")
    out = _run(prompt, system, schema=schema, tools=tools, timeout=timeout, dirs=dirs)
    data = out.get("structured_output")
    return data if data is not None else json.loads(out.get("result", "{}"))


def status() -> str:
    """'ok' if Claude Code is installed and logged in."""
    try:
        r = json_call("Reply ok.", "Answer briefly.", {"type": "object", "properties": {"ok": {"type": "boolean"}},
                                                         "required": ["ok"], "additionalProperties": False})
        return "ok (Claude Code login)" if r.get("ok") else "unexpected reply"
    except Exception as e:
        return f"error: {str(e)[:200]}"
