"""Space: a turning body at the centre and a companion on a Kepler orbit around it."""
import math

import numpy as np

from psl import props, sims
from psl.canvas import value_noise

NAME = "space_orbit"
DOC = ("Deep space with star layers and a nebula. A central body turns; a companion follows a Kepler orbit "
       "(eccentricity, period, spin). A marker on the companion shows which side faces the centre, so tidal "
       "locking and libration are visible. Bodies: earth, moon, sun, mars, gas, rock, satellite.")
PARAMS = {
    "center": ("earth", "central body: earth, sun, mars, gas, rock, moon"),
    "body": ("moon", "orbiting body: moon, earth, mars, rock, satellite"),
    "center_r": (42, "central body radius in px"),
    "body_r": (15, "orbiting body radius in px"),
    "orbit_rx": (104, "orbit half-width in px"),
    "tilt": (0.62, "orbit flattening: 1 is seen from above, 0.2 nearly edge on"),
    "period_s": (8.0, "film seconds for one orbit"),
    "ecc": (0.0, "orbit eccentricity (Moon 0.055)"),
    "spin_ratio": (1.0, "companion turns per orbit: 1 is tidally locked"),
    "center_spin": (0.5, "central body spin in radians per second (animatable)"),
    "mark": (True, "marker on the companion's surface"),
    "path": (True, "draw the orbit path"),
    "period_days": (27.32, "real orbital period in days, for the day counter"),
    "distance_km": (384400, "real mean distance in km, for the distance value"),
    "glow": (0.5, "sunlight glow from the left (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.2}, "ease": "inout"}],
    "follow_body": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"anchor": "body", "zoom": 1.5}, "ease": "inout"},
                    {"f0": 0.3, "f1": 1, "from": {"anchor": "body", "zoom": 1.5}, "to": {"anchor": "body", "zoom": 1.9}, "ease": "linear"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -24, "y": 10, "zoom": 1.08}, "to": {"x": 24, "y": -10, "zoom": 1.08}, "ease": "linear"}],
    "pull_back": [{"f0": 0, "f1": 1, "from": {"anchor": "center", "zoom": 1.9}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "out"}],
}
ANCHORS = ["subject", "body", "center", "orbit_left", "orbit_right"]
VALUES = ["orbits", "days", "spin_turns", "distance_km", "libration_deg", "angle_deg"]
BODIES = {
    "earth": dict(seed=11, land=("green2", "green1", "green0"), sea=("sky", "teal", "indigo"), land_share=0.4),
    "moon": dict(seed=23, land=("grey3", "grey1", "slate2"), sea=("cream0", "grey2", "slate3"), land_share=0.35, scale=5),
    "mars": dict(seed=31, land=("orange", "rust", "maroon"), sea=("salmon", "rust", "umber"), land_share=0.5),
    "gas": dict(seed=41, land=("cream0", "tan", "ochre"), sea=("gold", "ochre", "brown"), land_share=0.5, scale=14),
    "rock": dict(seed=51, land=("grey2", "grey0", "slate1"), sea=("taupe", "mauve", "slate1"), land_share=0.5, scale=4),
    "sun": dict(seed=61, land=("cream1", "gold", "orange"), sea=("gold", "orange", "rust"), land_share=0.5, light=(0.0, 0.0)),
}
C = (135, 262)


def build(sc):
    sc.calm_y = 150
    sc.lights(key='sunlight from the left, off frame', rim='atmosphere glow around the central body', practicals=['the lit limb of the central body', 'bright cross stars'])
    P = sc.P
    sc.free_parallax = True
    rx = float(P("orbit_rx"))
    ry = rx * float(P("tilt"))
    period = float(P("period_s"))
    sim = sims.kepler_orbit(1.0, float(P("ecc")), period, dur=sc.dur + 2, phase=math.pi * 0.75,
                            spin_period=period / max(1e-6, float(P("spin_ratio"))))
    sc.info["sim"] = "Kepler orbit (Newton solve of Kepler's equation)"

    def nebula(cv, t):
        cv.rect(-48, -48, cv.w, cv.h, "indigo")
        n = value_noise(cv.w, cv.h, 90, sc.seed % 1000 + 3, 4)
        n2 = value_noise(cv.w, cv.h, 40, sc.seed % 1000 + 9, 3)
        a = cv.get().astype(np.float32)
        for col, field, lo in (("violet1", n, 0.3), ("mauve", n * 0.6 + n2 * 0.4, 0.42), ("rose", n2 * 0.6 + n * 0.4, 0.52),
                               ("blue0", n * 0.5 + (1 - n2) * 0.5, 0.58), ("salmon", n2 * 0.75 + n * 0.25, 0.72)):
            k = np.clip((field - lo) / 0.2, 0, 1)[..., None] * 0.9
            a[..., :3] = a[..., :3] * (1 - k) + np.array(cv.pal.c(col)[:3], np.float32) * k
        a[..., :3] = cv.pal.rgb[cv.pal.nearest(a[..., :3])]       # flat cloud shapes in exact palette colours, no stipple
        cv.set(a)
    sc.layer("nebula", nebula, depth=0.08)
    sc.kind("nebula", "space")
    sc.particles("stars_far", (-48, -48, 366, 576), 150, vel=(0, 0), life=11, colors=("blue1", "grey2"), sway=(0, 0), depth=0.15, twinkle=0.3)
    sc.particles("stars_near", (-48, -48, 366, 576), 60, vel=(0, 0), life=7, colors=("cream1", "gold"), sway=(0, 0), depth=0.35, twinkle=0.45, size=1)
    sc.kind("far star", "near star")

    def bright(cv, t):
        r = sc.rng("bright")
        for _ in range(9):
            x, y = int(r.integers(-30, 300)), int(r.integers(-30, 510))
            cv.rect(x - 2, y, 5, 1, "cream1")
            cv.rect(x, y - 2, 1, 5, "cream1")
    sc.layer("bright_stars", bright, depth=0.25)
    sc.kind("cross star")
    sc.light((-70, 150), 360, "gold", 1.0, depth=0.5, gate=lambda t: P("glow", t) * 0.8)
    sc.light(C, 230, "blue1", 0.3, depth=0.2)

    def pos(t):
        x, y = sim.at(t, "x"), sim.at(t, "y")
        return C[0] + x * rx, C[1] - y * ry, y

    def path(cv, t):
        e = float(P("ecc"))
        for k in range(120):
            E = k * 2 * math.pi / 120
            if k % 2 == 0:
                cv.px(C[0] + (math.cos(E) - e) * rx, C[1] - math.sqrt(1 - e * e) * math.sin(E) * ry, "cream0")
    if P("path"):
        sc.layer("orbit_path", path, depth=1.0)
        sc.kind("orbit path")

    cdef = BODIES[P("center")]
    bdef = BODIES.get(P("body"), BODIES["moon"])

    def spin_c(t):
        n = max(1, int(t * 12))
        return sum(P("center_spin", (i + 0.5) * t / n) for i in range(n)) * t / n if t > 0 else 0.0

    def draw_body(cv, t):
        x, y, _ = pos(t)
        r = int(P("body_r"))
        if P("body") == "satellite":
            cv.rect(x - 3, y - 2, 6, 5, "grey3")
            cv.rect(x - 11, y - 1, 7, 3, "sky")
            cv.rect(x + 4, y - 1, 7, 3, "sky")
            cv.px(x, y - 3, "red")
            return
        # The marker is fixed to the surface. The body's orientation is its start angle plus its spin; at t = 0 the
        # marker points at the centre. Spin equal to the orbit keeps it there (tidal locking); an eccentric orbit
        # makes it swing a little (libration); any other spin ratio lets it turn away.
        spin = sim.at(t, "spin")
        a = sim.at(0, "nu") + math.pi + spin
        props.sphere(cv, x, y, r, spin=-spin, light=(-0.6, -0.25), **{k: v for k, v in bdef.items() if k != "light"})
        if P("mark"):
            mx, my = x + math.cos(a) * r * 0.62, y - math.sin(a) * r * 0.62 * max(0.55, float(P("tilt")))
            cv.rect(mx - 1, my - 1, 3, 3, "red")
            cv.px(mx, my, "cream1")

    def back_body(cv, t):
        if pos(t)[2] > 0:
            draw_body(cv, t)

    def front_body(cv, t):
        if pos(t)[2] <= 0:
            draw_body(cv, t)
    sc.layer("body_behind", back_body, depth=1.0, static=False)

    def center(cv, t):
        r = int(P("center_r"))
        if P("center") == "sun":
            cv.ellipse(C[0], C[1], r + 3, r + 3, "orange")
        props.sphere(cv, C[0], C[1], r, spin=spin_c(t), light=cdef.get("light", (-0.6, -0.25)),
                     **{k: v for k, v in cdef.items() if k != "light"}, tilt=0.2)
        if P("center") == "earth":
            cv.arc(C[0], C[1], r + 1, r + 1, 150, 260, "sky")
    sc.layer("center", center, depth=1.0, static=False, twos=True)
    sc.light(C, P("center_r") * 2.6, "sky" if P("center") == "earth" else "gold", 0.28, depth=1.0)
    sc.layer("body_front", front_body, depth=1.0, static=False)
    sc.kind(P("center"), P("body"), "terminator", "surface marker")
    sc.secondary("planet turning", "star twinkle")

    sc.particles("dust", (-20, 60, 320, 400), 22, vel=(5, -1.5), life=9, colors=("slate3", "grey1"), sway=(2, 0.2), depth=1.5, twinkle=0.2)

    sc.anchor("body", lambda t: pos(t)[:2])
    sc.anchor("subject", lambda t: pos(t)[:2])
    sc.anchor("center", C)
    sc.anchor("orbit_left", (C[0] - rx, C[1]))
    sc.size("orbit radius", float(P("distance_km")) * 1000.0, rx, "orbit")
    sc.size("bodies", 1.0, 1.0, "main", symbol=True)
    sc.anchor("orbit_right", (C[0] + rx, C[1]))
    sc.value("orbits", lambda t: sim.at(t, "orbits"))
    sc.value("days", lambda t: sim.at(t, "orbits") * float(P("period_days")))
    sc.value("spin_turns", lambda t: sim.at(t, "spin") / (2 * math.pi))
    sc.value("distance_km", lambda t: sim.at(t, "r") * float(P("distance_km")))
    sc.value("libration_deg", lambda t: math.degrees(sim.at(t, "libration")))
    sc.value("angle_deg", lambda t: math.degrees(sim.at(t, "nu")) % 360)
    k = 1
    while k * period / 4 < sc.dur:
        sc.event(k * period / 4, "quarter orbit")
        k += 1
    r = int(P("body_r"))
    sc.subject(lambda t: (pos(t)[0] - r - 2, pos(t)[1] - r - 2, pos(t)[0] + r + 2, pos(t)[1] + r + 2))
    sc.inside("body", lambda t: (pos(t)[0] - r, pos(t)[1] - r, pos(t)[0] + r, pos(t)[1] + r), (-40, 100, 310, 440))
