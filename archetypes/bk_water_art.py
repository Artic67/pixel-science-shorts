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

G = 9.81
# A1 (assumption, film facts): four-wave illustrative set
WAVES = [  # wavelength m, amplitude m, heading deg (0 = away from camera), phase
    (12.0, 0.30, -12.0, 0.0),
    (7.0, 0.15, 28.0, 1.7),
    (4.5, 0.08, -48.0, 3.1),
    (2.5, 0.04, 66.0, 4.4),
]
B4 = np.array([[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]], np.float32) / 16.0 + 1 / 32.0


def wave_table(waves=WAVES):
    out = []
    for L, A, hd, ph in waves:
        k = 2 * math.pi / L
        w = math.sqrt(G * k)
        out.append((k, A, math.sin(math.radians(hd)), math.cos(math.radians(hd)), w, ph, w / k))
    return out


WT = wave_table()


def height(x, z, t, amp=1.0, wt=WT):
    """Height and slopes (h, dh/dx, dh/dz) of the four-sine sea at world x (right) and z (forward)."""
    h = np.zeros(np.broadcast(x, z).shape, np.float32)
    hx, hz = h.copy(), h.copy()
    for k, A, dx, dz, w, ph, _ in wt:
        a = k * (dx * x + dz * z) - w * t + ph
        s, c = np.sin(a), np.cos(a)
        h += A * s
        hx += A * k * dx * c
        hz += A * k * dz * c
    return h * amp, hx * amp, hz * amp


def height_cam(xc, zc, t, amp=1.0, yaw=0.0, pz=9.0):
    """Height at camera-frame (x, z) when the camera has orbited by yaw radians around the point (0, pz)."""
    if not yaw:
        return height(xc, zc, t, amp)
    c, s = math.cos(yaw), math.sin(yaw)
    xw = xc * c - (zc - pz) * s
    zw = pz + xc * s + (zc - pz) * c
    h, hx, hz = height(xw, zw, t, amp)
    return h, hx * c + hz * s, -hx * s + hz * c


def bayer(h, w, oy=0, ox=0):
    yy = (np.arange(h)[:, None] + oy) % 4
    xx = (np.arange(w)[None, :] + ox) % 4
    return B4[yy, xx]


def rgb(pal, name):
    return np.array(pal.c(name)[:3], np.float32)


# ---------------------------------------------------------------- ocean
def ocean_rgba(pal, t, W=366, H=576, ox=48, oy=48, hy=196, hc=2.0, f=310.0, cam_x=0.0, cam_z=0.0, amp=1.0,
               sun_x=200, haze="grey4", tones=("deep", "teal", "sky", "blue1"), foam=True, glitter=True,
               z_far=520.0, S=240, wipe=None, x0=0, x1=None, fog_k=1.0, yaw=0.0):
    """RGBA uint8 (H, W, 4) canvas-sized ocean below the horizon. hy: horizon in home-view rows. wipe: None, or
    (row, wire_rgba) to replace everything below that screen row with the wireframe. x0/x1 limit columns."""
    x1 = W if x1 is None else x1
    C = x1 - x0
    cols = np.arange(x0, x1, dtype=np.float32) - ox - (W - 2 * ox) / 2.0
    z_near = 1.4
    zs = z_near * (z_far / z_near) ** (np.arange(S, dtype=np.float32) / (S - 1))
    Z = zs[:, None]
    X = cols[None, :] * Z / f + cam_x
    h, hx, hz = height_cam(X, Z + cam_z, t, amp, yaw)
    ytop = (oy + hy + f * (hc - h) / Z)
    yt = np.floor(ytop).astype(np.int32)
    m = np.minimum.accumulate(yt, axis=0)
    r0 = max(0, int(m.min()))
    rows = np.arange(r0, H, dtype=np.int32)
    idx = (m[:, None, :] > rows[None, :, None]).sum(0)            # slice that owns each pixel (S = none)
    # shading per slice
    n = np.stack([-hx, np.ones_like(h), -hz], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True)
    sun = np.array([-0.35, 0.55, 0.76], np.float32)
    sun /= np.linalg.norm(sun)
    lam = (n @ sun)
    fres = np.clip((Z - 6.0) / 120.0, 0, 1) ** 0.6                  # grazing angle: brighter with distance
    Xw, Zw = X, Z + cam_z
    rip = (np.sin(5.3 * Xw + 2.9 * Zw - 2.1 * t) + np.sin(-4.6 * Xw + 5.1 * Zw - 1.7 * t + 1.3)) * 0.5
    rip *= np.clip(1.0 - (Z - 2.0) / 25.0, 0, 1)                    # fine ripples read only near the camera
    # near-field streaks: short horizontal highlights and darks (anisotropic, slow), classic pixel-art water
    rip2 = np.sin(26.0 * Zw + 3.0 * np.sin(1.7 * Xw) - 1.6 * t) * np.sin(2.3 * Xw + 0.9 * Zw - 0.8 * t)
    near_w = np.clip(1.0 - (Z - 1.4) / 6.0, 0, 1)
    v = np.clip(0.42 + 1.4 * (lam - 0.55) + 0.62 * fres + 0.30 * rip, 0, 0.999)
    cres = (h / (0.57 * amp + 1e-6))
    rr = np.arange(len(rows))[:, None]
    cc = np.arange(C)[None, :]
    valid = idx < S
    si = np.minimum(idx, S - 1)
    vv = v[si, cc]
    th = bayer(len(rows), C, r0, x0)
    lev = np.clip(np.floor(vv * 4 + (th - 0.5) * 0.45), 0, 3).astype(np.int32)
    pal_t = np.stack([rgb(pal, c) for c in tones])
    r2 = np.broadcast_to(rip2, h.shape)[si, cc] * np.broadcast_to(near_w, h.shape)[si, cc]
    lev = np.where(r2 > 0.55, np.minimum(lev + 1, 3), np.where(r2 < -0.6, np.maximum(lev - 1, 0), lev))
    out = pal_t[lev]
    if foam:
        steep = np.hypot(hx, hz)[si, cc]
        cr = cres[si, cc]
        fm = (cr > 0.62) & (steep > 0.10 * amp) & (th < (cr - 0.55) * 2.2) & (zs[si] < 22.0)
        out[fm] = rgb(pal, "white")
    if glitter:
        zz = zs[si]
        sx = sun_x + 0 * cc
        spread = 8 + 600.0 / (zz + 6)
        dxs = np.abs((cc + x0 - ox) - sx)
        lamv = lam[si, cc]
        hsh = (np.sin((cc + x0) * 12.9898 + (rows[:, None]) * 78.233 + math.floor(t * 3) * 3.7) * 43758.5453) % 1.0
        gl = (dxs < spread) & (lamv > 0.92) & (hsh > 0.72) & (zz > 8)
        out[gl] = rgb(pal, "white")
        out[gl & (hsh > 0.85)] = rgb(pal, "gold")
    # haze toward the horizon
    zz = zs[si]
    fog = np.clip((zz - 2.5) / 32.0, 0, 1) ** 0.7 * 0.9 * fog_k
    hz_c = rgb(pal, haze)
    out = out * (1 - fog[..., None]) + hz_c * fog[..., None]
    a = np.zeros((H, W, 4), np.uint8)
    blk = np.zeros((len(rows), C, 4), np.float32)
    blk[..., :3] = out
    blk[..., 3] = np.where(valid, 255, 0)
    if wipe is not None:
        wrow, wire = wipe
        cut = rows[:, None] >= wrow
        wb = wire[r0:H, x0:x1].astype(np.float32)
        blk = np.where((cut & valid)[..., None], wb, blk)
    a[r0:H, x0:x1] = blk.astype(np.uint8)
    return a


def project_pt(x, z, h, W=366, ox=48, oy=48, hy=196, hc=2.0, f=310.0, cam_x=0.0):
    sx = ox + (W - 2 * ox) / 2.0 + (x - cam_x) * f / z
    sy = oy + hy + f * (hc - h) / z
    return sx, sy


def wire_rgba(pal, t, W=366, H=576, ox=48, oy=48, hy=196, hc=2.0, f=310.0, cam_x=0.0, cam_z=0.0, amp=1.0,
              bg=("navy", "indigo"), line="sky", near="white", dot="white", step=1.5, z_far=90.0, x0=0, x1=None):
    """Wireframe of the same sea (or a flat sheet with amp=0) on a dark ground, fading with depth."""
    x1 = W if x1 is None else x1
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = oy + hy
    b0, b1 = rgb(pal, bg[0]), rgb(pal, bg[1])
    ar = np.zeros((H, W, 4), np.uint8)
    for y in range(top, H):
        u = (y - top) / max(1, H - top)
        c = b0 * (1 - u) + b1 * u
        ar[y, x0:x1, :3] = c.astype(np.uint8)
        ar[y, x0:x1, 3] = 255
    im = Image.fromarray(ar, "RGBA")
    d = ImageDraw.Draw(im)
    lc, nc, dc = rgb(pal, line), rgb(pal, near), rgb(pal, dot)
    hzc = rgb(pal, bg[0])

    def col(z):
        u = np.clip((z - 3) / (z_far * 0.8), 0, 1)
        base = nc * (1 - min(1, z / 8.0)) + lc * min(1, z / 8.0)
        c = base * (1 - u * 0.85) + hzc * (u * 0.85)
        return tuple(int(v) for v in c) + (255,)

    zstart = math.ceil((1.6 + cam_z) / step) * step
    zl = np.arange(zstart, z_far + cam_z, step)
    xs = np.linspace(-60, 60, 241) + cam_x
    for zw in zl:
        z = zw - cam_z
        h, _, _ = height(xs, np.full_like(xs, zw), t, amp)
        sx, sy = project_pt(xs, z, h, W, ox, oy, hy, hc, f, cam_x)
        pts = [(float(a), float(b)) for a, b in zip(sx, sy) if x0 - 4 <= a <= x1 + 4]
        if len(pts) > 1:
            d.line(pts, fill=col(z), width=1)
    xg = np.arange(math.floor((cam_x - 60) / step) * step, cam_x + 60, step)
    zz = np.linspace(1.6, z_far, 160)
    for xw in xg:
        h, _, _ = height(np.full_like(zz, xw), zz + cam_z, t, amp)
        sx, sy = project_pt(np.full_like(zz, xw), zz, h, W, ox, oy, hy, hc, f, cam_x)
        for i in range(len(zz) - 1):
            if x0 - 4 <= sx[i] <= x1 + 4:
                d.line([(float(sx[i]), float(sy[i])), (float(sx[i + 1]), float(sy[i + 1]))], fill=col(zz[i]))
    # vertex dots at crossings (near rows only, where they read)
    for zw in zl[:14]:
        z = zw - cam_z
        h, _, _ = height(xg, np.full_like(xg, zw), t, amp)
        sx, sy = project_pt(xg, z, h, W, ox, oy, hy, hc, f, cam_x)
        for a, b in zip(sx, sy):
            if x0 <= a < x1 and 0 <= b < H:
                d.point((float(a), float(b)), fill=tuple(int(v) for v in dc) + (255,))
    out = np.array(im)
    out[:, :x0] = 0
    out[:, x1:] = 0
    return out


# ---------------------------------------------------------------- sky, clouds, island
def sky(cv, pal, hy, bands=("grey4", "grey4", "grey4", "cream1"), sun=(200, 150), top=-48):
    """4 dithered bands from the top to the horizon, plus a sun disc and glow."""
    H = hy - top
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    rows = np.arange(top, hy + 4)
    u = (rows - top) / H
    cols = np.stack([rgb(pal, b) for b in bands])
    pos = np.clip(u, 0, 0.999) ** 2.2 * (len(bands) - 1)
    th = bayer(len(rows), a.shape[1], top + oy, 0)
    lev = np.clip(np.floor(pos[:, None] + (th - 0.5) * 0.2), 0, len(bands) - 1).astype(int)
    blk = cols[lev]
    y0 = top + oy
    a[y0:y0 + len(rows), :, :3] = blk.astype(np.uint8)
    a[y0:y0 + len(rows), :, 3] = 255
    cv.set(a)
    sx, sy = sun
    cv.ellipse(sx, sy, 16, 16, "cream1")
    cv.ellipse(sx, sy, 10, 10, "white")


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


def rock_spray(cv, t, corner="left", w=104, h=150, base=528, rng_seed=7, body="slate0", lit="slate2",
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


# ---------------------------------------------------------------- cutaway pieces
def box3(cv, x, y, w, h, d, tones, dx=0.6, dy=-0.45):
    """Extruded box in oblique projection: front face (x, y, w, h), top and right faces of depth d.
    tones: (top, front, side)."""
    ox, oy = d * dx, d * dy
    cv.poly([(x, y), (x + w, y), (x + w + ox, y + oy), (x + ox, y + oy)], tones[0])
    cv.rect(x, y, w, h, tones[1])
    cv.poly([(x + w, y), (x + w + ox, y + oy), (x + w + ox, y + h + oy), (x + w, y + h)], tones[2])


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
        up = np.stack([rgb(pal, c) for c in ("blue0", "sky", "blue1")])
        dn = np.stack([rgb(pal, c) for c in ("navy", "deep", "teal")])
        lev = np.clip(np.floor((lam * 0.5 + 0.5) * 3 + (th - 0.5) * 0.7), 0, 2).astype(int)
        col = np.where(refl_up[..., None], up[lev], dn[lev])
        band = np.abs(yy / r - 0.08) < 0.06
        col[band] = rgb(pal, "cream0")
    else:
        tones = np.stack([rgb(pal, c) for c in ("slate1", "grey1", "grey4")])
        lev = np.clip(np.floor((lam * 0.5 + 0.5) * 3 + (th - 0.5) * 0.7), 0, 2).astype(int)
        col = tones[lev]
    hl = (xx + r * 0.38) ** 2 + (yy + r * 0.42) ** 2 < (r * 0.16) ** 2
    col[hl] = rgb(pal, "white")
    y0, x0 = int(cy - r) + oy, int(cx - r) + ox
    sub = a[y0:y0 + 2 * r + 1, x0:x0 + 2 * r + 1]
    sub[m, :3] = col[m].astype(np.uint8)
    sub[m, 3] = 255
    # ink outline
    ring = m & ~((xx ** 2 + yy ** 2) <= (r - 1) ** 2)
    sub[ring, :3] = np.array(pal.c("ink")[:3], np.uint8)
    cv.set(a)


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
