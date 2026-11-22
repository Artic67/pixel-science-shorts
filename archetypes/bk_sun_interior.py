"""Sun interior: why sunlight's energy is old. Cutaway, scale-crossing zoom, random walk, race, range bar, Sun-Earth leg."""
import math

import numpy as np

from psl import refkit
from psl.font import font

NAME = "bk_sun_interior"
DOC = ("The Sun's interior in deep space. Mode cutaway: a glowing Sun with one quarter cut open (core, radiative and "
       "convection zones, boiling granules) and a magnifier callout on the core where new light zigzags (its own mm scale "
       "bar). Mode zoom: a scale-crossing zoom from the whole Sun down to one photon step (zoom_log, exponential scale) "
       "with a stepping scale bar. Mode walk: a big magnifier lens on the core: a seeded random walk of fixed step "
       "length through tiled plasma ions, a mini cutaway Sun shows the diffusion front. Mode race: split frame, a "
       "straight-line photon crossing one solar radius in real time beside the zigzag whose front has barely moved. "
       "Mode range: an honest range bar of diffusion-time estimates. Mode travel: Sun to Earth at true scale, a light "
       "front, Earth in a magnifier callout with its own scale bar. Photons, ions and the Earth disc are symbols drawn "
       "only inside callouts and split panels, each with its own scale bar.")
PARAMS = {
    "mode": ("cutaway", "cutaway, zoom, walk, race, range or travel"),
    "core": (0.8, "core brightness 0..1 (animatable)"),
    "rays": (0.0, "cutaway: light leaving the surface 0..1 (animatable)"),
    "walk_steps": (12.0, "zigzag steps drawn so far in the callout, lens or race magnifier (animatable)"),
    "step_px": (14, "drawn length of one step in the walk lens, px"),
    "call_step_px": (14, "cutaway: drawn length of one step in the core callout, px"),
    "hook": (0, "cutaway: 1 adds the opening beats: photon bursts from the core with trails (0.15, 1.35, 2.55 s) and a ring pulse (0.5, 1.7 s)"),
    "zoom_look": ("granule", "zoom: granule (amber granulation cells with dark lanes, film luma range) or p4 (the phase 4 plasma field)"),
    "step_cm": (0.09, "real mean step length, cm (Mitalas and Sills 1992: 0.090 cm)"),
    "sun_km": (695700.0, "solar radius, km (NASA NSSDC)"),
    "zoom_log": (0.0, "zoom: 0 the whole Sun .. 1 one step 60 px long; the scale is exponential in it (animatable)"),
    "years": (0.0, "years of zigzag on the clock (animatable); the diffusion front sits at sqrt(years / years_model) of the radius"),
    "years_model": (170000.0, "model diffusion time that sets the front, years (Mitalas and Sills 1992)"),
    "straight": (0.0, "race: straight photon progress centre to surface 0..1, key it over straight_s for real time (animatable)"),
    "straight_s": (2.3206, "race: straight-line crossing time of one solar radius, s (radius / c)"),
    "reveal": (1.0, "range: the band draws from the NASA mark to the model mark 0..1 (animatable)"),
    "nasa_yr": (40000.0, "range: NASA estimate, years"),
    "model_yr": (170000.0, "range: Mitalas and Sills model, years"),
    "axis_yr": (200000.0, "range: right end of the axis, years"),
    "light": (0.0, "travel: light front progress Sun to Earth 0..1 (animatable)"),
    "au_km": (149597870.7, "travel: Sun-Earth distance, km"),
    "earth_km": (12742.0, "travel: Earth diameter, km"),
}
CAMERAS = {
    "rest": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "linear"}],
    "hold_breathe": [{"f0": 0, "f1": 0.5, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": -3, "zoom": 1.05}, "ease": "inout"},
                     {"f0": 0.5, "f1": 1, "to": {"x": 0, "y": 0, "zoom": 1.02}, "ease": "inout"}],
    "core_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"anchor": "core", "zoom": 1.35}, "ease": "inout"}],
    "pull_back": [{"f0": 0, "f1": 0.85, "from": {"anchor": "core", "zoom": 1.3}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "inout"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -8, "y": 0, "zoom": 1.04}, "to": {"x": 8, "y": 0, "zoom": 1.04}, "ease": "linear"}],
}
ANCHORS = ["subject", "core", "center", "surface", "lens", "photon", "front", "step_a", "step_b", "photon_straight",
           "photon_walk", "nasa", "model", "band", "sun", "earth"]
VALUES = ["steps", "years", "straight_s", "m_per_px", "front_pct", "light_pct"]

CUT_C, CUT_R = (135, 266), 104           # cutaway Sun
CALL_C, CALL_R = (196, 418), 44          # cutaway core callout
ZOOM_C, ZOOM_R, ZOOM_STEP = (135, 280), 96, 60
MINI_C, MINI_R = (56, 150), 34           # walk: mini Sun
LENS_C, LENS_R = (135, 318), 104         # walk: big lens
WALK_START = (20, -70)                   # walk: first absorption, near where the zoom's step ends on screen
RACE = {"core": 440, "surf": 150, "xl": 70, "xr": 200, "w": 34}
RACE_LENS_C, RACE_LENS_R = (200, 286), 46
TRAV_SUN, TRAV_EARTH = (44, 432), (228, 164)
TRAV_CALL_C, TRAV_CALL_R = (176, 262), 40
RANGE_Y, RANGE_X0, RANGE_X1 = 214, 22, 250
RANGE_PANEL, RANGE_LIMB = (4, 106, 266, 306), 392   # chart: full width, upper two thirds; limb top below it
FORE_CORNERS = {"cutaway": ("bl", "br"), "zoom": ("tl", "tr"), "walk": ("bl", "br"), "race": ("tl", "tr"),
                "range": ("bl", "br"), "travel": ("tl", "br")}   # foreground dust kept clear of each mode's subject and bars


def _clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def _hash(ix, iy, seed):
    h = np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453
    return h - np.floor(h)


def _vnoise(x, y, seed):
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return a + (b - a) * fx + (c - a) * fy + (a - b - c + d) * fx * fy


def _walk(seed, n, step, r_lim, start=(0.0, 0.0)):
    """Seeded 2D random walk of fixed step length inside a disc (redrawn direction when a step would leave it)."""
    rng = np.random.default_rng(seed)
    pts = [tuple(map(float, start))]
    for _ in range(n):
        x, y = pts[-1]
        for _ in range(24):
            a = rng.random() * 2 * math.pi
            q = (x + step * math.cos(a), y + step * math.sin(a))
            if math.hypot(*q) <= r_lim:
                break
        else:
            d = math.hypot(x, y) or 1.0
            q = (x - step * x / d, y - step * y / d)
        pts.append(q)
    return pts


class _Painter:
    """Numpy drawing on a scene canvas in home-view pixels."""

    def __init__(self, sc):
        self.sc = sc
        h, w = sc.H + 2 * sc.M, sc.W + 2 * sc.M
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        self.xx, self.yy = xx - sc.M, yy - sc.M
        self.C = {n: np.array(sc.pal.c(n)[:3], dtype=np.float32) for n in
                  ("navy", "indigo", "violet0", "violet1", "maroon", "rust", "orange", "gold", "cream0", "cream1", "sky", "teal", "blue1", "green1", "green2", "slate3", "slate2", "ochre", "umber", "brown")}

    def mix(self, a, b, k):
        k = np.clip(k, 0, 1)[..., None]
        return self.C[a] * (1 - k) + self.C[b] * k

    def interior(self, r, ang, t, core):
        """Cross-section colour at radius share r (core, radiative zone, convection zone with rolling cells)."""
        col = self.mix("cream1", "gold", r / 0.25) * (0.8 + 0.25 * core)
        rad = self.mix("orange", "rust", (r - 0.25) / 0.45) * (0.92 + 0.08 * np.sin(r * 90 - t * 3.0))[..., None]
        cell = 0.82 + 0.22 * np.sin(ang * 14 + np.sin(r * 30 - t * 1.6) * 1.5)
        conv = self.mix("rust", "maroon", (r - 0.7) / 0.3) * cell[..., None]
        col = np.where((r >= 0.25)[..., None], rad, col)
        col = np.where((r >= 0.7)[..., None], conv, col)
        for rb in (0.25, 0.7):
            col = np.where((np.abs(r - rb) < 0.012)[..., None], self.C["gold"], col)
        return col

    def surface(self, r, t, seed=3):
        tt = math.floor(t * 6) / 6.0
        g = _vnoise(self.xx / 4.0 + tt * 0.7, self.yy / 4.0 - tt * 0.4, seed)
        base = self.mix("cream0", "orange", r ** 1.6)
        base = base * (1 - 0.5 * np.clip(r - 0.85, 0, 1)[..., None] / 0.15 * 0.6)
        return base * (0.86 + 0.24 * g)[..., None]

    def sun(self, cv, c, R, t, core=0.8, cut=True):
        dx, dy = self.xx - c[0], self.yy - c[1]
        r = np.sqrt(dx * dx + dy * dy) / R
        inside = r <= 1.0
        col = self.surface(r, t)
        if cut:
            wedge = (dx >= 0) & (dy <= 0)
            col = np.where(wedge[..., None], self.interior(r, np.arctan2(dy, dx), t, core), col)
            edge = inside & (((np.abs(dx) < 1.0) & (dy <= 0)) | ((np.abs(dy) < 1.0) & (dx >= 0)))
            col[edge] = self.C["cream1"]
        a = np.zeros(self.xx.shape + (4,), np.uint8)
        a[..., :3] = np.clip(col, 0, 255)
        a[..., 3] = np.where(inside, 255, 0)
        _over(cv, a)

    def lens_bg(self, cv, c, r, rim=True):
        dx, dy = self.xx - c[0], self.yy - c[1]
        d = np.sqrt(dx * dx + dy * dy)
        n = _vnoise(dx / 9.0, dy / 9.0, 31) + 0.35 * (dy / (2 * r))
        lv = np.clip((n * 3).astype(int), 0, 3)
        col = np.stack([self.C[k] for k in ("ochre", "rust", "brown", "maroon")])[lv]
        a = np.zeros(self.xx.shape + (4,), np.uint8)
        a[..., :3] = col
        a[..., 3] = np.where(d <= r, 255, 0)
        if rim:
            ring = (d > r) & (d <= r + 3)
            a[ring, :3] = self.C["slate3"]
            a[ring, 3] = 255
            a[(d > r + 1) & (d <= r + 2), :3] = self.C["cream0"]
        _over(cv, a)


def _over(cv, a):
    base = cv.get()
    m = a[..., 3] > 0
    base[m] = a[m]
    cv.set(base)


def _bar(cv, x, y, m_per_px, lo=14, hi=48, label="above"):
    """In-scene scale bar (a callout's own bar): round length, end ticks, label at 40 px glyph height on the
    1080x1920 output (scale 2), above or below the bar. -> (metres, px)."""
    bar = refkit.nice_bar(m_per_px, lo, hi)
    if bar is None:
        return None
    m, px = bar
    x0 = int(round(x - px / 2))
    lab = refkit.fmt_m(m)
    lw, ly = font("label8").width(lab) * 2, (y - 14 if label == "above" else y + 7)
    cv.rect(int(x - lw / 2) - 5, ly - 5, lw + 10, 20, "navy")
    cv.rect(x0 - 1, y - 1, px + 2, 4, "navy")
    cv.rect(x0, y, px, 2, "cream1")
    cv.rect(x0, y - 2, 1, 6, "cream1")
    cv.rect(x0 + int(round(px)) - 1, y - 2, 1, 6, "cream1")
    cv.text(lab, x, ly, color="cream1", outline="navy", align="center", scale=2)
    return m, px


def _photon(cv, x, y, bright="cream1"):
    cv.rect(x - 2, y, 5, 1, "gold")
    cv.rect(x, y - 2, 1, 5, "gold")
    cv.rect(x - 1, y - 1, 3, 3, "cream1")
    cv.px(x, y, bright)


def _path(cv, pts, n, c, flash_at_vertex=True):
    """Zigzag drawn up to n steps (fractional: the photon is part way along the last step). -> head (x, y)."""
    k = int(math.floor(n))
    k = max(0, min(k, len(pts) - 2))
    fr = _clamp(n - k)
    pp = [(c[0] + x, c[1] + y) for x, y in pts]
    hx = pp[k][0] + (pp[k + 1][0] - pp[k][0]) * fr
    hy = pp[k][1] + (pp[k + 1][1] - pp[k][1]) * fr
    for i in range(max(0, k - 5), k):                     # dark under-stroke under the newest steps: they read on any plasma
        cv.line([pp[i], pp[i + 1]], "navy", width=4)
    cv.line([pp[k], (hx, hy)], "navy", width=4)
    for i in range(k):                                    # fading trail: newest 5 steps cream, then gold, then thin orange
        age = k - i
        col, wd = ("cream1", 2) if age <= 5 else (("gold", 2) if age <= 10 else ("orange", 1))
        cv.line([pp[i], pp[i + 1]], col, width=wd)
    for i in range(max(0, k - 5), k):
        cv.rect(pp[i + 1][0] - 1, pp[i + 1][1] - 1, 3, 3, "gold")
    cv.line([pp[k], (hx, hy)], "cream1", width=2)
    cv.ellipse(hx, hy, 4, 4, "gold")
    if flash_at_vertex and fr < 0.3 and k > 0:            # absorbed and given off again: the atom flashes
        r = 2 + int(3 * (0.3 - fr) / 0.3)
        cv.ellipse(pp[k][0], pp[k][1], r, r, None, outline="cream1")
    _photon(cv, int(round(hx)), int(round(hy)))
    return hx, hy


def _ion_sprite(cv, x, y, var, shift, tp):
    col = shift.get("gold", "gold")
    j = int(round(math.sin(tp * 5.3)))
    x, y = x + j, y + int(round(math.cos(tp * 4.1)))
    if var == 0:
        cv.rect(x - 1, y - 1, 3, 3, col)
    elif var == 1:
        cv.rect(x - 1, y, 3, 1, col)
        cv.rect(x, y - 1, 1, 3, col)
    else:
        cv.rect(x, y, 2, 2, col)
        cv.px(x - 1, y - 1, "rust")
    cv.px(x, y, "cream0")


def _ions(sc, name, c, r, n):
    rng = sc.rng("ions_" + name)
    pos = []
    while len(pos) < n:
        x, y = (rng.random(2) * 2 - 1) * (r - 6)
        if math.hypot(x, y) <= r - 6:
            pos.append((int(c[0] + x), int(c[1] + y)))
    refkit.tile_group(sc, name, _ion_sprite, pos, variants=3, palette_shift=True, jitter_px=1, phase=True,
                      shifts=[{}, {"gold": "orange"}, {"gold": "cream0"}], period_s=1.4)


def _callout_sizes(sc, step_px, bar):
    step_m = float(sc.P("step_cm")) / 100
    sc.size("photon step (callout)", step_m, step_px, "callout", drawn=step_px)
    if bar:
        sc.size("callout scale bar", bar[0], bar[1], "callout", drawn=bar[1])
    sc.size("photon (callout)", 1e-6, 5, "callout", symbol=True)
    sc.size("plasma ion (callout)", 1e-10, 3, "callout", symbol=True)
    sc.kind("magnifier lens", "zigzag path", "photon", "absorption flash", "callout scale bar", "leader line")


def _step_events(sc, fn, gap=0.4, label="step"):
    last, prev = -9.0, None
    for f in range(sc.frames + 1):
        t = f / sc.fps
        v = int(math.floor(float(fn(t))))
        if prev is not None and v != prev and t - last >= gap:
            sc.event(t, label)
            last = t
        prev = v


def _space(sc, pt):
    def stars(cv, t):
        cv.vgrad(-sc.M, -sc.M, cv.w, cv.h, [(0.0, "violet1"), (0.5, "mauve"), (1.0, "slate3")])
        r = sc.rng("stars")
        for i in range(170):
            x, y = int(r.integers(-40, 310)), int(r.integers(110, 520))
            col = ("grey3", "cream0", "blue1")[int(r.integers(0, 3))]
            cv.px(x, y, col)
            cv.px(x + 1, y, col)
            if i % 3 == 0:                                # bigger stars as plus shapes, so no lone pixels
                for ddx, ddy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    cv.px(x + ddx, y + ddy, "grey1")
    sc.layer("space", stars, depth=0.0)

    def dust(cv, t):
        r = sc.rng("dust")
        for _ in range(320):
            x, y, w = int(r.integers(-40, 320)), int(r.integers(112, 470)), int(r.integers(6, 26))
            cv.rect(x, y, w, int(r.integers(1, 3)), ("violet1", "indigo", "mauve")[int(r.integers(0, 3))])
    sc.layer("nebula_dust", dust, depth=0.3, drift=(2.0, 0.0))
    sc.particles("twinkle", (0, 100, 270, 380), 30, vel=(0.4, 0.2), life=5, colors=("cream0", "blue1"), sway=(0.5, 0.2),
                 depth=0.2, twinkle=0.5)

    def motes(cv, t):
        tt = math.floor(t * 12) / 12
        r = sc.rng("motes")
        for k in range(7):
            x = (int(r.integers(0, 300)) + tt * (3 + k)) % 320 - 30
            y = int(r.integers(130, 470)) + 3 * math.sin(tt * 0.9 + k)
            cv.ellipse(x, y, 2, 2, "violet1")
    sc.layer("fore_motes", motes, depth=1.2, static=False, twos=True)
    corners = FORE_CORNERS.get(sc.P("mode"), ("bl", "br"))

    def fore_dust(cv, t):
        tt = math.floor(t * 12) / 12
        rx, ry = 40, 124
        for ci, cn in enumerate(corners):
            left, top = cn[1] == "l", cn[0] == "t"
            for row in range(ry):
                u = row / ry
                w = rx * math.sqrt(max(0.0, 1 - u * u)) * (1 + 0.16 * math.sin(row * 0.31 + tt * 0.9 + ci * 2.1))
                w = int(round(w))
                if w <= 0:
                    continue
                y = (100 + row) if top else (479 - row)
                x = -sc.M if left else 270 - w
                ww = w + sc.M
                cv.rect(x, y, ww, 1, "deep")
                cv.px((x + ww) if left else (x - 1), y, "violet0")
    sc.layer("fore_dust", fore_dust, depth=1.3, static=False, twos=True)
    sc.kind("star", "nebula dust", "foreground mote", "foreground dust")


def build(sc):
    P = sc.P
    mode = P("mode")
    sc.calm_y = 100
    pt = _Painter(sc)
    sun_m = float(P("sun_km")) * 1000
    _space(sc, pt)
    sc.secondary("granule boil", "ion jiggle")
    {"cutaway": _cutaway, "zoom": _zoom, "walk": _walkmode, "race": _race, "range": _range, "travel": _travel}[mode](sc, pt, sun_m)

    def calm(frame, t, s):                               # a calm strip under the caption rows (screen space)
        Y = 106
        top = frame[:Y].astype(np.float32)
        row = top.mean(axis=1)                            # (Y, 3) row means, then a wide vertical blur
        pad = np.concatenate([np.repeat(row[:1], 15, 0), row, np.repeat(row[-1:], 15, 0)])
        ker = np.ones(31, np.float32) / 31
        row = np.stack([np.convolve(pad[:, ch], ker, mode="valid") for ch in range(row.shape[1])], 1)
        P_ = sc.pal.rgb.astype(np.float32)               # snap each row to one palette colour: no dither under captions
        near = ((row[:, None, :3] - P_[None, :, :3]) ** 2).sum(-1).argmin(1)
        row = row.copy()
        row[:, :3] = P_[near, :3]
        row = row[:, None, :]
        k = np.clip((np.arange(Y, dtype=np.float32) - (Y - 10)) / 10, 0, 1)[:, None, None] * 0.7
        frame[:Y] = np.clip(top * k + row * (1 - k), 0, 255).astype(frame.dtype)
    sc.fx("caption_calm", calm)
    for nm in ANCHORS:                                   # every anchor exists in every mode
        if nm not in sc.anchors:
            sc.anchor(nm, sc.anchors["subject"][0](0) if "subject" in sc.anchors else (135, 280))
    sc.particles("sparks", (20, 160, 230, 300), 22, vel=(0, -5), life=3, colors=("gold", "orange", "cream0"), sway=(2, 0.4),
                 depth=1.05, twinkle=0.2)
    sc.vignette(0.12, "indigo")


def _cutaway(sc, pt, sun_m):
    P = sc.P
    c, R = CUT_C, CUT_R
    sc.lights(key="the core itself, a white-hot centre", rim="gold photosphere limb", practicals=["core", "magnifier photon"])
    sc.light(c, 200, "orange", 0.85, flicker=0.08, gate=lambda t: 0.7 + 0.3 * float(P("core", t)))

    def sun(cv, t):
        pt.sun(cv, c, R, t, core=float(P("core", t)))
        k = _clamp(float(P("rays", t)))
        if k > 0:                                        # light leaving the surface: fronts expanding off the limb
            for j in range(3):
                ph = (t * 0.6 + j / 3) % 1
                rr = R + 4 + ph * 60
                if ph < k:
                    cv.arc(c[0], c[1], rr, rr, 200, 340, "cream0" if ph < 0.5 else "gold")
    sc.layer("sun", sun, depth=1.0, static=False, twos=True)
    sc.kind("photosphere", "granule", "core", "radiative zone", "convection cell", "cutaway face", "light front")
    sc.secondary("convection roll")
    if float(P("hook")) > 0:
        _hook(sc, c, R)
    step_px = int(P("call_step_px"))
    pts = _walk(sc.seed % 9973, 80, step_px, CALL_R - 8)

    def lens(cv, t):
        cv.line([c, (CALL_C[0] - CALL_R * 0.7, CALL_C[1] - CALL_R * 0.7)], "cream0")
        cv.line([c, (CALL_C[0] - CALL_R, CALL_C[1])], "cream0")
        pt.lens_bg(cv, CALL_C, CALL_R)
    sc.layer("callout_lens", lens, depth=1.0)
    _ions(sc, "plasma_ions", CALL_C, CALL_R, 10)
    holder = {}

    def path(cv, t):
        holder["head"] = _path(cv, pts, float(P("walk_steps", t)), CALL_C)
        holder["bar"] = _bar(cv, CALL_C[0], CALL_C[1] + CALL_R - 8, float(P("step_cm")) / 100 / step_px, 12, 40)
    sc.layer("callout_walk", path, depth=1.0, static=False)
    cv0 = sc.canvas()
    bar = _bar(cv0, 0, 0, float(P("step_cm")) / 100 / step_px, 12, 40)
    _callout_sizes(sc, step_px, bar)
    sc.size("sun radius", sun_m, R, "main", drawn=R)
    sc.anchor("core", c)
    sc.anchor("center", c)
    sc.anchor("surface", (c[0] + R, c[1]))
    sc.anchor("lens", CALL_C)
    sc.anchor("photon", lambda t: _head(pts, float(P("walk_steps", t)), CALL_C))
    sc.value("steps", lambda t: math.floor(float(P("walk_steps", t))))
    sc.subject((c[0] - R, c[1] - R, c[0] + R, c[1] + R), parts=lambda t: [(c[0] - R, c[1] - R, c[0] + R, c[1] + R),
                                                                           (CALL_C[0] - CALL_R, CALL_C[1] - CALL_R,
                                                                            CALL_C[0] + CALL_R, CALL_C[1] + CALL_R)])
    sc.anchor("subject", c)
    sc.inside("callout", lambda t: (CALL_C[0] - CALL_R - 3, CALL_C[1] - CALL_R - 3, CALL_C[0] + CALL_R + 3, CALL_C[1] + CALL_R + 3),
              (0, 100, 270, 480))
    _step_events(sc, lambda t: P("walk_steps", t))
    sc.info["sim"] = "seeded fixed-step random walk (absorb, re-emit in a random direction)"


HOOK_BURSTS, HOOK_RINGS = (0.15, 1.35, 2.55), (0.5, 1.7)


def _hook(sc, c, R):
    """Opening beats on the cutaway: photon bursts from the core with trails, and a ring pulse through the cut face."""
    rng = np.random.default_rng(sc.seed % 9973 + 11)
    dirs = [[math.radians(float(a)) for a in np.sort(rng.uniform(-84, -6, 6))] for _ in HOOK_BURSTS]

    def hook(cv, t):
        for tr in HOOK_RINGS:                             # a hot ring leaves the core through the cut quarter
            u = (t - tr) / 0.9
            if 0 <= u <= 1:
                rr = 14 + u * (R - 16)
                for w_ in range(6 if u < 0.6 else 3):
                    cv.arc(c[0], c[1], rr - w_, rr - w_, 270, 360, "cream1" if w_ < 2 else "gold")
        for tb, ds in zip(HOOK_BURSTS, dirs):              # a burst of photons out of the core, each with a trail
            u = (t - tb) / 0.7
            if 0 <= u <= 1:
                for a in ds:
                    d = 10 + u * (R - 2)
                    ca, sa = math.cos(a), math.sin(a)
                    tail, mid = max(6.0, d - 30), max(6.0, d - 14)
                    cv.line([(c[0] + tail * ca, c[1] + tail * sa), (c[0] + mid * ca, c[1] + mid * sa)], "orange", width=3)
                    cv.line([(c[0] + mid * ca, c[1] + mid * sa), (c[0] + d * ca, c[1] + d * sa)], "gold", width=3)
                    cv.ellipse(c[0] + d * ca, c[1] + d * sa, 3, 3, "cream1")
    sc.layer("hook_burst", hook, depth=1.0, static=False)
    sc.kind("photon burst", "ring pulse")
    for tb in HOOK_BURSTS:
        sc.event(tb, "photon burst")
    for tr in HOOK_RINGS:
        sc.event(tr, "ring pulse")


def _head(pts, n, c):
    k = max(0, min(int(math.floor(n)), len(pts) - 2))
    fr = _clamp(n - k)
    return (c[0] + pts[k][0] + (pts[k + 1][0] - pts[k][0]) * fr, c[1] + pts[k][1] + (pts[k + 1][1] - pts[k][1]) * fr)


def _zoom(sc, pt, sun_m):
    P = sc.P
    c = ZOOM_C
    step_m = float(P("step_cm")) / 100
    s0, s1 = sun_m / ZOOM_R, step_m / ZOOM_STEP

    def mpp(t):
        return s0 * (s1 / s0) ** _clamp(float(P("zoom_log", t)))
    sc.lights(key="the core glow filling the frame as the zoom closes in", rim="gold limb at the start",
              practicals=["core", "step flashes"])
    sc.light(c, 130, "orange", 0.5, flicker=0.0)
    ang = math.radians(-18)
    t_full = next((f / sc.fps for f in range(sc.frames + 1) if float(P("zoom_log", f / sc.fps)) >= 0.999), None)
    rr_ = np.random.default_rng(sc.seed % 9973 + 5)
    extra = [math.radians(float(a)) for a in rr_.uniform(0, 360, 12)]
    th = np.arctan2(pt.yy - c[1], pt.xx - c[0])
    look = str(P("zoom_look"))
    gramp = np.stack([pt.C[n] for n in ("umber", "maroon", "brown", "rust", "ochre", "orange")])
    iy_, ix_ = np.indices(pt.xx.shape)
    bay = (((ix_ + iy_) % 2) * 0.5 + (iy_ % 2) * 0.25 + 0.125).astype(np.float32)   # 2x2 ordered threshold

    def world(cv, t):
        s = mpp(t)
        R = sun_m / s
        dx, dy = pt.xx - c[0], pt.yy - c[1]
        r = np.sqrt(dx * dx + dy * dy) / R
        col = pt.interior(r, th, t, float(P("core", t)))
        rim = pt.surface(np.minimum(r, 1.0), t)
        col = np.where((r > 0.96)[..., None], rim, col)
        tex, wsum = np.zeros_like(r), 1e-6
        dkk = _clamp((float(P("zoom_log", t)) - 0.9) / 0.1)    # convection drift once the zoom lands
        for k in range(-6, 10):                            # one noise octave per decade of size, faded by its pixel size
            cell = 10.0 ** k
            L = cell / s
            w = max(0.0, 1 - abs(math.log10(L) - math.log10(26 - 14 * _clamp((float(P("zoom_log", t)) - 0.35) / 0.5))) / 0.85)
            if w > 0:
                tex += w * _vnoise(dx * s / cell + t * (0.15 + 1.4 * _clamp((float(P("zoom_log", t)) - 0.6) / 0.4)), dy * s / cell - t * 0.5 * dkk, k + 20)
                wsum += w
        dk = _clamp((float(P("zoom_log", t)) - 0.35) / 0.5)
        tx_ = tex / wsum
        col = col * (0.84 + 0.3 * tx_)[..., None]
        topk = np.clip((pt.yy - 70) / 50, 0, 1)[..., None]   # calm, darker field under the caption
        col = col * (0.5 + 0.5 * topk)
        if look == "granule":
            col = _granule_field(pt, col, r, dx, dy, s, t, float(P("zoom_log", t)), gramp, bay)
            dk = 0.0
        if dk > 0:                                        # close in: plasma cells in exact palette colours (edges, no dither)
            d2 = (pt.xx - c[0]) ** 2 + (pt.yy - c[1]) ** 2
            lv = np.floor(np.clip(tx_, 0, 0.999) * 4).astype(int) + (d2 < 60.0 ** 2) - (pt.yy < 120)
            ramp = np.stack([pt.C[n] for n in ("umber", "maroon", "brown", "rust", "ochre", "orange")])
            cells = ramp[np.clip(lv + 1, 0, 5)]
            col = cells if dk >= 0.999 else col * (1 - 0.62 * dk) * (1 - dk) + cells * dk
        a = np.zeros(pt.xx.shape + (4,), np.uint8)
        a[..., :3] = np.clip(col, 0, 255)
        a[..., 3] = np.where(r <= 1.0, 255, 0)
        cv.set(a)
        L = step_m / s
        k = _clamp((float(P("zoom_log", t)) - 0.9) / 0.08)
        if k > 0 and L < 400:
            a0 = (c[0] - L / 2 * math.cos(ang), c[1] - L / 2 * math.sin(ang))
            b0 = (c[0] + L / 2 * math.cos(ang), c[1] + L / 2 * math.sin(ang))
            cv.line([a0, b0], "cream1" if k > 0.5 else "gold", width=3)
            cv.ellipse(a0[0], a0[1], 2, 2, "cream1")
            if k >= 1:
                rr = 3 + (math.floor(t * 6) % 3) + 3 * (math.floor(t * 1.6) % 2)
                cv.ellipse(b0[0], b0[1], rr, rr, None, outline="cream1")
                cv.ellipse(b0[0], b0[1], 2, 2, "cream1")
                if t_full is not None and t > t_full + 0.6:      # the atom gives off new light: more steps, same length
                    u_ = (t - t_full - 0.6) * 2.2
                    nstep = min(len(extra), int(u_) + 1)
                    px_, py_ = b0
                    for j in range(nstep):
                        qx, qy = px_ + L * math.cos(extra[j]), py_ + L * math.sin(extra[j])
                        if j == nstep - 1 and u_ < len(extra):  # the new photon still travelling along its step
                            fr_ = u_ - math.floor(u_)
                            hx, hy = px_ + (qx - px_) * fr_, py_ + (qy - py_) * fr_
                            cv.line([(px_, py_), (hx, hy)], "cream1", width=2)
                            cv.ellipse(hx, hy, 4, 4, "gold")
                            cv.ellipse(hx, hy, 2, 2, "cream1")
                            break
                        cv.line([(px_, py_), (qx, qy)], "gold", width=2)
                        cv.ellipse(qx, qy, 2, 2, "cream1")
                        px_, py_ = qx, qy
    sc.layer("zoom_world", world, depth=1.0, static=False, twos=True)
    sc.kind("photosphere", "granule", "core", "radiative zone", "convection cell", "plasma texture", "photon step", "absorption flash")
    sc.secondary("plasma shimmer")
    _screen_bar(sc, mpp)
    sc.size("sun radius", sun_m, ZOOM_R, "main", drawn=ZOOM_R)
    sc.size("photon step", step_m, ZOOM_STEP, "zoom_end", drawn=ZOOM_STEP)
    sc.anchor("core", c)
    sc.anchor("center", c)
    sc.anchor("surface", lambda t: (c[0] + min(400.0, sun_m / mpp(t)), c[1]))

    def step_pt(sign):
        def fn(t):
            L = min(400.0, step_m / mpp(t))
            return c[0] + sign * L / 2 * math.cos(ang), c[1] + sign * L / 2 * math.sin(ang)
        return fn
    sc.anchor("step_a", step_pt(-1))
    sc.anchor("step_b", step_pt(1))
    sc.anchor("photon", step_pt(1))
    sc.value("m_per_px", mpp)

    def box(t):
        h = min(70.0, sun_m / mpp(t))
        return (c[0] - h, c[1] - h, c[0] + h, c[1] + h)
    sc.subject(box)
    sc.anchor("subject", c)
    sc.info["sim"] = "exponential scale: metres per pixel = s0 (s1/s0)^zoom_log, from one solar radius to one 0.09 cm step"
    _step_events(sc, lambda t: math.log10(mpp(t)) * 2.5, gap=0.35, label="scale bar step")
    _step_events(sc, lambda t: (t * 1.6) if float(P("zoom_log", t)) >= 0.98 else 0, gap=0.5, label="absorption flash")


def _worley(x, y, seed, t):
    """(F1, F2) distances to jittered, slowly boiling feature points on a unit grid (cellular granulation)."""
    ix, iy = np.floor(x), np.floor(y)
    f1 = np.full(x.shape, 9.0, np.float32)
    f2 = np.full(x.shape, 9.0, np.float32)
    for oy in (-1, 0, 1):
        for ox in (-1, 0, 1):
            cx, cy = ix + ox, iy + oy
            h1, h2, h3 = _hash(cx, cy, seed), _hash(cx, cy, seed + 7), _hash(cx, cy, seed + 13)
            px = cx + 0.5 + 0.7 * (h1 - 0.5) + 0.12 * np.sin(t * 1.7 + 6.283 * h3)
            py = cy + 0.5 + 0.7 * (h2 - 0.5) + 0.12 * np.cos(t * 1.3 + 6.283 * h3)
            d = np.sqrt((x - px) ** 2 + (y - py) ** 2)
            f2 = np.where(d < f1, f1, np.minimum(f2, d))
            f1 = np.minimum(f1, d)
    return f1, f2


def _granule_field(pt, col, r, dx, dy, s, t, zl, ramp, bay):
    """The zoom's plasma as amber granulation: bright cells, dark lanes, one cell size per decade of scale (two decades
    cross-faded), in exact palette colours from umber to orange, so no frame leaves the film's luma range."""
    target = 12.0                                         # the core-scale texture at every scale: no big cells at a labelled km scale
    drift = t * (0.05 + 0.3 * _clamp((zl - 0.6) / 0.4))
    rise = t * 0.25 * _clamp((zl - 0.9) / 0.1)
    b, lane, ws = np.zeros_like(r), np.zeros_like(r), 0.0
    for k in range(-14, 20):                              # half-decade cell sizes, a narrow blend: cells stay near 12 px
        cell = 10.0 ** (k / 2.0)
        w = max(0.0, 1 - abs(math.log10(cell / s) - math.log10(target)) / 0.3)
        if w <= 0:
            continue
        f1, f2 = _worley(dx * s / cell + drift, dy * s / cell - rise, k + 40, t)
        b += w * np.clip(1.15 - 1.3 * f1, 0, 1)
        lane += w * (f2 - f1)
        ws += w
    b, lane = b / max(ws, 1e-6), lane / max(ws, 1e-6)
    lv = 2 + np.floor(np.clip(b, 0, 0.999) * 4).astype(int)
    lv = np.where(lane < 0.09, 1, lv)
    lv = np.where(pt.yy < 112, np.minimum(lv - 2, 2), lv - (pt.yy < 124))   # darker under the caption rows (no rust stripe)
    gran = ramp[np.clip(lv, 0, 5)]
    gw = _clamp((zl - 0.03) / 0.1)                         # the granulation takes over as the core fills the frame
    sel = (bay < gw) & (r < 0.94)
    return np.where(sel[..., None], gran, col)


def prerender_mpp(P):
    """Metres per home-view pixel over time, from the spec alone (the pre-render caption lint): only the zoom mode
    draws a screen scale bar. -> fn(t) or None."""
    if P("mode") != "zoom":
        return None
    sun_m = float(P("sun_km")) * 1000
    s0, s1 = sun_m / ZOOM_R, float(P("step_cm")) / 100 / ZOOM_STEP
    return lambda t: s0 * (s1 / s0) ** _clamp(float(P("zoom_log", t)))


def _screen_bar(sc, mpp):
    """Screen-fixed scale bar that steps through 1, 2, 5 x 10^k as the drawn scale changes (camera zoom included)."""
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
        lab = refkit.fmt_m(m)
        tm = mask(lab)
        h, ww = tm.shape
        ty = by - 4 - h
        if ty >= 6 and bx + ww + 5 < s.W:
            frame[ty - 5:ty + h + 2, max(0, bx - 5):bx + ww + 5] = dark   # plate: the ring G39 reads is dark
        frame[by - 2:by + 4, bx - 2:bx + w + 2] = dark
        frame[by:by + 2, bx:bx + w] = ink
        frame[by - 2:by + 4, bx:bx + 1] = ink
        frame[by - 2:by + 4, bx + w - 1:bx + w] = ink
        s.log_bar(m)
        if ty >= 6 and bx + ww + 5 < s.W:
            frame[ty:ty + h, bx:bx + ww][tm] = ink
            s.log_text("fx:scale_bar", (bx, ty, bx + ww, ty + h), lab)
    sc.fx("scale_bar", fn)
    sc.info["scale_bar"] = True
    sc.kind("scale bar")


def _front(sc, t):
    return math.sqrt(_clamp(float(sc.P("years", t)) / max(1.0, float(sc.P("years_model")))))


def _clear_spot(pts, n_steps, c, r, w=58, h=29):
    """Centre (x, bar y) for a lens scale bar with its label below: inside the lens, above y = centre + 40, on the
    spot the first n_steps of the walk cross least (ties: nearest the lens centre)."""
    n = max(1, min(len(pts) - 1, int(math.ceil(n_steps)) + 1))
    P = [(c[0] + x, c[1] + y) for x, y in pts[:n + 1]]
    best = None
    for bx in range(int(c[0] - r + w // 2), int(c[0] + r - w // 2) + 1, 5):
        for by in range(int(c[1] - r + 24), int(c[1] + 40) + 1, 4):
            x0, y0, x1, y1 = bx - w // 2, by - 2, bx + w // 2, by + h - 2
            if any(math.hypot(x - c[0], y - c[1]) > r - 3 for x, y in ((x0, y0), (x1, y0), (x0, y1), (x1, y1))):
                continue
            hit = 0
            for (ax, ay), (qx, qy) in zip(P, P[1:]):
                if any(x0 - 3 <= ax + (qx - ax) * k / 10 <= x1 + 3 and y0 - 3 <= ay + (qy - ay) * k / 10 <= y1 + 3 for k in range(11)):
                    hit += 1
            key = (hit, math.hypot(bx - c[0], by - c[1]))
            if best is None or key < best[0]:
                best = (key, (bx, by))
    return best[1] if best else (c[0], c[1] - r + 24)


def _walkmode(sc, pt, sun_m):
    P = sc.P
    step_px = int(P("step_px"))
    sc.lights(key="warm plasma light inside the lens", rim="cream lens rim", practicals=["photon", "mini Sun core"])
    sc.light(LENS_C, 150, "orange", 0.5, flicker=0.1)
    sc.light((LENS_C[0], LENS_C[1] - 30), 90, "cream0", 0.3, flicker=0.0)

    def mini(cv, t):
        pt.sun(cv, MINI_C, MINI_R, t, core=float(P("core", t)))
        f = _front(sc, t) * MINI_R
        if f >= 1:
            cv.ellipse(MINI_C[0], MINI_C[1], f, f, None, outline="gold")
        cv.ellipse(MINI_C[0], MINI_C[1], 2, 2, None, outline="cream1")
        cv.line([(MINI_C[0] + 2, MINI_C[1] + 2), (LENS_C[0] - LENS_R * 0.8, LENS_C[1] - LENS_R * 0.6)], "cream0")
        cv.line([(MINI_C[0] + 2, MINI_C[1]), (LENS_C[0] + LENS_R * 0.3, LENS_C[1] - LENS_R * 0.96)], "cream0")
        pt.lens_bg(cv, LENS_C, LENS_R)
    sc.layer("lens", mini, depth=1.0, static=False, twos=True)
    sc.kind("photosphere", "granule", "core", "cutaway face", "diffusion front")
    _ions(sc, "plasma_ions", LENS_C, LENS_R, 52)
    pts = _walk(sc.seed % 9973 + 1, 400, step_px, LENS_R - 10, WALK_START)

    bar_xy = _clear_spot(pts, max(float(P("walk_steps", f / sc.fps)) for f in range(sc.frames + 1)), LENS_C, LENS_R)

    def path(cv, t):
        _path(cv, pts, float(P("walk_steps", t)), LENS_C)
        # bar where this walk never goes, in the lens's upper part: a match cut can open the scene shifted down
        # (sunlight-age s6), and a bar at the lens bottom left the frame during the settle
        _bar(cv, bar_xy[0], bar_xy[1], float(P("step_cm")) / 100 / step_px, label="below")
    sc.layer("walk", path, depth=1.0, static=False)
    bar = _bar(sc.canvas(), 0, 0, float(P("step_cm")) / 100 / step_px)
    _callout_sizes(sc, step_px, bar)
    sc.size("sun radius", sun_m, MINI_R, "main", drawn=MINI_R)
    sc.anchor("core", MINI_C)
    sc.anchor("center", MINI_C)
    sc.anchor("lens", LENS_C)
    sc.anchor("front", lambda t: (MINI_C[0] + max(2.0, _front(sc, t) * MINI_R) * 0.7, MINI_C[1] - max(2.0, _front(sc, t) * MINI_R) * 0.7))
    sc.anchor("photon", lambda t: _head(pts, float(P("walk_steps", t)), LENS_C))
    sc.value("steps", lambda t: math.floor(float(P("walk_steps", t))))
    sc.value("years", lambda t: float(P("years", t)))
    sc.value("front_pct", lambda t: 100 * _front(sc, t))
    lb = (LENS_C[0] - LENS_R, LENS_C[1] - LENS_R, LENS_C[0] + LENS_R, LENS_C[1] + LENS_R)
    sc.subject(lb)
    sc.anchor("subject", LENS_C)
    sc.inside("lens", lambda t: lb, (0, 100, 270, 480))
    _step_events(sc, lambda t: P("walk_steps", t))
    sc.info["sim"] = "seeded fixed-step random walk; diffusion front r = R sqrt(t / t_model)"


def _race(sc, pt, sun_m):
    P = sc.P
    core, surf, w = RACE["core"], RACE["surf"], RACE["w"]
    H = core - surf
    step_px = 10
    sc.lights(key="the core glow at the foot of both columns", rim="cream panel frames", practicals=["both photons"])
    for x in (RACE["xl"], RACE["xr"]):
        sc.light((x, core), 70, "orange", 0.45, flicker=0.08)
    sc.light((135, 250), 110, "cream0", 0.3, flicker=0.0)

    def columns(cv, t):
        for x, title in ((RACE["xl"], "STRAIGHT"), (RACE["xr"], "ZIGZAG")):
            x0 = x - 62
            cv.rect(x0 + 1, 113, 122, 358, "slate3")
            for yy in range(116, 470, 6):
                cv.rect(x0 + 1, yy, 122, 1, "mauve")
            cv.frame(x0, 112, 124, 360, "slate3")
            sub = pt.yy[:, :1].ravel()
            r = np.clip((core - sub) / H, 0, 1.2)
            strip = pt.interior(r[:, None].repeat(w, 1), np.zeros((len(r), w)), t, float(P("core", t)))
            a = np.zeros((len(r), w, 4), np.uint8)
            a[..., :3] = np.clip(strip, 0, 255)
            a[..., 3] = np.where(((sub >= surf) & (sub <= core + 4))[:, None], 255, 0)
            arr = cv.get()
            ix = int(x - w // 2 + sc.M)
            m = a[..., 3] > 0
            arr[:, ix:ix + w][m] = a[m]
            cv.set(arr)
            cv.rect(x - w // 2 - 3, surf - 2, w + 6, 3, "cream0")
            cv.text(title, x, 116, color="cream1", outline="navy", align="center", scale=2)
            _bar(cv, x, 462, sun_m / H, 30, 110)
    sc.layer("columns", columns, depth=1.0, static=False)   # every frame: the convection in both columns keeps moving
    sc.kind("split panel", "solar column", "core", "radiative zone", "convection cell", "surface line", "panel scale bar")
    t_arr = next((f / sc.fps for f in range(sc.frames + 1) if float(P("straight", f / sc.fps)) >= 1), None)
    if t_arr is not None:
        sc.event(t_arr, "straight photon reaches the surface")

    def straight(cv, t):
        x, k = RACE["xl"], _clamp(float(P("straight", t)))
        y = core - H * k
        cv.line([(x, core), (x, y)], "gold")
        spd = H / max(0.5, float(P("straight_s")))   # px per film second, the leader's pace
        top = y if (t_arr is None or t < t_arr) else surf
        for j in range(11):                              # the beam behind the leader: light keeps leaving the core
            yy = core - ((t * spd + j * 27) % H)
            if yy >= top:
                cv.rect(x - 4, int(yy) - 3, 9, 7, "gold")
                cv.rect(x - 1, int(yy) - 3, 3, 7, "cream1")
        _photon(cv, x, int(round(y)))
        if t_arr is not None and t >= t_arr:             # light leaves the surface: a burst, then one per packet
            u = ((t - t_arr) / 0.8) % 1.0
            for j in range(5):
                a = math.radians(200 + j * 35)
                cv.line([(x, surf - 3), (x + math.cos(a) * (6 + 22 * u), surf - 3 + math.sin(a) * (6 + 22 * u))], "cream1", width=3)
        f = _front(sc, t) * H                            # right: the zigzag front, barely off the core
        fy = core - f
        xr = RACE["xr"]
        tq = math.floor(t * 12)
        for yy in range(int(fy), core + 1):              # energy that has diffused out so far
            for xx in range(xr - w // 2 + ((yy + tq) % 2), xr + w // 2, 2):
                cv.px(xx, yy, "gold")
        cv.rect(xr - w // 2, int(fy), w, 1, "gold")
        rj = np.random.default_rng(int(round(t * sc.fps)) + 77)   # photons trapped near the core, scattering each frame
        for j in range(30):
            jx = int(xr - w // 2 + 2 + rj.integers(0, w - 4))
            jy = int(core - 4 - rj.integers(0, max(6, int(core - fy) + 24)))
            cv.rect(jx - 1, jy, 3, 1, "cream1")
            cv.rect(jx, jy - 1, 1, 3, "cream1")
        cv.ellipse(xr, fy, 2, 2, None, outline="cream1")
        cv.line([(xr, fy), (RACE_LENS_C[0] - RACE_LENS_R * 0.5, RACE_LENS_C[1] + RACE_LENS_R * 0.87)], "cream0")
        cv.line([(xr, fy), (RACE_LENS_C[0] + RACE_LENS_R * 0.5, RACE_LENS_C[1] + RACE_LENS_R * 0.87)], "cream0")
        pt.lens_bg(cv, RACE_LENS_C, RACE_LENS_R)
    sc.layer("race", straight, depth=1.0, static=False)
    _ions(sc, "plasma_ions", RACE_LENS_C, RACE_LENS_R, 10)
    pts = _walk(sc.seed % 9973 + 2, 200, step_px, RACE_LENS_R - 8)

    def zig(cv, t):
        _path(cv, pts, float(P("walk_steps", t)), RACE_LENS_C)
        _bar(cv, RACE_LENS_C[0], RACE_LENS_C[1] + RACE_LENS_R - 8, float(P("step_cm")) / 100 / step_px, 12, 40)
    sc.layer("zigzag", zig, depth=1.0, static=False)
    bar = _bar(sc.canvas(), 0, 0, float(P("step_cm")) / 100 / step_px, 12, 40)
    _callout_sizes(sc, step_px, bar)
    pbar = refkit.nice_bar(sun_m / H, 30, 110)
    for side in ("left", "right"):
        sc.size(f"sun radius ({side} panel)", sun_m, H, f"inset_{side}", drawn=H)
        sc.size(f"inset_{side} scale bar", pbar[0], pbar[1], f"inset_{side}", drawn=pbar[1])
    sc.size("straight photon", 1e-6, 5, "inset_left", symbol=True)
    sc.size("zigzag front marker", 1e-6, 5, "inset_right", symbol=True)
    sc.anchor("photon_straight", lambda t: (RACE["xl"], core - H * _clamp(float(P("straight", t)))))
    sc.anchor("photon_walk", lambda t: _head(pts, float(P("walk_steps", t)), RACE_LENS_C))
    sc.anchor("front", lambda t: (RACE["xr"], core - _front(sc, t) * H))
    sc.anchor("core", (RACE["xl"], core))
    sc.anchor("center", (RACE["xl"], core))
    sc.anchor("surface", (RACE["xl"], surf))
    sc.anchor("lens", RACE_LENS_C)
    sc.anchor("photon", lambda t: _head(pts, float(P("walk_steps", t)), RACE_LENS_C))
    st = float(P("straight_s"))
    sc.value("straight_s", lambda t: st * _clamp(float(P("straight", t))))
    sc.value("years", lambda t: float(P("years", t)))
    sc.value("steps", lambda t: math.floor(float(P("walk_steps", t))))
    sc.value("front_pct", lambda t: 100 * _front(sc, t))
    sc.subject((8, 112, 262, 472), parts=lambda t: [(RACE["xl"] - w // 2, surf, RACE["xl"] + w // 2, core),
                                                     (RACE_LENS_C[0] - RACE_LENS_R, RACE_LENS_C[1] - RACE_LENS_R,
                                                      RACE_LENS_C[0] + RACE_LENS_R, RACE_LENS_C[1] + RACE_LENS_R)])
    sc.anchor("subject", (135, 300))
    _step_events(sc, lambda t: P("walk_steps", t))
    sc.info["sim"] = "straight line at c over one solar radius (real time) beside a fixed-step random walk"


def _range(sc, pt, sun_m):
    """Full-width chart in the upper two thirds; below it the solar limb, where hot granules flare and light fronts
    leave the surface at the speed of light (real time at this scale): the cause of the light the chart is about."""
    P = sc.P
    LR = 560
    lc = (135, RANGE_LIMB + LR)
    sc.lights(key="the solar limb below the chart", rim="amber band edge", practicals=["limb glow", "granule flares"])
    sc.light((135, RANGE_LIMB + 30), 170, "orange", 0.5, flicker=0.05)

    def limb(cv, t):
        pt.sun(cv, lc, LR, t, cut=False)
    sc.layer("limb", limb, depth=0.9, static=False, twos=True)
    km_px = float(P("sun_km")) / LR
    c_px = 299792.458 / km_px                            # light speed in px per film second at this scale
    rng = np.random.default_rng(sc.seed % 9973 + 21)
    flares = [(0.2 + 0.45 * i + 0.15 * float(rng.random()), float(rng.uniform(-0.2, 0.2))) for i in range(int(sc.dur / 0.45) + 2)]

    def light(cv, t):
        for t0, a in flares:                             # a granule flares, then its light front leaves the limb
            u = t - t0
            if -0.25 <= u < 0:
                x = lc[0] + LR * math.sin(a)
                y = lc[1] - LR * math.cos(a)
                cv.rect(x - 5, y + 1, 11, 4, "cream1" if u > -0.12 else "gold")
            elif 0 <= u:
                rr = LR + 2 + u * c_px
                if rr > LR + 2 + (RANGE_LIMB - RANGE_PANEL[3] - 6):
                    continue
                a0 = math.degrees(a) - 90
                for w_ in range(3):
                    cv.arc(lc[0], lc[1], rr + w_, rr + w_, a0 - 5, a0 + 5, "cream1" if w_ == 0 else "gold")
    sc.layer("light_fronts", light, depth=0.9, static=False)
    x0, x1, y = RANGE_X0, RANGE_X1, RANGE_Y
    ax = float(P("axis_yr"))

    def X(v):
        return x0 + (x1 - x0) * _clamp(v / ax)
    xn, xm = X(float(P("nasa_yr"))), X(float(P("model_yr")))
    px0, py0, px1, py1 = RANGE_PANEL

    def chart(cv, t):
        cv.rect(px0, py0, px1 - px0, py1 - py0, "slate3")
        for yy in range(py0 + 3, py1 - 2, 5):
            cv.rect(px0 + 2, yy, px1 - px0 - 4, 1, "slate2")
        cv.frame(px0, py0, px1 - px0, py1 - py0, "cream0")
        cv.rect(px0 + 3, py0 + 2, font("label8").width("YEARS") * 2 + 10, 20, "navy")
        cv.text("YEARS", px0 + 8, py0 + 7, color="cream1", outline="navy", scale=2)
        cv.rect(x0, y, x1 - x0, 1, "cream0")
        for k in range(5):
            xx = x0 + (x1 - x0) * k / 4
            cv.rect(xx, y - 3, 1, 7, "cream0")
        yv = float(P("years", t))
        if yv > 0:
            xp = X(yv)
            cv.rect(x0, y - 5, xp - x0, 3, "slate2")
            cv.poly([(xp - 4, y - 16), (xp + 4, y - 16), (xp, y - 9)], "cream1")
        k = _clamp(float(P("reveal", t)))
        if k > 0:                                         # the band grows from the NASA mark to the model mark
            xe = xn + (xm - xn) * k
            for yy in range(y - 11, y + 12):
                for xx in range(int(xn), int(xe) + 1):
                    if (xx + yy) % 2 == 0 or abs(yy - y) < 5:
                        cv.px(xx, yy, "gold")
            cv.frame(xn, y - 12, xe - xn + 1, 25, "gold")
            if k > 0.95:
                mw = font("label8").width("MODEL DEPENDENT") * 2
                cv.rect((xn + xm) / 2 - mw // 2 - 5, y + 47, mw + 10, 20, "navy")
                cv.text("MODEL DEPENDENT", (xn + xm) / 2, y + 52, color="gold", outline="navy", align="center", scale=2)
        gx = x0 + ((t * 70) % (x1 - x0))                 # the pointer's scan along the axis
        cv.rect(gx - 1, y - 1, 4, 3, "cream1")
        cv.rect(xm, y - 14, 2, 29, "cream1")              # marks: the model from the start, NASA with its number
        cv.text("MITALAS AND SILLS", px1 - 6, y + 32, color="cream1", outline="navy", align="right", scale=2)
        cv.rect(xm, y + 14, 2, 16, "cream1")
        if k > 0:
            cv.rect(xn, y - 14, 2, 29, "cream1")
            cv.text("NASA", xn, y + 17, color="cream1", outline="navy", align="center", scale=2)
    sc.layer("range_bar", chart, depth=1.0, static=False)
    sc.kind("photosphere", "granule", "granule flare", "light front", "range axis", "estimate mark", "range band",
            "clock pointer", "chart panel")
    sc.secondary("pointer sweep", "granule flares")
    sc.size("sun radius", sun_m, LR, "main", drawn=LR)
    sc.anchor("nasa", (xn, y - 14))
    sc.anchor("model", (xm, y - 14))
    sc.anchor("band", ((xn + xm) / 2, y - 12))
    sc.anchor("core", (135, y))
    sc.value("years", lambda t: float(P("years", t)))
    sc.subject((x0, y - 16, x1, y + 15))
    sc.anchor("subject", (135, y))
    for t0, _ in flares:
        if 0 < t0 < sc.dur:
            sc.event(t0, "granule flare, light front leaves")
    sc.info["sim"] = "linear axis of published diffusion-time estimates; light fronts leave the limb at c (real time)"


def _travel(sc, pt, sun_m):
    P = sc.P
    au = float(P("au_km")) * 1000
    dist = math.hypot(TRAV_EARTH[0] - TRAV_SUN[0], TRAV_EARTH[1] - TRAV_SUN[1])
    ppm = dist / au
    rs = sun_m * ppm
    earth_m = float(P("earth_km")) * 1000
    e_px = 36
    sc.lights(key="the Sun, a true-scale point at the lower left", rim="day side of the Earth", practicals=["Sun", "light front"])
    sc.light(TRAV_SUN, 130, "gold", 0.7, flicker=0.05)
    sc.light(((TRAV_SUN[0] + TRAV_EARTH[0]) / 2, (TRAV_SUN[1] + TRAV_EARTH[1]) / 2), 150, "violet1", 0.35)
    sc.light(TRAV_CALL_C, 70, "blue1", 0.3)
    ux, uy = (TRAV_EARTH[0] - TRAV_SUN[0]) / dist, (TRAV_EARTH[1] - TRAV_SUN[1]) / dist

    arr_t0 = next((f / sc.fps for f in range(sc.frames + 1) if float(P("light", f / sc.fps)) >= 0.999), None)
    spd = dist / arr_t0 if arr_t0 else 0.0

    def scene(cv, t):
        k = _clamp(float(P("light", t)))
        for j in range(0, int(dist), 6):                 # the path the light takes
            cv.px(TRAV_SUN[0] + ux * j, TRAV_SUN[1] + uy * j, "slate3")
        a0 = math.degrees(math.atan2(uy, ux))
        base = k * dist + (max(0.0, t - arr_t0) * spd if arr_t0 is not None else 0.0)
        for j in range(12):                              # the first front, then the light that keeps coming
            rr = base - 64 * j
            if 2 < rr <= dist:
                cv.arc(TRAV_SUN[0], TRAV_SUN[1], rr, rr, a0 - 40, a0 + 40, "cream1" if j == 0 else "cream0", width=3)
                cv.arc(TRAV_SUN[0], TRAV_SUN[1], max(1, rr - 3), max(1, rr - 3), a0 - 36, a0 + 36, "gold", width=2)
        cv.ellipse(TRAV_SUN[0], TRAV_SUN[1], rs, rs, "cream1")
        cv.ellipse(TRAV_EARTH[0], TRAV_EARTH[1], 4, 4, None, outline="slate3")
        bx0, by0 = TRAV_CALL_C[0] - TRAV_CALL_R, TRAV_CALL_C[1] - TRAV_CALL_R
        bw = 2 * TRAV_CALL_R
        cv.line([(TRAV_EARTH[0] - 3, TRAV_EARTH[1] + 3), (bx0 + bw - 1, by0)], "cream0")   # leader: orbit point to box
        cv.rect(bx0 - 2, by0 - 2, bw + 4, bw + 4, "slate3")
        cv.rect(bx0, by0, bw, bw, "grey1")
        for yy in range(by0 + 3, by0 + bw - 2, 4):        # faint scan rows: a display, not a body
            cv.rect(bx0 + 2, yy, bw - 4, 1, "taupe")
        cv.frame(bx0 - 1, by0 - 1, bw + 2, bw + 2, "cream0")
        dx, dy = pt.xx - TRAV_CALL_C[0], pt.yy - TRAV_CALL_C[1]
        d = np.sqrt(dx * dx + dy * dy)
        er = e_px / 2
        disc = d <= er
        land = _vnoise(dx / 6 + t * 0.4, dy / 6, 9) > 0.55
        col = np.where(land[..., None], pt.C["green1"], pt.C["blue1"])
        lit = (dx * -ux + dy * -uy) / np.maximum(d, 1e-3)
        col = np.where((lit < -0.15)[..., None], col * 0.35 + pt.C["navy"] * 0.65, col)
        arr = cv.get()
        arr[disc, :3] = np.clip(col[disc], 0, 255)
        arr[disc, 3] = 255
        cv.set(arr)
        if k >= 0.999:                                   # arrival: corner ticks on the box, never a ring on the Earth
            for cx_, cy_ in ((bx0, by0), (bx0 + bw - 4, by0), (bx0, by0 + bw - 1), (bx0 + bw - 4, by0 + bw - 1)):
                cv.rect(cx_, cy_, 4, 1, "gold")
        _bar(cv, TRAV_CALL_C[0], TRAV_CALL_C[1] + TRAV_CALL_R - 7, earth_m / e_px, 12, 30, label="below")
    sc.layer("travel", scene, depth=1.0, static=False, twos=True)   # on twos: fast fronts never flip A-B-A
    sc.kind("true-scale sun", "light path", "light front", "earth", "earth callout box", "callout scale bar", "callout leader")
    sc.secondary("earth spin")
    sc.size("sun radius", sun_m, rs, "main", drawn=rs)
    sc.size("earth diameter (callout)", earth_m, e_px, "callout", drawn=e_px)
    bar = refkit.nice_bar(earth_m / e_px, 12, 30)
    sc.size("callout scale bar", bar[0], bar[1], "callout", drawn=bar[1])
    sc.anchor("sun", TRAV_SUN)
    sc.anchor("core", TRAV_SUN)
    sc.anchor("center", TRAV_SUN)
    sc.anchor("earth", TRAV_EARTH)
    sc.anchor("lens", TRAV_CALL_C)
    sc.anchor("photon", lambda t: (TRAV_SUN[0] + ux * dist * _clamp(float(P("light", t))), TRAV_SUN[1] + uy * dist * _clamp(float(P("light", t)))))
    sc.value("light_pct", lambda t: 100 * _clamp(float(P("light", t))))
    sc.subject((TRAV_CALL_C[0] - TRAV_CALL_R, TRAV_CALL_C[1] - TRAV_CALL_R, TRAV_CALL_C[0] + TRAV_CALL_R, TRAV_CALL_C[1] + TRAV_CALL_R),
               parts=lambda t: [(TRAV_CALL_C[0] - TRAV_CALL_R, TRAV_CALL_C[1] - TRAV_CALL_R, TRAV_CALL_C[0] + TRAV_CALL_R,
                                 TRAV_CALL_C[1] + TRAV_CALL_R)])
    sc.anchor("subject", ((TRAV_SUN[0] + TRAV_EARTH[0]) / 2, (TRAV_SUN[1] + TRAV_EARTH[1]) / 2))
    arr_t = next((f / sc.fps for f in range(sc.frames + 1) if float(P("light", f / sc.fps)) >= 0.999), None)
    if arr_t is not None:
        sc.event(arr_t, "light reaches Earth")
    _step_events(sc, lambda t: 5 * _clamp(float(P("light", t))), gap=0.4, label="light front")
    sc.info["sim"] = "light front at c over one astronomical unit, true-scale Sun"
