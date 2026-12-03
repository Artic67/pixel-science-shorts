"""Generic space scene from library primitives (library v1, from the sun-bombs space scenes).

Planes: star backdrop (0.0), nebula and Milky Way (0.3), far glow (0.5), the body (Sun or Earth, subject 0.75), a
stream of small icons flowing into the body (0.75), and a dark planet limb as the foreground occluder in a lower corner
(1.0, placed by depth.occluder). Ambient motion: twinkling motes and the stream. A topic film passes its own icon
through `icon` (a draw(cv, x, y, s, angle) callable set in Python) or uses the default glints."""
import math

import numpy as np

from psl import depth, sprites, style

NAME = "bk_space"
KEY = "dark"            # night scene: checked against the dark-key brightness floors (refkit.DARK_KEY)
DOC = ("Space: star backdrop, nebula band, a glowing body (sun or earth) as the subject, a stream of icons flowing into "
       "it (stream 0..1), a planet limb occluder in a lower corner. Modes: hook (stream converging), still (body only).")
PARAMS = {
    "body": ("sun", "sun or earth"),
    "mode": ("hook", "hook (stream into the body) or still"),
    "stream": (1.0, "share of the stream released 0..1 (animatable)"),
    "n": (36, "icons in the stream"),
    "flow": ("in", "stream direction: in (converging on the body) or out (leaving it, sunlight)"),
    "limb": ("bl", "corner of the planet-limb occluder: bl or br"),
    "seed": (5, "layout seed"),
}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 10, "zoom": 1.0}, "to": {"x": 0, "y": -6, "zoom": 1.14}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 26, "y": 0, "zoom": 1.06}, "to": {"x": -26, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -18, "y": 16, "zoom": 1.04}, "to": {"x": 18, "y": -8, "zoom": 1.12}, "ease": "linear"}],
}
ANCHORS = ["subject", "body", "stream", "limb"]
VALUES = ["released"]
BX, BY = 150, 236                      # body centre (home view)


def _icon_default(cv, x, y, s, a):
    """A bright glint with a short warm trail (the default stream icon)."""
    L = 5 * s
    cv.line([(x - math.cos(a) * L, y - math.sin(a) * L), (x, y)], "orange", 2)
    cv.line([(x - math.cos(a) * L * 0.5, y - math.sin(a) * L * 0.5), (x, y)], "gold", 1)
    cv.ellipse(x, y, 1.5 * s, 1.5 * s, "cream1")


def build(sc):
    seed = int(sc.P("seed"))
    body = sc.P("body")
    depth.setup(sc, haze="violet1", subject_z=0.75, strength=0.5)
    sc.calm_y = 100
    sc.lights(key=f"the {body} itself" if body == "sun" else "the sun from the upper left",
              rim="warm glow on the limb facing the body", practicals=["body glow"])
    rng = np.random.default_rng(seed)

    def back(cv, t):
        sprites.sky_bands(cv, sc.pal, 524, bands=("ink", "navy", "navy", "indigo"), sun=None)
        sprites.stars(cv, np.random.default_rng(seed + 1), 220, (-48, -48, 318, 528), calm_top=100)
    depth.plane(sc, "stars", 0.0, back, role="backdrop", haze=0)

    lane = np.random.default_rng(seed + 4)
    rocks = [(x, 330 - 0.55 * (x - BX) + lane.normal(0, 9), lane.uniform(1.5, 4.0)) for x in lane.uniform(-60, 330, 150)]

    def belt(cv, t):                                  # a far asteroid lane crossing behind the body
        for x, y, r in rocks:
            cv.ellipse(x, y, r * 1.3, r, "slate1")
            cv.ellipse(x - r * 0.3, y - r * 0.3, r * 0.7, r * 0.5, "grey2")
    depth.plane(sc, "asteroid_lane", 0.3, belt, role="far", drift=(-2.0, 0.0))

    def halo(cv, t):                                  # solid dithered halo around the body (R15 rim of light)
        cv.ellipse(BX, BY, 112, 104, "indigo")
        cv.ellipse(BX, BY, 96, 90, "violet0")
        a = cv.get()
        m = a[..., 3] > 0
        th = style.bayer(a.shape[0], a.shape[1])
        yy, xx = np.mgrid[0:a.shape[0], 0:a.shape[1]]
        d = np.hypot((xx - cv.ox - BX) / 112.0, (yy - cv.oy - BY) / 104.0)
        a[..., 3] = np.where(m & (th < np.clip((1.0 - d) * 2.2, 0, 1)), 255, 0)
        cv.set(a)
    depth.plane(sc, "halo", 0.5, halo, role="mid")

    if body == "sun":
        R = 62
        disc = sprites.sun_disc(R, seed=seed, t=0.0)

        def bod(cv, t):
            arr = sprites.sun_disc(R, seed=seed, t=t) if t > 0 else disc
            h = arr.shape[0] // 2
            style.blit_arr(cv, arr, BX - h, BY - h)
    else:
        R = 70

        def bod(cv, t):
            sprites.earth_limb_day(cv, BX, BY, R, lit_dir=(0.8, -0.6), seed=seed)
    depth.plane(sc, "body", 0.75, bod, static=False, twos=True, role="subject")
    sc.light((BX, BY), R + 40, "gold" if body == "sun" else "blue1", 0.35, depth=0.75)

    pts = rng.uniform((-40, 120), (310, 470), (int(sc.P("n")), 2))
    pts = pts[np.hypot(pts[:, 0] - BX, pts[:, 1] - BY) > R + 30]
    speeds = rng.uniform(0.18, 0.35, len(pts))
    icon = getattr(sc, "icon", None) or _icon_default

    def stream(cv, t):
        if sc.P("mode") != "hook":
            return
        rel = sc.P("stream", t)
        for i, ((x0, y0), sp) in enumerate(zip(pts, speeds)):
            if i / max(1, len(pts)) > rel:
                continue
            u = (t * sp + i * 0.137) % 1.0
            if sc.P("flow") == "out":                                   # leaving the body: run the path backwards
                u = 1.0 - u
            x = x0 + (BX - x0) * u
            y = y0 + (BY - y0) * u
            a = math.atan2(BY - y0, BX - x0) + (math.pi if sc.P("flow") == "out" else 0.0)
            icon(cv, x, y, 1.0 + 0.6 * (1 - u), a)
    depth.plane(sc, "stream", 0.75, stream, static=False, role="subject")

    corner = sc.P("limb")

    def limb(cv, t, w, h, c):
        cx = -cv.ox + w * 0.35 if c == "bl" else sc.W + cv.ox - w * 0.35
        cy = sc.H + h * 1.7
        cv.ellipse(cx, cy, w * 1.25, h * 2.1, "ink")
        cv.ellipse(cx, cy, w * 1.25, h * 2.1, None, outline="blue0")
        cv.ellipse(cx, cy - 2, w * 1.22, h * 2.06, None, outline="slate1")
    occ = depth.occluder(sc, corner=corner, share=0.10, draw=limb,
                         avoid=[(BX - R, BY - R, BX + R, BY + R)], name="limb")
    depth.ambient(sc, "motes", z=0.6, n=30, color="cream1", speed=(3.0, -1.5), seed=seed, name="motes")
    sc.anchor("body", (BX, BY), depth=0.75)
    sc.anchor("subject", (BX, BY), depth=0.75)
    sc.anchor("stream", (BX - R - 30, BY + 20), depth=0.75)
    b = occ["occluder"]["box"]
    sc.anchor("limb", ((b[0] + b[2]) / 2, b[1] + 6), depth=1.0)
    sc.subject(lambda t: (BX - R, BY - R, BX + R, BY + R), depth=0.75)
    sc.value("released", lambda t: sc.P("stream", t))
    sc.kind("stars", "nebula", "glow", body, "stream", "planet limb", "motes")
    sc.secondary("stream motion", "twinkle")
    depth.contact_shadow(sc, "none in space (n/a)")
    depth.finish(sc)
