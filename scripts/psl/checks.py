"""Checks on words and facts, run before anything is rendered.

facts.json   every number carries a unit, a type and a source; computed numbers carry arithmetic that is re-run here
script       the voice lines in film.json: length, hook, beats, prose rules, and every number backed by a fact
             (kit_version >= 3 adds psl.story: angle, story.json, beats bound to lines, number meanings)"""
import ast
import math
import re

from . import preset
from .captions import parse
from .spec import number_tokens, signed_number_tokens, spoken_text, words

FACT_TYPES = ("measured", "defined", "computed", "estimate", "chosen")
_ALLOWED = {"pi": math.pi, "e": math.e, "sqrt": math.sqrt, "sin": math.sin, "cos": math.cos, "tan": math.tan,
            "log": math.log, "log10": math.log10, "exp": math.exp, "abs": abs, "round": round, "min": min, "max": max,
            "radians": math.radians, "degrees": math.degrees, "asin": math.asin, "acos": math.acos, "atan": math.atan}
_NODES = (ast.Expression, ast.BinOp, ast.UnaryOp, ast.Call, ast.Name, ast.Load, ast.Constant, ast.Add, ast.Sub, ast.Mult,
          ast.Div, ast.Pow, ast.Mod, ast.FloorDiv, ast.USub, ast.UAdd)


def safe_eval(expr, variables):
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if not isinstance(node, _NODES):
            raise ValueError(f"not allowed in a check expression: {type(node).__name__}")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in _ALLOWED):
            raise ValueError("only math functions may be called in a check expression")
        if isinstance(node, ast.Name) and node.id not in _ALLOWED and node.id not in variables:
            raise ValueError(f"unknown name '{node.id}' in check expression")
    return float(eval(compile(tree, "<check>", "eval"), {"__builtins__": {}}, dict(_ALLOWED, **variables)))


def check_facts(doc):
    """-> (problems, ledger rows). No film builds while problems is non-empty."""
    errs, rows = [], []
    facts = doc.get("facts")
    if not isinstance(facts, list) or not facts:
        return ["facts.json has no facts"], rows
    if not doc.get("claim"):
        errs.append("facts.json needs 'claim': the one true, surprising sentence the film proves")
    by_id = {}
    for f in facts:
        fid = f.get("id", "?")
        if fid in by_id:
            errs.append(f"{fid}: id used twice")
        by_id[fid] = f
    for f in facts:
        fid = f.get("id", "?")
        typ = f.get("type")
        if typ not in FACT_TYPES:
            errs.append(f"{fid}: type must be one of {FACT_TYPES}")
        if not f.get("statement"):
            errs.append(f"{fid}: statement is missing")
        has_value = "value" in f
        if has_value:
            if not isinstance(f["value"], (int, float)):
                errs.append(f"{fid}: value must be a number")
            if not isinstance(f.get("unit"), str) or not f.get("unit"):
                errs.append(f"{fid}: a number needs a unit (use 'count' or 'ratio' for bare numbers)")
            if not f.get("display"):
                errs.append(f"{fid}: display lists how the number appears in the film, for example [\"2.5\"]")
        src_ok = isinstance(f.get("source"), str) and re.match(r"https?://\S+\.\S+", f.get("source", ""))
        if typ in ("measured", "defined", "estimate") and not src_ok:
            errs.append(f"{fid}: source URL is missing")
        if typ == "computed":
            chk = f.get("check")
            if not chk or "expr" not in chk:
                errs.append(f"{fid}: a computed number needs check: {{expr, vars or from}}")
            for dep in f.get("from", []):
                if dep not in by_id:
                    errs.append(f"{fid}: 'from' names unknown fact {dep}")
            if not f.get("from"):
                errs.append(f"{fid}: a computed number lists the facts it comes from in 'from'")
        if typ == "chosen" and not f.get("note"):
            errs.append(f"{fid}: a chosen number needs a note that says why this value")
        status = "-"
        chk = f.get("check")
        if chk and "expr" in chk:
            variables = dict(chk.get("vars", {}))
            for dep in f.get("from", []):
                if dep in by_id and "value" in by_id[dep]:
                    variables.setdefault(dep, by_id[dep]["value"])
            try:
                got = safe_eval(chk["expr"], variables)
                tol = float(chk.get("tol", 0.01))
                want = float(f["value"])
                if abs(got - want) > tol * max(1.0, abs(want)):
                    errs.append(f"{fid}: arithmetic gives {got:.6g}, the fact says {want:.6g} (tolerance {tol:g} relative)")
                    status = f"FAIL {got:.6g}"
                else:
                    status = f"ok {got:.6g}"
            except (ValueError, SyntaxError, KeyError, ZeroDivisionError, TypeError) as e:
                errs.append(f"{fid}: check expression failed: {e}")
                status = "FAIL"
        rows.append({"id": fid, "statement": f.get("statement", ""), "value": f.get("value"), "unit": f.get("unit", ""),
                     "type": typ, "source": f.get("source", "from " + ", ".join(f.get("from", [])) if f.get("from") else ""),
                     "check": status, "display": f.get("display", [])})
    return errs, rows


# ---------------- prose ----------------
SLOP = ["delve", "tapestry", "testament", "realm", "unlock", "unleash", "embark", "journey", "fascinating", "incredible",
        "amazing", "mind-blowing", "mind blowing", "game-changer", "game changer", "dive in", "deep dive", "in a world",
        "buckle up", "here's the thing", "little did", "crucial", "landscape", "boasts", "vibrant", "nestled",
        "ever wondered", "may surprise you", "believe it or not", "truly", "literally", "essentially", "arguably",
        "stunning", "breathtaking", "revolutionary", "seamless", "robust", "leverage", "utilize", "moreover",
        "furthermore", "in conclusion", "it's worth noting", "needless to say", "at the end of the day", "elevate"]


# UK forms the captions, labels and voice lines must not use (US spelling; wheel-speed mixed TIRES with KILOMETRE)
UK_US = {"metre": "meter", "kilometre": "kilometer", "centimetre": "centimeter", "millimetre": "millimeter",
         "litre": "liter", "colour": "color", "grey": "gray", "aluminium": "aluminum", "centre": "center",
         "tyre": "tire", "fibre": "fiber", "metres": "meters", "kilometres": "kilometers", "centimetres": "centimeters",
         "millimetres": "millimeters", "litres": "liters", "colours": "colors", "greys": "grays", "centres": "centers",
         "tyres": "tires", "fibres": "fibers", "coloured": "colored", "centred": "centered"}


def spelling_problems(text):
    """UK spellings in on-screen or spoken text, any case: -> ["UK spelling 'METRE': write 'METER'"]."""
    out = []
    for w in re.findall(r"[A-Za-z]+", text.replace("*", "")):
        us = UK_US.get(w.lower())
        if us:
            out.append(f"UK spelling '{w}': write '{us.upper() if w.isupper() else us}'")
    return out


def prose_problems(text):
    """Rules for the script and every doc: no em dashes, no tricolons, no 'not X but Y', no slop vocabulary."""
    out = []
    if "—" in text or "–" in text or " -- " in text:
        out.append("dash used as punctuation (em dash, en dash or double hyphen)")
    low = text.lower()
    if re.search(r"\bnot (just|only|merely|simply)\b", low) or re.search(r"(\bnot\b|n't\b)[^.?!]{1,40}\bbut\b", low):
        out.append("'not X but Y' construction")
    if re.search(r"\b[\w'%°.-]+(?: [\w'%°.-]+){0,3}, [\w'%°.-]+(?: [\w'%°.-]+){0,3},? (?:and|or) [\w'%°.-]+", text):
        out.append("list of three (tricolon)")
    for w in SLOP:
        if re.search(r"\b" + re.escape(w) + r"\b", low):
            out.append(f"slop word '{w}'")
    return out


def check_script(film, facts_doc=None):
    """Voice lines of film.json -> (problems, stats). Timing-dependent beats are checked again after the voice exists."""
    p = preset()["script"]
    errs = []
    lines = [(s["id"], v) for s in film["scenes"] for v in s.get("voice", [])]
    if not lines:
        return ["the film has no voice lines"], {}
    total = sum(len(words(spoken_text(v))) for _, v in lines)
    if not p["words"][0] <= total <= p["words"][1]:
        errs.append(f"script has {total} spoken words; the format needs {p['words'][0]} to {p['words'][1]}")
    first = lines[0][1]
    from .story import is_v3
    v3 = is_v3(film)                      # kit_version >= 3: hook and beats are checked by psl.story against story.json
    if "?" not in first["text"] and not v3:
        errs.append("the first line must be the question hook (it has no question mark)")
    if len(words(first["text"])) > 12:
        errs.append("the hook must fit in 3 seconds: 12 words or fewer")
    for sid, v in lines:
        n = len(words(spoken_text(v)))
        if n > p["max_words_per_line"]:
            errs.append(f"{v['id']}: {n} words in one line (limit {p['max_words_per_line']}); split it")
        for prob in prose_problems(v["text"]):
            errs.append(f"{v['id']}: {prob}")
        for prob in spelling_problems(v["text"]):
            errs.append(f"{v['id']}: {prob}")
        for c in v.get("captions") or ([{"text": v["caption"]}] if v.get("caption") else []):
            for prob in prose_problems(c["text"].replace("*", "")):
                errs.append(f"{v['id']} caption: {prob}")
            for prob in spelling_problems(c["text"]):
                errs.append(f"{v['id']} caption: {prob}")
            if not any(hi for _, hi in parse(c["text"])):
                errs.append(f"{v['id']} caption '{c['text']}': mark the key word or number with *asterisks*")
            if re.search(r"_|\?{2,}|\[\s*\]|\bX{2,}\b|#{2,}", c["text"].replace("*", "")):
                errs.append(f"{v['id']} caption '{c['text']}': blank or placeholder in the text; write the real words and numbers")
    for s in film["scenes"]:                  # labels and chips the film spec writes
        for n in s.get("annotations", []):
            for prob in spelling_problems(" ".join(str(n.get(k, "")) for k in ("text", "fmt"))):
                errs.append(f"scene {s['id']} annotation: {prob}")
        if s.get("exaggeration"):
            for prob in spelling_problems(str(s["exaggeration"].get("chip", ""))):
                errs.append(f"scene {s['id']} exaggeration chip: {prob}")
    beats = film.get("beats", {}) if not v3 else {}
    ids = {v["id"] for _, v in lines}
    for key in (("open_loops", "surprise", "loop_back") if not v3 else ()):
        if key not in beats:
            errs.append(f"beats.{key} is missing (voice ids that carry the open loops, the mid-film surprise, the loop-back ending)")
    if len(beats.get("open_loops", [])) != 3 and not v3:
        errs.append("beats.open_loops needs 3 voice ids (near 10, 25 and 40 s)")
    for vid in list(beats.get("open_loops", [])) + [beats.get("surprise"), beats.get("loop_back")]:
        if vid is not None and vid not in ids:
            errs.append(f"beats names unknown voice line {vid}")
    if beats.get("loop_back") and beats["loop_back"] != lines[-1][1]["id"]:
        errs.append("beats.loop_back must be the last voice line")
    if film.get("ending", "loop") not in ("loop", "hold"):
        errs.append(f"ending must be loop or hold, not {film.get('ending')!r}")
    if film.get("ending", "loop") == "loop" and film["scenes"][0]["archetype"] != film["scenes"][-1]["archetype"]:
        errs.append("loop-friendly ending: the last scene must return to the first scene's archetype "
                    "(an A/B or split-screen ending declares \"ending\": \"hold\" in film.json, R23)")
    if facts_doc is not None:
        shown = set()
        for f in facts_doc.get("facts", []):
            shown.update(str(d).replace(",", "").replace("−", "-") for d in f.get("display", []))
        for sid, v in lines:
            texts = [v["text"]] + [c["text"] for c in v.get("captions") or ([{"text": v["caption"]}] if v.get("caption") else [])]
            for t in texts:
                for num in signed_number_tokens(t):
                    if num not in shown:
                        errs.append(f"{v['id']}: number {num} has no fact behind it (add it to a fact's display, with its source)")
        for s in film["scenes"]:
            for n in s.get("annotations", []):
                for num in signed_number_tokens(n.get("text", "")):
                    if num not in shown:
                        errs.append(f"scene {s['id']} annotation '{n['text']}': number {num} has no fact behind it")
                if "value" in n and "fact" not in n:
                    errs.append(f"scene {s['id']}: counter '{n['value']}' must name the fact it shows (\"fact\": \"<id>\") or \"fact\": \"live\" for a running count")
    return sorted(set(errs), key=errs.index), {"words": total, "lines": len(lines)}


def check_beats(film, tl, story=None):
    """After the voice exists: hook inside 3 s, open loops near 10, 25, 40 s, surprise mid-film. For kit_version >= 3
    the story beats decide instead (psl.story.check_timing: beat windows, payoff at 60 to 85%, wow at 35 to 65%, turn
    density); its warnings are not returned here."""
    from .story import check_timing, is_v3
    if is_v3(film):
        return check_timing(film, story, tl)[0] if story is not None else ["story.json is missing (kit_version 3)"]
    p = preset()["script"]
    errs = []
    v = {x["id"]: x for x in tl["voice"]}
    first = tl["voice"][0]
    if first["speech"][0] > 1.0:
        errs.append(f"the hook starts at {first['speech'][0]:.1f} s; it must start in the first second")
    if first["speech"][1] > p["hook_by_s"] + 0.6:
        errs.append(f"the hook question ends at {first['speech'][1]:.1f} s; it must land by about {p['hook_by_s']} s")
    beats = film.get("beats", {})
    scale = tl["duration"] / 55.0
    for vid, target in zip(beats.get("open_loops", []), p["open_loops_near_s"]):
        if vid in v and abs(v[vid]["t"] - target * scale) > 5.0:
            errs.append(f"open loop {vid} is at {v[vid]['t']:.1f} s; it should sit near {target * scale:.0f} s")
    s = beats.get("surprise")
    if s in v and not 0.35 * tl["duration"] <= v[s]["t"] <= 0.7 * tl["duration"]:
        errs.append(f"the surprise {s} is at {v[s]['t']:.1f} s; it belongs mid-film")
    return errs


# ---------------------------------------------------------------- pre-render: caption length against the scale bar
def _when(expr, dur):
    """A zoom-macro time known before rendering: seconds, 'N%', 'end' or 'end-0.3'. -> float or None."""
    if isinstance(expr, (int, float)):
        return float(expr)
    s = str(expr).strip()
    if s.endswith("%"):
        return dur * float(s[:-1]) / 100
    if s.startswith("end"):
        rest = s[3:].replace(" ", "")
        return dur + (float(rest) if rest else 0.0)
    return None


def camera_zoom_fn(scene):
    """Camera zoom over the scene from what the spec says: resolved camera moves, then the zoom macro on top
    (eased in and out, as refkit.zoom_macro plays it). -> fn(t)."""
    from .ease import EASES
    dur = float(scene.get("dur", 0))
    segs = []
    for mv in (scene.get("camera") or {}).get("moves", []):
        t0, t1 = mv.get("t0"), mv.get("t1")
        if isinstance(t0, (int, float)) and isinstance(t1, (int, float)):
            segs.append((float(t0), float(t1), float((mv.get("from") or {}).get("zoom", 1.0)),
                         float((mv.get("to") or {}).get("zoom", 1.0)), mv.get("ease", "inout")))
    z = scene.get("zoom_macro")
    if z:
        tt = z.get("t", [0, "end"])
        a, b = _when(tt[0], dur), _when(tt[1], dur)
        za, zb = z.get("zoom", [1.0, 2.0])
        if z.get("dir") == "pull":
            za, zb = zb, za
        if a is not None and b is not None:
            segs = [s for s in segs if s[1] <= a + 1e-6] + [(a, b, float(za), float(zb), "inout")]

    def fn(t):
        zoom = 1.0
        for t0, t1, za, zb, ease in segs:
            if t >= t0:
                x = 1.0 if t >= t1 else (t - t0) / max(t1 - t0, 1e-9)
                zoom = za + (zb - za) * EASES.get(ease, EASES["inout"])(x)
        return zoom
    return fn


def prerender_bars(res, mods=None, fps=24, step=2):
    """{film frame: metres of the screen scale bar} for every scene whose bar is known from the spec alone: a zoom
    macro with "m_per_px", or an archetype that declares prerender_mpp(P) (its own exponential zoom, for one).
    Scenes whose bar depends on the render (a ruler measured in the picture) are left to the post-render gate G45."""
    import archetypes
    from .ease import Track
    from .refkit import nice_bar
    mods = mods or archetypes.load()
    bars, t_film = {}, 0.0
    for s in res["scenes"]:
        dur = float(s.get("dur", 0))
        mod = mods.get(s["archetype"])
        z = s.get("zoom_macro") or {}
        tracks = {m["param"]: Track(m["keys"], m.get("ease", "inout")) for m in s.get("motion", [])
                  if all(isinstance(k[0], (int, float)) for k in m["keys"])}
        params = dict(s.get("params", {}))

        def P(name, t=0.0, tracks=tracks, params=params, mod=mod):
            if name in tracks:
                return tracks[name].at(t)
            if name in params:
                return params[name]
            return (getattr(mod, "PARAMS", {}).get(name) or (None,))[0]
        mpp = None
        if z and z.get("bar", True) and z.get("m_per_px"):
            mpp = (lambda t, v=float(z["m_per_px"]): v)
        elif mod is not None and hasattr(mod, "prerender_mpp"):
            mpp = mod.prerender_mpp(P)
        if mpp is not None:
            zoom = camera_zoom_fn(s)
            for f in range(0, int(round(dur * fps)), step):
                t = f / fps
                b = nice_bar(mpp(t) / zoom(t))
                if b:
                    bars[int(round(t_film * fps)) + f] = b[0]
        t_film += dur
    return bars


def caption_scale_prerender(res, tl, fps=24):
    """Captions naming a length against the scale bar the spec implies (10x apart fails). -> [problem strings]."""
    from .refgates import caption_scale_problems
    from .refkit import caption_track
    bars = prerender_bars(res, fps=fps)
    caps = [(c["t"], c["end"], c["text"]) for c in caption_track(tl, res)]
    out = []
    # the gate checks every frame; the spec bars are sampled every 2 frames, so spread each sample to its pair
    full = dict(bars)
    for f, m in bars.items():
        full.setdefault(f + 1, m)
    for t, cap, m in caption_scale_problems(caps, full, fps):
        out.append(f"caption '{cap}' at {t:.2f} s names a length 10x away from the scale bar the spec shows ({m:g} m)")
    return out
