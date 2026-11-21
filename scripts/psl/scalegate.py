"""G42 scale gate (reference study phase 4): drawn sizes against real sizes.

Inputs per scene: the size records an archetype declares (`sc.size(name, meters, px, plane, symbol, drawn)`, kept in the
scene meta as "sizes"; a record may carry "part" such as "head" and "axis" "w" or "h"), the film.json scene fields
"objects" (extra declarations: {"name", "size_m", "part", "axis", "plane"}), "px_per_m", "scale_bars"
([{"label_m", "px", "names"}]) and "insets" ([{"objects": [...], "scale_bar": true}]), and the sprite kinds the archetype
registers. Checks:

a) every declared object with a measured drawn size is within 10% of its real size times the scene's px per metre;
   a symbol (drawn larger than life on purpose) outside an inset fails;
b) two objects in one shot whose real sizes differ more than 20x fail unless the scene has a zoom macro or the smaller
   one sits in an inset that has its own scale bar;
c) a scale bar that names an object spans that object's drawn size in proportion (a 20 um bar spans one 20 um droplet);
d) a sprite kind from the default size table with no size record is flagged "undeclared size" (a flag, not a failure).

G41 (scale_measure) is unchanged. Default sizes: DEFAULT_SIZES below, with sources in references/qc.md."""
import math

# real sizes in metres; part sizes keyed "<name>.<part>"
DEFAULT_SIZES = {
    "person": 1.7,               # adult height
    "person.head": 0.23,         # chin to crown, about 1/7.5 of height
    "house": 8.0,                # width of a small house
    "tree": 10.0,                # height of a grown tree
    "elephant": 3.0,             # shoulder height, African bush elephant (cows 2.5 to 2.7 m, bulls 3.0 to 3.4 m)
    "marble": 0.016,             # common toy marble diameter
    "raindrop": 0.002,           # typical raindrop diameter (1 to 5 mm)
    "cloud droplet": 2e-5,       # typical cloud droplet diameter (10 to 20 um)
    "car": 4.5,                  # length of a small car
    "door": 2.0,                 # height of a house door
}
ALIASES = {"cottage": "house", "human": "person", "figure": "person", "man": "person", "woman": "person",
           "pine": "tree", "oak": "tree", "droplet": "cloud droplet", "drop": "raindrop", "elephants": "elephant"}
TOL = 0.10
RATIO_MAX = 20.0


def is_inset_plane(plane):
    return str(plane).startswith(("inset", "callout"))


def canon(name):
    n = str(name).strip().lower()
    return ALIASES.get(n, n)


def _records(meta, scene):
    """Merged size records of one scene: archetype records plus film.json objects."""
    recs = []
    for r in meta.get("sizes", []):
        recs.append(dict(r, name=str(r["name"]), src="archetype"))
    for o in (scene or {}).get("objects", []):
        recs.append({"name": o["name"], "meters": float(o["size_m"]), "px": None, "plane": o.get("plane", "main"),
                     "symbol": bool(o.get("symbol", False)), "part": o.get("part"), "axis": o.get("axis"),
                     "drawn": o.get("drawn_px"), "src": "film"})
    return recs


def scene_ppm(meta, scene, recs):
    if (scene or {}).get("px_per_m"):
        return float(scene["px_per_m"])
    if meta.get("ruler_ppm"):
        return float(meta["ruler_ppm"])
    vals = sorted(r["px"] / r["meters"] for r in recs if r.get("px") and r["meters"] > 0 and r.get("plane", "main") == "main"
                  and not r.get("symbol") and not r.get("part"))
    return vals[len(vals) // 2] if vals else None


def check_scene(sid, meta, scene):
    """-> (problems, flags, rows) for one scene."""
    scene = scene or {}
    recs = _records(meta, scene)
    ppm = scene_ppm(meta, scene, recs)
    problems, flags, rows = [], [], []
    insets = scene.get("insets", [])
    in_inset = {canon(n) for i in insets if i.get("scale_bar") for n in i.get("objects", [])}
    # an archetype callout (magnifier ring) with its own scale bar is an inset: "marble (callout)" + "callout scale bar"
    for plane in {r.get("plane", "main") for r in recs if is_inset_plane(r.get("plane", "main"))}:
        named = [r for r in recs if r.get("plane") == plane]
        if any("scale bar" in r["name"].lower() for r in named):
            in_inset |= {canon(r["name"].split(" (")[0]) for r in named if "scale bar" not in r["name"].lower()}
    # a) drawn against real
    for r in recs:
        label = r["name"] + (f" {r['part']}" if r.get("part") else "") + (f" ({r['axis']})" if r.get("axis") else "")
        inset = is_inset_plane(r.get("plane", "main")) or canon(r["name"]) in in_inset
        if r.get("symbol") and not inset:
            exp = r["meters"] * ppm if ppm else None
            ratio = (r.get("drawn") or r.get("px") or 0) / exp if exp else None
            problems.append(f"{sid}: {label} is drawn as a symbol" + (f" at {ratio:.0f}x its real size" if ratio else "") + " outside an inset")
            continue
        if r.get("drawn") is None:
            continue
        if inset:                                          # an inset has its own scale: compare with its labelled px
            if not r.get("px"):
                continue
            exp = r["px"]
        elif r.get("plane", "main") == "main" and ppm:
            exp = r["meters"] * ppm
        elif r.get("px"):
            exp = r["px"]                                  # its own plane: compare with the labelled px
        else:
            continue
        err = (r["drawn"] - exp) / exp
        rows.append((sid, label, round(r["meters"], 6), round(exp, 1), round(float(r["drawn"]), 1), f"{err:+.0%}"))
        if abs(err) > TOL:
            problems.append(f"{sid}: {label} is {r['meters']:g} m = {exp:.1f} px at {ppm and round(ppm, 2)} px/m but measures {r['drawn']:.1f} px ({err:+.0%})")
    # b) mixed scales in one shot
    present = {}
    for r in recs:
        if r.get("part") or r.get("plane", "main") != "main" or canon(r["name"]) in in_inset:
            continue
        present.setdefault(canon(r["name"]), r["meters"])
    declared = {canon(r["name"]) for r in recs}
    for k in meta.get("kinds", []):
        c = canon(k)
        if c in DEFAULT_SIZES and c not in declared:
            flags.append(f"{sid}: '{k}' undeclared size (default {DEFAULT_SIZES[c]:g} m)")
            if c not in in_inset:
                present.setdefault(c, DEFAULT_SIZES[c])
    if not (scene.get("zoom_macro") or meta.get("zoom_macro")) and len(present) > 1:
        big = max(present.items(), key=lambda kv: kv[1])
        small = min(present.items(), key=lambda kv: kv[1])
        if big[1] / small[1] > RATIO_MAX:
            problems.append(f"{sid}: {small[0]} ({small[1]:g} m) and {big[0]} ({big[1]:g} m) share the shot, {big[1] / small[1]:.0f}x apart, "
                            "with no zoom transition or inset scale bar between them")
    # c) scale bars
    bars = list(scene.get("scale_bars", [])) + list(meta.get("scale_bars", []))
    for b in bars:
        for n in ([b["names"]] if isinstance(b.get("names"), str) else b.get("names", [])):
            for r in recs:
                if canon(r["name"]) == canon(n) and r.get("drawn") is not None:
                    exp = b["px"] * r["meters"] / b["label_m"]
                    err = (r["drawn"] - exp) / exp
                    rows.append((sid, f"{r['name']} vs {b['label_m']:g} m bar", r["meters"], round(exp, 1), r["drawn"], f"{err:+.0%}"))
                    if abs(err) > TOL:
                        problems.append(f"{sid}: the {b['label_m']:g} m bar ({b['px']:g} px) names {r['name']} ({r['meters']:g} m), "
                                        f"which should span {exp:.1f} px but measures {r['drawn']:.1f} px ({err:+.0%})")
    return problems, flags, rows


def g42(metas, film):
    """metas: {scene id: scene meta}; film: resolved film dict. Returns a gate result."""
    specs = {s["id"]: s for s in (film or {}).get("scenes", [])}
    problems, flags, rows = [], [], []
    for sid, meta in metas.items():
        p, f, r = check_scene(sid, meta, specs.get(sid))
        problems += p
        flags += f
        rows += r
    det = (f"{len(rows)} measured sizes and bars within {TOL:.0%}; no mixed scales" if not problems else "; ".join(problems[:8]))
    if flags:
        det += f"; flags: {flags[:8]}"
    return {"ok": not problems, "flag": bool(flags), "severity": "hard", "detail": det, "problems": problems,
            "flags": flags, "rows": rows}
