"""Depth planes for 2.5D scenes (GRAPHICS_QA_RULES R1, R10 to R17).

An archetype registers each layer as a named plane with a depth z from 0 (far) to 1 (near):

    from psl import depth
    depth.setup(sc, haze="blue1", subject_z=0.75)
    depth.plane(sc, "sky", 0.0, draw_sky)                    # haze follows z
    depth.plane(sc, "boat", 0.75, draw_boat, static=False, ground_y=330, group="mid")
    depth.plane(sc, "rock", 1.0, draw_rock, role="foreground")
    depth.sort_by_ground(sc)                                  # R1: back to front by ground contact per group

z maps to the engine's parallax factor k (R11: 0.1 backdrop, 0.3 far, 0.6 mid, 1.0 subject, 1.6 foreground) and
the scene switches to free parallax, so a dolly (zoom) separates the planes as well as a truck does. Planes
farther than the subject blend toward the haze colour and lose contrast in proportion to their distance (R12).
`sc.planes` keeps the plane list; scripts/depth_check.py measures it."""
import numpy as np

K_TABLE = ((0.0, 0.1), (0.3, 0.3), (0.5, 0.6), (0.75, 1.0), (1.0, 1.6))


def k_of_z(z):
    """Parallax factor for a plane at depth z (piecewise linear through K_TABLE)."""
    zs = [a for a, _ in K_TABLE]
    ks = [b for _, b in K_TABLE]
    return float(np.interp(float(z), zs, ks))


def setup(sc, haze="blue1", subject_z=0.75, strength=0.55, contrast=0.5, free=True):
    sc.planes = []
    sc.depth_cfg = {"haze": haze, "subject_z": float(subject_z), "strength": float(strength),
                    "contrast": float(contrast)}
    if free:
        sc.free_parallax = True
    sc.info.setdefault("contact_shadows", [])
    return sc.depth_cfg


def haze_amount(sc, z):
    cfg = sc.depth_cfg
    sz = cfg["subject_z"]
    if z >= sz:
        return 0.0
    return cfg["strength"] * (sz - z) / sz


def apply_haze(arr, color_rgb, amt, contrast=0.55):
    """RGBA uint8 array -> same, RGB pulled toward the haze colour by amt and its contrast cut by amt*contrast."""
    if amt <= 0:
        return arr
    a = arr.astype(np.float32)
    rgb = a[..., :3]
    m = a[..., 3] > 0
    if m.any():
        mean = rgb[m].mean(0)
        rgb = mean + (rgb - mean) * (1 - amt * contrast)
    rgb = rgb * (1 - amt) + np.asarray(color_rgb, np.float32)[:3] * amt
    a[..., :3] = np.clip(rgb, 0, 255)
    return a.astype(np.uint8)


def fog_rows(rgb, fog, color_rgb):
    """Per-pixel haze for a surface that spans depth (an ocean, a floor): fog is an (H, W) 0..1 map."""
    f = np.clip(fog, 0, 1)[..., None]
    return rgb * (1 - f) + np.asarray(color_rgb, np.float32)[:3] * f


def plane(sc, name, z, draw, static=True, twos=False, haze=None, ground_y=None, group=None, role=None,
          drift=(0.0, 0.0), k=None):
    """Register a layer as a depth plane. haze: None follows z; a number fixes it (0 for a plane that hazes
    itself per pixel). role: 'backdrop', 'far', 'mid', 'subject', 'foreground' or 'ui' (ui is skipped by tests)."""
    cfg = getattr(sc, "depth_cfg", None) or setup(sc)
    amt = haze_amount(sc, z) if haze is None else float(haze)
    col = sc.pal.c(cfg["haze"])

    def wrapped(cv, t):
        draw(cv, t)
        if amt > 0:
            cv.set(apply_haze(cv.get(), col, amt, cfg["contrast"]))

    kk = k_of_z(z) if k is None else float(k)
    it = sc.layer(name, wrapped, depth=kk, static=static, twos=twos, drift=drift)
    if role is None:
        role = ("foreground" if z >= 0.95 else "subject" if z >= cfg["subject_z"] - 0.01 else
                "mid" if z >= 0.45 else "far" if z >= 0.2 else "backdrop")
    it.update({"z": float(z), "k": kk, "haze": amt, "ground_y": ground_y, "group": group, "role": role,
               "raw_draw": draw})
    sc.planes.append({"name": name, "z": float(z), "k": kk, "haze": round(amt, 3), "role": role,
                      "ground_y": ground_y})
    return it


def contact_shadow(sc, name):
    """Declare that an object casts a contact shadow on its ground plane (R15); depth_check reports it."""
    sc.info.setdefault("contact_shadows", []).append(name)


def sort_by_ground(sc):
    """R1: inside each run of consecutive items that share a group, draw back to front by ground_y (smaller y is
    farther). Items without a group or ground_y keep their place."""
    out, i, items = [], 0, sc.items
    while i < len(items):
        g = items[i].get("group")
        if g is None or items[i].get("ground_y") is None:
            out.append(items[i])
            i += 1
            continue
        j = i
        while j < len(items) and items[j].get("group") == g and items[j].get("ground_y") is not None:
            j += 1
        out.extend(sorted(items[i:j], key=lambda it: it["ground_y"]))
        i = j
    sc.items[:] = out
    return [it.get("name") for it in out]
