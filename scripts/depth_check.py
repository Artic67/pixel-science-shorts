"""Depth tests for a built film (GRAPHICS_QA_RULES R10 to R16).

    python scripts/depth_check.py <film_dir> [--scenes s1,s4] [--json out.json]

Reads build/film.resolved.json (any build, draft included), rebuilds each scene that registered planes through
psl.depth, and reports per scene:
  planes      named planes (R10: at least 5)
  parallax    per-plane screen shift of one reference point between the first and last frame (R11: at least 4
              distinct values, increasing with z)
  haze        mean saturation and local contrast (mean neighbour luminance step) per plane after the palette
              quantize (R12: both rise from backdrop to subject, far planes at most 60% of the subject's saturation);
              a plane that spans depth (an ocean) is tested far rows against near rows instead
  fg          share of the frame the foreground plane covers at 60% of the scene (R13: 6 to 15%)
  occl        plane pairs where a nearer plane covers a farther one by 40 px or more at 60% (R16: at least 3)
  shadow      contact shadows the archetype declared (R15)
Exit 1 if any scene fails."""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent))

from psl.palette import Palette  # noqa: E402


def _sat_lum(rgb, mask=None):
    """Mean saturation and local contrast (mean absolute luminance step to the right and down neighbour, inside
    the mask): far planes lose detail and contrast (R12), while a smooth sky gradient scores low.

    Saturation is chroma, (max - min) / 255, not the HSV ratio (max - min) / max: the HSV ratio is high for
    near-black colours (navy scores 0.6, as much as a lit orange disc), so a dark star field was ranked as the most
    saturated plane in every sun-bombs scene although the haze had been applied correctly (kit fix 2)."""
    if mask is None:
        mx, mn = rgb.max(-1), rgb.min(-1)
        sat = (mx - mn) / 255.0
        lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
        return float(sat.mean()), float(lum.std())
    mx, mn = rgb.max(-1), rgb.min(-1)
    sat = (mx - mn) / 255.0
    lum = rgb @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    dx = np.abs(lum[:, 1:] - lum[:, :-1])[mask[:, 1:] & mask[:, :-1]]
    dy = np.abs(lum[1:] - lum[:-1])[mask[1:] & mask[:-1]]
    loc = float(np.concatenate([dx, dy]).mean()) if dx.size + dy.size else 0.0
    return float(sat[mask].mean()), loc


def _plane_screen(sc, it, t):
    """The plane alone under the camera at time t: (rgb float, alpha bool) in screen pixels."""
    sc.cam = sc.camera_at(t)
    if it["static"]:
        arr = it["arr"]
    else:
        cv = sc.canvas()
        it["draw"](cv, t)
        arr = np.array(cv.im)
    iy, ix = sc._maps(it["depth"], it["drift"], t)
    src = arr[iy][:, ix]
    return src[..., :3].astype(np.float32), src[..., 3] > 127


def _haze_share(sc, it, t, rgb, m):
    """(share, keep) for one plane: share = 1 - |hazed - haze| / |raw - haze| (mean over the visible pixels), keep =
    luminance spread (std) hazed / raw. (None, None) when the plane has no un-hazed draw or no haze colour."""
    raw_draw, hc = it.get("raw_draw"), it.get("haze_rgb")
    if raw_draw is None or hc is None or not m.any():
        return None, None
    cv = sc.canvas()
    raw_draw(cv, t)
    iy, ix = sc._maps(it["depth"], it["drift"], t)
    raw = np.array(cv.im)[iy][:, ix][..., :3].astype(np.float32)
    hc = np.asarray(hc, np.float32)[:3]
    d_raw = np.abs(raw[m] - hc).sum(-1).mean()
    d_hz = np.abs(rgb[m] - hc).sum(-1).mean()
    share = 0.0 if d_raw < 1e-3 else float(np.clip(1 - d_hz / d_raw, 0, 1))
    wl = np.array([0.2126, 0.7152, 0.0722], np.float32)          # R12 "luminance spread": std, robust to the
    l_raw = float((raw[m] @ wl).std())                             # stair steps a palette snap adds after haze
    l_hz = float((rgb[m] @ wl).std())
    keep = None if l_raw < 2.0 else round(float(min(1.5, l_hz / l_raw)), 3)   # a flat plane has no contrast to lose
    return round(share, 3), keep


def check_scene(sc, pal):
    planes = [it for it in sc.items if it.get("kind") == "layer" and "z" in it and it.get("role") != "ui"]
    res = {"id": sc.id, "planes": len(planes), "names": [f"{it['name']}@{it['z']:.2f}" for it in planes]}
    # R11 parallax: one reference point off-centre, projected through each plane's depth
    t0, t1 = 0.0, max(0.0, sc.dur - 1.0 / sc.fps)
    c0, c1 = sc.camera_at(t0), sc.camera_at(t1)
    ref = (sc.W * 0.15, sc.H * 0.8)
    shifts = []
    for it in sorted(planes, key=lambda i: i["z"]):
        a = sc.project(ref[0], ref[1], it["depth"], c0)
        b = sc.project(ref[0], ref[1], it["depth"], c1)
        shifts.append((it["z"], round(float(np.hypot(b[0] - a[0], b[1] - a[1])), 1)))
    distinct = sorted({s for _, s in shifts})
    mono = all(shifts[i][1] <= shifts[i + 1][1] + 1e-6 for i in range(len(shifts) - 1))
    res["shift"] = shifts
    res["parallax_ok"] = len(distinct) >= 4 and mono
    # R12 haze, R13 foreground, R16 occlusion at 60% of the scene
    t = sc.dur * 0.6
    sc.t, sc.f = t, int(t * sc.fps)
    from psl import depth as _depth
    ids, id_planes, id_layers = _depth.plane_ids(sc, t)       # plane-id buffer: who is visible where, before compositing
    own = {p["name"]: (id_layers[i], ids == i) for i, p in enumerate(id_planes)}
    masks, haze = {}, []
    for it in planes:
        src, visible = own[it["name"]]
        masks[it["name"]] = (it["z"], src[..., 3] > 127, it["role"])   # full coverage: occlusion and fg share
        rgb = src[..., :3].astype(np.float32)
        m = visible                                           # haze: only the pixels this plane shows on screen
        if it.get("emissive"):                                # a light source (sun disc, lamp) is not hazed
            continue
        box = sc.depth_cfg.get("measure_box")
        if box:                                    # e.g. the lush half of a split screen
            m = m.copy()
            m[:, :box[0]] = False
            m[:, box[1]:] = False
        if it["role"] == "foreground" or m.sum() < 200:
            continue
        if it.get("span"):          # a surface that spans depth hazes per pixel: far rows vs near rows
            ys = np.where(m.any(1))[0]
            a_, b_ = ys.min(), ys.max()
            third = max(1, (b_ - a_) // 3)
            q = pal.to_rgb(pal.quantize(rgb, dither=False)).astype(np.float32)
            far_m, near_m = m.copy(), m.copy()
            far_m[a_ + third:] = False
            near_m[:b_ - third] = False
            sf, lf = _sat_lum(q, far_m)
            sn, ln = _sat_lum(q, near_m)
            res.setdefault("span", []).append((it["name"], round(sf, 3), round(sn, 3), round(lf, 1), round(ln, 1)))
            res.setdefault("span_ok", True)
            res["span_ok"] = res["span_ok"] and sf <= 0.8 * sn + 1e-6 and lf <= ln + 1.0
            continue
        q = pal.to_rgb(pal.quantize(rgb, dither=False)).astype(np.float32)
        s, l = _sat_lum(q, m)
        share, keep = _haze_share(sc, it, t, rgb, m)
        haze.append((it["z"], it["name"], round(s, 3), round(l, 1), share, keep, it["role"]))
    haze.sort()
    # R12 from the plane-id buffer (kit fix 2): each plane's visible pixels against the same plane drawn without haze.
    # share = how far the plane moved toward the haze colour (0 none, 1 all the way); keep = local contrast kept.
    # Farther planes must carry at least as much haze and keep no more contrast than nearer ones. The backdrop is the
    # atmosphere itself and is not ranked; far planes (z <= 0.3) must show visible haze (share >= 0.2).
    by_z = {}
    for z, _, s, l, sh, kp, role in haze:          # planes sharing a depth are averaged
        if role != "backdrop" and sh is not None:
            by_z.setdefault(z, []).append((sh, kp))
    zs = sorted(by_z)
    sh = [float(np.mean([a for a, _ in by_z[z]])) for z in zs]
    kp = [float(np.mean([b for _, b in by_z[z] if b is not None])) for z in zs if any(b is not None for _, b in by_z[z])]
    order_share = all(sh[i] + 0.05 >= sh[i + 1] for i in range(len(sh) - 1))
    order_keep = all(kp[i] <= kp[i + 1] + 0.08 for i in range(len(kp) - 1))
    far_ok = all(s_ >= 0.2 for z, s_ in zip(zs, sh) if z <= 0.3)
    res["haze"] = [h[:6] for h in haze]
    res["haze_ok"] = bool(order_share and order_keep and far_ok and res.get("span_ok", True))
    fg = [m for (z, m, r) in masks.values() if r == "foreground"]
    cover = float(np.logical_or.reduce(fg).mean()) if fg else 0.0
    res["fg"] = round(cover * 100, 1)
    res["fg_ok"] = 6.0 <= res["fg"] <= 15.0
    occ = []
    names = sorted(masks, key=lambda n: masks[n][0])
    for i, far in enumerate(names):
        for near in names[i + 1:]:
            if masks[near][0] <= masks[far][0]:
                continue
            ov = int((masks[near][1] & masks[far][1]).sum())
            if ov >= 40 and masks[far][2] != "backdrop":    # covering the sky backdrop is not an occlusion
                occ.append(f"{near}>{far}")
    res["occlusions"] = len(occ)
    res["occl_list"] = occ[:8]
    res["occl_ok"] = len(occ) >= 3
    res["shadows"] = list(sc.info.get("contact_shadows", []))
    res["planes_ok"] = res["planes"] >= 5
    res["ok"] = all(res[k] for k in ("planes_ok", "parallax_ok", "haze_ok", "fg_ok", "occl_ok"))
    return res


def run(film_dir, only=None):
    import archetypes
    from psl import refkit
    film_dir = Path(film_dir)
    film = json.loads((film_dir / "build" / "film.resolved.json").read_text(encoding="utf-8"))
    pal = Palette()
    out = []
    for spec in film["scenes"]:
        if only and spec["id"] not in only:
            continue
        spec = refkit.preset_scene(film, spec, archetypes.load().get(spec["archetype"]))
        spec = dict(spec, _accent=refkit.accent(film))
        sc = archetypes.build_scene(spec, pal, film.get("seed", 0), 24)
        if not getattr(sc, "planes", None):
            out.append({"id": spec["id"], "ok": False, "note": "no depth planes registered"})
            continue
        out.append(check_scene(sc, pal))
    return out


def table(rows):
    lines = ["| scene | planes | parallax (distinct shifts) | haze order | fg % | occl | shadows | ok |",
             "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        if "shift" not in r:
            lines.append(f"| {r['id']} | - | - | - | - | - | - | {r.get('note')} |")
            continue
        sh = sorted({s for _, s in r["shift"]})
        lines.append(f"| {r['id']} | {r['planes']} | {'ok' if r['parallax_ok'] else 'FAIL'} ({len(sh)}: "
                     f"{', '.join(f'{v:g}' for v in sh)}) | {'ok' if r['haze_ok'] else 'FAIL'} | {r['fg']} "
                     f"{'ok' if r['fg_ok'] else 'FAIL'} | {r['occlusions']} | {len(r['shadows'])} | "
                     f"{'PASS' if r['ok'] else 'FAIL'} |")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--scenes", default="")
    ap.add_argument("--json", default="")
    ap.add_argument("--verbose", action="store_true")
    a = ap.parse_args()
    rows = run(a.film, [s for s in a.scenes.split(",") if s] or None)
    print(table(rows))
    if a.verbose:
        for r in rows:
            print(r["id"], "haze (z, name, chroma, contrast, share, keep):", r.get("haze"), "span:", r.get("span"), "occl:", r.get("occl_list"))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1), encoding="utf-8")
    sys.exit(0 if all(r["ok"] for r in rows) else 1)


if __name__ == "__main__":
    main()
