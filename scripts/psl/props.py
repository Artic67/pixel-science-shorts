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
