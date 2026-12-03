"""Rope on a snow face: lowering an injured climber, belay friction, a jammed knot, a snow seat, a cut rope.
Figures are faceless climbers (helmet, jacket, limbs); no likeness of real people, no injury, no impact."""
import math

from psl import props

NAME = "bk_rope"
DOC = ("A steep snow face at dusk with two faceless climbers on one rope. Modes: near (close on a seated belayer "
       "with the rope running taut over an edge; glint flashes a knife, cut parts the rope and the free end whips "
       "away; bar fills a free-air fall gauge), face (wide mountain face, the pair descends a route in 20 lowers), "
       "plate (macro of a belay plate: the rope wraps a carabiner and the hand force drops by the capstan factor), "
       "knot (the rope knot slides into the plate and jams while the partner hangs over an edge with air below), "
       "seat (cross-section of a seat dug in snow slipping down in jerky steps with a hold timer), pair (two climbers "
       "on one line, the top one in a seat, glacier far below; drop slides both a little), split (two lanes: hold on, "
       "seat collapses and both icons sink into mist; cut, one icon drops to a crevasse ledge then crawls to camp).")
PARAMS = {
    "mode": ("near", "near, face, plate, knot, seat, pair or split"),
    "tod": ("dusk", "sky: dusk or dawn"),
    "glint": (0.0, "near: knife glint strength 0..1 (animatable)"),
    "cut": (0.0, "near: 0 rope whole, 1 cut and the free end gone (animatable)"),
    "bar": (0.0, "near: share of the 30 m free-air gauge filled 0..1 (animatable)"),
    "air_m": (30.0, "near: gauge height in metres (free air below the edge)"),
    "g": (9.81, "gravity for the gauge speed"),
    "lowers": (0.0, "face: lowers done 0..20 (animatable)"),
    "lowers_total": (20, "face: number of lowers on the route"),
    "wrap": (0.0, "plate: share of one full turn of rope around the carabiner 0..1 (animatable)"),
    "mu": (0.3, "plate: friction coefficient for the capstan factor"),
    "load_n": (686.7, "plate: load on the rope in newtons (model)"),
    "jam": (0.0, "knot: knot travel 0..1, at 1 it is jammed in the plate (animatable)"),
    "slip": (0.0, "seat: 0..1 share of the seat's slide down the slope, taken in jerky steps (animatable)"),
    "clock": (0.0, "seat: hold timer seconds (animatable)"),
    "drop": (0.0, "pair: 0..1 both climbers slide down the face a little (animatable)"),
    "taut": (0.5, "pair: rope vibration 0..1 (animatable)"),
    "left": (0.0, "split: hold-on lane, seat collapse and fall 0..1 (animatable)"),
    "right": (0.0, "split: cut lane, cut and drop to the ledge 0..1 (animatable)"),
    "crawl": (0.0, "split: crawl from the ledge to camp 0..1 (animatable)"),
    "crawl_km": (8.0, "split: crawl distance shown by the counter"),
    "outcome": (0.0, "split: 0..1 lane verdict labels (animatable)"),
    "labels": (1.0, "split: lane titles shown above 0.5, hidden for a close camera (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -2, "zoom": 1.14}, "ease": "inout"}],
    "rope_zoom": [{"f0": 0, "f1": 0.35, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.04}, "ease": "linear"},
                  {"f0": 0.35, "f1": 1, "to": {"anchor": "rope_end", "zoom": 1.7}, "ease": "inout"}],
    "focus_push": [{"f0": 0, "f1": 0.45, "from": {"x": 0, "y": 4, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.06}, "ease": "inout"},
                   {"f0": 0.5, "f1": 1, "to": {"anchor": "focus", "zoom": 1.55}, "ease": "inout"}],
    "tilt_down": [{"f0": 0, "f1": 0.5, "from": {"x": 0, "y": -40, "zoom": 1.25}, "to": {"x": 0, "y": -40, "zoom": 1.25}, "ease": "linear"},
                  {"f0": 0.5, "f1": 1, "to": {"x": 0, "y": 40, "zoom": 1.25}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -30, "y": 0, "zoom": 1.15}, "to": {"x": 30, "y": 0, "zoom": 1.15}, "ease": "inout"}],
    "hold_drift": [{"f0": 0, "f1": 1, "from": {"x": -3, "y": 0, "zoom": 1.02}, "to": {"x": 3, "y": -2, "zoom": 1.05}, "ease": "inout"}],
}
ANCHORS = ["subject", "rope_end", "focus", "belayer", "partner", "top", "bottom", "plate", "knot", "edge", "air_top",
           "air_bottom", "gauge", "hand", "load", "seat", "timer", "lane_l", "lane_r", "camp", "ledge"]
VALUES = ["lowers", "factor", "hold_n", "load_n", "hold_s", "fall_m", "speed_kmh", "crawl_km", "elapsed_s"]

JACKET_A, JACKET_B = ("red", "maroon"), ("orange", "rust")


def _clamp(v, a=0.0, b=1.0):
    return max(a, min(b, v))


def climber(cv, x, y, h, pose="hang", jacket=JACKET_A, t=0.0, lean=0.0, shadow=True):
    """Faceless climber. (x, y) is the harness point. pose: hang, sit, stand, crawl, icon. Returns a box."""
    body, dark = jacket
    s = h / 24.0
    wd = max(1, int(round(2 * s)))
    if shadow and pose in ("sit", "stand", "crawl"):           # cast shadow away from the low light on the left
        cv.ellipse(x + 6 * s, y + 6 * s, 11 * s, 2.4 * s, "blue1")
    if pose == "icon":                                     # lane icon: helmet dot and a jacket block
        cv.rect(x - 3 * s, y - 6 * s, 6 * s, 8 * s, body)
        cv.rect(x - 3 * s, y - 6 * s, 2 * s, 8 * s, dark)
        cv.ellipse(x, y - 9 * s, 3 * s, 3 * s, "gold", outline="ink")
        return (x - 4 * s, y - 12 * s, x + 4 * s, y + 3 * s)
    if pose == "crawl":
        cv.line([(x - 8 * s, y), (x + 6 * s, y - 3 * s)], body, wd + 1)
        cv.line([(x - 8 * s, y), (x - 14 * s, y + 2 * s)], "slate1", wd)
        cv.line([(x + 4 * s, y - 2 * s), (x + 9 * s, y + 3 * s)], dark, wd)
        cv.ellipse(x + 9 * s, y - 5 * s, 3 * s, 3 * s, "gold", outline="ink")
        return (x - 15 * s, y - 9 * s, x + 13 * s, y + 4 * s)
    sway = math.sin(t * 1.3) * 0.08
    if pose == "sit":                                      # leaning back into a seat, legs braced downhill
        a = -0.55 + lean
        hx, hy = x, y
        sx, sy = hx + math.sin(a) * 11 * s, hy - math.cos(a) * 11 * s
        cv.line([(hx, hy), (hx + 7 * s, hy + 3 * s), (hx + 12 * s, hy + 1 * s)], "slate1", wd + 1)
        cv.line([(hx + 12 * s, hy + 1 * s), (hx + 13 * s, hy + 5 * s)], "slate1", wd)
        cv.poly([(hx - 3 * s, hy + 1), (hx + 3 * s, hy + 1), (sx + 3 * s, sy), (sx - 3 * s, sy)], body)
        cv.line([(hx - 3 * s, hy), (sx - 3 * s, sy)], dark, wd)
        cv.line([(sx, sy + 2 * s), (hx + 5 * s, hy - 4 * s), (hx + 8 * s, hy - 3 * s)], dark, wd)
        cv.line([(sx - 1 * s, sy + 3 * s), (hx + 2 * s, hy - 6 * s)], body, wd)          # near arm
        cv.line([(hx - 3 * s, hy), (sx - 3 * s, sy)], "cream1", max(1, wd // 2))      # rim on the lit side
        cv.ellipse(sx - 0.5 * s, sy - 2.4 * s, 2.5 * s, 2.5 * s, "gold", outline="ink")
        cv.rect(sx - 3 * s, sy - 4.4 * s, 5 * s, 1.5 * s, "orange")
        cv.rect(sx + 1.2 * s, sy - 3.8 * s, 1.6 * s, 1.2 * s, "white")        # headlamp: the source of the warm light
        return (hx - 5 * s, sy - 7 * s, hx + 14 * s, hy + 6 * s)
    if pose == "stand":
        cv.line([(x - 2 * s, y), (x - 3 * s, y + 10 * s)], "slate1", wd)
        cv.line([(x + 2 * s, y), (x + 3 * s, y + 10 * s)], "slate1", wd)
        cv.rect(x - 3 * s, y - 9 * s, 6 * s, 10 * s, body)
        cv.rect(x + 1 * s, y - 9 * s, 2 * s, 10 * s, dark)
        cv.rect(x - 3 * s, y - 9 * s, 1 * s, 10 * s, "cream1")
        cv.ellipse(x, y - 11.5 * s, 2.5 * s, 2.5 * s, "gold", outline="ink")
        return (x - 5 * s, y - 16 * s, x + 5 * s, y + 10 * s)
    a = sway                                               # hang: upright under the rope, legs dangling
    lx = math.sin(a) * 8 * s
    cv.line([(x, y), (x - 1 * s + lx, y + 9 * s)], "slate1", wd)
    cv.line([(x + 1 * s, y), (x + 3 * s + lx * 1.2, y + 8 * s)], "slate1", wd)
    cv.rect(x - 3 * s, y - 9 * s, 6 * s, 10 * s, body)
    cv.rect(x + 1 * s, y - 9 * s, 2 * s, 10 * s, dark)
    cv.rect(x - 3 * s, y - 9 * s, 1 * s, 10 * s, "cream1")                 # cool rim on the sky side
    cv.line([(x - 2 * s, y - 8 * s), (x - 1 * s, y - 15 * s)], dark, wd)
    cv.ellipse(x, y - 11.5 * s, 2.5 * s, 2.5 * s, "gold", outline="ink")
    return (x - 5 * s, y - 16 * s, x + 6 * s, y + 10 * s)


def rope(cv, pts, w=2, col="orange"):
    cv.line([(a + 1, b + 1) for a, b in pts], "brown", w)
    cv.line(pts, col, w)


def sag(p0, p1, amt, n=10, wob=0.0, t=0.0):
    out = []
    for i in range(n + 1):
        u = i / n
        x = p0[0] + (p1[0] - p0[0]) * u
        y = p0[1] + (p1[1] - p0[1]) * u + amt * 4 * u * (1 - u)
        x += wob * math.sin(u * math.pi) * math.sin(t * 23 + u * 6)
        out.append((x, y))
    return out


def snow_tex(cv, sc, x, y, w, h, tag="snow"):
    props.noise_tex(cv, x, y, w, h, ("grey4", "blue1"), sc.seed % 97 + len(tag), scale=12, thresholds=(0.58, 0.72))
    r = sc.rng("sastrugi" + tag)
    for _ in range(int(w * h / 420)):                       # wind ripples: short strokes give edges without speckle
        x0, y0 = int(r.integers(x, x + w)), int(r.integers(y, y + h))
        ln = int(r.integers(5, 14))
        cv.line([(x0, y0), (x0 + ln, y0 + int(r.integers(-2, 3)))], "blue1" if ln % 2 else "grey3")


def sky_and_ranges(sc, tod, base=260):
    tones = props.SKY_TONES[tod]
    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, max(base + 40, 300)), depth=0.0)
    sc.particles("stars", (-40, -40, 350, 120), 26, vel=(0, 0), life=9, colors=("cream1",), sway=(0, 0), depth=0.0, twinkle=0.5)
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), 112, 160, 4, tones[:3]), depth=0.1, drift=(2.0, 0))
    def far(cv, t):
        props.mountains(cv, base, max(30, min(120, base - 120)), sc.seed % 300 + 3, tones[3], shade=tones[4], snow="cream0", snow_line=0.5)
        cv.rect(-48, base, 366, 300, tones[3])
        props.noise_tex(cv, -48, base + 4, 366, 300, (tones[4], "rose"), sc.seed % 53 + 9, scale=7, thresholds=(0.55, 0.75))
        r = sc.rng("strata")
        for _ in range(22):                                    # irregular gullies and strata, no repeating grid
            x0, y0 = int(r.integers(-48, 318)), int(r.integers(base + 6, base + 260))
            ln = int(r.integers(14, 60))
            if r.random() < 0.5:
                cv.line([(x0, y0), (x0 - ln // 3, y0 + ln)], tones[4])
            else:
                cv.line([(x0, y0), (x0 + ln, y0 + int(r.integers(-6, 7)))], tones[4])
    sc.layer("far_range", far, depth=0.3)
    sc.kind("sky gradient", "cloud", "far range", "snow cap")


def _common_end(sc, wind=(-26, 4), corners=("left", "right"), pillar=False, big_left=False, px=0):
    def fore(cv, t):
        if pillar:
            cv.poly([(318, 226), (256 - px, 254), (244 - px, 320), (256 - px, 404), (318, 416)], "slate1")
            cv.poly([(318, 236), (262 - px, 262), (270 - px, 268), (318, 248)], "cream1")
            cv.poly([(262 - px, 262), (252 - px, 320), (258 - px, 320), (270 - px, 268)], "slate3")
            props.noise_tex(cv, 262 - px, 280, 56 + px, 120, ("slate2",), 19, scale=6, thresholds=(0.62,))
            for k, (yy, ww) in enumerate(((292, 22), (334, 30), (372, 18))):      # snow ledges
                x0 = 252 - px + (k % 2) * 6
                cv.poly([(x0, yy), (x0 + ww, yy - 3), (x0 + ww + 4, yy + 1), (x0 + 2, yy + 4)], "cream1")
                cv.line([(x0 + 2, yy + 4), (x0 + ww + 4, yy + 1)], "slate3")
            cv.line([(256 - px, 254), (244 - px, 320), (256 - px, 404)], "rose", 2)  # dusk rim on the lit side
            for k in range(5):
                cx = 268 - px + k * 9
                cv.line([(cx, 300 + k * 11), (cx + 4, 318 + k * 11), (cx + 1, 330 + k * 11)], "ink")
        if big_left:
            cv.poly([(-48, 528), (-48, 352), (0, 360), (60, 396), (112, 444), (132, 528)], "white")
            cv.poly([(-48, 362), (0, 370), (60, 404), (54, 410), (-2, 380), (-48, 372)], "blue1")
        if "left" in corners:
            cv.poly([(-48, 528), (-48, 392), (-14, 404), (26, 440), (54, 480), (70, 528)], "white")
            cv.poly([(-48, 404), (-14, 414), (26, 448), (20, 454), (-16, 424), (-48, 414)], "blue1")
            props.rock(cv, -30, 528, 50, 36, "slate1", "slate3", "ink")
        if "right" in corners:
            cv.poly([(318, 528), (318, 396), (284, 410), (240, 450), (214, 528)], "white")
            cv.poly([(318, 408), (284, 420), (244, 456), (250, 460), (288, 430), (318, 418)], "blue1")
            props.rock(cv, 262, 528, 60, 30, "slate1", "slate3", "ink")
    sc.layer("foreground", fore, depth=1.35)
    sc.kind("foreground drift")
    sc.particles("spindrift", (-40, 130, 350, 380), 120, vel=(wind[0] * 1.6, wind[1]), life=3.0, colors=("cream1", "white"), sway=(2, 3), depth=1.15, twinkle=0.2)
    sc.particles("gusts", (0, 130, 400, 350), 70, vel=(wind[0] * 3.2, wind[1] * 2 + 6), life=1.6, colors=("white", "grey3"), sway=(1, 2), depth=1.25, size=2, streak=3)
    sc.vignette(0.12, "navy")
    sc.kind("spindrift")
    sc.secondary("spindrift blowing across")


# ---------------------------------------------------------------- near
def build_near(sc):
    P = sc.P
    sky_and_ranges(sc, P("tod"), base=230)
    belay = (92, 236)
    edge = (226, 372)
    air = float(P("air_m"))
    g = float(P("g"))

    def slope(cv, t):
        cv.poly([(-48, 215), (40, 222), (140, 262), (232, 362), (318, 380), (318, 528), (-48, 528)], "cream1")
        cv.poly([(-48, 215), (40, 222), (140, 262), (232, 362), (240, 376), (140, 280), (40, 236), (-48, 230)], "white")
        snow_tex(cv, sc, -48, 240, 366, 290, "near")
        cv.poly([(232, 362), (318, 380), (318, 392), (238, 378)], "blue1")      # cornice lip shadow
        cv.poly([(-48, 310), (60, 300), (120, 330), (40, 360), (-48, 352)], "grey4")
        props.rock(cv, -20, 470, 60, 30, "slate1", "slate3", "ink")
        props.rock(cv, 170, 520, 70, 34, "slate1", "slate3", "ink")
        r = sc.rng("nr")
        for _ in range(18):
            x, y = int(r.integers(-40, 220)), int(r.integers(270, 470))
            if y > 222 + (x + 48) * 0.45:
                props.rock(cv, x, y, int(r.integers(6, 16)), int(r.integers(3, 7)), "slate2", "grey3", "slate0")
    sc.layer("slope", slope, depth=1.0)
    sc.kind("snow slope", "cornice", "rock")

    def seat(cv, t):
        cv.ellipse(belay[0] + 6, belay[1] + 14, 44, 14, "grey4")
        cv.ellipse(belay[0] + 6, belay[1] + 11, 38, 9, "white")
    sc.layer("seat", seat, depth=1.0)

    def cut_t(t):
        return _clamp(P("cut", t))

    hand = (belay[0] + 28, belay[1] - 10)

    def figure(cv, t):
        c = cut_t(t)
        lean = (-0.05 * math.sin(t * 1.7) - 0.12 * max(0.0, 1.0 - t / 1.2) * math.sin(t * 9)) * (1 - c)
        climber(cv, belay[0], belay[1], 84, "sit", JACKET_B, t, lean=lean - 0.15 * c, shadow=False)
        # rope from the harness through the plate at the hand, taut down to the edge
        tension = 1 - c
        if c < 0.02:
            rope(cv, sag(hand, edge, 3 * (1 - tension), 12, wob=0.6 + 5.0 * max(0.0, 1.0 - t / 1.6), t=t), 3)
        else:
            k = _clamp((c - 0.02) / 0.98)
            cutp = (hand[0] + 14, hand[1] + 9)
            rope(cv, [hand, cutp], 3)
            # free end whips down past the edge and out of frame
            whip = [(cutp[0] + (edge[0] - cutp[0]) * u + 30 * k * math.sin(u * 4 + k * 9),
                     cutp[1] + 8 + (edge[1] - cutp[1]) * u + 260 * k * k * u) for u in [i / 10 for i in range(11)]]
            if k < 0.95:
                rope(cv, whip, 3)
            cv.rect(cutp[0] - 2, cutp[1] - 2, 5, 5, "amber")
        cv.rect(hand[0] - 4, hand[1] - 3, 9, 7, "grey3")                       # belay plate
        cv.rect(hand[0] - 3, hand[1] - 1, 7, 2, "slate1")
        cv.ellipse(hand[0] + 6, hand[1] + 5, 4, 3, "maroon")                    # glove
        gl = P("glint", t)
        if gl > 0.05:
            kx, ky = hand[0] + 12, hand[1] + 4
            cv.line([(kx - 6, ky + 4), (kx + 6, ky - 4)], "grey4", 2)
            cv.line([(kx - 9, ky + 6), (kx - 5, ky + 3)], "umber", 3)
            r = int(3 + 6 * gl * (0.6 + 0.4 * math.sin(t * 9)))
            cv.line([(kx - r, ky - 4), (kx + r, ky - 4)], "white")
            cv.line([(kx, ky - 4 - r), (kx, ky - 4 + r)], "white")
    sc.layer("figure", figure, depth=1.0, static=False)
    sc.kind("climber", "rope", "belay plate", "knife")
    sc.secondary("rope trembling under load", "belayer bracing")
    sc.light((hand[0] + 12, hand[1]), 16, "gold", 0.4, gate=lambda t: 0.2 + 0.8 * P("glint", t))
    sc.light((belay[0] + 10, belay[1] - 24), 40, "gold", 0.72, flicker=0.04)
    sc.size("free-air gauge", air, 200)

    def gauge(cv, t):
        b = _clamp(P("bar", t))
        if b <= 0:
            return
        x0, y0, h = 236, 150, 200
        cv.rect(x0 - 2, y0 - 2, 18, h + 4, "ink")
        cv.rect(x0, y0, 14, h, "slate2")
        fill = int(h * b)
        cv.rect(x0, y0, 14, fill, "amber")
        cv.rect(x0, y0 + fill - 2, 14, 2, "white")
        for k in range(0, 31, 10):
            yy = y0 + int(h * k / 30)
            cv.rect(x0 - 5, yy, 4, 1, "cream1")
    sc.layer("gauge", gauge, depth=1.0, static=False)
    sc.kind("fall gauge")
    sc.value("fall_m", lambda t: air * _clamp(P("bar", t)))
    sc.value("speed_kmh", lambda t: math.sqrt(2 * g * air * _clamp(P("bar", t))) * 3.6)
    sc.anchor("gauge", lambda t: (243, 150 + 200 * _clamp(P("bar", t))))
    sc.anchor("rope_end", lambda t: (hand[0] + 14, hand[1] + 9))
    sc.anchor("hand", hand)
    sc.anchor("focus", hand)
    sc.anchor("belayer", belay)
    sc.anchor("edge", edge)
    sc.anchor("subject", ((belay[0] + edge[0]) / 2, (belay[1] + edge[1]) / 2))
    sc.subject(lambda t: (belay[0] - 40, belay[1] - 44, hand[0] + 24, belay[1] + 28))
    sc.inside("climber", lambda t: (belay[0] - 18, belay[1] - 40, belay[0] + 50, belay[1] + 22), (0, 100, 270, 480))
    sc.lights(key="low dusk sun from the left", rim="warm rim on the helmet", practicals=["knife glint"])
    _common_end(sc, pillar=True)


# ---------------------------------------------------------------- face
def build_face(sc):
    P = sc.P
    sky_and_ranges(sc, P("tod"), base=200)
    route = [(176, 128), (160, 180), (142, 232), (118, 290), (96, 344), (70, 398), (48, 446)]
    total = int(P("lowers_total"))
    seg = []
    for a, b in zip(route, route[1:]):
        seg.append(math.hypot(b[0] - a[0], b[1] - a[1]))
    L = sum(seg)

    def at(d):
        d = _clamp(d, 0, L)
        for (a, b), s in zip(zip(route, route[1:]), seg):
            if d <= s:
                u = d / s
                return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u
            d -= s
        return route[-1]

    def face(cv, t):
        cv.poly([(-48, 528), (-48, 260), (60, 180), (150, 112), (186, 100), (230, 140), (318, 210), (318, 528)], "grey4")
        cv.poly([(150, 112), (186, 100), (230, 140), (318, 210), (318, 528), (210, 528), (200, 300)], "blue1")
        snow_tex(cv, sc, -48, 110, 366, 420, "face")
        r = sc.rng("bands")
        for k in range(7):                                   # rock bands across the face
            y = 170 + k * 46 + int(r.integers(-8, 8))
            x = int(r.integers(-20, 120))
            cv.poly([(x, y), (x + 70, y - 14), (x + 120, y - 10), (x + 60, y + 6)], "slate3")
            cv.poly([(x + 8, y), (x + 70, y - 11), (x + 64, y - 6), (x + 14, y + 3)], "slate2")
        for _ in range(130):                                 # broken rock steps and runnel edges on the shaded face
            x0, y0 = int(r.integers(-40, 300)), int(r.integers(150, 460))
            cv.line([(x0, y0), (x0 + int(r.integers(4, 12)), y0 + int(r.integers(-3, 4)))], "slate3" if x0 % 3 else "white")
        for k in range(5):                                   # couloir runnels
            x0 = 30 + k * 40
            cv.line([(x0 + 60, 150 + k * 10), (x0 - 10, 520)], "grey4")
        cv.line([(-48, 260), (60, 180), (150, 112), (186, 100), (230, 140), (318, 210)], "gold", 2)   # backlit rim
        cv.rect(-48, 470, 366, 60, "grey4")                   # glacier
        for k in range(6):
            cv.rect(-30 + k * 60, 486 + (k % 2) * 10, 30, 2, "indigo")
        for a, b in zip(route, route[1:]):
            for u in range(0, 10, 2):
                p = (a[0] + (b[0] - a[0]) * u / 10, a[1] + (b[1] - a[1]) * u / 10)
                cv.rect(p[0], p[1], 2, 2, "violet1")
    sc.layer("face", face, depth=1.0)
    sc.kind("snow face", "rock band", "couloir", "glacier", "route dots")

    def pos(t):
        k = _clamp(P("lowers", t), 0, total)
        step = L / total
        top = at(math.floor(k) * step)
        frac = k - math.floor(k)
        bot = at((math.floor(k) + frac) * step + 2)
        return top, bot, k

    def pair(cv, t):
        top, bot, k = pos(t)
        cv.ellipse(top[0], top[1] + 3, 7, 2, "blue1")
        cv.ellipse(bot[0] + 4, bot[1] + 6, 5, 1.5, "slate3")          # partner's shadow on the slope
        rope(cv, [(top[0] + 2, top[1] - 2), (bot[0], bot[1] - 6)], 1)
        climber(cv, top[0], top[1], 14, "sit", JACKET_B, t)
        climber(cv, bot[0], bot[1], 13, "hang", JACKET_A, t)
    def plume(cv, t):                                         # spindrift streaming off the summit
        for k in range(14):
            u = ((t * 0.35 + k / 14) % 1.0)
            x = 186 - u * 150
            y = 104 + u * 26 + 6 * math.sin(k * 1.7 + t)
            r_ = 4 + u * 12
            cv.ellipse(x, y, r_, r_ * 0.45, "white" if k % 2 else "cream1")
    sc.layer("plume", plume, depth=1.0, static=False)
    sc.kind("summit plume")
    sc.layer("pair", pair, depth=1.0, static=False)
    sc.kind("climber", "rope")
    sc.secondary("partner swinging on the rope")
    sc.value("lowers", lambda t: math.floor(_clamp(P("lowers", t), 0, total) + 1e-6))
    sc.anchor("belayer", lambda t: pos(t)[0])
    sc.anchor("partner", lambda t: pos(t)[1])
    sc.anchor("rope_end", lambda t: pos(t)[1])
    sc.anchor("focus", lambda t: pos(t)[0])
    sc.anchor("top", route[0])
    sc.anchor("bottom", route[-1])
    sc.anchor("subject", (130, 290))
    sc.light((186, 100), 90, "gold", 0.5)
    sc.subject(lambda t: (30, 100, 240, 470), parts=lambda t: [(pos(t)[0][0] - 10, pos(t)[0][1] - 16, pos(t)[0][0] + 12, pos(t)[0][1] + 6),
                                                               (pos(t)[1][0] - 8, pos(t)[1][1] - 16, pos(t)[1][0] + 8, pos(t)[1][1] + 10)])
    sc.inside("pair", lambda t: (min(pos(t)[0][0], pos(t)[1][0]) - 6, pos(t)[0][1] - 14,
                                 max(pos(t)[0][0], pos(t)[1][0]) + 6, pos(t)[1][1] + 10), (0, 100, 270, 480))
    sc.lights(key="last sun on the summit from the right", rim="gold rim on the summit snow", practicals=["summit glow"])
    _common_end(sc, wind=(-34, 2), pillar=True, px=24)


# ---------------------------------------------------------------- plate
def build_plate(sc):
    P = sc.P
    mu, load = float(P("mu")), float(P("load_n"))
    C = (135, 270)

    sky_and_ranges(sc, P("tod"), base=210)

    def wall(cv, t):                                          # dark rock wall the belay hangs on, the range beyond
        cv.poly([(-48, 528), (-48, 180), (30, 196), (90, 176), (170, 190), (240, 172), (318, 186), (318, 528)], "slate2")
        cv.line([(-48, 180), (30, 196), (90, 176), (170, 190), (240, 172), (318, 186)], "rose", 2)
        props.noise_tex(cv, -48, 196, 366, 332, ("slate3", "grey3"), sc.seed % 41 + 5, scale=8, thresholds=(0.5, 0.7))
        r = sc.rng("cracks")
        for _ in range(30):
            x, y = int(r.integers(-40, 310)), int(r.integers(200, 520))
            cv.line([(x, y), (x + int(r.integers(-8, 9)), y + int(r.integers(6, 18)))], "ink")
        for k in range(6):                                    # snow lodged on small ledges
            x, y = int(r.integers(-40, 280)), int(r.integers(220, 500))
            cv.poly([(x, y), (x + 26, y - 3), (x + 30, y + 1), (x + 2, y + 4)], "grey4")
    sc.layer("wall", wall, depth=0.6, drift=(-10.0, 2.5))
    sc.layer("rock_near", lambda cv, t: (cv.poly([(-48, 528), (-48, 380), (0, 372), (44, 420), (70, 528)], "ink"),
                                         cv.poly([(318, 528), (318, 360), (262, 380), (232, 450), (240, 528)], "ink"),
                                         cv.line([(0, 372), (44, 420)], "rose"), cv.line([(262, 380), (232, 450)], "slate3")),
             depth=1.3)
    sc.kind("rock wall", "near rock", "snow ledge")
    sc.particles("flakes", (-40, 104, 350, 300), 90, vel=(-12, 16), life=4.0, colors=("white", "cream1"), sway=(2, 1), depth=0.9, twinkle=0.2)

    def wrap(t):
        return _clamp(P("wrap", t))

    def factor(t):
        return math.exp(mu * 2 * math.pi * wrap(t))

    def gear(cv, t):
        w = wrap(t)
        # carabiner loop
        cv.ellipse(C[0], C[1] + 30, 30, 52, None, outline="grey1")
        cv.ellipse(C[0], C[1] + 30, 28, 50, None, outline="grey3")
        cv.ellipse(C[0], C[1] + 30, 27, 49, None, outline="grey3")
        # plate
        cv.poly([(C[0] - 46, C[1] - 40), (C[0] + 46, C[1] - 40), (C[0] + 52, C[1] + 6), (C[0] - 52, C[1] + 6)], "grey4", outline="slate1")
        cv.rect(C[0] - 40, C[1] - 36, 80, 4, "white")
        cv.rect(C[0] - 30, C[1] - 26, 18, 26, "slate1")
        cv.rect(C[0] + 12, C[1] - 26, 18, 26, "slate1")
        # load rope from the top, around the carabiner by share w, out to the hand
        rope(cv, [(C[0] - 21, 110), (C[0] - 21, C[1] - 4)], 6)
        n = 24
        pts = []
        for i in range(n + 1):
            a = math.pi + w * 2 * math.pi * i / n
            pts.append((C[0] + 26 * math.cos(a) * 0.9, C[1] + 30 + 46 * math.sin(a) * 0.9 * -1))
        if w > 0.01:
            rope(cv, pts, 6)
        end = pts[-1] if w > 0.01 else (C[0] - 21, C[1] - 4)
        hx, hy = C[0] + 70, C[1] + 130
        rope(cv, [end, (hx, hy)], 6)
        cv.rect(hx - 10, hy - 6, 22, 16, "maroon")             # glove holding the brake end
        cv.rect(hx - 10, hy - 6, 22, 3, "rust")
        # force arrows: load (fixed) and hand (shrinks by the factor)
        la = 150
        cv.line([(C[0] - 52, 116), (C[0] - 52, 116 + la * 0.6)], "red", 4)
        cv.poly([(C[0] - 60, 116 + la * 0.6), (C[0] - 44, 116 + la * 0.6), (C[0] - 52, 116 + la * 0.6 + 12)], "red")
        ha = la * 0.6 / factor(t) * 1.0
        cv.line([(hx + 18, hy + 4), (hx + 18, hy + 4 + max(4, ha))], "amber", 4)
        cv.poly([(hx + 11, hy + 4 + max(4, ha)), (hx + 25, hy + 4 + max(4, ha)), (hx + 18, hy + 16 + max(4, ha))], "amber")
        cv.text(f"{load:.0f} N", C[0] - 80, C[1] - 40, color="cream1", outline="ink", align="center", scale=2)
        cv.text(f"{load / factor(t):.0f} N", C[0] + 60, C[1] + 70, color="cream1", outline="ink", align="center", scale=2)
        if w > 0.97:
            cv.text(f"X{math.exp(mu * 2 * math.pi):.1f}", C[0] + 78, C[1] - 26, color="white", outline="ink", align="center", scale=2)
    sc.layer("gear", gear, depth=1.0, static=False)
    sc.kind("belay plate", "carabiner", "rope", "glove", "force arrow", "dust mote")
    sc.secondary("rope wrapping", "hand arrow shrinking")
    sc.light((C[0] + 10, C[1] - 60), 50, "gold", 0.5, flicker=0.03)
    sc.particles("motes", (0, 100, 270, 300), 20, vel=(2, -3), life=5, colors=("cream1", "gold"), sway=(3, 1), depth=0.9, twinkle=0.4)
    sc.value("factor", factor)
    sc.value("hold_n", lambda t: load / factor(t))
    sc.value("load_n", lambda t: load)
    sc.anchor("plate", C)
    sc.anchor("load", (C[0] - 52, 150))
    sc.anchor("hand", (C[0] + 88, C[1] + 140))
    sc.anchor("focus", (C[0], C[1] + 30))
    sc.anchor("rope_end", (C[0] + 70, C[1] + 130))
    sc.anchor("subject", (C[0], C[1] + 30))
    sc.light((C[0], C[1] - 10), 60, "cream1", 0.6)
    sc.subject(lambda t: (C[0] - 54, C[1] - 44, C[0] + 54, C[1] + 84))
    sc.inside("plate", lambda t: (C[0] - 52, C[1] - 40, C[0] + 52, C[1] + 82), (0, 100, 270, 480))
    sc.lights(key="soft macro light from the upper right", rim="white edge on the plate", practicals=["out of focus snow glare"])
    sc.vignette(0.14, "navy")


# ---------------------------------------------------------------- knot
def build_knot(sc):
    P = sc.P
    sky_and_ranges(sc, P("tod"), base=300)
    plate = (135, 160)
    edge_y = 300
    hang = (150, 340)

    def jam(t):
        return _clamp(P("jam", t))

    def scene(cv, t):
        # upper macro panel
        cv.rect(10, 104, 250, 150, "ink")
        cv.rect(12, 106, 246, 50, "violet1")
        cv.rect(12, 156, 246, 96, "slate1")
        cv.poly([(12, 170), (60, 140), (96, 158), (150, 128), (206, 150), (258, 136), (258, 252), (12, 252)], "grey3")
        cv.line([(12, 170), (60, 140), (96, 158), (150, 128), (206, 150), (258, 136)], "rose")
        cv.poly([(12, 214), (90, 200), (180, 212), (258, 198), (258, 252), (12, 252)], "slate2")
        props.noise_tex(cv, 12, 200, 246, 52, ("slate1", "slate3"), 23, scale=6, thresholds=(0.55, 0.72))
        cv.rect(12, 106, 246, 2, "white")
        # lower: the edge and the air below
        cv.poly([(-48, edge_y), (190, edge_y - 6), (205, edge_y + 4), (-48, edge_y + 22)], "cream1")
        cv.poly([(-48, edge_y + 22), (205, edge_y + 4), (190, edge_y + 18), (-48, edge_y + 40)], "blue1")
        cv.poly([(-48, 446), (100, 430), (318, 446), (318, 528), (-48, 528)], "grey4")
        snow_tex(cv, sc, -48, 432, 366, 96, "kb")
        for k in range(8):
            cv.rect(-30 + k * 44, 452 + (k % 3) * 9, 24, 2, "indigo")
        props.noise_tex(cv, -48, edge_y - 4, 254, 40, ("white", "grey4"), 31, scale=6, thresholds=(0.6, 0.75))
        r = sc.rng("kr")
        for _ in range(14):
            x, y = int(r.integers(14, 250)), int(r.integers(112, 248))
            cv.rect(x, y, int(r.integers(4, 12)), 1, "grey3")
        for k in range(6):
            props.rock(cv, -30 + k * 26, edge_y + 30 + (k % 2) * 6, 22, 10, "slate2", "slate3", "ink")
    sc.layer("panels", scene, depth=1.0)
    sc.kind("macro panel", "edge", "snow below")

    def moving(cv, t):
        j = jam(t)
        shake = (math.sin(t * 40) * 1.5) if j >= 0.98 else 0.0
        # plate in the macro panel
        cv.rect(plate[0] - 28, plate[1] - 16, 56, 32, "grey3")
        cv.rect(plate[0] - 26, plate[1] - 14, 52, 3, "white")
        cv.rect(plate[0] - 18, plate[1] - 8, 12, 18, "slate1")
        # rope runs left to right through the plate; the knot travels from the left into the slot
        vib = 1.5 if j >= 0.98 else 0.6
        rope(cv, [(14 + k * 24, plate[1] + 2 + vib * math.sin(t * 31 + k)) for k in range(11)], 5)
        kx = 30 + (plate[0] - 40 - 30) * j + shake
        cv.ellipse(kx, plate[1] + 2, 9, 7, "orange", outline="brown")
        cv.line([(kx - 5, plate[1] - 3), (kx + 4, plate[1] + 7)], "brown", 2)
        cv.line([(kx - 5, plate[1] + 7), (kx + 4, plate[1] - 3)], "brown", 2)
        if j >= 0.98:
            r = 14 + int(3 * (1 + math.sin(t * 8)))
            cv.ellipse(kx + 4, plate[1] + 2, r, r, None, outline="red")
        # the hanging partner below the edge
        sw = math.sin(t * 1.6) * 10 + math.sin(t * 3.7) * 3
        top = (192, edge_y - 2)
        rope(cv, [top, (hang[0] + sw, hang[1] - 22)], 2)
        tail = [(plate[0] + 28, plate[1] + 4)]
        for k in range(1, 7):
            tail.append((tail[-1][0] + 3 * math.sin(t * 2.3 + k * 0.7), tail[-1][1] + 10))
        rope(cv, tail, 4)
        climber(cv, hang[0] + sw, hang[1], 46, "hang", JACKET_A, t)
    sc.layer("moving", moving, depth=1.0, static=False)

    def fore_rock(cv, t):
        cv.poly([(318, 210), (236, 246), (222, 300), (232, 370), (318, 392)], "slate1")
        cv.poly([(318, 210), (236, 246), (246, 254), (318, 224)], "slate3")
        cv.poly([(236, 246), (222, 300), (230, 300), (244, 254)], "cream0")
        props.noise_tex(cv, 232, 260, 86, 120, ("slate2",), 17, scale=6, thresholds=(0.62,))
    sc.layer("fore_rock", fore_rock, depth=1.3)
    sc.kind("climber", "rope", "knot", "belay plate", "foreground rock")
    sc.secondary("partner swinging below the edge", "knot shaking when jammed")
    sc.light((60, 120), 70, "gold", 0.4)
    sc.anchor("knot", lambda t: (30 + (plate[0] - 40 - 30) * jam(t), plate[1] + 2))
    sc.anchor("plate", plate)
    sc.anchor("partner", lambda t: (hang[0] + math.sin(t * 1.6) * 10, hang[1]))
    sc.size("air below the edge", 30.0, 436 - (hang[1] + 12))
    sc.anchor("edge", (192, edge_y - 2))
    sc.anchor("air_top", (204, hang[1] + 12))
    sc.anchor("air_bottom", (204, 436))
    sc.anchor("focus", (hang[0], hang[1] + 20))
    sc.anchor("rope_end", (hang[0], hang[1] - 14))
    sc.anchor("subject", (135, 280))
    sc.subject(lambda t: (14, 104, 256, hang[1] + 14))
    sc.inside("partner", lambda t: (hang[0] - 14, hang[1] - 32, hang[0] + 16, hang[1] + 24), (0, edge_y, 270, 470))
    sc.lights(key="dusk sky from the left", rim="cool rim on the hanging figure", practicals=["plate highlight"])
    _common_end(sc)


# ---------------------------------------------------------------- seat
def build_seat(sc):
    P = sc.P
    sky_and_ranges(sc, P("tod"), base=170)
    ang = math.radians(28)

    def surf(x):
        return 150 + (x + 48) * math.tan(ang)

    def slip_px(t):
        s = _clamp(P("slip", t))
        steps = 12
        k = math.floor(s * steps)
        frac = s * steps - k
        return 40 * (k + min(1.0, frac * 4)) / steps          # holds, then a quick jerk down

    def section(cv, t):
        cv.poly([(-48, surf(-48)), (318, surf(318)), (318, 528), (-48, 528)], "grey4")
        bands = ["grey3", "blue1", "grey3", "blue0", "grey3"]
        for i, c in enumerate(bands):
            d = 40 + i * 52
            cv.poly([(-48, surf(-48) + d), (318, surf(318) + d), (318, surf(318) + d + 22), (-48, surf(-48) + d + 22)], c)
        snow_tex(cv, sc, -48, 160, 366, 370, "sec")
        cv.line([(-48, surf(-48)), (318, surf(318))], "white", 2)
    sc.layer("section", section, depth=1.0)
    sc.kind("snow strata", "slope surface", "label")

    def moving(cv, t):
        d = slip_px(t)
        dx, dy = d * math.cos(ang), d * math.sin(ang)
        sx, sy = 100 + dx, surf(100) + 6 + dy
        cv.ellipse(sx, sy + 8, 40, 16, "blue1")                # dug seat pocket
        cv.ellipse(sx, sy + 4, 36, 12, "white")
        cv.poly([(sx - 40, sy + 8), (sx - 30, sy + 26), (sx + 30, sy + 26), (sx + 40, sy + 8)], "grey4")
        for k in range(int(d / 5)):                            # scrape marks left behind on the slope
            xx = 100 + k * 5 * math.cos(ang) - 30
            cv.rect(xx, surf(xx) + 22, 6, 2, "slate3")
        climber(cv, sx, sy, 64, "sit", JACKET_B, t, lean=-0.03 * math.sin(t * 2))
        hand = (sx + 26, sy - 12)
        cv.rect(hand[0] - 4, hand[1] - 3, 9, 7, "grey3")
        rope(cv, sag(hand, (318, surf(318) - 4), 2 + 2 * math.sin(t * 2.2), 10, wob=2.4, t=t), 3)
    sc.layer("seat", moving, depth=1.0, static=False)
    sc.kind("climber", "seat pocket", "rope", "scrape mark")
    sc.secondary("seat slipping in steps", "rope trembling")
    sc.particles("crumbs", (100, 230, 160, 160), 60, vel=(18, 16), life=1.4, colors=("white", "grey4", "cream1"), sway=(3, 1), depth=1.0, twinkle=0.0, size=2)

    def spill(cv, t):                                          # a slough of snow sliding down from the seat
        d = slip_px(t)
        for k in range(10):
            u = (t * 0.9 + k / 10) % 1.0
            x = 130 + d * math.cos(ang) + u * 150
            y = surf(x) + 4 + 3 * math.sin(k * 2.1 + t * 3)
            cv.ellipse(x, y, 3 + 5 * u, 2 + 2 * u, "white" if k % 2 else "cream1")
    sc.layer("spill", spill, depth=1.0, static=False)
    sc.kind("snow slough")
    sc.light((30, 120), 100, "rose", 0.4)
    sc.value("hold_s", lambda t: P("clock", t))
    sc.value("elapsed_s", lambda t: P("clock", t))
    sc.anchor("seat", lambda t: (100 + slip_px(t) * math.cos(ang), surf(100) + 6 + slip_px(t) * math.sin(ang)))
    sc.anchor("belayer", lambda t: (100 + slip_px(t) * math.cos(ang), surf(100) - 30 + slip_px(t) * math.sin(ang)))
    sc.anchor("timer", (60, 380))
    sc.anchor("focus", lambda t: (100 + slip_px(t) * math.cos(ang), surf(100) + slip_px(t) * math.sin(ang)))
    sc.anchor("rope_end", (260, surf(260) - 4))
    sc.anchor("subject", (130, surf(130)))
    sc.subject(lambda t: (100 + slip_px(t) * math.cos(ang) - 36, surf(100) - 56 + slip_px(t) * math.sin(ang),
                          100 + slip_px(t) * math.cos(ang) + 40, surf(100) + 28 + slip_px(t) * math.sin(ang)))
    sc.inside("seat", lambda t: (60 + slip_px(t), surf(100) - 60, 150 + slip_px(t), surf(100) + 40), (0, 100, 270, 480))
    sc.light(lambda t: (100 + slip_px(t) * math.cos(ang), surf(100) - 24 + slip_px(t) * math.sin(ang)), 50, "gold", 1.0)
    sc.lights(key="low dusk light from the left", rim="pale rim on the snow strata", practicals=["sky glow"])
    _common_end(sc, pillar=True)


# ---------------------------------------------------------------- pair
def build_pair(sc):
    P = sc.P
    sky_and_ranges(sc, P("tod"), base=240)
    top0, bot0 = (96, 168), (176, 360)
    lip = (196, 300)

    def off(t):
        return 26 * _clamp(P("drop", t))

    def face(cv, t):
        cv.poly([(-48, 528), (-48, 140), (40, 150), (120, 186), (210, 300), (196, 312), (190, 528)], "cream1")
        cv.poly([(196, 312), (210, 300), (230, 306), (214, 330)], "blue1")      # overhang lip
        cv.poly([(190, 528), (196, 312), (214, 330), (204, 528)], "blue0")
        snow_tex(cv, sc, -48, 150, 250, 380, "pf")
        cv.rect(-48, 450, 366, 80, "grey4")                                     # glacier far below
        for k in range(7):
            cv.rect(-20 + k * 48, 462 + (k % 3) * 12, 26, 3, "indigo")
        props.mountains(cv, 452, 30, 77, "grey3", shade="slate3", snow="white")
    sc.layer("face", face, depth=1.0)
    sc.kind("snow face", "overhang", "glacier", "crevasse slit")

    def figs(cv, t):
        o = off(t)
        a = (top0[0], top0[1] + o)
        b = (bot0[0], bot0[1] + o)
        cv.ellipse(a[0], a[1] + 6, 16, 5, "blue1")
        rope(cv, sag((a[0] + 14, a[1] - 4), (lip[0], lip[1] + o * 0.2), 0, 8, wob=1.2 * P("taut", t), t=t), 2)
        rope(cv, [(lip[0], lip[1] + o * 0.2), (b[0] + math.sin(t * 1.4) * 6 + math.sin(t * 3.1) * 2, b[1] - 14)], 2)
        sw = math.sin(t * 1.4) * 6 + math.sin(t * 3.1) * 2
        climber(cv, a[0], a[1], 28, "sit", JACKET_B, t, lean=-0.06 * math.sin(t * 2.3))
        climber(cv, b[0] + sw, b[1], 24, "hang", JACKET_A, t)
        for k in range(8):                                     # ice chips knocked off the lip by the rope
            u = (t * 0.7 + k / 8) % 1.0
            cv.rect(lip[0] + 4 + 6 * math.sin(k * 1.9), lip[1] + 6 + u * 200, 2, 2, "white" if k % 2 else "cream1")
    sc.layer("figs", figs, depth=1.0, static=False)
    sc.kind("climber", "rope")
    sc.secondary("rope humming under load", "partner swaying")
    sc.light((60, 130), 90, "gold", 0.45)
    sc.light(lambda t: (top0[0] + 4, top0[1] - 16 + off(t)), 30, "gold", 0.6)
    sc.anchor("belayer", lambda t: (top0[0], top0[1] + off(t)))
    sc.anchor("partner", lambda t: (bot0[0], bot0[1] + off(t)))
    sc.anchor("top", lambda t: (60, top0[1] + off(t)))
    sc.anchor("bottom", lambda t: (60, bot0[1] + off(t)))
    sc.anchor("edge", lip)
    sc.size("rope between the climbers", 45.72, bot0[1] - top0[1])
    sc.anchor("focus", lambda t: (top0[0], top0[1] + off(t)))
    sc.anchor("rope_end", lambda t: (bot0[0], bot0[1] - 14 + off(t)))
    sc.anchor("subject", (140, 270))
    sc.subject(lambda t: (70, top0[1] - 30 + off(t), 215, bot0[1] + 20 + off(t)))
    sc.inside("pair", lambda t: (80, top0[1] - 28 + off(t), 200, bot0[1] + 12 + off(t)), (0, 100, 270, 480))
    sc.lights(key="dusk light from the left", rim="warm rim on both helmets", practicals=["sky glow"])
    _common_end(sc, pillar=True)


# ---------------------------------------------------------------- split
def build_split(sc):
    P = sc.P
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, 300), depth=0.0)
    sc.particles("stars", (-40, -40, 350, 120), 20, vel=(0, 0), life=9, colors=("cream1",), sway=(0, 0), depth=0.0, twinkle=0.5)

    def far(cv, t):
        props.mountains(cv, 230, 90, 41, tones[3], shade=tones[4], snow="cream0")
        cv.rect(-48, 230, 366, 300, tones[3])
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), 120, 200, 5, tones[:3]), depth=0.1, drift=(5.0, 0))
    sc.layer("far_range", far, depth=0.3)
    sc.kind("sky gradient", "far range", "cloud")
    camp = (196, 444)
    ledge = (232, 392)
    BL, BR = (40, 196), (174, 196)          # belayers (seats)
    PL, PR = (100, 318), (234, 318)         # partners hanging over each lane's edge
    MIST = 402

    def lane_bg(cv, x0):
        cv.poly([(x0, 528), (x0, 160), (x0 + 50, 172), (x0 + 112, 300), (x0 + 106, 312), (x0 + 96, 528)], "grey4")
        props.noise_tex(cv, x0, 165, 112, 360, ("blue1", "grey3"), 13 + x0, scale=6, thresholds=(0.55, 0.72))
        cv.poly([(x0 + 106, 312), (x0 + 112, 300), (x0 + 126, 306), (x0 + 114, 324)], "blue1")
        r = sc.rng(f"lr{x0}")
        for _ in range(6):
            props.rock(cv, x0 + int(r.integers(4, 80)), int(r.integers(230, 390)), 10, 5, "slate2", "grey3", "slate0")

    def lanes(cv, t):
        lane_bg(cv, 4)
        lane_bg(cv, 139)
        # right lane: crevasse below the edge, the ledge inside it, glacier and camp
        cv.rect(139, 420, 127, 108, "grey4")
        cv.poly([(212, 352), (230, 346), (258, 352), (250, 380), (254, 404), (240, 432), (228, 432), (220, 400), (224, 378)], "blue0")
        cv.poly([(222, 356), (232, 352), (250, 356), (244, 380), (247, 402), (238, 428), (230, 428), (226, 400), (229, 378)], "indigo")
        cv.line([(214, 352), (230, 346), (258, 352)], "white", 2)
        cv.rect(222, ledge[1], 26, 4, "white")
        cv.poly([(camp[0] - 14, camp[1]), (camp[0] + 14, camp[1]), (camp[0], camp[1] - 18)], "amber", outline="brown")
        cv.rect(camp[0] - 2, camp[1] - 8, 4, 8, "brown")
        cv.rect(133, 100, 8, 428, "ink")
    sc.layer("lanes", lanes, depth=1.0)

    def titles(cv, t):
        if P("labels", t) > 0.5:
            cv.text("HOLD ON", 68, 112, color="cream1", outline="ink", align="center", scale=2)
            cv.text("CUT", 203, 112, color="amber", outline="ink", align="center", scale=2)
    sc.layer("titles", titles, depth=1.0, static=False)
    sc.kind("lane slope", "crevasse", "ledge", "camp tent", "lane label", "rock")
    sc.light(camp, 34, "gold", 0.8, flicker=0.08, gate=lambda t: 0.3 + 0.7 * _clamp(P("crawl", t)))
    sc.light((60, 150), 70, "gold", 0.35)

    def left_pos(t):
        L = _clamp(P("left", t))
        slide = _clamp(L / 0.3)                         # the seat gives and slides first
        fall = _clamp((L - 0.3) / 0.7)
        a = (BL[0] + 40 * slide + 30 * fall, BL[1] + 50 * slide + 260 * fall * fall)
        b = (PL[0], PL[1] + 40 * slide + 200 * fall * fall)
        return a, b

    def right_state(t):
        R, C = _clamp(P("right", t)), _clamp(P("crawl", t))
        return R, C

    def crawl_path(C):
        pts = [ledge, (236, 420), (222, 440), camp]
        u = C * 3
        k = min(2, int(u))
        f = u - k
        return [pts[i] for i in range(k + 1)], (pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f)

    def acts(cv, t):
        a, b = left_pos(t)
        if a[1] < MIST + 10:
            rope(cv, [(a[0] + 10, a[1] - 6), (b[0], b[1] - 20)], 2)
            climber(cv, a[0], a[1], 34, "sit", JACKET_B, t)
        climber(cv, b[0], b[1], 32, "hang", JACKET_A, t)
        cv.rect(4, MIST, 127, 126, "grey3")             # mist band hides the fall (cut away before anything lands)
        cv.rect(4, MIST, 127, 3, "white")
        off = int(t * 30)
        for k in range(4):
            x = 30 + (k * 36 + off) % 144 - 10
            if 26 <= x <= 110:
                cv.ellipse(x, MIST + 14 + (k % 2) * 8, 24, 10, "grey4")
                cv.ellipse(x + 6, MIST + 40 + (k % 3) * 6, 22, 9, "white")
        R, C = right_state(t)
        climber(cv, BR[0], BR[1], 34, "sit", JACKET_B, t)
        hand = (BR[0] + 12, BR[1] - 4)
        if R < 0.05:
            rope(cv, [hand, (PR[0] - 12, 300), (PR[0], PR[1] - 20)], 2)
            climber(cv, PR[0], PR[1], 32, "hang", JACKET_A, t)
        else:
            sw_ = math.sin(t * 2.6)
            mid = (hand[0] + 8 + 5 * sw_, hand[1] + 16)
            stub = (hand[0] + 6 + 14 * sw_, hand[1] + 32)
            rope(cv, [hand, mid, stub], 2)
            if C <= 0:
                u = _clamp((R - 0.05) / 0.95)
                y = PR[1] + (ledge[1] - PR[1]) * u * u
                climber(cv, PR[0], y, 26 if u > 0.6 else 32, "hang", JACKET_A, t)
            else:
                done, p = crawl_path(C)
                for q0, q1 in zip(done + [p], (done + [p])[1:]):
                    for k in range(0, 10, 2):
                        cv.rect(q0[0] + (q1[0] - q0[0]) * k / 10, q0[1] + (q1[1] - q0[1]) * k / 10, 2, 2, "amber")
                climber(cv, p[0], p[1], 26, "crawl", JACKET_A, t)
        o = _clamp(P("outcome", t))
        if o > 0.5 and P("labels", t) > 0.5:
            cv.text("BOTH FALL", 68, 250, color="cream1", outline="ink", align="center", scale=2)
            cv.text("BOTH LIVE", 203, 250, color="amber", outline="ink", align="center", scale=2)
    sc.layer("acts", acts, depth=1.0, static=False)
    sc.kind("climber", "rope", "crawl path", "mist band")
    sc.secondary("cut rope end swinging", "camp glow", "partners swaying")
    sc.value("crawl_km", lambda t: float(P("crawl_km")) * _clamp(P("crawl", t)))
    sc.anchor("lane_l", (68, 300))
    sc.anchor("lane_r", (203, 300))
    sc.anchor("camp", camp)
    sc.anchor("ledge", ledge)
    sc.anchor("rope_end", (BR[0] + 24, BR[1] + 12))
    sc.anchor("focus", (BR[0] + 24, BR[1] + 12))
    sc.anchor("belayer", BR)
    sc.anchor("subject", (135, 300))

    def parts(t):
        a, b = left_pos(t)
        R, C = right_state(t)
        out = [(BR[0] - 8, BR[1] - 26, BR[0] + 30, BR[1] + 12)]
        if a[1] < MIST:
            out.append((a[0] - 8, a[1] - 26, a[0] + 30, a[1] + 12))
        if b[1] < MIST:
            out.append((b[0] - 8, b[1] - 24, b[0] + 10, b[1] + 16))
        out.append((camp[0] - 16, camp[1] - 20, camp[0] + 16, camp[1] + 2))
        return out
    sc.subject(lambda t: (8, 160, 262, 470), parts=parts)
    sc.inside("lanes", lambda t: (4, 160, 266, 470), (0, 100, 270, 480))
    sc.lights(key="dusk sky above both lanes", rim="cream edge on the lane slopes", practicals=["camp lantern"])
    _common_end(sc, wind=(-20, 3), corners=("right",), big_left=True)
    sc.particles("lane_snow", (0, 130, 300, 330), 110, vel=(-40, 22), life=2.0, colors=("white", "cream1"), sway=(2, 2), depth=1.2, size=2, streak=2)


MODES = {"near": build_near, "face": build_face, "plate": build_plate, "knot": build_knot, "seat": build_seat,
         "pair": build_pair, "split": build_split}


def build(sc):
    sc.calm_y = 104
    mode = sc.P("mode")
    if mode not in MODES:
        raise KeyError(f"bk_rope: unknown mode {mode}; use one of {sorted(MODES)}")
    MODES[mode](sc)
    sc.info["sim"] = {"plate": "capstan factor e^(mu phi)", "near": "free fall v = sqrt(2 g h)"}.get(mode, "geometry")
