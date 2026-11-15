"""Pixel Science Lab engine: palette, drawing, scenes, audio, gates. Needs numpy and Pillow plus ffmpeg."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ENGINE_VERSION = "1"


def preset():
    return json.loads((ROOT / "formats" / "preset.json").read_text(encoding="utf-8"))


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
