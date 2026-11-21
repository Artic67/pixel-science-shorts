"""Unblind and analyse vision reviews (phase 2).

Usage: python -P vision_analyse.py --analysis DIR [--synonyms synonyms.json]

Reads DIR/vision/reviews/vNN.json (+ vNN_r2.json duplicates), DIR/vision/blind_map.json, DIR/metrics.csv.
Writes DIR/vision/analysis.json and prints a compact summary.
synonyms.json: {"canonical name": ["keyword or phrase", ...], ...} used to merge steal/avoid names
(case-insensitive substring match against name + parameters; first match wins).
"""
import argparse, json, re
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

ITEMS = ["depth", "light", "palette", "pixel_craft", "animation", "camera", "typography", "clarity_on_mute"]
CORE = ["depth", "light", "palette", "pixel_craft", "animation"]


def score(v):
    return float(v) if isinstance(v, (int, float)) else np.nan


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True); ap.add_argument("--synonyms")
    a = ap.parse_args()
    A = Path(a.analysis); R = A / "vision" / "reviews"
    bmap = json.loads((A / "vision" / "blind_map.json").read_text())
    prim = {p.stem: json.loads(p.read_text(encoding="utf-8")) for p in sorted(R.glob("v??.json"))}
    dup = {p.stem.split("_")[0]: json.loads(p.read_text(encoding="utf-8")) for p in sorted(R.glob("v??_r2.json"))}
    out = {"n_reviews": len(prim), "n_duplicates": len(dup)}

    def group(v):
        it = bmap[v]
        if it["group"] == "control":
            return "ours"
        r = it["reason"]
        return "top4" if r.startswith("top quartile") else ("bottom3" if r.startswith("bottom") else "ref_other")

    groups = {v: group(v) for v in prim}
    # ---- noise
    noise = {}
    for it in ITEMS:
        d = [abs(score(prim[v]["items"][it]["score"]) - score(dup[v]["items"][it]["score"])) for v in dup if v in prim]
        d = [x for x in d if np.isfinite(x)]
        noise[it] = dict(mad=float(np.mean(d)) if d else None, n=len(d), unreliable=bool(d and np.mean(d) > 0.8))
    out["noise"] = noise
    out["duplicate_pairs"] = {v: dict(group=groups.get(v), a={i: prim[v]["items"][i]["score"] for i in ITEMS},
                                      b={i: dup[v]["items"][i]["score"] for i in ITEMS}) for v in dup if v in prim}

    # ---- group means (primary reviews; a duplicate review is averaged in for its video)
    def vscore(v, it):
        s = [score(prim[v]["items"][it]["score"])]
        if v in dup:
            s.append(score(dup[v]["items"][it]["score"]))
        s = [x for x in s if np.isfinite(x)]
        return float(np.mean(s)) if s else np.nan

    gm = defaultdict(dict)
    for g in ["ours", "top4", "bottom3", "ref_other"]:
        vs = [v for v in prim if groups[v] == g]
        for it in ITEMS:
            x = [vscore(v, it) for v in vs]
            x = [y for y in x if np.isfinite(y)]
            gm[g][it] = dict(mean=float(np.mean(x)) if x else None, n=len(x))
    refs = [v for v in prim if groups[v] != "ours"]
    for it in ITEMS:
        x = [vscore(v, it) for v in refs]
        x = [y for y in x if np.isfinite(y)]
        gm["all_ref"][it] = dict(mean=float(np.mean(x)) if x else None, n=len(x), sd=float(np.std(x)) if x else None)
    out["group_means"] = gm
    # ---- discrimination: refs vs ours
    disc = {}
    for it in ITEMS:
        r_, o_ = gm["all_ref"][it]["mean"], gm["ours"][it]["mean"]
        if r_ is None or o_ is None:
            disc[it] = None; continue
        gap = r_ - o_
        nz = noise[it]["mad"] or 0
        disc[it] = dict(ref=r_, ours=o_, gap=gap, noise=nz,
                        verdict=("ours lower, confirmed" if gap > nz and gap > 0 else
                                 "ours higher, confirmed" if -gap > nz and gap < 0 else "not confirmed (gap <= noise)"))
    out["discrimination"] = disc
    # ---- observation tallies (references only, and ours)
    obs = {}
    for g, vs in [("ref", refs), ("ours", [v for v in prim if groups[v] == "ours"])]:
        o = {}
        o["glow_method"] = Counter(prim[v]["observations"]["glow"]["method"] for v in vs)
        o["glow_falloff"] = Counter(prim[v]["observations"]["glow"]["falloff"] for v in vs)
        rad = [prim[v]["observations"]["glow"]["radius_px"] for v in vs]
        rad = [x for x in rad if isinstance(x, (int, float))]
        o["glow_radius_px"] = dict(median=float(np.median(rad)) if rad else None, min=min(rad) if rad else None,
                                   max=max(rad) if rad else None, n=len(rad))
        for key, field in [("continuous_motion", "devices"), ("cut_events", "devices"), ("zoom_types", "types")]:
            o[key] = Counter(d for v in vs for d in set(prim[v]["observations"][key][field]))
        for field in ["entry", "exit", "emphasis"]:
            o[f"text_{field}"] = Counter(d for v in vs for d in set(prim[v]["observations"]["text_staging"][field]))
        obs[g] = {k: (dict(v) if isinstance(v, Counter) else v) for k, v in o.items()}
    out["observations"] = obs
    # ---- technique tally
    syn = json.loads(Path(a.synonyms).read_text(encoding="utf-8")) if a.synonyms else {}

    def canon(text, kind):
        t = text.lower()
        for name, keys in syn.get(kind, {}).items():
            if any(k.lower() in t for k in keys):
                return name
        return "other: " + re.sub(r"\s+", " ", text.split(" (")[0].strip().lower())[:60]

    for kind, fld in [("steal", "parameters"), ("avoid", "why"), ("cheap", "why")]:
        tally = defaultdict(lambda: {"videos": set(), "ours": set(), "params": []})
        for v in prim:
            for e in prim[v][kind]:
                nm = e.get("name") or e.get("what")
                c = canon(nm + " " + (e.get(fld) or "") if kind != "steal" else nm, kind)
                tally[c]["videos" if groups[v] != "ours" else "ours"].add(v)
                if kind == "steal":
                    tally[c]["params"].append(e["parameters"])
        out[f"tally_{kind}"] = sorted([dict(name=k, n_ref=len(t["videos"]), n_ours=len(t["ours"]), params=t["params"][:8])
                                       for k, t in tally.items()], key=lambda d: -(d["n_ref"] + d["n_ours"]))
    out["groups"] = groups
    (A / "vision" / "analysis.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    # compact print
    print("noise", {k: (round(v["mad"], 2) if v["mad"] is not None else None) for k, v in noise.items()})
    for it in ITEMS:
        d = disc[it]
        if d:
            print(f"{it:16s} ref {d['ref']:.2f} ours {d['ours']:.2f} gap {d['gap']:+.2f} noise {d['noise']:.2f} -> {d['verdict']}"
                  f" | top4 {gm['top4'][it]['mean']} bottom3 {gm['bottom3'][it]['mean']}")


if __name__ == "__main__":
    main()
