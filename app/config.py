import os
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env", override=True)

DATA = ROOT / "data"
MEDIA = DATA / "media"
MEDIA.mkdir(parents=True, exist_ok=True)
DB_PATH = DATA / "sautitech.db"

MODEL = "claude-opus-5-5"

# Brand: blue + yellow
BLUE = (10, 61, 145)
BLUE_DARK = (6, 32, 84)
YELLOW = (255, 204, 0)
WHITE = (255, 255, 255)


def env(key: str, default: str = "") -> str:
    return os.getenv(key, default).strip()


def reload():
    load_dotenv(ROOT / ".env", override=True)


def flag(key: str, default=False) -> bool:
    return env(key, str(default)).lower() in ("1", "true", "yes", "on")


def num(key: str, default: int) -> int:
    try:
        return int(env(key, str(default)))
    except ValueError:
        return default
