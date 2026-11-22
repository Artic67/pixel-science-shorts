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
    "damper_inset": (False, "round inset beside the tower top: a sphere hung inside it swinging from a rest mark, with a swing bracket"),
    "inset_ball_m": (5.5, "damper_inset: sphere diameter in metres"),
    "inset_travel_m": (1.0, "damper_inset: swing from rest in metres (the bracket length)"),
    "inset_ppm": (6.0, "damper_inset: px per metre inside the inset (one shared scale for sphere and swing)"),
    "inset_period_s": (6.6, "damper_inset: swing period in seconds"),
    "inset_style": ("round", "damper_inset: round (small round inset) or panel (large panel, >= 40% of the frame width, "
                             "with a 1 m ruler, a 1.7 m person on the deck and a record mark that stays once the sphere "
                             "reaches full travel; all at inset_ppm)"),
    "inset_peak_s": (2.4, "damper_inset panel: film second when the sphere reaches full travel"),
    "inset_in_s": (0.5, "damper_inset panel: film second the panel opens"),
    "tower_style": ("box", "box (generic lit tower) or stepped (teal tower of flared stacked sections, Taipei-like)"),
    "violet_storm": (False, "tod storm only: blue-violet storm sky, clouds and water instead of neutral greys"),
}
VIOLET_STORM_SKY = [(0.0, "indigo"), (0.3, "violet0"), (0.6, "violet1"), (0.85, "mauve"), (1.0, "rose")]
VIOLET_STORM_TONES = ("grey4", "mauve", "violet1", "mauve", "violet1", "violet1")


def _stepped_tower(cv, cx, base, h):
    """Teal tower of flared stacked sections on a slate podium with a spire, base at y = base, h px to the tip."""
    s = h / 356.0
    segs = [(0, 30, 40, 36, "slate3"), (30, 132, 22, 19, "teal")]
    y = 132
    for _ in range(8):
        segs.append((y, y + 17, 17, 23, "teal"))
        y += 17
    segs += [(y, y + 14, 15, 12, "teal"), (y + 14, y + 26, 9, 7, "slate3")]
    roof = y + 26
    for y0, y1, w0, w1, col in segs:
        a, b = base - y0 * s, base - y1 * s
        cv.poly([(cx - w0 * s, a), (cx + w0 * s, a), (cx + w1 * s, b), (cx - w1 * s, b)], col, outline="slate1")
        cv.line([(cx + w0 * s - 1, a - 1), (cx + w1 * s - 1, b + 1)], "sky")
        if col == "teal" and y1 - y0 < 30:
            cv.line([(cx - w0 * s + 1, a - 1), (cx + w0 * s - 1, a - 1)], "blue1")
    cv.line([(cx, base - roof * s), (cx, base - h)], "grey4")
    cv.px(cx, base - h, "red")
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
    vstorm = tod == "storm" and bool(P("violet_storm"))
    if vstorm:
        tones = VIOLET_STORM_TONES
    dark = tod in ("dusk", "night", "storm")
    rng = sc.rng("town")
    subject = P("subject")
    tower_x, tower_h = 118, int(P("tower_h"))
    clock_x, clock_h = 58, 104
    lh_x = 232

    if vstorm:
        sc.layer("sky", lambda cv, t: cv.vgrad(-cv.ox, -48, cv.w, HORIZON + 50, VIOLET_STORM_SKY), depth=0.0)
    else:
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
        if tower_h and P("tower_style") == "stepped":
            _stepped_tower(cv, tower_x + 11, HORIZON - 4, tower_h)
        elif tower_h:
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

    if P("damper_inset") and tower_h:
        _damper_inset(sc, (tower_x + 11, HORIZON - 4 - tower_h))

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


def _damper_inset(sc, top):
    """A round inset next to the tower top: the sphere hangs on cables and swings from a dashed rest mark; a bracket
    under it spans the swing. Sphere and bracket share one px-per-metre (inset_ppm) and are declared as sizes."""
    P = sc.P
    if P("inset_style") == "panel":
        return _damper_panel(sc, top)
    ppm = float(P("inset_ppm"))
    d_px, s_px = float(P("inset_ball_m")) * ppm, float(P("inset_travel_m")) * ppm
    cx, cy, R = top[0] + 66, top[1] + 52, 34
    T = float(P("inset_period_s"))

    def inset(cv, t):
        off = s_px * math.sin(2 * math.pi * t / T)
        cv.line([(top[0] + 3, top[1] + 3), (cx - R * 0.7, cy - R * 0.7)], "cream0")         # leader to the tower top
        cv.ellipse(cx, cy, R + 2, R + 2, "slate0")
        cv.ellipse(cx, cy, R, R, "taupe", outline="cream1")
        cv.ellipse(cx, cy + 10, R - 6, R - 14, "grey1")                                     # floor in shadow
        cv.rect(cx - 22, cy - 24, 44, 4, "slate2")                                          # beam the cables hang from
        cv.rect(cx - 22, cy - 24, 44, 1, "grey4")
        r = d_px / 2
        by = cy + 2
        for o in (-6, 6):
            cv.line([(cx + o, cy - 20), (cx + off + o * 0.8, by - r + 2)], "slate1")
        for yy in range(int(cy - 14), int(cy + 22), 4):                                    # dashed rest mark
            cv.px(cx, yy, "cream1")
            cv.px(cx, yy + 1, "cream1")
        props.sphere(cv, cx + off, by, r, seed=7, land=("gold", "ochre", "brown"), sea=("gold", "ochre", "brown"),
                     land_share=0.2, scale=4)
        y = cy + 24                                                                       # swing bracket, rest to max
        cv.line([(cx, y), (cx + s_px, y)], "gold")
        cv.line([(cx, y - 2), (cx, y + 2)], "gold")
        cv.line([(cx + s_px, y - 2), (cx + s_px, y + 2)], "gold")
    sc.layer("damper_inset", inset, depth=0.7, static=False)
    sc.light((cx, cy - 10), 30, "gold", 0.5, depth=0.7)
    sc.size("damper sphere diameter (inset)", float(P("inset_ball_m")), d_px, "inset")
    sc.size("sphere swing from rest (inset bracket)", float(P("inset_travel_m")), s_px, "inset")
    sc.kind("damper inset", "inset sphere", "swing bracket")
    sc.secondary("inset sphere swing")
    sc.anchor("inset", (cx, cy), 0.7)


def _damper_panel(sc, top):
    """Large panel beside the tower: the sphere swings out to full travel against a 1 m ruler, a 1.7 m person stands on
    the deck, and a record mark stays at full travel. One px-per-metre (inset_ppm) for sphere, ruler, swing and person."""
    from psl.font import font
    P = sc.P
    ppm = float(P("inset_ppm"))
    r = float(P("inset_ball_m")) * ppm / 2
    s_px = float(P("inset_travel_m")) * ppm
    hp = round(1.7 * ppm)
    T, t_pk, t_in = float(P("inset_period_s")), float(P("inset_peak_s")), float(P("inset_in_s"))
    pw, ph = 120, 136
    x0, y0 = 270 - pw - 8, 104                       # panel box, right side, under the caption rows
    cx = x0 + 10 + r                                 # sphere rest x
    by = y0 + 14 + r + 6                             # sphere centre
    deck = by + r + 8
    ruler_y = deck + 10
    pxp = x0 + pw - 10                               # person x

    def off(t):                                      # swing: full travel (rightwards) at t_pk, period T
        return s_px * math.cos(2 * math.pi * (t - t_pk) / T)

    def panel(cv, t):
        if t < t_in:
            return
        cv.line([(top[0] + 3, top[1] + 3), (x0, y0 + 20)], "cream0")                      # leader to the tower top
        cv.rect(x0 - 2, y0 - 2, pw + 4, ph + 4, "slate0")
        cv.vgrad(x0, y0, pw, ph, [(0.0, "ochre"), (0.5, "tan"), (1.0, "taupe")])
        cv.frame(x0 - 1, y0 - 1, pw + 2, ph + 2, "cream1")
        cv.rect(x0, y0 + 6, pw, 4, "slate2")                                                # beam
        cv.rect(x0, y0 + 6, pw, 1, "grey4")
        o = off(t)
        for k in (-8, -3, 3, 8):                                                             # cables
            cv.line([(cx + k, y0 + 10), (cx + o + k * 0.8, by - r + 3)], "slate1")
        for yy in range(int(y0 + 12), int(deck), 4):                                       # dashed rest line
            cv.rect(cx, yy, 1, 2, "cream1")
        props.sphere(cv, cx + o, by, r, seed=7, land=("gold", "ochre", "brown"), sea=("gold", "ochre", "brown"),
                     land_share=0.2, scale=4)
        cv.rect(x0, deck, pw, 3, "slate1")                                                  # deck
        cv.rect(x0, deck, pw, 1, "grey4")
        props.human(cv, pxp, deck, hp, t, mode="idle", facing=-1)
        reached = t >= t_pk - 0.05
        mark = cx + s_px                                                                     # 1 m ruler from rest
        cv.rect(cx, ruler_y, s_px + 1, 3, "cream1")
        for k in range(11):
            xx = round(cx + s_px * k / 10)
            cv.rect(xx, ruler_y + 3, 1, 3 if k in (0, 5, 10) else 1, "cream1")
        w1 = font("label8").width("1 M") * 2
        cv.rect(mark + 1, ruler_y - 8, w1 + 7, 18, "slate0")
        cv.text("1 M", mark + 4, ruler_y - 4, color="cream1", outline="slate0", scale=2)   # "0" merged away: the ruler starts at rest
        if reached:                                                                          # record mark stays
            cv.rect(round(mark), y0 + 12, 1, ruler_y - y0 - 12, "rust")
            cv.poly([(mark, y0 + 12), (mark + 8, y0 + 15), (mark, y0 + 18)], "rust", outline="slate0")
            w = font("label8").width("RECORD") * 2
            rx_ = min(mark + 10, x0 + pw - w - 5)
            cv.rect(rx_ - 4, y0 + 6, w + 8, 18, "slate0")
            cv.text("RECORD", rx_, y0 + 10, color="gold", outline="slate0", scale=2)
    sc.layer("damper_inset", panel, depth=1.0, static=False)
    sc.light((cx, y0 + 16), 40, "gold", 0.5)
    sc.size("damper sphere diameter (inset)", float(P("inset_ball_m")), 2 * r, "inset")
    sc.size("sphere swing from rest (inset ruler)", float(P("inset_travel_m")), s_px, "inset")
    sc.size("person on the deck (inset)", 1.7, hp, "inset")
    sc.kind("damper inset", "inset sphere", "swing ruler", "record mark", "inset person")
    sc.secondary("inset sphere swing")
    sc.event(t_in, "panel opens")
    sc.event(t_pk, "record mark")
    sc.anchor("inset", (x0 + pw / 2, y0 + ph / 2))
    sc.anchor("record", (cx + s_px, y0 + 12))

