"""Shared sprite toolkit: sky, clouds, mountains, buildings, trees, boats, humans and small workshop parts.
Everything is drawn by code from palette colours. Functions take a Canvas in home-view coordinates."""
import math

import numpy as np

from .canvas import ridge, value_noise

SKIES = {
    "dusk": [(0.0, "indigo"), (0.2, "violet0"), (0.42, "violet1"), (0.62, "rose"), (0.78, "salmon"), (0.9, "orange"), (1.0, "gold")],
    "night": [(0.0, "navy"), (0.3, "indigo"), (0.6, "violet0"), (0.85, "violet1"), (1.0, "mauve")],
    "dawn": [(0.0, "violet0"), (0.3, "violet1"), (0.55, "rose"), (0.75, "salmon"), (0.9, "gold"), (1.0, "cream0")],
    "day": [(0.0, "sky"), (0.5, "blue1"), (0.85, "grey4"), (1.0, "cream1")],
    "storm": [(0.0, "slate0"), (0.4, "slate2"), (0.75, "slate3"), (1.0, "grey1")],
}
SKY_TONES = {   # cloud top, cloud body, cloud under, far ridge, near ridge, water tint
    "dusk": ("gold", "rose", "violet1", "mauve", "violet1", "violet0"),
    "night": ("blue0", "slate2", "violet0", "violet0", "indigo", "navy"),
    "dawn": ("cream1", "salmon", "rose", "rose", "mauve", "violet1"),
    "day": ("cream1", "grey4", "blue1", "blue0", "slate3", "teal"),
    "storm": ("grey2", "slate3", "slate1", "slate2", "slate1", "slate0"),
}


def sky(cv, tod, y0, y1):
    cv.vgrad(-cv.ox, y0, cv.w, y1 - y0, SKIES[tod])


def cloud(cv, x, y, w, h, top, body, under):
    """One cloud: overlapping lumps on a flat base, lit rim on top, darker belly."""
    n = max(3, int(w // 9))
    lumps = []
    for i in range(n):
        u = i / (n - 1)
        r = h * (0.45 + 0.55 * math.sin(math.pi * u) ** 0.8) * (0.8 + 0.2 * math.sin(i * 2.4))
        lumps.append((x + u * w, y - r * 0.55, max(2.0, r)))
    for cx, cy, r in lumps:
        cv.ellipse(cx, cy - 1, r, r * 0.8, top)
    for cx, cy, r in lumps:
        cv.ellipse(cx, cy + 1, r, r * 0.8, body)
    cv.rect(x - 2, y, w + 4, max(2, h * 0.28), under)
    cv.rect(x + 2, y + max(2, h * 0.28), w - 4, 1, under)


def cloud_bank(cv, rng, y0, y1, count, tones, wmin=26, wmax=70):
    for _ in range(count):
        w = rng.integers(wmin, wmax)
        cloud(cv, rng.integers(-cv.ox, cv.w - cv.ox - 10), rng.integers(y0, y1), w, max(5, w * rng.uniform(0.16, 0.26)), *tones)


def mountains(cv, base, amp, seed, color, shade=None, snow=None, snow_line=0.62, lit=None, rough=0.55, dip=None):
    """Ridge filled down to base. shade: colour of slopes facing away from the light (light comes from the right
    when lit_right); snow: colour above the snow line."""
    w = cv.w
    hgt = amp * 0.3 + ridge(w, 0, amp * 0.7, seed, rough)
    if dip is not None:                                  # (centre x, half width): a saddle, so the Sun can sit in it
        xs = np.arange(w) - cv.ox
        hgt = hgt * (1 - 0.82 * np.exp(-((xs - dip[0]) / dip[1]) ** 2))
    top = base - hgt
    a = cv.get()
    ys = np.arange(cv.h)[:, None] - cv.oy
    body = ys >= top[None, :]
    body &= ys < base
    a[body, :3] = cv.pal.c(color)[:3]
    a[body, 3] = 255
    slope = np.gradient(top)
    if shade is not None:
        # faces that turn away from the light: solid near the ridge, breaking into dither lower down
        run = np.zeros(w)
        for i in range(1, w):
            run[i] = run[i - 1] + 1 if slope[i] > 0.1 else 0
        depth = (ys - top[None, :])
        reach = (10 + run * 1.6)[None, :]
        face = body & (slope[None, :] > 0.1)
        a[face & (depth < reach), :3] = cv.pal.c(shade)[:3]
        a[face & (depth >= reach) & (depth < reach * 1.8) & ((np.arange(w)[None, :] + ys) % 2 == 0), :3] = cv.pal.c(shade)[:3]
        strata = body & ((depth % 17) == 16) & (depth > 12) & (((np.arange(w)[None, :] // 9 + depth // 17) % 3) != 0)
        a[strata, :3] = cv.pal.c(shade)[:3]
    if lit is not None:
        edge = body & ((ys - top[None, :]) < 2) & (slope[None, :] < 0.3)
        a[edge, :3] = cv.pal.c(lit)[:3]
    if snow is not None:
        ragged = 0.55 + 0.35 * np.sin(np.arange(w) * 0.9) * np.sin(np.arange(w) * 0.23 + seed)
        cap = body & ((ys - top[None, :]) < np.minimum(16, (hgt - amp * snow_line) * ragged)[None, :])
        a[cap, :3] = cv.pal.c(snow)[:3]
    cv.set(a)
    return top


def tree(cv, x, base, h, leaf=("green0", "green1", "green2"), trunk="umber", kind="round"):
    if kind == "pine":
        cv.rect(x - 1, base - h * 0.25, 2, h * 0.25, trunk)
        for i in range(3):
            w = h * (0.42 - i * 0.1)
            y = base - h * 0.2 - i * h * 0.24
            cv.poly([(x - w, y), (x + w, y), (x, y - h * 0.4)], leaf[0])
            cv.line([(x, y - h * 0.4), (x + w * 0.7, y - 1)], leaf[1])
        return
    cv.rect(x - 1, base - h * 0.45, 2, h * 0.45, trunk)
    r = h * 0.36
    cv.ellipse(x, base - h * 0.62, r, r * 0.95, leaf[0])
    cv.ellipse(x + r * 0.22, base - h * 0.7, r * 0.7, r * 0.65, leaf[1])
    cv.ellipse(x + r * 0.42, base - h * 0.82, r * 0.3, r * 0.26, leaf[2])


def tower(cv, x, base, w, h, body="slate2", edge="gold", lit="gold", dark="slate1", rng=None, lit_share=0.55, spire=True):
    """Tall building with a window grid; right edge catches the light."""
    cv.rect(x, base - h, w, h, body)
    cv.rect(x + w - 2, base - h, 2, h, edge)
    cv.rect(x, base - h, 1, h, dark)
    for yy in range(int(base - h + 4), int(base - 3), 4):
        for xx in range(int(x + 2), int(x + w - 3), 3):
            on = rng.random() < lit_share if rng is not None else (xx + yy) % 3 != 0
            cv.rect(xx, yy, 2, 2, lit if on else dark)
    if spire:
        cv.rect(x + w // 2 - 1, base - h - 10, 2, 10, body)
        cv.px(x + w // 2, base - h - 11, "red")


def house(cv, x, base, w, h, wall="taupe", roof="maroon", lit="gold", dark="slate1", rng=None):
    cv.rect(x, base - h, w, h, wall)
    cv.poly([(x - 1, base - h), (x + w, base - h), (x + w // 2, base - h - max(3, w // 3))], roof)
    cv.rect(x + w - 1, base - h, 1, h, "tan")
    for yy in range(int(base - h + 3), int(base - 4), 7):
        for xx in range(int(x + 2), int(x + w - 2), 4):
            cv.rect(xx, yy, 2, 3, lit if (rng is None or rng.random() < 0.7) else dark)
    if rng is not None and rng.random() < 0.4:                 # chimney
        cv.rect(x + 2, base - h - max(3, w // 3) - 1, 2, 4, "slate1")
    cv.rect(x, base - 1, w, 1, "slate1")


def town(cv, rng, x0, x1, base, hmin=8, hmax=20, walls=("taupe", "grey1", "mauve", "grey2"), roofs=("maroon", "rust", "umber")):
    x = x0
    while x < x1:
        w = int(rng.integers(8, 16))
        house(cv, x, base, w, int(rng.integers(hmin, hmax)) + (8 if rng.random() < 0.3 else 0), walls[int(rng.integers(len(walls)))],
              roofs[int(rng.integers(len(roofs)))], rng=rng)
        x += w + int(rng.integers(0, 3))


def lighthouse(cv, x, base, h=34):
    for i in range(int(h)):
        w = 4 + (h - i) * 3 // h
        col = "red" if (i // 6) % 2 else "cream1"
        cv.rect(x - w // 2, base - h + i, w, 1, col)
        cv.px(x - w // 2 + w - 1, base - h + i, "tan" if col == "cream1" else "maroon")
    cv.rect(x - 4, base - h - 2, 8, 2, "slate1")
    cv.rect(x - 2, base - h - 7, 5, 5, "gold")
    cv.poly([(x - 4, base - h - 7), (x + 3, base - h - 7), (x, base - h - 11)], "maroon")


def boat(cv, x, y, w=14, hull="maroon", sail="cream0", kind="sail"):
    cv.poly([(x - w // 2, y - 3), (x + w // 2, y - 3), (x + w // 2 - 3, y), (x - w // 2 + 2, y)], hull)
    cv.line([(x - w // 2, y - 3), (x + w // 2, y - 3)], "tan")
    if kind == "sail":
        cv.line([(x, y - 3), (x, y - 14)], "umber")
        cv.poly([(x + 1, y - 13), (x + 1, y - 5), (x + 7, y - 5)], sail)
        cv.poly([(x - 1, y - 11), (x - 1, y - 5), (x - 5, y - 5)], "grey4")
    else:
        cv.rect(x - 3, y - 7, 6, 4, "cream0")
        cv.rect(x - 2, y - 6, 2, 2, "gold")
        cv.rect(x + 1, y - 10, 2, 3, "red")


def bird(cv, x, y, flap, color="ink"):
    d = 2 if flap > 0 else -1
    cv.line([(x - 3, y - d), (x, y), (x + 3, y - d)], color)


HUMAN_LOOKS = [
    {"skin": "tan", "hair": "soot", "top": "teal", "legs": "slate1", "shoe": "ink"},
    {"skin": "taupe", "hair": "umber", "top": "red", "legs": "indigo", "shoe": "ink"},
    {"skin": "cream0", "hair": "ochre", "top": "green1", "legs": "slate2", "shoe": "soot"},
    {"skin": "ochre", "hair": "ink", "top": "gold", "legs": "violet1", "shoe": "ink"},
]


def human(cv, x, feet, h, t, mode="idle", look=0, facing=1, phase=0.0):
    """Small rigged figure: hips, two-segment legs and arms, torso, head. mode: idle (breathing, weight shift,
    glance), walk (leg and counter arm swing, bob), point (one arm raised toward facing), look_up.
    Returns the bounding box (x0, y0, x1, y1)."""
    L = HUMAN_LOOKS[look % len(HUMAN_LOOKS)]
    thigh = shin = h * 0.23
    torso = h * 0.3
    head = max(2.0, h * 0.085)
    arm = h * 0.16
    cyc = t * 1.9 + phase
    bob = 0.0
    if mode == "walk":
        sw = math.sin(cyc * math.pi * 2)
        la, ra = 0.5 * sw, -0.5 * sw
        lk, rk = max(0.0, -0.9 * math.cos(cyc * math.pi * 2)), max(0.0, 0.9 * math.cos(cyc * math.pi * 2))
        bob = -abs(math.cos(cyc * math.pi * 2)) * h * 0.03
        arms = (-0.6 * sw, 0.6 * sw)
        elbow = (0.5, 0.5)
    else:
        breath = math.sin(t * 1.6 + phase * 6)
        shift = math.sin(t * 0.55 + phase * 3)
        la, ra = 0.07 + 0.05 * shift, -0.07 + 0.05 * shift
        lk = rk = 0.0
        bob = round(0.5 + 0.5 * breath) * 1.0 - 1
        arms = (0.12 + 0.07 * breath, -0.12 - 0.05 * math.sin(t * 0.9 + phase))
        elbow = (0.25, 0.25)
        if mode == "point":
            arms = (0.12 + 0.07 * breath, -(2.0 + 0.12 * math.sin(t * 2.2)) * facing * -1 if facing < 0 else -(2.0 + 0.12 * math.sin(t * 2.2)))
            elbow = (0.25, 0.1)
        elif mode == "look_up":
            arms = (0.15, -0.5 - 0.1 * breath)
    hip_y = feet - (thigh + shin) * 0.98 + bob
    hx = x

    def limb(x0, y0, a1, l1, a2, l2, col, col2=None, wd=2):
        x1, y1 = x0 + math.sin(a1) * l1 * facing, y0 + math.cos(a1) * l1
        x2, y2 = x1 + math.sin(a2) * l2 * facing, y1 + math.cos(a2) * l2
        cv.line([(x0, y0), (x1, y1)], col, wd)
        cv.line([(x1, y1), (x2, y2)], col2 or col, wd)
        return x2, y2
    wd = 2 if h >= 22 else 1
    sh_y = hip_y - torso
    # far arm, far leg, torso, near leg, near arm
    limb(hx, sh_y + 1, arms[1], arm, arms[1] - elbow[1] * (1 if mode != "point" else 0), arm, L["top"], L["skin"], 1 if h < 30 else 2)
    fx, fy = limb(hx, hip_y, ra, thigh, ra - rk, shin, L["legs"], wd=wd)
    cv.rect(fx - 1, min(fy, feet - 1), 3 if facing > 0 else 3, 1, L["shoe"])
    tw = max(3, int(h * 0.17))
    cv.rect(hx - tw // 2, sh_y, tw, torso + 1, L["top"])
    cv.rect(hx - tw // 2 + (tw - 1 if facing > 0 else 0), sh_y, 1, torso + 1, "cream0" if L["top"] != "gold" else "cream1")
    fx, fy = limb(hx, hip_y, la, thigh, la - lk, shin, L["legs"], wd=wd)
    cv.rect(fx - 1, min(fy, feet - 1), 3, 1, L["shoe"])
    limb(hx, sh_y + 1, arms[0], arm, arms[0] - elbow[0], arm, L["top"], L["skin"], 1 if h < 30 else 2)
    tilt = -1 if mode == "look_up" else 0
    hy = sh_y - head - 1 + tilt
    glance = round(0.6 * math.sin(t * 0.7 + phase * 5)) if mode == "idle" else 0
    cv.ellipse(hx + glance * 0.5, hy, head, head, L["skin"])
    cv.rect(hx - head + glance * 0.5, hy - head, head * 2 + 1, max(1, head * 0.8), L["hair"])
    if facing > 0:
        cv.rect(hx - head + glance * 0.5, hy - head, max(1, head * 0.7), head * 1.5, L["hair"])
    else:
        cv.rect(hx + head * 0.3 + glance * 0.5, hy - head, max(1, head * 0.7), head * 1.5, L["hair"])
    return (hx - h * 0.25, hy - head, hx + h * 0.25, feet)


_TEX = {}


def sphere(cv, cx, cy, r, spin=0.0, seed=1, land=("green2", "green1", "green0"), sea=("sky", "teal", "indigo"),
           land_share=0.42, light=(-0.55, -0.45), scale=7, mark=None, tilt=0.0):
    """Shaded, textured ball that turns: a planet, a moon, a globe. The surface texture is fixed to the body, so
    spin (radians) carries features across the disc. Three exact palette tones per material, no blending.
    mark: (longitude rad, colour) draws a small marker fixed to the surface (for showing rotation)."""
    key = (seed, scale)
    if key not in _TEX:
        base = value_noise(128, 64, scale * 2.2, seed, 4)
        _TEX[key] = (base + base[:, ::-1]) / 2 * 0.5 + np.roll(base, 37, 1) * 0.5       # seam-free enough to wrap
    tex = _TEX[key]
    r = int(round(r))
    y, x = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    d2 = x * x + y * y
    inside = d2 <= r * r + r * 0.6
    z = np.sqrt(np.clip(r * r - d2, 0, None))
    lon = np.arctan2(x, z) + spin
    lat = np.arcsin(np.clip(y / max(r, 1), -1, 1)) + tilt * np.sin(lon)
    u = ((lon / (2 * math.pi)) % 1.0 * 127).astype(int)
    v = np.clip(((lat / math.pi + 0.5) * 63).astype(int), 0, 63)
    is_land = tex[v, u] > np.quantile(tex, 1 - land_share)
    lx, ly = light
    lz = math.sqrt(max(0.05, 1 - lx * lx - ly * ly))
    ndl = (x * lx + y * ly + z * lz) / max(r, 1)
    lvl = np.where(ndl > 0.35, 0, np.where(ndl > -0.05, 1, 2))
    lvl = np.where((ndl > -0.05) & (ndl <= 0.02) & ((x + y) % 2 == 0), 2, lvl)             # dithered terminator
    lvl = np.where((ndl > 0.35) & (ndl <= 0.42) & ((x + y) % 2 == 0), 1, lvl)
    a = cv.get()
    X0, Y0 = int(round(cx)) - r + cv.ox, int(round(cy)) - r + cv.oy
    lc = np.array([cv.pal.c(c)[:3] for c in land], dtype=np.uint8)
    scol = np.array([cv.pal.c(c)[:3] for c in sea], dtype=np.uint8)
    col = np.where(is_land[..., None], lc[lvl], scol[lvl])
    if mark is not None:
        mlon, mcol = mark
        dl = (lon - mlon + math.pi) % (2 * math.pi) - math.pi
        m = (np.abs(dl) < 3.2 / max(r, 1)) & (np.abs(lat) < 3.2 / max(r, 1)) & (z > 0)
        col[m] = cv.pal.c(mcol)[:3]
    ys, xs = np.where(inside)
    Y, X = ys + Y0, xs + X0
    ok = (Y >= 0) & (Y < cv.h) & (X >= 0) & (X < cv.w)
    a[Y[ok], X[ok], :3] = col[ys[ok], xs[ok]]
    a[Y[ok], X[ok], 3] = 255
    cv.set(a)


def gear(cv, cx, cy, r, ang, teeth=8, body="grey1", dark="slate1", hub="slate3"):
    for i in range(teeth):
        a = ang + i * 2 * math.pi / teeth
        cv.line([(cx + math.cos(a) * (r - 1), cy + math.sin(a) * (r - 1)),
                 (cx + math.cos(a) * (r + 2), cy + math.sin(a) * (r + 2))], body, 3)
    cv.ellipse(cx, cy, r, r, body, outline=dark)
    cv.ellipse(cx, cy, r * 0.45, r * 0.45, hub)
    cv.line([(cx, cy), (cx + math.cos(ang) * r * 0.8, cy + math.sin(ang) * r * 0.8)], dark)


def lamp(cv, x, y, w=18, shade="green1", bulb="gold"):
    cv.line([(x, y - 14), (x, y)], "slate1")
    cv.poly([(x - w // 2, y + 6), (x + w // 2, y + 6), (x + 3, y), (x - 3, y)], shade)
    cv.rect(x - w // 2 + 2, y + 6, w - 4, 1, bulb)


def rock(cv, x, base, w, h, body="slate1", lit="slate3", dark="ink"):
    cv.poly([(x, base), (x + w * 0.15, base - h * 0.7), (x + w * 0.45, base - h), (x + w * 0.8, base - h * 0.75), (x + w, base)], body)
    cv.poly([(x + w * 0.45, base - h), (x + w * 0.8, base - h * 0.75), (x + w * 0.62, base - h * 0.45)], lit)
    cv.line([(x, base), (x + w, base)], dark)


def noise_tex(cv, x, y, w, h, colors, seed, scale=10, thresholds=(0.45, 0.6)):
    """Blotchy two or three tone texture for ground, rock and walls (exact palette colours)."""
    n = value_noise(int(w), int(h), scale, seed)
    a = cv.get()
    X, Y = int(x) + cv.ox, int(y) + cv.oy
    sub = a[Y:Y + int(h), X:X + int(w)]
    n = n[:sub.shape[0], :sub.shape[1]]
    on = sub[..., 3] > 0
    for thr, c in zip(thresholds, colors):
        sub[on & (n > thr), :3] = cv.pal.c(c)[:3]
    cv.set(a)


def glass_rain(cv, seed, t, amount=1.0, colors=("grey4", "blue1"), alpha=60, top=None):
    """Rain running down a pane of glass right in front of the lens: faint thin trails with a brighter drop at the
    foot, spread evenly over the whole canvas so any camera framing keeps the same share. Meant for a foreground
    layer (depth above 1, static=False). amount 0..1 scales the number of trails (about 3.5% cover at 1 below top).
    top: canvas y above which nothing is drawn (keeps the caption rows calm)."""
    n = int(round(230 * max(0.0, amount)))
    if n <= 0:
        return
    r = np.random.default_rng(seed)
    x_lo, y_lo = -cv.ox, -cv.oy
    span_y = cv.h + 60
    top = y_lo if top is None else top
    for i in range(n):
        x = x_lo + r.random() * cv.w
        y0 = r.random() * span_y
        length = int(r.integers(18, 58))
        speed = 2.0 + 9.0 * r.random()
        col = colors[i % len(colors)]
        foot = y_lo - 30 + (y0 + t * speed) % span_y
        if foot < top:
            continue
        pts = [(round(x + math.sin((foot - k) / 11.0 + i)), round(foot - k)) for k in range(0, length + 1, 6)
               if foot - k >= top]
        if len(pts) > 1:
            cv.line(pts, col, 1, alpha=alpha)
        cv.rect(round(pts[0][0]), round(foot), 2, 2, "cream0", alpha=min(255, alpha * 2))


def glass_rain_layer(sc, amount=1.0, depth=1.4, calm_rows=100):
    """Add glass_rain as a foreground layer of scene sc, kept out of the top calm_rows frame rows (the caption zone)
    under whatever camera the frame has."""
    seed = sc.seed % 9973 + 17

    def draw(cv, t):
        cx, cy, z = sc.cam
        zl, dy = sc._zy(z, depth)
        top = sc.H / 2 + cy * dy + (calm_rows - sc.H / 2) / zl
        glass_rain(cv, seed, t, amount, top=top)
    sc.layer("glass_rain", draw, depth=depth, static=False)
    sc.kind("rain on the glass")


def corner_bushes(cv, t, sides=("right",), top=396, k=1.0, seed=7):
    """Foreground corner bushes in home-view pixels with leaf texture and a lit rim (light from the upper right).
    top is the bush crown row; k scales the bush; sides is any of 'left', 'right'. Static pixels apart from t."""
    rng = np.random.default_rng(seed)
    for side in sides:
        sx = -1 if side == "left" else 1
        cx = 135 + sx * (135 - int(14 * k))
        cy = top + int(74 * k)
        cv.ellipse(cx, cy, 46 * k, 75 * k, "green0")
        cv.ellipse(cx - sx * 40 * k, cy + 30 * k, 30 * k, 48 * k, "green0")
        cv.ellipse(cx - sx * 6 * k, top + 18 * k, 26 * k, 18 * k, "green1")
        cv.arc(cx, cy, 45 * k, 74 * k, 230, 320, "green2", 1)
        cv.speckle(cx - 60 * k, top - 4, 120 * k, 150 * k, ("green1", "green2", "ink"), 0.22, rng, mask_color="green0")



# ---------- depth language shared by the exterior scenes (the hook still is the reference) ----------
SKY_BANDS = {   # exact palette bands, top to bottom; seams are checker-dithered (banded dither, no in-between RGB)
    "dusk": ["indigo", "violet0", "violet1", "mauve", "rose", "salmon", "orange", "gold"],
    "dawn": ["violet0", "violet1", "mauve", "rose", "salmon", "gold", "cream0"],
    "night": ["navy", "indigo", "violet0", "violet1", "mauve"],
    "day": ["sky", "blue0", "blue1", "grey4", "cream1"],
    "storm": ["slate0", "slate1", "slate2", "slate3", "grey1"],
}
HAZE = {        # far ridge (lighter, bluer, lower contrast than the near ones): body, shade, cap
    "dusk": ("blue0", "slate3", "blue1"), "dawn": ("blue0", "slate3", "blue1"), "day": ("blue1", "blue0", "grey4"),
    "night": ("violet1", "violet0", "slate3"), "storm": ("slate3", "slate2", "grey1"),
}


def sky_banded(cv, tod, y0, y1, seam=4):
    """Sky in flat palette bands with a checker-dithered seam between neighbours (the hook's banded dither).
    Exact palette colours survive the grade and quantize, so no in-between grey veil can appear."""
    bands = SKY_BANDS[tod]
    n = len(bands)
    a = cv.get()
    xs = np.arange(cv.w)
    span = (y1 - y0) / n
    for i, col in enumerate(bands):
        top = int(round(y0 + i * span)) if i else -cv.oy
        bot = int(round(y0 + (i + 1) * span)) if i < n - 1 else y1
        r0, r1 = max(0, top + cv.oy), min(cv.h, bot + cv.oy)
        if r1 > r0:
            a[r0:r1, :, :3] = cv.pal.c(col)[:3]
            a[r0:r1, :, 3] = 255
        if i < n - 1:                                       # seam: 20%..80% of the next band, ordered pattern
            nxt = cv.pal.c(bands[i + 1])[:3]
            for k in range(seam):
                y = bot - seam + k + cv.oy
                if 0 <= y < cv.h:
                    share = (k + 1) / (seam + 1)
                    if abs(share - 0.5) < 0.11:
                        m = (xs + y) % 2 == 0
                    elif share < 0.5:
                        m = ((xs + 2 * (y % 2)) % 4) == 0
                    else:
                        m = ((xs + 2 * (y % 2)) % 4) != 0
                    a[y, m, :3] = nxt
    cv.set(a)


def haze_ridge(cv, base, amp, seed, tod="dusk"):
    """The farthest mountain range: tall, pale and blue, with soft caps (atmospheric perspective)."""
    body, shade, cap = HAZE[tod]
    return mountains(cv, base, amp, seed, body, shade=None, snow=cap, snow_line=0.7, rough=0.68)


def cumulus(cv, x, base, w, h, seed=None):
    """One fair-weather cumulus: lobed crown, lit side toward a low sun at the upper right, rim light,
    flat shaded base. (x, base) is the left end of the flat base."""
    rng = np.random.default_rng(int(w * 7 + h) % 9973 if seed is None else seed)
    lobes = []
    for i in range(7):
        u = (i + 0.5) / 7
        r = h * (0.20 + 0.20 * math.sin(math.pi * u)) * (0.85 + 0.3 * rng.random())
        lobes.append((x + u * w, base - h * 0.26 - r * 0.9 * math.sin(math.pi * u) ** 0.6, r))
    lobes.append((x + w * 0.52, base - h * 0.62, h * 0.30))
    for i in range(6):                                        # small cauliflower lobes on the crown
        u = 0.2 + 0.6 * i / 5
        lobes.append((x + u * w, base - h * (0.55 + 0.25 * math.sin(math.pi * u)), h * (0.09 + 0.05 * rng.random())))
    cv.ellipse(x + w / 2, base - h * 0.2, w * 0.47, h * 0.17, "mauve")   # shaded underside, no gaps between lobes
    for cx, cy, r in lobes:                                   # shade body
        cv.ellipse(cx, cy, r, r * 0.92, "mauve")
    for cx, cy, r in lobes:                                   # lit faces offset toward the sun
        cv.ellipse(cx + r * 0.18, cy - r * 0.16, r * 0.82, r * 0.76, "cream0")
    for cx, cy, r in lobes:
        cv.ellipse(cx + r * 0.34, cy - r * 0.32, r * 0.42, r * 0.38, "cream1")
    for cx, cy, r in lobes:                                   # lobe separations: shaded lower edge of each lit lobe
        cv.arc(cx + r * 0.18, cy - r * 0.16, r * 0.82, r * 0.76, 30, 150, "grey4", 1)
    for cx, cy, r in sorted(lobes, key=lambda l: l[1])[:3]:   # rim light on the top lobes only
        cv.arc(cx, cy, r, r * 0.92, 300, 340, "gold", 1)
    bh = max(3, h * 0.12)                                     # flat shaded base, thin, dithered up into the body
    cv.rect(x + w * 0.05, base - bh, w * 0.9, bh, "mauve")
    for yy in range(int(bh), int(bh) + 4):
        for xx in range(int(x + w * 0.07), int(x + w * 0.93)):
            if (xx + yy) % 2 == 0 and ((xx + yy) % 4 == 0 or yy < bh + 2):
                cv.px(xx, base - yy, "mauve")
    cv.rect(x + w * 0.08, base - 1, w * 0.84, 1, "violet1")
    for k in range(int(w * h * 0.012)):                       # dithered transition, lit to shade
        cx, cy, r = lobes[k % len(lobes)]
        cv.px(cx - r * 0.5 + rng.random() * r * 0.4, cy + r * 0.2 + rng.random() * r * 0.5, "cream0" if k % 2 else "grey4")
    return lobes


def dither_shadow(cv, cx, cy, rx, ry, color="indigo", keep=None, step=2):
    """A cloud shadow on the land: checker dither inside an ellipse, solid in a smaller core, drawn only on
    pixels already painted (and, with keep=[colours], only on those colours)."""
    a = cv.get()
    X0, X1 = max(0, int(cx - rx) + cv.ox), min(cv.w, int(cx + rx) + cv.ox + 1)
    Y0, Y1 = max(0, int(cy - ry) + cv.oy), min(cv.h, int(cy + ry) + cv.oy + 1)
    if X1 <= X0 or Y1 <= Y0:
        return
    yy, xx = np.mgrid[Y0:Y1, X0:X1]
    d = ((xx - cv.ox - cx) / rx) ** 2 + ((yy - cv.oy - cy) / ry) ** 2
    sub = a[Y0:Y1, X0:X1]
    ok = (d <= 1) & (sub[..., 3] > 0)
    if keep:
        hit = np.zeros(ok.shape, bool)
        for c in keep:
            hit |= (sub[..., :3] == np.array(cv.pal.c(c)[:3], np.uint8)).all(-1)
        ok &= hit
    pat = ((xx + yy) % step == 0) | (d < 0.35)
    sub[ok & pat, :3] = cv.pal.c(color)[:3]
    a[Y0:Y1, X0:X1] = sub
    cv.set(a)


PERSON_LOOKS = [
    {"skin": "tan", "hair": "soot", "jacket": "rust", "shirt": "cream0", "legs": "slate2", "shoe": "umber"},
    {"skin": "taupe", "hair": "umber", "jacket": "teal", "shirt": "cream1", "legs": "indigo", "shoe": "soot"},
]
_SHADE = {"rust": "maroon", "teal": "deep", "slate2": "slate1", "indigo": "navy", "tan": "taupe", "taupe": "umber",
          "soot": "ink", "umber": "soot", "cream0": "grey2", "cream1": "grey3", "ochre": "brown"}


def person(cv, x, feet, h, t, look=0, facing=1, rim="gold"):
    """A person with realistic proportions (head one seventh of the height): legs in trousers, shoes, jacket
    with sleeves, hands, neck, face and hair. Two-frame idle (0.5 s per frame): breath lifts head and shoulders,
    the weight shifts to one leg, the arms swing out a pixel. Light from the upper right: the left part of every
    body run is shaded, the right edge carries a rim. Below 26 px it falls back to the small rigged figure.
    Returns the drawn box (x0, y0, x1, y1)."""
    if h < 26:
        return human(cv, x, feet, h, t, mode="idle", look=look, facing=facing)
    L = PERSON_LOOKS[look % len(PERSON_LOOKS)]
    fr = int(math.floor(t * 2)) % 2
    up = max(1, round(h / 170)) * fr                  # breath: upper body up by a pixel or two on frame 1
    sway = max(1, round(h / 200)) * fr                # arms out a pixel on frame 1
    F = facing
    before = cv.get().copy()
    u = h / 7.0
    y_of = lambda f: feet - f * h                      # height fraction -> y
    crotch, knee, ankle = y_of(0.47), y_of(0.26), y_of(0.04)
    hip_w, waist_w, sh_w = 0.12 * h, 0.105 * h, 0.13 * h
    # legs: frame 1 shifts weight onto the far leg (its knee straight, the near knee eased out a pixel)
    for side, ease in ((-1, 0), (1, fr)):
        lx = x + side * 0.058 * h
        kx = lx + side * (0.004 * h + ease)
        ax = lx + side * 0.002 * h
        cv.poly([(lx - 0.062 * h, crotch - 0.02 * h), (lx + 0.062 * h, crotch - 0.02 * h), (kx + 0.048 * h, knee),
                 (ax + 0.038 * h, ankle), (ax - 0.038 * h, ankle), (kx - 0.048 * h, knee)], L["legs"])
        cv.rect(ax - 0.04 * h, ankle - 0.01 * h, 0.08 * h, max(1, 0.012 * h), _SHADE.get(L["legs"], "ink"))  # hem
        sx0 = ax - 0.045 * h if F > 0 else ax - 0.075 * h
        cv.poly([(sx0, feet), (sx0 + 0.12 * h, feet), (sx0 + 0.11 * h, feet - 0.025 * h), (sx0 + 0.04 * h, ankle + 0.004 * h),
                 (sx0 + 0.01 * h, ankle + 0.004 * h)], L["shoe"])
    cv.poly([(x - hip_w, crotch - 0.05 * h), (x + hip_w, crotch - 0.05 * h), (x + 0.02 * h, crotch + 0.01 * h),
             (x - 0.02 * h, crotch + 0.01 * h)], L["legs"])
    # torso: jacket from shoulders to below the hips, shirt opening, placket, buttons
    sh_y, waist_y, hem_y = y_of(0.815) - up, y_of(0.56), y_of(0.445)
    cv.poly([(x - sh_w, sh_y + 0.01 * h), (x - 0.06 * h, sh_y - 0.01 * h), (x + 0.06 * h, sh_y - 0.01 * h), (x + sh_w, sh_y + 0.01 * h),
             (x + waist_w, waist_y), (x + hip_w + 0.005 * h, hem_y), (x - hip_w - 0.005 * h, hem_y), (x - waist_w, waist_y)], L["jacket"])
    cv.poly([(x - 0.035 * h, sh_y - 0.008 * h), (x + 0.035 * h, sh_y - 0.008 * h), (x, sh_y + 0.11 * h)], L["shirt"])
    cv.line([(x, sh_y + 0.11 * h), (x, hem_y)], _SHADE.get(L["jacket"], "ink"))
    for k in range(3):
        cv.px(x + F * 0.012 * h, sh_y + (0.15 + 0.08 * k) * h, "gold")
    # arms: sleeves to the wrist, hands; slightly bent at the elbow, swinging out a pixel on frame 1
    for side in (-1, 1):
        s0 = (x + side * (sh_w - 0.02 * h), sh_y + 0.02 * h)
        el = (x + side * (sh_w + 0.012 * h + sway), y_of(0.6) - up * 0.5)
        wr = (x + side * (sh_w + 0.005 * h + sway), y_of(0.475))
        aw, fw = 0.032 * h, 0.026 * h
        cv.poly([(s0[0] - aw, s0[1]), (s0[0] + aw, s0[1]), (el[0] + fw + 0.004 * h, el[1]), (el[0] - fw - 0.004 * h, el[1])], L["jacket"])
        cv.poly([(el[0] - fw - 0.004 * h, el[1]), (el[0] + fw + 0.004 * h, el[1]), (wr[0] + fw, wr[1]), (wr[0] - fw, wr[1])], L["jacket"])
        cv.rect(wr[0] - fw, wr[1] - 0.008 * h, 2 * fw, max(1, 0.012 * h), _SHADE.get(L["jacket"], "ink"))   # cuff
        cv.ellipse(wr[0], wr[1] + 0.03 * h, 0.022 * h, 0.034 * h, L["skin"])
    # neck, head, hair, face (three-quarter view toward `facing`)
    head_cy = y_of(1) + 0.5 * u - up
    cv.rect(x - 0.03 * h, head_cy + 0.35 * u, 0.06 * h, sh_y - head_cy - 0.3 * u, L["skin"])
    hx = x + F * 0.01 * h
    cv.ellipse(hx, head_cy, 0.39 * u, 0.5 * u, L["skin"])
    cv.ellipse(hx + F * 0.18 * u, head_cy + 0.3 * u, 0.22 * u, 0.2 * u, L["skin"])                     # jaw toward facing
    cv.ellipse(hx - F * 0.05 * u, head_cy - 0.24 * u, 0.41 * u, 0.3 * u, L["hair"])                   # hair cap
    cv.ellipse(hx - F * 0.26 * u, head_cy - 0.02 * u, 0.16 * u, 0.36 * u, L["hair"])                  # back of the head
    cv.ellipse(hx - F * 0.12 * u, head_cy + 0.04 * u, 0.06 * u, 0.1 * u, _SHADE.get(L["skin"], "umber"))  # ear
    ex = hx + F * 0.2 * u
    cv.rect(ex - 0.03 * u, head_cy - 0.02 * u, max(1, 0.07 * u), max(1, 0.06 * u), "ink")             # eye
    cv.rect(ex - 0.07 * u, head_cy - 0.13 * u, max(1, 0.14 * u), max(1, 0.03 * u), L["hair"])         # brow
    cv.px(hx + F * 0.39 * u, head_cy + 0.1 * u, _SHADE.get(L["skin"], "umber"))                       # nose tip
    cv.rect(hx + F * 0.12 * u, head_cy + 0.28 * u, max(1, 0.12 * u), 1, _SHADE.get(L["skin"], "umber"))  # mouth
    # light from the upper right: shade the left part of each horizontal run, rim the right edge of the figure
    a = cv.get()
    x0i, x1i = max(0, int(x - 0.3 * h) + cv.ox), min(cv.w, int(x + 0.3 * h) + cv.ox + 2)
    y0i, y1i = max(0, int(feet - h - 2) + cv.oy), min(cv.h, int(feet) + cv.oy + 1)
    sub, ref = a[y0i:y1i, x0i:x1i], before[y0i:y1i, x0i:x1i]
    drawn = (sub != ref).any(-1)
    lut = {tuple(int(v) for v in cv.pal.c(k)[:3]): cv.pal.c(v)[:3] for k, v in _SHADE.items()}
    rimc = cv.pal.c(rim)[:3]
    for r in range(drawn.shape[0]):
        idx = np.flatnonzero(drawn[r])
        if not len(idx):
            continue
        lo, hi = idx[0], idx[-1]
        cut = lo + 0.22 * (hi - lo + 1) if F > 0 else hi - 0.22 * (hi - lo + 1)
        for run in np.split(idx, np.flatnonzero(np.diff(idx) > 1) + 1):
            edge = run[:2] if F > 0 else run[-2:]           # every part keeps a shaded edge on the far side
            for c in run:
                if (c < cut if F > 0 else c > cut) or c in edge:
                    s_ = lut.get(tuple(int(v) for v in sub[r, c, :3]))
                    if s_ is not None:
                        sub[r, c, :3] = s_
        if r > 2:
            sub[r, idx[-1] if F > 0 else idx[0], :3] = rimc
    a[y0i:y1i, x0i:x1i] = sub
    cv.set(a)
    return (x - 0.2 * h, feet - h, x + 0.2 * h, feet)


def drawn_extent(before, after, axis=0):
    """Measured size of what was drawn between two canvas snapshots: (first, last) row (axis 0) or column
    (axis 1) index of changed pixels, or None. Used by the scale-consistency gate."""
    ch = (before != after).any(-1)
    hit = np.flatnonzero(ch.any(axis=1 - axis))
    return (int(hit[0]), int(hit[-1])) if len(hit) else None


# ---------- elephant (cloud-weight R5): one sprite design, side view, facing right, light from the upper right ----------
ELEPHANT_FRAMES = 8                       # walk cycle frames (lateral-sequence walk: near hind, near fore, far hind, far fore)
_ELE_CACHE = {}
_ELE_TONES = {   # body, shade, dark (far legs, ear back), lit, outline
    0: ("grey0", "slate3", "slate2", "grey1", "slate1"),
    1: ("taupe", "grey0", "slate3", "grey2", "slate1"),
}


def _elephant_canvas(pal, S, frame, tone=0, rim="gold"):
    """Draw one elephant sprite of shoulder height S px into its own canvas; feet on the canvas's bottom margin."""
    from .canvas import Canvas
    body, shade, dark, lit, line = _ELE_TONES.get(tone, _ELE_TONES[0])
    W, H = int(S * 2.1) + 8, int(S * 1.25) + 8
    cv = Canvas(W, H, pal)
    cx, fy = W * 0.44, H - 4                 # body centre column, feet row
    ph = frame / ELEPHANT_FRAMES

    def P(u, v):
        return cx + u * S, fy + v * S

    def leg(hip_u, off, col, wid):
        s = (ph + off) % 1.0
        A = 0.16
        if s < 0.35:                         # swing: foot lifts and moves forward
            k = s / 0.35
            fu, lift = -A + 2 * A * (0.5 - 0.5 * math.cos(math.pi * k)), 0.07 * math.sin(math.pi * k)
        else:                                # stance: foot planted, body passes over it
            k = (s - 0.35) / 0.65
            fu, lift = A - 2 * A * k, 0.0
        hx, hy = P(hip_u, -0.56)
        kx, ky = P(hip_u + fu * 0.45 + (0.05 if s < 0.35 else 0.0), -0.28 - lift * 0.8)     # knee bends a little in the swing
        fx_, fy_ = P(hip_u + fu, -lift)
        w = wid * S / 2
        cv.poly([(hx - w, hy), (hx + w, hy), (kx + w * 0.95, ky), (kx - w * 0.95, ky)], col)
        cv.poly([(kx - w * 0.95, ky), (kx + w * 0.95, ky), (fx_ + w * 0.9, fy_), (fx_ - w * 0.9, fy_)], col)
        cv.rect(fx_ - w * 1.05, fy_ - max(1, 0.06 * S), 2.1 * w, max(1, 0.06 * S), col)        # foot pad
        if S >= 18:
            for j in (-1, 1):                # toenails on the front of the foot
                cv.px(fx_ + w * 0.55 + j * 0.0, fy_ - 1 - (j + 1) // 2 * max(1, int(0.03 * S)), "cream0")
        return fx_

    # far legs (darker, behind the body), then the far ear edge
    leg(-0.30, 0.50, dark, 0.18)
    leg(0.34, 0.75, dark, 0.18)
    # tail behind the rump, swinging with the walk
    sw = 0.05 * math.sin(2 * math.pi * ph)
    cv.line([P(-0.56, -0.76), P(-0.63 + sw * 0.5, -0.58), P(-0.64 + sw, -0.42)], shade, max(1, int(0.035 * S)))
    tx, ty = P(-0.64 + sw, -0.40)
    cv.ellipse(tx, ty, max(1, 0.03 * S), max(1, 0.05 * S), line)
    # body: shade mass first, lit mass on top shifted toward the sun (belly stays in shade)
    for (u, v, rx, ry) in ((-0.02, -0.64, 0.55, 0.31), (0.22, -0.79, 0.27, 0.21), (-0.38, -0.73, 0.22, 0.21)):
        cv.ellipse(*P(u, v), rx * S, ry * S, shade)
    for (u, v, rx, ry) in ((0.0, -0.69, 0.52, 0.25), (0.23, -0.82, 0.25, 0.18), (-0.37, -0.76, 0.2, 0.18)):
        cv.ellipse(*P(u, v), rx * S, ry * S, body)
    cv.ellipse(*P(0.10, -0.86), 0.30 * S, 0.09 * S, lit)                  # lit back toward the sun
    # near legs (body colour, shaded on the side away from the light)
    for hip_u, off in ((-0.32, 0.0), (0.32, 0.25)):
        leg(hip_u, off, body, 0.20)
    # head with a domed forehead
    cv.ellipse(*P(0.56, -0.84), 0.19 * S, 0.21 * S, body)
    cv.ellipse(*P(0.55, -0.97), 0.13 * S, 0.09 * S, body)
    if S >= 16:
        cv.ellipse(*P(0.60, -0.97), 0.08 * S, 0.05 * S, lit)
    else:                                                  # small sizes: fill the neck dip so the head reads as one dome
        cv.ellipse(*P(0.43, -0.90), 0.13 * S, 0.11 * S, body)
    # trunk: tapering beads from the face down to a curled tip, swinging with the walk
    tsw = 0.035 * math.sin(2 * math.pi * ph + 1.2)
    pts = [(0.70, -0.80), (0.76, -0.62), (0.79, -0.44), (0.80, -0.27), (0.79 + tsw * 0.6, -0.13), (0.83 + tsw, -0.05)]
    n = 18
    for i in range(n + 1):
        a = i / n * (len(pts) - 1)
        j = min(int(a), len(pts) - 2)
        f = a - j
        u = pts[j][0] + (pts[j + 1][0] - pts[j][0]) * f + tsw * (i / n) ** 2
        v = pts[j][1] + (pts[j + 1][1] - pts[j][1]) * f
        r = (0.085 - 0.045 * i / n) * S
        x_, y_ = P(u, v)
        cv.ellipse(x_ - 0.2, y_, max(0.6, r), max(0.6, r), shade if S < 14 else body)
        if S >= 18 and i % 3 == 1 and i < n - 2:          # trunk wrinkles
            cv.px(x_ - r * 0.6, y_, shade)
    if S >= 14:
        cv.line([P(0.78, -0.62), P(0.80, -0.30)], shade)   # shaded back edge of the trunk
    # tusks
    tw = 1 if S < 30 else 2
    cv.line([P(0.66, -0.66), P(0.74, -0.55), P(0.86, -0.52)], "cream1", tw)
    if S >= 18:
        cv.px(*P(0.86, -0.52), "cream0")
    # ear: large flap over the side of the head, flapping a little with the walk
    flap = 1.0 + 0.07 * math.sin(2 * math.pi * ph * 2)
    ex, ey = P(0.41, -0.73)                               # ear top stays under the head line
    cv.ellipse(ex, ey, 0.18 * S * flap, 0.25 * S, dark if S >= 16 else shade)
    cv.ellipse(ex + 0.02 * S, ey + 0.01 * S, 0.15 * S * flap, 0.22 * S, shade)
    cv.ellipse(ex + 0.04 * S, ey - 0.02 * S, 0.11 * S * flap, 0.16 * S, body)
    if S >= 14:
        cv.arc(ex, ey, 0.17 * S * flap, 0.24 * S, 100, 250, dark, 1)
        cv.arc(ex + 0.03 * S, ey, 0.09 * S, 0.17 * S, 280, 80, shade, 1)   # ear fold
    # eye
    exx, eyy = P(0.62, -0.90)
    cv.px(exx, eyy, "ink")
    if S >= 24:
        cv.px(exx + 1, eyy, "ink")
        cv.px(exx, eyy - 1, shade)
    if S >= 24:                                            # skin creases on the near legs and the flank
        for k in range(3):
            cv.line([P(-0.32 - 0.05, -0.22 - 0.08 * k), P(-0.32 + 0.04, -0.21 - 0.08 * k)], shade)
            cv.line([P(-0.18 + 0.12 * k, -0.52), P(-0.14 + 0.12 * k, -0.45)], shade)
    # light: core shadow on the lower left edges, rim on the upper right, dark outline outside the silhouette
    if S >= 12:
        cv.shade(shade, 1, -1)
    cv.rim(rim if S >= 12 else lit, 1, -1)
    a = cv.get()
    solid = a[..., 3] > 0
    grow = solid.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)) if S >= 16 else ((1, 0), (0, -1)):
        grow |= np.roll(np.roll(solid, dy, 0), dx, 1)
    ring = grow & ~solid
    a[ring, :3] = pal.c(line)[:3]
    a[ring, 3] = 255
    cv.set(a)
    return cv, (cx, fy)


def elephant(cv, x, feet, S, phase, tone=0, rim="gold"):
    """One elephant (shoulder height S px) with its feet at row `feet` and its body centre at column x, walking right.
    phase in 0..1 picks the walk-cycle frame. Sprites are cached per (size, frame)."""
    S = max(6, int(round(S)))
    fr = int(phase * ELEPHANT_FRAMES) % ELEPHANT_FRAMES
    key = (id(cv.pal), S, fr, tone, rim)
    if key not in _ELE_CACHE:
        _ELE_CACHE[key] = _elephant_canvas(cv.pal, S, fr, tone, rim)
    spr, (ox, oy) = _ELE_CACHE[key]
    cv.blit(spr, x - ox, feet - oy)
    return spr


def elephant_extent(pal, S):
    """Measured shoulder height and overall length in px of the sprite at shoulder height S (scale gate)."""
    from .canvas import Canvas
    spr, (ox, oy) = _elephant_canvas(pal, int(round(S)), 0)
    a = spr.get()[..., 3] > 0
    rows = np.flatnonzero(a.any(1))
    # shoulder: the column over the shoulder hump (u = 0.22), feet row to the first painted row (outline excluded)
    col = int(round(ox + 0.22 * S))
    hit = np.flatnonzero(a[:, col])
    shoulder = (int(oy) - int(hit[0])) if len(hit) else 0
    return shoulder, int(rows[-1] - rows[0] + 1)
