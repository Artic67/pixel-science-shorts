"""bk_g39_old: re-run G39 on a finished film with the fixed label log (phase 4: the static-layer probe no longer
overwrites the log on frames 0, 1 and 7). The delivered cache keeps the old, buggy log, so every scene is rendered
again into a scratch folder; the delivered build is not touched. Reports G39 three ways: from the delivered cache
(old log), from the fresh render with annotation labels only (the fixed gate as it stood in phase 4), and with every
text the kit draws (phase 5). Also reports whether the fresh frames equal the delivered ones.
Usage: python scripts/bk_g39_old.py FILM_DIR OUT_DIR"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np

from psl import gates as G, read_json, refgates as RG, render, set_film_overrides


def g39(c, mp4, layer=True):
    clip = RG.Clip.from_ctx(c, mp4)
    if not layer:                                     # annotation labels only (phase 4 scope)
        keep = []
        for sid, f0, f1 in clip.spans:
            for fr, items in (c.scenes[sid][1].get("text_log") or {}).items():
                for nid, box, text in items:
                    keep.append((f0 + int(fr), tuple(box), text, sid))
        clip.labels = keep
    return RG.g39_labels(clip)


def main():
    d, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    if (d / "brief.json").exists():
        set_film_overrides(read_json(d / "brief.json"))
    b = d / "build"
    res = read_json(b / "film.resolved.json")
    if "cuts" not in res:
        res = dict(res, cuts={"flash": False})
    tl = read_json(b / "timeline.json")
    keys = read_json(b / "render_log.json")["keys"]
    old_paths = {sid: b / "cache" / name for sid, name in keys.items()}
    rep = {"film": d.name}
    if all(p.exists() for p in old_paths.values()):
        c_old = G.Ctx(res, tl, old_paths, d)
        rep["delivered_cache_old_log"] = g39(c_old, b / "film.mp4", layer=False)
    paths, _ = render.render_film(res, out, log=lambda *_: None)
    c_new = G.Ctx(res, tl, paths, d)
    rep["fresh_render_annotations"] = g39(c_new, b / "film.mp4", layer=False)
    rep["fresh_render_all_text"] = g39(c_new, b / "film.mp4", layer=True)
    if all(p.exists() for p in old_paths.values()):
        same = {}
        for sid in old_paths:
            a = np.load(old_paths[sid])["frames"] if "frames" in np.load(old_paths[sid]) else None
            n = np.load(paths[sid])["frames"] if "frames" in np.load(paths[sid]) else None
            same[sid] = None if a is None or n is None else int((a != n).sum())
        rep["pixels_differing_per_scene"] = same
    (out / "g39_report.json").write_text(json.dumps(rep, indent=1, default=str), encoding="utf-8")
    for k, v in rep.items():
        print(k, ":", v if not isinstance(v, dict) or "detail" not in v else v["detail"])


if __name__ == "__main__":
    main()
