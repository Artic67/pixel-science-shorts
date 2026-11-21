"""Elephant herd: a mass comparison told with one elephant sprite, in the hook's dusk depth language."""
import math

import numpy as np

from psl import props
from psl.ease import EASES

NAME = "bk_elephant_herd"
DOC = ("Mass as elephants. Mode herd: a herd walks along the lit ground in three parallax lanes under the dusk sky, "
       "each animal is marked as it is counted, then the camera cranes up (lift) and the counted animals become the "
       "front row of a 10 by 10 grid of the same sprite that fills while the count runs on. Mode rows: horizontal rows, "
       "each a cumulus drawn at its water density beside a block of elephant sprites (10 per line).")
PARAMS = {
    "mode": ("herd", "herd or rows"),
    "tod": ("dusk", "sky: dusk, dawn or day"),
    "count": (10.0, "herd: animals counted so far, 0..100 (animatable); 1..10 mark the walking herd, 11..100 fill the grid"),
    "lift": (0.0, "herd: 0 eye level beside the herd, 1 craned up over the 10 by 10 grid (animatable)"),
    "mass_kg": (5000.0, "mass one sprite stands for (the value counter is count x mass)"),
    "shoulder_px": (36, "herd: shoulder height of a near-lane elephant in px (sets the scene's px per metre)"),
    "shoulder_m": (2.8, "shoulder height the sprite is drawn at, metres"),
    "grid_px": (14, "shoulder height of a grid elephant in px"),
    "walk_px_s": (14.0, "herd: near-lane walking speed in px/s (far lanes slower by size)"),
    "sun": (0.5, "sun glow strength (animatable)"),
    "rows": ([{"lwc": 0.5, "count": 100}, {"lwc": 0.2, "count": 40}],
             "rows: list of {lwc (g per m3, sets the cloud density), count (elephants in the block)}; 1 or 2 rows"),
    "rows_shown": (2.0, "rows: rows on screen, 0..2 (animatable); each row draws in over its first 0.4"),
    "fill": (2.0, "rows: elephant blocks filled, 0..2 (animatable); row i holds clamp(fill - i, 0, 1) of its count"),
    "row_px": (10, "rows: shoulder height of a block elephant in px"),
}
CAMERAS = {
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -10, "y": -30, "zoom": 1.0}, "to": {"x": 10, "y": -30, "zoom": 1.0}, "ease": "linear"}],
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -24, "zoom": 1.0}, "to": {"x": 6, "y": -20, "zoom": 1.08}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -20, "y": -30, "zoom": 1.04}, "to": {"x": 20, "y": -30, "zoom": 1.04}, "ease": "inout"}],
}
ANCHORS = ["subject", "lead", "herd_top", "grid_top", "row0", "row1", "count_at", "row0_label", "row1_label"]
VALUES = ["kg", "animals"]
HZ0, HZ1 = 300, 172                 # horizon row at eye level and craned up
LANES = [   # feet row at lift 0, shoulder share of shoulder_px, depth, number of animals, spacing in shoulders
    (338, 0.62, 0.8, 4, 2.2),
    (366, 0.78, 0.9, 3, 2.3),
    (402, 1.00, 1.0, 3, 2.35),
]
GRID_X0, GRID_DX, GRID_Y0, GRID_DY = 26, 24, 224, 17
ROW_FEET = (323, 395)               # rows mode: feet row of the bottom line of each elephant block


def _clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def build(sc):
    P = sc.P
    tod = P("tod")
    mode = P("mode")
    sc.calm_y = 100
    sc.lights(key="low Sun at the upper right", rim="gold rim on the top and right edges of every elephant and on the cumulus crown",
              practicals=["Sun disc", "farmhouse window"])
    ease = EASES["inout"]
    lift = (lambda t: ease(_clamp(float(P("lift", t))))) if mode == "herd" else (lambda t: 0.0)
    hz0 = HZ0 if mode == "herd" else HZ1          # rows: the craned-up view s4 ends on, rows stand on the plain

    def hz(t):
        return hz0 + (HZ1 - hz0) * lift(t)

    cache = {}

    def riding(name, draw):
        """A background layer that rides on the horizon: drawn once per whole-pixel horizon shift, then reused."""
        def fn(cv, t):
            dy = int(round(hz(t) - hz0))
            key = (name, dy)
            if key not in cache:
                c2 = sc.canvas()
                draw(c2, dy)
                cache[key] = np.array(c2.im)
            cv.set(cache[key].copy())
        return fn

    still = mode != "herd" or "lift" not in sc.tracks

    def add(name, draw, depth, drift=(0.0, 0.0)):
        if still:
            sc.layer(name, lambda cv, t: draw(cv, 0), depth=depth, drift=drift)
        else:
            sc.layer(name, riding(name, draw), depth=depth, static=False, drift=drift)

    tones = props.SKY_TONES[tod]

    def flat(dy):                      # craned up, the far ranges flatten (seen from higher) and stay out of the caption rows
        return 1.0 - 0.62 * (HZ0 - (hz0 + dy)) / (HZ0 - HZ1)
    add("sky", lambda cv, dy: props.sky(cv, tod, -48, HZ0 + 22), 0.0)   # the hook's gradient span; the plain covers its foot
    sun_at = (214, 150)
    add("sun", lambda cv, dy: (cv.ellipse(sun_at[0], sun_at[1] + dy * 0.3, 13, 13, "gold"),
                               cv.ellipse(sun_at[0], sun_at[1] + dy * 0.3, 10, 10, "cream1")), 0.03)
    sc.light(lambda t: (sun_at[0], sun_at[1] + (hz(t) - hz0) * 0.3), 110, "orange" if tod == "dusk" else "gold", 1.0, depth=0.03,
             gate=lambda t: float(P("sun", t)))
    add("haze_ridge", lambda cv, dy: props.haze_ridge(cv, hz0 + dy + 2, 130 * flat(dy), sc.seed % 911 + 5, tod), 0.1)
    add("mountains", lambda cv, dy: props.mountains(cv, hz0 + dy + 2, 104 * flat(dy), sc.seed % 977 + 2, tones[3], shade=tones[4],
                                                    snow="cream1", lit="cream0"), 0.2)
    add("clouds", lambda cv, dy: props.cloud_bank(cv, sc.rng("cl"), 160 + dy * 0.3, 190 + dy * 0.3, 3, tones[:3], 18, 40), 0.3, drift=(1.6, 0))
    if mode == "herd":
        cx0, cw = 128.0, 120.0
        add("cumulus", lambda cv, dy: props.cumulus(cv, cx0, 196 + dy * 0.25, cw, cw * 0.56, seed=41), 0.42, drift=(0.5, 0))
    sc.kind("sky gradient", "sun", "haze ridge", "mountain", "snow cap", "cloud", "cumulus")

    def hills(cv, dy):
        top = props.mountains(cv, hz0 + dy + 2, 30, sc.seed % 773 + 7, "green1", shade="green0", rough=0.6)
        r = sc.rng("ht")
        for _ in range(26):
            x = int(r.integers(-40, 300))
            y = top[min(len(top) - 1, x + cv.ox)] + r.integers(3, 12)
            if y < hz0 + dy - 2:
                props.tree(cv, x, y + 5, 7, kind="round")
        props.house(cv, 214, hz0 + dy, 16, 10, "cream0", "rust")        # far farmhouse with a lit window
        cv.rect(219, hz0 + dy - 6, 3, 3, "gold")
    add("hills", hills, 0.55)
    sc.light(lambda t: (220, hz(t) - 5), 10, "gold", 0.5, flicker=0.1, depth=0.55)
    sc.kind("hill", "tree", "farmhouse")

    def ground(cv, dy):
        """The lit plain: dusk light rakes across it from the right, grass tufts thin out with distance."""
        h0 = hz0 + dy
        cv.vgrad(-48, h0, cv.w, 532 - h0, [(0.0, "ochre"), (0.35, "tan"), (1.0, "brown")])
        cv.rect(-48, h0, cv.w, 2, "gold")
        rng = np.random.default_rng(23)
        for _ in range(420):
            u = rng.random() ** 1.6
            y = h0 + 3 + u * (530 - h0)
            x = rng.integers(-48, 320)
            ht = 1 + int(u * 4)
            col = ("green2", "ochre", "brown", "gold")[int(rng.integers(0, 4))]
            cv.line([(x, y), (x + (1 if rng.random() < 0.5 else -1), y - ht)], col)
        for k in range(4):                                     # long shadow bands of unseen trees, raked light
            y = h0 + 24 + k * 38
            props.dither_shadow(cv, 60 + k * 50, y, 70, 5, "brown", keep=("tan", "ochre"))
    add("ground", ground, 1.0)
    sc.kind("lit plain", "grass tuft")

    # label stubs pinned to the screen (depth 0): a counter or label placed with x, y just right of them keeps a 1 px leader
    sc.anchor("count_at", (75, 111), 0.0)
    sc.anchor("row0_label", (77, 185), 0.0)
    sc.anchor("row1_label", (77, 335), 0.0)
    if mode == "herd":
        _herd(sc, lift, hz)
    else:
        _rows(sc)

    sc.particles("dust", (0, 200, 270, 200), 24, vel=(5, -2), life=6, colors=("gold", "cream1"), sway=(3, 0.3), depth=0.9, twinkle=0.3)
    sc.layer("fore_bushes", lambda cv, t: props.corner_bushes(cv, t, ("left", "right"), top=414, k=0.85), depth=1.3)
    sc.kind("foreground bush")
    sc.vignette(0.1, "indigo")


def _herd(sc, lift, hz):
    P = sc.P
    S0 = float(P("shoulder_px"))
    G = int(P("grid_px"))
    v0 = float(P("walk_px_s"))
    mass = float(P("mass_kg"))
    animals = []                       # (lane, x0, S, feet0, depth)
    for li, (feet, share, depth, n, gap) in enumerate(LANES):
        S = S0 * share
        for k in range(n):
            x0 = (14, 30, 6)[li] + (n - 1 - k) * gap * S
            animals.append({"lane": li, "x0": x0, "S": S, "feet": feet, "depth": depth, "speed": v0 * share})
    # counting order: the leader of the procession first, near lane before far at equal x
    order = sorted(range(len(animals)), key=lambda i: -(animals[i]["x0"] + animals[i]["speed"] * 3) - 0.1 * animals[i]["lane"])
    rank = {i: r for r, i in enumerate(order)}

    def counted(t):
        return int(math.floor(_clamp(float(P("count", t)), 0, 100) + 1e-6))

    def walk_x(a, t):
        return a["x0"] + a["speed"] * t

    def phase(a, t):                   # feet do not slide: one cycle per 0.49 shoulder of travel
        return (a["speed"] * t / (0.49 * a["S"]) + a["x0"] * 0.013) % 1.0

    def cell(k):
        r, c = 9 - k // 10, k % 10
        return GRID_X0 + c * GRID_DX, GRID_Y0 + r * GRID_DY

    def herd_draw(cv, t):
        L = lift(t)
        dy = hz(t) - HZ0
        n_ct = counted(t)
        items = []
        for i, a in enumerate(animals):
            r = rank[i]
            x, feet, S = walk_x(a, t), a["feet"] + dy * (0.55 + 0.15 * a["lane"]), a["S"]
            if L > 0:                      # crane up: each counted animal flies to its front-row cell and shrinks
                gx, gy = cell(r)
                x, feet, S = x + (gx - x) * L, feet + (gy - feet) * L, S + (G - S) * L
            items.append((feet, x, S, a, r))
        for feet, x, S, a, r in sorted(items, key=lambda q: q[0]):
            props.dither_shadow(cv, x + S * 0.1, feet, S * 0.62, max(1.5, S * 0.07), "brown")
            props.elephant(cv, x, feet, S, phase(a, t))
            if r < n_ct and L < 0.6:       # counted mark: an amber chevron over the head
                hx, hy = x + S * 0.3, feet - S * 1.18 - 3
                cv.poly([(hx - 3, hy - 3), (hx + 3, hy - 3), (hx, hy)], "amber", outline="ink")
        if L > 0.02:                       # the grid fills behind the front row as the count runs on
            for k in range(10, 100):
                if k >= n_ct:
                    break
                gx, gy = cell(k)
                pop = _clamp((float(P("count", t)) - k) * 2.0)
                y_in = (1 - EASES["out"](pop)) * 6
                props.elephant(cv, gx, gy - y_in, G, (t * 0.8 + k * 0.137) % 1.0)
    sc.layer("herd", herd_draw, depth=1.0, static=False, twos=True)
    sc.kind("elephant", "elephant walk cycle", "count mark", "elephant shadow")
    sc.secondary("walk cycle", "ear flap", "trunk swing", "tail swing")
    sc.value("animals", lambda t: float(counted(t)))
    sc.value("kg", lambda t: counted(t) * mass)

    lead = animals[order[0]]
    sc.anchor("lead", lambda t: (walk_x(lead, t) + lead["S"] * 0.3, lead["feet"] - lead["S"] * 1.1))
    sc.anchor("herd_top", lambda t: (135 + 0 * t, LANES[0][0] - S0 * 0.62 * 1.1 + (hz(t) - HZ0) * lift(t)))
    sc.anchor("grid_top", (GRID_X0 + 4.5 * GRID_DX, GRID_Y0 - G * 1.2))

    def box(t):
        L = lift(t)
        top0, bot0 = LANES[0][0] - S0 * 0.62 * 1.15, LANES[-1][0] + 2
        top1, bot1 = GRID_Y0 - G * 1.15, GRID_Y0 + 9 * GRID_DY + 2
        return (14, top0 + (top1 - top0) * L, 256, bot0 + (bot1 - bot0) * L)
    sc.subject(box)
    sc.anchor("subject", lambda t: ((box(t)[0] + box(t)[2]) / 2, (box(t)[1] + box(t)[3]) / 2))
    for a in animals:
        sc.inside(f"elephant lane {a['lane']}", lambda t, a=a: (walk_x(a, t) - a["S"] * 0.7, a["feet"] - a["S"] * 1.1,
                                                                walk_x(a, t) + a["S"] * 0.9, a["feet"]),
                  (-80, HZ0 - 10, 360, 440))
    # real size: the near-lane sprite is drawn at shoulder_m, measured from its painted pixels
    shoulder, length = props.elephant_extent(sc.pal, S0)
    sc.size("elephant shoulder", float(P("shoulder_m")), S0, "main", drawn=shoulder)
    sc.size("grid elephant shoulder", float(P("shoulder_m")), G, "grid", drawn=props.elephant_extent(sc.pal, G)[0])
    sc.info["sim"] = "count x mass per elephant"
    if "count" in sc.tracks:
        for kt in sc.tracks["count"].times():
            sc.event(kt, "count step")


def _rows(sc):
    P = sc.P
    rows = list(P("rows"))[:2]
    S = int(P("row_px"))
    lwc_max = max(float(r["lwc"]) for r in rows)
    CW, CX = 80, 4                     # cloud width and left edge in each row
    BX, DX, DY = 96, 17, 13            # elephant block: first column centre, column step, line step

    def lines(i):
        return (int(rows[i]["count"]) + 9) // 10

    def block_top(i):
        return ROW_FEET[i] - (lines(i) - 1) * DY - int(S * 1.1) - 1

    def shown(i, t):
        return _clamp(float(P("rows_shown", t)) - i)

    def filled(i, t):
        return _clamp(float(P("fill", t)) - i)

    bayer = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]) / 16.0

    def row_draw(cv, t):
        for i, r in enumerate(rows):
            a = shown(i, t)
            if a <= 0:
                continue
            grow = EASES["out"](_clamp(a / 0.4))
            dens = float(r["lwc"]) / lwc_max
            feet = ROW_FEET[i]
            base = feet - 22                   # the cloud hovers beside its block, its shadow on the plain below
            props.dither_shadow(cv, CX + CW * 0.55, feet + 2, CW * 0.42 * grow + 1, 4, "brown", keep=("tan", "ochre", "brown"))
            # the cloud at this water density: one cumulus drawn through an ordered dither in proportion to the liquid
            # water it holds, with water drops speckled inside at the same share
            c2 = sc.canvas()
            props.cumulus(c2, CX + CW * (1 - grow) / 2, base, CW * grow, CW * 0.56 * grow, seed=41)
            arr = np.array(c2.im)
            yy, xx = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
            arr[bayer[yy % 4, xx % 4] >= dens, 3] = 0
            rng = np.random.default_rng(31 + i)
            solid = np.argwhere(arr[..., 3] > 0)
            if len(solid):
                for j in rng.choice(len(solid), int(len(solid) * 0.05 * dens), replace=False):
                    y_, x_ = solid[j]
                    arr[y_, x_, :3] = cv.pal.c("sky")[:3]
            c2.set(arr)
            cv.blit(c2, -cv.ox, -cv.oy)
            n = int(round(int(r["count"]) * filled(i, t)))
            if n:                              # one shadow band under the block
                props.dither_shadow(cv, BX + 4.5 * DX, feet + 1, 5.2 * DX, 3, "brown", keep=("tan", "ochre", "brown"))
            for ln in range(lines(i) - 1, -1, -1):          # back lines first; the bottom line fills first
                for c in range(10):
                    k = ln * 10 + c
                    if k >= n:
                        continue
                    props.elephant(cv, BX + c * DX, feet - ln * DY, S, (t * 0.8 + k * 0.137) % 1.0)
    sc.layer("rows", row_draw, depth=1.0, static=False, twos=True)
    sc.kind("elephant", "elephant walk cycle", "density cloud", "water speckle", "cloud shadow")
    sc.secondary("walk cycle", "ear flap", "rows drawing in")
    sc.value("animals", lambda t: sum(int(round(int(r["count"]) * filled(i, t))) for i, r in enumerate(rows)))
    sc.value("kg", lambda t: 0.0)
    for i in range(2):
        j = min(i, len(rows) - 1)
        sc.anchor(f"row{i}", (BX + 4.5 * DX, block_top(j)))
    for nm in ("lead", "herd_top", "grid_top"):
        sc.anchor(nm, (BX + 4.5 * DX, block_top(0)))

    def part(i):
        return (CX, block_top(i) - 1, BX + 9 * DX + 10, ROW_FEET[i] + 2)

    def box(t):
        return (CX, block_top(0) - 1, BX + 9 * DX + 10, ROW_FEET[len(rows) - 1] + 2)
    sc.subject(box, parts=lambda t: [part(i) for i in range(len(rows)) if shown(i, t) > 0] or [box(t)])
    sc.anchor("subject", ((CX + BX + 10 * DX) / 2, (block_top(0) + ROW_FEET[-1]) / 2))
    sc.inside("rows", box, (0, HZ1, 270, 420))
    sc.size("row elephant", float(P("shoulder_m")), S, "row", symbol=True)
    sc.size("cloud", 1000.0, CW, "cloud", symbol=True)
    sc.info["sim"] = "cloud water mass per density, elephants at the comparison mass"
    if "rows_shown" in sc.tracks:
        for kt in sc.tracks["rows_shown"].times():
            sc.event(kt, "row in")
