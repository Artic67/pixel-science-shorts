"""Run every gate (old and phase 3) on finished cuts, without rebuilding anything (phase 3, C1).

Usage: python gates_on_cuts.py --film DIR [--film DIR ...] [--file NAME=PATH.mp4 ...] [--old-report NAME=qc_report.json]
       --out gates_table.json

--film: a film folder with build/film.resolved.json, build/timeline.json, build/render_log.json (cache keys of the
        delivered build), the cached scenes and audio/audio_report.json. Gates run on the cached frames and the
        delivered build/film.mp4, as delivered (no cut flash is added at re-assembly unless the film declares one).
--file: a cut that only exists as an mp4 (its film.json is gone). The phase 3 gates run on the decoded file; the
        old gates come from --old-report when given (the QC report written by that cut's own build), else they are n/a.
"""
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))


def run_film(d):
    from psl import gates as G, read_json, set_film_overrides
    d = Path(d)
    if (d / "brief.json").exists():
        set_film_overrides(read_json(d / "brief.json"))
    b = d / "build"
    res = read_json(b / "film.resolved.json")
    if "cuts" not in res:
        res = dict(res, cuts={"flash": False})          # measure the cut as delivered
    tl = read_json(b / "timeline.json")
    keys = read_json(b / "render_log.json")["keys"]
    paths = {sid: b / "cache" / name for sid, name in keys.items()}
    missing = [str(p) for p in paths.values() if not p.exists()]
    if missing:
        raise SystemExit(f"cache entries missing: {missing}")
    ar = d / "audio" / "audio_report.json"
    audio = read_json(ar) if ar.exists() else None
    gates, c = G.run_all(res, tl, paths, d, b / "film.mp4", audio)
    return gates


def run_file(mp4):
    from psl import refgates as RG
    from psl.palette import Palette
    clip = RG.Clip.from_mp4(mp4, Palette())
    return RG.run(clip)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--film", nargs="*", default=[])
    ap.add_argument("--file", nargs="*", default=[])
    ap.add_argument("--old-report", nargs="*", default=[])
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = {}
    for d in a.film:
        out[Path(d).name] = {"source": "cache + delivered mp4", "gates": run_film(d)}
        print("done", d, flush=True)
    olds = dict(x.split("=", 1) for x in a.old_report)
    for spec in a.file:
        name, mp4 = spec.split("=", 1)
        g = run_file(mp4)
        if name in olds:
            rep = json.loads(Path(olds[name]).read_text(encoding="utf-8"))
            for k, v in rep["gates"].items():
                g.setdefault(k, dict(v, source="own build QC report"))
        out[name] = {"source": "decoded mp4" + (" + own QC report" if name in olds else ""), "gates": g}
        print("done", name, flush=True)
    Path(a.out).write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    names = list(out)
    allg = sorted({k for v in out.values() for k in v["gates"]})
    print("gate".ljust(26), *[n[:16].ljust(16) for n in names])
    for k in allg:
        cells = []
        for n in names:
            g = out[n]["gates"].get(k)
            cells.append("n/a" if g is None else ("FAIL" if not g["ok"] else ("flag" if g.get("flag") else "pass")))
        print(k.ljust(26), *[c.ljust(16) for c in cells])


if __name__ == "__main__":
    main()
