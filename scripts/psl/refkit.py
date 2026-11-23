"""Reference-study kit options (phase 3): caption slot, stepped glow, cut flash and match cuts, ambient layers,
zoom macros with a stepping scale bar, tiled-sprite variation, rim edges and the "dark-key" palette preset.

Everything here is opt-in through film.json fields (see references/film-spec.md, "Kit options"), except the cut
flash, which is on for hard cuts unless a film sets "cuts": {"flash": false}. Defaults that change pixels of
existing films were left alone: the default palette preset and the grid size are unchanged.

Film fields:   caption.from_zero, caption.arrival, accent, palette_preset, cuts.flash, freeze
Scene fields:  ambient, glow, zoom_macro, match, sprite_groups (via tile_group in archetype code), grid_px
"""
import math

import numpy as np

KIT_VERSION = 2               # films from templates/film.json at this version get the cut flash by default
SCENE_KEYS = ("ambient", "glow", "zoom_macro", "match", "grid_px")
FILM_KEYS = ("accent", "palette_preset", "cuts", "freeze")
AMBIENT_TYPES = ("particles", "drift", "gauge", "idle")
PRESETS = ("default", "dark-key")


# ---------------------------------------------------------------- validation
def validate(film):
    """Problems with the kit-option fields of a film (empty list when fine)."""
    errs = []
    pp = film.get("palette_preset", "default")
    if pp not in PRESETS:
        errs.append(f"palette_preset must be one of {PRESETS}")
    acc = film.get("accent")
    if acc is not None and not isinstance(acc, str):
        errs.append("accent must be a palette colour name")
    fz = film.get("freeze")
    if fz is not None:
        if not isinstance(fz, dict) or float(fz.get("dur", 0)) > 0.5:
            errs.append("freeze: one declared freeze per film, {\"t\": seconds, \"dur\": <= 0.5}")
    fl = (film.get("cuts") or {}).get("flash", True)
    if isinstance(fl, dict) and not 1 <= int(fl.get("frames", 2)) <= 3:
        errs.append("cuts.flash.frames must be 1 to 3")
    if isinstance(fl, dict) and "opacity" in fl and not 0.1 <= float(fl["opacity"]) <= 0.62:
        errs.append("cuts.flash.opacity must be 0.1 to 0.62")
    for s in film.get("scenes", []):
        sid = s.get("id")
        for a in s.get("ambient", []):
            if a.get("type") not in AMBIENT_TYPES:
                errs.append(f"scene {sid}: ambient type '{a.get('type')}' not in {AMBIENT_TYPES}")
        for g in s.get("glow", []):
            if not 2 <= int(g.get("steps", 3)) <= 5:
                errs.append(f"scene {sid}: glow steps must be 2 to 5 (smooth glow is not in the kit)")
            if not 2 <= float(g.get("radius", 0)) <= 90:
                errs.append(f"scene {sid}: glow radius is in logical pixels, 2 to 90")
        z = s.get("zoom_macro")
        if z:
            if z.get("dir") not in ("push", "pull"):
                errs.append(f"scene {sid}: zoom_macro.dir must be push or pull")
            if float(_t(z.get("t", [0, 0])[1], 99)) - float(_t(z.get("t", [0, 0])[0], 0)) < 1.5 and z.get("t", [0, "end"])[1] != "end":
                errs.append(f"scene {sid}: a zoom_macro lasts 1.5 s or more (punch-ins are for magnifier insets)")
        m = s.get("match")
        if m and not (m.get("anchor") or m.get("axis") == "scale"):
            errs.append(f"scene {sid}: match needs an anchor name or \"axis\": \"scale\"")
        gp = s.get("grid_px", 1)
        if int(gp) not in (1, 2, 3, 4):
            errs.append(f"scene {sid}: grid_px must be 1 to 4 (the base grid stays 1)")
    return errs


def _t(v, default):
    return v if isinstance(v, (int, float)) else default


def accent(film):
    """The film's one accent colour: caption key word, glow tint, gauge, flash tint default."""
    return film.get("accent") or ("amber" if film.get("palette_preset") != "dark-key" else "orange")


# ---------------------------------------------------------------- A7 palette presets
DARK_KEY = {
    "grade": {"brightness": -0.18, "contrast": 0.08, "saturation": 0.12, "warmth": -0.18},
    # neutral darks become tinted ones: shadows are navy, indigo or violet, never neutral black
    "remap": {"ink": "navy", "soot": "violet0", "deep": "indigo", "slate0": "violet0", "slate1": "violet1",
              "grey0": "slate3", "umber": "maroon"},
    "flash": "blue1",
    # the brightness gate reads these floors for a dark-key film: the 10th percentile of the 54 references in the
    # gate's own metric (mean and centre-40% luma of 255); the default floors 70/85 fail 78% of the references
    "light": {"mean_luma_min": 35, "center40_luma_min": 43},
}


def preset_light(film, light):
    """Brightness floors for the luma gate with the palette preset applied."""
    if film.get("palette_preset") != "dark-key":
        return light
    return dict(light, **DARK_KEY["light"])


def preset_scene(film, scene, mod):
    """Scene with the preset's sky applied: under dark-key an archetype with a time-of-day parameter that the scene
    leaves unset gets dusk (or night when it has no dusk sky); the dark-key grade darkens it further."""
    if film.get("palette_preset") != "dark-key" or mod is None or "tod" not in getattr(mod, "PARAMS", {}) \
            or "tod" in scene.get("params", {}):
        return scene
    tod = "dusk" if "dusk" in mod.PARAMS["tod"][1] else "night"     # dusk: the dark-key grade darkens it further
    return dict(scene, params=dict(scene.get("params", {}), tod=tod))


def preset_grade(film, g):
    """Grade with the palette preset folded in."""
    if film.get("palette_preset") != "dark-key":
        return g
    out = dict(g or {})
    for k, v in DARK_KEY["grade"].items():
        out[k] = out.get(k, 0) + v
    return out


def preset_remap(film, pal):
    """Index lookup table (len = palette size) applied after the quantize, or None."""
    if film.get("palette_preset") != "dark-key":
        return None
    lut = np.arange(len(pal.rgb), dtype=np.uint8)
    for a, b in DARK_KEY["remap"].items():
        if a in pal.index and b in pal.index:
            lut[pal.index[a]] = pal.index[b]
    return lut


# ---------------------------------------------------------------- A1 caption slot
def caption_track(tl, film):
    """Captions as shown. caption.from_zero (default false; the film template sets it true) extends the first
    caption back to frame 0, so text is on screen from the first frame. A number in it still waits for its word."""
    caps = [dict(c) for c in tl["captions"]]
    cf = film.get("caption") or {}
    if caps and cf.get("from_zero", False) and caps[0]["t"] > 0:
        caps[0]["t"] = 0.0
    return caps


def caption_changes_per_10s(captions, duration):
    n, prev = 0, None
    for c in captions:
        if c["text"] != prev:
            n += 1
        prev = c["text"]
    return 10.0 * n / max(1e-6, duration)


# ---------------------------------------------------------------- A3 cut flash
def flash_settings(film, pal):
    """(frames, colour index) of the flash on hard cuts, or None when off."""
    if "cuts" not in film and int(film.get("kit_version", 1)) < KIT_VERSION:
        return None                                   # a film made before this option keeps its old cuts
    fl = (film.get("cuts") or {}).get("flash", True)
    if fl is False:
        return None
    fl = fl if isinstance(fl, dict) else {}
    col = fl.get("color") or (DARK_KEY["flash"] if film.get("palette_preset") == "dark-key" else "cream1")
    return int(fl.get("frames", 2)), col


def transition_frames(film, tl, pal, cap=3):
    """Global frame indices of declared transition frames: the flash frames after each hard cut, and up to `cap`
    frames into any other transition. Label, caption and brightness gates skip them: a pale flash frame is part of
    the cut, not of the shot the gate is judging."""
    fl = flash_settings(film, pal)
    out, f0 = set(), 0
    for si, s in enumerate(tl["scenes"]):
        if si > 0:
            kind = s.get("transition", "cut")
            n = (fl[0] if fl else 0) if kind == "cut" else cap
            out.update(range(f0, f0 + min(n, cap, s["frames"])))
        f0 += s["frames"]
    return out


def flash_opacity(film):
    """Peak opacity of the cut flash: cuts.flash.opacity, or None for the default fade (0.62, 0.38, 0.2)."""
    fl = (film.get("cuts") or {}).get("flash")
    return float(fl["opacity"]) if isinstance(fl, dict) and "opacity" in fl else None


def flash_frame(idx, pal, color, k, n, opacity=None, keep=()):
    """Frame k (0-based) of an n-frame pale flash over a palette-index frame: a blend toward a palette colour that
    fades out (0.62, 0.38, 0.2, or `opacity` scaled the same way), snapped back to the palette without dither.
    keep: (x0, y0, x1, y1) boxes left untouched, so labels stay readable on the flash frame."""
    alpha = (0.62, 0.38, 0.2)[min(k, 2)] if n > 1 else 0.55
    if opacity is not None:
        alpha = opacity * alpha / (0.62 if n > 1 else 0.55)
    rgb = pal.rgb[idx].astype(np.float32)
    c = np.array(pal.c(color)[:3], dtype=np.float32)
    out = pal.quantize(rgb * (1 - alpha) + c * alpha, dither=False)
    H, W = idx.shape
    for x0, y0, x1, y1 in keep:
        x0, y0, x1, y1 = max(0, int(x0) - 5), max(0, int(y0) - 4), min(W, int(x1) + 5), min(H, int(y1) + 4)
        out[y0:y1, x0:x1] = idx[y0:y1, x0:x1]
    return out


# ---------------------------------------------------------------- scene hook (called by archetypes.build_scene)
def apply_scene(sc, film_opts=None):
    """Add the scene's declared kit options to a built Scene: ambient layers, stepped glows, the zoom macro.
    Called after the archetype's build() and before the camera is set."""
    film_opts = film_opts or {}
    spec = sc.spec
    sc.info.setdefault("ambient", [])
    acc = spec.get("_accent") or film_opts.get("accent") or "amber"
    for i, a in enumerate(spec.get("ambient", [])):
        AMBIENT[a["type"]](sc, a, i, acc)
    for i, g in enumerate(spec.get("glow", [])):
        stepped_glow(sc, g.get("at", "subject"), float(g["radius"]), steps=int(g.get("steps", 3)),
                     color=g.get("color", acc), strength=float(g.get("strength", 0.5)),
                     dither_edge=bool(g.get("dither_edge", True)), pulse=float(g.get("pulse", 0.0)), seed=i)
    if spec.get("zoom_macro"):
        zoom_macro(sc, spec["zoom_macro"])
    if spec.get("grid_px"):
        sc.info["grid_px"] = int(spec["grid_px"])


def meta_extras(sc):
    """Kit facts for the gates, merged into the scene meta at render time."""
    inf = sc.info
    drift = sum(1 for it in sc.items if it.get("kind") == "layer" and tuple(it.get("drift", (0, 0))) != (0.0, 0.0))
    return {"ambient": list(inf.get("ambient", [])), "glows": inf.get("glows", []), "sprite_groups": inf.get("sprite_groups", []),
            "zoom_macro": inf.get("zoom_macro"), "scale_bar": bool(inf.get("scale_bar")), "grid_px": int(inf.get("grid_px", 1)),
            "drift_layers": drift}


def layer_motion(sc, gap_s=0.4):
    """Does each continuous layer move on its own? For kit ambient layers, particle systems and drifting layers, the
    share of pixels it changes between two moments gap_s apart, drawn alone (effects over a fixed noise frame).
    A declared layer at 0 is dead. -> {name: share}."""
    out = {}
    t1 = min(sc.dur * 0.3, max(0.0, sc.dur - gap_s))
    t2 = t1 + gap_s
    base = np.random.default_rng(7).random((sc.H, sc.W, 3)).astype(np.float32) * 200
    keep = sc.cam
    for it in sc.items:
        name = it.get("name", "")
        if it["kind"] == "fx" and (name.startswith(("amb_", "particles:"))):
            shots = []
            for t in (t1, t2):
                sc.cam = sc.camera_at(t)
                fr = base.copy()
                it["fn"](fr, t, sc)
                shots.append(fr)
            out[name] = round(float((np.abs(shots[0] - shots[1]).max(-1) > 1).mean()), 5)
        elif it["kind"] == "layer" and (name.startswith("amb_") or tuple(it.get("drift", (0, 0))) != (0.0, 0.0)):
            if it["static"]:                               # a drifting layer moves when it travels 2 px over the scene
                dx = (abs(it["drift"][0]) + abs(it["drift"][1])) * sc.dur
                out[name] = 1.0 if dx >= 2.0 else 0.0
            else:
                arrs = []
                for t in (t1, t2):
                    cv = sc.canvas()
                    it["draw"](cv, t)
                    arrs.append(np.asarray(cv.im, dtype=np.int16))
                out[name] = round(float((np.abs(arrs[0] - arrs[1]).max(-1) > 0).mean()), 5)
    sc.cam = keep
    return out


# ---------------------------------------------------------------- A2 stepped glow
def ring_levels(steps, strength):
    """Brightness added inside ring k (k = 0 is the innermost); flat inside each ring, hard steps between."""
    return [strength * (steps - k) / steps for k in range(steps)]


def stepped_glow(sc, at, radius, steps=3, color="amber", strength=0.5, dither_edge=True, depth=1.0, pulse=0.0, seed=0, gate=None):
    """Constructed halo: 2 to 5 concentric flat rings with hard steps, radius in logical pixels, an optional
    checker-dithered outer edge one pixel wide. pulse 0..0.3 breathes the radius on twos. No smooth falloff."""
    if not 2 <= steps <= 5:
        raise ValueError("stepped_glow: steps must be 2 to 5")
    col = np.array(sc.pal.c(color)[:3], dtype=np.float32)
    levels = ring_levels(steps, strength)
    sc.info["lights"] += 1
    sc.info.setdefault("glows", []).append({"steps": steps, "radius": radius})

    def fn(frame, t, s):
        x, y, d = s._pos(at, t) if not isinstance(at, str) or at != "subject" else _subject_centre(s, t)
        sx, sy = s.project(x, y, depth if d is None else d)
        tt = math.floor(t * s.fps / 2) * 2 / s.fps
        r = radius * s._zy(s.cam[2], depth if d is None else d)[0] * (1 + pulse * math.sin(tt * 2.4 + seed))
        k = gate(t) if gate else 1.0
        if k <= 0 or r < 1:
            return
        x0, x1 = int(max(0, sx - r - 1)), int(min(s.W, sx + r + 2))
        y0, y1 = int(max(0, sy - r - 1)), int(min(s.H, sy + r + 2))
        if x1 <= x0 or y1 <= y0:
            return
        dd = np.sqrt((s._xx[y0:y1, x0:x1] - sx) ** 2 + (s._yy[y0:y1, x0:x1] - sy) ** 2)
        ring = np.floor(dd / r * steps).astype(int)            # 0 .. steps-1 inside, >= steps outside
        add = np.zeros_like(dd)
        for i, lv in enumerate(levels):
            add[ring == i] = lv * k
        if dither_edge:
            edge = (dd >= r) & (dd < r + 1.5)
            chk = ((s._yy[y0:y1, x0:x1].astype(int) + s._xx[y0:y1, x0:x1].astype(int)) & 1) == 0
            add[edge & chk] = levels[-1] * k * 0.5
        frame[y0:y1, x0:x1] += add[..., None] * col
    sc.fx("stepped_glow", fn)


def _subject_centre(s, t):
    if s.subject_fn is None:
        return s.W / 2, s.H * 0.55, s.subject_depth
    x0, y0, x1, y1 = s.subject_fn(t)
    return (x0 + x1) / 2, (y0 + y1) / 2, s.subject_depth


# ---------------------------------------------------------------- A4 ambient library
def _amb_particles(sc, a, i, acc):
    reg = a.get("region", [0, 100, sc.W, sc.H - 100])
    sc.particles(f"amb{i}", reg, int(a.get("count", 40)), vel=tuple(a.get("vel", (1.5, -3.0))), life=float(a.get("life", 6.0)),
                 colors=tuple(a.get("colors", ("grey3", "cream0"))), sway=(1.5, 0.3), depth=float(a.get("depth", 1.2)),
                 twinkle=float(a.get("twinkle", 0.3)))
    sc.info["ambient"].append("particles")


def _amb_drift(sc, a, i, acc):
    """Slow sliding band of haze or cloud dashes on its own depth; the layer drifts in px/s."""
    y, h = int(a.get("y", 110)), int(a.get("h", 40))
    cols = a.get("colors", ["slate2", "slate3"])
    rng = sc.rng(f"drift{i}")
    dashes = [(int(rng.integers(0, sc.W + 2 * sc.M)), int(y + rng.integers(0, h)), int(rng.integers(8, 30)), cols[j % len(cols)])
              for j in range(int(a.get("count", 18)))]

    def draw(cv, t):
        for x, yy, w, c in dashes:
            cv.rect(x - cv.ox, yy, w, 1, c)
    sc.layer(f"amb_drift{i}", draw, depth=float(a.get("depth", 0.6)), static=True, drift=(float(a.get("speed", 3.0)), 0.0))
    sc.info["ambient"].append("drift")


def _amb_gauge(sc, a, i, acc):
    """A screen-fixed bar gauge that steps every `step_s` (0.17 to 0.5 s). It shows no digits, so it adds motion
    without adding an unsourced number. value: an archetype value name (0..1 after vmin/vmax) or a time ramp."""
    x, y, w = int(a.get("x", 14)), int(a.get("y", sc.H - 40)), int(a.get("w", 60))
    step = float(a.get("step_s", 0.25))
    vname, lo, hi = a.get("value"), float(a.get("vmin", 0.0)), float(a.get("vmax", 1.0))
    col = np.array(sc.pal.c(a.get("color", acc))[:3], dtype=np.float32)
    frame_c = np.array(sc.pal.c("slate2")[:3], dtype=np.float32)
    dark = np.array(sc.pal.c("navy")[:3], dtype=np.float32)

    def fn(frame, t, s):
        tq = math.floor(t / step) * step
        if vname and vname in s.values:
            v = (float(s.values[vname](tq)) - lo) / max(1e-9, hi - lo)
        else:
            v = tq / max(1e-6, s.dur)
        v = min(1.0, max(0.0, v))
        frame[y - 1:y + 5, x - 1:x + w + 1] = frame_c
        frame[y:y + 4, x:x + w] = dark
        frame[y:y + 4, x:x + int(round(v * w))] = col
        for k in range(0, w + 1, max(4, w // 10)):
            frame[y + 5:y + 6, x + k] = frame_c
    sc.fx(f"amb_gauge{i}", fn)
    sc.info["ambient"].append("gauge")


def _amb_idle(sc, a, i, acc):
    """Idle sprite motion: the pixels inside a box (the subject box by default) bob 1 px on twos with a phase."""
    period = float(a.get("period_s", 1.6))
    amp = int(a.get("amp", 1))

    def fn(frame, t, s):
        if a.get("box"):
            x0, y0, x1, y1 = a["box"]
        elif s.subject_fn is not None:
            bx = s.subject_fn(t)
            (x0, y0), (x1, y1) = s.project(bx[0], bx[1], s.subject_depth), s.project(bx[2], bx[3], s.subject_depth)
        else:
            return
        tt = math.floor(t * s.fps / 2) * 2 / s.fps
        dy = int(round(amp * math.sin(2 * math.pi * tt / period + i)))
        x0, x1 = int(max(0, x0)), int(min(s.W, x1))
        y0, y1 = int(max(1 + amp, y0)), int(min(s.H - 1 - amp, y1))
        if dy and x1 > x0 and y1 > y0:
            frame[y0 + dy:y1 + dy, x0:x1] = frame[y0:y1, x0:x1].copy()
    sc.fx(f"amb_idle{i}", fn)
    sc.info["ambient"].append("idle")
    sc.secondary("idle bob")


AMBIENT = {"particles": _amb_particles, "drift": _amb_drift, "gauge": _amb_gauge, "idle": _amb_idle}


def continuous_layers(meta):
    """Declared continuous layers of a rendered scene: kit ambient layers plus the archetype's own particle systems,
    drifting layers and secondary motions. -> (count, names)."""
    names = list(meta.get("ambient", []))
    names += [f"particles x{meta.get('particles', 0)}"] if meta.get("particles", 0) and "particles" not in names else []
    names += [f"secondary: {s}" for s in meta.get("secondary", []) if s != "idle bob" and not s.startswith("amb")]
    if meta.get("drift_layers"):
        names.append("drifting layer")
    return len(names), names


# ---------------------------------------------------------------- A5 zoom macro and scale bar
NICE = (1, 2, 5)


def nice_bar(m_per_px, lo=18, hi=56):
    """(metres, px) of a round scale-bar length (1, 2 or 5 times a power of ten) between lo and hi pixels."""
    best = None
    for e in range(-12, 10):
        for n in NICE:
            m = n * 10.0 ** e
            px = m / m_per_px
            if lo <= px <= hi and (best is None or abs(px - 34) < abs(best[1] - 34)):
                best = (m, px)
    return best


def fmt_m(m):
    """Scale-bar label in KM, M, CM or MM with thousands separators ('200,000 KM'). Below 1 mm the length is written
    in CM ('0.05 CM'): the caps pixel font has no micro sign, and 'UM' reads as a word."""
    for unit, k in (("KM", 1e3), ("M", 1.0), ("CM", 1e-2), ("MM", 1e-3)):
        if m >= k * 0.999:
            v = m / k
            return (f"{v:,.0f}" if v >= 1 else f"{v:g}") + " " + unit
    v = m / 1e-2
    return f"{float(f'{v:.3g}'):f}".rstrip("0").rstrip(".") + " CM"


def zoom_macro(sc, z):
    """Continuous push-in or pull-out reveal: a camera zoom from zoom[0] to zoom[1] (push) or back (pull) over t,
    eased in and out, centred on an anchor, with a screen-fixed scale bar whose round length steps (1, 2, 5 x 10^k)
    as the zoom crosses each level. Scale comes from z["m_per_px"] or the scene ruler (sc.px_per_m)."""
    t0 = _resolve_t(sc, z.get("t", [0, "end"])[0])
    t1 = _resolve_t(sc, z.get("t", [0, "end"])[1])
    za, zb = z.get("zoom", [1.0, 2.0])
    if z.get("dir") == "pull":
        za, zb = zb, za
    anchor = z.get("anchor", "subject")
    cam = dict(sc.spec.get("camera") or {})
    move = {"t0": t0, "t1": t1, "from": {"x": 0, "y": 0, "zoom": za}, "to": {"anchor": anchor, "zoom": zb} if anchor != "rest"
            else {"x": 0, "y": 0, "zoom": zb}, "ease": "inout"}
    keep = [m for m in cam.get("moves", []) if isinstance(m.get("t1"), (int, float)) and m["t1"] <= t0 + 1e-6]
    if keep:                                           # a match-cut lead-in stays; the zoom starts where it ends
        move["t0"] = max(t0, keep[-1]["t1"])
        move.pop("from")
    cam = {"moves": keep + [move]}
    sc.spec = dict(sc.spec, camera=cam)
    sc.info["zoom_macro"] = {"dir": z.get("dir"), "t": [t0, t1], "zoom": [za, zb]}
    ppm = z.get("px_per_m") or (sc.px_per_m() if hasattr(sc, "px_per_m") else None)
    if not z.get("bar", True) or not ppm:
        return
    from .font import font
    fnt = font("label8")
    bx, by = int(z.get("bar_x", 16)), int(z.get("bar_y", sc.H - 28))
    ink = np.array(sc.pal.c("cream1")[:3], dtype=np.float32)
    dark = np.array(sc.pal.c("navy")[:3], dtype=np.float32)
    glyph_cache = {}

    def text_mask(s):
        if s not in glyph_cache:
            m = fnt.mask(s, 0)[:fnt.cap_height]
            glyph_cache[s] = np.repeat(np.repeat(m, 2, 0), 2, 1)
        return glyph_cache[s]

    def fn(frame, t, s):
        zoom = s.cam[2]
        bar = nice_bar(1.0 / (ppm * zoom))
        if bar is None:
            return
        m, px = bar
        w = int(round(px))
        lab = fmt_m(m)
        tm = text_mask(lab)
        ty, tx = by - 4 - tm.shape[0], bx
        h, ww = tm.shape
        if ty >= 5 and tx + ww + 5 < s.W:                   # plate wide enough that G39's ring reads it
            frame[ty - 5:ty + h + 2, max(0, tx - 5):tx + ww + 5] = dark
        frame[by - 2:by + 4, bx - 2:bx + w + 2] = dark
        frame[by:by + 2, bx:bx + w] = ink
        frame[by - 2:by + 4, bx:bx + 1] = ink
        frame[by - 2:by + 4, bx + w - 1:bx + w] = ink
        if hasattr(s, "log_bar"):
            s.log_bar(m)
        if ty >= 5 and tx + ww + 5 < s.W:
            frame[ty:ty + h, tx:tx + ww][tm] = ink
            if hasattr(s, "log_text"):
                s.log_text("fx:scale_bar", (tx, ty, tx + ww, ty + h), lab)
    sc.fx("scale_bar", fn)
    sc.info["scale_bar"] = True


def _resolve_t(sc, v):
    if isinstance(v, (int, float)):
        return float(v)
    if v == "end":
        return sc.dur
    if isinstance(v, str) and v.endswith("%"):
        return sc.dur * float(v[:-1]) / 100
    if isinstance(v, str) and v.startswith("end-"):
        return sc.dur - float(v[4:])
    return float(v)


def punch_ins(film):
    """Camera moves that jump zoom by 0.3 or more in under 0.4 s and are not marked as a magnifier inset."""
    out = []
    for s in film.get("scenes", []):
        for mv in (s.get("camera") or {}).get("moves", []):
            a, b = mv.get("from", {}).get("zoom"), mv.get("to", {}).get("zoom")
            t0, t1 = mv.get("t0"), mv.get("t1")
            if isinstance(a, (int, float)) and isinstance(b, (int, float)) and isinstance(t0, (int, float)) and isinstance(t1, (int, float)):
                if abs(b - a) >= 0.3 and t1 - t0 < 0.4 and not mv.get("inset"):
                    out.append((s["id"], t0))
    return out


# ---------------------------------------------------------------- A3 match cut
MATCH_SHARE = (0.05, 0.60)    # subject height as a share of frame height on either side of a match cut


def _subject_share(sc, t):
    """Height of the scene's subject box on screen as a share of the frame, under the camera at t."""
    if sc.subject_fn is None:
        return None
    sc.cam = sc.camera_at(t)
    x0, y0, x1, y1 = sc.subject_fn(t)
    (_, a), (_, b) = sc.project(x0, y0, sc.subject_depth), sc.project(x1, y1, sc.subject_depth)
    return abs(b - a) / sc.H


def resolve_matches(film, build_scene, pal, fps=24):
    """For every scene with "match": {"anchor": name}, offset its opening camera so that anchor sits where the same
    anchor sat at the end of the previous scene (same screen position, same zoom). Returns a new film dict and a
    list of (scene id, error px before, after). "axis": "scale" relies on the screen-fixed scale bar and changes nothing."""
    scenes = [dict(s) for s in film["scenes"]]
    report = []
    for i in range(1, len(scenes)):
        m = scenes[i].get("match")
        if not m or not m.get("anchor"):
            continue
        name = m["anchor"]
        a = build_scene(scenes[i - 1], pal, film.get("seed", 0), fps)
        b = build_scene(scenes[i], pal, film.get("seed", 0), fps)
        if name not in a.anchors or name not in b.anchors:
            report.append((scenes[i]["id"], None, None, [None, None], ["anchor missing on one side"]))
            continue
        a.cam = a.camera_at(a.dur)
        pa = a.project(*a.anchors[name][0](a.dur), a.anchors[name][1])
        b.cam = b.camera_at(0.0)
        pb = b.project(*b.anchors[name][0](0.0), b.anchors[name][1])
        err0 = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
        hold = float(m.get("settle_s", 1.0))
        z0 = a.cam[2]
        dx, dy = -(pa[0] - a.W / 2) / z0, -(pa[1] - a.H / 2) / z0
        cam = dict(scenes[i].get("camera") or {})
        moves = list(cam.get("moves") or [])
        lead = {"t0": 0, "t1": hold, "from": {"anchor": name, "x": round(dx, 2), "y": round(dy, 2), "zoom": round(z0, 3)},
                "to": {"x": b.cam[0], "y": b.cam[1], "zoom": b.cam[2]}, "ease": "inout"}
        scenes[i]["camera"] = {"moves": [lead] + [dict(mv, t0=max(mv.get("t0", 0), hold) if isinstance(mv.get("t0", 0), (int, float)) else mv["t0"]) for mv in moves]}
        b2 = build_scene(scenes[i], pal, film.get("seed", 0), fps)
        b2.cam = b2.camera_at(0.0)
        pb2 = b2.project(*b2.anchors[name][0](0.0), b2.anchors[name][1])
        shares = [_subject_share(a, a.dur), _subject_share(b2, 0.0)]
        if shares[1] and shares[1] > MATCH_SHARE[1] and z0 > 1.0:     # framing first: back the opening zoom off
            z1 = max(1.0, z0 * MATCH_SHARE[1] / shares[1])
            lead["from"] = dict(lead["from"], zoom=round(z1, 3), x=round(dx * z0 / z1, 2), y=round(dy * z0 / z1, 2))
            b2 = build_scene(scenes[i], pal, film.get("seed", 0), fps)
            b2.cam = b2.camera_at(0.0)
            pb2 = b2.project(*b2.anchors[name][0](0.0), b2.anchors[name][1])
            shares[1] = _subject_share(b2, 0.0)
        warn = [f"{side} {sh:.0%}" for side, sh in zip(("out", "in"), shares)
                if sh is not None and not MATCH_SHARE[0] <= sh <= MATCH_SHARE[1]]
        report.append((scenes[i]["id"], round(err0, 1), round(math.hypot(pa[0] - pb2[0], pa[1] - pb2[1]), 1),
                       [None if x is None else round(x, 3) for x in shares], warn))
    return dict(film, scenes=scenes), report


# ---------------------------------------------------------------- A6 tiled sprites and rim edges
def tile_group(sc, name, draw_sprite, positions, variants=3, palette_shift=True, jitter_px=1, phase=True, depth=1.0,
               shifts=None, twos=True, period_s=1.2):
    """Draw a group of one sprite. draw_sprite(cv, x, y, variant, shift, t_phase) paints one instance.
    6 or more instances need variants >= 3 or palette_shift, plus jitter_px >= 1 and phase offsets (gate G40).
    shifts: list of {from: to} colour maps for per-instance palette shifts."""
    rng = sc.rng("tile_" + name)
    n = len(positions)
    var = rng.integers(0, max(1, variants), n)
    jit = rng.integers(-jitter_px, jitter_px + 1, (n, 2)) if jitter_px else np.zeros((n, 2), int)
    ph = rng.random(n) * period_s if phase else np.zeros(n)
    shifts = shifts or [{}, {"tan": "ochre"}, {"grey3": "grey2"}]
    sh = rng.integers(0, len(shifts), n) if palette_shift else np.zeros(n, int)

    def draw(cv, t):
        for k, (x, y) in enumerate(positions):
            draw_sprite(cv, x + int(jit[k, 0]), y + int(jit[k, 1]), int(var[k]), shifts[int(sh[k])], t + float(ph[k]))
    sc.layer("tiles_" + name, draw, depth=depth, static=False, twos=twos)
    sc.info.setdefault("sprite_groups", []).append({"name": name, "count": n, "variants": int(min(variants, n)),
                                                     "palette_shift": bool(palette_shift), "jitter_px": int(jitter_px),
                                                     "phase": bool(phase)})
    sc.kind(name)


def tile_rule_problems(groups):
    out = []
    for g in groups:
        if g["count"] >= 6:
            varied = g["variants"] >= 3 or g["palette_shift"]
            if not (varied and g["jitter_px"] >= 1 and g["phase"]):
                out.append(f"{g['name']}: {g['count']} instances with {g['variants']} variants, palette shift {g['palette_shift']}, "
                           f"jitter {g['jitter_px']} px, phase offsets {g['phase']}")
    return out


def rim_edge(cv, light=(-1, -1), rim="cream0", outline="ink", fill_from_inside=True):
    """Sprite edge style "rim": the black outline is replaced by the neighbouring fill colour, then the edge that
    faces the light is lit with a lighter colour. light: (dx, dy) toward the light."""
    a = cv.get()
    ink = np.array(cv.pal.c(outline)[:3])
    solid = a[..., 3] > 0
    is_ink = solid & np.all(a[..., :3] == ink, -1)
    if fill_from_inside and is_ink.any():
        src = a.copy()
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            nb = np.roll(np.roll(src, dy, 0), dx, 1)
            nb_ok = (nb[..., 3] > 0) & ~np.all(nb[..., :3] == ink, -1)
            take = is_ink & nb_ok
            a[take, :3] = nb[take, :3]
            is_ink &= ~take
        a[is_ink, 3] = 0
    cv.set(a)
    cv.rim(rim, int(light[0]), int(light[1]))
    return cv
