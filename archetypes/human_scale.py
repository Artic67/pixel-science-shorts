"""Human-scale comparison: a person beside things drawn to one common scale, with a height ruler."""
import math

from psl import props

NAME = "human_scale"
DOC = ("A line-up drawn to scale on open ground: a walking, idling person (1.7 m) next to up to 3 items "
       "(tower, tree, house, rocket, whale, drop, ball, block, lighthouse). A ruler on the left marks heights. "
       "All sizes come from height_m, so the picture is the comparison.")
PARAMS = {
    "items": ([{"kind": "tree", "height_m": 20, "label": "OAK"}], "list of {kind, height_m, label, color?}; 1 to 3 items"),
    "human": (True, "show the person"),
    "walk": (True, "the person walks in during the first 2 seconds, then stands and looks up"),
    "tod": ("day", "sky: day, dusk, dawn, night"),
    "ruler": (True, "height ruler with ticks"),
    "span_m": (0, "metres shown from ground to the top of the frame area; 0 fits the tallest item"),
    "sun": (0.5, "sun glow strength (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -4, "zoom": 1.12}, "ease": "inout"}],
    "tilt_up": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 44, "zoom": 1.2}, "to": {"x": 0, "y": -36, "zoom": 1.2}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -30, "y": 6, "zoom": 1.08}, "to": {"x": 30, "y": 6, "zoom": 1.08}, "ease": "inout"}],
    "human_zoom": [{"f0": 0, "f1": 0.5, "from": {"anchor": "human", "y": -20, "zoom": 1.9}, "to": {"anchor": "human", "y": -20, "zoom": 1.9}},
                   {"f0": 0.5, "f1": 1, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "inout"}],
}
ANCHORS = ["subject", "human", "human_top", "item0_top", "item0_base", "item1_top", "item1_base", "item2_top", "item2_base"]
VALUES = []
GROUND = 410
TOP = 112                      # tallest item reaches this y


def _item(cv, kind, x, base, h, color=None):
    """Draw one item with its base at (x, base) and total height h px. Returns half-width."""
    h = max(3.0, h)
    if kind == "tree":
        props.tree(cv, x, base, h, kind="round")
        return h * 0.36
    if kind == "pine":
        props.tree(cv, x, base, h, kind="pine")
        return h * 0.3
    if kind == "tower":
        w = max(8, int(h * 0.16))
        props.tower(cv, x - w // 2, base, w, int(h * 0.94), body=color or "blue0", edge="cream0", spire=h > 60)
        return w / 2
    if kind == "house":
        w = max(8, int(h * 1.2))
        props.house(cv, x - w // 2, base, w, int(h * 0.68), "cream0", "rust")
        return w / 2
    if kind == "lighthouse":
        props.lighthouse(cv, x, base, int(h * 0.82))
        return 5
    if kind == "rocket":
        w = max(6, h * 0.14)
        cv.rect(x - w / 2, base - h * 0.86, w, h * 0.78, "cream1")
        cv.rect(x + w / 2 - 2, base - h * 0.86, 2, h * 0.78, "grey3")
        cv.poly([(x - w / 2, base - h * 0.86), (x + w / 2, base - h * 0.86), (x, base - h)], "red")
        cv.poly([(x - w / 2, base - h * 0.08), (x - w, base), (x - w / 2, base)], "red")
        cv.poly([(x + w / 2, base - h * 0.08), (x + w, base), (x + w / 2, base)], "red")
        cv.rect(x - w / 2, base - h * 0.5, w, max(1, h * 0.03), "slate1")
        cv.ellipse(x, base - h * 0.66, max(1, w * 0.25), max(1, w * 0.25), "sky")
        cv.rect(x - w / 2 + 1, base - h * 0.08, w - 2, h * 0.08, "slate1")
        return w
    if kind == "whale":
        L = h * 3.2
        cv.ellipse(x, base - h * 0.5, L / 2, h * 0.5, color or "blue0")
        cv.ellipse(x - L * 0.05, base - h * 0.3, L * 0.42, h * 0.28, "grey4")
        cv.poly([(x + L * 0.42, base - h * 0.5), (x + L * 0.62, base - h * 0.95), (x + L * 0.58, base - h * 0.1)], color or "blue0")
        cv.px(x - L * 0.36, base - h * 0.6, "ink")
        return L / 2
    if kind == "drop":
        r = h * 0.38
        cv.ellipse(x, base - r, r, r, "sky", outline="teal")
        cv.poly([(x - r * 0.75, base - r * 1.5), (x + r * 0.75, base - r * 1.5), (x, base - h)], "sky")
        cv.ellipse(x - r * 0.3, base - r * 1.2, max(1, r * 0.25), max(1, r * 0.3), "cream1")
        return r
    if kind == "ball":
        r = h / 2
        cv.ellipse(x, base - r, r, r, color or "rust", outline="maroon")
        cv.ellipse(x - r * 0.3, base - r * 1.3, max(1, r * 0.25), max(1, r * 0.2), "salmon")
        return r
    w = max(6, h * 0.5)                                       # block
    cv.rect(x - w / 2, base - h, w, h, color or "ochre")
    cv.rect(x - w / 2, base - h, w, 2, "gold")
    cv.rect(x + w / 2 - 2, base - h, 2, h, "gold")
    cv.rect(x - w / 2, base - h, 1, h, "brown")
    return w / 2


def build(sc):
    sc.calm_y = 104
    sc.lights(key='Sun on the right', rim='light edge on the right side of every item', practicals=['Sun disc with glow'])
    P, pal = sc.P, sc.pal
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    items = list(P("items"))[:3]
    tallest = max([float(i["height_m"]) for i in items] + [1.7])
    span = float(P("span_m")) or tallest
    ppm = (GROUND - TOP) / span                                # pixels per metre
    human_h = max(7.0, 1.7 * ppm)
    n = len(items)
    hx = 52
    xs = [hx + 60 + (i + 0.5) * (270 - hx - 76) / n for i in range(n)]

    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, GROUND + 4), depth=0.0)
    if tod in ("day", "dusk", "dawn"):
        sun_at = (222, 150 if tod == "day" else 330)
        sc.layer("sun", lambda cv, t: (cv.ellipse(*sun_at, 14, 14, "gold"), cv.ellipse(*sun_at, 11, 11, "cream1")), depth=0.03)
        sc.light(sun_at, 120, "gold" if tod == "day" else "orange", 1.0, depth=0.03, gate=lambda t: P("sun", t))
    else:
        sc.particles("stars", (-40, -40, 350, 260), 60, vel=(0, 0), life=9, colors=("cream1", "blue1"), sway=(0, 0), depth=0.0, twinkle=0.4)
        sc.layer("moon", lambda cv, t: cv.ellipse(222, 150, 12, 12, "cream0"), depth=0.03)
        sc.light((222, 150), 90, "blue1", 0.45, depth=0.03)
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), 130, 300, 6, tones[:3]), depth=0.12, drift=(1.4, 0))

    def far(cv, t):
        props.mountains(cv, GROUND + 2, 110, sc.seed % 887 + 3, tones[3], shade=tones[4], snow="cream1")
    sc.layer("mountains", far, depth=0.25)

    def hills(cv, t):
        props.mountains(cv, GROUND + 2, 40, sc.seed % 691 + 11, "green1" if tod != "night" else "green0", shade="green0", rough=0.6)
    sc.layer("hills", hills, depth=0.5)
    sc.kind("sky gradient", "sun", "cloud", "mountain", "snow cap", "hill")

    def ground(cv, t):
        cv.rect(-48, GROUND, cv.w, 130, "green0")
        cv.rect(-48, GROUND, cv.w, 3, "green2")
        cv.rect(-48, GROUND + 3, cv.w, 5, "green1")
        props.noise_tex(cv, -48, GROUND + 8, cv.w, 120, ("green1", "deep"), sc.seed % 60, scale=14, thresholds=(0.58, 0.72))
        r = sc.rng("tufts")
        for _ in range(60):
            x, y = int(r.integers(-48, 318)), int(r.integers(GROUND + 6, 520))
            cv.rect(x, y, 1, 2, "green2")
        cv.rect(-48, GROUND + 40, cv.w, 14, "ochre")           # a path across the foreground
        cv.rect(-48, GROUND + 40, cv.w, 1, "tan")
        for _ in range(40):
            cv.px(int(r.integers(-48, 318)), int(r.integers(GROUND + 41, GROUND + 53)), "brown")
        if P("ruler"):
            rx = 16
            cv.rect(rx, TOP - 8, 2, GROUND - TOP + 8, "cream1")
            cv.rect(rx - 1, TOP - 8, 1, GROUND - TOP + 8, "ink")
            step = _nice(span / 6)
            m = 0.0
            while m <= span * 1.02:
                y = GROUND - m * ppm
                cv.rect(rx + 2, y, 6, 1, "cream1")
                cv.rect(rx + 2, y + 1, 6, 1, "ink")
                if m > 0:
                    cv.text(f"{m:g}", rx + 10, y - 2, color="cream1", outline="ink")
                m += step
            cv.text("M", rx - 3, TOP - 18, color="amber", outline="ink")
        for i, (x, it) in enumerate(zip(xs, items)):
            h = float(it["height_m"]) * ppm
            cv.ellipse(x + 4, GROUND + 2, max(6, min(60, h * 0.3)), 3, "deep")
            _item(cv, it["kind"], x, GROUND, h, it.get("color"))
            if it.get("label"):
                cv.text(str(it["label"]).upper(), x, GROUND + 14, color="cream1", outline="ink", align="center")
    sc.layer("ground_items", ground, depth=1.0)
    sc.kind("grass", "path", "ruler", "ruler tick", "item label", *{it["kind"] for it in items})
    for i in range(3):
        j = min(i, n - 1)
        sc.anchor(f"item{i}_top", (xs[j], GROUND - float(items[j]["height_m"]) * ppm))
        sc.anchor(f"item{i}_base", (xs[j], GROUND))

    def hpos(t):
        if P("walk") and t < 2.0:
            return -20 + (hx + 20) * min(1.0, t / 2.0), True
        return hx, False

    def person(cv, t):
        x, walking = hpos(t)
        cv.ellipse(x + 2, GROUND + 2, max(3, human_h * 0.2), 2, "deep")
        props.human(cv, x, GROUND, human_h, t, mode="walk" if walking else "look_up", look=0, facing=1)
        if human_h < 14:                                        # a tiny person gets a marker so nobody misses them
            cv.poly([(x - 3, GROUND - human_h - 9), (x + 3, GROUND - human_h - 9), (x, GROUND - human_h - 4)], "amber")
    if P("human"):
        sc.layer("person", person, depth=1.0, static=False, twos=True)
        sc.kind("person")
        sc.secondary("walk cycle", "figure idle")
        sc.inside("person", lambda t: (hpos(t)[0] - 4, GROUND - human_h, hpos(t)[0] + 4, GROUND), (-48, TOP - 20, 290, GROUND + 1))
    sc.anchor("human", lambda t: (hpos(t)[0], GROUND - human_h / 2))
    sc.anchor("human_top", lambda t: (hpos(t)[0], GROUND - human_h))
    sc.event(2.0, "person arrives")

    def birds(cv, t):
        for i in range(3):
            x = (20 + i * 31 + t * 16) % 360 - 40
            props.bird(cv, x, 190 + i * 14 + 5 * math.sin(t + i), math.sin(t * 9 + i), "ink" if tod != "night" else "slate3")
    sc.layer("birds", birds, depth=0.6, static=False, twos=True)
    sc.kind("bird")
    sc.particles("pollen", (0, 220, 270, 180), 24, vel=(5, -2), life=7, colors=("cream1", "gold"), sway=(3, 0.3), depth=0.9, twinkle=0.3)

    def fore(cv, t):
        for i, x in enumerate(range(-44, 320, 11)):
            sway = round(1.5 * math.sin(t * 1.6 + i * 0.8))
            cv.line([(x, 532), (x + sway, 508 - (i % 3) * 6)], "green0", 2)
            cv.line([(x + 4, 532), (x + 4 + sway, 516 - (i % 2) * 5)], "green1", 1)
    sc.layer("fore_grass", fore, depth=1.3, static=False, twos=True)
    sc.kind("foreground grass")
    sc.secondary("grass sway", "birds", "cloud drift")
    sc.vignette(0.1, "indigo")
    big = max(range(n), key=lambda i: float(items[i]["height_m"]))
    hb = float(items[big]["height_m"]) * ppm
    sc.anchor("subject", (xs[big], GROUND - hb / 2))
    sc.subject((min(hx, xs[0]) - 14, GROUND - max(hb, human_h), xs[-1] + 20, GROUND))
    for i, (x, it) in enumerate(zip(xs, items)):
        sc.inside(f"item{i}", lambda t, x=x, it=it: (x - 2, GROUND - float(it["height_m"]) * ppm, x + 2, GROUND), (0, TOP - 4, 270, GROUND + 1))
    sc.info["sim"] = "common scale: %.3g px per metre" % ppm
    for it in items:
        sc.size(str(it.get("label") or it["kind"]), float(it["height_m"]), float(it["height_m"]) * ppm, "main")
    if P("human"):
        sc.size("person", 1.7, human_h, "main", symbol=human_h > 1.7 * ppm + 0.5)


def _nice(x):
    e = 10 ** math.floor(math.log10(max(x, 1e-9)))
    for m in (1, 2, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e
