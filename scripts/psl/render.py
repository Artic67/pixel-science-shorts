"""Render: scene cache keyed by content hash, transitions, caption overlay, encode.

Each scene is rendered to palette-index frames (uint8) and stored in <film>/build/cache/<scene>-<hash>.npz with the
facts the gates need (text boxes, subject boxes, load assertions, events). The hash covers the resolved scene spec,
the film seed and grade, the palette and the engine source, so a revision re-renders only scenes whose pixels can
change. Captions are composited at assembly and never touch the cache."""
import hashlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import numpy as np

from . import ROOT, preset, read_json, refkit, write_json
from .captions import arrival, draw_caption, render as caption_render
from .palette import Palette, bayer8, grade
from .spec import TAIL_S, scene_render_spec

_ENGINE_HASH = None


def caption_cfg(film):
    """Caption settings of the format, with the film's own overrides ("caption": {"band_alpha": 0.2}) on top.
    The band can only get lighter than the ceiling, never darker."""
    cfg = dict(preset()["caption"])
    cfg.update(film.get("caption") or {})
    cfg["band_alpha"] = min(float(cfg["band_alpha"]), float(preset()["caption"]["band_alpha_max"]))
    return cfg


def engine_hash(archetype=None):
    """Hash of the engine source that can change pixels, plus the one archetype module a scene uses."""
    global _ENGINE_HASH
    if _ENGINE_HASH is None:
        h = hashlib.sha1()
        for name in ("palette.py", "ease.py", "font.py", "canvas.py", "scene.py", "props.py", "sims.py", "craft.py", "render.py", "refkit.py"):
            h.update((ROOT / "scripts" / "psl" / name).read_bytes().replace(b"\r\n", b"\n"))
        pre = json.loads((ROOT / "formats" / "preset.json").read_text(encoding="utf-8"))
        for k in ("review", "budget"):                 # settings that cannot change pixels stay out of the cache key
            pre.pop(k, None)
        h.update(json.dumps(pre, sort_keys=True).encode())
        for f in sorted((ROOT / "assets" / "fonts").glob("*.json")):
            h.update(f.read_bytes())
        _ENGINE_HASH = h.hexdigest()
    if archetype is None:
        return _ENGINE_HASH
    h = hashlib.sha1(_ENGINE_HASH.encode())
    for f in sorted((ROOT / "archetypes").glob("*.py")):
        if f.stem == archetype or f.stem == "bk_" + archetype or f.stem == "__init__":
            h.update(f.read_bytes().replace(b"\r\n", b"\n"))
    arch = sys.modules.get("archetypes")
    if arch is not None and archetype in getattr(arch, "LOCAL", {}):   # a film-local archetype: its file and the helper code it uses
        h.update(arch.local_key(archetype).encode())
    return h.hexdigest()


def scene_key(scene, film):
    payload = {"scene": scene_render_spec(scene), "seed": film.get("seed", 0), "grade": film.get("grade"),
               "fps": 24, "engine": engine_hash(scene["archetype"])}
    extra = {k: scene[k] for k in refkit.SCENE_KEYS if k in scene}
    extra.update({k: film[k] for k in ("palette_preset", "accent") if film.get(k)})
    if extra:
        payload["kit"] = extra
    return hashlib.sha1(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:14]


def _merge_grade(film_grade, scene_grade):
    g = dict(film_grade or {})
    for k, v in (scene_grade or {}).items():
        g[k] = g.get(k, 0) + v
    return g


def render_scene(scene, film, fps=24):
    """-> (frames uint8 [n + tail, H, W], meta). Pure function of its arguments."""
    sys.path.insert(0, str(ROOT))
    from archetypes import build_scene
    pal = Palette()
    sys.path.insert(0, str(ROOT))
    from archetypes import load as _load_archetypes
    scene = refkit.preset_scene(film, scene, _load_archetypes().get(scene["archetype"]))
    scene = dict(scene, _accent=refkit.accent(film))
    sc = build_scene(scene, pal, film.get("seed", 0), fps)
    n = sc.frames
    tail = int(round(TAIL_S * fps))
    g = refkit.preset_grade(film, _merge_grade(film.get("grade"), scene.get("grade")))
    lut = refkit.preset_remap(film, pal)
    if lut is not None:
        _q = pal.quantize
        pal.quantize = lambda rgb, dither=True: lut[_q(rgb, dither)]
    frames = np.zeros((n + tail, sc.H, sc.W), dtype=np.uint8)
    subject, cams, parts = [], [], []
    for f in range(n + tail):
        frames[f] = pal.quantize(grade(sc.render(f), g))
        cams.append([round(float(v), 3) for v in sc.cam])
        if sc.subject_fn is not None:
            x0, y0, x1, y1 = sc.subject_fn(f / fps)
            a, b = sc.project(x0, y0, sc.subject_depth), sc.project(x1, y1, sc.subject_depth)
            subject.append([round(a[0], 1), round(a[1], 1), round(b[0], 1), round(b[1], 1)])
            parts.append([[round(float(v), 1) for v in bx] for bx in sc.subject_boxes(f / fps)])
    asserts = []
    for name, fn, region in sc.asserts:
        worst = None
        for k in range(9):
            t = sc.dur * k / 8
            x0, y0, x1, y1 = fn(t)
            r = region(t) if callable(region) else region
            over = max(r[0] - x0, r[1] - y0, x1 - r[2], y1 - r[3])
            if worst is None or over > worst[0]:
                worst = (round(float(over), 1), round(t, 2))
        asserts.append({"name": name, "outside_px": worst[0], "t": worst[1], "ok": worst[0] <= 0.5})
    # frozen-time frames for the static-layer gate: animation time held, frame counter running. These probe renders
    # write labels for frames 0, 1, 7 and the probe frame at frozen time; the label log keeps the in-order frames.
    log_in_order = {f: list(v) for f, v in sc.text_log.items()}
    layer_in_order = {f: list(v) for f, v in sc.layer_text_log.items()}
    bars_in_order = dict(sc.scale_bar_log)
    frozen = [pal.quantize(grade(sc.render(f, freeze=sc.dur * 0.5), g)) for f in (0, 1, 7)]
    static_diff = int(max((frozen[0] != frozen[1]).sum(), (frozen[0] != frozen[2]).sum()))
    # a frame rendered out of order must equal the one rendered in order
    probe = min(n - 1, 5)
    again = pal.quantize(grade(sc.render(probe), g))
    sc.text_log = log_in_order
    sc.layer_text_log, sc.scale_bar_log = layer_in_order, bars_in_order
    # share of the frame covered by foreground layers (depth above 1), sampled at three moments
    fg = []
    for f in (0, n // 2, n - 1):
        sc.cam = sc.camera_at(f / fps)
        cover = np.zeros((sc.H, sc.W), bool)
        for it in sc.items:
            if it["kind"] == "layer" and it["depth"] > 1.0:
                if it["static"]:
                    arr = it["arr"]
                else:
                    cv = sc.canvas()
                    it["draw"](cv, f / fps)
                    arr = np.array(cv.im)
                iy, ix = sc._maps(it["depth"], it["drift"], f / fps)
                cover |= arr[iy][:, ix][..., 3] > 0
        fg.append(float(cover.mean()))
    meta = sc.describe()
    meta.update(refkit.meta_extras(sc))
    meta["layer_motion"] = refkit.layer_motion(sc)
    meta["foreground_share"] = round(sum(fg) / len(fg), 4)       # mean over start, middle and end
    meta.update({"tail": tail, "subject": subject, "parts": parts, "cams": cams, "asserts": asserts, "static_diff_px": static_diff,
                 "determinism_diff_px": int((again != frames[probe]).sum()),
                 "text_log": {str(f): [[i, list(map(int, b)), t] for i, b, t in v] for f, v in sc.text_log.items() if v and f < n},
                 "layer_text_log": {str(f): [[i, list(map(int, b)), t] for i, b, t in v] for f, v in sc.layer_text_log.items() if v and f < n},
                 "scale_bar_log": {str(f): m for f, m in sc.scale_bar_log.items() if f < n},
                 "time_scale_note": sc.time_scale_note, "grade": g})
    return frames, meta


def _job(args):
    scene, film, path = args
    if film.get("_film_dir"):                          # spawned workers register the film's local archetypes too
        sys.path.insert(0, str(ROOT))
        import archetypes
        archetypes.load_local(film["_film_dir"])
    t0 = time.time()
    frames, meta = render_scene(scene, film)
    meta["render_s"] = round(time.time() - t0, 2)
    tmp = str(path) + ".tmp.npz"
    np.savez_compressed(tmp, frames=frames, meta=np.frombuffer(json.dumps(meta).encode(), dtype=np.uint8))
    os.replace(tmp, path)
    return scene["id"], meta["render_s"]


def load_scene(path):
    z = np.load(path)
    return z["frames"], json.loads(bytes(z["meta"]).decode())


def render_film(film, build_dir, workers=None, log=print):
    """Render every scene whose cache entry is missing. -> {scene id: cache path}, [ids rendered now]."""
    errs = refkit.validate(film)
    if errs:
        raise ValueError("kit options: " + "; ".join(errs))
    cache = Path(build_dir) / "cache"
    cache.mkdir(parents=True, exist_ok=True)
    film_dir = Path(build_dir).resolve().parent
    has_local = (film_dir / "local_archetypes").is_dir()
    if has_local:
        sys.path.insert(0, str(ROOT))
        import archetypes
        archetypes.load_local(film_dir)
    if any(s.get("match") for s in film["scenes"]):
        sys.path.insert(0, str(ROOT))
        from archetypes import build_scene
        film, rep = refkit.resolve_matches(film, build_scene, Palette())
        write_json(Path(build_dir) / "match_cuts.json", {"scenes": rep, "note": "scene id, anchor offset px before, after, subject height share out and in, framing warnings"})
    paths, jobs = {}, []
    for s in film["scenes"]:
        p = cache / f"{s['id']}-{scene_key(s, film)}.npz"
        paths[s["id"]] = p
        if not p.exists():
            jobs.append((s, {**{k: film.get(k) for k in ("seed", "grade", "palette_preset", "accent")},
                             **({"_film_dir": str(film_dir)} if has_local else {})}, p))
    rendered = [j[0]["id"] for j in jobs]
    if jobs:
        workers = workers or max(1, min(len(jobs), (os.cpu_count() or 2) - 1, 6))
        if workers > 1 and len(jobs) > 1:
            import multiprocessing as mp
            with mp.get_context("spawn").Pool(workers) as pool:
                for sid, secs in pool.imap_unordered(_job, jobs):
                    log(f"  rendered {sid} in {secs} s")
        else:
            for j in jobs:
                sid, secs = _job(j)
                log(f"  rendered {sid} in {secs} s")
    for old in cache.glob("*.npz"):                    # keep the cache to what this film can still use (one generation back)
        sid = old.name.rsplit("-", 1)[0]
        if sid in paths and old != paths[sid] and time.time() - old.stat().st_mtime > 6 * 3600:
            old.unlink()
    write_json(Path(build_dir) / "render_log.json", {"rendered": rendered, "reused": [s["id"] for s in film["scenes"] if s["id"] not in rendered],
                                                     "keys": {k: v.name for k, v in paths.items()}})
    return paths, rendered


# ---------- transitions (on index frames) ----------
def transition(kind, a, b, p):
    """Frame between outgoing a and incoming b at progress p (0..1)."""
    H, W = a.shape
    if kind == "dither":
        ramp = np.tile(np.linspace(0, 1, W, dtype=np.float32), (H, 1))
        by = np.tile(bayer8(), (H // 8 + 1, W // 8 + 1))[:H, :W]
        m = (ramp * 0.6 + by * 0.4) < p * 1.02
        return np.where(m, b, a)
    if kind == "iris":
        yy, xx = np.mgrid[0:H, 0:W]
        d = np.sqrt((xx - W / 2) ** 2 + (yy - H * 0.52) ** 2) / (0.5 * np.hypot(W, H))
        by = np.tile(bayer8(), (H // 8 + 1, W // 8 + 1))[:H, :W]
        m = d + (by - 0.5) * 0.06 < p * 1.05
        return np.where(m, b, a)
    if kind == "whip":
        e = p * p * (3 - 2 * p)
        sh = int(round(e * W))
        out = np.empty_like(a)
        if sh < W:
            out[:, :W - sh] = a[:, sh:]
        if sh > 0:
            out[:, W - sh:] = b[:, :sh]
        if 0 < sh < W:                                   # smear: repeat columns around the seam
            k = min(10, sh, W - sh)
            out[:, W - sh - k:W - sh + k:2] = out[:, W - sh - k + 1:W - sh + k:2]
        return out
    return b


TRANSITION_FRAMES = {"cut": 0, "dither": 8, "iris": 9, "whip": 5}


def film_frames(film, tl, paths, captions=True, pal=None):
    """Generator of (frame index, palette-index frame) for the whole film, with transitions and captions."""
    pal = pal or Palette()
    cfg = caption_cfg(film)
    caps = refkit.caption_track(tl, film)
    fps = tl["fps"]
    flash = refkit.flash_settings(film, pal)
    in_place = cfg.get("arrival") == "in_place"
    prev_tail = None
    f_global = 0
    for si, s in enumerate(tl["scenes"]):
        frames, meta = load_scene(paths[s["id"]])
        n = s["frames"]
        kind = s["transition"] if si > 0 else "cut"
        nt = min(TRANSITION_FRAMES[kind], n // 2)
        for f in range(n):
            fr = frames[f]
            if prev_tail is not None and f < nt and kind != "cut" and f < len(prev_tail):
                fr = transition(kind, prev_tail[f], fr, (f + 1) / (nt + 1))
            if flash and si > 0 and kind == "cut" and f < flash[0]:
                keep = [b for _, b, _ in (meta.get("text_log") or {}).get(str(f), [])]
                fr = refkit.flash_frame(fr, pal, flash[1], f, flash[0], refkit.flash_opacity(film), keep)
            if captions:
                t = f_global / fps
                for c in caps:
                    if c["t"] <= t < c["end"]:
                        settled = in_place or c["t"] <= 0.0          # a caption from frame 0 is up at once
                        dy, fade = (0, 1.0) if settled else arrival(round((t - c["t"]) * fps))
                        fr = draw_caption(fr, pal, c["text"], cfg, fade=fade, dy=dy,
                                          hide_numbers=t < c.get("reveal_t", c["t"]) - 1e-6)
                        break
            yield f_global, fr
            f_global += 1
        prev_tail = frames[n:n + meta["tail"]]


def encode(film, tl, paths, out_mp4, audio=None, scale=4, crf=15, log=print):
    """Pipe frames into ffmpeg: nearest-neighbour integer upscale, H.264, optional audio mux."""
    pal = Palette()
    H, W = 480, 270
    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
           "-s", f"{W}x{H}", "-r", str(tl["fps"]), "-i", "-"]
    if audio:
        cmd += ["-i", str(audio)]
    cmd += ["-vf", f"scale={W * scale}:{H * scale}:flags=neighbor", "-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
            "-pix_fmt", "yuv420p", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
            "-movflags", "+faststart"]
    if audio:
        cmd += ["-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-map", "0:v:0", "-map", "1:a:0", "-shortest"]
    cmd += [str(out_mp4)]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = 0
    try:
        for f, fr in film_frames(film, tl, paths, True, pal):
            proc.stdin.write(pal.rgb[fr].tobytes())
            n += 1
    except BrokenPipeError:
        pass
    proc.stdin.close()
    err = proc.stderr.read().decode("utf-8", "replace")
    if proc.wait() != 0:
        raise RuntimeError("ffmpeg failed:\n" + err[-2000:])
    log(f"  encoded {n} frames -> {out_mp4.name}")
    return n
