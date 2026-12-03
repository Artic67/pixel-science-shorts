"""Drawing helpers for bk_water (game-water film). All pure functions of their arguments.

Assets (R9 specs live in films/game-water/assets_spec.md):
  ocean_rgba   true perspective heightfield: each screen column marches depth slices near to far (voxel-space
               fill), heights from the four-sine set, shaded by slope toward the sun in 4 dithered tones, crest
               foam, sun glitter, per-pixel haze toward the horizon
  wire_rgba    the same projection as 1 px grid lines that fade with depth, vertex dots at crossings
  skiff        a small sailboat built as a 3D hull, rasterized per (pitch, roll) frame, 3 tones + highlight,
               clipped at the waterline
  sky, clouds, island, rock_spray, box3, swirl_tile, ribbon, cube_net, sphere"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from psl.fields import G, WAVES, WT, height, height_cam, ocean_rgba, project_pt, wave_table, wire_rgba  # noqa: F401,E402
from psl.sprites import cloud, cloud_layer, island, sphere  # noqa: F401,E402
from psl.sprites import rock as rock_spray, sky_bands as sky  # noqa: F401,E402
from psl.style import B4, bayer  # noqa: F401,E402
from psl.dataviz import box3  # noqa: F401,E402


def rgb(pal, name):
    return np.array(pal.c(name)[:3], np.float32)


# ---------------------------------------------------------------- skiff (3D hull rasterized per pose)
PITCH = np.radians(np.linspace(-8, 8, 7))
ROLL = np.radians(np.linspace(-11, 11, 7))
PX_PER_M = 27.0


def _hull_faces():
    """Faces in boat coords (x fwd, y left, z up), material name per face."""
    st = np.linspace(-2.1, 2.5, 9)
    def beam(x):
        u = (x + 2.1) / 4.6
        return 0.86 * (1 - np.clip((u - 0.62) / 0.38, 0, 1) ** 1.6) * (0.78 + 0.22 * np.sin(np.pi * min(u, 0.62) / 1.24 + 0.4))
    def gun(x):
        return 0.55 + 0.14 * ((x - 0.1) / 2.4) ** 2
    F = []
    for i in range(len(st) - 1):
        xa, xb = st[i], st[i + 1]
        ba, bb = beam(xa), beam(xb)
        ga, gb = gun(xa), gun(xb)
        for s in (1, -1):
            # topside (gunwale to chine) and bottom (chine to keel)
            F.append(([(xa, s * ba, ga), (xb, s * bb, gb), (xb, s * bb * 0.9, 0.08), (xa, s * ba * 0.9, 0.08)], "hull"))
            F.append(([(xa, s * ba * 0.9, 0.08), (xb, s * bb * 0.9, 0.08), (xb, 0, -0.28), (xa, 0, -0.28)], "bottom"))
            # inner side (seen over the far gunwale)
            F.append(([(xa, s * ba * 0.93, ga - 0.02), (xb, s * bb * 0.93, gb - 0.02), (xb, s * bb * 0.75, 0.12), (xa, s * ba * 0.75, 0.12)], "inner"))
        F.append(([(xa, ba * 0.75, 0.12), (xb, bb * 0.75, 0.12), (xb, -bb * 0.75, 0.12), (xa, -ba * 0.75, 0.12)], "floor"))
    b0, g0 = beam(st[0]), gun(st[0])
    F.append(([(st[0], b0, g0), (st[0], -b0, g0), (st[0], -b0 * 0.9, 0.08), (st[0], 0, -0.28), (st[0], b0 * 0.9, 0.08)], "transom"))
    # bench and gunwale rails (thin quads)
    for xb_ in (-0.9, 0.6):
        bw = beam(xb_) * 0.92
        F.append(([(xb_ - 0.18, bw, 0.42), (xb_ + 0.18, bw, 0.42), (xb_ + 0.18, -bw, 0.42), (xb_ - 0.18, -bw, 0.42)], "bench"))
    for i in range(len(st) - 1):
        xa, xb = st[i], st[i + 1]
        for s in (1, -1):
            F.append(([(xa, s * beam(xa) * 1.02, gun(xa) + 0.05), (xb, s * beam(xb) * 1.02, gun(xb) + 0.05),
                       (xb, s * beam(xb) * 0.9, gun(xb) + 0.03), (xa, s * beam(xa) * 0.9, gun(xa) + 0.03)], "rail"))
    # mast, boom and sail
    mx = 0.95
    F.append(([(mx - 0.05, 0.05, 0.4), (mx + 0.05, 0.05, 0.4), (mx + 0.05, 0.05, 4.3), (mx - 0.05, 0.05, 4.3)], "mast"))
    F.append(([(mx, 0.0, 4.15), (mx, 0.0, 0.95), (-1.75, 0.0, 0.95)], "sail"))
    F.append(([(mx + 0.1, 0.0, 3.9), (mx + 0.1, 0.0, 0.85), (2.3, 0.0, 0.75)], "jib"))
    F.append(([(mx, 0.04, 0.95), (-1.8, 0.04, 0.95), (-1.8, 0.04, 0.88), (mx, 0.04, 0.88)], "mast"))
    return F


MATS = {  # dark, mid, light, highlight
    "hull": ("rust", "orange", "gold", "cream1"), "bottom": ("maroon", "rust", "orange", "gold"),
    "inner": ("umber", "brown", "ochre", "tan"), "floor": ("umber", "brown", "ochre", "tan"),
    "transom": ("maroon", "rust", "orange", "gold"), "bench": ("brown", "ochre", "tan", "cream0"),
    "rail": ("brown", "tan", "cream0", "white"), "mast": ("umber", "brown", "tan", "cream0"),
    "sail": ("grey2", "grey4", "cream1", "white"), "jib": ("grey2", "grey3", "cream0", "white"),
}


def _rot(pitch, roll, yaw):
    cp, sp = math.cos(pitch), math.sin(pitch)
    cr, sr = math.cos(roll), math.sin(roll)
    cy, sy = math.cos(yaw), math.sin(yaw)
    Rp = np.array([[cp, 0, -sp], [0, 1, 0], [sp, 0, cp]])       # bow up for +pitch
    Rr = np.array([[1, 0, 0], [0, cr, -sr], [0, sr, cr]])
    Ry = np.array([[cy, -sy, 0], [sy, cy, 0], [0, 0, 1]])
    return Ry @ Rr @ Rp


def _clip_z(poly, zmin):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ia, ib = a[2] >= zmin, b[2] >= zmin
        if ia:
            out.append(a)
        if ia != ib:
            u = (zmin - a[2]) / (b[2] - a[2])
            out.append(a + (b - a) * u)
    return out


@lru_cache(maxsize=None)
def skiff_sprite(pal_key, pi, ri, yaw_deg=-38.0, elev_deg=16.0, scale=PX_PER_M, waterline=0.0):
    """-> (RGBA array, (ax, ay) pixel of the boat origin at the waterline, waterline pixel list). pi, ri: 0..6."""
    from psl.palette import Palette
    pal = Palette()
    R = _rot(float(PITCH[pi]), float(ROLL[ri]), math.radians(yaw_deg))
    e = math.radians(elev_deg)
    sun = np.array([-0.55, -0.45, 0.70])      # from upper left and slightly toward the camera
    sun /= np.linalg.norm(sun)
    S = 260
    ax, ay = 130, 190
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    faces = []
    wl = []
    for pts, mat in _hull_faces():
        P = np.array(pts, float) @ R.T          # world: x right?, we use X=x, Y=y(depth), Z=z
        # world axes: X right, Y away from camera, Z up. boat x fwd maps through yaw.
        Wp = np.stack([P[:, 0], P[:, 1], P[:, 2]], 1)
        clip = mat not in ("sail", "jib", "mast")
        poly = _clip_z(list(Wp), waterline) if clip else list(Wp)
        if len(poly) < 3:
            continue
        poly = np.array(poly)
        if clip:
            wl.extend([p for p in poly if abs(p[2] - waterline) < 1e-6])
        nrm = np.cross(Wp[1] - Wp[0], Wp[2] - Wp[0])
        nn = np.linalg.norm(nrm)
        if nn < 1e-9:
            continue
        nrm /= nn
        view = np.array([0, -math.cos(e), math.sin(e)])     # toward the camera
        if nrm @ view < 0:
            nrm = -nrm
        lam = float(nrm @ sun)
        depth = float((poly[:, 1] * math.cos(e) - poly[:, 2] * math.sin(e)).mean())
        sx = ax + poly[:, 0] * scale
        sy = ay - (poly[:, 2] * math.cos(e) + poly[:, 1] * math.sin(e)) * scale
        faces.append((depth, mat, lam, list(zip(sx, sy))))
    faces.sort(key=lambda f: -f[0])
    for depth, mat, lam, pts in faces:
        tones = MATS[mat]
        k = 0 if lam < 0.15 else 1 if lam < 0.5 else 2 if lam < 0.82 else 3
        if mat in ("rail",) and k < 2:
            k = 2
        d.polygon([(round(x), round(y)) for x, y in pts], fill=tuple(pal.c(tones[k])[:3]) + (255,))
    a = np.array(im)
    # 1 px ink outline around the silhouette
    al = a[..., 3] > 0
    edge = np.zeros_like(al)
    edge[1:-1, 1:-1] = (~al[1:-1, 1:-1]) & (al[:-2, 1:-1] | al[2:, 1:-1] | al[1:-1, :-2] | al[1:-1, 2:])
    ink = np.array(pal.c("ink")[:3], np.uint8)
    a[edge, :3] = ink
    a[edge, 3] = 255
    wpx = [(ax + p[0] * scale, ay - (p[2] * math.cos(e) + p[1] * math.sin(e)) * scale) for p in wl]
    return a, (ax, ay), wpx


def skiff_pose(t, cx, cz, amp=1.0, L=4.0, B=1.6, heading=0.0, yaw=0.0):
    """Four probes (front, back, left, right) read the sea height; pitch and roll follow, snapped to the
    7 pre-drawn frames. -> dict with heights, frame indices and heave."""
    def hh(x, z):
        return float(height_cam(np.array(x), np.array(z), t, amp, yaw, cz)[0])
    hf = hh(cx + L / 2 * math.sin(heading), cz + L / 2 * math.cos(heading))
    hb = hh(cx - L / 2 * math.sin(heading), cz - L / 2 * math.cos(heading))
    hl = hh(cx - B / 2, cz)
    hr = hh(cx + B / 2, cz)
    pitch = math.atan2(hf - hb, L)
    roll = math.atan2(hr - hl, B)
    pi = int(np.argmin(np.abs(PITCH - pitch)))
    ri = int(np.argmin(np.abs(ROLL - roll)))
    return {"hf": hf, "hb": hb, "hl": hl, "hr": hr, "pi": pi, "ri": ri, "heave": (hf + hb + hl + hr) / 4,
            "pitch": pitch, "roll": roll}


def blit_arr(cv, arr, x, y):
    cv.blit(Image.fromarray(arr, "RGBA"), int(round(x)), int(round(y)))


def draw_skiff(cv, pal, pose, sx, sy, shadow=True, foam=True, t=0.0, yaw_deg=-38.0):
    """Skiff whose waterline origin lands at home (sx, sy): contact shadow on the water, hull, foam ring."""
    arr, (ax, ay), wl = skiff_sprite("default", pose["pi"], pose["ri"], float(round(yaw_deg)))
    if shadow:   # contact shadow: darker water under and to the lower right (light from the upper left)
        cv.ellipse(sx + 8, sy + 4, 50, 7, "deep", alpha=150)
        cv.ellipse(sx + 6, sy + 3, 40, 5, "navy", alpha=170)
    blit_arr(cv, arr, sx - ax, sy - ay)
    if foam:
        al = arr[..., 3] > 0                   # foam along the bottom of the hull silhouette, one pixel per column
        cols_ = np.where(al.any(0))[0]
        pts = []
        for c in cols_:
            r = np.where(al[:, c])[0].max()
            pts.append((sx - ax + c, sy - ay + r + 1))
        for i, (px, py) in enumerate(pts):
            cv.px(px, py, "cream1" if (i + int(t * 6)) % 3 else "white")
        for i, (px, py) in enumerate(pts[::2]):
            ph = (t * 1.3 + i * 0.37) % 1.0
            cv.rect(px - 2 + ph * 4, py + 1 + ph * 2, 2, 1, "white" if ph < 0.6 else "cream1")
    ys = [p[1] for p in wl] or [ay]
    a = arr[..., 3] > 0
    rows = np.where(a.any(1))[0]
    colsx = np.where(a.any(0))[0]
    return (sx - ax + colsx.min(), sy - ay + rows.min(), sx - ax + colsx.max(), sy - ay + rows.max())


@lru_cache(maxsize=8)
def swirl_tile(pal_key="default", n=32, tones=("violet1", "blue0", "sky", "blue1", "rose")):
    """32 x 32 normal-map style tile: swirling bands in the blue and violet tones a normal map shows."""
    from psl.palette import Palette
    pal = Palette()
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    v = (np.sin(xx / n * 2 * np.pi * 2 + np.sin(yy / n * 2 * np.pi) * 1.6) +
         np.cos(yy / n * 2 * np.pi * 2 + np.sin(xx / n * 2 * np.pi) * 1.3)) * 0.25 + 0.5
    th = bayer(n, n)
    lev = np.clip(np.floor(v * len(tones) + (th - 0.5) * 0.8), 0, len(tones) - 1).astype(int)
    cols = np.stack([rgb(pal, c) for c in tones]).astype(np.uint8)
    out = np.zeros((n, n, 4), np.uint8)
    out[..., :3] = cols[lev]
    out[..., 3] = 255
    return out


def strip(cv, x, y, w, h, offset, tile):
    """A horizontal strip filled with the tile, scrolled by offset px."""
    n = tile.shape[0]
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    ys = (np.arange(h) % n)
    xs = ((np.arange(w) + int(offset)) % n)
    blk = tile[ys][:, xs]
    y0, x0 = int(y) + oy, int(x) + ox
    y1, x1 = min(a.shape[0], y0 + h), min(a.shape[1], x0 + w)
    a[y0:y1, x0:x1] = blk[: y1 - y0, : x1 - x0]
    cv.set(a)


def ribbon(cv, pts, w, top, under, edge="ink"):
    """Thick sine ribbon: a darker underside band below a lit top band, 1 px edge."""
    for (x0, y0), (x1, y1) in zip(pts[:-1], pts[1:]):
        cv.poly([(x0, y0 + w * 0.5), (x1, y1 + w * 0.5), (x1, y1 + w), (x0, y0 + w)], under)
        cv.poly([(x0, y0), (x1, y1), (x1, y1 + w * 0.5), (x0, y0 + w * 0.5)], top)
    cv.line([(x, y) for x, y in pts], edge)
    cv.line([(x, y + w) for x, y in pts], edge)


def face_art(cv, x, y, s, kind, pal):
    """One cubemap face: sky (sun), ground, or a horizon strip (sky over sea with an island)."""
    if kind == "sky":
        cv.rect(x, y, s, s, "sky")
        cv.rect(x, y + s * 0.6, s, s * 0.4, "blue1")
        cv.ellipse(x + s * 0.65, y + s * 0.35, s * 0.12, s * 0.12, "white")
    elif kind == "ground":
        cv.rect(x, y, s, s, "teal")
        cv.rect(x, y, s, s * 0.3, "deep")
    else:
        cv.rect(x, y, s, s * 0.5, "blue1")
        cv.rect(x, y + s * 0.5, s, s * 0.5, "teal")
        cv.rect(x, y + s * 0.5, s, 2, "cream0")
        if kind == "h1":
            cv.poly([(x + s * 0.15, y + s * 0.5), (x + s * 0.4, y + s * 0.3), (x + s * 0.7, y + s * 0.5)], "slate2")
    cv.frame(x, y, s, s, "ink")


def cube_net(cv, pal, cx, cy, s, fold):
    """Cross-shaped net of 6 faces around a centre face at (cx, cy). fold 0 flat, 1 folded (the four arms
    foreshorten to nothing over the centre, the far face last)."""
    k = max(0.0, 1 - fold)
    x0, y0 = cx - s / 2, cy - s / 2
    face_art(cv, x0, y0, s, "h0", pal)
    arms = [("sky", 0, -1), ("ground", 0, 1), ("h1", -1, 0), ("h2", 1, 0)]
    for kind, dx, dy in arms:
        if dx:
            w = s * k
            if w < 1:
                continue
            xx = x0 - w if dx < 0 else x0 + s
            cv.rect(xx, y0, w, s, "blue1")
            cv.rect(xx, y0 + s / 2, w, s / 2, "teal")
            cv.rect(xx, y0 + s / 2, w, 2, "cream0")
            cv.frame(xx, y0, w, s, "ink")
        else:
            hgt = s * k
            if hgt < 1:
                continue
            yy = y0 - hgt if dy < 0 else y0 + s
            if kind == "sky":
                cv.rect(x0, yy, s, hgt, "sky")
                cv.ellipse(x0 + s * 0.65, yy + hgt * 0.4, s * 0.12, max(1, s * 0.12 * k), "white")
            else:
                cv.rect(x0, yy, s, hgt, "teal")
            cv.frame(x0, yy, s, hgt, "ink")
    # the sixth face hangs off the right arm
    w = s * k * k
    if w >= 1:
        xx = x0 + s + s * k
        cv.rect(xx, y0, w, s / 2, "blue1")
        cv.rect(xx, y0 + s / 2, w, s / 2, "teal")
        cv.frame(xx, y0, w, s, "ink")
