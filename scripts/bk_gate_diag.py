"""bk_gate_diag: load a built film from its cache and print where the failing picture gates sample, next to the cuts
and the cut-flash frames. Usage: python scripts/bk_gate_diag.py FILM_DIR"""
import json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np
from psl import render, gates as G, refgates as RG, refkit, read_json

d = Path(sys.argv[1]); b = d / "build"
res = read_json(b / "film.resolved.json"); tl = read_json(b / "timeline.json")
paths, rendered = render.render_film(res, b, log=lambda *_: None)
c = G.Ctx(res, tl, paths, d)
fps = c.fps
fl = refkit.flash_settings(res, c.pal)
nfl = fl[0] if fl else 0
flash = []
for s in tl["scenes"][1:]:
    if s.get("transition", "cut") == "cut":
        f0 = int(round(s["t"] * fps)); flash += list(range(f0, f0 + nfl))
print("cuts (s):", [round(x / fps, 3) for x in c.cuts]); print("flash frames:", flash, "=", [round(f / fps, 3) for f in flash])
gd = json.loads((b / "gates.json").read_text())["gates"]
# motion floor windows
d_ = G._mad_series(c)
print("\nmotion_floor low windows:", gd["motion_floor"].get("low"))
# luma: which sampled frames are flash
for s in tl["scenes"]:
    a = int(round(s["t"] * fps)); idx = list(range(a, a + s["frames"], 3))
    H, W = c.final.shape[1:]
    L = c.L(c.final[idx]); ys, xs = slice(int(H*.3), int(H*.7)), slice(int(W*.3), int(W*.7))
    nonfl = [i for i in idx if i not in flash]
    L2 = c.L(c.final[nonfl])
    print(f"luma {s['id']}: samples {len(idx)} flash-in-sample {[i for i in idx if i in flash]} mean/centre {L.mean():.1f}/{L[:,ys,xs].mean():.1f} without flash {L2.mean():.1f}/{L2[:,ys,xs].mean():.1f}")
# caption_safe sample frames
print()
for cap in tl["captions"]:
    f = int(round((cap["t"] + cap["end"]) / 2 * fps))
    near = min(abs(f - x) for x in c.cuts)
    print(f"caption '{cap['text'][:26]}' scene {cap['scene']} sample {f/fps:.2f}s frames-from-cut {near}")
# G39
clip = RG.Clip.from_ctx(c, b / "film.mp4")
occ = {}
for f, box, text, sid in clip.labels:
    occ.setdefault((sid, text), []).append((f, box))
for (sid, text), o in occ.items():
    if text.startswith("39 STEPS") or text.startswith("0.09"):
        f, box = o[len(o) // 2]
        print("G39", sid, text, "frames", [x[0] for x in o], "mid", f, f/fps, "box", box, RG.label_metrics(c.clean[f], box, c.pal), "final:", RG.label_metrics(c.final[f], box, c.pal))


if len(sys.argv) > 2:
    from PIL import Image
    out = Path(sys.argv[2])
    cfg = c.p["caption"]
    print("caption cfg top_y", cfg["top_y"], "pad", cfg["band_pad_y"], "pitch", cfg["line_pitch"])
    from psl.captions import render as caption_render
    for cap in tl["captions"]:
        f = int(round((cap["t"] + cap["end"]) / 2 * fps))
        r = caption_render(cap["text"], c.pal, cfg, (c.final.shape[2], c.final.shape[1]))
        from psl import lookgates as LG
        rep = LG.caption_zone_report(c.L(c.clean[f]), r["band"], [])
        print("band", cap["scene"], r["band"], rep)
    for name, t in (("s5_0p09", 18.67), ("s4_cap", 13.04), ("s9_cap", 43.62), ("s10_cap", 45.67), ("s7_race", 27.0), ("s5_still", 18.2)):
        f = int(round(t * fps))
        Image.fromarray(c.pal.rgb[c.final[f]]).resize((540, 960), Image.NEAREST).save(out / f"{name}.png")
