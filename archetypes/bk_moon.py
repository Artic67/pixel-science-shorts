"""Sunlit lunar surface with a suited, faceless astronaut (original design, no logos) and a small fixed Earth.
Jumps are ballistic in vacuum (no drag): height v^2 / 2g, hang 2v / g, landing speed equals launch speed."""
import math

import numpy as np

from psl import sprites

NAME = "bk_moon"
DOC = ("Sunlit Moon under a black sky: hard shadows from a low sun on the upper left, a sharp horizon, craters "
       "and rocks sorted by ground contact, footprints and a small half-lit Earth that never moves. Modes: hook "
       "(low wide, small suited hops with dust), gravity (Moon and Earth lanes, a disc, a pull arrow and a dropped ball "
       "each), split (Earth lane and Moon lane, the same push, ghost arcs and air timers), suit (medium, small "
       "suited hops), arc (side view of a whole jump with dots every 0.5 s and a landing dust burst), apex (low "
       "angle, the jump seen against the sky with Earth), pull (two arrows from the astronaut: Moon down, Earth "
       "toward the Earth), escape (two bars on one linear speed scale, then a last hop and landing).")
PARAMS = {
    "mode": ("hook", "hook, gravity, split, suit, arc, apex, pull or escape"),
    "clock": (-1.0, "seconds since push-off of the jump (animatable); negative is standing, -0.5..0 the crouch"),
    "clock_e": (-1.0, "split: jump clock of the Earth lane in seconds (animatable)"),
    "drop": (0.0, "gravity: seconds since both balls were released (animatable)"),
    "arrows": (1.0, "gravity and pull: arrow growth 0..1 (animatable)"),
    "fill": (0.0, "escape: share of the escape bar drawn 0..1 (animatable)"),
    "jumpbar": (0.0, "escape: jump bar shown 0..1 (animatable)"),
    "pointer": (-1.0, "escape: a marker sliding down the speed scale from the top (0) to the jump's speed (1); negative hides it (animatable)"),
    "v0": (3.13, "launch speed in m/s for split, arc, apex and the escape hop (D1)"),
    "v_suit": (1.138, "suit: launch speed in m/s of the suited hop (gives about 0.4 m at 1.62)"),
    "g": (1.62, "Moon surface gravity m/s^2 (F1)"),
    "g_earth": (9.80, "Earth surface gravity m/s^2 (F1)"),
    "vx": (0.8, "arc: horizontal speed in m/s"),
    "v_escape": (2380.0, "escape: escape speed in m/s (F10)"),
    "g_far": (0.0027, "pull: Earth's pull at the Moon's distance m/s^2 (D6)"),
}
CAMERAS = {
    "low_push": [{"f0": 0, "f1": 1, "from": {"x": -10, "y": 8, "zoom": 1.0}, "to": {"x": 8, "y": 0, "zoom": 1.2}, "ease": "linear"}],
    "track": [{"f0": 0, "f1": 1, "from": {"anchor": "track", "zoom": 1.15}, "to": {"anchor": "track", "zoom": 1.15}, "ease": "linear"}],
    "medium": [{"f0": 0, "f1": 1, "from": {"anchor": "subject", "zoom": 1.3}, "to": {"anchor": "subject", "zoom": 1.42}, "ease": "inout"}],
    "hold_drift": [{"f0": 0, "f1": 1, "from": {"x": -10, "y": 4, "zoom": 1.04}, "to": {"x": 10, "y": -4, "zoom": 1.14}, "ease": "linear"}],
    "rise": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 20, "zoom": 1.1}, "to": {"x": 0, "y": -10, "zoom": 1.1}, "ease": "inout"}],
}
ANCHORS = ["subject", "track", "astro", "feet", "earth", "lane_l", "lane_r", "apex", "ground", "bar_jump", "bar_escape",
           "arrow_down", "arrow_earth", "finale", "ball_l", "ball_r", "timer_l", "timer_r", "pack"]
VALUES = ["air_e", "air_m", "h_e", "h_m", "speed_ms", "fill_ms", "jump_ms", "g_moon", "g_earth", "hop_m"]

PPM = 64 / 1.9          # px per metre for a 64 px astronaut, about 1.9 m tall in the suit (assumption, scale 1)
SKY = "ink"
STAR_COLS = ("grey3", "cream0")


def _clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


# ---------------------------------------------------------------- ballistic jump
def jump(clock, v0, g):
    """(altitude m, vertical speed m/s, pose) at `clock` seconds after push-off; lands at 2 v0 / g and stays."""
    T = 2 * v0 / g
    if clock < -0.5:
        return 0.0, 0.0, "stand"
    if clock < 0:
        return 0.0, 0.0, "crouch"
    if clock >= T:
        return 0.0, 0.0, ("land" if clock - T < 0.45 else "stand")
    alt = v0 * clock - 0.5 * g * clock * clock
    vy = v0 - g * clock
    u = clock / T
    pose = "push" if u < 0.22 else ("apex" if u < 0.8 else "stand")
    return alt, vy, pose


def air_time(clock, v0, g):
    return _clamp(clock, 0.0, 2 * v0 / g)


# ---------------------------------------------------------------- scenery
def ground(cv, sc, hy, x0=0, x1=270, base="grey2", far="grey3", tag="g", tex=True):
    """Flat regolith: sharp horizon, a lighter far band, sparse texture near the camera only."""
    cv.rect(x0 - 48, hy, x1 - x0 + 96, 528 - hy, base)
    cv.rect(x0 - 48, hy, x1 - x0 + 96, 2, far)
    if tex:
        mottle(cv, sc, hy + 2, x0 - 48, x1 + 48, ("grey1", "grey3"), tag)


def mottle(cv, sc, y0, x0, x1, tones, tag, y1=528):
    """Regolith mottling in three tones: fine near the horizon, coarser toward the camera (perspective)."""
    seed = int(sc.rng(tag + "m").integers(0, 9999))
    span = y1 - y0
    for k, (f0, f1, scale) in enumerate(((0.0, 0.3, 2), (0.3, 0.6, 3), (0.6, 1.0, 4))):
        a, b = y0 + int(span * f0), y0 + int(span * f1)
        from psl import props
        props.noise_tex(cv, x0, a, x1 - x0, b - a, tones, seed + k, scale=scale, thresholds=(0.5, 0.62))


def ridge(cv, sc, hy, x0=-48, x1=318, amp=10, tag="r"):
    """Low far crater rim on the horizon: lit face on the left, shade on the right, hard edge, no haze."""
    rng = sc.rng(tag)
    xs = np.arange(x0, x1)
    ph = rng.random() * 6
    h = amp * (0.55 + 0.25 * np.sin(xs / 37 + ph) + 0.2 * np.sin(xs / 13 + ph * 2))
    for x, hh in zip(xs, h):
        hh = int(round(hh))
        if hh > 0:
            cv.rect(x, hy - hh, 1, hh, "grey1")
    d = np.diff(h, prepend=h[0])
    for x, hh, dd in zip(xs, h, d):
        if dd > 0.05:                                     # slopes facing the sun on the left catch light
            cv.rect(x, hy - int(round(hh)), 1, max(1, int(hh * 0.6)), "grey3")


def crater(cv, cx, cy, rx, ry):
    """Bowl lit by a sun on the upper left: the left inner wall is in shadow, the right inner wall (it faces the sun)
    is lit, the rim catches a thin highlight on its sunward top edge. Base contact y = cy + ry."""
    xs = np.arange(int(cx - rx * 1.25) - 1, int(cx + rx * 1.25) + 2)
    ys = np.arange(int(cy - ry * 1.3) - 1, int(cy + ry * 1.3) + 2)
    X, Y = np.meshgrid(xs, ys)
    u, v = (X - cx) / rx, (Y - cy) / ry
    E = u * u + v * v <= 1.0
    Rim = (u * u / 1.44 + v * v / 1.69 <= 1.0) & ~E
    s = 0.42
    shadow = E & ((u - s) ** 2 + v * v > 1.0) & (u < 0.3)
    lit = E & ((u + s) ** 2 + v * v > 1.0) & (u > 0)
    floor = E & ~shadow & ~lit
    groups = [(Rim & (v < 0.15) & (u < 0.4), "grey4"), (Rim & ~((v < 0.15) & (u < 0.4)), "grey1"),
              (floor, "grey1"), (shadow, "slate2"), (lit, "grey4")]
    for m, col in groups:
        cv.dots(list(zip(X[m].tolist(), Y[m].tolist())), col)


def rock(cv, x, base, w, h):
    """Boulder in 3 tones with a long cast shadow to the right (1.5 x its height, low sun on the left)."""
    cv.poly([(x + w * 0.4, base), (x + w * 0.4 + 1.5 * h * 1.6, base - 1), (x + w + 1.5 * h, base + 2), (x + w * 0.5, base + 2)], "slate3")
    pts = [(x, base), (x + w * 0.1, base - h * 0.7), (x + w * 0.35, base - h), (x + w * 0.75, base - h * 0.85),
           (x + w, base - h * 0.3), (x + w, base)]
    cv.poly(pts, "grey1")
    cv.poly([(x + w * 0.55, base - h * 0.92), (x + w * 0.75, base - h * 0.85), (x + w, base - h * 0.3), (x + w, base),
             (x + w * 0.6, base)], "grey0")
    cv.line([(x + 1, base - h * 0.7 + 1), (x + w * 0.35, base - h + 1), (x + w * 0.62, base - h * 0.9 + 1)], "grey3", 1)


def footprints(cv, pts):
    """Boot prints: small ellipses with a darker lower edge."""
    for x, y in pts:
        cv.ellipse(x, y, 2.5, 1, "grey1")
        cv.rect(x - 2, y + 1, 4, 1, "grey0")


def earth(cv, cx, cy, r=7.5):
    """Earth as seen from the near side: a small half-lit disk (lit on the sunward left), blue and green blocks and a
    few white cloud pixels. About 60 px wide at 1080 x 1920 for r = 7.5."""
    pat = ["..ccss..", ".sgsscs.", "ssggssss", "scgsssgs", "ssssgggs", "sccsssgs", ".sssgcs.", "..sscs.."]
    cols = {"s": "sky", "g": "green2", "c": "white"}
    n = len(pat)
    for j in range(-int(r) - 1, int(r) + 2):
        for i in range(-int(r) - 1, int(r) + 2):
            if i * i + j * j > r * r:
                continue
            x, y = int(cx + i), int(cy + j)
            if i > 0.5:                                   # night side, barely visible against the black sky
                cv.px(x, y, "navy")
                continue
            ch = pat[int((j + r) / (2 * r) * (n - 0.01))][int((i + r) / (2 * r) * (n - 0.01))]
            col = cols.get(ch, "teal")
            if i * i + j * j > (r - 1.2) ** 2:
                col = "blue0" if ch != "c" else "grey4"   # limb
            cv.px(x, y, col)


def dust(cv, t_since, x, gy, g=1.62, scale=1, seed=3, n=14):
    """Grains kicked at landing fly on parabolas and fall back; no cloud (no air to hold them)."""
    if t_since < 0 or t_since > 2.2:
        return
    rng = np.random.default_rng(seed)
    gp = g * PPM * scale
    for k in range(n):
        vx = (rng.random() - 0.5) * 2 * 30 * scale
        vy = -(14 + rng.random() * 26) * scale
        y = gy + vy * t_since + 0.5 * gp * t_since * t_since
        if y > gy:
            continue
        cv.px(x + vx * t_since + (k % 3 - 1) * 2 * scale, y, "cream0" if k % 2 else "grey4")


def stars(sc, hy, x0=-40, w=350):
    sc.particles("stars", (x0, -40, w, hy + 30), 30, vel=(0, 0), life=90, colors=STAR_COLS, sway=(0, 0), depth=0.0,
                 twinkle=0.0, spread_life=0.1)


def astro_at(cv, sc, pose, x, gy, alt_px, scale, shadow=True, flip=False, clip=None):
    """Draw the astronaut with feet at (x, gy - alt_px) and its silhouette shadow on the ground at gy."""
    im, feet = sprites.astronaut(sc.pal, pose, scale=scale, flip=flip)
    ox, oy = x - feet[0], gy - alt_px - feet[1]
    if shadow:
        sprites.cast_shadow(cv, im, ox, oy, feet, gy, "slate3", alt=alt_px, clip=clip)
    cv.blit(im, ox, oy)
    return (ox + sprites.PAD * scale - 2, oy + sprites.PAD * scale - 2, ox + im.width - sprites.PAD * scale + 2,
            gy - alt_px + 2)


def scenery(sc, hy, feats, split_y, name="ground", base="grey2"):
    """Back features (ground contact above split_y) in one static layer; front features in another, drawn later.
    Each feature is (ground_y, kind, args). Both lists are composed back to front by ground_y (R1)."""
    def draw(sel):
        def fn(cv, t):
            items = []
            for gy, kind, args in feats:
                if sel(gy):
                    f = {"crater": crater, "rock": rock}[kind]
                    items.append((gy, (lambda f=f, a=args: f(cv, *a))))
            sprites.draw_by_ground(items)
        return fn
    sc.layer(name + "_back", draw(lambda gy: gy <= split_y), depth=1.0)
    return draw(lambda gy: gy > split_y)


def fore(sc, sides=("left", "right"), lift=0):
    """Foreground boulders in the bottom corners, close to the lens (depth 1.3): a dark silhouette frame.
    lift raises them (px) for shots whose camera crops the bottom edge."""
    def draw(cv, t):
        _fore(cv, sides, lift)
    sc.layer("fore", draw, depth=1.3)
    sc.kind("foreground boulder")


def _fore(cv, sides, lift):
    if True:
        if "left" in sides:
            cv.poly([(-48, 490), (-48, 418 - lift), (-14, 410 - lift), (20, 416 - lift), (48, 432 - lift * 0.6), (70, 454), (84, 490)], "slate1")
            cv.line([(-14, 411 - lift), (20, 417 - lift), (48, 433 - lift * 0.6)], "grey0", 1)
        if "right" in sides:
            cv.poly([(318, 490), (318, 424 - lift), (288, 418 - lift), (258, 424 - lift), (230, 444 - lift * 0.6), (212, 470), (206, 490)], "slate1")
            cv.line([(258, 425 - lift), (288, 419 - lift)], "grey0", 1)


def _common(sc, key="low sun on the upper left"):
    sc.lights(key=key, rim="earthshine edge on the shaded right side", practicals=["sunlit visor glint"])
    sc.kind("black sky", "stars", "horizon rim", "regolith", "crater", "rock", "astronaut", "cast shadow", "earth",
            "footprints")
    sc.secondary("visor glint", "breathing bob")


# ---------------------------------------------------------------- modes
def build_hook(sc):
    P = sc.P
    hy, gy, ax, S = 196, 400, 118, 2
    sc.calm_y = hy - 12                      # rows above are calm black sky (camera caption-safe rule)
    E = (206, 142)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=9, tag="r1"), depth=0.4)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g1"), depth=1.0)
    feats = [(232, "crater", (60, 228, 22, 4)), (262, "crater", (190, 256, 30, 7)), (300, "rock", (30, 300, 14, 8)),
             (338, "crater", (232, 326, 26, 10)), (318, "rock", (176, 318, 10, 6)), (452, "rock", (8, 452, 30, 18))]
    front = scenery(sc, hy, feats, gy)
    sc.layer("prints", lambda cv, t: footprints(cv, [(20 + 18 * k, gy + 6 - (k % 2) * 4) for k in range(5)]), depth=1.0)

    v, g = P("v_suit"), P("g")
    period = 2 * v / g + 0.9
    ppm = PPM * S

    def hop(t):
        c = P("clock", t)
        if c < 0:
            return jump(c, v, g)
        return jump(c % period - 0.3, v, g)

    def actor(cv, t):
        alt, vy, pose = hop(t)
        astro_at(cv, sc, pose, ax, gy, alt * ppm, S)
        c = P("clock", t)
        if c > 0:
            k = c % period - 0.3
            dust(cv, (k if k >= 0 else k + period) - 2 * v / g, ax, gy, g, scale=S, n=12)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc)
    sc.light((ax + 8, gy - 112), 10, "gold", 0.35, flicker=0.05)
    sc.anchor("astro", (ax, gy - 64))
    sc.anchor("feet", (ax, gy))
    sc.anchor("earth", E, depth=0.0)
    sc.anchor("subject", (ax + 10, gy - 70))
    sc.anchor("track", (ax + 10, gy - 70))                # the track camera follows the subject in this mode
    sc.anchor("finale", (ax + 30, gy - 90))
    sc.subject(lambda t: (ax - 26, gy - 130, ax + 28, gy + 2))
    sc.inside("astronaut", lambda t: (ax - 26, gy - 130, ax + 28, gy + 2), (0, hy, 270, 480))
    _common(sc)


def _moon_ground_lane(cv, sc, x0, x1, hy, tag):
    for xx in range(x0, x1):                              # far crater rim on the lane horizon, lit on its sunward face
        hh = int(5 + 3 * math.sin(xx / 11.0) + 2 * math.sin(xx / 4.1))
        cv.rect(xx, hy - hh, 1, hh, "grey1")
        if math.cos(xx / 11.0) > 0.2:
            cv.rect(xx, hy - hh, 1, max(1, hh // 2), "grey3")
    cv.rect(x0, hy, x1 - x0, 528 - hy, "grey2")
    cv.rect(x0, hy, x1 - x0, 2, "grey3")
    mottle(cv, sc, hy + 2, x0, x1, ("grey1", "grey3"), tag)


def _earth_ground_lane(cv, sc, x0, x1, hy, tag):
    cv.rect(x0, hy, x1 - x0, 528 - hy, "green1")
    cv.rect(x0, hy, x1 - x0, 3, "green2")
    mottle(cv, sc, hy + 3, x0, x1, ("green0", "green2"), tag)


def lanes_bg(sc, hy, left, right):
    """Two lanes: skies, clouds and grounds on the main plane, near tufts or pebbles in front (depth 1.2)."""
    lanes = ((-48, 134, left, "l"), (136, 318, right, "r"))

    def sky(cv, t):
        for (x0, x1, kind, tg) in lanes:
            if kind == "moon":
                cv.rect(x0, -48, x1 - x0, hy + 48, SKY)
            else:
                cv.rect(x0, -48, x1 - x0, hy + 48, "sky")
                cv.rect(x0, hy - 26, x1 - x0, 26, "blue1")
                from psl import props

                for xx in range(x0, x1):                   # a far green hill line on the Earth horizon
                    hh = int(9 + 6 * math.sin(xx / 17.0) + 3 * math.sin(xx / 5.3))
                    cv.rect(xx, hy - hh, 1, hh, "green0")
        cv.rect(-48, -48, 366, 158, SKY)                   # one calm header band under the caption, both lanes

    def gnd(cv, t):
        for (x0, x1, kind, tg) in lanes:
            (_moon_ground_lane if kind == "moon" else _earth_ground_lane)(cv, sc, x0, x1, hy, "lane" + tg)

    def near(cv, t):
        rng = sc.rng("near")
        for (x0, x1, kind, tg) in lanes:                   # a low rubble or turf bank along the bottom edge
            xs = list(range(max(x0, -48), min(x1, 318) + 1, 6))
            top = [(x, 430 + int(10 * abs(math.sin(x * 0.37 + len(tg))))) for x in xs]
            cv.poly(top + [(xs[-1], 490), (xs[0], 490)], "slate1" if kind == "moon" else "green0")
            for k in range(7):
                x = max(x0, 0) + 6 + rng.random() * (min(x1, 270) - max(x0, 0) - 12)
                y = 446 + rng.random() * 30
                if kind == "moon":
                    cv.ellipse(x, y, 3, 2, "grey1")
                    cv.rect(x - 2, y - 2, 2, 1, "grey3")
                else:
                    cv.line([(x, y), (x - 1, y - 5)], "green2", 1)
                    cv.line([(x + 2, y), (x + 3, y - 4)], "green0", 1)
        cv.rect(134, 110, 2, 466, "ink")
    sc.layer("lane_skies", sky, depth=1.0)              # same plane as the grounds and divider: no parallax across it

    def clouds(cv, t):                                   # Earth-lane clouds drifting slowly to the right
        from psl import props
        for (x0, x1, kind, tg) in lanes:
            if kind != "earth":
                continue
            lx, w = max(x0, 0), min(x1, 270) - max(x0, 0)
            for k, (cx_, cy_, w_) in enumerate(((70, hy - 44, 34), (8, hy - 36, 26), (40, hy - 62, 20))):
                x = lx + (cx_ + t * (5 + 2 * k)) % (w + 40) - 30
                props.cloud(cv, x, cy_, w_, w_ * 0.35, "white", "grey4", "blue1")
            arr = cv.get()                               # clip to the Earth lane: no cloud crosses the divider
            c0, c1 = lx + cv.ox, lx + w + cv.ox
            arr[:, :max(0, c0), 3] = 0
            arr[:, c1:, 3] = 0
            cv.set(arr)
    sc.layer("clouds", clouds, depth=1.0, static=False)
    sc.secondary("clouds drifting")
    sc.layer("lanes", gnd, depth=1.0)
    return near


def arrow(cv, x0, y0, x1, y1, col="amber", w=4):
    """Flat arrow with a 2 px dark edge."""
    L = math.hypot(x1 - x0, y1 - y0)
    if L < 0.5:
        return
    ux, uy = (x1 - x0) / L, (y1 - y0) / L
    hl = min(8.0, max(3.0, L * 0.5))
    bx, by = x1 - ux * hl, y1 - uy * hl
    nx, ny = -uy, ux
    head = [(x1, y1), (bx + nx * (w + 2), by + ny * (w + 2)), (bx - nx * (w + 2), by - ny * (w + 2))]
    if L > hl + 1:
        cv.line([(x0, y0), (bx, by)], "brown", w + 4)
    cv.poly(head, "brown", outline="brown")
    cv.poly([(x1 - ux * 2, y1 - uy * 2), (bx + nx * (w + 2) - ux * 0, by + ny * (w + 2)),
             (bx - nx * (w + 2), by - ny * (w + 2))], col)
    if L > hl + 1:
        cv.line([(x0, y0), (bx, by)], col, w)


def build_gravity(sc):
    P = sc.P
    hy = 296
    sc.calm_y = 138                      # rows above are calm black sky (camera caption-safe rule)
    near = lanes_bg(sc, hy, "moon", "earth")
    stars_l = sc.rng("st")
    def stars(cv, t):                    # a far star plane (depth 0.5), clipped to the Moon lane so no star crosses the divider
        cv.dots([(int(4 + stars_l.random() * 124), int(116 + stars_l.random() * 150)) for _ in range(18)], "grey3")
        arr = cv.get()
        arr[:, max(0, 132 + cv.ox):, 3] = 0
        cv.set(arr)
    sc.layer("stars_l", stars, depth=0.5)
    D = {"l": (67, 166, "moon"), "r": (203, 166, "earth")}

    def discs(cv, t):
        # true relative sizes: Earth's radius is 3.67 times the Moon's (S1: 6371.0 km vs 1737.4 km)
        x, y, _ = D["l"]
        r = 11
        cv.ellipse(x, y, r, r, "grey3")
        cv.ellipse(x + 1, y + 1, r - 1, r - 1, "grey2")
        cv.ellipse(x - 1, y - 1, r - 2, r - 2, "grey4")
        for (dx, dy, rr) in ((-4, -3, 2.5), (3, 2, 2), (-1, 5, 1.5)):
            cv.ellipse(x + dx, y + dy, rr, rr * 0.8, "grey1")
        cv.ellipse(x, y, r, r, None, outline="slate2")
        x, y, _ = D["r"]
        R = 40
        cv.ellipse(x, y, R, R, "teal")
        cv.ellipse(x - 1, y - 1, R - 2, R - 2, "sky")
        for (dx, dy, rx, ry) in ((-14, -8, 14, 10), (10, 14, 12, 8), (18, -18, 7, 5)):
            cv.ellipse(x + dx, y + dy, rx, ry, "green1")
            cv.ellipse(x + dx - 1, y + dy - 1, rx - 3, ry - 3, "green2")
        cv.rect(x - 22, y - 26, 16, 3, "white")
        cv.rect(x + 2, y + 2, 14, 3, "white")
        cv.ellipse(x, y, R, R, None, outline="indigo")
        cv.text("MOON", 67, 214, "cream1", align="center", scale=2)
        cv.text("EARTH", 203, 214, "cream1", align="center", scale=2)
    sc.layer("discs", discs, depth=1.0)
    top, H_M = 230, 2.0                     # balls start 2 m above the ground at hy (scale for this mode only)
    ppm = (hy - 6 - top) / H_M

    def ball_y(t, g):
        d = max(0.0, P("drop", t)) % 1.9             # both balls dropped again every 1.9 s
        return min(hy - 6.0, top + 0.5 * g * d * d * ppm)

    def balls(cv, t):
        a = _clamp(P("arrows", t))
        for (x, gname) in ((40, "g"), (176, "g_earth")):
            g = P(gname)
            y = ball_y(t, g)
            cv.ellipse(x + 1, hy + 1, 7, 2, "slate1" if gname == "g" else "deep")
            cv.ellipse(x, y, 5, 5, "rust")
            cv.ellipse(x - 1, y - 1, 3, 3, "orange")
            cv.px(x - 2, y - 2, "cream1")
            L = 12 * (g / P("g")) * a                       # 1.62 -> 12 px, 9.80 -> 73 px (ratio 6.05)
            ax = x + 52
            arrow(cv, ax, top, ax, top + L)
    sc.layer("balls", balls, depth=1.0, static=False)
    sc.layer("near", near, depth=1.2)
    sc.particles("motes", (0, 110, 130, 220), 8, vel=(0, 0), life=20, colors=("grey4",), sway=(0, 0), depth=0.0)
    sc.value("g_moon", lambda t: P("g"))
    sc.value("g_earth", lambda t: P("g_earth"))
    sc.anchor("ball_l", lambda t: (40, ball_y(t, P("g"))))
    sc.anchor("ball_r", lambda t: (176, ball_y(t, P("g_earth"))))
    sc.anchor("lane_l", (67, 260))
    sc.anchor("lane_r", (203, 260))
    sc.anchor("subject", (135, 260))
    sc.anchor("track", (135, 260))                # the track camera follows the subject in this mode
    sc.subject(lambda t: (163, 126, 243, 206), parts=lambda t: [(56, 155, 78, 177), (163, 126, 243, 206),
                                                                   (32, top - 8, 102, hy + 2), (168, top - 8, 238, hy + 2)])
    sc.inside("balls", lambda t: (34, top - 6, 182, hy), (0, 100, 270, hy + 1))
    sc.light((203, hy + 30), 30, "cream0", 0.12)
    sc.lights(key="sun from the upper left on both discs", rim="thin limb edge on each disc", practicals=["ball highlight"])
    sc.kind("lane sky", "moon disc", "earth disc", "ball", "pull arrow", "regolith", "grass", "ball shadow", "lane titles")
    sc.secondary("balls falling", "arrows growing")


def build_split(sc):
    P = sc.P
    hy, gy = 262, 408
    sc.calm_y = hy - 18                      # rows above are calm black sky (camera caption-safe rule)
    near = lanes_bg(sc, hy, "earth", "moon")
    sc.layer("ridge", lambda cv, t: [cv.rect(136, hy - 1, 182, 1, "grey3")], depth=1.0)
    sc.layer("earth_disc", lambda cv, t: earth(cv, 238, 132), depth=0.0)
    sc.particles("stars", (138, 108, 130, 140), 12, vel=(0, 0), life=90, colors=STAR_COLS, sway=(0, 0), depth=0.0, spread_life=0.1)
    sc.layer("decor", lambda cv, t: (crater(cv, 230, 300, 18, 4), rock(cv, 150, 330, 9, 5), footprints(cv, [(176, gy + 5), (188, gy + 3)])), depth=1.0)
    XL, XR = 62, 214
    v0, g, ge = P("v0"), P("g"), P("g_earth")

    EP = 1.25                                  # the Earth lane repeats its 0.64 s jump every 1.25 s

    def ce(t):
        c = P("clock_e", t)
        return c if c < 0 else c % EP - 0.3

    def state(t, gg):
        return jump(ce(t) if gg == ge else P("clock", t), v0, gg)

    def actor(cv, t):
        for x, gg in ((XL, ge), (XR, g)):
            c = ce(t) if gg == ge else P("clock", t)
            # ghost arc: a dot every 0.25 s along the path already flown
            T = 2 * v0 / gg
            k = 0.0
            while k <= min(c, T) + 1e-9:
                a = v0 * k - 0.5 * gg * k * k
                cv.rect(x + 9, gy - 34 - a * PPM, 2, 2, "amber")
                k += 0.25
            alt, vy, pose = state(t, gg)
            if gg == g and c > T + 1.0:                   # small suited hops after the big landing
                vs = P("v_suit")
                k = (c - T - 1.0) % (2 * vs / g + 0.9) - 0.3
                alt, vy, pose = jump(k, vs, g)
            if gg == ge:                                  # Earth lane: a soft contact shadow, no low lunar sun
                w = max(3, 9 - alt * PPM * 0.2)
                cv.ellipse(x + 2, gy + 1, w + 2, 2, "deep")
            astro_at(cv, sc, pose, x, gy, alt * PPM, 1, shadow=gg != ge, clip=(136, 270))
            if gg == g:
                dust(cv, c - T, x, gy, g)
    def pole(cv, t):                                     # a 3 m measuring pole beside the Moon jumper, ticks every 1 m
        H = v0 * v0 / (2 * g) * PPM
        px_ = XR - 50
        cv.rect(px_ - 1, gy - H, 3, H, "slate1")
        cv.rect(px_, gy - H, 1, H, "cream0")
        for m in range(0, 4):
            y = gy - min(m * PPM, H)
            cv.rect(px_ - 4, y, 9, 2, "amber" if m == 3 else "cream0")
        cv.text("3 M", px_ - 14, gy - H - 16, "amber", outline="ink", scale=2)
    sc.layer("pole", pole, depth=1.0)
    sc.kind("height pole")
    sc.layer("jumpers", actor, depth=1.0, static=False)
    sc.layer("near", near, depth=1.2)

    def timers(cv, t):                                   # one air timer per lane, in a solid box inside its lane
        for (x0, name, val, fmt) in ((22, "EARTH", air_time(ce(t) if ce(t) >= 0 else ce(t) + EP, v0, ge), "{:.2f} S"),
                                     (158, "MOON", air_time(P("clock", t), v0, g), "{:.1f} S")):
            cv.rect(x0, 150, 90, 30, "ink")
            cv.frame(x0, 150, 90, 30, "amber")
            cv.text(name, x0 + 45, 153, "cream1", outline=None, align="center", scale=2)
            cv.text(fmt.format(val), x0 + 45, 166, "amber", outline=None, align="center", scale=2)
    sc.layer("timers", timers, depth=1.0, static=False)
    sc.kind("air timer")

    def chip(cv, t):                                     # solid MODEL chip in the bottom safe zone (R6)
        cv.rect(22, 420, 226, 18, "ink")
        cv.frame(22, 420, 226, 18, "amber")
        cv.text("MODEL, ASSUMES 0.5 M", 135, 424, "cream1", outline=None, align="center", scale=2)
    sc.layer("model_chip", chip, depth=1.2)
    sc.light((XR + 6, gy - 58), 8, "gold", 0.3, flicker=0.05)
    sc.value("air_e", lambda t: air_time(ce(t) if ce(t) >= 0 else ce(t) + EP, v0, ge))
    sc.value("air_m", lambda t: air_time(P("clock", t), v0, g))
    sc.value("h_e", lambda t: v0 * v0 / (2 * ge))
    sc.value("h_m", lambda t: v0 * v0 / (2 * g))
    am = lambda t: state(t, g)[0] * PPM
    sc.anchor("track", lambda t: (135, gy - 60 - am(t) * 0.6))
    sc.anchor("lane_l", (XL, gy - 80))
    sc.anchor("lane_r", (XR, gy - 80))
    sc.anchor("timer_l", (XL, 128))
    sc.anchor("timer_r", (XR, 128))
    sc.anchor("apex", (XR, gy - 64 - v0 * v0 / (2 * g) * PPM))
    sc.anchor("ground", (XR, gy))
    sc.anchor("subject", lambda t: (XR, gy - 32 - am(t)))
    sc.size("moon jump height", v0 * v0 / (2 * g), v0 * v0 / (2 * g) * PPM)
    sc.size("earth jump height", v0 * v0 / (2 * ge), v0 * v0 / (2 * ge) * PPM)
    sc.subject(lambda t: (XL - 18, gy - 80 - state(t, ge)[0] * PPM, XR + 18, gy + 2),
               parts=lambda t: [(XL - 18, gy - 70 - state(t, ge)[0] * PPM, XL + 18, gy + 2 - state(t, ge)[0] * PPM),
                                (XR - 18, gy - 70 - am(t), XR + 18, gy + 2 - am(t))])
    sc.inside("jumpers", lambda t: (XL - 16, gy - 70 - am(t), XR + 16, gy + 1), (0, 100, 270, 430))
    sc.lights(key="low sun on the upper left in both lanes", rim="earthshine edge", practicals=["visor glint"])
    sc.kind("earth sky", "black sky", "grass", "regolith", "astronaut", "ghost arc", "cast shadow", "earth", "crater", "rock")
    sc.secondary("dust on landing", "ghost dots")


def build_suit(sc):
    P = sc.P
    hy, gy, ax, S = 214, 404, 120, 2
    sc.calm_y = hy - 14                      # rows above are calm black sky (camera caption-safe rule)
    E = (214, 140)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=12, tag="r4"), depth=0.5)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g4"), depth=1.0)
    feats = [(250, "crater", (40, 246, 26, 5)), (300, "rock", (200, 300, 16, 9)), (330, "crater", (60, 322, 28, 8)),
             (466, "crater", (210, 456, 34, 10))]
    front = scenery(sc, hy, feats, gy)
    sc.layer("prints", lambda cv, t: footprints(cv, [(70 + 14 * k, gy + 8 - (k % 2) * 4) for k in range(3)]), depth=1.0)
    v, g = P("v_suit"), P("g")
    period = 2 * v / g + 0.9
    ppm = PPM * S

    def hop(t):
        c = P("clock", t)
        if c < 0:
            return jump(c, v, g)
        k = c % period - 0.5
        return jump(k, v, g)

    def actor(cv, t):
        alt, vy, pose = hop(t)
        astro_at(cv, sc, pose, ax, gy, alt * ppm, S)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc, lift=40)
    sc.light((ax + 8, gy - 112), 10, "gold", 0.35, flicker=0.05)
    H = v * v / (2 * g)
    sc.value("hop_m", lambda t: H)
    sc.size("suited hop", H, H * ppm)
    sc.anchor("apex", (ax + 40, gy - H * ppm))
    sc.anchor("ground", (ax + 40, gy))
    sc.anchor("pack", (ax - 16, gy - 90))
    sc.anchor("astro", lambda t: (ax, gy - 64 - hop(t)[0] * ppm))
    sc.anchor("subject", lambda t: (ax, gy - 64 - hop(t)[0] * ppm))
    sc.subject(lambda t: (ax - 28, gy - 132 - hop(t)[0] * ppm, ax + 28, gy + 2 - hop(t)[0] * ppm))
    sc.inside("astronaut", lambda t: (ax - 28, gy - 132 - hop(t)[0] * ppm, ax + 28, gy + 1), (0, hy, 270, 480))
    _common(sc)
    sc.secondary("small hops")


def build_arc(sc):
    P = sc.P
    hy, gy, x0 = 222, 404, 66
    sc.calm_y = hy - 10                      # rows above are calm black sky (camera caption-safe rule)
    E = (232, 178)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=8, tag="r5"), depth=0.5)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g5"), depth=1.0)
    feats = [(244, "crater", (190, 240, 30, 5)), (270, "rock", (20, 270, 12, 7)), (300, "crater", (120, 292, 20, 6)),
             (460, "crater", (60, 452, 30, 9)), (470, "rock", (226, 470, 30, 14))]
    front = scenery(sc, hy, feats, gy)
    sc.layer("prints", lambda cv, t: footprints(cv, [(14 + 14 * k, gy + 6 - (k % 2) * 4) for k in range(4)]), depth=1.0)
    vtot, g, vx = P("v0"), P("g"), P("vx")
    v0 = math.sqrt(vtot * vtot - vx * vx)          # vertical part, so the launch speed is v0 in total
    T = 2 * v0 / g

    def pos(c):
        cc = _clamp(c, 0, T)
        return x0 + vx * cc * PPM, (v0 * cc - 0.5 * g * cc * cc) * PPM

    def actor(cv, t):
        c = P("clock", t)
        k = 0.0
        while k <= T + 1e-9:                                   # full dotted path, dim ahead, bright behind
            x, a = pos(k)
            cv.rect(x - 3, gy - 37 - a, 6, 6, "brown")
            cv.rect(x - 2, gy - 36 - a, 4, 4, "amber" if k <= c else "slate2")
            k += 0.5
        x, a = pos(T)
        cv.rect(x - 3, gy - 37, 6, 6, "brown")
        cv.rect(x - 2, gy - 36, 4, 4, "amber" if c >= T else "slate2")
        x, _ = pos(c)
        vs = P("v_suit")
        per = 2 * vs / g + 0.9
        if c > T + 1.0:                                # small suited hops once the speed readout has gone
            k = (c - T - 1.0) % per - 0.3
            alt, vy, pose = jump(k, vs, g)
        else:
            alt, vy, pose = jump(c, v0, g)
        astro_at(cv, sc, pose, x, gy, alt * PPM, 1)
        dust(cv, c - T, pos(T)[0], gy, g, n=18)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc, lift=30)
    sc.light((x0 + 10, gy - 60), 8, "gold", 0.3, flicker=0.05)

    def speed(t):
        c = P("clock", t)
        if c < 0:
            return 0.0
        if c > T:
            return vtot                                # holds the landing speed after touchdown
        return math.hypot(vx, v0 - g * c)
    sc.value("speed_ms", speed)
    xl = pos(T)[0]
    sc.anchor("ground", (xl, gy))
    sc.anchor("apex", (pos(T / 2)[0], gy - 64 - pos(T / 2)[1]))
    sc.anchor("astro", lambda t: (pos(P("clock", t))[0], gy - 34 - jump(P("clock", t), v0, g)[0] * PPM))
    sc.anchor("subject", ((x0 + xl) / 2, gy - 90))
    sc.size("jump height", v0 * v0 / (2 * g), v0 * v0 / (2 * g) * PPM)
    sc.subject(lambda t: (pos(P("clock", t))[0] - 18, gy - 66 - jump(P("clock", t), v0, g)[0] * PPM,
                          pos(P("clock", t))[0] + 18, gy + 2 - jump(P("clock", t), v0, g)[0] * PPM))
    sc.inside("astronaut", lambda t: (pos(P("clock", t))[0] - 16, gy - 66 - jump(P("clock", t), v0, g)[0] * PPM,
                                      pos(P("clock", t))[0] + 16, gy + 1), (0, hy, 270, 480))
    _common(sc)
    sc.secondary("dust grains on parabolas")


def build_apex(sc):
    P = sc.P
    hy, gy, ax = 250, 420, 104
    sc.calm_y = hy - 18                      # rows above are calm black sky (camera caption-safe rule)
    E = (196, 205)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=16, tag="r6"), depth=0.5)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g6"), depth=1.0)
    feats = [(290, "crater", (210, 286, 30, 6)), (340, "rock", (30, 340, 14, 7)), (470, "rock", (200, 470, 40, 22))]
    front = scenery(sc, hy, feats, gy)
    v0, g = P("v0"), P("g")

    def st(t):
        return jump(P("clock", t), v0, g)

    def actor(cv, t):
        alt, vy, pose = st(t)
        c, T, vs = P("clock", t), 2 * v0 / g, P("v_suit")
        if c > T + 0.8:
            alt, vy, pose = jump((c - T - 0.8) % (2 * vs / g + 0.9) - 0.3, vs, g)
        astro_at(cv, sc, pose, ax, gy, alt * PPM, 1)
        dust(cv, P("clock", t) - 2 * v0 / g, ax, gy, g)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc)
    sc.light((ax + 6, gy - 60), 8, "gold", 0.3, flicker=0.05)
    sc.anchor("earth", E, depth=0.0)
    sc.anchor("astro", lambda t: (ax, gy - 34 - st(t)[0] * PPM))
    sc.anchor("track", lambda t: ((ax + E[0]) / 2, 0.3 * (gy - 34 - st(t)[0] * PPM) + 0.7 * 260))
    sc.anchor("subject", lambda t: (ax, gy - 34 - st(t)[0] * PPM))
    sc.subject(lambda t: (ax - 18, gy - 68 - st(t)[0] * PPM, ax + 18, gy + 2 - st(t)[0] * PPM))
    sc.inside("astronaut", lambda t: (ax - 16, gy - 68 - st(t)[0] * PPM, ax + 16, gy + 1), (0, 100, 270, 480))
    _common(sc)


def build_pull(sc):
    P = sc.P
    hy, gy, ax, S = 236, 404, 178, 2
    sc.calm_y = hy - 12                      # rows above are calm black sky (camera caption-safe rule)
    E = (52, 150)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=10, tag="r7"), depth=0.5)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g7"), depth=1.0)
    feats = [(262, "crater", (60, 258, 30, 6)), (300, "rock", (230, 300, 12, 7)), (340, "crater", (50, 330, 22, 8))]
    front = scenery(sc, hy, feats, gy)
    C = (ax + 2, gy - 70)
    L = 112.0

    vs, g = P("v_suit"), P("g")
    per = 2 * vs / g + 1.2

    def actor(cv, t):
        alt, vy, pose = jump(t % per - 0.3, vs, g)    # small hops: both pulls act the whole time
        lift = alt * PPM * S
        astro_at(cv, sc, pose, ax, gy, lift, S)
        C = (ax + 2, gy - 70 - lift)
        a = _clamp(P("arrows", t))
        # dotted guide toward Earth, then the Earth arrow at its true share of the long arrow, never under 2 px
        dx, dy = E[0] - C[0], E[1] - C[1]
        d = math.hypot(dx, dy)
        for k in range(10, int(d) - 12, 6):
            cv.rect(C[0] + dx * k / d, C[1] + dy * k / d, 2, 2, "cream1")
        le = max(2.0, L * P("g_far") / P("g")) * a
        arrow(cv, C[0], C[1], C[0] + dx / d * le, C[1] + dy / d * le, w=2)
        arrow(cv, C[0], C[1], C[0], C[1] + L * a)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc, lift=16)
    sc.light((ax + 8, gy - 112), 10, "gold", 0.35, flicker=0.05)
    sc.anchor("arrow_down", (C[0], C[1] + L))
    sc.anchor("arrow_earth", (C[0] + 6, C[1] - 6))
    sc.anchor("earth", E, depth=0.0)
    sc.anchor("astro", C)
    sc.anchor("subject", (ax, gy - 66))
    sc.subject(lambda t: (ax - 28, gy - 132, ax + 28, gy + 2))
    sc.inside("astronaut", lambda t: (ax - 28, gy - 132, ax + 28, gy + 1), (0, hy, 270, 480))
    _common(sc)
    sc.secondary("arrows growing")


def build_escape(sc):
    P = sc.P
    hy, gy = 236, 412
    sc.calm_y = hy - 12                      # rows above are calm black sky (camera caption-safe rule)
    E = (90, 196)
    sc.layer("sky", lambda cv, t: cv.rect(-48, -48, 366, hy + 48, SKY), depth=0.0)
    stars(sc, hy)
    sc.layer("earth", lambda cv, t: earth(cv, *E), depth=0.0)
    sc.layer("ridge", lambda cv, t: ridge(cv, sc, hy, amp=9, tag="r8"), depth=0.5)
    sc.layer("regolith", lambda cv, t: ground(cv, sc, hy, tag="g8"), depth=1.0)
    feats = [(262, "crater", (120, 258, 26, 5)), (290, "rock", (14, 290, 12, 7)), (470, "crater", (60, 460, 34, 9))]
    front = scenery(sc, hy, feats, gy)
    BX_J, BX_E, TOP = 118, 200, 112
    px_per = (gy - TOP) / P("v_escape")
    v0, g = P("v0"), P("g")
    ax = 56

    def bars(cv, t):
        f = _clamp(P("fill", t))
        h = int(round((gy - TOP) * f))
        for y in range(TOP, int(gy), 6):                                  # empty track: a dashed outline of the full scale
            cv.rect(BX_E - 22, y, 2, 3, "grey4")
            cv.rect(BX_E + 20, y, 2, 3, "grey4")
        cv.rect(BX_E - 22, TOP - 2, 44, 2, "grey4")
        cv.rect(BX_E - 20, gy - h, 40, h, "blue1")
        cv.rect(BX_E - 20, gy - h, 4, h, "white")
        cv.rect(BX_E + 14, gy - h, 6, h, "blue0")
        off = int(t * 48) % 10                                           # chevrons climbing the filled bar
        for y in range(int(gy) - off, int(gy - h) + 4, -10):
            cv.line([(BX_E - 16, y), (BX_E, y - 5), (BX_E + 12, y)], "white", 2)
        for k in range(0, 2400, 500):                                    # scale ticks every 500 m/s
            y = gy - k * px_per
            cv.rect(BX_E + 24, y, 6, 2, "grey4")
        pv = P("pointer", t)
        if pv >= 0:                                                      # marker sliding down the scale to 3.1 m/s
            sp = P("v_escape") + (v0 - P("v_escape")) * _clamp(pv)
            y = gy - sp * px_per
            cv.rect(BX_E + 30, y - 7, 26, 14, "brown")
            cv.poly([(BX_E + 24, y), (BX_E + 31, y - 6), (BX_E + 31, y + 6)], "amber")
            cv.rect(BX_E + 31, y - 5, 23, 10, "amber")
        j = _clamp(P("jumpbar", t))
        if j > 0:
            hj = max(1, int(round(v0 * px_per)))                         # 0.42 px rounds to 1 px
            cv.rect(BX_J - 20, gy - 1, 40, 1, "slate1")
            cv.rect(BX_J - 20, gy - hj, 40, hj, "amber")
    sc.layer("bars", bars, depth=1.0, static=False)

    vs = P("v_suit")
    per = 2 * vs / g + 0.9

    def actor(cv, t):
        c = P("clock", t)
        T = 2 * v0 / g
        if c < -0.6 or c > T + 1.0:                    # small suited hops before the big jump and after landing
            k = (t if c < 0 else c - T - 1.0) % per - 0.3
            alt, vy, pose = jump(k, vs, g)
            astro_at(cv, sc, pose, ax, gy, alt * PPM, 1)
            dust(cv, (k if k >= 0 else k + per) - 2 * vs / g, ax, gy, g, n=8)
            return
        alt, vy, pose = jump(c, v0, g)
        astro_at(cv, sc, pose, ax, gy, alt * PPM, 1)
        dust(cv, c - 2 * v0 / g, ax, gy, g, n=18)
    sc.layer("astronaut", actor, depth=1.0, static=False)
    sc.layer("front", front, depth=1.0)
    fore(sc)
    sc.light((ax + 6, gy - 60), 8, "gold", 0.3, flicker=0.05)
    sc.value("fill_ms", lambda t: P("v_escape") * _clamp(P("fill", t)))
    sc.value("jump_ms", lambda t: v0)
    sc.anchor("bar_escape", lambda t: (BX_E, gy - (gy - TOP) * _clamp(P("fill", t))))
    sc.anchor("bar_jump", (BX_J, gy - 2))
    sc.anchor("earth", E, depth=0.0)
    sc.anchor("astro", lambda t: (ax, gy - 34 - jump(P("clock", t), v0, g)[0] * PPM))
    sc.anchor("finale", (ax + 2, gy - 112))
    sc.anchor("subject", (135, 300))
    st = lambda t: jump(P("clock", t), v0, g)[0] * PPM
    sc.subject(lambda t: (ax - 16, gy - 66 - st(t), ax + 16, gy + 2 - st(t)),
               parts=lambda t: [(ax - 18, gy - 68 - st(t), ax + 18, gy + 2 - st(t)), (BX_E - 22, TOP, BX_E + 22, gy)])
    sc.inside("astronaut", lambda t: (ax - 16, gy - 68 - st(t), ax + 16, gy + 1), (0, 100, 270, 480))
    _common(sc)
    sc.kind("speed bar", "scale ticks")
    sc.secondary("escape bar filling")


MODES = {"hook": build_hook, "gravity": build_gravity, "split": build_split, "suit": build_suit, "arc": build_arc,
         "apex": build_apex, "pull": build_pull, "escape": build_escape}


def build(sc):
    MODES[sc.P("mode")](sc)


def asset_strip(cv, pal, x, base):
    """Hero assets other than the figure, for the Phase 0 sheet: crater, rock, footprints, Earth, dust, arrow."""
    cv.rect(x, base - 40, 150, 60, "grey2")
    crater(cv, x + 26, base - 8, 22, 7)
    rock(cv, x + 58, base + 4, 18, 12)
    footprints(cv, [(x + 100, base + 10), (x + 112, base + 6)])
    cv.rect(x, 4, 150, 50, "ink")
    earth(cv, x + 20, 26)
    for k, tt in enumerate((0.1, 0.3, 0.6)):
        cv.rect(x + 48 + k * 30, 46, 26, 1, "grey2")
        dust(cv, tt, x + 60 + k * 30, 46, n=14)
    arrow(cv, x + 140, 10, x + 140, 48)
