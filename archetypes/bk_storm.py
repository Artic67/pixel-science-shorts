"""Generic storm over a town from library primitives (library v1, from the acid-rain storm scenes).

Planes: dithered storm sky (0.0), far cloud deck and ridge (0.3), near cloud base with rain shafts (0.5), far rain
(0.5), the town on a ground plane in perspective (subject 0.75) with the bolt and shock ring, mid rain (0.6), near rain
and a dark hedge occluder placed by depth.occluder (1.0). Lightning strikes when `strike` crosses 0.5; the flash
lights the town. Rain at three depths is the ambient motion (R22)."""
import math

import numpy as np

from psl import depth, sprites, style
from psl.canvas import ridge

NAME = "bk_storm"
KEY = "dark"            # night scene: checked against the dark-key brightness floors (refkit.DARK_KEY)
DOC = ("Storm over a town: storm clouds at two depths, rain at three depths, a town of R3 buildings on a ground plane, "
       "a lightning bolt with a shock ring when strike passes 0.5 (animatable), a hedge occluder.")
PARAMS = {
    "strike": (0.0, "0..1; the bolt grows from 0.5 to 0.7 and flashes, then fades (animatable)"),
    "rain": (1.0, "rain density 0..1 (animatable)"),
    "houses": (7, "buildings in the town row"),
    "seed": (3, "layout seed"),
    "distance_m": (0.0, "distance to the bolt in metres when a caption cites it (declared as a symbolic size)"),
}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 8, "zoom": 1.0}, "to": {"x": 6, "y": -4, "zoom": 1.12}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 26, "y": 0, "zoom": 1.06}, "to": {"x": -26, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "crane": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -24, "zoom": 1.04}, "to": {"x": 0, "y": 18, "zoom": 1.1}, "ease": "inout"}],
}
ANCHORS = ["subject", "bolt", "ground", "town"]
VALUES = ["flash"]
HOR = 214                        # horizon (44 % of the frame, R14)
GX, GY = 150, 318                # strike point on the ground


def _flash(s):
    """Flash brightness 0..1 from the strike parameter."""
    if s < 0.5:
        return 0.0
    if s < 0.7:
        return (s - 0.5) / 0.2
    return max(0.0, 1.0 - (s - 0.7) / 0.3)


def build(sc):
    seed = int(sc.P("seed"))
    depth.setup(sc, haze="grey2", subject_z=0.75, strength=0.5)
    sc.calm_y = 92
    sc.lights(key="lightning flash from the bolt above the town", rim="cold sky light on the roofs",
              practicals=["lit windows", "bolt"])

    def sky(cv, t):
        style.dither_gradient(cv, -48, HOR + 24, ("soot", "slate0", "slate1", "grey1", "grey2"))
    depth.plane(sc, "sky", 0.0, sky, role="backdrop", haze=0)

    def far(cv, t):
        hs = ridge(420, HOR, 22, seed=seed + 4)
        for x in range(-60, 360):
            cv.rect(x, 2 * HOR - hs[x + 60], 1, 60, "slate0")
        sprites.storm_cloud(cv, 18, seed + 9, scale=1.1)
    depth.plane_flat(sc, "far_cloud_ridge", 0.3, far, role="far", drift=(-6.0, 0.0))

    def near_cloud(cv, t):
        for k, x in enumerate((-20, 110, 240)):                    # rain shafts under the cloud base
            for j in range(0, 60, 4):
                cv.line([(x + j * 0.6, 120), (x + j * 0.6 - 12, HOR)], "slate2", 1, alpha=140)
        sprites.storm_cloud(cv, 78, seed + 13, scale=0.75, tones=("grey2", "slate3", "slate2", "slate1", "navy"))
    depth.plane_flat(sc, "cloud_base", 0.5, near_cloud, role="mid", drift=(-10.0, 0.0))

    def rain_far(cv, t):
        sprites.rain(cv, (-60, 60, 360, HOR + 30), int(70 * sc.P("rain", t)), 5, "slate3", t, speed=220, seed=seed + 1)
    depth.plane(sc, "rain_far", 0.5, rain_far, static=False, role="mid")
    sc.info.setdefault("ambient", []).append("rain_far")                 # R22: rain at three depths
    sc.particles("spray", (-40, HOR + 10, 350, 120), 30, vel=(-8.0, -2.0), life=2.0, colors=("slate3",), depth=0.75)

    rng = np.random.default_rng(seed)
    n = int(sc.P("houses"))
    xs = np.linspace(-30, 300, n) + rng.uniform(-6, 6, n)
    walls = (("tan", "taupe", "brown"), ("grey4", "grey3", "slate3"), ("cream1", "tan", "taupe"), ("salmon", "rose", "maroon"))

    def town(cv, t):
        f = _flash(sc.P("strike", t))
        cv.rect(-60, HOR, 420, 340, "green0")
        y, gap = HOR + 3, 3.0
        while y < 528:                                             # field rows widen toward the camera (R14)
            cv.rect(-60, y, 420, 1 if gap < 6 else 2, "green1")
            y += gap
            gap *= 1.18
        cv.poly([(-60, 372), (360, 352), (360, 366), (-60, 388)], "slate1")      # road
        for k, x in enumerate(xs):
            base = HOR + 34 + (k % 2) * 10
            w, h = 30 + (k * 7) % 14, 26 + (k * 11) % 22
            cv.ellipse(x + w / 2 + 4, base + 1, w * 0.6, 3, "deep")                 # contact shadow (R15)
            sprites.building(cv, x, base, w, h, wall=walls[k % len(walls)], win_rows=1 + (h > 36), seed=seed + k)
        s = sc.P("strike", t)
        if s >= 0.5:
            reach = min(1.0, (s - 0.5) / 0.2)
            sprites.bolt(cv, GX - 30, 84, GX, GY, seed=seed + 8, glow=max(f, 0.2), width=3, branches=4, reach=reach)
            if reach >= 1.0:
                sprites.shock_ring(cv, GX, GY, 10 + 60 * (s - 0.7) / 0.3, fade=f)
        if f > 0.05:
            cv.ellipse(GX, GY, 24, 6, "cream1", alpha=int(200 * f))
    depth.plane_flat(sc, "town", 0.75, town, static=False, role="subject")
    depth.contact_shadow(sc, "town")

    def rain_mid(cv, t):
        sprites.rain(cv, (-60, 80, 360, 520), int(90 * sc.P("rain", t)), 8, "grey3", t, speed=330, seed=seed + 2)
    depth.plane(sc, "rain_mid", 0.6, rain_mid, static=False, role="mid")

    def rain_near(cv, t):
        sprites.rain(cv, (-60, 100, 360, 540), int(26 * sc.P("rain", t)), 16, "grey4", t, speed=520, seed=seed + 3,
                     alpha=200)
    depth.plane(sc, "rain_near", 1.0, rain_near, static=False, role="foreground")

    def hedge(cv, t, w, h, c):
        x0 = -cv.ox if c == "bl" else sc.W + cv.ox - w
        top = sc.H + cv.oy - h
        r = np.random.default_rng(seed + 31)
        n = int(w / 16) + 2
        for k in range(n):                                         # bushes: taller toward the frame edge
            edge = (1 - k / n) if c == "bl" else k / n
            bx = x0 + k * 16 + r.uniform(-6, 6)
            rr = (8 + 14 * edge) * r.uniform(0.7, 1.3)
            by = top + h * (0.6 - 0.5 * edge) + r.uniform(-4, 10)
            cv.ellipse(bx, by + rr, rr * 1.1, rr * 1.4, "ink")
            cv.ellipse(bx - rr * 0.3, by + rr * 0.6, rr * 0.7, rr * 0.5, "deep")
            for j in range(4):
                cv.px(bx - rr * 0.5 + j * rr * 0.3, by + rr * 0.35 + (j % 2), "green0")
        cv.rect(x0, top + h * 0.75, w, h, "ink")
    depth.occluder(sc, corner="bl", share=0.10, draw=hedge, avoid=[(GX - 40, 90, GX + 30, GY + 10)], name="hedge")
    sc.light((GX, GY - 60), 60, "cream1", 0.2, depth=0.75, gate=lambda t: _flash(sc.P("strike", t)) > 0.3)
    sc.anchor("bolt", (GX - 15, 200), depth=0.75)
    sc.anchor("subject", (GX - 15, 200), depth=0.75)
    sc.anchor("ground", (GX, GY), depth=0.75)
    sc.anchor("town", (150, HOR + 20), depth=0.75)
    sc.subject(lambda t: (-30, HOR - 20, 300, GY + 10), depth=0.75)
    sc.value("flash", lambda t: _flash(sc.P("strike", t)))
    sc.kind("sky", "storm cloud", "ridge", "rain shafts", "town", "road", "field", "bolt", "rain", "hedge")
    sc.secondary("rain fall", "cloud drift", "flash")
    sc.event(sc.dur * 0.0, "storm")
    sc.info["sim"] = "visual only"
    if sc.P("distance_m"):                                          # scale_honesty: the cited distance is declared
        sc.size("bolt distance", float(sc.P("distance_m")), GY - 200, plane="distance")    # its own plane: no scale clash
    depth.finish(sc)
