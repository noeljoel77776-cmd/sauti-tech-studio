"""Voice agent - all LOCAL on the Mac, no API:
- Kokoro-82M (Apache-2.0, commercial OK): natural, creator-style voices for English, French, Spanish, Portuguese.
- Meta MMS-TTS (CC-BY-NC-4.0, non-commercial): Swahili and other African languages."""
import threading
from pathlib import Path
import numpy as np
from scipy.io import wavfile

_lock = threading.Lock()
_mms = {}
_kokoro = {}

# Kokoro voices that sound like popular creators / viral narrators
KOKORO_VOICES = {
    "am_michael": "Michael - confident male narrator (US)",
    "am_puck": "Puck - hype energetic male (US)",
    "am_fenrir": "Fenrir - deep storyteller male (US)",
    "af_heart": "Heart - warm natural female (US)",
    "af_bella": "Bella - bright energetic female (US)",
    "bm_george": "George - documentary male (UK)",
    "bf_emma": "Emma - smooth female (UK)",
    "ff_siwis": "Siwis - female (French)",
    "em_alex": "Alex - male (Spanish)",
    "ef_dora": "Dora - female (Spanish)",
    "pm_alex": "Alex - male (Portuguese)",
    "pf_dora": "Dora - female (Portuguese)",
}
KOKORO_LANG = {"en": ["am_michael", "am_puck", "am_fenrir", "af_heart", "af_bella", "bm_george", "bf_emma"],
               "fr": ["ff_siwis"], "es": ["em_alex", "ef_dora"], "pt": ["pm_alex", "pf_dora"]}


def voices_for(lang_code):
    out = []
    if lang_code in CHATTERBOX_LANGS:
        out.append({"id": "auto", "name": "★ Human (Chatterbox) - most natural; uses your cloned voice if uploaded"})
    if lang_code in KOKORO_LANG:
        out += [{"id": v, "name": KOKORO_VOICES[v]} for v in KOKORO_LANG[lang_code]]
    out.append({"id": "mms", "name": "Basic MMS voice (robotic, last resort)"})
    return out


def _kokoro_pipe(voice_id):
    lang = voice_id[0]  # a/b = US/UK English, f, e, p
    if lang not in _kokoro:
        from kokoro import KPipeline
        _kokoro[lang] = KPipeline(lang_code=lang, repo_id="hexgrad/Kokoro-82M")
    return _kokoro[lang]


def _mms_load(code):
    if code not in _mms:
        import torch
        from transformers import VitsModel, AutoTokenizer
        m = VitsModel.from_pretrained(f"facebook/mms-tts-{code}").eval()
        tok = AutoTokenizer.from_pretrained(f"facebook/mms-tts-{code}")
        m.speaking_rate = 1.1
        m.noise_scale = 0.6
        _mms[code] = (m, tok, torch)
    return _mms[code]


def _write(out: Path, audio: np.ndarray, sr: int) -> float:
    peak = float(np.max(np.abs(audio))) or 1.0
    pcm = (audio / peak * 0.92 * 32767).astype(np.int16)
    out.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(out, sr, pcm)
    return len(pcm) / sr


def synth(text: str, out: Path, voice_code: str = "swh", kokoro_voice: str | None = None, speed: float = 1.12) -> float:
    """Write a WAV for `text`; returns duration (s). Uses Kokoro when a kokoro_voice is given, else MMS(voice_code)."""
    with _lock:
        if kokoro_voice and kokoro_voice in KOKORO_VOICES:
            pipe = _kokoro_pipe(kokoro_voice)
            chunks = [np.asarray(a, dtype=np.float32) for _, _, a in pipe(text, voice=kokoro_voice, speed=speed)]
            return _write(out, np.concatenate(chunks) if chunks else np.zeros(2400, np.float32), 24000)
        m, tok, torch = _mms_load(voice_code)
        parts = [p.strip() for p in text.replace("!", ".").replace("?", ".").split(".") if p.strip()]
        pieces = []
        for p in parts or [text]:
            ids = tok(p, return_tensors="pt")
            with torch.no_grad():
                pieces += [m(**ids).waveform[0].cpu().numpy(), np.zeros(int(16000 * 0.15), dtype=np.float32)]
        return _write(out, np.concatenate(pieces), 16000)


# ---------- Chatterbox (MIT): most human-sounding, expressive, voice cloning; runs in .venv-tts ----------
import json as _json
import subprocess as _sp
from ..config import ROOT as _ROOT

TTS_PY = _ROOT / ".venv-tts" / "bin" / "python"
CHATTERBOX_LANGS = {"sw": "sw", "sheng": "sw", "en": "en", "fr": "fr", "es": "es", "pt": "pt"}


def chatterbox_ok():
    return TTS_PY.exists() and _sp.run([str(TTS_PY), "-c", "import chatterbox"], capture_output=True).returncode == 0


def synth_many(texts, out_dir: Path, engine="auto", lang="sw", ref=None, energy=0.6, voice_code="swh",
               kokoro_voice=None, speed=1.12, seed=1234):
    """Synthesize a list of lines; returns [(wav_path, seconds)]. Chatterbox first, Kokoro/MMS as fallback."""
    out_dir.mkdir(parents=True, exist_ok=True)
    if engine in ("auto", "chatterbox") and lang in CHATTERBOX_LANGS and chatterbox_ok():
        job = out_dir / "tts_job.json"
        job.write_text(_json.dumps({"lang": CHATTERBOX_LANGS[lang], "texts": texts, "out_dir": str(out_dir),
                                    "ref": ref if ref and Path(ref).exists() else None,
                                    "exaggeration": energy, "cfg": 0.3 if energy >= 0.6 else 0.45, "seed": seed}))
        with _lock:
            p = _sp.run([str(TTS_PY), str(_ROOT / "app" / "tts_worker.py"), str(job)], capture_output=True, text=True, timeout=1800)
        line = next((l for l in p.stdout.splitlines() if l.startswith("RESULT ")), None)
        if line:
            return [(w, d) for w, d in _json.loads(line[7:])]
    res = []
    for i, t in enumerate(texts):
        p = out_dir / f"vo_{i:02d}.wav"
        res.append((str(p), synth(t, p, voice_code=voice_code, kokoro_voice=kokoro_voice, speed=speed)))
    return res


def config_for(brand: dict) -> dict:
    """Voice settings for a brand: engine (auto/chatterbox/kokoro voice id/mms), cloned voice sample, energy."""
    from ..languages import get as lang
    code = brand.get("language") or "sw"
    v = brand.get("voice") or "auto"
    cfg = {"lang": code, "ref": brand.get("voice_ref") or None, "energy": float(brand.get("voice_energy") or 0.6),
           "voice_code": lang(code)["voice"]}
    if v in KOKORO_VOICES:
        cfg.update(engine="kokoro", kokoro_voice=v)
    elif v == "mms":
        cfg.update(engine="mms")
    else:
        cfg.update(engine="auto")
        if code in KOKORO_LANG:
            cfg["kokoro_voice"] = KOKORO_LANG[code][0]  # fallback if Chatterbox unavailable
    return cfg
