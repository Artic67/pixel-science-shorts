"""Human-scale comparison: a person beside things drawn to one common scale, with a height ruler."""
import math

import numpy as np

from psl import props
from psl.font import font

NAME = "human_scale"
DOC = ("A line-up drawn to scale at dusk under five parallax layers (hazed far range, snow range, hills, treeline, "
       "foreground): a person (1.7 m, realistic proportions with a two-frame idle) next to up to 3 items "
       "(tower, tree, house, rocket, whale, drop, ball, marble, steel_ball, block, cube, wirecube, cloudcube, lighthouse; "
       "an item may set x and lift_m). A ruler marks heights from 0 at the ground. A zoom callout can magnify one item "
       "with a 1 cm bar. All sizes come from height_m and are measured back from the pixels by the scale gate.")
PARAMS = {
    "items": ([{"kind": "tree", "height_m": 20, "label": "OAK"}], "list of {kind, height_m, label, color?}; 1 to 3 items"),
    "human": (True, "show the person"),
    "walk": (True, "the person walks in during the first 2 seconds, then stands and looks up"),
    "tod": ("day", "sky: day, dusk, dawn, night"),
    "ruler": (True, "height ruler with ticks"),
    "span_m": (0, "metres shown from ground to the top of the frame area; 0 fits the tallest item"),
    "sun": (0.5, "sun glow strength (animatable)"),
    "glass_rain": (0.0, "rain running down the glass in front of the lens (an extra foreground plane) 0..1; 0 is off"),
    "human_x": (52, "x where the person stands (they walk in from the left)"),
    "walk_s": (2.0, "seconds the walk-in takes"),
    "sun_at": (None, "[x, y] of the sun or moon; null keeps the default spot"),
    "ball_light": (None, "[x, y] light direction for ball and steel_ball items (e.g. [0.55, -0.45] for a sun at the upper "
                         "right); null keeps the default upper-left light"),
    "fore_bushes": ([], "foreground corner bushes kept in frame (a depth plane): list of 'left' and/or 'right'"),
    "lamp_x": (None, "x of a street lamp with a warm pool of light (a practical); null for none"),
    "ruler_x": (16, "x of the height ruler"),
    "ruler_side": ("right", "side of the ruler its numbers sit on: right or left"),
    "inset": (0.0, "zoom callout 0..1 (animatable): a ring that magnifies one item, with a 1 cm scale bar inside"),
    "inset_item": (1, "index of the item the callout magnifies"),
    "inset_at": ([150, 200], "[x, y] centre of the callout"),
    "inset_r": (38, "callout radius in px; the item fills about half of it"),
    "treeline": (True, "a row of trees and a farmhouse on the near hill line (a mid-depth parallax layer)"),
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


def _item(cv, kind, x, base, h, color=None, light=None):
    """Draw one item with its base at (x, base) and total height h px. Returns half-width."""
    if kind == "marble":                                      # clear glass sphere, true size (a single pixel when tiny)
        r = h / 2
        if r < 1.0:
            cv.px(x, base - r, "cream1")
        elif r < 2.5:
            cv.ellipse(x, base - r, r, r, "blue1")
            cv.px(x, base - h, "cream1")
        else:
            _glass_sphere(cv, x, base - r, r)
        return max(r, 0.5)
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
    if kind == "steel_ball":                                  # shaded steel sphere of welded plates on a cradle
        r = h / 2
        kw = {"light": tuple(light)} if light else {}
        props.sphere(cv, x, base - r, r, seed=7, land=("gold", "ochre", "brown"), sea=(color or "gold", "ochre", "brown"),
                     land_share=0.2, scale=5, **kw)
        if light:                                             # a sphere, not a disc: soft mid band and a hot spot
            _sphere_light(cv, x, base - r, r, light)
        for k in range(1, 10):
            yy = base - 2 * r + k * 2 * r / 10
            hw = math.sqrt(max(r * r - (yy - base + r) ** 2, 0))
            cv.line([(x - hw + 2, yy), (x + hw - 2, yy)], "ochre")
        cv.rect(x - r * 0.45, base - 4, r * 0.9, 4, "slate1")
        return r
    if kind == "ball":
        r = h / 2
        cv.ellipse(x, base - r, r, r, color or "rust", outline="maroon")
        cv.ellipse(x - r * 0.3, base - r * 1.3, max(1, r * 0.25), max(1, r * 0.2), "salmon")
        return r
    if kind in ("wirecube", "cloudcube"):                     # thin amber wireframe, translucent fill, true to the ruler
        w = h
        d = max(2.0, h * 0.22)
        x0, ft = x - (w + d) / 2, base - w
        back = [(x0 + d, ft - d), (x0 + w + d, ft - d), (x0 + w + d, base - d), (x0 + d, base - d)]
        if kind == "cloudcube":                               # a fair-weather cumulus filling the box, sun at upper right
            _cumulus(cv, x0 + 2, base - 4, w + d - 4, w * 0.92)
        else:
            cv.poly([(x0, ft), (x0 + w, ft), (x0 + w + d, ft - d), (x0 + d, ft - d)], "cream1", alpha=70)
            cv.poly([(x0 + w, ft), (x0 + w + d, ft - d), (x0 + w + d, base - d), (x0 + w, base)], "ochre", alpha=70)
            cv.rect(x0, ft, w, w, "amber", alpha=46)
        if w >= 40:                                           # faint grid on the front face, a tenth of the edge
            for k in range(1, 10):
                for j in range(0, int(w), 3):
                    cv.px(x0 + k * w / 10, ft + j, "gold", alpha=110)
                    cv.px(x0 + j, ft + k * w / 10, "gold", alpha=110)
        for (ax, ay), (bx, by) in zip(back, back[1:] + back[:1]):       # hidden edges dotted
            n = int(max(abs(bx - ax), abs(by - ay)) // 3)
            for k in range(0, n + 1, 2):
                cv.px(ax + (bx - ax) * k / max(n, 1), ay + (by - ay) * k / max(n, 1), "ochre")
        cv.line([(x0, base), (x0 + d, base - d)], "ochre")
        cv.line([(x0, ft), (x0 + w, ft), (x0 + w, base), (x0, base), (x0, ft)], "amber")
        cv.line([(x0, ft), (x0 + d, ft - d), (x0 + w + d, ft - d), (x0 + w, ft)], "amber")
        cv.line([(x0 + w + d, ft - d), (x0 + w + d, base - d), (x0 + w, base)], "amber")
        return (w + d) / 2
    if kind == "cube":                                        # shaded cube: front, lit top, dark side, grid
        w = h                                                 # front face is h x h (true to the ruler)
        d = max(2.0, h * 0.22)                                # the top and side faces add depth above and to the right
        x0, ft = x - (w + d) / 2, base - w
        body = color or "grey3"
        cv.poly([(x0, ft), (x0 + w, ft), (x0 + w + d, ft - d), (x0 + d, ft - d)], "cream0")
        cv.poly([(x0 + w, ft), (x0 + w + d, ft - d), (x0 + w + d, base - d), (x0 + w, base)], "slate2")
        cv.rect(x0, ft, w, w, body)
        if w >= 24:
            props.noise_tex(cv, x0 + 1, ft + 1, w - 2, w - 2, (body, "grey2"), int(w) % 97, scale=9, thresholds=(0.62, 0.8))
            props.noise_tex(cv, x0 + w + 1, ft + 1, d - 2, w - d - 2, ("slate2", "slate1"), int(w) % 89, scale=7, thresholds=(0.5, 0.7))
            for k in range(1, 5):                             # faint grid: the cube is made of smaller cubes
                cv.line([(x0 + k * w / 5, ft + 1), (x0 + k * w / 5, base - 1)], "grey2")
                cv.line([(x0 + 1, ft + k * w / 5), (x0 + w - 1, ft + k * w / 5)], "grey2")
                cv.line([(x0 + k * w / 5, ft), (x0 + k * w / 5 + d, ft - d)], "grey4")
        cv.line([(x0, ft), (x0 + w, ft), (x0 + w + d, ft - d), (x0 + d, ft - d), (x0, ft)], "gold")
        cv.line([(x0 + w, ft), (x0 + w, base)], "gold")
        cv.line([(x0 + w + d, ft - d), (x0 + w + d, base - d), (x0 + w, base)], "slate1")
        cv.rect(x0, ft, 1, w, "brown")
        return (w + d) / 2
    w = max(6, h * 0.5)                                       # block
    cv.rect(x - w / 2, base - h, w, h, color or "ochre")
    cv.rect(x - w / 2, base - h, w, 2, "gold")
    cv.rect(x + w / 2 - 2, base - h, 2, h, "gold")
    cv.rect(x - w / 2, base - h, 1, h, "brown")
    return w / 2


def _cumulus(cv, x, base, w, h):
    """Pixel cumulus (shared with terrain_diorama through props.cumulus)."""
    props.cumulus(cv, x, base, w, h)


def _glass_sphere(cv, cx, cy, r):
    """A clear glass (water) sphere lit from the upper right: the backdrop seen upside down through it (light
    below, dark above), a bright Fresnel rim, a caustic on the far lower left, a specular highlight."""
    ri = int(round(r))
    a = cv.get()
    yy, xx = np.mgrid[-ri:ri + 1, -ri:ri + 1]
    d2 = xx * xx + yy * yy
    inside = d2 <= ri * ri
    X0, Y0 = int(round(cx)) - ri + cv.ox, int(round(cy)) - ri + cv.oy
    ys, xs = np.where(inside)
    Y, X = ys + Y0, xs + X0
    ok = (Y >= 0) & (Y < cv.h) & (X >= 0) & (X < cv.w)
    yv, xv = yy[inside][ok], xx[inside][ok]
    Y, X = Y[ok], X[ok]
    col = np.zeros((len(Y), 3), np.uint8)
    col[:] = cv.pal.c("violet1")[:3]
    upper = yv < -0.1 * ri                                     # inverted view: the lit land shows in the top
    col[upper] = cv.pal.c("rose")[:3]
    seam = (np.abs(yv + 0.1 * ri) < 2) & ((xv + yv) % 2 == 0)
    col[seam] = cv.pal.c("rose")[:3]
    col[(yv < -0.45 * ri) & ((xv + yv) % 2 == 0)] = cv.pal.c("salmon")[:3]
    rim = d2[inside][ok] >= (ri - 2) ** 2
    col[rim] = cv.pal.c("blue1")[:3]
    shade_rim = rim & ((xv + yv) > 0.2 * ri) & (yv > 0)        # lower right rim turns away into shade
    col[shade_rim] = cv.pal.c("slate2")[:3]
    a[Y, X, :3] = col
    a[Y, X, 3] = 255
    cv.set(a)
    cv.arc(cx, cy, r * 0.72, r * 0.72, 115, 160, "gold", max(1, int(r / 10)))        # caustic, far side from the sun
    cv.arc(cx, cy, r * 0.84, r * 0.84, 195, 235, "cream0", 1)                         # window reflection
    cv.ellipse(cx + r * 0.36, cy - r * 0.40, max(1, r * 0.22), max(1, r * 0.14), "cream1")  # specular highlight
    cv.px(cx + r * 0.12, cy - r * 0.62, "cream1")
    cv.ellipse(cx, cy, r, r, outline="ink")


def _sphere_light(cv, cx, cy, r, light):
    """Extra round shading on a lit sphere: a dithered mid band inside the lit area and a small hot spot."""
    lx, ly = light
    lz = math.sqrt(max(0.05, 1 - lx * lx - ly * ly))
    ri = int(round(r))
    y, x = np.mgrid[-ri:ri + 1, -ri:ri + 1].astype(np.float32)
    d2 = x * x + y * y
    z = np.sqrt(np.clip(ri * ri - d2, 0, None))
    ndl = (x * lx + y * ly + z * lz) / max(ri, 1)
    inside = d2 <= ri * ri - 2 * ri
    chk = ((x + y) % 2 == 0)
    a = cv.get()
    X0, Y0 = int(round(cx)) - ri + cv.ox, int(round(cy)) - ri + cv.oy
    for mask, col in (((ndl > 0.36) & (ndl < 0.52) & chk & inside, "ochre"),
                      ((ndl > 0.955) & inside, "cream0"), ((ndl > 0.92) & (ndl <= 0.955) & chk & inside, "cream0"),
                      ((ndl > 0.988) & inside, "cream1")):
        ys, xs = np.where(mask)
        Y, X = ys + Y0, xs + X0
        ok = (Y >= 0) & (Y < cv.h) & (X >= 0) & (X < cv.w)
        a[Y[ok], X[ok], :3] = cv.pal.c(col)[:3]
    cv.set(a)


def build(sc):
    sc.calm_y = 104
    sc.lights(key='low Sun at the upper right', rim='light edge on the right side of every item and of the person',
              practicals=['Sun disc with a dithered glow cone'])
    P, pal = sc.P, sc.pal
    tod = P("tod")
    tones = props.SKY_TONES[tod]
    items = list(P("items"))[:3]
    tallest = max([float(i["height_m"]) for i in items] + [1.7])
    span = float(P("span_m")) or tallest
    ppm = (GROUND - TOP) / span                                # pixels per metre
    sc.info["ruler_ppm"] = ppm
    human_h = max(7.0, 1.7 * ppm)
    n = len(items)
    hx = 52
    xs = [hx + 60 + (i + 0.5) * (270 - hx - 76) / n for i in range(n)]
    xs = [float(it.get("x", x)) for x, it in zip(xs, items)]
    lift = [float(it.get("lift_m", 0.0)) * ppm for it in items]
    hx = float(P("human_x"))
    walk_s = float(P("walk_s"))
    new_person = human_h >= 26

    # 1 sky: the hook's dusk gradient (dithered at quantize); keep scene grades at 0 so no grey veil appears
    sc.layer("sky", lambda cv, t: props.sky(cv, tod, -48, GROUND + 4), depth=0.0)
    if tod in ("day", "dusk", "dawn"):
        sun_at = tuple(P("sun_at")) if P("sun_at") else (222, 158)
        sc.layer("sun", lambda cv, t: (cv.ellipse(*sun_at, 14, 14, "gold"), cv.ellipse(*sun_at, 11, 11, "cream1")), depth=0.03)
        sc.light(sun_at, 110, "gold" if tod == "day" else "orange", 1.0, depth=0.03, gate=lambda t: P("sun", t))
    else:
        sc.particles("stars", (-40, -40, 350, 260), 60, vel=(0, 0), life=9, colors=("cream1", "blue1"), sway=(0, 0), depth=0.0, twinkle=0.4)
        sc.layer("moon", lambda cv, t: cv.ellipse(222, 150, 12, 12, "cream0"), depth=0.03)
        sc.light((222, 150), 90, "blue1", 0.45, depth=0.03)

    # 2 hazed far range (lighter, bluer, lower contrast), 3 thin far clouds, 4 snow range, 5 hills, 6 treeline
    sc.layer("haze_ridge", lambda cv, t: props.haze_ridge(cv, GROUND + 2, 128, sc.seed % 911 + 5, tod), depth=0.1)
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), 215, 262, 3, tones[:3], 22, 50), depth=0.16, drift=(1.4, 0))

    def far(cv, t):
        props.mountains(cv, GROUND + 2, 104, sc.seed % 887 + 3, tones[3], shade=tones[4], snow="cream1", lit="cream0")
    sc.layer("mountains", far, depth=0.25)

    def hills(cv, t):
        props.mountains(cv, GROUND + 2, 40, sc.seed % 691 + 11, "green1" if tod != "night" else "green0", shade="green0", rough=0.6)
    sc.layer("hills", hills, depth=0.5)

    def treeline(cv, t):
        r = sc.rng("tl")
        for k in range(16):
            x = -40 + k * 23 + int(r.integers(-6, 7))
            h = int(r.integers(14, 30))
            props.tree(cv, x, GROUND + 1, h, kind="pine" if k % 3 else "round", leaf=("green0", "green1", "green1"))
        props.house(cv, 196, GROUND + 1, 22, 13, "taupe", "maroon")
        cv.rect(200, GROUND - 6, 3, 3, "gold")                  # lit window
    if P("treeline"):
        sc.layer("treeline", treeline, depth=0.75)
    sc.kind("sky gradient", "sun", "haze ridge", "cloud", "mountain", "snow cap", "hill", "treeline", "farmhouse")

    meas = {}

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
        for x, it in zip(xs, items):                           # a cloud's dithered shadow on the grass, offset from the sun
            if it["kind"] == "cloudcube":
                w = float(it["height_m"]) * ppm
                props.dither_shadow(cv, x - w * 0.15, GROUND + 7, w * 0.55, 6, "deep", keep=("green0", "green1", "green2"))
        if P("ruler"):
            rx = float(P("ruler_x"))
            left = P("ruler_side") == "left"
            cv.rect(rx, TOP - 8, 2, GROUND - TOP + 8, "cream1")
            cv.rect(rx - 1, TOP - 8, 1, GROUND - TOP + 8, "ink")
            step = _nice(span / 6)
            every = 1 if step * ppm >= 14 else (2 if 2 * step * ppm >= 14 else 4)   # 40 px numbers need 14 px rows
            m, k_ = 0.0, 0
            while m <= span * 1.02:
                y = GROUND - m * ppm
                tx = (rx - 6, rx - 8) if left else (rx + 2, rx + 10)
                cv.rect(tx[0], y, 6, 1, "cream1")
                cv.rect(tx[0], y + 1, 6, 1, "ink")
                if k_ % every == 0:                        # numbers on a plate, on the side with room for them
                    lab = f"{m:g}"
                    wl = font("label8").width(lab) * 2
                    lx = tx[1] - wl if (left and tx[1] - wl >= 6) else (rx + 10 if left else tx[1])
                    lx = min(lx, 264 - wl)
                    cv.rect(lx - 3, y - 8, wl + 6, 16, "ink")
                    cv.text(lab, lx, y - 5, color="cream1", outline="ink", scale=2)
                m += step
                k_ += 1
            cv.rect(max(3, rx - 9), TOP - 25, 16, 16, "ink")
            cv.text("M", max(6, rx - 6), TOP - 22, color="amber", outline="ink", scale=2)
        for i, (x, it) in enumerate(zip(xs, items)):
            h = float(it["height_m"]) * ppm
            if lift[i] == 0:
                cv.ellipse(x + 4, GROUND + 2, max(6, min(60, h * 0.3)), 3, "deep")
            before = cv.get()
            hw = _item(cv, it["kind"], x, GROUND - lift[i], h, it.get("color"), P("ball_light"))
            after = cv.get()
            if it["kind"] in ("wirecube", "cloudcube", "cube"):  # measure the front left edge, which is the labelled metre
                col = int(round(x - (h + max(2.0, h * 0.22)) / 2)) + cv.ox
                ch = (before[:, col] != after[:, col]).any(-1)
                hit = np.flatnonzero(ch)
                meas[i] = float(hit[-1] - hit[0] + 1) if len(hit) else 0.0
            else:
                e = props.drawn_extent(before, after, 0)
                meas[i] = float(e[1] - e[0] + 1) if e else 0.0
            if it.get("label"):
                cv.text(str(it["label"]).upper(), x, GROUND + 12, color="cream1", outline="ink", align="center", scale=2)
    sc.layer("ground_items", ground, depth=1.0)
    sc.kind("grass", "path", "ruler", "ruler tick", "item label", *{it["kind"] for it in items})
    for i in range(3):
        j = min(i, n - 1)
        sc.anchor(f"item{i}_top", (xs[j], GROUND - lift[j] - float(items[j]["height_m"]) * ppm))
        sc.anchor(f"item{i}_base", (xs[j], GROUND - lift[j]))

    def hpos(t):
        if P("walk") and t < walk_s and not new_person:
            return -20 + (hx + 20) * min(1.0, t / walk_s), True
        return hx, False

    def person(cv, t):
        x, walking = hpos(t)
        cv.ellipse(x - human_h * 0.05, GROUND + 2, max(3, human_h * 0.16), max(2, human_h * 0.015), "deep")  # shadow away from the sun
        if new_person:
            props.person(cv, x, GROUND, human_h, t, look=0, facing=1)
        else:
            props.human(cv, x, GROUND, human_h, t, mode="walk" if walking else "look_up", look=0, facing=1)
        if human_h < 14:                                        # a tiny person gets a marker so nobody misses them
            cv.poly([(x - 3, GROUND - human_h - 9), (x + 3, GROUND - human_h - 9), (x, GROUND - human_h - 4)], "amber")
    p_meas = None
    if P("human"):
        sc.layer("person", person, depth=1.0, static=False, twos=True)
        sc.kind("person")
        sc.secondary("two-frame idle" if new_person else "walk cycle", "figure idle")
        hw_p = human_h * 0.22 if new_person else 4
        sc.inside("person", lambda t: (hpos(t)[0] - hw_p, GROUND - human_h, hpos(t)[0] + hw_p, GROUND), (-48, TOP - 20, 290, GROUND + 1))
        cvm = sc.canvas()
        b0 = cvm.get()
        if new_person:
            props.person(cvm, hx, GROUND, human_h, 0.0)
        else:
            props.human(cvm, hx, GROUND, human_h, 0.0, mode="look_up")
        e = props.drawn_extent(b0, cvm.get(), 0)
        p_meas = float(e[1] - e[0] + 1) if e else 0.0
    sc.anchor("human", lambda t: (hpos(t)[0], GROUND - human_h / 2))
    sc.anchor("human_top", lambda t: (hpos(t)[0], GROUND - human_h))
    sc.event(walk_s, "person arrives")
    if P("lamp_x") is not None:
        lx = float(P("lamp_x"))

        def lamp(cv, t):
            cv.ellipse(lx, GROUND + 3, 26, 4, "green1")                  # warm pool on the grass
            cv.rect(lx - 1, GROUND - 74, 3, 74, "slate0")
            cv.rect(lx - 6, GROUND - 78, 12, 5, "slate0")
            cv.rect(lx - 4, GROUND - 73, 8, 3, "gold")
        sc.layer("lamp", lamp, depth=1.0)
        sc.light((lx, GROUND - 70), 70, "gold", 1.0, flicker=0.05, seed=int(lx))
        sc.kind("street lamp")

    # zoom callout: the item magnified in a ring, with a 1 cm bar; it grows in on the `inset` track
    ii = min(int(P("inset_item")), n - 1)
    icx, icy = (float(v) for v in P("inset_at"))
    IR = float(P("inset_r"))
    m_it = float(items[ii]["height_m"])
    rs = round(IR * 0.52)                                       # magnified sphere radius
    bar = 2 * rs * 0.01 / m_it                                  # 1 cm at the inset scale

    def callout(cv, t, e=None):
        e = P("inset", t) if e is None else e
        if e < 0.02:
            return None
        R = IR * e
        mx, my = xs[ii], GROUND - lift[ii] - m_it * ppm / 2
        ang = math.atan2(my - icy, mx - icx)
        ex_, ey_ = icx + math.cos(ang) * R, icy + math.sin(ang) * R
        L = math.hypot(ex_ - mx, ey_ - my)
        for k in range(0, int(L), 3):                            # dotted leader from the marble to the ring
            cv.px(mx + (ex_ - mx) * k / L, my + (ey_ - my) * k / L, "amber")
        cv.ellipse(icx, icy, R + 2, R + 2, "ink")
        cv.ellipse(icx, icy, R + 1, R + 1, "amber")
        cv.ellipse(icx, icy, R, R, "mauve")
        cv.ellipse(icx, icy + R * 0.35, R * 0.92, R * 0.55, "rose")    # out-of-focus dusk behind the drop
        for y in range(int(icy - R), int(icy + R)):
            for x in range(int(icx - R), int(icx + R), 2):
                if ((x - icx) ** 2 + (y - icy) ** 2) < (R - 1) ** 2 and abs(y - (icy + R * 0.0)) < 2 and (x + y) % 2 == 0:
                    cv.px(x, y, "rose")
        if e < 0.6:
            return None
        before = cv.get()
        _glass_sphere(cv, icx, icy - 4, rs * e)
        after = cv.get()
        by = icy - 4 + rs * e + 7
        bw = bar * e
        b_bar = cv.get()
        cv.rect(icx - bw / 2, by, bw, 1, "cream1")
        cv.rect(icx - bw / 2, by - 2, 1, 5, "cream1")
        cv.rect(icx + bw / 2 - 1, by - 2, 1, 5, "cream1")
        return before, after, b_bar, cv.get()
    sc.layer("callout", callout, depth=1.0, static=False)
    sc.anchor("inset", (icx - IR + 4, icy + IR + 12))           # under the callout, left end (labels run right)
    sc.anchor("inset_top", (icx, icy - IR))
    sc.kind("zoom callout", "glass sphere", "scale bar")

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
    if sc.P("fore_bushes"):
        sides = tuple(sc.P("fore_bushes"))
        sc.layer("fore_bushes", lambda cv, t: props.corner_bushes(cv, t, sides, top=GROUND - 52, k=1.0), depth=1.3)
        sc.kind("foreground bush", "leaf texture")
    sc.secondary("grass sway", "birds", "cloud drift")
    sc.vignette(0.1, "indigo")
    if float(sc.P("glass_rain")) > 0:
        amt = float(sc.P("glass_rain"))
        props.glass_rain_layer(sc, amt)
    big = max(range(n), key=lambda i: float(items[i]["height_m"]))
    hb = float(items[big]["height_m"]) * ppm
    sc.anchor("subject", (xs[big], GROUND - hb / 2))
    box_all = (min(hx, xs[0]) - 14, GROUND - max(hb, human_h), max(xs[-1] + 20, hx + 14), GROUND)
    sc.subject(box_all)

    def parts(t):
        out = []
        for i, (x, it) in enumerate(zip(xs, items)):
            h = float(it["height_m"]) * ppm
            if it["kind"] in ("wirecube", "cloudcube", "cube"):
                d = max(2.0, h * 0.22)
                out.append((x - (h + d) / 2, GROUND - h - d, x + (h + d) / 2, GROUND))
            elif h >= 6:
                out.append((x - h / 2, GROUND - lift[i] - h, x + h / 2, GROUND - lift[i]))
        if P("human"):
            px_ = hpos(t)[0]
            out.append((px_ - human_h * 0.22, GROUND - human_h, px_ + human_h * 0.22, GROUND))
        return out or [box_all]
    sc.subject(box_all, parts=parts)
    for i, (x, it) in enumerate(zip(xs, items)):
        sc.inside(f"item{i}", lambda t, x=x, it=it, i=i: (x - 2, GROUND - lift[i] - float(it["height_m"]) * ppm, x + 2, GROUND - lift[i]),
                  (0, TOP - 4, 270, GROUND + 1))
    sc.info["sim"] = "common scale: %.3g px per metre" % ppm
    for i, it in enumerate(items):
        sc.size(str(it.get("label") or it["kind"]), float(it["height_m"]), float(it["height_m"]) * ppm, "main", drawn=meas.get(i))
    if P("human"):
        sc.size("person", 1.7, human_h, "main", symbol=human_h > 1.7 * ppm + 0.5, drawn=p_meas if not human_h > 1.7 * ppm + 0.5 else None)
    # the callout is its own plane: measure the magnified item and the 1 cm bar at full size
    if max(float(P("inset", sc.dur * k / 24)) for k in range(25)) > 0.5:
        got = callout(sc.canvas(), 0.0, e=1.0)
        e = props.drawn_extent(got[0], got[1], 1)
        eb = props.drawn_extent(got[2], got[3], 1)
        sc.size(f"{items[ii].get('label') or items[ii]['kind']} (callout)", m_it, 2 * rs, "callout", drawn=(e[1] - e[0] + 1) if e else 0)
        sc.size("callout scale bar", 0.01, bar, "callout", drawn=(eb[1] - eb[0] + 1) if eb else 0)


def _nice(x):
    e = 10 ** math.floor(math.log10(max(x, 1e-9)))
    for m in (1, 2, 5, 10):
        if x <= m * e:
            return m * e
    return 10 * e
