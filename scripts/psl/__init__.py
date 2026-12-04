"""Pixel Science Lab engine: palette, drawing, scenes, audio, gates. Needs numpy and Pillow plus ffmpeg."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
ENGINE_VERSION = "1"


_FILM_OVERRIDES = {}


def set_film_overrides(brief):
    """Per-film format from brief.json. "format" names a preset format ("standard", "tight"), which sets the word
    and duration windows; "format_overrides" may then change only the script word window and the duration window:
    {"script": {"words": [lo, hi]}, "duration_s": {"min": a, "max": b}}."""
    _FILM_OVERRIDES.clear()
    name = (brief or {}).get("format")
    if name:
        fmts = json.loads((ROOT / "formats" / "preset.json").read_text(encoding="utf-8")).get("formats", {})
        if name not in fmts:
            raise ValueError(f"brief.json format '{name}' is not one of {sorted(fmts)}")
        _FILM_OVERRIDES["format"] = name
        _FILM_OVERRIDES["words"] = list(fmts[name]["words"])
        _FILM_OVERRIDES["duration_s"] = dict(fmts[name]["duration_s"])
    o = (brief or {}).get("format_overrides") or {}
    words = (o.get("script") or {}).get("words")
    if words is not None:
        lo, hi = (int(x) for x in words)
        if not 0 < lo <= hi:
            raise ValueError("format_overrides.script.words must be [lo, hi] with 0 < lo <= hi")
        _FILM_OVERRIDES["words"] = [lo, hi]
    dur = o.get("duration_s")
    if dur is not None:
        lo, hi = float(dur["min"]), float(dur["max"])
        if not 0 < lo <= hi:
            raise ValueError("format_overrides.duration_s needs 0 < min <= max")
        _FILM_OVERRIDES["duration_s"] = {"min": lo, "max": hi}
    return dict(_FILM_OVERRIDES)


def preset():
    p = json.loads((ROOT / "formats" / "preset.json").read_text(encoding="utf-8"))
    if "words" in _FILM_OVERRIDES:
        p["script"]["words"] = list(_FILM_OVERRIDES["words"])
    if "duration_s" in _FILM_OVERRIDES:
        p["duration_s"] = {**p["duration_s"], **_FILM_OVERRIDES["duration_s"]}
    p["format_name"] = _FILM_OVERRIDES.get("format", p.get("default_format", "standard"))
    return p


def film_format(name=None):
    """The named format of the current film (brief.json "format", else the preset default), with its name."""
    p = preset()
    name = name or p["format_name"]
    fmts = p.get("formats", {})
    if name not in fmts:
        raise ValueError(f"format '{name}' is not one of {sorted(fmts)}")
    return dict(fmts[name], name=name, words=p["script"]["words"] if name == p["format_name"] else fmts[name]["words"])


def read_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def write_json(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
