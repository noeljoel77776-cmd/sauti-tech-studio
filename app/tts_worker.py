"""Runs inside .venv-tts (Chatterbox). Usage: python tts_worker.py job.json -> prints JSON [[wav, seconds], ...]
job = {"lang": "sw"|"en"|..., "texts": [...], "out_dir": str, "ref": str|null, "exaggeration": float, "cfg": float}"""
import json
import sys
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")


def main():
    job = json.loads(Path(sys.argv[1]).read_text())
    import torch
    import torchaudio as ta
    dev = job.get("device") or "cpu"  # CPU proved faster + more reliable than MPS for Chatterbox here

    lang = job.get("lang", "en")
    if False:  # the English-only model produced garbled audio on Apple MPS; the multilingual model handles en fine
        pass
    else:
        from chatterbox.mtl_tts import ChatterboxMultilingualTTS
        _load = torch.load  # checkpoints were saved on CUDA - map them to CPU first (patched after imports)

        def _cpu_load(*a, **k):
            if k.get("map_location") is None or "cuda" in str(k.get("map_location")):
                k["map_location"] = torch.device("cpu")
            return _load(*a, **k)
        torch.load = _cpu_load
        model = ChatterboxMultilingualTTS.from_pretrained(device=torch.device(dev))
        torch.load = _load
        gen = lambda t, **k: model.generate(t, language_id=lang, **k)
    out_dir = Path(job["out_dir"])
    out_dir.mkdir(parents=True, exist_ok=True)
    res = []
    kw = {"exaggeration": job.get("exaggeration", 0.6), "cfg_weight": job.get("cfg", 0.35)}
    if job.get("ref"):
        kw["audio_prompt_path"] = job["ref"]
    for i, text in enumerate(job["texts"]):
        torch.manual_seed(job.get("seed", 1234) + i)
        wav = gen(text, **kw)
        p = out_dir / f"vo_{i:02d}.wav"
        ta.save(str(p), wav.cpu(), model.sr)
        res.append([str(p), wav.shape[-1] / model.sr])
    print("RESULT " + json.dumps(res))


if __name__ == "__main__":
    main()
