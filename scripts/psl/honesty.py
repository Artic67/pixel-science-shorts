"""Honest exaggeration (kit 3.1): a size drawn out of scale is declared and carries a chip on screen.

Why (wheel-speed, 2026-12-09): a soft tire was drawn 8 to 10% smaller than the normal one for a real 0.3% difference,
about 30 times exaggerated, and for most of the scene no qualifier was on screen. No gate noticed, because nothing
compared the two drawn sizes with the facts.

film.json, per scene:

  "compare": [{"a": "normal tire", "b": "soft tire", "drawn_px": [58, 52], "fact": "F13"}]
      two sizes the picture sets side by side. The real ratio a/b comes from the fact (unit "%": a is that much larger
      than b; unit "x" or "times": a is that many times b) or from "real_m": [a, b]. The archetype may give the drawn
      sizes as size records instead (sc.size with the same names); drawn_px wins.
  "exaggeration": {"what": "soft tire radius gap", "factor": 30, "chip": "DRAWN 30X LARGER", "t": [0, "end"]}
      the scene draws something out of scale on purpose. "t" is when the object is visible (scene seconds, default the
      whole scene).

scale_problems(): the size gap drawn (ratio minus one) against the real gap; more than 2 times off, in either direction,
needs an "exaggeration" declaration, and a drawn order that reverses the real one always fails.
chip_problems(): the chip text is on screen (annotation, archetype text or caption) on every frame of "t", after a
0.25 s reveal allowance.
qualifier_problems(): once a scene shows a not-to-scale qualifier (DRAWN 35X LARGER, NOT TO SCALE), some qualifier
stays on screen to the end of the scene, or of its declared window. Why (wheel-speed final, s6): GAP DRAWN LARGER gave
way to PATENT EXAMPLE at 20.0 s while the enlarged gap stayed drawn, so 2.25 s showed it with no qualifier; three of
three reviewer runs said no on scale_qualified and no gate did."""
import re

LIMIT = 2.0
REVEAL_S = 0.25


def fact_ratio(f):
    """Real size ratio a/b a fact states: unit % -> 1 + v/100, unit x/times/ratio -> v. None otherwise."""
    if not f or f.get("value") is None:
        return None
    u = str(f.get("unit") or "").strip().lower()
    v = float(f["value"])
    if u == "%":
        return 1.0 + v / 100.0
    if u in ("x", "times", "ratio", "factor"):
        return v
    return None


def gap(r):
    """Signed size gap of a ratio: 1.1 -> +0.1, 1/1.1 -> -0.1 (symmetric), 1 -> 0."""
    return r - 1.0 if r >= 1.0 else -(1.0 / r - 1.0)


def factor(drawn_ratio, real_ratio):
    """How many times the drawn gap exceeds the real gap (below 1: understated). None when the real gap is zero.
    Negative when the drawn order reverses the real one."""
    g_real = gap(real_ratio)
    if abs(g_real) < 1e-12:
        return None
    return gap(drawn_ratio) / g_real


def _drawn(c, meta):
    if c.get("drawn_px"):
        return [float(x) for x in c["drawn_px"]]
    sizes = {str(r.get("name", "")).lower(): r for r in (meta or {}).get("sizes", [])}
    out = []
    for k in ("a", "b"):
        r = sizes.get(str(c[k]).lower())
        if not r:
            return None
        out.append(float(r.get("drawn") or r.get("px")))
    return out


def scale_problems(scene, facts_by_id, meta=None):
    """-> (problems, rows) for one scene's "compare" entries. rows: (scene, pair, drawn ratio, real ratio, factor)."""
    problems, rows = [], []
    sid = scene.get("id")
    ex = scene.get("exaggeration")
    for c in scene.get("compare", []):
        pair = f"{c.get('a')} / {c.get('b')}"
        drawn = _drawn(c, meta)
        if c.get("real_m"):
            real = float(c["real_m"][0]) / float(c["real_m"][1])
        else:
            real = fact_ratio(facts_by_id.get(c.get("fact")))
        if not drawn or real is None:
            problems.append(f"{sid}: compare {pair} needs drawn_px (or size records) and a ratio fact (% or x) or real_m")
            continue
        k = factor(drawn[0] / drawn[1], real)
        rows.append((sid, pair, round(drawn[0] / drawn[1], 4), round(real, 4), None if k is None else round(k, 1)))
        if k is None:
            continue
        if k < 0:
            problems.append(f"{sid}: {pair} is drawn in the reverse order of the facts (drawn {drawn[0]:g}:{drawn[1]:g}, real ratio {real:.4g})")
        elif (k > LIMIT or k < 1 / LIMIT) and not ex:
            problems.append(f"{sid}: {pair} gap is drawn {k:.1f}x the real gap ({drawn[0]:g}:{drawn[1]:g} px against a real ratio of {real:.4g}); "
                            f"declare \"exaggeration\" with a chip, or draw it to scale")
        elif ex and ex.get("factor") and k > 0 and not (1 / LIMIT <= float(ex["factor"]) / k <= LIMIT):
            problems.append(f"{sid}: exaggeration factor {ex['factor']} does not match the drawn {k:.1f}x (more than {LIMIT:g} times apart)")
    return problems, rows


def norm(text):
    return re.sub(r"[^A-Z0-9%.]+", " ", str(text).replace("*", "").upper()).strip()


def _window(ex, dur):
    t = ex.get("t") or [0, "end"]
    def val(x):
        if x == "end":
            return dur
        try:
            return max(0.0, min(dur, float(x)))
        except (TypeError, ValueError):
            return None
    a, b = val(t[0]), val(t[1])
    return (0.0 if a is None else a), (dur if b is None else b)


def chip_problems(scene, meta, tl_scene, captions, fps=24):
    """-> problems for one scene: the declared chip text must be on screen on every frame of the window (annotations,
    archetype text or a caption of this scene), after a 0.25 s reveal allowance."""
    ex = scene.get("exaggeration")
    if not ex:
        return []
    sid = scene["id"]
    chip = norm(ex.get("chip", ""))
    if not chip:
        return [f"{sid}: exaggeration needs a \"chip\" text (for example DRAWN {ex.get('factor', 'N')}X LARGER)"]
    dur = tl_scene["dur"]
    a, b = _window(ex, dur)
    caps = [(c["t"] - tl_scene["t"], c["end"] - tl_scene["t"], norm(c["text"])) for c in captions if c.get("scene") == sid]
    logs = [(meta or {}).get("text_log") or {}, (meta or {}).get("layer_text_log") or {}]
    missing = []
    f0, f1 = int(round((a + REVEAL_S) * fps)), int(round(b * fps))
    for f in range(f0, max(f0, f1)):
        t = f / fps
        texts = [norm(x[2]) for lg in logs for x in lg.get(str(f), [])] + [txt for c0, c1, txt in caps if c0 <= t < c1]
        if not any(chip in x for x in texts):
            missing.append(t)
    if not missing:
        return []
    return [f"{sid}: exaggeration chip '{ex['chip']}' is off screen for {len(missing) / fps:.2f} s of {b - a:.2f} s "
            f"(first at {missing[0]:.2f} s) while {ex.get('what', 'the exaggerated object')} is visible"]


QUALIFIER = re.compile(r"\bNOT TO SCALE\b|\bEXAGGERATED\b|\bENLARGED\b|\bMAGNIFIED\b|\bSCALED (UP|DOWN)\b|"
                       r"\bDRAWN\b(?: [A-Z0-9.%]+){0,3} (LARGER|BIGGER|SMALLER|WIDER|TALLER|FASTER|SLOWER)\b|"
                       r"\b\d+(\.\d+)?X (LARGER|BIGGER|SMALLER|WIDER|TALLER|ZOOM)\b")
GAP_OK_S = 0.25


def is_qualifier(text):
    """True when a piece of on-screen text says the drawing is out of scale (DRAWN 35X LARGER, NOT TO SCALE,
    GAP DRAWN LARGER, 10X ENLARGED)."""
    return bool(QUALIFIER.search(norm(text)))


def qualifier_problems(scene, meta, tl_scene, captions, fps=24):
    """-> problems for one scene: after the first frame that shows a not-to-scale qualifier, a qualifier (any text
    is_qualifier accepts) must be on screen on every frame up to the end of the scene, or the end of a declared
    exaggeration window. Gaps up to 0.25 s (a chip swap) pass. Works without any declaration, so it also catches a
    qualifier chip that changes text while the exaggerated drawing stays on screen."""
    sid, dur = scene["id"], tl_scene["dur"]
    end = _window(scene["exaggeration"], dur)[1] if scene.get("exaggeration") else dur
    caps = [(c["t"] - tl_scene["t"], c["end"] - tl_scene["t"], c["text"]) for c in captions if c.get("scene") == sid]
    logs = [(meta or {}).get("text_log") or {}, (meta or {}).get("layer_text_log") or {}]
    first, gaps, run = None, [], []
    for f in range(int(round(end * fps))):
        t = f / fps
        texts = [x[2] for lg in logs for x in lg.get(str(f), [])] + [txt for c0, c1, txt in caps if c0 <= t < c1]
        shown = [x for x in texts if is_qualifier(x)]
        if shown:
            if first is None:
                first = (t, norm(shown[0]))
            if run:
                gaps.append(run)
            run = []
        elif first is not None:
            run.append(t)
    if run:
        gaps.append(run)
    gaps = [g for g in gaps if len(g) / fps > GAP_OK_S]
    if not gaps:
        return []
    off = sum(len(g) for g in gaps) / fps
    g0 = gaps[0]
    return [f"{sid}: qualifier '{first[1]}' shown from {first[0]:.2f} s, then no not-to-scale qualifier for {off:.2f} s "
            f"(first gap {g0[0]:.2f} to {g0[-1] + 1 / fps:.2f} s, film {tl_scene['t'] + g0[0]:.2f} to "
            f"{tl_scene['t'] + g0[-1] + 1 / fps:.2f} s) while the scene goes on; keep a qualifier on screen "
            f"or end the exaggerated drawing with it"]
