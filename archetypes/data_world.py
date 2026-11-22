"""Data as world: a bar chart built from stacked pixel objects on a quay, under an open sky."""
import math

from psl import props
from psl.font import font
from psl.ease import EASES

NAME = "data_world"
DOC = ("Numbers as things: each bar is a column of stacked objects (crates, coins, drops, blocks, clocks) that "
       "drop in one by one and settle. Up to 4 bars with labels on plinths. The shown value of a bar is its "
       "revealed share of the real value, so counters read the data itself.")
PARAMS = {
    "bars": ([{"label": "A", "value": 10, "icon": "crate"}, {"label": "B", "value": 25, "icon": "crate"}],
             "list of {label, value, icon: crate|coin|drop|block|clock|sphere|meter, color?}; 1 to 4 bars"),
    "unit_per_icon": (0, "value one object stands for; 0 picks it so the tallest bar has 12 objects"),
    "reveal": (1.0, "0..1 share of every bar that has dropped in (animatable); without a motion track the bars build over the first 60% of the scene"),
    "tod": ("dusk", "sky: dusk, night, dawn, day"),
    "lamp": (0.5, "street lamp strength (animatable)"),
    "glass_rain": (0.0, "rain running down the glass in front of the lens (an extra foreground plane) 0..1; 0 is off"),
    "spot": ([], "bar indices lit by a warm spotlight from above (gated by lamp)"),
    "cloud_band": ([110, 250], "[top, bottom] y of the cloud bank"),
    "shake": (0.0, "px: landed objects jitter sideways by shake x value / largest value, and a live wiggle trace "
                   "above each bar has the same share of amplitude; 0 is off"),
    "drop_px": (120, "px each object falls before it lands; 0 grows it in place on the bar top (nothing floats above)"),
    "fore_bushes": ([], "foreground corner bushes kept in frame (a depth plane): list of 'left' and/or 'right'"),
    "spot_gain": (1.0, "strength of the spotlights in spot (0.4 keeps a small bright object readable inside its glow)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 8, "zoom": 1.0}, "to": {"x": 0, "y": -4, "zoom": 1.12}, "ease": "inout"}],
    "rise": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 44, "zoom": 1.15}, "to": {"x": 0, "y": -20, "zoom": 1.15}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -28, "y": 10, "zoom": 1.1}, "to": {"x": 28, "y": 10, "zoom": 1.1}, "ease": "inout"}],
    "tall_bar_zoom": [{"f0": 0, "f1": 0.4, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                      {"f0": 0.4, "f1": 1, "to": {"anchor": "subject", "zoom": 1.5}, "ease": "inout"}],
}
ANCHORS = ["subject", "bar0_top", "bar1_top", "bar2_top", "bar3_top", "bar0_base", "bar1_base", "bar2_base", "bar3_base"]
VALUES = ["bar0", "bar1", "bar2", "bar3"]
GROUND = 400
ICON = 16
COLORS = [("teal", "sky", "indigo"), ("rust", "orange", "maroon"), ("green1", "green2", "green0"), ("ochre", "gold", "brown")]


def _icon(cv, kind, x, y, cols, squash=0.0):
    """One stacked object, 16 px wide, its base at y. squash 0..1 flattens it for the landing frame."""
    body, lit, dark = cols
    h = int(round(13 * (1 - 0.25 * squash)))
    w = int(round(14 * (1 + 0.15 * squash)))
    x0 = int(x - w // 2)
    if kind == "sphere":                                 # a shaded gold sphere, 18 px across
        props.sphere(cv, x, y - 9, 9, seed=7, land=("gold", "ochre", "brown"), sea=(body, "ochre", "brown"),
                     land_share=0.2, scale=4)
        return 18
    if kind == "meter":                                  # a wide flat meter segment with a gap above it
        cv.rect(x - 15, y - 8, 30, 8, body)
        cv.rect(x - 15, y - 8, 30, 2, lit)
        cv.rect(x - 15, y - 1, 30, 1, dark)
        return 10
    if kind == "coin":
        cv.ellipse(x, y - 3, w // 2, 3, dark)
        cv.ellipse(x, y - 5, w // 2, 3, "gold")
        cv.ellipse(x, y - 5, w // 2 - 2, 2, "cream0")
        return 7
    if kind == "drop":
        cv.ellipse(x, y - 6, 6, 6, body, outline=dark)
        cv.poly([(x - 4, y - 9), (x + 4, y - 9), (x, y - 15)], body)
        cv.ellipse(x - 2, y - 8, 2, 2, lit)
        return 14
    if kind == "clock":
        cv.rect(x0, y - h, w, h, dark)
        cv.ellipse(x, y - h // 2 - 1, 5, 5, "cream1", outline="soot")
        cv.line([(x, y - h // 2 - 1), (x + 3, y - h // 2 - 3)], "red")
        cv.line([(x, y - h // 2 - 1), (x, y - h // 2 - 5)], "soot")
        return h
    cv.rect(x0, y - h, w, h, body)
    cv.rect(x0, y - h, w, 2, lit)
    cv.rect(x0 + w - 2, y - h, 2, h, lit)
    cv.rect(x0, y - 1, w, 1, dark)
    cv.rect(x0, y - h, 1, h, dark)
    if kind == "crate":
        cv.line([(x0 + 2, y - h + 3), (x0 + w - 3, y - 3)], dark)
        cv.line([(x0 + 2, y - 3), (x0 + w - 3, y - h + 3)], dark)
    else:
        cv.rect(x0 + 3, y - h + 4, w - 7, 2, dark)
    return h


def build(sc):
    sc.calm_y = 104
    sc.lights(key='dusk sky behind the skyline', rim='lit top and right edges of every stacked object', practicals=['two street lamps with pools on the quay', 'lit windows'])
    P, pal = sc.P, sc.pal
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    bars = list(P("bars"))[:4]
    nb = len(bars)
    vmax = max(float(b["value"]) for b in bars)
    unit = float(P("unit_per_icon")) or vmax / 12.0
    counts = [max(1, int(round(float(b["value"]) / unit))) for b in bars]
    step_h = {"coin": 7, "drop": 14, "sphere": 18, "meter": 10}.get
    xs = [135 + (i - (nb - 1) / 2) * (56 if nb > 2 else 84) for i in range(nb)]

    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, GROUND), depth=0.0)
    if tod in ("dusk", "night"):
        sc.particles("stars", (-40, -40, 350, 220), 50, vel=(0, 0), life=9, colors=("cream1", "blue1"), sway=(0, 0), depth=0.0, twinkle=0.4)
    cb0, cb1 = (int(v) for v in P("cloud_band"))
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), cb0, cb1, 6, tones[:3]), depth=0.12, drift=(1.5, 0))

    def far(cv, t):
        props.mountains(cv, GROUND, 90, sc.seed % 911 + 4, tones[3], shade=tones[4], snow="grey4")
        r = sc.rng("sky")
        x = -40
        while x < 320:
            w, h = int(r.integers(10, 22)), int(r.integers(24, 70))
            props.tower(cv, x, GROUND, w, h, body=tones[4], edge=tones[0], rng=r, lit_share=0.4, spire=h > 55)
            x += w + int(r.integers(2, 9))
    sc.layer("skyline", far, depth=0.35)
    sc.kind("sky gradient", "cloud", "mountain", "skyline tower", "lit window")

    def quay(cv, t):
        cv.rect(-48, GROUND, cv.w, 130, "slate2")
        cv.rect(-48, GROUND, cv.w, 3, "grey1")
        for y in range(GROUND + 3, 530, 12):
            off = 12 if (y // 12) % 2 else 0
            cv.rect(-48, y, cv.w, 1, "slate1")
            for x in range(-48 + off, 320, 24):
                cv.rect(x, y, 1, 12, "slate1")
        props.noise_tex(cv, -48, GROUND + 3, cv.w, 126, ("slate3",), sc.seed % 50, scale=12, thresholds=(0.62,))
        for i, (x, b) in enumerate(zip(xs, bars)):
            cv.rect(x - 22, GROUND - 10, 44, 10, "grey0")
            cv.rect(x - 22, GROUND - 10, 44, 2, "cream0")
            cv.rect(x - 24, GROUND - 2, 48, 4, "slate1")
            lab = str(b["label"]).upper()               # 40 px labels; a label wider than its slot goes on two rows
            room = (56 if nb > 2 else 84) - 6
            rows = [lab] if font("label8").width(lab) * 2 <= room else lab.split(" ", 1)
            if all(font("label8").width(r_) * 2 <= room for r_ in rows):
                for j, r_ in enumerate(rows):
                    cv.text(r_, x, GROUND + 8 + 13 * j, color="cream1", outline="ink", align="center", scale=2)
        for lx in (12, 258):
            cv.rect(lx, GROUND - 70, 2, 70, "slate0")
            cv.rect(lx - 4, GROUND - 74, 10, 5, "slate0")
            cv.rect(lx - 2, GROUND - 70, 6, 3, "gold")
    sc.layer("quay", quay, depth=1.0)
    sc.kind("quay stone", "plinth", "bar label", "street lamp")
    for lx in (13, 259):
        sc.light((lx, GROUND - 66), 60, "gold", 1.0, flicker=0.06, seed=lx, gate=lambda t: P("lamp", t))

    def revealed(t):
        if "reveal" in sc.tracks:
            return max(0.0, min(1.0, P("reveal", t)))
        return max(0.0, min(1.0, t / (sc.dur * 0.6)))

    total = max(counts)
    shake = float(P("shake"))
    drop = float(P("drop_px"))

    def jig(i, t):                                       # live sideways shake, its size a share of the bar's value
        a = shake * float(bars[i]["value"]) / vmax
        return a * (math.sin(t * 13.0 + i) * 0.7 + math.sin(t * 7.3 + 2 * i) * 0.3)

    def stack(cv, t):
        prog = revealed(t) * total                       # objects landed so far, same pace for every bar
        for i, (x0_, b) in enumerate(zip(xs, bars)):
            x = x0_ + (round(jig(i, t)) if shake else 0)
            cols = COLORS[i % 4] if not b.get("color") else (b["color"], "cream0", "ink")
            kind = b.get("icon", "crate")
            y = GROUND - 10
            for k in range(counts[i]):
                age = prog - k
                if age <= 0:
                    break
                h = step_h(kind, 13)
                if age < 1 and drop <= 0:                # grows in place on top of the bar
                    _icon(cv, kind, x, y, cols, squash=max(0.0, 1.0 - age))
                elif age < 1:                            # falling in, then a squash on landing
                    fall = (1 - EASES["in"](min(1.0, age * 1.25))) * drop
                    sq = max(0.0, (age - 0.8) / 0.2)
                    _icon(cv, kind, x, y - fall, cols, squash=sq)
                else:
                    settle = 1.0 if age > 1.4 or drop <= 0 else 0.0
                    _icon(cv, kind, x + (0 if settle else round(math.sin(age * 20))), y, cols)
                y -= h
    sc.layer("stacks", stack, depth=1.0, static=False, twos=True)
    sc.kind(*{b.get("icon", "crate") for b in bars})
    sc.secondary("objects dropping in", "landing squash")
    if shake:
        def traces(cv, t):                               # a scrolling wiggle trace over each bar: its shaking
            for i, x in enumerate(xs):
                a = shake * 2.2 * float(bars[i]["value"]) / vmax
                y0 = top(i, t)[1] - 16
                pts = [(x - 20 + k, y0 + a * (math.sin((t * 40 - k) * 0.55 + i) * 0.7
                                             + math.sin((t * 40 - k) * 0.29 + 2 * i) * 0.3)) for k in range(41)]
                cv.line([(x - 21, y0), (x + 21, y0)], "slate1")
                cv.line(pts, "ink", 3)
                cv.line(pts, "cream1" if not bars[i].get("color") else bars[i]["color"], 1)
        sc.layer("shake_traces", traces, depth=1.0, static=False)
        sc.kind("wiggle trace")
        sc.secondary("bars shaking live")
    for i in sorted(int(j) for j in P("spot")):
        if i < nb:
            sc.light(lambda t, i=i: (xs[i], top(i, t)[1] - 10), 46, "gold", 0.9 * float(P("spot_gain")), gate=lambda t: 0.6 + 0.4 * P("lamp", t))

    def top(i, t):
        h = step_h(bars[i].get("icon", "crate"), 13)
        shown = min(counts[i], revealed(t) * total)
        return xs[i], GROUND - 10 - int(shown) * h
    for i in range(4):
        j = min(i, nb - 1)
        sc.anchor(f"bar{i}_top", lambda t, j=j: top(j, t))
        sc.anchor(f"bar{i}_base", (xs[j], GROUND - 10))
        sc.value(f"bar{i}", lambda t, j=j: float(bars[j]["value"]) * min(1.0, revealed(t) * total / counts[j]))
    tall = counts.index(max(counts))
    sc.anchor("subject", lambda t: (xs[tall], GROUND - 10 - (GROUND - 10 - top(tall, t)[1]) / 2))
    for k in range(1, total + 1):
        tk = k / total * sc.dur * 0.6
        if "reveal" not in sc.tracks and k % max(1, total // 6) == 0:
            sc.event(tk, "object lands")
    sc.info["sim"] = "stack count from the data values"

    sc.particles("dust", (0, 200, 270, 190), 30, vel=(3, -3), life=6, colors=("gold", "cream1"), sway=(3, 0.3), depth=0.9, twinkle=0.3)

    def fore(cv, t):
        props.rock(cv, -52, 530, 70, 40, "slate0", "slate1", "ink")
        cv.rect(246, 478, 80, 52, "slate0")
        cv.rect(246, 478, 80, 2, "slate3")
        cv.rect(256, 462, 30, 16, "soot")
        cv.rect(256, 462, 30, 2, "slate3")
    sc.layer("foreground", fore, depth=1.3)
    sc.kind("foreground crate")
    if sc.P("fore_bushes"):
        sides = tuple(sc.P("fore_bushes"))
        sc.layer("fore_bushes", lambda cv, t: props.corner_bushes(cv, t, sides, top=GROUND - 40, k=0.9), depth=1.3)
        sc.kind("foreground bush", "leaf texture")
    sc.vignette(0.12, "navy")
    if float(sc.P("glass_rain")) > 0:
        amt = float(sc.P("glass_rain"))
        props.glass_rain_layer(sc, amt)
    hmax = max(counts[i] * step_h(bars[i].get("icon", "crate"), 13) for i in range(nb))
    sc.subject(lambda t: (xs[0] - 22, GROUND - 14 - hmax, xs[-1] + 22, GROUND))
    for i in range(nb):
        sc.inside(f"bar{i}", lambda t, i=i: (xs[i] - 9, top(i, t)[1], xs[i] + 9, GROUND - 10), (0, 96, 270, GROUND))
