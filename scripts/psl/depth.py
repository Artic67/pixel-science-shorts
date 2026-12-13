"""Depth planes for 2.5D scenes (GRAPHICS_QA_RULES R1, R10 to R17).

An archetype registers each layer as a named plane with a depth z from 0 (far) to 1 (near):

    from psl import depth
    depth.setup(sc, haze="blue1", subject_z=0.75)
    depth.plane(sc, "sky", 0.0, draw_sky)                    # haze follows z
    depth.plane(sc, "boat", 0.75, draw_boat, static=False, ground_y=330, group="mid")
    depth.plane(sc, "rock", 1.0, draw_rock, role="foreground")
    depth.sort_by_ground(sc)                                  # R1: back to front by ground contact per group

z maps to the engine's parallax factor k (R11: 0.1 backdrop, 0.3 far, 0.6 mid, 1.0 subject, 1.6 foreground) and
the scene switches to free parallax, so a dolly (zoom) separates the planes as well as a truck does. Planes
farther than the subject blend toward the haze colour and lose contrast in proportion to their distance (R12).
`sc.planes` keeps the plane list; scripts/depth_check.py measures it."""
import math

import numpy as np

from psl.style import snap, texture  # noqa: E402

K_TABLE = ((0.0, 0.1), (0.3, 0.3), (0.5, 0.6), (0.75, 1.0), (1.0, 1.6))


def k_of_z(z):
    """Parallax factor for a plane at depth z (piecewise linear through K_TABLE)."""
    zs = [a for a, _ in K_TABLE]
    ks = [b for _, b in K_TABLE]
    return float(np.interp(float(z), zs, ks))


def setup(sc, haze="blue1", subject_z=0.75, strength=0.55, contrast=0.5, free=True):
    sc.planes = []
    sc.depth_cfg = {"haze": haze, "subject_z": float(subject_z), "strength": float(strength),
                    "contrast": float(contrast)}
    if free:
        sc.free_parallax = True
    sc.info.setdefault("contact_shadows", [])
    return sc.depth_cfg


def haze_amount(sc, z):
    cfg = sc.depth_cfg
    sz = cfg["subject_z"]
    if z >= sz:
        return 0.0
    return cfg["strength"] * (sz - z) / sz


def apply_haze(arr, color_rgb, amt, contrast=0.55):
    """RGBA uint8 array -> same, RGB pulled toward the haze colour by amt and its contrast cut by amt*contrast."""
    if amt <= 0:
        return arr
    a = arr.astype(np.float32)
    rgb = a[..., :3]
    m = a[..., 3] > 0
    if m.any():
        mean = rgb[m].mean(0)
        rgb = mean + (rgb - mean) * (1 - amt * contrast)
    rgb = rgb * (1 - amt) + np.asarray(color_rgb, np.float32)[:3] * amt
    a[..., :3] = np.clip(rgb, 0, 255)
    return a.astype(np.uint8)


def fog_rows(rgb, fog, color_rgb):
    """Per-pixel haze for a surface that spans depth (an ocean, a floor): fog is an (H, W) 0..1 map."""
    f = np.clip(fog, 0, 1)[..., None]
    return rgb * (1 - f) + np.asarray(color_rgb, np.float32)[:3] * f


def plane(sc, name, z, draw, static=True, twos=False, haze=None, ground_y=None, group=None, role=None,
          drift=(0.0, 0.0), k=None, emissive=False):
    """Register a layer as a depth plane. haze: None follows z; a number fixes it (0 for a plane that hazes
    itself per pixel). role: 'backdrop', 'far', 'mid', 'subject', 'foreground' or 'ui' (ui is skipped by tests).
    emissive: a light source (sun disc, lamp, explosion); depth_check leaves it out of the haze order (R12 is about
    reflected light)."""
    cfg = getattr(sc, "depth_cfg", None) or setup(sc)
    amt = haze_amount(sc, z) if haze is None else float(haze)
    col = sc.pal.c(cfg["haze"])

    def wrapped(cv, t):
        draw(cv, t)
        if amt > 0:
            cv.set(apply_haze(cv.get(), col, amt, cfg["contrast"]))

    kk = k_of_z(z) if k is None else float(k)
    it = sc.layer(name, wrapped, depth=kk, static=static, twos=twos, drift=drift)
    if role is None:
        role = ("foreground" if z >= 0.95 else "subject" if z >= cfg["subject_z"] - 0.01 else
                "mid" if z >= 0.45 else "far" if z >= 0.2 else "backdrop")
    it.update({"z": float(z), "k": kk, "haze": amt, "haze_rgb": col, "ground_y": ground_y, "group": group, "role": role,
               "raw_draw": draw, "emissive": bool(emissive)})
    sc.planes.append({"name": name, "z": float(z), "k": kk, "haze": round(amt, 3), "role": role,
                      "ground_y": ground_y})
    return it


def contact_shadow(sc, name):
    """Declare that an object casts a contact shadow on its ground plane (R15); depth_check reports it."""
    sc.info.setdefault("contact_shadows", []).append(name)


def sort_by_ground(sc):
    """R1: inside each run of consecutive items that share a group, draw back to front by ground_y (smaller y is
    farther). Items without a group or ground_y keep their place."""
    out, i, items = [], 0, sc.items
    while i < len(items):
        g = items[i].get("group")
        if g is None or items[i].get("ground_y") is None:
            out.append(items[i])
            i += 1
            continue
        j = i
        while j < len(items) and items[j].get("group") == g and items[j].get("ground_y") is not None:
            j += 1
        out.extend(sorted(items[i:j], key=lambda it: it["ground_y"]))
        i = j
    sc.items[:] = out
    return [it.get("name") for it in out]


# from films/airplane-windows/local_aw_art.py (soft_dither_fade)
def soft_dither_fade(arr, side="bottom", px=10):
    """Coarse dither fade on an RGBA array's alpha along one edge (R13 softness without blur)."""
    from psl.palette import bayer8
    H, W = arr.shape[:2]
    b = np.tile(bayer8(), (H // 8 + 1, W // 8 + 1))[:H, :W]
    if side == "top":
        ramp = np.clip(np.arange(H) / px, 0, 1)[:, None]
    elif side == "left":
        ramp = np.clip(np.arange(W) / px, 0, 1)[None, :]
    elif side == "right":
        ramp = np.clip((W - 1 - np.arange(W)) / px, 0, 1)[None, :]
    else:
        ramp = np.clip((H - 1 - np.arange(H)) / px, 0, 1)[:, None]
    keep = b < ramp
    arr[..., 3] = np.where(keep, arr[..., 3], 0)
    return arr


# from films/airplane-windows/local_aw_art.py (plane_flat)
def plane_flat(sc, name, z, draw, **kw):
    """depth.plane with the haze applied here and the result snapped to flat palette colours."""
    from psl import depth as _d
    amt = _d.haze_amount(sc, z) if kw.pop("haze", None) is None else 0.0
    col = sc.pal.c(sc.depth_cfg["haze"])
    con = sc.depth_cfg["contrast"]

    tex = kw.pop("texture", True)

    def wrapped(cv, t):
        draw(cv, t)
        if tex:
            texture(cv)
        if amt > 0:
            cv.set(_d.apply_haze(cv.get(), col, amt, con))
        snap(cv)
    it = plane(sc, name, z, wrapped, haze=0.0, **kw)
    sc.planes[-1]["haze"] = round(amt, 3)

    def raw(cv, t):                                  # the same plane without haze: depth_check measures the difference
        draw(cv, t)
        if tex:
            texture(cv)
        snap(cv)
    it["raw_draw"], it["haze"], it["haze_rgb"] = raw, amt, col
    return it


# from acid-rain/local_archetypes/bk_ar_rain.py (_soften)
def soften(arr, k):
    """Out-of-focus look in pixel art: pull colours toward the layer's mean (less contrast, no hard highlights) and
    grow the silhouette by one pixel with a faint halo. No alpha dither (it reads as a mesh)."""
    if k <= 0.02:
        return arr
    a = arr.astype(np.float32)
    m = a[..., 3] > 0
    if not m.any():
        return arr
    mean = a[m, :3].mean(0)
    a[..., :3] = np.where(m[..., None], a[..., :3] * (1 - 0.6 * k) + mean * 0.6 * k, a[..., :3])
    halo = np.zeros_like(m)
    for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
        halo |= np.roll(m, (dy, dx), (0, 1))
    halo &= ~m
    a[halo, :3] = mean
    a[halo, 3] = 120 * k
    return a


# ====================================================================== library v1 additions
OCC_SHARE = (0.08, 0.12)            # R24: the foreground occluder covers 8 to 12 % of the frame


def _coverage(draw, sc):
    """Share of the home view a draw(cv, t) covers at t = 0 (alpha > 127)."""
    cv = sc.canvas()
    draw(cv, 0.0)
    a = np.array(cv.im)[sc.M:sc.M + sc.H, sc.M:sc.M + sc.W, 3]
    return float((a > 127).mean()), a > 127


def occluder(sc, kind="rock", corner="bl", share=0.10, avoid=(), seed=0, z=1.0, name="fg_occluder", draw=None):
    """R24 foreground occluder: a dark element in a lower corner, sized to cover `share` of the frame (8 to 12 %) and
    kept off every box in `avoid` (hero, caption, chips: (x0, y0, x1, y1) in home-view px; the caption safe zone is
    always avoided). kind: 'rock' (sprites.rock), 'branch' (sprites.branch, top corners) or a custom draw(cv, t, w, h,
    corner) that fills a w x h box anchored in the corner. Tries the other lower corner and smaller sizes before
    giving up; returns the registered plane, with it['occluder'] = {'share', 'box', 'corner'}."""
    from psl import sprites, style
    share = min(max(share, OCC_SHARE[0]), OCC_SHARE[1])
    avoid = list(avoid) + [style.SAFE["caption"]]
    corners = ["tr"] if kind == "branch" else [corner] + [c for c in ("bl", "br") if c != corner]

    def make(c, w, h):
        if draw is not None:
            return lambda cv, t: draw(cv, t, w, h, c)
        if kind == "branch":                                   # fixed art entering from the top-right corner
            return lambda cv, t: sprites.branch(cv, t)
        return lambda cv, t: sprites.rock(cv, t, "left" if c in ("bl", "tl") else "right", w, h, sc.H + sc.M, seed,
                                          spray=False)

    best = None
    for c in corners:
        w, h = int(sc.W * 0.42), int(sc.H * 0.16)
        for _ in range(24):
            fn = make(c, w, h)
            cov, m = _coverage(fn, sc)
            ys, xs = np.where(m)
            if xs.size == 0:
                break
            box = (int(xs.min()), int(ys.min()), int(xs.max()) + 1, int(ys.max()) + 1)
            clash = any(not (box[2] <= a[0] or a[2] <= box[0] or box[3] <= a[1] or a[3] <= box[1]) and
                        m[max(0, int(a[1])):int(a[3]), max(0, int(a[0])):int(a[2])].any() for a in avoid)
            if not clash and OCC_SHARE[0] <= cov <= OCC_SHARE[1]:
                best = (fn, cov, box, c)
                break
            if clash:                                  # lower and wider: keep the area, leave the boxes above
                w, h = min(int(w * 1.18), sc.W + 2 * sc.M), max(6, int(h * 0.82))
            else:
                f = math.sqrt(share / max(cov, 1e-4))
                w, h = max(8, int(w * f)), max(6, int(h * f))
        if best:
            break
    if best is None:
        raise ValueError(f"occluder: no corner fits {share:.0%} of the frame clear of {len(avoid)} boxes")
    fn, cov, box, c = best
    it = plane(sc, name, z, fn, role="foreground", haze=0.0)
    it["occluder"] = {"share": round(cov, 3), "box": box, "corner": c, "target": share}
    it["occ_make"], it["occ_wh"] = (lambda w_, h_, c_=c: make(c_, w_, h_)), (w, h)
    sc.info.setdefault("occluders", []).append(it["occluder"])
    return it


def _cov_cam(sc, it, t):
    sc.cam = sc.camera_at(t)
    iy, ix = sc._maps(it["depth"], it["drift"], t)
    return float((it["arr"][iy][:, ix][..., 3] > 127).mean())


def finalize(sc):
    """Called by build_scene after the camera is set: rescale every occluder so it covers its target share at 60 % of
    the scene under the scene's camera (a push-in or a truck moves the k = 1.6 foreground out of frame)."""
    t = sc.dur * 0.6
    for it in sc.items:
        if "occ_make" not in it:
            continue
        w0, h0 = it["occ_wh"]
        target = it["occluder"]["target"]

        def at(f):
            fn = it["occ_make"](max(8, int(w0 * f)), max(6, int(h0 * f)))
            cv = sc.canvas()
            fn(cv, 0.0)
            it["arr"], it["draw"], it["raw_draw"] = np.array(cv.im), fn, fn
            return _cov_cam(sc, it, t)

        cov, lo, hi, f = _cov_cam(sc, it, t), 0.25, 3.0, 1.0      # bisection on the scale (coverage is not linear)
        for _ in range(16):
            if OCC_SHARE[0] <= cov <= OCC_SHARE[1]:
                break
            lo, hi = (f, hi) if cov < target else (lo, f)
            f = (lo + hi) / 2
            cov = at(f)
        w, h = max(8, int(w0 * f)), max(6, int(h0 * f))
        it["occ_wh"] = (w, h)
        it["occluder"]["share_cam"] = round(_cov_cam(sc, it, t), 3)
    sc.cam = sc.camera_at(0.0)


def ambient(sc, kind="motes", z=0.5, n=40, color="grey4", speed=(6.0, -2.0), seed=0, name="ambient", box=None):
    """R22 ambient motion layer: something always moves. kind 'motes' (slow drifting particles), 'haze' (a soft band
    sliding sideways) or 'rain' (sprites.rain at this depth). Registered as a non-static plane so every frame moves."""
    from psl import sprites
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box or (-sc.M, int(sc.H * 0.22), sc.W + sc.M, sc.H + sc.M)
    pts = rng.uniform((x0, y0), (x1, y1), (n, 2))
    ph = rng.uniform(0, 2 * math.pi, n)
    vx, vy = speed

    def motes(cv, t):
        for (px, py), p in zip(pts, ph):
            x = x0 + (px - x0 + vx * t + 2 * math.sin(t * 0.7 + p)) % (x1 - x0)
            y = y0 + (py - y0 + vy * t) % (y1 - y0)
            cv.px(x, y, color, alpha=150 + int(80 * math.sin(t * 1.3 + p)))

    def haze_band(cv, t):
        for k in range(3):
            yy = y0 + (y1 - y0) * (0.25 + 0.25 * k)
            xx = x0 + ((vx * 2 * t + k * 90) % (x1 - x0 + 160)) - 80
            cv.ellipse(xx, yy, 70, 6, color, alpha=40)

    def rain(cv, t):
        sprites.rain(cv, (x0, y0, x1, y1), n, 9, color, t, seed=seed)

    fn = {"motes": motes, "haze": haze_band, "rain": rain}[kind]
    it = plane(sc, name, z, fn, static=False, haze=0.0)
    sc.info.setdefault("ambient", []).append(name)
    sc.particles(name + "_glints", (x0, y0, x1 - x0, y1 - y0), max(6, n // 4), vel=(vx * 0.5, vy * 0.5 - 1.0),
                 life=5.0, colors=(color,), depth=z, twinkle=0.3)        # kit particle system (detail floor)
    return it


def plane_ids(sc, t):
    """Plane-id buffer at time t: (ids, planes). ids is an (H, W) int array holding, per screen pixel, the index into
    planes of the nearest plane that covers it (alpha > 127), or -1. planes is the list of plane items (z order as
    composed). depth_check reads each plane's own pixels through it, before compositing and the final grade."""
    sc.cam = sc.camera_at(t)
    sc.t, sc.f = t, int(round(t * sc.fps))
    planes = [it for it in sc.items if it.get("kind") == "layer" and "z" in it]
    ids = np.full((sc.H, sc.W), -1, np.int32)
    layers = []
    for i, it in enumerate(planes):
        if it["static"]:
            arr = it["arr"]
        else:
            cv = sc.canvas()
            it["draw"](cv, t)
            arr = np.array(cv.im)
        iy, ix = sc._maps(it["depth"], it["drift"], t)
        src = arr[iy][:, ix]
        ids[src[..., 3] > 127] = i
        layers.append(src)
    return ids, planes, layers


def save_plane_ids(sc, t, path):
    """Write the plane-id buffer as a PNG beside a frame (one grey level per plane, legend in a .json)."""
    import json
    from PIL import Image
    ids, planes, _ = plane_ids(sc, t)
    lv = np.where(ids < 0, 0, 40 + (ids * 215 // max(1, len(planes) - 1))).astype(np.uint8)
    Image.fromarray(lv).save(path)
    legend = {int(40 + (i * 215 // max(1, len(planes) - 1))): p["name"] for i, p in enumerate(planes)}
    Path_ = __import__("pathlib").Path
    Path_(path).with_suffix(".json").write_text(json.dumps(legend, indent=1), encoding="utf-8")
    return path


def ui_last(sc):
    """Move every item with role "ui" (chips, source chip) to the end of sc.items, keeping the order otherwise, so
    a chip plane registered before depth.occluder is not drawn under it (icefire: four source chips were hidden)."""
    ui = [i for i in sc.items if isinstance(i, dict) and i.get("role") == "ui"]
    if ui:
        sc.items[:] = [i for i in sc.items if not (isinstance(i, dict) and i.get("role") == "ui")] + ui
    return len(ui)


def finish(sc, region=(-48, -48, 318, 528)):
    """Kit contract for library archetypes (test_archetypes detail floor): a load assertion that the subject stays in
    frame, at least one light pool, and the occluder and ambient layers counted as kinds."""
    if sc.subject_fn is not None:
        sc.inside("subject", sc.subject_fn, region)
    ui_last(sc)
    if not sc.info.get("lights"):
        sc.light((135, 140), 90, "gold", 0.12, depth=0.75)
    extra = [o.get("kind", "occluder") + " occluder" for o in sc.info.get("occluders", [])]
    extra += [a + " layer" for a in sc.info.get("ambient", [])] + ["glints", "contact shadow"]
    sc.kind(*extra)
