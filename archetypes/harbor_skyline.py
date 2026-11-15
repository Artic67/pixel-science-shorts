"""Skyline or harbor at the water's edge, with a mirrored, rippling reflection."""
import math

from psl import props
from psl.ease import smooth_noise

NAME = "harbor_skyline"
DOC = ("Coastal town under a big sky, mirrored in moving water. Good for hooks, scale openers, anything about "
       "sea, sky, Sun, Moon, weather, light or time. Subjects: tower, clock (a clock tower whose hands turn), "
       "lighthouse, sun, moon.")
PARAMS = {
    "tod": ("dusk", "time of day: dusk, night, dawn, day, storm"),
    "subject": ("tower", "what the scene is about: tower, clock, lighthouse, sun, moon"),
    "sun": (True, "draw the Sun"),
    "sun_x": (176, "Sun centre x (animatable)"),
    "sun_y": (262, "Sun centre y; the horizon is at 300 (animatable)"),
    "moon": (False, "draw the Moon"),
    "moon_x": (70, "Moon centre x (animatable)"),
    "moon_y": (130, "Moon centre y (animatable)"),
    "moon_r": (13, "Moon radius in px"),
    "tower_h": (150, "height of the tall tower in px, 0 for none"),
    "clock_rate": (0.05, "clock tower: minute-hand turns per second (animatable)"),
    "lighthouse": (True, "lighthouse on an islet with a pulsing lamp"),
    "boats": (4, "number of boats, 0 to 4"),
    "stars": (0.6, "star density 0..1"),
    "glow": (0.7, "strength of the Sun or Moon glow (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 4, "y": -6, "zoom": 1.14}, "ease": "inout"}],
    "pan_right": [{"f0": 0, "f1": 1, "from": {"x": -34, "y": 0, "zoom": 1.0}, "to": {"x": 34, "y": 0, "zoom": 1.0}, "ease": "inout"}],
    "tilt_to_water": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -40, "zoom": 1.0}, "to": {"x": 0, "y": 36, "zoom": 1.0}, "ease": "inout"}],
    "subject_zoom": [{"f0": 0, "f1": 0.35, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                     {"f0": 0.35, "f1": 1, "to": {"anchor": "subject", "y": 30, "zoom": 1.6}, "ease": "inout"}],
}
ANCHORS = ["subject", "sun", "moon", "tower_top", "clock", "lighthouse", "horizon"]
VALUES = ["clock_turns"]
HORIZON = 300


def build(sc):
    P, pal = sc.P, sc.pal
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    dark = tod in ("dusk", "night", "storm")
    rng = sc.rng("town")
    subject = P("subject")
    tower_x, tower_h = 118, int(P("tower_h"))
    clock_x, clock_h = 58, 104
    lh_x = 232

    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, HORIZON + 2), depth=0.0)
    sc.kind("sky gradient")
    if dark and P("stars") > 0:
        sc.particles("stars", (-40, -40, 350, 250), int(90 * P("stars")), vel=(0, 0), life=9.0, colors=("cream1", "blue1"),
                     sway=(0, 0), depth=0.0, twinkle=0.35)
        sc.kind("star")

    def sun_moon(cv, t):
        if P("sun"):
            x, y = P("sun_x", t), P("sun_y", t)
            cv.ellipse(x, y, 24, 24, pal.mix("orange", "gold", 0.5))      # two-step halo, dithered by the engine
            cv.ellipse(x, y, 19, 19, "gold")
            cv.ellipse(x, y, 13, 13, "cream1")
        if P("moon"):
            x, y, r = P("moon_x", t), P("moon_y", t), P("moon_r")
            cv.ellipse(x, y, r, r, "cream0")
            cv.ellipse(x - r * 0.3, y - r * 0.2, r * 0.22, r * 0.2, "grey4")
            cv.ellipse(x + r * 0.35, y + r * 0.3, r * 0.3, r * 0.26, "grey4")
            cv.ellipse(x + r * 0.1, y - r * 0.55, r * 0.14, r * 0.12, "grey3")
            cv.arc(x, y, r, r, 300, 120, "cream1")
    moving = any(k in sc.tracks for k in ("sun_x", "sun_y", "moon_x", "moon_y"))
    sc.layer("sun_moon", sun_moon, depth=0.04, static=not moving)
    sc.anchor("sun", lambda t: (P("sun_x", t), P("sun_y", t)), 0.04)
    sc.anchor("moon", lambda t: (P("moon_x", t), P("moon_y", t)), 0.04)
    if P("sun"):
        sc.light("sun", 125, "orange" if tod in ("dusk", "dawn") else "cream0", 1.0, depth=0.04,
                 gate=lambda t: P("glow", t) * (1 + 0.04 * smooth_noise(t, 3)))
        sc.kind("sun")
    if P("moon"):
        sc.light("moon", 70, "blue1", 1.0, depth=0.04, gate=lambda t: P("glow", t) * 0.8)
        sc.kind("moon")

    def clouds(seed, n, y0, y1):
        def draw(cv, t):
            props.cloud_bank(cv, sc.rng(seed), y0, y1, n, tones[:3])
        return draw
    sc.layer("clouds_far", clouds("c1", 7, 150, 262), depth=0.1, drift=(1.2, 0))
    sc.layer("clouds_near", clouds("c2", 5, 122, 192), depth=0.16, drift=(2.4, 0))
    sc.kind("cloud")
    sc.secondary("cloud drift")

    def far(cv, t):
        props.mountains(cv, HORIZON + 2, 150, sc.seed % 9973 + 1, tones[3], shade=tones[4],
                        snow="grey4" if tod != "night" else "blue1", lit="salmon" if tod in ("dusk", "dawn") else None,
                        dip=(P("sun_x"), 46) if P("sun") else None)
    sc.layer("mountains", far, depth=0.25)

    def hills(cv, t):
        top = props.mountains(cv, HORIZON + 2, 46, sc.seed % 7919 + 5, "green0" if tod != "night" else "deep",
                              shade="deep", rough=0.7)
        r = sc.rng("hilltrees")
        for _ in range(46):
            x = int(r.integers(-40, 300))
            y = top[min(len(top) - 1, x + cv.ox)] + r.integers(4, 22)
            if y < HORIZON - 3:
                cv.rect(x, y, 2, 3, "green1")
                cv.px(x + 1, y, "green2")
    sc.layer("hills", hills, depth=0.4)
    sc.kind("mountain", "snow cap", "hill", "tree")

    def water(cv, t):
        cv.vgrad(-48, HORIZON, cv.w, 230, [(0, pal.mix(tones[5], "gold" if tod in ("dusk", "dawn") else "blue1", 0.45)),
                                           (0.25, pal.mix(tones[5], "rose" if tod in ("dusk", "dawn") else "blue0", 0.3)),
                                           (0.7, tones[5]), (1, "indigo")])
        r = sc.rng("waves")
        for _ in range(110):
            y = HORIZON + 3 + int(r.random() ** 1.6 * 200)
            x = int(r.integers(-48, 318))
            cv.rect(x, y, int(r.integers(3, 12)), 1, "violet1" if r.random() < 0.6 else "slate3")
    sc.layer("water", water, depth=1.0)
    sc.kind("water", "wave line")

    def city(cv, t):
        cv.rect(-48, HORIZON - 4, cv.w, 6, "slate1")
        cv.rect(-48, HORIZON - 4, cv.w, 1, "taupe")
        props.town(cv, rng, -44, 38, HORIZON - 4)
        props.town(cv, rng, 80, 112, HORIZON - 4, 12, 26)
        props.town(cv, rng, 140, 196, HORIZON - 4)
        props.town(cv, rng, 236, 316, HORIZON - 4, 8, 16)
        for x in range(-44, 318, 23):
            cv.rect(x, HORIZON + 1, 2, 4, "soot")
        if tower_h:
            props.tower(cv, tower_x, HORIZON - 4, 22, tower_h, body="violet1" if dark else "blue0",
                        edge="orange" if tod in ("dusk", "dawn") else "cream0", rng=rng)
        if subject == "clock":
            cv.rect(clock_x - 14, HORIZON - 4 - clock_h, 28, clock_h, "taupe")
            cv.rect(clock_x + 9, HORIZON - 4 - clock_h, 3, clock_h, "tan")
            cv.rect(clock_x + 12, HORIZON - 4 - clock_h, 2, clock_h, "gold")           # rim light on the Sun side
            cv.rect(clock_x - 14, HORIZON - 4 - clock_h, 2, clock_h, "mauve")
            cv.rect(clock_x - 16, HORIZON - 4 - clock_h + 30, 32, 2, "tan")
            for yy in range(HORIZON - clock_h + 40, HORIZON - 12, 6):
                cv.rect(clock_x - 12, yy, 24, 1, "mauve")
            for yy in range(HORIZON - clock_h + 26, HORIZON - 10, 9):
                cv.rect(clock_x - 2, yy, 3, 5, "gold" if (yy // 9) % 2 else "slate1")
            cv.poly([(clock_x - 16, HORIZON - 4 - clock_h), (clock_x + 15, HORIZON - 4 - clock_h),
                     (clock_x, HORIZON - 30 - clock_h)], "maroon")
            cv.line([(clock_x, HORIZON - 30 - clock_h), (clock_x + 15, HORIZON - 4 - clock_h)], "salmon")
        if P("lighthouse"):
            props.rock(cv, lh_x - 20, HORIZON + 1, 44, 12)
            props.lighthouse(cv, lh_x, HORIZON - 9)
    sc.layer("city", city, depth=0.7)
    sc.kind("house", "roof", "lit window", "quay", "tower")
    sc.anchor("tower_top", (tower_x + 11, HORIZON - 4 - tower_h), 0.7)
    sc.anchor("horizon", (135, HORIZON), 1.0)
    cy = HORIZON - 4 - clock_h + 15
    sc.anchor("clock", (clock_x, cy), 0.7)
    sc.anchor("lighthouse", (lh_x, HORIZON - 9 - 39), 0.7)

    if subject == "clock":
        def turns(t):
            # integral of the rate track, so a slowed clock really shows fewer turns
            n = max(1, int(t * 24))
            return sum(P("clock_rate", (i + 0.5) * t / n) for i in range(n)) * t / n if t > 0 else 0.0
        sc.value("clock_turns", turns)

        def clock(cv, t):
            cv.ellipse(clock_x, cy, 12, 12, "ochre")
            cv.ellipse(clock_x, cy, 11, 11, "cream1", outline="soot")
            for k in range(12):
                a = k * math.pi / 6
                cv.px(clock_x + math.sin(a) * 9, cy - math.cos(a) * 9, "slate1")
            m = turns(t) * 2 * math.pi
            cv.line([(clock_x, cy), (clock_x + math.sin(m / 12) * 5, cy - math.cos(m / 12) * 5)], "soot", 2)
            cv.line([(clock_x, cy), (clock_x + math.sin(m) * 9, cy - math.cos(m) * 9)], "red", 1)
            cv.px(clock_x, cy, "ink")
        sc.layer("clock_face", clock, depth=0.7, static=False, twos=True)
        sc.light("clock", 30, "gold", 0.5, depth=0.7)                                  # the lit dial glows
        sc.kind("clock face", "clock hand")
        sc.secondary("clock hands")
        sc.info["sim"] = "clock rate integral"

    def windows(cv, t):
        r = sc.rng("flick")
        for i in range(9):
            x, y = int(r.integers(tower_x + 2, tower_x + 18)) // 3 * 3 + 1, HORIZON - 8 - int(r.integers(4, max(8, tower_h - 8))) // 4 * 4
            if tower_h and math.sin(t * (0.6 + i * 0.37) + i * 2.1) > 0.3:
                cv.rect(x, y, 2, 2, "cream1")
    sc.layer("window_flicker", windows, depth=0.7, static=False, twos=True)
    sc.secondary("window flicker")

    if P("lighthouse"):
        sc.light("lighthouse", 46, "gold", 0.8, depth=0.7, gate=lambda t: 0.25 + 0.75 * max(0.0, math.sin(t * 2.4)) ** 2)
        sc.kind("lighthouse", "rock")
        sc.secondary("lighthouse pulse")

    sc.reflect(HORIZON + 2, depth=1.0, strength=0.62, tint=tones[5], wave=2.3,
               glint="gold" if tod in ("dusk", "dawn") else "cream1", glints=120)

    nb = int(P("boats"))
    spots = [(170, 322, "sail"), (64, 338, "tug"), (216, 366, "sail"), (128, 388, "tug")][:nb]

    def boats(cv, t):
        for i, (x, y, kind) in enumerate(spots):
            by = y + round(math.sin(t * 1.3 + i * 1.7))
            bx = x + round(t * (1.5 if kind == "sail" else -2.2) * (1 if i % 2 else -1))
            props.boat(cv, bx, by, 16 if kind == "sail" else 14, kind=kind)
            for k in range(1, 5):
                cv.rect(bx - 6 + round(2 * math.sin(t * 3 + k)), by + 1 + k * 2, 12 - k * 2, 1, "indigo")
        bx, by = 150, 420 + round(math.sin(t * 1.9))
        cv.rect(bx - 2, by - 5, 5, 5, "red")
        cv.rect(bx - 1, by - 8, 3, 3, "cream0")
        cv.px(bx, by - 9, "gold")
    sc.layer("boats", boats, depth=1.0, static=False, twos=True)
    sc.kind("boat", "buoy")
    sc.secondary("boat bob")

    def birds(cv, t):
        for i in range(7):
            x = (40 + i * 37 + t * 18) % 360 - 40
            y = 150 + i * 9 + 5 * math.sin(t * 0.8 + i)
            props.bird(cv, x, y, math.sin(t * 9 + i * 1.3), "ink" if not dark else "slate3")
    sc.layer("birds", birds, depth=0.5, static=False, twos=True)
    sc.kind("bird")
    sc.secondary("birds")

    def fore(cv, t):
        props.rock(cv, -50, 540, 100, 120, "navy", "violet0", "ink")
        props.rock(cv, 186, 540, 140, 136, "navy", "violet0", "ink")
        cv.line([(208, 442), (250, 405), (292, 438)], "ochre")    # warm rim where the low Sun catches the rock
        cv.rect(-48, 404, 104, 6, "brown")                      # a pier deck with posts, lower left
        cv.rect(-48, 404, 104, 1, "tan")
        for x in range(-40, 56, 14):
            cv.rect(x, 410, 3, 100, "soot")
            cv.rect(x, 410, 1, 100, "umber")
        cv.rect(46, 388, 3, 16, "soot")
        cv.rect(45, 386, 5, 3, "gold")
    sc.layer("foreground", fore, depth=1.3)
    sc.kind("foreground rock", "pier", "pier lamp")
    sc.light((47, 387), 24, "gold", 0.7, depth=1.3, flicker=0.1)

    sc.particles("motes", (60, 190, 240, 110), 26, vel=(3, -4), life=6.0,
                 colors=("gold", "cream1", "gold") if tod in ("dusk", "dawn") else ("blue1", "cream1"),
                 sway=(3, 0.3), depth=0.6, twinkle=0.3)
    sc.vignette(0.08, "indigo")
    sc.calm_y = 116
    sc.lights(key="low Sun on the horizon, right of centre" if P("sun") else "Moon high in the sky",
              rim="warm rim on the building edges that face the light",
              practicals=["lit windows", "lighthouse lamp", "pier lamp with its pool on the deck"])

    boxes = {"tower": (tower_x, HORIZON - 4 - tower_h, tower_x + 22, HORIZON - 4),
             "clock": (clock_x - 15, HORIZON - 30 - clock_h, clock_x + 15, HORIZON - 4),
             "lighthouse": (lh_x - 6, HORIZON - 54, lh_x + 6, HORIZON - 9)}
    if subject in boxes:
        b = boxes[subject]
        sc.subject(b, 0.7)
        sc.anchor("subject", ((b[0] + b[2]) / 2, (b[1] + b[3]) / 2), 0.7)
        sc.inside(subject, lambda t, b=b: b, (-48, -48, 318, HORIZON + 4))
    else:
        r = 16 if subject == "sun" else P("moon_r")
        sc.subject(lambda t: (sc.anchors[subject][0](t)[0] - r, sc.anchors[subject][0](t)[1] - r,
                              sc.anchors[subject][0](t)[0] + r, sc.anchors[subject][0](t)[1] + r), 0.04)
        sc.anchor("subject", sc.anchors[subject][0], 0.04)
    for i, (x, y, kind) in enumerate(spots):
        sc.inside(f"boat{i}", lambda t, x=x, y=y: (x - 40, y - 16, x + 40, y + 2), (-60, HORIZON, 340, 480))
