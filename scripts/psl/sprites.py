"""Sprite helpers that keep figures, depth order and knots honest (GRAPHICS_QA_RULES R1, R2, R4).

draw_by_ground  compose objects back to front by the screen y of their base (R1)
grid_sprite     paint a hand-authored character grid with a colour map (R2, R9)
astronaut       a suited figure built from hand-authored joint tables per pose, limbs with volume (R2)
cast_shadow     a true silhouette shadow of any sprite on a ground line, from one light direction (R7)
knot_segments   a trefoil or figure-eight knot from its 3D curve, segments sorted by depth (R4)"""
import math

import numpy as np
from PIL import Image, ImageDraw

from functools import lru_cache

from psl.canvas import Canvas, value_noise
from psl.depth import soft_dither_fade
from psl.style import B4, _PAL, bayer, blit_arr, blotch, rgb  # noqa: F401


def draw_by_ground(items):
    """items: [(ground_y, draw_fn), ...]. Calls draw_fn() for each, farthest (smallest ground_y) first.
    Ties keep their list order. Returns the ground_y order used, for tests and logs."""
    order = sorted(range(len(items)), key=lambda i: (items[i][0], i))
    for i in order:
        items[i][1]()
    return [items[i][0] for i in order]


def grid_sprite(rows, cmap, pal, scale=1, flip=False):
    """rows: list of equal-length strings; cmap: {char: palette name}; '.' or ' ' is transparent.
    Returns an RGBA PIL image scaled by an integer."""
    h, w = len(rows), max(len(r) for r in rows)
    a = np.zeros((h, w, 4), np.uint8)
    for y, r in enumerate(rows):
        for x, ch in enumerate(r):
            if ch in cmap:
                a[y, x, :3] = pal.c(cmap[ch])[:3]
                a[y, x, 3] = 255
    if flip:
        a = a[:, ::-1]
    im = Image.fromarray(a, "RGBA")
    if scale != 1:
        im = im.resize((w * scale, h * scale), Image.NEAREST)
    return im


# ---------------------------------------------------------------- astronaut
# Grid: 32 x 64 cells, facing right, feet on y = 64. Head unit 10.7 cells (helmet 11), legs 34 cells (53%).
# Each pose is authored by hand as joint positions; nothing is rotated from another pose.
POSES = {
    "stand":  {"hip": (16, 33), "sho": (16, 15), "hel": (17, 7),
               "fk": (14, 46), "fa": (14, 58), "nk": (18, 46), "na": (18, 58),
               "fe": (13, 24), "fh": (13, 32), "ne": (19, 24), "nh": (20, 32)},
    "crouch": {"hip": (12, 43), "sho": (19, 27), "hel": (22, 19),
               "fk": (21, 47), "fa": (14, 58), "nk": (24, 48), "na": (17, 58),
               "fe": (12, 33), "fh": (7, 39), "ne": (14, 34), "nh": (9, 40)},
    "push":   {"hip": (17, 31), "sho": (19, 13), "hel": (21, 5),
               "fk": (16, 45), "fa": (14, 57), "nk": (19, 45), "na": (17, 57),
               "fe": (25, 12), "fh": (30, 5), "ne": (26, 13), "nh": (32, 7)},
    "apex":   {"hip": (16, 32), "sho": (16, 15), "hel": (17, 7),
               "fk": (11, 44), "fa": (9, 55), "nk": (21, 44), "na": (24, 54),
               "fe": (4, 18), "fh": (-5, 14), "ne": (25, 19), "nh": (33, 15)},
    "land":   {"hip": (13, 42), "sho": (18, 26), "hel": (21, 18),
               "fk": (21, 47), "fa": (14, 58), "nk": (24, 48), "na": (17, 58),
               "fe": (24, 31), "fh": (29, 35), "ne": (25, 32), "nh": (31, 36)},
}
SUIT = ("white", "grey4", "grey3")          # lit, mid, shade (near side)
SUIT_FAR = ("grey4", "grey3", "grey2")      # far limbs sit one tone down
EDGE = "slate1"
PAD = 10                                     # sprite canvas margin around the 32 x 64 grid


def _cap(d, pal, p0, p1, w, tones, ox, oy):
    """Limb with volume: shade body offset to the right (light from the upper left), mid body, lit edge."""
    lit, mid, shade = (pal.c(c)[:3] for c in tones)
    a = (p0[0] + ox, p0[1] + oy)
    b = (p1[0] + ox, p1[1] + oy)
    r = w / 2.0
    for col, dx, dy, rr in ((shade, 1, 0, r), (mid, 0, 0, r - 0.5)):
        d.line([(a[0] + dx, a[1] + dy), (b[0] + dx, b[1] + dy)], fill=col, width=int(round(rr * 2)))
        for q in (a, b):
            d.ellipse([q[0] + dx - rr, q[1] + dy - rr, q[0] + dx + rr, q[1] + dy + rr], fill=col)
    # lit stripe on the side that faces the light (left of the limb axis)
    ang = math.atan2(b[1] - a[1], b[0] - a[0])
    nx, ny = math.sin(ang), -math.cos(ang)
    if nx > 0:
        nx, ny = -nx, -ny
    off = r - 1.2
    d.line([(a[0] + nx * off, a[1] + ny * off), (b[0] + nx * off, b[1] + ny * off)], fill=lit, width=1)


def _quad(p0, p1, w0, w1, back=0.0):
    """Quad around the axis p0 -> p1 with widths w0 at p0 and w1 at p1, shifted 'back' along the normal."""
    ang = math.atan2(p1[1] - p0[1], p1[0] - p0[0])
    nx, ny = -math.sin(ang), math.cos(ang)          # normal pointing to the figure's back (left when upright)
    if nx > 0:
        nx, ny = -nx, -ny
    c0 = (p0[0] + nx * back, p0[1] + ny * back)
    c1 = (p1[0] + nx * back, p1[1] + ny * back)
    return [(c0[0] + nx * w0 / 2, c0[1] + ny * w0 / 2), (c1[0] + nx * w1 / 2, c1[1] + ny * w1 / 2),
            (c1[0] - nx * w1 / 2, c1[1] - ny * w1 / 2), (c0[0] - nx * w0 / 2, c0[1] - ny * w0 / 2)]


def astronaut(pal, pose="stand", scale=1, flip=False):
    """Suited astronaut, original design: white suit in 3 tones, gold visor with one highlight, backpack with depth,
    boots with soles. No flag, patch or lettering. Returns (RGBA image, feet point (x, y) inside the image)."""
    J = POSES[pose]
    W, H = 32 + 2 * PAD, 64 + 2 * PAD
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    o = PAD
    C = lambda n: pal.c(n)[:3]

    def boot(ank, tones):
        x, y = ank[0] + o, ank[1] + o
        heel_up = pose == "push"
        body = [(x - 3, y - 2), (x + 5, y - 2), (x + 7, y + 3), (x + 7, y + 5), (x - 3, y + 5)]
        if heel_up:
            body = [(x - 3, y - 3), (x + 4, y - 1), (x + 8, y + 4), (x + 8, y + 6), (x + 1, y + 6), (x - 3, y + 2)]
        d.polygon(body, fill=C(tones[1]))
        d.line([body[0], body[1]], fill=C(tones[0]), width=1)
        sole = [(x - 3, y + 5), (x + 7, y + 5)] if not heel_up else [(x + 1, y + 6), (x + 8, y + 6)]
        d.line(sole, fill=C("slate2"), width=2)

    def leg(hip, kn, an, tones):
        _cap(d, pal, hip, kn, 8, tones, o, o)
        _cap(d, pal, kn, an, 7, tones, o, o)
        boot(an, ("grey3", "grey2") if tones is SUIT_FAR else ("grey4", "grey3"))

    def arm(sho, el, ha, tones):
        _cap(d, pal, sho, el, 6, tones, o, o)
        _cap(d, pal, el, ha, 6, tones, o, o)
        g = (ha[0] + o, ha[1] + o)
        d.ellipse([g[0] - 3, g[1] - 3, g[0] + 3, g[1] + 3], fill=C("grey2" if tones is SUIT_FAR else "grey3"))

    sho, hip = J["sho"], J["hip"]
    leg(hip, J["fk"], J["fa"], SUIT_FAR)
    arm(sho, J["fe"], J["fh"], SUIT_FAR)
    # backpack: a box behind the torso, 9.6 cells deep (0.9 head width)
    pack = _quad((sho[0], sho[1] - 1), (hip[0], hip[1] - 5), 10, 10, back=9.5)
    pack = [(x + o, y + o) for x, y in pack]
    d.polygon(pack, fill=C("grey3"))
    d.line([pack[0], pack[1]], fill=C("grey4"), width=2)
    d.line([pack[1], pack[2]], fill=C("grey2"), width=1)
    # torso
    tor = [(x + o, y + o) for x, y in _quad(sho, hip, 13, 12)]
    d.polygon(tor, fill=C("grey4"))
    d.line([tor[0], tor[1]], fill=C("white"), width=3)                 # lit back edge
    d.line([tor[2], tor[3]], fill=C("grey3"), width=2)                 # shaded front edge
    mid = ((sho[0] + hip[0]) / 2 + o, (sho[1] + hip[1]) / 2 + o + 2)
    d.rectangle([mid[0] - 1, mid[1] - 2, mid[0] + 3, mid[1] + 1], fill=C("grey2"))   # chest control box
    hb = _quad((hip[0], hip[1] - 1), (hip[0] + 0.01, hip[1] + 2), 13, 13)              # waist ring
    d.polygon([(x + o, y + o) for x, y in hb], fill=C("grey3"))
    leg(hip, J["nk"], J["na"], SUIT)
    # helmet: white shell, gold visor on the facing side, one highlight
    hx, hy = J["hel"][0] + o, J["hel"][1] + o
    d.ellipse([hx - 6, hy - 6, hx + 6, hy + 6], fill=C("grey3"))
    d.ellipse([hx - 6, hy - 6, hx + 5, hy + 5], fill=C("white"))
    d.ellipse([hx - 1, hy - 4, hx + 6, hy + 4], fill=C("ochre"))
    d.ellipse([hx - 1, hy - 4, hx + 5, hy + 3], fill=C("gold"))
    d.rectangle([hx, hy - 3, hx + 1, hy - 2], fill=C("cream1"))
    d.rectangle([hx - 4, hy + 6, hx + 3, hy + 7], fill=C("grey3"))     # neck ring
    arm(sho, J["ne"], J["nh"], SUIT)
    # 1 px dark outline around the whole silhouette so it reads on bright regolith
    a = np.array(im)
    solid = a[..., 3] > 0
    grow = solid.copy()
    for dy, dx in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        grow |= np.roll(np.roll(solid, dy, 0), dx, 1)
    edge = grow & ~solid
    a[edge, :3] = C(EDGE)
    a[edge, 3] = 255
    if flip:
        a = a[:, ::-1]
    im = Image.fromarray(a, "RGBA")
    fx = (PAD + 16) if not flip else (W - PAD - 16)
    feet = (fx, PAD + 64)
    if scale != 1:
        im = im.resize((W * scale, H * scale), Image.NEAREST)
        feet = (feet[0] * scale, feet[1] * scale)
    return im, feet


def proportions(pose="stand"):
    """Measured proportions of the authored joint table (head units), for tests and the R9 spec."""
    J = POSES[pose]
    head = 11.0
    total = 64.0
    legs = 64 - J["hip"][1]
    return {"heads_tall": total / head, "leg_share": legs / total, "pack_depth_heads": 9.5 / head,
            "limb_thickness_heads": 6.0 / head}


def cast_shadow(cv, im, x, y, feet, ground_y, color, alt=0.0, length=1.5, rise=0.12, clip=None):
    """Project the sprite's silhouette onto a flat ground seen from a low camera. The sprite is drawn with its image
    origin at (x, y) in home px; feet is the feet point inside the image; alt is the height of the feet above the
    ground in px. A pixel u px above the ground lands length * u to the right and rise * u up (sun low on the left)."""
    a = np.asarray(im)[..., 3] > 0
    ys, xs = np.nonzero(a)
    if not len(xs):
        return
    u = (feet[1] - ys) + alt
    sx = x + xs + length * u
    sy = ground_y - rise * u
    pts = set()
    for px_, py_ in zip(np.round(sx).astype(int), np.round(sy).astype(int)):
        pts.add((px_, py_))
    pts = list(pts)
    if clip is not None:                                # keep the shadow on its own surface (a lane, a ledge)
        pts = [p for p in pts if clip[0] <= p[0] < clip[1] - 1]
    cv.dots(pts, color)
    cv.dots([(p[0] + 1, p[1]) for p in pts], color)


# ---------------------------------------------------------------- knots
def knot_curve(kind="trefoil", n=600):
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    if kind == "trefoil":
        x, y, z = np.sin(t) + 2 * np.sin(2 * t), np.cos(t) - 2 * np.cos(2 * t), -np.sin(3 * t)
    elif kind == "figure8":
        x, y, z = (2 + np.cos(2 * t)) * np.cos(3 * t), (2 + np.cos(2 * t)) * np.sin(3 * t), np.sin(4 * t)
    else:
        raise ValueError(kind)
    return np.stack([x, y, z], 1)


def knot_segments(kind="trefoil", n=600):
    """Closed polyline segments ((x0, y0), (x1, y1), z) sorted back to front: draw in order and every crossing
    comes out over and under correctly."""
    p = knot_curve(kind, n)
    q = np.roll(p, -1, 0)
    segs = [((a[0], a[1]), (b[0], b[1]), (a[2] + b[2]) / 2) for a, b in zip(p, q)]
    return sorted(segs, key=lambda s: s[2])


def knot_crossings(kind="trefoil", n=400):
    """Count projected self-crossings of the knot curve (3 for the trefoil, 4 for the figure-eight)."""
    p = knot_curve(kind, n)[:, :2]
    q = np.roll(p, -1, 0)
    cnt = 0
    for i in range(n):
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            a, b, c, d_ = p[i], q[i], p[j], q[j]
            d1 = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
            d2 = (b[0] - a[0]) * (d_[1] - a[1]) - (b[1] - a[1]) * (d_[0] - a[0])
            d3 = (d_[0] - c[0]) * (a[1] - c[1]) - (d_[1] - c[1]) * (a[0] - c[0])
            d4 = (d_[0] - c[0]) * (b[1] - c[1]) - (d_[1] - c[1]) * (b[0] - c[0])
            if d1 * d2 < 0 and d3 * d4 < 0:
                cnt += 1
    return cnt


# ====================================================================== library v1: sprites from the four films
# from films/airplane-windows/local_aw_art.py (SUIT)
WORKER_SUIT = ("orange", "rust", "maroon")


# from films/airplane-windows/local_aw_art.py (person)
def worker(cv, x, feet, h, t=0.0, facing=1, look_up=0.0, pose="stand"):
    """Worker in a coverall: 7 heads tall, legs 47% of height, limbs as quads at least half a head wide, three tones.
    Light from the upper left. pose "stand" (default) or "kneel": near knee on the ground at `feet`, near shin lying
    back 1.9 head units, far thigh vertical, far foot flat, torso upright, hip 2.0 head units above the ground. h is
    always the standing height. Returns the box."""
    if pose not in ("stand", "kneel"):
        raise ValueError(f"pose must be stand or kneel, not {pose!r}")
    hu = h / 7.0                         # head unit
    lit, mid, shd = WORKER_SUIT
    breath = math.sin(t * 1.7) * 0.25
    hip = feet - 0.47 * h if pose == "stand" else feet - 2.0 * hu
    sh_y = hip - 2.45 * hu + breath
    lw = max(2.0, 0.6 * hu)              # leg width
    aw = max(2.0, 0.5 * hu)              # arm width

    def quad(p0, p1, w0, w1, col):
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        cv.poly([(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
                 (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)], col)

    # far leg and far arm in shadow
    if pose == "kneel":                  # far thigh forward to the raised knee, shin straight down, foot flat
        kx = x + 1.1 * hu * facing
        quad((x + 0.3 * hu * facing, hip), (kx, hip - 0.05 * hu), lw, lw * 0.9, shd)
        quad((kx, hip - 0.05 * hu), (kx + 0.05 * hu * facing, feet - 0.35 * hu), lw * 0.9, lw * 0.85, shd)
        cv.rect(kx - lw / 2 + 0.1 * hu * facing, feet - 0.4 * hu, lw * 1.6, 0.45 * hu, "ink")
    else:
        quad((x + 0.35 * hu * facing, hip), (x + 0.45 * hu * facing, feet - 0.35 * hu), lw, lw * 0.85, shd)
    quad((x + 0.9 * hu * facing, sh_y + 0.3 * hu), (x + 1.05 * hu * facing, hip + 0.3 * hu), aw, aw * 0.85, shd)
    if pose == "stand":
        cv.rect(x + 0.1 * hu * facing - lw / 2, feet - 0.4 * hu, lw * 1.5, 0.45 * hu, "ink")
    # torso: two head widths, lit on the left
    tw = 2.0 * hu
    cv.poly([(x - tw / 2, sh_y), (x + tw / 2, sh_y), (x + tw * 0.42, hip + 0.2 * hu), (x - tw * 0.42, hip + 0.2 * hu)], mid)
    cv.poly([(x - tw / 2, sh_y), (x - tw * 0.1, sh_y), (x - tw * 0.05, hip + 0.2 * hu), (x - tw * 0.42, hip + 0.2 * hu)], lit)
    cv.rect(x + tw * 0.28, sh_y, max(1, tw * 0.22), hip - sh_y, shd)
    cv.rect(x - tw * 0.42, hip - 0.1 * hu, tw * 0.84, max(1, 0.25 * hu), "ink")          # belt
    # near leg
    if pose == "kneel":                  # thigh down to the knee on the ground, shin lying back, boot at its end
        knee = (x - 0.25 * hu * facing, feet - 0.35 * hu)
        heel = (knee[0] - 1.9 * hu * facing, feet - 0.3 * hu)
        quad((x - 0.35 * hu * facing, hip), knee, lw, lw * 0.9, mid)
        quad((x - 0.55 * hu * facing, hip), (knee[0] - 0.2 * hu * facing, knee[1] - 0.3 * hu), max(1, lw * 0.35), max(1, lw * 0.3), lit)
        quad(knee, heel, lw * 0.9, lw * 0.8, mid)
        cv.rect(min(heel[0], heel[0] - 0.5 * hu * facing), feet - 0.45 * hu, 0.5 * hu, 0.45 * hu, "ink")
    else:
        quad((x - 0.35 * hu * facing, hip), (x - 0.4 * hu * facing, feet - 0.35 * hu), lw, lw * 0.9, mid)
        quad((x - 0.55 * hu * facing, hip), (x - 0.58 * hu * facing, feet - 0.35 * hu), max(1, lw * 0.35), max(1, lw * 0.3), lit)
        cv.rect(x - 0.4 * hu * facing - lw * 0.6, feet - 0.4 * hu, lw * 1.6, 0.45 * hu, "ink")
    # near arm
    quad((x - 0.95 * hu * facing, sh_y + 0.3 * hu), (x - 1.1 * hu * facing, hip + 0.25 * hu), aw, aw * 0.85, lit)
    cv.ellipse(x - 1.1 * hu * facing, hip + 0.35 * hu, max(1, aw * 0.45), max(1, aw * 0.45), "tan")
    # head: plain profile, helmet with brim
    hy = sh_y - 0.6 * hu - look_up * 0.15 * hu
    cv.rect(x - 0.25 * hu, sh_y - 0.4 * hu, 0.5 * hu, 0.5 * hu, "tan")
    cv.ellipse(x, hy, 0.48 * hu, 0.55 * hu, "tan")
    cv.ellipse(x + 0.15 * hu, hy + 0.1 * hu, 0.25 * hu, 0.3 * hu, "taupe")
    cv.ellipse(x, hy - 0.25 * hu, 0.55 * hu, 0.38 * hu, "gold")
    cv.rect(x - 0.7 * hu, hy - 0.12 * hu, 1.4 * hu, max(1, 0.18 * hu), "ochre")
    if pose == "kneel":
        x0, x1 = sorted((x - 2.65 * hu * facing, x + 1.75 * hu * facing))
        return (min(x0, x - tw * 0.7), hy - 0.65 * hu, max(x1, x + tw * 0.7), feet)
    return (x - tw * 0.7, hy - 0.65 * hu, x + tw * 0.7, feet)


# from films/airplane-windows/local_aw_art.py (person_props)
def worker_props(h, pose="stand"):
    """Measured proportions (head units) for the R2 check. pose "kneel" adds the kneeling height (head units from the
    ground to the crown) and the shin length lying on the ground."""
    props = {"heads_tall": 7.0, "leg_share": 0.47, "leg_width_heads": 0.6, "arm_width_heads": 0.5}
    if pose == "kneel":
        props.update({"kneel_height_heads": 5.2, "shin_ground_heads": 1.9, "hip_heads": 2.0})
    return props


# from films/acid-rain/local_ar_art.py (COAT)
COAT = ("rose", "maroon", "umber")


# from films/acid-rain/local_ar_art.py (pedestrian)
def pedestrian(cv, x, feet, h, t=0.0, facing=1, coat=COAT, stride=0.0):
    """Generic walker in a long coat: 7 heads, legs 47% of height, limbs as quads with volume, plain profile head,
    near hand raised to an umbrella handle. Light from the upper left. Returns ((hand_x, hand_y), box)."""
    hu = h / 7.0
    lit, mid, shd = coat
    hip = feet - 0.47 * h
    sh_y = hip - 2.45 * hu + math.sin(t * 1.7) * 0.2
    lw = max(2.0, 0.62 * hu)
    aw = max(2.0, 0.5 * hu)
    sw = math.sin(stride) * 0.55 * hu

    def quad(p0, p1, w0, w1, col):
        (x0, y0), (x1, y1) = p0, p1
        L = math.hypot(x1 - x0, y1 - y0) or 1
        nx, ny = -(y1 - y0) / L, (x1 - x0) / L
        cv.poly([(x0 + nx * w0 / 2, y0 + ny * w0 / 2), (x1 + nx * w1 / 2, y1 + ny * w1 / 2),
                 (x1 - nx * w1 / 2, y1 - ny * w1 / 2), (x0 - nx * w0 / 2, y0 - ny * w0 / 2)], col)

    # far leg (trousers in shadow), shoe
    quad((x + 0.3 * hu, hip), (x + 0.3 * hu - sw, feet - 0.3 * hu), lw, lw * 0.85, "navy")
    cv.rect(x + 0.3 * hu - sw - lw * 0.5, feet - 0.4 * hu, lw * 1.5, 0.42 * hu, "ink")
    # far arm hanging
    quad((x + 0.85 * hu, sh_y + 0.3 * hu), (x + 1.0 * hu, hip + 0.1 * hu), aw, aw * 0.85, shd)
    # coat: shoulders to knee, lit on the left, a dark side band on the right
    tw = 2.0 * hu
    knee = hip + 1.4 * hu
    cv.poly([(x - tw / 2, sh_y), (x + tw / 2, sh_y), (x + tw * 0.58, knee), (x - tw * 0.58, knee)], mid)
    cv.poly([(x - tw / 2, sh_y), (x - tw * 0.08, sh_y), (x - tw * 0.1, knee), (x - tw * 0.58, knee)], lit)
    cv.poly([(x + tw * 0.3, sh_y), (x + tw / 2, sh_y), (x + tw * 0.58, knee), (x + tw * 0.34, knee)], shd)
    cv.rect(x - tw * 0.46, hip - 0.15 * hu, tw * 0.92, max(1, 0.22 * hu), shd)           # belt
    cv.rect(x - 1, sh_y + 0.2 * hu, 1, knee - sh_y - 0.3 * hu, shd)                       # front seam
    # near leg below the coat
    quad((x - 0.3 * hu, knee - 0.2 * hu), (x - 0.3 * hu + sw, feet - 0.3 * hu), lw, lw * 0.9, "slate1")
    cv.rect(x - 0.3 * hu + sw - lw * 0.7, feet - 0.4 * hu, lw * 1.6, 0.42 * hu, "ink")
    # near arm raised: upper arm out, forearm up to the handle
    sx, sy = x - 0.85 * hu, sh_y + 0.35 * hu
    ex, ey = x - 1.55 * hu, sh_y + 1.1 * hu
    hx, hy = x - 1.45 * hu, sh_y - 0.25 * hu
    quad((sx, sy), (ex, ey), aw, aw * 0.9, lit)
    quad((ex, ey), (hx, hy), aw * 0.9, aw * 0.8, lit)
    cv.ellipse(hx, hy, max(1, aw * 0.5), max(1, aw * 0.5), "tan")
    # head: plain profile, dark hair over the back, collar
    hy0 = sh_y - 0.62 * hu
    cv.rect(x - 0.22 * hu, sh_y - 0.35 * hu, 0.44 * hu, 0.45 * hu, "tan")
    cv.ellipse(x, hy0, 0.47 * hu, 0.55 * hu, "tan")
    cv.ellipse(x + 0.16 * hu * facing, hy0 - 0.08 * hu, 0.42 * hu, 0.5 * hu, "soot")
    cv.ellipse(x - 0.3 * hu * facing, hy0 + 0.05 * hu, 0.12 * hu, 0.2 * hu, "taupe")
    cv.rect(x - tw * 0.3, sh_y - 0.1 * hu, tw * 0.6, 0.3 * hu, shd)
    return (hx, hy), (x - tw * 0.7, hy0 - 0.6 * hu, x + tw * 0.7, feet)


# from films/acid-rain/local_ar_art.py (pedestrian_props)
def pedestrian_props():
    return {"heads_tall": 7.0, "leg_share": 0.47, "leg_width_heads": 0.62, "arm_width_heads": 0.5}


# from films/acid-rain/local_ar_art.py (umbrella)
def umbrella(cv, hx, hy, r, colors=("red", "rust", "maroon"), lift=1.25, dx=0.0):
    """Umbrella held at (hx, hy): shaft, eight-panel canopy as a half dome with scalloped rim, three tones by facing
    (lit left panels, dark right), ribs and tip. Returns the canopy box (used to keep rain out from under it)."""
    cx, cy = hx + dx, hy - r * lift
    cv.line([(hx, hy + 2), (cx, cy - r * 0.55)], "slate1", 1)
    cv.arc(hx + 2, hy + 2, 2, 2, 0, 180, "slate1", 1)
    ry = r * 0.78
    n = 8
    for i in range(n):
        a0, a1 = math.pi + i * math.pi / n, math.pi + (i + 1) * math.pi / n
        p = [(cx, cy - ry)]
        for a in np.linspace(a0, a1, 6):
            p.append((cx + math.cos(a) * r, cy + 2 + math.sin(a) * 0.0))
        col = colors[0] if i < 3 else colors[1] if i < 6 else colors[2]
        top = [(cx + math.cos(a) * r * 0.98, cy - math.sin(-a) * ry * 0 + math.sin(a) * ry) for a in np.linspace(a0, a1, 6)]
        cv.poly([(cx, cy)] + top, col)
    # scalloped rim
    for i in range(n):
        a = math.pi + (i + 0.5) * math.pi / n
        x = cx + math.cos(a) * r * 0.96
        cv.ellipse(x, cy + 1, r / n * 1.05, 2.2, colors[0] if i < 3 else colors[1] if i < 6 else colors[2])
    cv.rect(cx - r, cy, 2 * r, 2, colors[2])
    for i in range(1, n):
        a = math.pi + i * math.pi / n
        cv.line([(cx, cy - ry), (cx + math.cos(a) * r * 0.98, cy + math.sin(a) * ry * 0.15)], colors[2], 1)
    cv.line([(cx, cy - ry), (cx, cy - ry - 4)], "slate1", 1)
    cv.rect(cx - r * 0.75, cy - ry * 0.75, r * 0.35, 1, "salmon")                       # specular on the lit side
    return (cx - r - 1, cy - ry - 4, cx + r + 1, cy + 3)


# from films/sun-explosions/local_sb_art.py (_sun_tex)
@lru_cache(maxsize=16)
def _sun_tex(r, seed):
    n = 2 * r + 1
    g1 = value_noise(n, n, max(3.0, r / 9.0), seed, 3)          # granulation cells
    g2 = value_noise(n, n, max(2.0, r / 30.0), seed + 7, 2)     # fine grain
    big = value_noise(n, n, max(6.0, r / 2.5), seed + 3, 2)     # supergranulation / faculae
    return g1, g2, big


# from films/sun-explosions/local_sb_art.py (sun_disc)
def sun_disc(r, seed=3, t=0.0, corona=1.55, prom=((-2.3, 0.22, 0.30), (0.5, 0.16, 0.22), (2.6, 0.12, 0.15)), grain=0.42):
    """RGBA array (side 2*R_out+1) of the Sun: limb-darkened disc, two-scale granulation, prominence arcs on the limb,
    corona haze. prom: (angle rad from +x, half-width rad, height share of r). t shifts the granulation slowly."""
    r = int(r)
    R = int(math.ceil(r * corona)) + 2
    n = 2 * R + 1
    y, x = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(x * x + y * y)
    out = np.zeros((n, n, 4), np.float32)
    inside = d <= r
    mu = np.sqrt(np.clip(1 - (d / max(r, 1)) ** 2, 0, 1))
    g1, g2, big = _sun_tex(r, seed)
    sh = int(t * 2) % 3
    pad = R - r
    tex = np.zeros((n, n), np.float32)
    core = 0.6 * np.roll(g1, sh, 1) + 0.3 * g2 + 0.1 * big
    tex[pad:pad + 2 * r + 1, pad:pad + 2 * r + 1] = core
    lum = (1 - 0.62 * (1 - mu)) * (0.86 + grain * (tex - 0.5))          # limb darkening x granulation
    stops = [(0.0, rgb("rust")), (0.5, rgb("orange")), (0.74, rgb("gold")), (0.92, rgb("amber") * 0.3 + rgb("cream0") * 0.7),
             (1.05, rgb("cream1"))]
    col = np.zeros((n, n, 3), np.float32)
    lv = np.clip(lum, 0, 1.05)
    for (a, ca), (b, cb) in zip(stops[:-1], stops[1:]):
        m = (lv >= a) & (lv <= b)
        f = ((lv - a) / (b - a))[..., None]
        col = np.where(m[..., None], ca + (cb - ca) * f, col)
    out[..., :3] = col
    out[..., 3] = np.where(inside, 255, 0)
    # corona haze: soft falloff outside the limb, streamers by angle
    ang = np.arctan2(y, x)
    stream = 0.7 + 0.3 * np.cos(ang * 4 + 0.6) * np.cos(ang * 7 - 1.1)
    hz = np.clip(1 - (d - r) / (r * (corona - 1) + 1e-6), 0, 1) ** 2.2 * stream
    hz = np.where(inside, 0, hz)
    hcol = rgb("gold") * 0.6 + rgb("orange") * 0.4
    a_h = hz * 200
    out[..., :3] = np.where(inside[..., None], out[..., :3], hcol)
    out[..., 3] = np.where(inside, 255, a_h)
    # prominence arcs: thick loops rooted on the limb, wobbling slowly
    for k, (a0, hw, hh) in enumerate(prom):
        wob = 0.04 * math.sin(t * 0.9 + k * 2.1)
        for s in np.linspace(-1, 1, 160):
            th = a0 + s * hw
            rr = r * (1 + (hh + wob) * (1 - s * s) ** 0.8)
            px, py = R + rr * math.cos(th), R + rr * math.sin(th)
            wmax = max(2, int(r / 22))
            for w in range(-wmax, wmax + 1):
                ix, iy = int(px + w * math.cos(th) * 0.5), int(py + w * math.sin(th) * 0.5)
                if 0 <= ix < n and 0 <= iy < n:
                    c = rgb("red") if abs(w) == wmax else rgb("salmon") if abs(w) >= wmax - 1 else rgb("orange")
                    if d[iy, ix] > r - 1:
                        out[iy, ix, :3] = c
                        out[iy, ix, 3] = 255
    return out


# from films/sun-explosions/local_sb_art.py (sun_cutaway)
def sun_cutaway(r, seed=5):
    """RGBA array: the Sun cut open on its right half. Core, radiative zone, convective zone, photosphere."""
    base = sun_disc(r, seed, corona=1.25, prom=((2.5, 0.15, 0.18), (-2.5, 0.12, 0.14)), grain=0.0)
    n = base.shape[0]
    R = n // 2
    y, x = np.mgrid[-R:R + 1, -R:R + 1].astype(np.float32)
    d = np.sqrt(x * x + y * y)
    cut = (x > 0) & (d <= r)
    zones = [(0.25, "white"), (0.7, "gold"), (0.97, "orange"), (1.0, "rust")]
    col = np.zeros((n, n, 3), np.float32)
    prev = 0.0
    for lim, c in zones:
        m = cut & (d / r > prev) & (d / r <= lim)
        col[m] = rgb(c)
        prev = lim
    conv = cut & (d / r > 0.7) & (d / r <= 0.97)
    cell = (np.sin(np.arctan2(y, x) * 26) * np.sin((d / r) * 40)) > 0.35
    col[conv & cell] = rgb("salmon")
    rad = cut & (d / r > 0.25) & (d / r <= 0.7)
    ring = (np.abs(((d / r) * 30) % 2 - 1) < 0.18)
    col[rad & ring] = rgb("tan")
    edge = (np.abs(x) < 1.0) & (d <= r)
    col[edge] = rgb("cream1")
    base[..., :3] = np.where(cut[..., None], col, base[..., :3])
    return base


# from films/sun-explosions/local_sb_art.py (massif)
def massif(cv, x0, x1, base, peak_x, peak_h, seed=4, body="slate3", lit="grey2", snow="grey4", dark="slate1"):
    """A mountain massif with one named summit at (peak_x, base - peak_h): lit left slopes, shaded right, snow cap."""
    r = np.random.default_rng(seed)
    pts_l = [(x0, base)]
    n = 7
    for i in range(1, n):
        f = i / n
        xx = x0 + (peak_x - x0) * f
        pts_l.append((xx, base - peak_h * (f ** 1.4) * (0.85 + 0.15 * r.random())))
    pts_r = []
    for i in range(1, n):
        f = i / n
        xx = peak_x + (x1 - peak_x) * f
        pts_r.append((xx, base - peak_h * ((1 - f) ** 1.2) * (0.8 + 0.2 * r.random())))
    peak = (peak_x, base - peak_h)
    poly = pts_l + [peak] + pts_r + [(x1, base)]
    cv.poly(poly, body)
    cv.poly([peak] + pts_r + [(x1, base), (peak_x + 2, base)], dark)
    cv.poly([peak, pts_l[-1], (pts_l[-1][0] + 3, pts_l[-1][1] + 6), (peak_x, base - peak_h * 0.55)], lit)
    sl = base - peak_h * 0.72
    sn = [(xx, yy) for xx, yy in poly if yy <= sl]
    if len(sn) >= 2:
        cv.poly([peak] + [p for p in pts_r if p[1] <= sl] + [(peak_x + peak_h * 0.2, sl), (peak_x - peak_h * 0.25, sl)]
                + [p for p in pts_l[::-1] if p[1] <= sl], snow)


# from films/sun-explosions/local_sb_art.py (milky_band)
def milky_band(cv, seed, x0=-48, y0=150, x1=318, y1=470, width=70):
    """A diagonal Milky Way band of brighter star clouds (palette tones, no isolated pixels) for dark backdrops."""
    a = cv.get()
    H, W = a.shape[:2]
    n = value_noise(W, H, 4.0, seed, 3)
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    X, Y = xx - cv.ox, yy - cv.oy
    t = ((X - x0) * (x1 - x0) + (Y - y0) * (y1 - y0)) / ((x1 - x0) ** 2 + (y1 - y0) ** 2)
    px, py = x0 + t * (x1 - x0), y0 + t * (y1 - y0)
    d = np.sqrt((X - px) ** 2 + (Y - py) ** 2)
    w = np.clip(1 - d / width, 0, 1) * (Y > 112)
    v = n * w
    for th, c in ((0.18, "violet0"), (0.3, "violet1"), (0.42, "blue0"), (0.52, "grey2")):
        m = v > th
        a[m, :3] = rgb(c)
    cv.set(a)


# from films/sun-explosions/local_sb_art.py (earth_limb)
def earth_limb_day(cv, cx, cy, R, lit_dir=(0.8, -0.6), seed=11):
    """A large Earth disc edge seen from space: night side navy with cloud texture, a lit crescent toward lit_dir,
    a 3 px atmosphere rim. Drawn with numpy into the canvas."""
    x0, y0 = int(cx - R - 4), int(cy - R - 4)
    n = int(2 * R + 9)
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    dx, dy = xx - (cx - x0), yy - (cy - y0)
    d = np.sqrt(dx * dx + dy * dy)
    out = np.zeros((n, n, 4), np.float32)
    inside = d <= R
    lx, ly = lit_dir
    nz = np.sqrt(np.clip(R * R - d * d, 0, None)) / R
    lam = (dx / R * lx + dy / R * ly) * 0.9 + nz * 0.1
    tex = value_noise(n, n, max(4.0, R / 8), seed, 3)
    base = np.where((tex > 0.55)[..., None], rgb("green1"), rgb("teal"))
    cloud = (tex > 0.68)
    day = np.clip(lam * 1.6, 0, 1)[..., None]
    col = rgb("navy") * (1 - day) + base * day
    col = np.where((cloud & (lam > 0.05))[..., None], rgb("cream0") * 0.5 + col * 0.5, col)
    col = np.where((cloud & (lam <= 0.05))[..., None], rgb("indigo"), col)
    out[..., :3] = col
    out[..., 3] = np.where(inside, 255, 0)
    rim = (d > R) & (d <= R + 3.5)
    rimlam = np.clip((dx / np.maximum(d, 1) * lx + dy / np.maximum(d, 1) * ly) + 0.35, 0, 1)
    out[rim, :3] = (rgb("sky") * rimlam[rim][:, None] + rgb("indigo") * (1 - rimlam[rim][:, None]))
    out[rim, 3] = 255 * np.clip(1.2 - (d[rim] - R) / 3.5, 0, 1)
    blit_arr(cv, out, x0, y0)


# from films/acid-rain/local_ar_art.py (earth_limb)
def earth_limb_night(cv, cx, cy, R, t, flashes=1.0, seed=4, dawn=0.0, disc=True, persist=0.0):
    """Night Earth seen from orbit: disc far below the frame top, cloud blotches, atmosphere rim in three thin rings,
    lightning flashes that blink on at storm cells (count grows with `flashes`). dawn adds a warm terminator edge."""
    H, W = cv.h, cv.w
    if not disc:
        return _night_flashes(cv, cx, cy, R, t, flashes, seed, persist)
    a = cv.get()
    yy, xx = np.mgrid[0:H, 0:W]
    X, Y = xx - cv.ox, yy - cv.oy
    d = np.hypot(X - cx, Y - cy)
    inside = d <= R
    base_c = np.array(cv.pal.c("slate3")[:3], np.float32)
    deep_c = np.array(cv.pal.c("slate2")[:3], np.float32)
    k = np.clip((Y - (cy - R)) / (R * 0.5), 0, 1)[..., None]
    col = base_c * (1 - k) + deep_c * k
    a[inside, :3] = col[inside].astype(np.uint8)
    a[inside, 3] = 255
    n = value_noise(W, H, 26, seed, 3)
    cl = inside & (n > 0.58)
    a[cl, :3] = rgb("grey2")
    a[inside & (n > 0.76), :3] = rgb("grey3")
    n3 = value_noise(W, H, 15, seed + 5, 2)
    a[inside & (n3 > 0.7) & (n <= 0.66), :3] = rgb("slate3")
    city = inside & (value_noise(W, H, 4, seed + 3, 1) > 0.93) & (n < 0.55)
    a[city, :3] = rgb("gold")
    if dawn > 0:                                                        # sunlit side right of the terminator
        lit = inside & (X - cx > 10 - (Y - (cy - R)) * 0.6)
        a[lit, :3] = rgb("blue1")
        a[lit & (n > 0.62), :3] = rgb("grey4")
        a[lit & (n > 0.72), :3] = rgb("white")
        a[lit & (n3 > 0.7) & (n <= 0.62), :3] = rgb("sky")
        a[lit & (n3 < 0.25), :3] = rgb("blue0")
    for rr, c in ((0, "sky"), (1, "blue1"), (3, "violet1")):
        ring = (d > R + rr - 0.6) & (d <= R + rr + 0.9)
        a[ring, :3] = rgb(c)
        a[ring, 3] = 255
    if dawn > 0:
        rim = (d > R - 4) & (d <= R + 2) & (X > cx - 40)
        a[rim, :3] = rgb("amber")
        a[(d > R + 2) & (d <= R + 6) & (X > cx + 20), :3] = rgb("orange")
    cv.set(a)
    return None


# from films/acid-rain/local_ar_art.py (_flashes)
def _night_flashes(cv, cx, cy, R, t, flashes, seed, persist):
    """Lightning flashes at storm cells on the night disc; persist > 0 leaves a faint mark where a flash has been."""
    H = cv.h
    rng = np.random.default_rng(seed + 9)
    cells = [(rng.uniform(-0.9, 0.9), rng.uniform(0.04, 0.6), rng.random() * 7) for _ in range(60)]
    shown = int(len(cells) * max(0.0, min(1.0, flashes)))
    for i, (u, v, ph) in enumerate(cells[:shown]):
        ang = -math.pi / 2 + u * 0.75
        rr = R * (1 - v * 0.55)
        fx, fy = cx + math.cos(ang) * rr, cy + math.sin(ang) * rr
        if fy > H - cv.oy + 10 or fy < -cv.oy:
            continue
        on = ((t * 2.2 + ph) % 1.0) < 0.22
        if on:
            cv.ellipse(fx, fy, 7, 4, "blue1", alpha=110)
            cv.ellipse(fx, fy, 3, 2, "cream1")
            cv.px(fx, fy, "white")
        elif persist > 0:
            cv.ellipse(fx, fy, 2, 1.2, "violet1")
    return cells


# from films/airplane-windows/local_aw_art.py (rivet)
def rivet(cv, x, y, lit="grey4", body="grey1", shd="slate2"):
    cv.px(x, y, body)
    cv.px(x - 1, y - 1, lit)
    cv.px(x + 1, y + 1, shd)


# from films/airplane-windows/local_aw_art.py (skin)
def skin_panel(cv, box, seed=3, base="grey2", seams=True, rivet_dx=24):
    """Aluminium skin: base tone, blotchy grain, panel seams with rivet rows (vertical lines = frames)."""
    x0, y0, x1, y1 = box
    cv.rect(x0, y0, x1 - x0, y1 - y0, base)
    blotch(cv, box, (base, "grey3", "grey1"), seed, 6.0, (0.55, 0.7))
    if seams:
        for x in range(int(x0) + 6, int(x1), rivet_dx):
            cv.line([(x, y0), (x, y1)], "grey1")
            for y in range(int(y0) + 2, int(y1), 4):
                rivet(cv, x + 2, y)


# from films/airplane-windows/local_aw_art.py (comet)
def airliner(cv, x, y, L, facing=1, dark=False, t=0.0):
    """Generic 1950s jet airliner in side view: nose at x (facing +1 = nose right), fuselage centre line y, length L.
    Engines buried in the wing root (intakes only), swept fin, squarish windows. No livery, no letters."""
    f = facing
    hh = 0.05 * L
    top, mid, bot = ("grey4", "grey2", "slate2") if not dark else ("slate3", "slate2", "slate1")

    def P(u, v):                    # u along the body from the nose (0..1), v up in units of L
        return (x - f * u * L, y - v * L)
    # far wing (behind body)
    cv.poly([P(0.40, -0.01), P(0.52, -0.02), P(0.62, -0.075), P(0.57, -0.075)], bot)
    # body
    body = [P(0.0, 0.0)]
    for k in range(1, 9):
        a = k / 8 * math.pi / 2
        body.append(P(0.07 * (1 - math.cos(a)), hh / L * math.sin(a)))
    body += [P(0.80, hh / L), P(0.98, 0.025), P(1.0, 0.02), P(0.99, 0.008), P(0.80, -hh / L)]
    for k in range(8, 0, -1):
        a = k / 8 * math.pi / 2
        body.append(P(0.07 * (1 - math.cos(a)), -hh / L * math.sin(a)))
    cv.poly(body, mid)
    cv.poly([P(0.05, hh / L * 0.9), P(0.80, hh / L * 0.95), P(0.95, 0.024), P(0.80, hh / L * 0.55), P(0.06, hh / L * 0.45)], top)
    cv.poly([P(0.07, -hh / L * 0.6), P(0.80, -hh / L * 0.7), P(0.80, -hh / L), P(0.07, -hh / L * 0.95)], bot)
    # cockpit glazing
    cv.poly([P(0.035, 0.012), P(0.075, 0.022), P(0.08, 0.016), P(0.04, 0.008)], "slate1")
    # windows: squarish
    u = 0.14
    while u < 0.72:
        cx, cy_ = P(u, 0.012)
        s = max(1.0, 0.006 * L)
        cv.rect(cx - s / 2, cy_ - s / 2, s, s, "slate1" if not dark else "slate0")
        u += 0.04
    # fin and tailplane
    cv.poly([P(0.80, hh / L * 0.9), P(0.90, 0.13), P(0.96, 0.13), P(0.99, 0.02)], mid)
    cv.poly([P(0.82, hh / L * 0.9), P(0.905, 0.125), P(0.92, 0.125), P(0.86, hh / L)], top)
    cv.poly([P(0.90, 0.015), P(0.97, 0.03), P(1.0, 0.03), P(0.99, 0.012)], bot)
    # near wing, root intakes (engines buried in the root)
    cv.poly([P(0.36, -0.01), P(0.50, -0.02), P(0.66, -0.10), P(0.60, -0.10)], mid)
    cv.poly([P(0.36, -0.01), P(0.50, -0.02), P(0.52, -0.03), P(0.40, -0.022)], top)
    for d in (0.0, 0.012):
        cx, cy_ = P(0.355 + d * 0.5, -0.004 - d)
        cv.ellipse(cx, cy_, max(1, 0.008 * L), max(1, 0.006 * L), "ink")
    return (min(P(0, 0)[0], P(1, 0)[0]), y - 0.13 * L, max(P(0, 0)[0], P(1, 0)[0]), y + 0.10 * L)


# from films/acid-rain/local_ar_art.py (bolt_path)
def bolt_path(x0, y0, x1, y1, seed, rough=0.32, depth=6):
    """Midpoint-displacement lightning path from (x0, y0) to (x1, y1)."""
    rng = np.random.default_rng(seed)
    pts = [(x0, y0), (x1, y1)]
    disp = math.hypot(x1 - x0, y1 - y0) * rough
    for _ in range(depth):
        new = [pts[0]]
        for (ax, ay), (bx, by) in zip(pts, pts[1:]):
            mx, my = (ax + bx) / 2, (ay + by) / 2
            L = math.hypot(bx - ax, by - ay) or 1
            nx, ny = -(by - ay) / L, (bx - ax) / L
            o = rng.uniform(-1, 1) * disp
            new += [(mx + nx * o, my + ny * o), (bx, by)]
        pts = new
        disp *= 0.5
    return pts


# from films/acid-rain/local_ar_art.py (bolt)
def bolt(cv, x0, y0, x1, y1, seed=1, glow=1.0, width=2, branches=4, reach=1.0):
    """Branching bolt with a two-step glow. reach 0..1 grows the leader downward. Returns the drawn main path."""
    rng = np.random.default_rng(seed + 100)
    main = bolt_path(x0, y0, x1, y1, seed)
    n = max(2, int(len(main) * max(0.0, min(1.0, reach))))
    segs = [(main[:n], width)]
    for b in range(branches):
        i = int(rng.uniform(0.12, 0.65) * len(main))
        if i >= n - 1:
            continue
        bx, by = main[i]
        ang = rng.uniform(0.35, 0.95) * (1 if b % 2 else -1)
        L = rng.uniform(0.14, 0.3) * abs(y1 - y0)
        bp = bolt_path(bx, by, bx + math.sin(ang) * L, by + math.cos(ang) * L * 0.8, seed + b + 7, rough=0.4, depth=4)
        segs.append((bp, max(1, width - 1)))
    if glow > 0:
        for p, w in segs:
            cv.line(p, "violet1", w + 8, alpha=int(60 * glow))
        for p, w in segs:
            cv.line(p, "blue1", w + 4, alpha=int(120 * glow))
    for p, w in segs:
        cv.line(p, "cream1", w + 1)
    for p, w in segs:
        cv.line(p, "white", max(1, w - 1))
    return main[:n]


# from films/acid-rain/local_ar_art.py (shock_ring)
def shock_ring(cv, cx, gy, r, squash=0.22, color="cream1", fade=1.0):
    """Expanding ring on the ground plane (a flat ellipse), two pixels thick, with a fainter echo inside."""
    if r < 2:
        return
    a = int(255 * max(0.0, min(1.0, fade)))
    for k, (rr, c, aa) in enumerate(((r, color, a), (r - 1, color, a), (r * 0.8, "blue1", a // 2))):
        cv.ellipse(cx, gy, rr, rr * squash, outline=c, alpha=aa)


# from films/acid-rain/local_ar_art.py (rain)
def rain(cv, box, n, length, color, t, speed=300.0, slant=0.16, seed=0, width=1, alpha=255, skip=None):
    """Falling streaks inside box, all with one slant (wind from the right, R7). skip(x, y) -> True hides a streak
    (sheltered under an umbrella or behind a solid object)."""
    rng = np.random.default_rng(seed)
    x0, y0, x1, y1 = box
    H = y1 - y0
    xs = rng.uniform(x0 - slant * H, x1, n)
    ph = rng.uniform(0, H, n)
    sp = speed * rng.uniform(0.85, 1.15, n)
    for x, p, s in zip(xs, ph, sp):
        y = y0 + (p + s * t) % H
        xx = x + slant * (y - y0)
        if skip is not None and skip(xx, y):
            continue
        cv.line([(xx, y), (xx - slant * length, y - length)], color, width, alpha=alpha)


# from films/acid-rain/local_ar_art.py (splashes)
def splashes(cv, xs, ys, t, color="sky", seed=0, rate=3.0):
    """Tiny crown splashes on a wet surface, each on its own clock."""
    rng = np.random.default_rng(seed)
    for x, y in zip(xs, ys):
        ph = (t * rate + rng.random()) % 1.0
        if ph < 0.35:
            s = 1 + ph * 6
            cv.px(x - s, y - 1, color)
            cv.px(x + s, y - 1, color)
            cv.px(x, y - 1 - s * 0.6, color)


# from films/acid-rain/local_ar_art.py (beaker)
def beaker(cv, cx, base, w, h, fill=0.62, liquid=("blue1", "sky"), ripple=0.0):
    """Lab beaker: back glass, liquid with a meniscus line, lit left wall, dark right wall, rim lip and spout,
    graduations, specular streak and a contact shadow (R15)."""
    x0 = cx - w / 2
    cv.ellipse(cx + 4, base + 1, w * 0.66, 3, "slate1", alpha=210)
    cv.rect(x0, base - h, w, h, "slate3", alpha=70)
    lh = h * fill
    ly = base - lh + math.sin(ripple) * 0.8
    cv.rect(x0 + 2, ly, w - 4, base - ly - 2, liquid[0])
    cv.rect(x0 + w * 0.55, ly + 2, w * 0.45 - 2, base - ly - 4, "blue0", alpha=150)   # shaded half of the liquid
    cv.rect(x0 + 2, ly, w - 4, 2, liquid[1])                                           # meniscus
    cv.rect(x0 + 4, ly + 4, 2, base - ly - 8, "sky", alpha=170)
    cv.rect(x0, base - h, 2, h, "grey4")
    cv.rect(x0 + w - 2, base - h, 2, h, "slate2")
    cv.rect(x0, base - 3, w, 3, "grey3")
    cv.rect(x0 - 2, base - h, w + 4, 2, "white")
    cv.rect(x0 - 2, base - h + 2, w + 4, 1, "grey3")
    cv.poly([(x0 - 2, base - h), (x0 - 7, base - h - 3), (x0 - 1, base - h + 3)], "grey4")
    cv.rect(x0 + 6, base - h + 7, 2, h * 0.55, "white", alpha=190)
    for k in range(1, 6):
        yy = base - h * k / 6.5
        cv.rect(x0 + w - 12, yy, 7 if k % 2 else 4, 1, "grey4")
    return (x0 - 7, base - h - 3, x0 + w + 2, base + 2)


# from films/acid-rain/local_ar_art.py (building)
def building(cv, x, base, w, h, wall=("tan", "taupe", "brown"), roof=("slate2", "slate1"), side=10, win_rows=2,
             door=True, seed=0):
    """Box building (R3): lit front wall, darker side wall receding up-right, roof slab with 3 px overhang and a
    top face, framed windows with sills (flat glass), door with a step, dark base line."""
    lit, mid, shd = wall
    cv.poly([(x + w, base), (x + w + side, base - side * 0.6), (x + w + side, base - h - side * 0.6), (x + w, base - h)], shd)
    cv.rect(x, base - h, w, h, mid)
    cv.rect(x, base - h, 3, h, lit)
    # roof: overhang 3 px past both walls, top face and a dark fascia
    cv.poly([(x - 3, base - h - 3), (x + w + 3, base - h - 3), (x + w + side + 3, base - h - side * 0.6 - 3),
             (x + side - 3, base - h - side * 0.6 - 3)], roof[0])
    cv.rect(x - 3, base - h - 3, w + 6, 3, roof[1])
    # windows: two patterns, 2 px frame, 1 px sill
    rng = np.random.default_rng(seed)
    ww, wh = 7, 9
    cols = max(1, int((w - 8) // 13))
    for r in range(win_rows):
        wy = base - h + 8 + r * 17
        if wy + wh > base - 16:
            break
        for c in range(cols):
            wx = x + 6 + c * 13
            if door and r == win_rows - 1 and abs(wx + ww / 2 - (x + w / 2)) < 9:
                continue
            cv.rect(wx - 2, wy - 2, ww + 4, wh + 4, "grey3")
            cv.rect(wx, wy, ww, wh, "blue0" if rng.random() < 0.7 else "gold")
            cv.rect(wx + ww // 2, wy, 1, wh, "grey3")
            cv.rect(wx - 3, wy + wh + 2, ww + 6, 1, "grey4")
    if door:
        dx = x + w / 2 - 5
        cv.rect(dx - 2, base - 17, 14, 17, "grey3")
        cv.rect(dx, base - 15, 10, 15, "umber")
        cv.rect(dx + 7, base - 8, 1, 1, "gold")
        cv.rect(dx - 4, base - 2, 18, 2, "grey4")
    cv.rect(x, base - 2, w, 2, "slate1")
    return (x - 3, base - h - side * 0.6 - 3, x + w + side + 3, base)


# from films/acid-rain/local_ar_art.py (cooling_tower)
def cooling_tower(cv, cx, base, h, w):
    """Hyperboloid tower, three tones by facing (lit left, mid, shaded right), dark rim inside the top, vertical
    rib texture, base legs."""
    y0 = base - h
    for yy in range(int(y0), int(base)):
        u = (yy - (y0 + h * 0.62)) / (h * 0.62)
        half = w / 2 * (0.6 + 0.4 * u * u) if yy < y0 + h * 0.62 else w / 2 * (0.6 + 0.55 * u * u)
        cv.rect(cx - half, yy, half * 2, 1, "grey3")
        cv.rect(cx - half, yy, half * 0.55, 1, "grey4")
        cv.rect(cx + half * 0.45, yy, half * 0.55, 1, "grey2")
        cv.rect(cx + half * 0.8, yy, half * 0.2, 1, "slate3")
    top_half = w / 2
    cv.ellipse(cx, y0, top_half, 3, "slate2")
    cv.ellipse(cx, y0 + 1, top_half - 2, 2, "slate1")
    for k in range(-3, 4):
        cv.line([(cx + k * w * 0.11, y0 + 4), (cx + k * w * 0.1, base - 6)], "grey2", 1, alpha=90)
    for k in range(-4, 5):
        cv.rect(cx + k * w * 0.11 - 1, base - 6, 2, 6, "slate2")


# from films/acid-rain/local_ar_art.py (stack)
def stack(cv, cx, base, h, w):
    """Tapered chimney, lit left half, two dark bands near the top, cap."""
    for yy in range(int(base - h), int(base)):
        f = (yy - (base - h)) / h
        half = w / 2 * (0.7 + 0.3 * f)
        cv.rect(cx - half, yy, half * 2, 1, "grey2")
        cv.rect(cx - half, yy, half * 0.8, 1, "grey3")
        cv.rect(cx + half * 0.6, yy, half * 0.4, 1, "slate2")
    for b in (6, 12):
        cv.rect(cx - w * 0.38, base - h + b, w * 0.76, 3, "rust")
    cv.rect(cx - w * 0.4, base - h - 2, w * 0.8, 3, "slate1")


# from films/acid-rain/local_ar_art.py (plume)
def plume(cv, x, y, t, length=200, rise=-0.3, n=16, seed=3, tones=("cream1", "grey4", "grey3", "grey2"), grow=1.0):
    """Layered smoke volumes drifting downwind (to the right): puffs grow with distance, each puff drawn as shadow,
    mid and lit lobes (light from the upper left), oldest first so younger puffs overlap them."""
    rng = np.random.default_rng(seed)
    ph = rng.uniform(0, 1, n)
    puffs = []
    for i in range(n):
        f = ((i / n) + t * 0.08) % 1.0
        if f > grow:
            continue
        px = x + f * length + math.sin(f * 7 + i) * 4
        py = y + f * length * rise - f * f * 18 + math.sin(t * 0.7 + i) * 2
        r = 5 + f * 26 + ph[i] * 4
        puffs.append((f, px, py, r))
    for f, px, py, r in sorted(puffs, key=lambda p: -p[0]):
        cv.ellipse(px + r * 0.15, py + r * 0.18, r, r * 0.7, tones[3])
        cv.ellipse(px, py, r * 0.92, r * 0.62, tones[2])
        cv.ellipse(px - r * 0.2, py - r * 0.2, r * 0.6, r * 0.4, tones[1])
        cv.ellipse(px - r * 0.35, py - r * 0.3, r * 0.28, r * 0.18, tones[0])


# from films/acid-rain/local_ar_art.py (pine)
def pine(cv, x, base, h, tones=("green1", "green0", "deep")):
    """Three-tier pine, lit left side."""
    cv.rect(x - 1, base - h * 0.2, 2, h * 0.2, "umber")
    for k in range(3):
        top = base - h + k * h * 0.22
        bw = h * (0.18 + k * 0.08)
        bot = top + h * 0.42
        cv.poly([(x, top), (x - bw, bot), (x + bw, bot)], tones[1])
        cv.poly([(x, top), (x - bw, bot), (x - bw * 0.2, bot)], tones[0])
        cv.poly([(x + bw * 0.55, bot - 2), (x + bw, bot), (x + bw * 0.2, bot)], tones[2])


# from films/acid-rain/local_ar_art.py (root)
def root(cv, x, top, h, seed=1, tones=("cream0", "tan", "ochre")):
    """Taproot with side roots, lit left edge."""
    rng = np.random.default_rng(seed)
    pts = [(x, top)]
    for k in range(1, 12):
        pts.append((x + math.sin(k * 0.9) * 4, top + h * k / 11))
    for w, c in ((12, tones[2]), (9, tones[1])):
        cv.line(pts, c, w)
    cv.line([(p[0] - 2, p[1]) for p in pts], tones[0], 1)
    tips = []
    for k in range(2, 10, 2):
        sx, sy = pts[k]
        dirn = 1 if k % 4 else -1
        L = rng.uniform(26, 44)
        br = [(sx, sy), (sx + dirn * L * 0.5, sy + L * 0.25), (sx + dirn * L, sy + L * 0.55)]
        cv.line(br, tones[2], 3)
        cv.line(br, tones[1], 2)
        tips.append(br[-1])
    return pts, tips


# from films/acid-rain/local_ar_art.py (fish)
def fish(cv, x, y, s=1.0, facing=1, tones=("grey4", "grey3", "slate2")):
    """Small trout-like fish, lit back, darker belly line, tail fin."""
    L = 16 * s
    cv.ellipse(x, y, L * 0.5, L * 0.2, tones[1])
    cv.ellipse(x - facing * 1, y - L * 0.06, L * 0.42, L * 0.1, tones[0])
    cv.rect(x - L * 0.4, y + L * 0.12, L * 0.8, 1, tones[2])
    tx = x - facing * L * 0.5
    cv.poly([(tx, y), (tx - facing * L * 0.28, y - L * 0.2), (tx - facing * L * 0.28, y + L * 0.2)], tones[2])
    cv.px(x + facing * L * 0.33, y - 1, "ink")


# from archetypes/bk_water_art.py (rgb)
def _rgbp(pal, name):
    return np.array(pal.c(name)[:3], np.float32)


# from archetypes/bk_water_art.py (sky)
def sky_bands(cv, pal, hy, bands=("grey4", "grey4", "grey4", "cream1"), sun=(200, 150), top=-48):
    """4 dithered bands from the top to the horizon, plus a sun disc and glow."""
    H = hy - top
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    rows = np.arange(top, hy + 4)
    u = (rows - top) / H
    cols = np.stack([_rgbp(pal, b) for b in bands])
    pos = np.clip(u, 0, 0.999) ** 2.2 * (len(bands) - 1)
    th = bayer(len(rows), a.shape[1], top + oy, 0)
    lev = np.clip(np.floor(pos[:, None] + (th - 0.5) * 0.2), 0, len(bands) - 1).astype(int)
    blk = cols[lev]
    y0 = top + oy
    a[y0:y0 + len(rows), :, :3] = blk.astype(np.uint8)
    a[y0:y0 + len(rows), :, 3] = 255
    cv.set(a)
    if sun is None:                                   # library v1: a dithered gradient without a sun disc
        return
    sx, sy = sun
    cv.ellipse(sx, sy, 16, 16, "cream1")
    cv.ellipse(sx, sy, 10, 10, "white")


# from archetypes/bk_water_art.py (cloud)
def cloud(cv, x, y, w, h, rng, tones=("white", "grey4", "blue1")):
    """Flat-bottomed puff cloud in 3 tones: lit top, body, shaded underside."""
    n = max(3, int(w / (h * 0.8)))
    puffs = []
    for i in range(n):
        px = x + (i + 0.5) * w / n + rng.uniform(-3, 3)
        r = h * (0.55 + 0.45 * math.sin(math.pi * (i + 0.5) / n)) * rng.uniform(0.8, 1.05)
        puffs.append((px, y + h - r, r))
    for px, py, r in puffs:
        cv.ellipse(px, py + 2, r, r * 0.8, tones[2])
    for px, py, r in puffs:
        cv.ellipse(px - 1, py, r * 0.92, r * 0.72, tones[1])
    for px, py, r in puffs:
        cv.ellipse(px - r * 0.25, py - r * 0.2, r * 0.55, r * 0.42, tones[0])


# from archetypes/bk_water_art.py (cloud_layer)
def cloud_layer(cv, pal, rng, n, y0, y1, wmin, wmax, hy):
    out = []
    for i in range(n):
        w = rng.uniform(wmin, wmax)
        x = -40 + (i + rng.uniform(0, 0.6)) * (350 / n)
        y = rng.uniform(y0, y1)
        cloud(cv, x, y, w, w * 0.32, rng)
        out.append((x, y, w))
    # cut flat bottoms
    a = cv.get()
    return out


# from archetypes/bk_water_art.py (island)
def island(cv, base_y, x0, x1, peak, rng, body="slate1", rim="tan", shade="slate0", seed_shift=0):
    """Hill silhouette sitting on the horizon with a sunlit rim on its left-facing slopes."""
    n = 24
    xs = np.linspace(x0, x1, n)
    u = np.linspace(0, 1, n)
    prof = np.sin(np.pi * u) ** 0.8
    noise = np.cumsum(rng.normal(0, 0.12, n))
    noise -= np.linspace(noise[0], noise[-1], n)
    ys = base_y - peak * np.clip(prof + 0.25 * noise * prof, 0, None)
    pts = [(x0, base_y + 6)] + list(zip(xs, ys)) + [(x1, base_y + 6)]
    cv.poly(pts, body)
    ip = int(np.argmin(ys))          # shade the slopes right of the summit (away from an upper-left sun)
    cv.poly([(xs[ip], ys[ip])] + list(zip(xs[ip + 1:], ys[ip + 1:])) + [(x1, base_y + 6), (xs[ip] + 6, base_y + 6)], shade)
    for i in range(n - 1):
        if ys[i + 1] < ys[i] - 0.3:
            cv.line([(xs[i], ys[i]), (xs[i + 1], ys[i + 1])], rim)
    return list(zip(xs, ys))


# from archetypes/bk_water_art.py (rock_spray)
def rock(cv, t, corner="left", w=104, h=150, base=528, rng_seed=7, body="slate0", lit="slate2",
               edge="ink", spray=True):
    """Dark foreground rock with a lit upper-left edge, a coarse dither fade at its top, and spray drops."""
    r = np.random.default_rng(rng_seed)
    sgn = 1 if corner == "left" else -1
    xb = -48 if corner == "left" else 318
    pts = [(xb, base)]
    n = 9
    for i in range(n + 1):
        u = i / n
        x = xb + sgn * (w + 48) * (0.15 + 0.85 * math.sin(u * math.pi / 2))
        y = base - h * (1 - u) ** 0.7 * (0.85 + 0.15 * r.uniform())
        pts.append((x, y))
    pts.append((xb + sgn * (w + 48), base))
    cv.poly(pts, body)
    # lit facets on the upper-left
    for i in range(1, n - 3, 2):
        p0, p1 = pts[i], pts[i + 1]
        cv.poly([p0, p1, (p1[0] - sgn * 6, p1[1] + 10), (p0[0] - sgn * 4, p0[1] + 12)], lit)
    cv.line(pts[1:-1], edge)
    # coarse dither fade along the top edge (softness, R13)
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    for (x, y) in pts[1:-1]:
        for k in range(10):
            px = int(x + ox + r.integers(-5, 6))
            py = int(y + oy + r.integers(-3, 4))
            if 0 <= py < a.shape[0] - 1 and 0 <= px < a.shape[1] - 1 and (px + py) % 2 == 0:
                a[py, px, 3] = 0
    cv.set(a)
    if spray:
        top = min(p[1] for p in pts)
        tx = [p for p in pts if p[1] == top][0][0]
        for i in range(26):
            ph = (t * 0.9 + i / 26.0) % 1.0
            sx = tx + sgn * (8 + 34 * ph) * math.cos(i * 1.7) + 10 * sgn
            sy = top - 46 * ph + 40 * ph * ph - 6
            if ph < 0.85:
                cv.rect(sx, sy, 2 if i % 3 else 1, 2 if i % 3 else 1, "white" if i % 2 else "cream1")
    return pts


# from archetypes/bk_water_art.py (sphere)
def sphere(cv, pal, cx, cy, r, mode="mirror", t=0.0):
    """3-tone pixel sphere. mode mirror: upper half sky, lower half sea, a horizon band and a highlight."""
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    yy, xx = np.mgrid[-r:r + 1, -r:r + 1].astype(np.float32)
    m = xx ** 2 + yy ** 2 <= r * r
    nz = np.sqrt(np.clip(1 - (xx ** 2 + yy ** 2) / (r * r), 0, 1))
    lam = (-0.5 * xx / r - 0.55 * yy / r + 0.67 * nz)
    th = bayer(2 * r + 1, 2 * r + 1)
    if mode == "mirror":
        refl_up = (yy / r) < 0.08 + 0.1 * xx / r * 0.2
        up = np.stack([_rgbp(pal, c) for c in ("blue0", "sky", "blue1")])
        dn = np.stack([_rgbp(pal, c) for c in ("navy", "deep", "teal")])
        lev = np.clip(np.floor((lam * 0.5 + 0.5) * 3 + (th - 0.5) * 0.7), 0, 2).astype(int)
        col = np.where(refl_up[..., None], up[lev], dn[lev])
        band = np.abs(yy / r - 0.08) < 0.06
        col[band] = _rgbp(pal, "cream0")
    else:
        tones = np.stack([_rgbp(pal, c) for c in ("slate1", "grey1", "grey4")])
        lev = np.clip(np.floor((lam * 0.5 + 0.5) * 3 + (th - 0.5) * 0.7), 0, 2).astype(int)
        col = tones[lev]
    hl = (xx + r * 0.38) ** 2 + (yy + r * 0.42) ** 2 < (r * 0.16) ** 2
    col[hl] = _rgbp(pal, "white")
    y0, x0 = int(cy - r) + oy, int(cx - r) + ox
    sub = a[y0:y0 + 2 * r + 1, x0:x0 + 2 * r + 1]
    sub[m, :3] = col[m].astype(np.uint8)
    sub[m, 3] = 255
    # ink outline
    ring = m & ~((xx ** 2 + yy ** 2) <= (r - 1) ** 2)
    sub[ring, :3] = np.array(pal.c("ink")[:3], np.uint8)
    cv.set(a)


# from sun-explosions/local_archetypes/bk_sb_space.py (_stars)
def stars(cv, rng, n, box, calm_top=100):
    x0, y0, x1, y1 = box
    for _ in range(n):
        x, y = rng.uniform(x0, x1), rng.uniform(y0, y1)
        if y < calm_top and rng.random() < 0.7:
            continue
        c = ("cream1", "blue1", "grey3", "gold")[int(rng.integers(0, 4))]
        cv.px(x, y, c)
        if rng.random() < 0.08:
            cv.px(x + 1, y, "grey1")
            cv.px(x - 1, y, "grey1")


# from sun-explosions/local_archetypes/bk_sb_space.py (_nebula)
def nebula(cv, seed, box=(-48, 112, 318, 528), cols=("navy", "indigo", "violet0")):
    blotch(cv, box, ("navy", "violet0", "violet1") if cols[0] == "navy" else cols, seed, 5.0, (0.5, 0.68))


# from sun-explosions/local_archetypes/bk_sb_meter.py (_stars)
def star_backdrop(cv, seed, n=180):
    r = np.random.default_rng(seed)
    cv.rect(-48, -48, 366, 576, "navy")
    blotch(cv, (-48, 112, 318, 528), ("navy", "violet0", "violet1"), seed + 70, 5.0, (0.5, 0.68))
    milky_band(cv, seed + 90, -48, 120, 318, 500)
    for _ in range(n):
        x, y = r.uniform(-48, 318), r.uniform(-48, 528)
        if y < 100 and r.random() < 0.75:
            continue
        cv.px(x, y, ("cream1", "blue1", "grey2")[int(r.integers(0, 3))])


# from sun-explosions/local_archetypes/bk_sb_hangar.py (_forklift)
def forklift(cv, t, sc):
    """A forklift crossing behind the cradle with a crate (coherent motion in the back of the shot)."""
    x = -70 + 42 * (t + float(sc.P("fork_t0")))
    x = (x + 70) % 420 - 70
    g = 250
    cv.ellipse(x + 10, g + 1, 22, 3, "slate0")
    cv.rect(x - 6, g - 18, 26, 12, "gold")
    cv.rect(x - 6, g - 18, 26, 2, "amber")
    cv.rect(x + 14, g - 18, 6, 12, "ochre")
    cv.rect(x - 2, g - 30, 2, 12, "slate0")
    cv.rect(x + 12, g - 30, 2, 12, "slate0")
    cv.rect(x - 2, g - 31, 16, 2, "slate0")
    cv.rect(x + 22, g - 34, 3, 28, "slate0")
    cv.rect(x + 25, g - 10, 14, 2, "grey1")
    cv.rect(x + 25, g - 24, 14, 14, "brown")
    cv.rect(x + 25, g - 24, 14, 2, "ochre")
    for wx in (x - 1, x + 15):
        cv.ellipse(wx, g - 4, 4, 4, "ink")
        cv.px(wx, g - 4, "grey2")


# from acid-rain/local_archetypes/bk_ar_storm.py (_storm_cloud)
def storm_cloud(cv, y, seed, scale=1.0, tones=("grey3", "grey2", "slate3", "slate2", "slate1")):
    """Cumulonimbus base: two rows of lobes of mixed size, lit from the upper left, a dark flat underside with a
    ragged edge. Back row first so the front row overlaps it (R16)."""
    r = np.random.default_rng(seed)
    for row, (dy, k, c0) in enumerate(((-30, 1.3, 3), (0, 1.0, 3))):
        x = -90 + r.uniform(0, 30)
        while x < 390:
            w = 40 * scale * k * r.uniform(0.6, 1.5)
            yy = y + dy + r.uniform(-8, 8)
            cv.ellipse(x, yy, w, w * 0.5, tones[c0 + (row == 0)])
            cv.ellipse(x - w * 0.18, yy - w * 0.16, w * 0.7, w * 0.36, tones[2])
            if r.random() < 0.6:
                cv.ellipse(x - w * 0.32, yy - w * 0.26, w * 0.34, w * 0.16, tones[1])
            x += w * r.uniform(0.7, 1.2)
    cv.rect(-90, y + 10, 480, 18, tones[4])
    for k in range(-90, 390, 7):
        cv.rect(k, y + 26, 4, 2 + (k * 13) % 7, tones[4])


# from acid-rain/local_archetypes/bk_ar_storm.py (_branch)
def branch(cv, t, side="right"):
    """Foreground branch with leaves entering from the top-right corner: dark, dither-softened (R13)."""
    c2 = Canvas(cv.w, cv.h, cv.pal, ox=cv.ox, oy=cv.oy)
    sway = math.sin(t * 4.0) * 7
    pts = [(330, 150), (290, 170 + sway), (250, 186 + sway), (222, 204 + sway * 1.3)]
    c2.line(pts, "umber", 7)
    c2.line(pts, "soot", 4)
    c2.line([(272, 178 + sway), (244, 160 + sway)], "soot", 3)
    rng = np.random.default_rng(3)
    for k in range(80):
        u = rng.uniform(0, 1)
        bx = 340 - u * 130
        by = 150 + u * 56 + sway * u + rng.uniform(-30, 34)
        c2.ellipse(bx, by, 9, 4.5, "deep" if k % 3 else "green0")
        c2.px(bx - 3, by - 1, "green1")
    if side == "left":
        a = np.array(c2.im)[:, ::-1].copy()
    else:
        a = np.array(c2.im).astype(np.float32)
    blit_arr(cv, soft_dither_fade(np.asarray(a, np.float32), "left", 26), -cv.ox, -cv.oy)


# from acid-rain/local_archetypes/bk_ar_plant.py (_car)
def car(cv, x, y, body="teal", t=0.0):
    """Small hatchback, side view: lit roof line, framed windows, wheels with hubs, contact shadow."""
    cv.ellipse(x + 14, y + 1, 18, 2.5, "ink", alpha=200)
    cv.rect(x, y - 9, 30, 7, body)
    cv.poly([(x + 5, y - 9), (x + 9, y - 16), (x + 22, y - 16), (x + 27, y - 9)], body)
    cv.rect(x + 9, y - 15, 6, 5, "sky")
    cv.rect(x + 16, y - 15, 6, 5, "sky")
    cv.rect(x + 1, y - 9, 28, 1, "cream1")
    cv.rect(x, y - 4, 30, 2, "slate2")
    for wx in (x + 7, x + 23):
        cv.ellipse(wx, y - 1, 3.5, 3.5, "ink")
        cv.px(wx, y - 1, "grey3")


# from acid-rain/local_archetypes/bk_ar_rain.py (_facades)
def facade_row(cv, t, base, scale=1.0, seed=2, lit=0.35):
    """A row of building fronts (R3): side walls, roof overhangs, framed windows with sills, doors with steps.
    Three window patterns at most, heights and roofs varied."""
    rng = np.random.default_rng(seed)
    x = -70
    walls = (("tan", "taupe", "brown"), ("cream0", "grey3", "grey2"), ("salmon", "rose", "maroon"))
    k = 0
    while x < 350:
        w = int(rng.integers(52, 78) * scale)
        h = int(rng.integers(90, 150) * scale)
        building(cv, x, base, w, h, wall=walls[k % 3], side=int(8 * scale), win_rows=6, seed=seed + k)
        x += w + int(14 * scale)
        k += 1


# from airplane-windows/local_archetypes/bk_aw_sky.py (_cloud_row)
def cloud_bank(cv, y, colors, seed, size, base=True, gap=1.1):
    """A cumulus bank: overlapping puffs on a flat base, lit tops (light from the upper left), shaded undersides."""
    r = np.random.default_rng(seed)
    x = -70
    while x < 360:
        w = size * r.uniform(0.9, 1.5)
        cv.ellipse(x, y, w, w * 0.5, colors[0])
        cv.ellipse(x - w * 0.25, y - w * 0.22, w * 0.62, w * 0.42, colors[1])
        cv.ellipse(x - w * 0.4, y - w * 0.32, w * 0.3, w * 0.2, colors[2])
        x += w * gap
    if base:
        cv.rect(-60, y, 400, 200, colors[0])
