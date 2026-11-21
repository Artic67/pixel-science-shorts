"""Smoke test of the phase 3 kit options: a 12 s sequence with the dark-key preset, stepped glows, a cut flash with
a match cut, 2 or more ambient layers per shot, a caption from frame 0, a scale-crossing zoom with a stepping scale
bar, and a tiled sprite group with variation and rim edges. Renders, encodes (silent), runs every gate and writes a
contact sheet. No reviewer.

Usage: python bk_refkit_smoke.py <out_dir>
"""
import json
import math
import sys
import types
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "scripts"))
sys.path.insert(0, str(KIT))

import archetypes  # noqa: E402
from psl import gates as G, refkit, write_json  # noqa: E402
from psl import craft  # noqa: E402,F401
from psl.render import encode, render_film  # noqa: E402
from psl.spec import resolve  # noqa: E402


# ---------------------------------------------------------------- a small demo archetype, registered at run time
def _herd_build(sc):
    W, H = sc.W, sc.H
    horizon = 300

    def sky(cv, t):
        cv.vgrad(-cv.ox, 0, cv.w, horizon, [(0, "navy"), (0.6, "indigo"), (1.0, "violet1")])
    sc.layer("sky", sky, depth=0.2)

    def hills(cv, t):
        for k, (y, col) in enumerate([(250, "violet0"), (275, "slate1"), (292, "mauve")]):
            pts = [(x, y + 10 * math.sin(x / (30 + 9 * k) + k)) for x in range(-cv.ox, cv.w, 6)]
            cv.poly(pts + [(cv.w, H + 40), (-cv.ox, H + 40)], col)
    sc.layer("hills", hills, depth=0.5)

    def ground(cv, t):
        cv.rect(-cv.ox, horizon, cv.w, H, "green0")
        rng = np.random.default_rng(4)
        for _ in range(260):
            cv.px(int(rng.integers(-cv.ox, W + cv.ox)), int(rng.integers(horizon + 2, H)), ["green1", "slate2", "teal"][int(rng.integers(3))])
    sc.layer("ground", ground, depth=1.0)

    def sprite(cv, x, y, variant, shift, t):
        """A small grazing animal: body, head, legs; 3 variants (head up, head down, tail); bob on twos."""
        body = shift.get("tan", "tan")
        sub = archetypes.Scene.canvas(sc)
        bob = int(round(2 * math.sin(t * 5.0)))
        x = x + int(round(6 * math.sin(t * 0.9)))                  # grazing walk back and forth
        sub.rect(x, y + bob, 14, 7, body)
        sub.rect(x + (12 if variant != 1 else 13), y - (3 if variant == 0 else -2) + bob, 5, 5, body)
        for lx in (1, 4, 9, 12):
            sub.rect(x + lx, y + 7 + bob, 1, 4 - (lx == 4 and int(t * 6) % 2), "umber")
        if variant == 2:
            sub.rect(x - 2, y + 1 + bob, 2, 1, body)
        refkit.rim_edge(sub, light=(1, -1), rim="cream0")
        cv.blit(sub, -cv.ox, -cv.oy)

    pos = [(30 + 52 * (k % 4), 340 + 34 * (k // 4)) for k in range(8)]
    refkit.tile_group(sc, "grazer", sprite, pos, variants=3, palette_shift=True, jitter_px=2, phase=True, depth=1.05,
                      shifts=[{}, {"tan": "ochre"}, {"tan": "taupe"}])
    sc.kind("sky", "hills", "ground", "grass", "grazer", "rock", "moon", "star")
    sc.light("moon", 18, color="cream0", intensity=0.25) if "moon" in sc.anchors else None
    sc.anchor("moon", (205, 120), depth=0.2)
    sc.anchor("subject", (110, 360))
    sc.subject(lambda t: (30, 330, 220, 420))
    sc.inside("herd", lambda t: (28, 330, 222, 420), (0, horizon, W, H))
    sc.particles("motes", (0, 200, W, 200), 30, vel=(2.0, -2.0), colors=("grey3",), twinkle=0.3)
    sc.secondary("grazing bob")
    sc.size("grazer", 2.0, 14.0)
    sc.lights(key="moon upper right", rim="cream rim on the herd", practicals=["moon glow"])
    sc.calm_y = 120


HERD = types.ModuleType("bk_smoke_herd")
HERD.NAME, HERD.DOC = "bk_smoke_herd", "smoke-test herd on a field (registered at run time, not in the library)"
HERD.PARAMS, HERD.CAMERAS = {}, {"rest": [], "drift": [], "push": []}
HERD.build = _herd_build


FILM = {
    "format": "pixel-science-short/1", "slug": "refkit-smoke", "title": "Kit smoke test", "seed": 3,
    "palette_preset": "dark-key", "accent": "orange",
    "caption": {"from_zero": True, "arrival": "in_place"}, "cuts": {"flash": {"frames": 2}},
    "audio": {"mood": "night", "seed": 1},
    "scenes": [
        {"id": "s1", "archetype": "terrain_diorama", "params": {"tod": "night", "subject": "cottage", "time_scale": 1.0}, "min_dur": 4.0,
         "voice": [{"id": "v1", "text": "A cottage glows at the foot of the hills tonight.",
                    "captions": [{"text": "A *COTTAGE* GLOWS"}]}],
         "ambient": [{"type": "particles"}, {"type": "drift", "y": 140}],
         "glow": [{"at": "cottage", "radius": 16, "steps": 3}],
         "zoom_macro": {"dir": "push", "t": [0.6, "end"], "zoom": [1.0, 1.4], "anchor": "cottage"}},
        {"id": "s2", "archetype": "human_scale", "params": {}, "min_dur": 4.0, "transition": "cut",
         "match": {"anchor": "subject"},
         "voice": [{"id": "v2", "text": "Step back and the person sets the scale for everything.",
                    "captions": [{"text": "THE *PERSON* SETS THE SCALE"}]}],
         "ambient": [{"type": "gauge"}, {"type": "idle"}],
         "glow": [{"at": "human_top", "radius": 10, "steps": 2}],
         "zoom_macro": {"dir": "pull", "t": [1.0, "end"], "zoom": [1.0, 2.0], "anchor": "human"}},
        {"id": "s3", "archetype": "bk_smoke_herd", "min_dur": 4.0, "transition": "cut",
         "voice": [{"id": "v3", "text": "A herd grazes, no two animals alike.",
                    "captions": [{"text": "NO TWO *ALIKE*"}]}],
         "ambient": [{"type": "drift", "y": 210, "colors": ["violet1", "slate2"], "speed": 8},
                     {"type": "particles", "region": [0, 300, 270, 160], "count": 70, "vel": [6.0, -4.0], "colors": ["gold", "cream0"]}],
         "glow": [{"at": "moon", "radius": 22, "steps": 4}]},
    ],
}


def contact_sheet(mp4, out, step=0.5):
    import subprocess
    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(mp4)],
                               capture_output=True, text=True).stdout)
    cells = []
    for t in np.arange(0, dur - 0.01, step):
        raw = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4), "-frames:v", "1", "-vf", "scale=270:480:flags=neighbor",
                              "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
        im = Image.fromarray(np.frombuffer(raw, np.uint8).reshape(480, 270, 3).copy())
        ImageDraw.Draw(im).text((3, 466), f"{t:4.1f}s", fill=(255, 255, 0))
        cells.append(im)
    cols = 6
    rows = (len(cells) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * 276, rows * 486), (30, 30, 30))
    for i, c in enumerate(cells):
        sheet.paste(c, ((i % cols) * 276, (i // cols) * 486))
    sheet.save(out)


def preset_check(out):
    """6 s, two shots, rendered once per palette preset; prints the brightness and new gates for each."""
    for preset in ("default", "dark-key"):
        film = {"format": "pixel-science-short/1", "slug": f"preset-{preset}", "title": "Preset check", "seed": 3,
                "palette_preset": preset, "kit_version": 2, "caption": {"from_zero": True, "arrival": "in_place"},
                "audio": {"mood": "calm", "seed": 1},
                "scenes": [dict(FILM["scenes"][0], min_dur=3.0, zoom_macro=None, glow=[{"at": "cottage", "radius": 16, "steps": 3}]),
                           dict(FILM["scenes"][1], min_dur=3.0, match=None, zoom_macro=None)]}
        for sc in film["scenes"]:
            sc.pop("zoom_macro", None)
            sc.pop("match", None)
            sc.get("params", {}).pop("tod", None)
        d = out / preset
        (d / "build").mkdir(parents=True, exist_ok=True)
        res, tl = resolve(film)
        paths, _ = render_film(res, d / "build", workers=1, log=lambda *_: None)
        mp4 = d / "build" / "check.mp4"
        encode(res, tl, paths, mp4, log=lambda *_: None)
        gates, _ = G.run_all(res, tl, paths, d, mp4, None)
        contact_sheet(mp4, d / "contact_sheet.png", step=1.0)
        for k in ("luma", "G37_caption_start", "G38_aliveness", "G39_label_legibility", "W2_cut_flash", "W3_glow_style"):
            g = gates[k]
            print(f"{preset:9s} {k:22s} {'FAIL' if not g['ok'] else ('flag' if g.get('flag') else 'pass'):5s} {g['detail'][:150]}")


def main():
    if len(sys.argv) > 2 and sys.argv[2] == "--presets":
        archetypes.load()
        preset_check(Path(sys.argv[1]))
        return
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "refkit-smoke")
    (out / "build").mkdir(parents=True, exist_ok=True)
    archetypes.load()
    archetypes.REGISTRY["bk_smoke_herd"] = HERD
    res, tl = resolve(FILM)
    write_json(out / "build" / "timeline.json", tl)
    paths, rendered = render_film(res, out / "build", workers=1, log=print)
    mp4 = out / "build" / "smoke.mp4"
    encode(res, tl, paths, mp4, log=print)
    gates, ctx = G.run_all(res, tl, paths, out, mp4, None)
    write_json(out / "build" / "gates.json", gates)
    contact_sheet(mp4, out / "contact_sheet.png")
    rows = []
    for k, g in gates.items():
        state = "FAIL" if not g["ok"] else ("flag" if g.get("flag") else "pass")
        rows.append((k, state, g["detail"][:160]))
    for r in rows:
        print(f"{r[0]:24s} {r[1]:5s} {r[2]}")
    mc = out / "build" / "match_cuts.json"
    if mc.exists():
        print("match cuts:", json.loads(mc.read_text())["scenes"])
    print(f"duration {tl['duration']:.2f} s; failed: {[r[0] for r in rows if r[1] == 'FAIL']}")


if __name__ == "__main__":
    main()
