"""Snow crystal growth: one flake grown on a hex lattice from a path through cloud conditions, two flakes from the
same seed on different paths, and a scale-crossing zoom from the whole flake down to the ice lattice."""
import json
import math

import numpy as np

from psl import refkit
from psl.font import font

NAME = "bk_snowflake"
DOC = ("Snow crystal growth under a dark winter sky with falling snow and drifting haze. The flake is grown by a "
       "simplified vapour-diffusion model (Reiter type) on a hex lattice, driven by a path of (temperature, humidity) "
       "segments, then rasterized to the pixel grid cell by cell. The six-fold core is exact by construction; small "
       "seeded noise outside the core keeps side branches nearly, not exactly, alike. Mode flake: one flake grows in "
       "steps (grow), optional tilt to a hexagonal prism, a morphology strip (-2 C plate, -5 C needle, -15 C plate) whose "
       "cursor follows the path, and pulses that run up all six arms at once. Mode pair: two flakes from the same seed on "
       "two paths, side by side, each with a mini strip. Mode zoom: exponential zoom (zoom_log) from the grown flake to "
       "the honeycomb of the ice lattice (spacing a), with a stepping screen scale bar.")
DEF_PATH = [{"T": -2, "rh": 0.6, "dt": 1.0}, {"T": -5, "rh": 0.5, "dt": 0.6}, {"T": -15, "rh": 1.0, "dt": 3.0},
            {"T": -2, "rh": 0.3, "dt": 0.6}, {"T": -15, "rh": 1.0, "dt": 1.5}]
DEF_PATH_B = [{"T": -2, "rh": 0.2, "dt": 2.5}, {"T": -15, "rh": 0.5, "dt": 1.0}, {"T": -5, "rh": 0.5, "dt": 1.0},
              {"T": -2, "rh": 0.15, "dt": 1.4}]
PARAMS = {
    "mode": ("flake", "flake, pair or zoom"),
    "path": (DEF_PATH, "flake A's path: list of {T: deg C, rh: humidity 0..1, dt: share of the growth time}"),
    "path_b": (DEF_PATH_B, "pair: flake B's path, same form; same seed and same model as flake A"),
    "grow": (1.0, "0..1 share of the path grown, shown in steps (animatable)"),
    "ticks": (36, "number of growth steps the whole path is shown in"),
    "cell_px": (1.7, "flake and zoom: px per lattice cell (pair always 1.0); zoom starts at this size"),
    "radius_cells": (56, "tip radius of the fully grown flake in lattice cells"),
    "size_mm": (2.0, "real tip-to-tip size of the fully grown flake (declared for the scale gates)"),
    "seed_r": (3, "radius of the hexagonal seed in cells"),
    "jitter": (0.1, "per-cell vapour noise outside the core: 0 makes the arms exact copies"),
    "tilt": (0.0, "0 top view .. 1 tilted so the prism's side facets show (animatable)"),
    "facets": (0.0, "0..1 highlights the six side facets and the top basal facet of the prism (animatable)"),
    "strip": (0.0, "0..1 reveal of the morphology strip under the flake (animatable)"),
    "pulse": (0.0, "0..1 six markers run from the centre to all six tips at once; 0 is off (animatable)"),
    "zoom_log": (0.0, "zoom: 0 the whole flake .. 1 the lattice with spacing a 40 px wide; exponential (animatable)"),
    "lattice_nm": (0.45176, "zoom: ice lattice constant a in nm (Megaw 1934 via Kumai)"),
    "start_x": (135, "zoom: flake centre x at zoom_log 0 (match the flake of the scene before)"),
    "noise_seed": (11, "seed of flake A's noise field (flake B uses it plus 12); keep it the same in every scene"),
    "haze": (0.6, "drifting haze strength 0..1"),
}
CAMERAS = {
    "rest": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "linear"}],
    "breathe": [{"f0": 0, "f1": 0.5, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": -3, "zoom": 1.06}, "ease": "inout"},
                {"f0": 0.5, "f1": 1, "to": {"x": 0, "y": 0, "zoom": 1.03}, "ease": "inout"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -6, "y": 0, "zoom": 1.04}, "to": {"x": 6, "y": 0, "zoom": 1.04}, "ease": "linear"}],
    "tip_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"anchor": "tip1", "zoom": 1.5}, "ease": "inout"}],
    "pull_back": [{"f0": 0, "f1": 0.8, "from": {"anchor": "center", "zoom": 1.4}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "inout"}],
}
ANCHORS = ["subject", "center", "hexagon", "tip0", "tip1", "tip2", "tip3", "tip4", "tip5", "top_face", "side_face",
           "strip", "cursor", "flake_a", "flake_b", "cell_a", "cell_b", "focus"]
VALUES = ["temp_c", "size_mm", "m_per_px", "spacing_nm", "arms", "steps"]

CY = 290                                   # flake centre row
PAIR_X = (68, 202)
SQ3 = math.sqrt(3.0)
STRIP_Y = 404
SLOTS = ((-2.0, 52), (-5.0, 135), (-15.0, 218))
ZOOM_C = (135, 290)
SHEEN_SPEED, SHEEN_PERIOD, SHEEN_W = 90.0, 260.0, 36.0     # zoom hold: light band px/s, repeat px, width px
LATTICE_PX = 40.0                          # spacing a on screen at zoom_log 1
_SIM = {}


# ------------------------------------------------------------------ the growth model
def _interp(T, xs, ys):
    return float(np.interp(T, xs, ys))


def habit(T, rh):
    """(beta, gamma, rate) of the simplified model for a temperature and humidity. rate is the in-plane growth speed
    (fast near -2 and -15 C, slow in the column band near -5 C, where real crystals grow along their axis); low beta
    means sharper tips and more branching, which rises with humidity and peaks near -15 C."""
    Ts = [-30, -20, -15, -10, -7, -5, -2, 0]
    rate = _interp(T, Ts, [0.15, 0.6, 1.0, 0.5, 0.15, 0.08, 0.6, 0.4])
    dend = _interp(T, Ts, [0.2, 0.6, 1.0, 0.6, 0.3, 0.3, 0.5, 0.4])
    rh = min(1.0, max(0.0, float(rh)))
    return 0.97 - 0.6 * rh * dend, 0.0001 + 0.006 * (1 - rh) ** 2, rate


def _cube_round(qf, rf):
    xf, zf = qf, rf
    yf = -xf - zf
    rx, ry, rz = np.round(xf), np.round(yf), np.round(zf)
    dx, dy, dz = np.abs(rx - xf), np.abs(ry - yf), np.abs(rz - zf)
    fx = (dx > dy) & (dx > dz)
    fz = ~fx & (dz >= dy)
    rx = np.where(fx, -ry - rz, rx)
    rz = np.where(fz, -rx - ry, rz)
    return rx.astype(np.int64), rz.astype(np.int64)


def hex_of(xc, yc):
    """Nearest hex cell (q, r) of points in cell units. Arms point up: lattice direction (1, 0) is screen up."""
    # rotate so lattice x runs up the screen: lattice (u, v) = (-yc, xc)
    u, v = -yc, xc
    rf = v / (SQ3 / 2)
    qf = u - rf / 2
    return _cube_round(qf, rf)


def cell_xy(q, r):
    """Centre of cell (q, r) in screen-oriented cell units (x right, y down)."""
    u, v = q + r / 2.0, r * SQ3 / 2
    return v, -u


def _canon(N):
    c = N // 2
    q, r = np.meshgrid(np.arange(N) - c, np.arange(N) - c, indexing="ij")
    X, Y, Z = q, -q - r, r
    keys = []
    for _ in range(6):
        for a, b in ((X, Z), (X, Y)):
            ok = (np.abs(a) <= c) & (np.abs(b) <= c)
            keys.append(np.where(ok, (a + c) * N + (b + c), N * N * 4))
        X, Y, Z = -Z, -X, -Y
    k = np.min(np.stack(keys), 0)
    dist = np.maximum(np.maximum(np.abs(X), np.abs(Y)), np.abs(Z))
    return k.ravel(), dist


def _nb(a):
    return (np.roll(a, 1, 0) + np.roll(a, -1, 0) + np.roll(a, 1, 1) + np.roll(a, -1, 1)
            + np.roll(np.roll(a, 1, 0), -1, 1) + np.roll(np.roll(a, -1, 0), 1, 1))


def grow_crystal(path, R=56, seed_r=3, jitter=0.25, seed=11):
    """Run the model along a path. -> dict: birth (N, N) step each cell froze (huge if never), seg_of_step, step_t (path
    time of each step, 0..1), N. Six-fold symmetry is exact inside the core: after each step every core cell takes the
    value of its symmetry representative. Outside the core a fixed seeded noise field perturbs the vapour supply."""
    key = (json.dumps(path, sort_keys=True), int(R), int(seed_r), round(float(jitter), 4), int(seed))
    if key in _SIM:
        return _SIM[key]
    N = 2 * int(R) + 14
    c = N // 2
    canon, dist = _canon(N)
    core = (dist <= 0.42 * R).ravel()
    idx = np.arange(N * N)
    rep = np.where(core, canon, idx)
    noise = np.random.default_rng(seed).standard_normal((N, N)) * float(jitter)
    noise[dist <= 0.42 * R] = 0.0
    segs = [dict(s) for s in path]
    tot = sum(float(s["dt"]) for s in segs)
    w = [float(s["dt"]) * habit(s["T"], s["rh"])[2] for s in segs]
    targets = np.cumsum(w) / sum(w) * (R - seed_r) + seed_r
    b0 = habit(segs[0]["T"], segs[0]["rh"])[0]
    s = np.full((N, N), b0)
    seedm = dist <= seed_r
    s[seedm] = 1.0
    birth = np.full((N, N), 1 << 30, np.int64)
    birth[seedm] = 0
    edge = dist >= c - 1
    seg_of_step, step_t = [0], [0.0]
    n, t_acc = 0, 0.0
    tip = float(seed_r)
    for i, sg in enumerate(segs):
        beta, gamma, _ = habit(sg["T"], sg["rh"])
        gam = gamma * (1.0 + noise)
        fr = s >= 1.0
        rec = fr | (_nb(fr.astype(np.int8)) > 0)
        s = np.where(rec, s, beta)                      # new air: the vapour field around the crystal takes the new level
        first = n
        cap = 9000
        while tip < targets[i] - 1e-6 and n - first < cap:
            fr = s >= 1.0
            rec = fr | (_nb(fr.astype(np.int8)) > 0)
            u = np.where(rec, 0.0, s)
            v = np.where(rec, s + gam, 0.0)
            u = u + 0.5 * (_nb(u) / 6.0 - u)
            s = (u + v).ravel()[rep].reshape(N, N)
            s[edge] = beta
            n += 1
            newf = (s >= 1.0) & (birth > n)
            if newf.any():
                birth[newf] = n
                tip = max(tip, float(dist[newf].max()))
            seg_of_step.append(i)
        cnt = n - first
        for k in range(cnt):                        # the segment's steps spread evenly over its share of path time
            step_t.append((t_acc + float(sg["dt"]) * (k + 1) / cnt) / tot)
        if cnt == 0:
            pass
        t_acc += float(sg["dt"])
    out = {"birth": birth, "seg_of_step": np.array(seg_of_step), "step_t": np.array(step_t), "N": N, "steps": n,
           "dist": dist, "path": segs}
    _SIM[key] = out
    return out


def step_at(sim, g, ticks):
    """Sim step shown at grow share g, quantized to `ticks` steps of path time (stepped growth)."""
    g = min(1.0, max(0.0, float(g)))
    gq = math.floor(g * ticks + 1e-9) / ticks
    if gq >= 1.0:
        return sim["steps"]
    return int(np.searchsorted(sim["step_t"], gq, side="right")) - 1


def temp_at(path, g):
    tot = sum(float(s["dt"]) for s in path)
    acc = 0.0
    for s in path:
        acc += float(s["dt"])
        if g * tot <= acc + 1e-9:
            return float(s["T"]), float(s["rh"])
    return float(path[-1]["T"]), float(path[-1]["rh"])


def tip_radius(sim, n):
    """Arm tip radius (cells) of the crystal at step n."""
    m = sim["birth"] <= n
    return float(sim["dist"][m].max()) if m.any() else 0.0


# ------------------------------------------------------------------ drawing
def _pal(sc, *names):
    return [np.array(sc.pal.c(n)[:3], np.uint8) for n in names]


BAND_COLS = ("blue1", "grey4", "cream0", "blue1", "cream1", "grey4", "blue1", "cream0")


def _flake_rgba(sc, sim, n, cx, cy, h, squash=1.0, shape=None):
    """RGBA array (canvas size) of the crystal at step n, centre (cx, cy) home px, h px per cell. Each pixel takes the
    nearest hex cell (rasterized lattice, no copied sprite)."""
    H, W = shape or (sc.H + 2 * sc.M, sc.W + 2 * sc.M)
    N, c = sim["N"], sim["N"] // 2
    ys, xs = np.mgrid[0:H, 0:W]
    xc = (xs - sc.M - cx) / h
    yc = (ys - sc.M - cy) / (h * squash)
    q, r = hex_of(xc, yc)
    ok = (np.abs(q) < c) & (np.abs(r) < c)
    qi, ri = np.clip(q + c, 0, N - 1), np.clip(r + c, 0, N - 1)
    b = sim["birth"][qi, ri]
    on = ok & (b <= n)
    seg = sim["seg_of_step"][np.clip(b, 0, sim["steps"])]
    out = np.zeros((H, W, 4), np.uint8)
    cols = np.stack(_pal(sc, *BAND_COLS))
    out[..., :3] = cols[seg % len(BAND_COLS)]
    fresh = on & (b > 0) & (b > n - max(2, sim["steps"] // 30))
    spine = on & ((q == 0) | (r == 0) | (q + r == 0)) & (np.maximum(np.abs(q), np.abs(r)) > 0)
    out[spine, :3] = _pal(sc, "sky")[0]
    out[fresh, :3] = _pal(sc, "white")[0]
    out[..., 3] = np.where(on, 255, 0)
    return out, on


def _blit_rgba(cv, a):
    base = cv.get()
    m = a[..., 3] > 0
    base[m] = a[m]
    cv.set(base)


def _edges(cv):
    """Rim edge style: no black outline, the edge facing the key light (upper left) lit white, the far edge shaded."""
    refkit.rim_edge(cv, light=(-1, -1), rim="white")
    cv.shade("blue0", 1, 1)


def _hexagon(cv, x, y, r, fill, outline=None):
    pts = [(x + r * math.sin(math.radians(60 * k)), y - r * math.cos(math.radians(60 * k))) for k in range(6)]
    cv.poly(pts, fill, outline=outline)


def _icon(cv, kind, x, y, big=True):
    s = 1 if big else 0.6
    if kind == "plate":
        _hexagon(cv, x, y, 8 * s, "cream1", outline="white")
    elif kind == "needle":
        w, hh = max(2, int(4 * s)), int(18 * s)
        cv.rect(x - w // 2, y - hh // 2, w, hh, "cream1")
        cv.rect(x - w // 2, y - hh // 2, 1, hh, "white")
    else:                                               # thin plate grown into a star
        for k in range(3):
            a = math.radians(60 * k)
            dx, dy = 10 * s * math.sin(a), 10 * s * math.cos(a)
            cv.line([(x - dx, y - dy), (x + dx, y + dy)], "cream1", width=2 if big else 1)
        _hexagon(cv, x, y, 4 * s, "white")


def _slot_x(T, slots=SLOTS, x0=0.0, scale=1.0):
    Ts = [s[0] for s in slots][::-1]
    Xs = [x0 + (s[1] - 135) * scale + 135 for s in slots][::-1]
    return float(np.interp(T, Ts, Xs))


def _strip(cv, sc, path, g, k):
    """Morphology strip: three habits at their sourced temperatures, a cursor at the path's temperature, a humidity bar."""
    if k <= 0:
        return
    dy = int(round((1 - min(1.0, k)) * 90))
    y = STRIP_Y + dy
    cv.rect(10, y - 24, 250, 72, "navy")
    cv.rect(10, y - 24, 250, 1, "blue0")
    for tx in range(16, 256, 6):                         # temperature axis ticks along the top edge
        cv.rect(tx, y - 22, 1, 3 if (tx - 16) % 30 else 5, "grey0")
    for (T, x), kind in zip(SLOTS, ("plate", "needle", "star")):
        _icon(cv, kind, x, y - 6)
        if k >= 1:                                       # labels appear once the strip has landed (never cut by the frame)
            cv.text(f"{int(T)} C", x, y + 10, color="cream1", outline="navy", align="center", scale=2)
    T, rh = temp_at(path, g)
    x = _slot_x(T)
    cv.poly([(x - 5, y - 23), (x + 5, y - 23), (x, y - 17)], "amber")
    cv.rect(int(x) - 1, y - 17, 2, 22, "amber")
    # humidity: a drop and a stepped bar, no digits
    bx, by = 34, y + 36
    cv.ellipse(22, by + 1, 3, 3, "sky")
    cv.poly([(19, by), (25, by), (22, by - 6)], "sky")
    cv.rect(bx, by - 2, 214, 5, "indigo")
    cv.rect(bx, by - 2, int(round(214 * round(rh * 10) / 10)), 5, "sky")


def _mini_strip(cv, path, g, cx, y):
    cv.rect(cx - 50, y - 14, 100, 28, "navy")
    for (T, x), kind in zip(SLOTS, ("plate", "needle", "star")):
        _icon(cv, kind, cx + (x - 135) * 0.42, y, big=False)
    T, _ = temp_at(path, g)
    x = _slot_x(T, x0=cx - 135, scale=0.42)
    cv.poly([(x - 4, y - 14), (x + 4, y - 14), (x, y - 9)], "amber")


def _fmt_bar(m):
    """Scale-bar label in MM or NM (the caps pixel font has no micro sign; 'UM' reads as a word)."""
    if m >= 1e-3 * 0.999:
        v = m / 1e-3
        return (f"{v:,.0f}" if v >= 1 else f"{v:g}") + " MM"
    if m >= 1e-6 * 0.999:
        return f"{m / 1e-3:.6f}".rstrip("0").rstrip(".") + " MM"
    v = m / 1e-9
    return (f"{v:,.0f}" if v >= 1 else f"{v:g}") + " NM"


def _screen_bar(sc, mpp):
    """Screen-fixed scale bar stepping through 1, 2, 5 x 10^k as the drawn scale changes (camera zoom included)."""
    fnt = font("label8")
    ink = np.array(sc.pal.c("cream1")[:3], dtype=np.float32)
    dark = np.array(sc.pal.c("navy")[:3], dtype=np.float32)
    cache = {}
    bx, by = 16, sc.H - 28

    def mask(s):
        if s not in cache:
            m = fnt.mask(s, 0)[:fnt.cap_height]
            cache[s] = np.repeat(np.repeat(m, 2, 0), 2, 1)
        return cache[s]

    def fn(frame, t, s):
        bar = refkit.nice_bar(mpp(t) / s.cam[2])
        if bar is None:
            return
        m, px = bar
        w = int(round(px))
        lab = _fmt_bar(m)
        tm = mask(lab)
        h, ww = tm.shape
        ty = by - 4 - h
        frame[ty - 5:ty + h + 2, max(0, bx - 5):bx + ww + 5] = dark
        frame[by - 2:by + 4, bx - 2:bx + w + 2] = dark
        frame[by:by + 2, bx:bx + w] = ink
        frame[by - 2:by + 4, bx:bx + 1] = ink
        frame[by - 2:by + 4, bx + w - 1:bx + w] = ink
        s.log_bar(m)
        frame[ty:ty + h, bx:bx + ww][tm] = ink
        s.log_text("fx:scale_bar", (bx, ty, bx + ww, ty + h), lab)
    sc.fx("scale_bar", fn)
    sc.info["scale_bar"] = True
    sc.kind("scale bar")


# ------------------------------------------------------------------ world
def _sky(sc):
    def sky(cv, t):
        # flat bands with short dithered steps between them (each band colour stays one palette colour under the
        # dark-key grade: blue0 grades to a slate3/blue0 checker, grey1 to flat blue0); a long two-colour ramp leaves wide checker fields with
        # no flat colour within reach (dither_placement counts them as orphan dither)
        cv.vgrad(-sc.M, -sc.M, cv.w, cv.h, [(0.0, "indigo"), (0.1, "indigo"), (0.13, "violet0"), (0.3, "violet0"),
                                            (0.33, "violet1"), (0.5, "violet1"), (0.53, "mauve"), (0.7, "mauve"),
                                            (0.73, "grey1"), (0.9, "grey1"), (0.93, "violet1"), (1.0, "violet1")])
        r = sc.rng("cloudlight")
        for _ in range(26):                              # thin lit cloud layers, flat like stratus
            x, y, w = int(r.integers(-60, 300)), int(r.integers(380, 520)), int(r.integers(50, 140))
            cv.rect(x, y, w, int(r.integers(2, 5)), ("slate3", "blue0", "mauve")[int(r.integers(0, 3))])
        r2 = sc.rng("stratus")
        for _ in range(150):                             # upper cloud decks below the caption rows: structure in every band
            x, y, w = int(r2.integers(-60, 300)), int(r2.integers(118, 470)), int(r2.integers(20, 90))
            h = int(r2.integers(1, 3))
            col = ("grey0", "slate2", "grey1", "grey0")[int(r2.integers(0, 4))]   # each stays one colour under dark-key
            cv.rect(x, y, w, h, col)
            cv.rect(x + 4, y - 1, max(1, w - 8), 1, col)      # tapered crest
    sc.layer("sky", sky, depth=0.0)
    haze_k = float(sc.P("haze"))

    def haze(cv, t):
        r = sc.rng("haze")
        for _ in range(int(40 * haze_k)):
            x, y, w = int(r.integers(-60, 330)), int(r.integers(130, 470)), int(r.integers(30, 90))
            cv.rect(x, y, w, int(r.integers(1, 3)), ("blue0", "mauve", "slate3")[int(r.integers(0, 3))])
    sc.layer("haze", haze, depth=0.3, drift=(2.5, 0.0))
    sc.particles("snow_far", (-20, 104, 290, 480), 70, vel=(1.0, 9.0), life=6, colors=("grey3", "blue1"), sway=(1.5, 0.6),
                 depth=0.5, twinkle=0.2)
    sc.kind("sky gradient", "lit cloud bank", "haze streak", "far snow", "foreground snowflake", "foreground rime bank")
    sc.secondary("falling snow", "haze drift")


def _foreground(sc):
    """Near snow and the rime bank. Added after the mode's layers: layers draw in the order they are made, and the
    zoom's opaque world layer hid a foreground made before it (depth_planes still counted it)."""
    def bokeh(cv, t):
        """Near flakes out of focus: soft discs a few px wide falling fast enough to read as coherent motion
        (G38, G43, G44 count regions of 2x2 cells that keep changing; 1 px steps did not register)."""
        tt = math.floor(t * 12) / 12
        r = sc.rng("bokeh")
        mode = sc.P("mode")
        if mode == "zoom" and float(sc.P("zoom_log", t)) > 0.02:
            return                                      # snow at the scale of the lattice would lie about size
        keep_out = []                                   # strip boxes: near snow never covers a strip or its labels
        if mode == "pair":
            keep_out = [(x - 52, 356, x + 52, 388) for x in PAIR_X]
        elif mode == "flake" and float(sc.P("strip", t)) > 0:
            sy = STRIP_Y + int(round((1 - min(1.0, float(sc.P("strip", t)))) * 90))
            keep_out = [(8, sy - 26, 262, sy + 50)]
        for k in range(16):
            x0, y0 = int(r.integers(-20, 290)), int(r.integers(0, 370))
            sp = 34 + 9 * (k % 4)
            y = 106 + (y0 + tt * sp) % 380
            x = x0 + 5 * math.sin(tt * 0.9 + k)
            rr = 3 + k % 3
            if any(x + rr + 1 >= a and x - rr - 1 <= c and y + rr + 1 >= b and y - rr - 1 <= d for a, b, c, d in keep_out):
                continue
            cv.ellipse(x, y, rr + 1, rr + 1, "blue1")
            cv.ellipse(x, y, rr, rr, "grey4")
            cv.ellipse(x - 1, y - 1, max(1, rr - 2), max(1, rr - 2), "white")
    sc.layer("fore_snow", bokeh, depth=1.3, static=False, twos=True)

    def rime(cv, t):
        """Foreground silhouette: a rime bank along the bottom edge, close to the lens, with a lit crest
        (depth_planes wants a framing foreground; it sits below the morphology strip)."""
        r = sc.rng("rime")
        ph = float(r.uniform(0, 6.28))
        bot = cv.h - sc.M + 40
        for x in range(-sc.M, cv.w):
            top = int(round(461 - 4 * abs(math.sin(x * 0.055 + ph)) - 3 * abs(math.sin(x * 0.17 + 2 * ph))))
            cv.rect(x, top, 1, bot - top, "slate1")
            cv.rect(x, top, 1, 1, "blue1")
            cv.rect(x, top + 1, 1, 1, "slate3")
    sc.layer("fore_rime", rime, depth=1.3)


def _events(sc, fn, gap=0.35, label="growth step"):
    last, prev = -9.0, None
    for f in range(sc.frames + 1):
        t = f / sc.fps
        v = fn(t)
        if prev is not None and v != prev and t - last >= gap:
            sc.event(t, label)
            last = t
        prev = v


def _flake_mode(sc):
    P = sc.P
    path = list(P("path"))
    R, h = int(P("radius_cells")), float(P("cell_px"))
    sim = grow_crystal(path, R, int(P("seed_r")), float(P("jitter")), int(P("noise_seed")))
    ticks = int(P("ticks"))
    cx = 135

    def n_at(t):
        return step_at(sim, float(P("grow", t)), ticks)

    def draw(cv, t):
        n = n_at(t)
        tilt = min(1.0, max(0.0, float(P("tilt", t))))
        sq = 1.0 - 0.45 * tilt
        a, on = _flake_rgba(sc, sim, n, cx, CY, h, sq)
        depth = int(round(tilt * max(3.0, 2.2 * h)))
        if depth > 0:                                    # prism side facets: the crystal's mask pushed down, darker
            side = np.zeros_like(a)
            for d in range(1, depth + 1):
                sh = np.roll(on, d, 0)
                side[sh, :3] = sc.pal.c("blue0")[:3] if d < depth else sc.pal.c("slate3")[:3]
                side[sh, 3] = 255
            fk = float(P("facets", t))
            if fk > 0 and (math.floor(t * 4) % 2 == 0 or fk >= 1):
                band = (side[..., 3] > 0) & ~on
                side[band, :3] = sc.pal.c("sky")[:3]
            _blit_rgba(cv, side)
        _blit_rgba(cv, a)
        rr = (int(P("seed_r")) + 0.5) * h
        top = [(cx + rr * math.cos(math.radians(90 + 60 * k)), CY - rr * math.sin(math.radians(90 + 60 * k)) * sq) for k in range(6)]
        if rr >= 8:                                      # a seed big enough to read is drawn as a crisp hexagonal prism
            if depth > 0:
                low = [(x, y + depth) for x, y in top]
                fk = float(P("facets", t))
                lit = fk > 0 and (math.floor(t * 4) % 2 == 0 or fk >= 1)
                for k in range(6):                       # the side facets that face the viewer (lower half)
                    p0, p1 = top[k], top[(k + 1) % 6]
                    if (p0[1] + p1[1]) / 2 >= CY - 1:
                        cv.poly([p0, p1, low[(k + 1) % 6], low[k]], "sky" if lit else ("blue0" if k % 2 else "slate3"),
                                outline="blue1")
            cv.poly(top, "cream1", outline="white")
            cv.poly([(cx + (x - cx) * 0.55, CY + (y - CY) * 0.55) for x, y in top], "grey4")
        _edges(cv)
        fk = float(P("facets", t))
        if fk > 0 and n <= 2:                            # outline the top (basal) facet of the seed
            cv.line(top + [top[0]], "amber", width=1)
        pk = float(P("pulse", t))
        if 0 < pk < 1.05:
            rt = tip_radius(sim, n) * h
            for k in range(6):
                ang = math.radians(90 + 60 * k)
                d = min(1.0, pk) * rt
                x, y = cx + d * math.cos(ang), CY - d * math.sin(ang) * sq
                cv.rect(x - 2, y - 2, 5, 5, "amber")
                cv.rect(x - 1, y - 1, 3, 3, "white")
                if pk >= 0.98:
                    cv.ellipse(x, y, 5, 5, None, outline="amber")
    sc.layer("crystal", draw, depth=1.0, static=False, twos=True)
    sc.layer("strip", lambda cv, t: _strip(cv, sc, path, float(P("grow", t)), float(P("strip", t))), depth=1.0, static=False)
    sc.kind("ice cell", "growth band", "arm spine", "fresh tip", "prism side facet", "strip icon", "temperature cursor",
            "humidity bar")
    sc.secondary("tip growth")
    _anchors_flake(sc, sim, n_at, cx, h)
    _events(sc, n_at)
    _events(sc, lambda t: round(float(P("pulse", t)), 1) if float(P("pulse", t)) > 0 else 0, gap=0.5, label="pulse")
    sc.value("temp_c", lambda t: temp_at(path, float(P("grow", t)))[0])
    _declare(sc, sim, h, "snow crystal tip to tip")
    return sim


def _declare(sc, sim, h, name, plane="main", ppm=None):
    R = tip_radius(sim, sim["steps"])
    px = 2 * R * h
    m = float(sc.P("size_mm")) / 1000 if ppm is None else px / ppm
    sc.size(name, m, px, plane, drawn=px)
    return px / m


def _anchors_flake(sc, sim, n_at, cx, h):
    P = sc.P

    def sq(t):
        return 1.0 - 0.45 * min(1.0, max(0.0, float(P("tilt", t))))

    def tip(k):
        def fn(t):
            rt = max(2.0, tip_radius(sim, n_at(t))) * h
            ang = math.radians(90 + 60 * k)
            return cx + rt * math.cos(ang), CY - rt * math.sin(ang) * sq(t)
        return fn
    for k in range(6):
        sc.anchor(f"tip{k}", tip(k))
    sc.anchor("center", (cx, CY))
    sc.anchor("hexagon", (cx, CY))
    sc.anchor("flake_a", (cx, CY))
    sc.anchor("top_face", (cx, CY))
    sc.anchor("side_face", lambda t: (cx, CY + (int(P("seed_r")) * h) * sq(t) + max(3.0, 2.2 * h) * float(P("tilt", t)) / 2))
    sc.anchor("strip", (135, STRIP_Y))
    sc.anchor("cursor", lambda t: (_slot_x(temp_at(list(P("path")), float(P("grow", t)))[0]), STRIP_Y - 20))

    def box(t):
        rt = max(int(P("seed_r")) + 1, tip_radius(sim, n_at(t))) * h
        return (cx - rt, CY - rt * sq(t), cx + rt, CY + rt * sq(t) + max(3.0, 2.2 * h) * float(P("tilt", t)))
    sc.subject(box)
    sc.anchor("subject", (cx, CY))
    sc.inside("crystal in frame", lambda t: box(t), (0, 98, 270, 480))
    sc.value("size_mm", lambda t: float(P("size_mm")) * tip_radius(sim, n_at(t)) / max(1.0, tip_radius(sim, sim["steps"])))
    sc.value("arms", lambda t: 6)
    sc.value("steps", lambda t: n_at(t))


def _pair_mode(sc):
    P = sc.P
    R = int(P("radius_cells"))
    pa, pb = list(P("path")), list(P("path_b"))
    sa = grow_crystal(pa, R, int(P("seed_r")), float(P("jitter")), int(P("noise_seed")))
    sb = grow_crystal(pb, R, int(P("seed_r")), float(P("jitter")), int(P("noise_seed")) + 12)
    ticks = int(P("ticks"))
    h = 1.0

    def n_of(sim):
        return lambda t: step_at(sim, float(P("grow", t)), ticks)
    na, nb = n_of(sa), n_of(sb)

    def draw(cv, t):
        for sim, nn, x in ((sa, na, PAIR_X[0]), (sb, nb, PAIR_X[1])):
            a, _ = _flake_rgba(sc, sim, nn(t), x, CY, h)
            _blit_rgba(cv, a)
        _edges(cv)
    sc.layer("crystals", draw, depth=1.0, static=False, twos=True)

    def strips(cv, t):
        g = float(P("grow", t))
        _mini_strip(cv, pa, g, PAIR_X[0], 372)
        _mini_strip(cv, pb, g, PAIR_X[1], 372)
    sc.layer("strips", strips, depth=1.0, static=False)
    sc.kind("ice cell", "growth band", "arm spine", "fresh tip", "strip icon", "temperature cursor", "mini strip plate")
    sc.secondary("tip growth")
    sc.anchor("flake_a", (PAIR_X[0], CY))
    sc.anchor("flake_b", (PAIR_X[1], CY))
    sc.anchor("center", (135, CY))
    sc.anchor("hexagon", (PAIR_X[0], CY))
    for k in range(6):
        sc.anchor(f"tip{k}", (PAIR_X[0] + R * math.cos(math.radians(90 + 60 * k)), CY - R * math.sin(math.radians(90 + 60 * k))))
    sc.anchor("strip", (135, 372))

    def box(t):
        ra = max(4.0, tip_radius(sa, na(t)))
        rb = max(4.0, tip_radius(sb, nb(t)))
        r = max(ra, rb)
        return (PAIR_X[0] - ra, CY - r, PAIR_X[1] + rb, CY + r)
    sc.subject(box, parts=lambda t: [(PAIR_X[0] - max(4.0, tip_radius(sa, na(t))), CY - max(4.0, tip_radius(sa, na(t))),
                                      PAIR_X[0] + max(4.0, tip_radius(sa, na(t))), CY + max(4.0, tip_radius(sa, na(t)))),
                                     (PAIR_X[1] - max(4.0, tip_radius(sb, nb(t))), CY - max(4.0, tip_radius(sb, nb(t))),
                                      PAIR_X[1] + max(4.0, tip_radius(sb, nb(t))), CY + max(4.0, tip_radius(sb, nb(t))))])
    sc.anchor("subject", (135, CY))
    sc.inside("crystals in frame", box, (0, 98, 270, 480))
    _events(sc, na)
    ppm = _declare(sc, sa, h, "snow crystal A tip to tip")
    _declare(sc, sb, h, "snow crystal B tip to tip", ppm=ppm)
    sc.value("temp_c", lambda t: temp_at(pa, float(P("grow", t)))[0])
    sc.value("arms", lambda t: 6)
    sc.value("steps", lambda t: na(t))
    return sa


def _vnoise(x, y, seed):
    xi, yi = np.floor(x), np.floor(y)
    fx, fy = x - xi, y - yi

    def hsh(a, b):
        v = np.sin(a * 127.1 + b * 311.7 + seed * 74.7) * 43758.5453
        return v - np.floor(v)
    sx, sy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    return (hsh(xi, yi) * (1 - sx) + hsh(xi + 1, yi) * sx) * (1 - sy) + (hsh(xi, yi + 1) * (1 - sx) + hsh(xi + 1, yi + 1) * sx) * sy


def _zoom_scale(P, sim):
    """(k0, k1) px per metre at zoom_log 0 and 1."""
    h = float(P("cell_px"))
    D = 2 * tip_radius(sim, sim["steps"]) * h
    k0 = D / (float(P("size_mm")) / 1000)
    k1 = LATTICE_PX / (float(P("lattice_nm")) * 1e-9)
    return k0, k1


def _zoom_mode(sc):
    P = sc.P
    path = list(P("path"))
    R, h = int(P("radius_cells")), float(P("cell_px"))
    sim = grow_crystal(path, R, int(P("seed_r")), float(P("jitter")), int(P("noise_seed")))
    k0, k1 = _zoom_scale(P, sim)
    a_m = float(P("lattice_nm")) * 1e-9
    cell_m = 1.0 / k0 * h                               # metres per lattice cell of the model
    focus_cells = (0.0, -0.5 * R)                       # half way up the top arm, on its spine (ice)
    c0 = (float(P("start_x")), CY)

    def zl(t):
        return min(1.0, max(0.0, float(P("zoom_log", t))))

    def kz(t):
        return k0 * (k1 / k0) ** zl(t)

    def fs(t):                                          # screen position of the focus point
        start = (c0[0] + focus_cells[0] * h, c0[1] + focus_cells[1] * h)
        u = min(1.0, zl(t) / 0.3)
        u = u * u * (3 - 2 * u)
        return start[0] + (ZOOM_C[0] - start[0]) * u, start[1] + (ZOOM_C[1] - start[1]) * u
    W2, H2 = sc.W + 2 * sc.M, sc.H + 2 * sc.M
    ys, xs = np.mgrid[0:H2, 0:W2].astype(np.float64)
    ice = np.stack(_pal(sc, "grey0", "grey1", "grey2"))     # flat under the dark-key grade (blue0, grey3 and a shaded blue1 land on checkers); dark enough that the near snow reads over it (G44)

    def draw(cv, t):
        k = kz(t)
        fx, fy = fs(t)
        wx = (xs - sc.M - fx) / k                       # metres from the focus
        wy = (ys - sc.M - fy) / k
        cpx = cell_m * k                                # px per model cell now
        out = np.zeros((H2, W2, 4), np.uint8)
        if cpx < 400:
            hh = cpx
            xc = wx / cell_m + focus_cells[0]
            yc = wy / cell_m + focus_cells[1]
            q, r = hex_of(xc, yc)
            N, c = sim["N"], sim["N"] // 2
            ok = (np.abs(q) < c) & (np.abs(r) < c)
            b = sim["birth"][np.clip(q + c, 0, N - 1), np.clip(r + c, 0, N - 1)]
            on = ok & (b <= sim["steps"])
            seg = sim["seg_of_step"][np.clip(b, 0, sim["steps"])]
            cols = np.stack(_pal(sc, *BAND_COLS))
            out[..., :3] = cols[seg % len(BAND_COLS)]
            spine = on & ((q == 0) | (r == 0) | (q + r == 0))
            out[spine, :3] = _pal(sc, "sky")[0]
            out[..., 3] = np.where(on, 255, 0)
            fade = min(1.0, max(0.0, (math.log10(max(hh, 1e-9)) - math.log10(5)) / 0.7))
        else:
            fade = 1.0
        if fade > 0:                                    # inside the ice: one texture octave per decade of size
            tex = np.zeros_like(wx)
            wsum = 1e-6
            for e in range(-10, -2):
                L = 10.0 ** e * k
                wgt = max(0.0, 1 - abs(math.log10(max(L, 1e-12)) - math.log10(30)) / 0.8)
                if wgt > 0:
                    tex += wgt * _vnoise(wx / 10.0 ** e, wy / 10.0 ** e, e + 30)
                    wsum += wgt
            tex = tex / wsum
            lv = np.clip((tex * 3).astype(int), 0, 2)
            body = ice[lv]
            if zl(t) >= 0.98:                           # once the lattice holds: a band of light sweeps through the ice, so
                pos = (xs + 0.5 * ys - SHEEN_SPEED * t) % SHEEN_PERIOD   # the hold keeps coherent motion (G44) with nothing
                body = np.where((pos < SHEEN_W)[..., None], ice[2], body)  # sized moving (near snow there lied about size)
            m = out[..., 3] > 0
            body_a = np.where(m[..., None], out[..., :3], body) if fade < 1 else body
            # block dissolve: 3 px blocks switch to the ice in Bayer order as fade rises (a 1 px checker here covered the
            # whole frame with orphan dither for the length of the fade)
            bay = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]])
            sel = (bay[(ys // 3).astype(int) % 4, (xs // 3).astype(int) % 4] < fade * 16) if fade < 1 else np.ones_like(m)
            out[..., :3] = np.where(sel[..., None], body, body_a)
            out[..., 3] = np.where(sel | m, 255, 0)
        cv.set(out)
        ak = a_m * k                                     # lattice spacing on screen
        lk = min(1.0, max(0.0, (ak - 5) / 10))
        if lk > 0:
            _lattice(cv, sc, t, fx, fy, ak, lk, zl(t))
    sc.layer("zoom_world", draw, depth=1.0, static=False, twos=True)
    sc.kind("ice cell", "growth band", "arm spine", "ice texture", "oxygen atom", "hydrogen bond", "lattice ring",
            "highlight ring")
    sc.secondary("molecule vibration")
    _screen_bar(sc, lambda t: 1.0 / kz(t))
    sc.size("snow crystal tip to tip", float(P("size_mm")) / 1000, 2 * tip_radius(sim, sim["steps"]) * h, "main",
            drawn=2 * tip_radius(sim, sim["steps"]) * h)
    sc.size("ice lattice spacing a", a_m, LATTICE_PX, "zoom_end", drawn=LATTICE_PX)
    sc.anchor("focus", fs)
    sc.anchor("center", lambda t: (fs(t)[0] - focus_cells[0] * h * kz(t) / k0, fs(t)[1] - focus_cells[1] * h * kz(t) / k0))
    sc.anchor("flake_a", lambda t: (fs(t)[0] - focus_cells[0] * h * kz(t) / k0, fs(t)[1] - focus_cells[1] * h * kz(t) / k0))
    sc.anchor("hexagon", fs)

    # two neighbouring ring centres of the lattice (same vectors as _lattice), two rows below the outlined ring, so a
    # dimension between them measures a and its text stays clear of the subject ring
    def cell(i, j):
        def fn(t):
            fx, fy = fs(t)
            ak = min(160.0, a_m * kz(t))
            return fx + j * ak * SQ3 / 2, fy - i * ak - j * ak / 2
        return fn
    sc.anchor("cell_a", cell(-2, 0))
    sc.anchor("cell_b", cell(-2, 1))

    def box(t):
        k = kz(t)
        r = min(80.0, R * cell_m * k)
        cx_, cy_ = fs(t)
        ak = a_m * k
        if ak >= 30:                                     # lattice stage: the outlined ring around the focus is the subject
            s = ak + 2
            return (cx_ - s, cy_ - s, cx_ + s, cy_ + s)
        return (max(0.0, cx_ - 70), max(110.0, cy_ - 70), min(270.0, cx_ + 70), min(470.0, cy_ + 70)) if r >= 80 else \
            (cx_ - r, cy_ - r, cx_ + r, cy_ + r)
    sc.subject(box)
    sc.anchor("subject", fs)
    sc.value("m_per_px", lambda t: 1.0 / kz(t))
    sc.value("spacing_nm", lambda t: float(P("lattice_nm")))
    sc.value("arms", lambda t: 6)
    sc.info["sim"] = "exponential scale: px per metre = k0 (k1/k0)^zoom_log, from the whole crystal to the lattice spacing a"
    _events(sc, lambda t: refkit.nice_bar(1.0 / kz(t))[0] if refkit.nice_bar(1.0 / kz(t)) else 0, gap=0.3, label="scale bar step")
    return sim


def _lattice(cv, sc, t, fx, fy, ak, lk, z):
    """Honeycomb of oxygen atoms seen down the six-fold axis: ring centres on a hexagonal lattice of spacing ak px,
    each atom 2 px of thermal jiggle on twos with its own phase. The ring around the focus is outlined near the end."""
    alpha = int(round(255 * lk))
    d = ak / SQ3                                         # ring circumradius = O-O projected distance
    rr = sc.rng("jiggle")
    span_i = int(min(40, 330 / ak + 3))
    tt = math.floor(t * 12)
    atoms = {}
    for i in range(-span_i, span_i + 1):
        for j in range(-span_i, span_i + 1):
            # lattice vectors: a up the screen and a at 60 degrees, like the crystal's arms
            cx = fx + j * ak * SQ3 / 2
            cy = fy - i * ak - j * ak / 2
            if not (-60 < cx < 330 and 40 < cy < 540):
                continue
            for m in range(6):
                ang = math.radians(60 * m)
                ax, ay = cx + d * math.cos(ang), cy + d * math.sin(ang)
                atoms[(round(ax * 4), round(ay * 4))] = (ax, ay)
    pts = list(atoms.values())
    for ax, ay in pts:                                   # bonds: each atom to its three neighbours at distance d
        for m in range(6):
            ang = math.radians(60 * m)
            bx, by = ax + d * math.cos(ang), ay + d * math.sin(ang)
            if (round(bx * 4), round(by * 4)) in atoms:
                cv.line([(ax, ay), (bx, by)], "cream0", width=1 if ak < 30 else 2, alpha=alpha)
    rad = max(1.0, min(4.0, ak / 10))
    for idx, (ax, ay) in enumerate(pts):
        ph = (hash((round(ax * 4), round(ay * 4))) & 7)
        jx = 2 * (((tt + ph) % 4 == 0) - ((tt + ph) % 4 == 2))      # 2 px: a 1 px step on an 8 px atom did not
        jy = 2 * (((tt + ph) % 4 == 1) - ((tt + ph) % 4 == 3))      # register as coherent motion (G44) in the hold
        cv.ellipse(ax + jx, ay + jy, rad, rad, "taupe" if idx % 5 else "tan", alpha=alpha)
        if rad >= 2:
            cv.px(ax + jx - 1, ay + jy - 1, "cream1", alpha=alpha)
    if z > 0.92:
        pts6 = [(fx + d * math.cos(math.radians(60 * m)), fy + d * math.sin(math.radians(60 * m))) for m in range(7)]
        cv.line(pts6, "amber", width=2)


def prerender_mpp(P):
    """Metres per home-view pixel over time from the spec alone: only the zoom mode draws a screen scale bar."""
    if P("mode") != "zoom":
        return None
    sim = grow_crystal(list(P("path")), int(P("radius_cells")), int(P("seed_r")), float(P("jitter")), int(P("noise_seed")))
    k0, k1 = _zoom_scale(P, sim)
    return lambda t: 1.0 / (k0 * (k1 / k0) ** min(1.0, max(0.0, float(P("zoom_log", t)))))


def build(sc):
    P = sc.P
    sc.calm_y = 100
    sc.lights(key="cool cloud light from upper left on the ice", rim="white rim on the lit edges of every arm",
              practicals=["glow behind the crystal", "lit cloud banks"])
    _sky(sc)
    mode = P("mode")
    refkit.stepped_glow(sc, (135, CY), 64, steps=3, color="blue1", strength=0.16)   # cold glow behind the crystal
    {"flake": _flake_mode, "pair": _pair_mode, "zoom": _zoom_mode}[mode](sc)
    _foreground(sc)
    for nm in ANCHORS:
        if nm not in sc.anchors:
            sc.anchor(nm, sc.anchors["subject"][0](0))
    if mode == "zoom":
        sc.fx("caption_calm", _calm)
    sc.vignette(0.12, "indigo")


def _calm(frame, t, s):
    """A calm strip under the caption rows in the zoom (screen space): each row flattens to one palette colour."""
    Y = 106
    top = frame[:Y].astype(np.float32)
    row = top.mean(axis=1)
    pad = np.concatenate([np.repeat(row[:1], 15, 0), row, np.repeat(row[-1:], 15, 0)])
    ker = np.ones(31, np.float32) / 31
    row = np.stack([np.convolve(pad[:, ch], ker, mode="valid") for ch in range(row.shape[1])], 1)
    P_ = s.pal.rgb.astype(np.float32)
    near = ((row[:, None, :3] - P_[None, :, :3]) ** 2).sum(-1).argmin(1)
    row = row.copy()
    row[:, :3] = P_[near, :3] * 0.55
    k = np.clip((np.arange(Y, dtype=np.float32) - (Y - 10)) / 10, 0, 1)[:, None, None] * 0.7
    frame[:Y] = np.clip(top * k + row[:, None, :] * (1 - k), 0, 255).astype(frame.dtype)
