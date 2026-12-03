"""Sprite helpers that keep figures, depth order and knots honest (GRAPHICS_QA_RULES R1, R2, R4).

draw_by_ground  compose objects back to front by the screen y of their base (R1)
grid_sprite     paint a hand-authored character grid with a colour map (R2, R9)
astronaut       a suited figure built from hand-authored joint tables per pose, limbs with volume (R2)
cast_shadow     a true silhouette shadow of any sprite on a ground line, from one light direction (R7)
knot_segments   a trefoil or figure-eight knot from its 3D curve, segments sorted by depth (R4)"""
import math

import numpy as np
from PIL import Image, ImageDraw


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
