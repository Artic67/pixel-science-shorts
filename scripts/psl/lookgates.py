"""Look gates: mechanical defects that reviewers kept finding, measured by code so a reviewer only judges look.

Each report function takes plain arrays or lists (easy to test with fixtures) and returns a dict with "ok".
  dither_report      ordered dither sits on gradient bands, with bounded coverage, never spread over flat fills
  caption_zone_report  the picture under the caption band is calm, and the subject stays out of it
  label_report       label boxes clear of the subject, of each other and of the caption zone
  scale_report       objects with a real-world size share one scale; size numbers on screen match the spec
  kit_version 3 storyboard couplings (story checks, references/roles/art_director.md):
  composition_runs   one composition (archetype plus camera setup) holds at most 6 s in a row
  text_budget_report at most 2 chips plus the source chip on screen at once
  unit_mix           a frame never shows one kind of quantity in two unit systems (6 INCH beside 15 CM)
  named_labels_report labels the current line names stay inside a close shot
  peak_report        the payoff subject is big, the brightest and the most moving subject of the film"""
import re

import numpy as np

CAPTION_ZONE_Y = 96            # rows 0..95 of the 480 px frame are reserved for the caption


def checker_mask(idx):
    """Pixels inside a two-colour checkerboard: unlike all four neighbours, like all four diagonals."""
    c = idx[1:-1, 1:-1]
    up, dn, lf, rt = idx[:-2, 1:-1], idx[2:, 1:-1], idx[1:-1, :-2], idx[1:-1, 2:]
    m = (c != up) & (up == dn) & (up == lf) & (up == rt)
    m &= (idx[:-2, :-2] == c) & (idx[:-2, 2:] == c) & (idx[2:, :-2] == c) & (idx[2:, 2:] == c)
    out = np.zeros(idx.shape, bool)
    out[1:-1, 1:-1] = m
    return out


def _box_any(mask, r):
    """True where any pixel of mask lies within a (2r+1) square: a box dilation by integral image."""
    ii = np.pad(mask.astype(np.int32), ((r + 1, r), (r + 1, r))).cumsum(0).cumsum(1)
    h, w = mask.shape
    s = ii[2 * r + 1:2 * r + 1 + h, 2 * r + 1:2 * r + 1 + w] - ii[:h, 2 * r + 1:2 * r + 1 + w] \
        - ii[2 * r + 1:2 * r + 1 + h, :w] + ii[:h, :w]
    return s > 0


def isolated_mask(idx):
    """Pixels unlike all four neighbours: what ordered dither (and stipple) is made of."""
    c = idx[1:-1, 1:-1]
    m = (c != idx[:-2, 1:-1]) & (c != idx[2:, 1:-1]) & (c != idx[1:-1, :-2]) & (c != idx[1:-1, 2:])
    out = np.zeros(idx.shape, bool)
    out[1:-1, 1:-1] = m
    return out


def dither_stats(idx, cell=30):
    """coverage: share of isolated pixels. dense: share of cells where more than 15% of pixels are isolated
    (a cell is `cell` px at 270 wide; pass a scaled cell for other widths)."""
    m = isolated_mask(idx)
    h, w = idx.shape
    hh, ww = h // cell, w // cell
    cells = m[:hh * cell, :ww * cell].reshape(hh, cell, ww, cell).mean((1, 3))
    return {"coverage": round(float(m.mean()), 4), "dense": round(float((cells > 0.15).mean()), 3)}


def dither_report(idx, max_coverage=0.15, max_dense=0.32, max_orphan=0.25, radius=12):
    """Dither belongs on gradient bands and light edges. coverage and dense are compared with limits taken from the
    reference measurements (style_bible.json, dither.reference). orphan: share of checker pixels that do not sit
    between two different flat colours within `radius` px: dither used as texture on a fill, or spread everywhere."""
    st = dither_stats(idx)
    cm = checker_mask(idx)
    orphan = 0.0
    if cm.mean() > 1e-4:
        solid = ~isolated_mask(idx)
        kinds = np.zeros(idx.shape, dtype=np.int16)            # how many different flat colours lie within reach
        for col in np.unique(idx[solid]):
            kinds += _box_any(solid & (idx == col), radius)
        orphan = float((kinds[cm] < 2).mean())                 # dither with one flat colour around it, or none
    ok = st["coverage"] <= max_coverage and st["dense"] <= max_dense and orphan <= max_orphan
    return {"ok": ok, "coverage": st["coverage"], "dense": st["dense"], "orphan": round(orphan, 3)}


def caption_zone_report(luma, band, subject_boxes=(), max_edge=0.16, max_std=26.0):
    """luma: clean frame (no caption) as luma. band: (y0, y1) rows of the caption band.
    Calm means few edges and a narrow luma spread under the band. subject_boxes are (x0, y0, x1, y1)."""
    y0, y1 = band
    z = luma[y0:y1]
    edges = (np.abs(np.diff(z, axis=1))[:-1] > 14) | (np.abs(np.diff(z, axis=0))[:, :-1] > 14)
    edge = float(edges.mean())
    std = float(z.std())
    hit = [b for b in subject_boxes if b[1] < y1 and b[3] > y0 and b[2] > 0 and b[0] < luma.shape[1]]
    return {"ok": edge <= max_edge and std <= max_std and not hit, "edge_share": round(edge, 3), "luma_std": round(std, 1),
            "subject_in_zone": bool(hit)}


def _overlap(a, b, pad=0):
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def label_report(labels, subject=None, zone_y=CAPTION_ZONE_Y, frame=(270, 480), margin=6):
    """labels: [(id, (x0, y0, x1, y1))] on one frame. subject: (x0, y0, x1, y1) or None."""
    problems = []
    for i, (nid, box) in enumerate(labels):
        if box[1] < zone_y:
            problems.append(f"label '{nid}' is in the caption zone")
        if box[0] < margin or box[2] > frame[0] - margin or box[3] > frame[1] - margin:
            problems.append(f"label '{nid}' touches the frame edge")
        if subject is not None and _overlap(box, subject, 3):
            problems.append(f"label '{nid}' covers or touches the subject")
        for nid2, b2 in labels[i + 1:]:
            if _overlap(box, b2, 2):
                problems.append(f"labels '{nid}' and '{nid2}' overlap")
    return {"ok": not problems, "problems": problems}


_LEN_UNITS = {"nm": 1e-9, "mm": 0.001, "cm": 0.01, "m": 1.0, "metre": 1.0, "metres": 1.0, "meter": 1.0, "meters": 1.0, "km": 1000.0}


def size_numbers(text):
    """Lengths written in a caption or label: '1 METRE', '96 M', '2.5 KM' -> metres. Speeds (M/S) are not sizes."""
    out = []
    for m in re.finditer(r"(\d[\d,]*(?:\.\d+)?)\s*(nm|mm|cm|km|metres?|meters?|m)\b(?!\s*/)", text.lower().replace("*", "")):
        out.append(float(m.group(1).replace(",", "")) * _LEN_UNITS[m.group(2)])
    return out


def scale_report(sizes, texts=(), tol=0.05):
    """sizes: [{"name", "meters", "px", "plane"}] declared by the scene. Objects in one plane must share one scale
    (px per metre) within tol. Every length in texts must equal a declared size within tol."""
    problems = []
    planes = {}
    for s in sizes:
        if s.get("symbol"):
            continue
        planes.setdefault(s.get("plane", "main"), []).append(s)
    for plane, items in planes.items():
        ref = items[0]["px"] / items[0]["meters"]
        for it in items[1:]:
            ppm = it["px"] / it["meters"]
            if abs(ppm - ref) > tol * ref:
                problems.append(f"{it['name']} is drawn at {ppm:.3g} px/m but {items[0]['name']} sets {ref:.3g} px/m in plane '{plane}'")
    declared = [s["meters"] for s in sizes]
    for t in texts:
        for v in size_numbers(t):
            if not any(abs(v - d) <= tol * max(d, 1e-9) for d in declared):
                problems.append(f"'{t}' cites {v:g} m, which is no declared object size in this scene")
    return {"ok": not problems, "problems": problems}


# ---------------------------------------------------------------- kit_version 3: storyboard couplings
COMPOSITION_MAX_S = 6.0
TEXT_BUDGET = 2                 # chips besides the source chip
PEAK_HEIGHT = 0.35              # payoff subject: at least 35% of frame height
PEAK_TOL = 0.95                 # and at least 95% of the brightest and of the most moving subject of the film


def composition_key(scene):
    """Archetype, its params and the named camera setup. Camera moves alone (a push, a truck, a zoom) do not make a
    new composition: the viewer still sees the same picture."""
    import json
    cam = (scene.get("camera") or {}).get("setup") or ""
    return f"{scene.get('archetype')}|{json.dumps(scene.get('params') or {}, sort_keys=True)}|{cam}"


def composition_runs(scenes, durations, hold_s=0.0, limit=COMPOSITION_MAX_S):
    """scenes in order, their durations in s; hold_s is taken off the last scene (the final hold). -> problems."""
    out, run, run_ids, key = [], 0.0, [], None
    durs = list(durations)
    if durs:
        durs[-1] = max(0.0, durs[-1] - hold_s)
    for s, d in zip(scenes, durs):
        k = composition_key(s)
        if k == key:
            run += d
            run_ids.append(s.get("id"))
        else:
            if run > limit:
                out.append(f"composition {key} holds {run:.1f} s in scenes {run_ids} (limit {limit:.0f} s)")
            key, run, run_ids = k, d, [s.get("id")]
    if run > limit:
        out.append(f"composition {key} holds {run:.1f} s in scenes {run_ids} (limit {limit:.0f} s)")
    return out


def is_source_chip(text):
    return str(text).strip().upper().startswith("SRC")


def text_budget_report(items, budget=TEXT_BUDGET):
    """items: [(id, box, text)] drawn on one frame (annotations and archetype chips). -> list of problems."""
    texts = [t for nid, _, t in items if nid != "_speed" and not is_source_chip(t) and str(t).strip()]
    uniq = list(dict.fromkeys(texts))
    if len(uniq) > budget:
        return [f"{len(uniq)} chips on screen at once ({', '.join(uniq[:6])}); at most {budget} plus the source chip: "
                "merge assumptions into one chip"]
    return []


_UNIT_SYSTEMS = {
    "length": ({"NM", "MM", "CM", "M", "KM", "METRE", "METRES", "METER", "METERS", "CENTIMETER", "CENTIMETERS",
                "CENTIMETRE", "CENTIMETRES", "MILLIMETERS", "KILOMETERS"},
               {"IN", "INCH", "INCHES", "FT", "FOOT", "FEET", "MI", "MILE", "MILES", "YD", "YARD", "YARDS"}),
    "mass": ({"G", "KG", "GRAM", "GRAMS", "KILOGRAM", "KILOGRAMS", "T", "TONNE", "TONNES"},
             {"LB", "LBS", "POUND", "POUNDS", "OZ", "OUNCE", "OUNCES", "TON", "TONS"}),
    "temperature": ({"C", "°C"}, {"F", "°F"}),
    "speed": ({"KM/H", "M/S", "KPH"}, {"MPH"}),
}


def unit_mix(texts):
    """Texts on one frame (caption and chips) -> problems where one kind of quantity shows in two unit systems."""
    seen = {}
    for t in texts:
        for num, unit in re.findall(r"(\d[\d,.]*)\s*(°?[A-Za-z/]+)(?!\s*\d)", str(t)):
            u = unit.upper()
            for kind, (metric, imperial) in _UNIT_SYSTEMS.items():
                system = "metric" if u in metric else "imperial" if u in imperial else None
                if system:
                    seen.setdefault(kind, {}).setdefault(system, f"{num} {u}")
    return [f"{kind} shown in two unit systems on one frame: {v['metric']} and {v['imperial']}"
            for kind, v in seen.items() if len(v) > 1]


def _label_words(text):
    """Number tokens and words of 3+ letters that let narration name a label."""
    return {w for w in re.findall(r"\d[\d.]*|[A-Za-z]{3,}", str(text).upper())}


def named_labels_report(scene_labels, frame_labels, line_text, frame=(270, 480)):
    """scene_labels: {id: text} every label the scene shows at some point. frame_labels: [(id, box, text)] on this
    frame. A label the line names (all its words or numbers occur in the line) must be on this frame, inside it."""
    spoken = _label_words(line_text) | {w[:3] for w in _label_words(line_text) if w.isalpha()}
    here = {nid: box for nid, box, _ in frame_labels}
    out = []
    for nid, text in scene_labels.items():
        ws = _label_words(text) - {"SRC"}
        if not ws or not all(w in spoken or (w.isalpha() and w[:3] in spoken) for w in ws):
            continue
        box = here.get(nid)
        if box is None:
            out.append(f"label '{text}' is named by the line but is not on screen")
        elif box[0] < 0 or box[1] < 0 or box[2] > frame[0] or box[3] > frame[1]:
            out.append(f"label '{text}' is named by the line but is cut by the frame edge")
    return out


def peak_report(stats, payoff, height=PEAK_HEIGHT, tol=PEAK_TOL, frame_h=480):
    """stats: {scene id: (subject height px, subject mean luma, subject motion)}. payoff: the payoff scene id."""
    if payoff not in stats:
        return [f"payoff scene {payoff} has no subject"]
    h, lum, mot = stats[payoff]
    out = []
    if h < height * frame_h:
        out.append(f"payoff subject is {h / frame_h:.0%} of frame height (need {height:.0%})")
    top_l = max(v[1] for v in stats.values())
    top_m = max(v[2] for v in stats.values())
    if lum < tol * top_l:
        best = max(stats, key=lambda k: stats[k][1])
        out.append(f"payoff subject is not the brightest of the film (luma {lum:.0f}, {best} has {top_l:.0f})")
    if mot < tol * top_m:
        best = max(stats, key=lambda k: stats[k][2])
        out.append(f"payoff subject is not the most moving of the film (motion {mot:.2f}, {best} has {top_m:.2f})")
    return out
