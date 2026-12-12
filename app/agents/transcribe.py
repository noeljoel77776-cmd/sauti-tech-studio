"""Local speech-to-text (faster-whisper) - used to learn HOW creators speak from uploaded videos."""
import subprocess
import threading
import numpy as np

_lock = threading.Lock()
_model = None


def transcribe(path: str, size: str = "small") -> str:
    global _model
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    if not raw:
        return ""
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(size, device="cpu", compute_type="int8")
        segs, _ = _model.transcribe(audio, vad_filter=True)
        return " ".join(s.text.strip() for s in segs)


def word_times(path: str, size: str = "small"):
    """[(start, end), ...] for each spoken word."""
    global _model
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-ac", "1", "-ar", "16000", "-f", "s16le", "-"],
                         capture_output=True).stdout
    if not raw:
        return []
    audio = np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0
    with _lock:
        if _model is None:
            from faster_whisper import WhisperModel
            _model = WhisperModel(size, device="cpu", compute_type="int8")
        segs, _ = _model.transcribe(audio, word_timestamps=True, vad_filter=False)
        return [(w.start, w.end) for s in segs for w in (s.words or [])]
