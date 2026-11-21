"""Terrain diorama: landscape above, the ground cut open below, weather on top."""
import math

import numpy as np

from psl import props, sims

NAME = "terrain_diorama"
DOC = ("A slice of land like a museum diorama: sky and clouds, hills, a cottage and trees on the surface, and the "
       "ground cut open to show soil, rock and groundwater. One fair-weather cumulus casts a dithered shadow on "
       "the land; a hazed far range adds depth. Weather: rain. Subject raindrop: one drop falls from "
       "the cloud to the ground, driven by ballistics with or without air drag; its speed is the simulated speed.")
PARAMS = {
    "tod": ("day", "sky: day, dusk, dawn, night, storm"),
    "subject": ("raindrop", "raindrop, cottage or none"),
    "rain": (0.0, "rain strength 0..1 (animatable)"),
    "drag": (True, "raindrop: air resistance on (terminal speed) or off (vacuum)"),
    "terminal_ms": (9.0, "raindrop: terminal speed in m/s with air"),
    "h0_m": (2000.0, "raindrop: height of the cloud base in metres"),
    "time_scale": (30.0, "simulated seconds per film second; a tag shows it when it is not 1"),
    "drop_px": (5, "raindrop: drawn radius in px (it is a symbol, real drops are millimetres)"),
    "cloud": (True, "one fair-weather cumulus (lit side toward the sun, flat shaded base, shadow on the land)"),
    "cloud_x": (16, "left end of the cumulus base"),
    "cloud_w": (150, "cumulus width in px"),
    "people": (1, "a figure by the cottage, 0 or 1"),
    "sun": (0.5, "sun glow strength (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -6, "zoom": 1.0}, "to": {"x": 0, "y": 8, "zoom": 1.15}, "ease": "inout"}],
    "follow_drop": [{"f0": 0, "f1": 1, "from": {"anchor": "drop", "zoom": 1.5}, "to": {"anchor": "drop", "zoom": 1.5}, "ease": "linear"}],
    "tilt_to_ground": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -40, "zoom": 1.05}, "to": {"x": 0, "y": 40, "zoom": 1.05}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -30, "y": 0, "zoom": 1.05}, "to": {"x": 30, "y": 0, "zoom": 1.05}, "ease": "inout"}],
}
ANCHORS = ["subject", "drop", "cloud", "ground", "cottage", "person", "water_table"]
VALUES = ["speed_ms", "speed_kmh", "altitude_m", "elapsed_s"]
GROUND = 318
CLOUD_Y = 214                  # flat base of the cumulus


def build(sc):
    sc.calm_y = 96
    sc.lights(key='low Sun at the upper right', rim='gold rim on the cumulus crown and the ridge lines', practicals=['cottage window', 'Sun disc'])
    P, pal = sc.P, sc.pal
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    subject = P("subject")

    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, GROUND + 4), depth=0.0)
    if tod in ("day", "dusk", "dawn"):
        sun_at = (214, 150)
        sc.layer("sun", lambda cv, t: (cv.ellipse(*sun_at, 13, 13, "gold"), cv.ellipse(*sun_at, 10, 10, "cream1")), depth=0.03)
        sc.light(sun_at, 110, "gold" if tod == "day" else "orange", 1.0, depth=0.03, gate=lambda t: P("sun", t) * (1 - 0.6 * P("rain", t)))
    else:
        sc.particles("stars", (-40, -40, 350, 200), 50, vel=(0, 0), life=9, colors=("cream1", "blue1"), sway=(0, 0), depth=0.0, twinkle=0.4)
        sc.light((60, 120), 90, "blue1", 0.3, depth=0.03)
    sc.kind("sky gradient", "sun")

    # far to near: hazed range (lighter, bluer, low contrast), snow range, thin far clouds, the cumulus, hills
    sc.layer("haze_ridge", lambda cv, t: props.haze_ridge(cv, GROUND + 2, 138, sc.seed % 911 + 5, tod), depth=0.1)

    def far(cv, t):
        props.mountains(cv, GROUND + 2, 120, sc.seed % 977 + 2, tones[3], shade=tones[4], snow="cream1", lit="cream0")
    sc.layer("mountains", far, depth=0.2)

    def clouds(cv, t):
        props.cloud_bank(cv, sc.rng("cl"), 236, 262, 3, tones[:3], 18, 40)
    sc.layer("clouds", clouds, depth=0.3, drift=(1.6, 0))

    cx0, cw = float(P("cloud_x")), float(P("cloud_w"))
    ch = cw * 0.56

    def cumulus(cv, t):
        props.cumulus(cv, cx0, CLOUD_Y, cw, ch, seed=41)
    if P("cloud"):
        sc.layer("cumulus", cumulus, depth=0.42, drift=(0.5, 0))
    sc.anchor("cloud", (cx0 + cw / 2, CLOUD_Y - ch * 0.45), 0.42)

    def hills(cv, t):
        top = props.mountains(cv, GROUND + 2, 44, sc.seed % 773 + 7, "green1", shade="green0", rough=0.6)
        if P("cloud"):                                          # the cumulus shadow, offset away from the sun
            props.dither_shadow(cv, cx0 + cw * 0.38, GROUND - 12, cw * 0.48, 16, "green0", keep=("green1", "green2"))
        r = sc.rng("ht")
        for _ in range(30):
            x = int(r.integers(-40, 300))
            y = top[min(len(top) - 1, x + cv.ox)] + r.integers(4, 18)
            if y < GROUND - 4:
                props.tree(cv, x, y + 6, 8, kind="pine")
    sc.layer("hills", hills, depth=0.55)
    sc.kind("haze ridge", "mountain", "snow cap", "cloud", "cumulus", "cloud shadow", "hill", "pine")

    cot = (58, GROUND)

    def land(cv, t):
        rng = sc.rng("land")
        # surface
        cv.rect(-48, GROUND, cv.w, 8, "green1")
        cv.rect(-48, GROUND, cv.w, 2, "green2")
        for x in range(-48, 320, 3):
            if rng.random() < 0.5:
                cv.px(x, GROUND - 1, "green2")
        if P("cloud"):                                          # the shadow reaches the grass beyond the cottage
            props.dither_shadow(cv, cx0 + cw * 0.55, GROUND + 3, cw * 0.32, 5, "green0", keep=("green1", "green2"))
        # strata
        layers = [(GROUND + 8, 26, "brown", ("umber", "ochre")), (GROUND + 34, 30, "ochre", ("tan", "brown")),
                  (GROUND + 64, 44, "slate3", ("slate2", "grey0")), (GROUND + 108, 110, "slate1", ("slate0", "slate2"))]
        for i, (y, h, base, tex) in enumerate(layers):
            cv.rect(-48, y, cv.w, h, base)
            props.noise_tex(cv, -48, y, cv.w, h, tex, sc.seed % 100 + i * 7, scale=9 + i * 3)
            for x in range(-48, 320, 2):                       # uneven boundary
                if rng.random() < 0.5:
                    cv.px(x, y, tex[0])
        for _ in range(16):                                     # stones and ore
            x, y = int(rng.integers(-40, 310)), int(rng.integers(GROUND + 40, 500))
            cv.ellipse(x, y, int(rng.integers(2, 5)), int(rng.integers(1, 3)), "grey1" if rng.random() < 0.7 else "gold")
        # groundwater
        cv.rect(-48, GROUND + 92, cv.w, 16, "teal")
        cv.rect(-48, GROUND + 92, cv.w, 2, "sky")
        # cottage, trees, fence
        props.house(cv, cot[0] - 14, GROUND, 28, 18, "cream0", "rust")
        cv.rect(cot[0] - 3, GROUND - 9, 6, 9, "umber")
        cv.rect(cot[0] + 6, GROUND - 30, 4, 9, "taupe")
        for x, h, kind in ((14, 30, "round"), (104, 36, "round"), (236, 44, "pine"), (258, 30, "pine"), (206, 26, "round")):
            props.tree(cv, x, GROUND, h, kind=kind)
            for k in range(4):                                  # roots into the topsoil
                cv.line([(x, GROUND + 6), (x + (k - 1.5) * 5, GROUND + 14 + k % 2 * 6)], "umber")
        for x in range(124, 200, 9):
            cv.rect(x, GROUND - 7, 1, 7, "tan")
        cv.rect(124, GROUND - 5, 73, 1, "tan")
        props.rock(cv, 176, GROUND + 1, 16, 8, "grey0", "grey2", "slate1")
    sc.layer("land", land, depth=1.0)
    sc.kind("grass", "topsoil", "clay", "rock stratum", "bedrock", "groundwater", "stone", "cottage", "tree", "root", "fence")
    sc.anchor("ground", (135, GROUND))
    sc.anchor("cottage", (cot[0], GROUND - 20))
    sc.anchor("water_table", (200, GROUND + 98))
    sc.light((cot[0] - 6, GROUND - 12), 26, "gold", 0.6, flicker=0.15)

    def water(cv, t):
        for x in range(-48, 320, 7):
            cv.rect(x + round(3 * math.sin(t * 1.4 + x * 0.3)), GROUND + 96 + (x // 7) % 3 * 3, 4, 1, "blue1")
        for i in range(3):                                      # chimney smoke
            a = (t * 0.5 + i / 3) % 1
            cv.ellipse(cot[0] + 8 + 5 * math.sin(a * 5 + i), GROUND - 34 - a * 30, 2 + a * 3, 2 + a * 2, "grey4" if a < 0.6 else "grey2")
    sc.layer("water_smoke", water, depth=1.0, static=False, twos=True)
    sc.secondary("groundwater shimmer", "chimney smoke", "cloud drift")

    if int(P("people")):
        px_, py_ = 92, GROUND

        def person(cv, t):
            props.human(cv, px_, py_, 22, t, mode="look_up", look=2, facing=1)
        sc.layer("person", person, depth=1.0, static=False, twos=True)
        sc.anchor("person", (px_, py_ - 22))
        sc.kind("person")
        sc.secondary("figure idle")
        sc.inside("person", lambda t: (px_ - 6, py_ - 22, px_ + 6, py_), (-20, GROUND - 60, 290, GROUND + 1))

    sc.particles("rain", (-60, CLOUD_Y, 400, 30), 150, vel=(-34, 260), life=0.75, colors=("blue1", "grey4"), sway=(0, 0),
                 depth=0.9, streak=3, gate=lambda t: P("rain", t), spread_life=0.2)
    sc.particles("pollen", (0, 200, 270, 110), 18, vel=(4, -2), life=7, colors=("cream1", "gold"), sway=(3, 0.3), depth=0.8, twinkle=0.3)

    if subject == "raindrop":
        ts = float(P("time_scale"))
        g = 9.81
        k = g / float(P("terminal_ms")) ** 2 if P("drag") else 0.0
        sim = sims.ballistic(0.0, h0=float(P("h0_m")), drag_k=k, dur=sc.dur * ts + 5, dt=1 / 60 if ts > 5 else 1 / 240)
        sc.info["sim"] = "ballistics with quadratic air drag" if P("drag") else "ballistics in vacuum"
        if abs(ts - 1) > 1e-6:
            sc.time_scale_note = f"SPEED X{ts:g}"
        x0 = 150
        h0 = float(P("h0_m"))

        def drop(t):
            frac = 1 - sim.at(t * ts, "y") / h0
            return x0, CLOUD_Y + 8 + frac * (GROUND - CLOUD_Y - 8 - P("drop_px"))
        sc.anchor("drop", drop)
        sc.size("fall height", h0, GROUND - CLOUD_Y - 8 - P("drop_px"), "altitude")
        sc.size("raindrop", 0.005, 2 * P("drop_px"), "main", symbol=True)
        sc.anchor("subject", drop)
        sc.value("speed_ms", lambda t: sim.at(t * ts, "speed"))
        sc.value("speed_kmh", lambda t: sim.at(t * ts, "speed") * 3.6)
        sc.value("altitude_m", lambda t: sim.at(t * ts, "y"))
        sc.value("elapsed_s", lambda t: t * ts)
        if sim.t_ground is not None and sim.t_ground / ts < sc.dur:
            sc.event(sim.t_ground / ts, "impact")
        r = int(P("drop_px"))
        landed = (sim.t_ground / ts) if sim.t_ground is not None else 1e9

        def draw_drop(cv, t):
            x, y = drop(t)
            if t >= landed:                                     # splash crown, then gone
                a = min(1.0, (t - landed) / 0.5)
                for s in (-1, 1):
                    cv.line([(x + s * 3, GROUND - 1), (x + s * (4 + 9 * a), GROUND - 2 - 9 * math.sin(a * math.pi))], "blue1")
                    cv.px(x + s * (6 + 12 * a), GROUND - 4 - 12 * math.sin(a * math.pi), "cream1")
                return
            v = sim.at(t * ts, "speed")
            tail = min(26, 3 + v * 0.35)
            cv.poly([(x - r + 1, y), (x + r - 1, y), (x, y - r - tail)], "sky")
            cv.ellipse(x, y, r, r, "sky", outline="teal")
            cv.ellipse(x - 1, y - 1, r - 2, r - 2, "blue1")
            cv.px(x - 2, y - 2, "cream1")
        sc.layer("drop", draw_drop, depth=1.0, static=False)
        sc.kind("raindrop", "splash")
        sc.secondary("drop tail")
        def tail_px(t):
            return min(26, 3 + sim.at(t * ts, "speed") * 0.35)

        # the subject box covers the drop and the tail actually drawn (a slow cloud droplet has almost none)
        sc.subject(lambda t: (drop(t)[0] - r - 3, drop(t)[1] - r - tail_px(t) - 1, drop(t)[0] + r + 3, drop(t)[1] + r + 3))
        sc.inside("drop", lambda t: (drop(t)[0] - r, drop(t)[1] - r, drop(t)[0] + r, drop(t)[1] + r), (0, CLOUD_Y, 270, GROUND + 1))
    else:
        sc.anchor("subject", (cot[0], GROUND - 12) if subject == "cottage" else (135, GROUND))
        sc.subject((cot[0] - 18, GROUND - 32, cot[0] + 18, GROUND) if subject == "cottage" else (60, GROUND - 60, 210, GROUND + 60))

    def fore(cv, t):
        # Corner bushes in home-view pixels (frame rows 0..480 at rest). Tall enough to stay in frame when the
        # camera tilts up for a calm caption sky: at camera y -40 the frame shows rows -40..440, which hides the
        # grass strip below; the bush tops at ~395 keep a foreground silhouette in view.
        for cx, side in ((22, 1), (248, -1)):
            cv.ellipse(cx, 470, 46, 75, "green0")
            cv.ellipse(cx + side * 42, 500, 30, 48, "green0")
            cv.ellipse(cx + side * 6, 414, 26, 18, "green1")
            for j in range(12):
                lx = cx + side * (j * 7 % 40) - side * 12
                ly = 404 + (j * 13) % 46
                cv.px(lx, ly, "green2")
                cv.px(lx + 1, ly + 1, "green1")
        # leaf texture so the bushes never read as flat blobs (fixed seed: identical every frame)
        leaf = np.random.default_rng(7)
        cv.speckle(-30, 390, 330, 150, ("green1", "green2", "ink"), 0.22, leaf, mask_color="green0")
        for i, x in enumerate(range(-44, 320, 13)):
            sway = round(1.5 * math.sin(t * 1.7 + i * 0.9))
            cv.line([(x, 532), (x + sway, 512 - (i % 3) * 5)], "green0", 2)
            cv.line([(x + 5, 532), (x + 5 + sway, 518 - (i % 2) * 4)], "green1", 1)
    sc.layer("fore_grass", fore, depth=1.3, static=False, twos=True)
    sc.kind("foreground grass")
    sc.secondary("grass sway")
    sc.inside("cottage", lambda t: (cot[0] - 15, GROUND - 32, cot[0] + 15, GROUND), (-40, GROUND - 80, 300, GROUND + 1))
    sc.vignette(0.1, "indigo")
