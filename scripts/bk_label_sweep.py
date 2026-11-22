"""bk_label_sweep: every text an archetype draws by itself (layer text and screen-fixed labels, not film annotations),
with its glyph height at 1080x1920, from short probe renders that switch each label on.
Usage: python scripts/bk_label_sweep.py [KIT_ROOT] [--out table.md]   (KIT_ROOT lets an older checkout be swept)"""
import argparse
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("kit", nargs="?", default=str(Path(__file__).resolve().parents[1]))
ap.add_argument("--out")
a = ap.parse_args()
sys.path.insert(0, str(Path(a.kit) / "scripts"))
sys.path.insert(0, str(Path(a.kit)))

import archetypes  # noqa: E402
from psl import render  # noqa: E402

OUT_SCALE = 4
LONG_ITEMS = [{"kind": "tree", "height_m": 20, "label": "OAK"}, {"kind": "house", "height_m": 8, "label": "HOUSE"}]
PROBES = {
    "bk_sun_interior": [{"mode": "cutaway"}, {"mode": "walk"}, {"mode": "race"}, {"mode": "range"}, {"mode": "travel"},
                        ("zoom", {"mode": "zoom"}, [{"param": "zoom_log", "keys": [[0, 0], [1.5, 0.9, "linear"]]}])],
    "bk_tmd_tower": [{"view": "damper"}, {"view": "damper", "rest_marks": True, "mode": "sim"}, {"view": "tower"},
                     {"view": "twin"}, {"view": "damper", "slowmo": 1.0}],
    "harbor_skyline": [{"damper_inset": True, "inset_style": "panel", "inset_peak_s": 0.3, "inset_in_s": 0.1},
                       {"damper_inset": True}],
    "human_scale": [{"ruler": True, "items": LONG_ITEMS}, {"ruler": True, "ruler_side": "left", "span_m": 2.5}],
    "data_world": [{}],
    "microscope_cell": [{}, {"bar_px": 36, "scale_label": "20 MICROMETRES"}],
}


def sweep():
    mods = archetypes.load()
    rows = {}
    for name in sorted(mods):
        for probe in PROBES.get(name, [{}]):
            tag, params, motion = (probe if isinstance(probe, tuple) else (None, probe, []))
            spec = {"id": "p", "archetype": name, "dur": 1.5, "frames": 36, "params": params, "motion": motion}
            try:
                _, meta = render.render_scene(spec, {"kit_version": 2, "seed": 1})
            except Exception as e:                       # a probe the archetype refuses (unknown view, say)
                rows.setdefault((name, f"(probe {params} failed: {type(e).__name__})"), None)
                continue
            for items in (meta.get("layer_text_log") or {}).values():
                for src, (x0, y0, x1, y1), text in items:
                    key = (name, text if not any(ch.isdigit() for ch in text) or len(text) > 10 else _shape(text))
                    h = (y1 - y0) * OUT_SCALE
                    rows[key] = h if rows.get(key) is None else min(rows[key], h)
    return rows


def _shape(text):
    """Group numbers that change per frame ('27 STEPS', '0.5') by their shape."""
    import re
    return re.sub(r"\d", "9", text)


def main():
    rows = sweep()
    lines = ["| Archetype | Label | Glyph px at 1080x1920 | 32 px |", "|---|---|---|---|"]
    for (name, text), h in sorted(rows.items()):
        lines.append(f"| {name} | {text} | {'' if h is None else h} | {'' if h is None else ('yes' if h >= 32 else 'NO')} |")
    md = "\n".join(lines) + "\n"
    if a.out:
        Path(a.out).write_text(md, encoding="utf-8")
    print(md)
    bad = sum(1 for h in rows.values() if h is not None and h < 32)
    print(f"labels: {sum(1 for h in rows.values() if h is not None)}, under 32 px: {bad}")


if __name__ == "__main__":
    main()
