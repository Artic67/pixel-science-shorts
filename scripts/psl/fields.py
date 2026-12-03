"""Field rendering: scalar heat maps with a legend ramp and streamlines (from airplane-windows), the ocean heightfield
(from game-water) and a tileable cell texture (from sun-bombs). Library v1.

    from psl import fields
    band = fields.bands(stress / plate_stress, fields.HEAT_EDGES)      # values -> ramp index per pixel
    fields.heat_map(cv, band, x, y, lines=fields.streamlines(vx, vy, seeds), t=t)
    rgba = fields.ocean_rgba(pal, t, hy=196)                            # perspective sea below the horizon"""
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw

from psl.style import _PAL, B4, bayer, blit_arr  # noqa: F401


def _rgbp(pal, name):
    return np.array(pal.c(name)[:3], np.float32)


# from archetypes/bk_water_art.py (G)
G = 9.81


# from archetypes/bk_water_art.py (WAVES)
WAVES = [  # wavelength m, amplitude m, heading deg (0 = away from camera), phase
    (12.0, 0.30, -12.0, 0.0),
    (7.0, 0.15, 28.0, 1.7),
    (4.5, 0.08, -48.0, 3.1),
    (2.5, 0.04, 66.0, 4.4),
]


# from archetypes/bk_water_art.py (wave_table)
def wave_table(waves=WAVES):
    out = []
    for L, A, hd, ph in waves:
        k = 2 * math.pi / L
        w = math.sqrt(G * k)
        out.append((k, A, math.sin(math.radians(hd)), math.cos(math.radians(hd)), w, ph, w / k))
    return out


# from archetypes/bk_water_art.py (WT)
WT = wave_table()


# from archetypes/bk_water_art.py (height)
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


# from archetypes/bk_water_art.py (height_cam)
def height_cam(xc, zc, t, amp=1.0, yaw=0.0, pz=9.0):
    """Height at camera-frame (x, z) when the camera has orbited by yaw radians around the point (0, pz)."""
    if not yaw:
        return height(xc, zc, t, amp)
    c, s = math.cos(yaw), math.sin(yaw)
    xw = xc * c - (zc - pz) * s
    zw = pz + xc * s + (zc - pz) * c
    h, hx, hz = height(xw, zw, t, amp)
    return h, hx * c + hz * s, -hx * s + hz * c


# from archetypes/bk_water_art.py (ocean_rgba)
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
    pal_t = np.stack([_rgbp(pal, c) for c in tones])
    r2 = np.broadcast_to(rip2, h.shape)[si, cc] * np.broadcast_to(near_w, h.shape)[si, cc]
    lev = np.where(r2 > 0.55, np.minimum(lev + 1, 3), np.where(r2 < -0.6, np.maximum(lev - 1, 0), lev))
    out = pal_t[lev]
    if foam:
        steep = np.hypot(hx, hz)[si, cc]
        cr = cres[si, cc]
        fm = (cr > 0.62) & (steep > 0.10 * amp) & (th < (cr - 0.55) * 2.2) & (zs[si] < 22.0)
        out[fm] = _rgbp(pal, "white")
    if glitter:
        zz = zs[si]
        sx = sun_x + 0 * cc
        spread = 8 + 600.0 / (zz + 6)
        dxs = np.abs((cc + x0 - ox) - sx)
        lamv = lam[si, cc]
        hsh = (np.sin((cc + x0) * 12.9898 + (rows[:, None]) * 78.233 + math.floor(t * 3) * 3.7) * 43758.5453) % 1.0
        gl = (dxs < spread) & (lamv > 0.92) & (hsh > 0.72) & (zz > 8)
        out[gl] = _rgbp(pal, "white")
        out[gl & (hsh > 0.85)] = _rgbp(pal, "gold")
    # haze toward the horizon
    zz = zs[si]
    fog = np.clip((zz - 2.5) / 32.0, 0, 1) ** 0.7 * 0.9 * fog_k
    hz_c = _rgbp(pal, haze)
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


# from archetypes/bk_water_art.py (project_pt)
def project_pt(x, z, h, W=366, ox=48, oy=48, hy=196, hc=2.0, f=310.0, cam_x=0.0):
    sx = ox + (W - 2 * ox) / 2.0 + (x - cam_x) * f / z
    sy = oy + hy + f * (hc - h) / z
    return sx, sy


# from archetypes/bk_water_art.py (wire_rgba)
def wire_rgba(pal, t, W=366, H=576, ox=48, oy=48, hy=196, hc=2.0, f=310.0, cam_x=0.0, cam_z=0.0, amp=1.0,
              bg=("navy", "indigo"), line="sky", near="white", dot="white", step=1.5, z_far=90.0, x0=0, x1=None):
    """Wireframe of the same sea (or a flat sheet with amp=0) on a dark ground, fading with depth."""
    x1 = W if x1 is None else x1
    im = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    top = oy + hy
    b0, b1 = _rgbp(pal, bg[0]), _rgbp(pal, bg[1])
    ar = np.zeros((H, W, 4), np.uint8)
    for y in range(top, H):
        u = (y - top) / max(1, H - top)
        c = b0 * (1 - u) + b1 * u
        ar[y, x0:x1, :3] = c.astype(np.uint8)
        ar[y, x0:x1, 3] = 255
    im = Image.fromarray(ar, "RGBA")
    d = ImageDraw.Draw(im)
    lc, nc, dc = _rgbp(pal, line), _rgbp(pal, near), _rgbp(pal, dot)
    hzc = _rgbp(pal, bg[0])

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


# from sun-explosions/local_archetypes/bk_sb_surface.py (_cells)
@lru_cache(maxsize=2)
def cells(n=192, seed=7):
    """Tileable cell texture: 1 at cell centres, 0 in the dark intergranular lanes (Worley F2 - F1)."""
    r = np.random.default_rng(seed)
    pts = r.uniform(0, n, (150, 2))
    pts = np.concatenate([pts + [dx, dy] for dx in (-n, 0, n) for dy in (-n, 0, n)])
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    best = np.full((n, n), 1e9, np.float32)
    second = np.full((n, n), 1e9, np.float32)
    for px, py in pts:
        d = (xx - px) ** 2 + (yy - py) ** 2
        m = d < best
        second = np.where(m, best, np.minimum(second, d))
        best = np.where(m, d, best)
    f = np.sqrt(second) - np.sqrt(best)
    cen = 1 - np.sqrt(best) / np.sqrt(best).max()
    return np.clip(f / 6.0, 0, 1), cen


# ====================================================================== scalar fields (from airplane-windows)
HEAT = ("navy", "violet1", "blue0", "mauve", "rose", "salmon", "orange", "gold", "cream1", "white")
HEAT_RGB = np.array([_PAL.c(c)[:3] for c in HEAT] + [_PAL.c("ink")[:3]], np.uint8)
HOLE = 255                                       # band value for "no material" (a window hole)


def bands(values, edges, mask=None):
    """Scalar field -> ramp index per pixel (uint8). edges: ascending thresholds, len(HEAT) - 1 of them; mask False
    pixels become HOLE. Colours then come only from the data, never recoloured by hand."""
    b = np.digitize(np.asarray(values, np.float64), np.asarray(edges, np.float64)).astype(np.uint8)
    if mask is not None:
        b = np.where(mask, b, HOLE).astype(np.uint8)
    return b


def heat_map(cv, band, x, y, lines=(), t=0.0, flow=1.0, poly=None, crop=None, ramp_rgb=HEAT_RGB):
    """Blit a banded field (from bands()) with its top-left at (x, y); stress or flow lines as dashes moving at the
    flow rate; an optional outline polygon (raster coordinates). Same drawing as the airplane-windows heat()."""
    idx = np.where(band == HOLE, len(ramp_rgb) - 1, band)
    img = ramp_rgb[idx]
    al = np.full(band.shape, 255, np.uint8)
    if crop is not None:                                     # (x0, y0, x1, y1) inside the raster
        cx0, cy0, cx1, cy1 = crop
        al[:, :] = 0
        al[cy0:cy1, cx0:cx1] = 255
    blit_arr(cv, np.dstack([img, al]), x, y)
    if flow > 0.01:
        for L in lines:
            n = len(L)
            ph = int(t * 16) % 6
            for k in range(n - 1):
                if (k + ph) % 6 < 3:
                    p, q = L[k], L[k + 1]
                    cv.line([(x + p[0], y + p[1]), (x + q[0], y + q[1])], "grey4", 1, alpha=int(170 * min(1, flow)))
    if poly is not None:
        cv.poly([(x + p[0], y + p[1]) for p in poly], None, outline="grey4")


def streamlines(vx, vy, seeds, step=1.0, n=200, mask=None):
    """Trace streamlines through a 2D vector field (vx, vy: (H, W) arrays) from seed points (x, y), both directions,
    by midpoint integration on the grid. Returns a list of (N, 2) float arrays in raster coordinates."""
    H, W = vx.shape

    def v(p):
        x, y = int(np.clip(p[0], 0, W - 1)), int(np.clip(p[1], 0, H - 1))
        if mask is not None and not mask[y, x]:
            return None
        u = np.array([vx[y, x], vy[y, x]], np.float64)
        m = np.hypot(*u)
        return None if m < 1e-9 else u / m

    out = []
    for s in seeds:
        line = []
        for sgn in (-1, 1):
            p = np.array(s, np.float64)
            pts = []
            for _ in range(n):
                a = v(p)
                if a is None:
                    break
                mid = p + sgn * a * step * 0.5
                b = v(mid)
                if b is None:
                    break
                p = p + sgn * b * step
                if not (0 <= p[0] < W and 0 <= p[1] < H):
                    break
                pts.append(p.copy())
            line = pts[::-1] + line if sgn < 0 else line + [np.array(s, np.float64)] + pts
        if len(line) > 2:
            out.append(np.array(line))
    return out
