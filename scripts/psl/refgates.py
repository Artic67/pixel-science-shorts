"""Gates from the reference study (phase 3): G37 to G40 (hard) and W1 to W4 (warnings), plus the ring-step glow
detector shared with scripts/refstudy/glow_rings.py.

They read a Clip: palette-index frames at the 270x480 logical size, with and without captions, scene spans, cuts and
whatever timeline data exists. Clip.from_ctx() builds one from a build (scenes from the cache, timeline, metas);
Clip.from_mp4() builds one from a finished file alone (captions in, timeline data out), so an old cut whose film.json
is gone can still be measured. Each gate returns {"ok", "detail", "severity", ...}; a warning never fails a build.

Thresholds are calibrated in docs/refstudy_phase3.md. Those marked "proposal" there have no reference evidence
behind the exact number."""
import json
import math
import subprocess
from pathlib import Path

import numpy as np

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)

# thresholds (see docs/refstudy_phase3.md)
CAPTION_INK_MIN = 12          # G37: caption ink pixels in the caption rows of frame 0
ALIVE_FRAC = 0.002            # G38: changed-pixel share per 0.1 s, mean over every 1 s window
ALIVE_LAYERS = 2              # G38: declared continuous layers per shot
FREEZE_MAX_S = 0.5            # G38: one declared freeze per film
GLYPH_MIN_OUT_PX = 32         # G39: glyph height at 1080x1920
CONTRAST_MIN = 4.5            # G39
GRID_FIDELITY_MIN = 0.98      # W1
FLASH_SHARE_MIN = 0.60        # W2
FLASH_RISE = 0.10             # W2: luma rise (0..1) of a flash frame over both sides of the cut
GLOW_MAX_STEPS = 6            # W3
CADENCE = (2.0, 3.5)          # W4: caption changes per 10 s


def _r(ok, detail, severity, **kw):
    return dict({"ok": bool(ok) if severity == "hard" else True, "flag": not bool(ok), "detail": detail, "severity": severity}, **kw)


# ------------------------------------------------------------------ clip
class Clip:
    def __init__(self, final, pal, fps, clean=None, spans=None, hard_cuts=None, captions=None, metas=None,
                 film=None, cap_rows=(30, 80), labels=None, mp4=None, duration=None):
        self.final, self.pal, self.fps = final, pal, fps
        self.clean = clean
        self.spans = spans or [("all", 0, len(final))]
        self.hard_cuts = hard_cuts if hard_cuts is not None else []
        self.cuts = [f0 for _, f0, _ in self.spans[1:]]
        self.captions, self.metas, self.film = captions, metas, film or {}
        self.cap_rows = cap_rows
        self.labels = labels            # [(frame, (x0, y0, x1, y1), text)] at logical size, or None
        self.mp4 = mp4
        self.duration = duration or len(final) / fps
        self.luma_lut = pal.rgb.astype(np.float32) @ LUMA / 255.0
        self.skip = {f0 + k for f0 in self.hard_cuts for k in range(3)}   # transition frames (from_ctx: the declared ones)

    def L(self, idx):
        return self.luma_lut[idx]

    @classmethod
    def from_ctx(cls, c, mp4=None):
        from .refkit import caption_track
        spans, f = [], 0
        for s in c.tl["scenes"]:
            spans.append((s["id"], f, f + s["frames"]))
            f += s["frames"]
        hard = [f0 for (sid, f0, _), s in zip(spans[1:], c.tl["scenes"][1:]) if s.get("transition", "cut") == "cut"]
        cfg = c.p["caption"]
        rows = (max(0, cfg["top_y"] - cfg["band_pad_y"]), cfg["top_y"] + cfg["line_pitch"] * cfg.get("max_lines", 2) + cfg["band_pad_y"])
        labels = []
        for sid, f0, f1 in spans:
            meta = c.scenes[sid][1]
            for key in ("text_log", "layer_text_log"):      # annotations, then every text the archetype draws
                for fr, items in (meta.get(key) or {}).items():
                    for nid, box, text in items:
                        labels.append((f0 + int(fr), tuple(box), text, sid))
        clip = cls(c.final, c.pal, c.fps, clean=c.clean, spans=spans, hard_cuts=hard, captions=caption_track(c.tl, c.film),
                   metas={sid: m for sid, (_, m) in c.scenes.items()}, film=c.film, cap_rows=rows, labels=labels, mp4=mp4,
                   duration=c.tl["duration"])
        clip.skip = set(getattr(c, "skip", ()))
        mc = Path(c.dir) / "build" / "match_cuts.json"
        clip.match_report = json.loads(mc.read_text(encoding="utf-8"))["scenes"] if mc.exists() else None
        return clip

    @classmethod
    def from_mp4(cls, mp4, pal, cap_rows=(37, 91), max_s=None):
        """Decode at the logical size (one sample per 4x4 block) and snap each pixel to its nearest palette colour."""
        info = probe(mp4)
        w, h = 270, 480
        cmd = ["ffmpeg", "-v", "error", "-i", str(mp4)] + (["-t", str(max_s)] if max_s else []) + \
              ["-vf", f"scale={w}:{h}:flags=neighbor", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
        raw = subprocess.run(cmd, capture_output=True, check=True).stdout
        rgb = np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3)
        idx = snap(rgb, pal)
        fps = info["fps"]
        cuts = detect_cuts(idx, pal)
        spans, prev = [], 0
        for k, cf in enumerate(cuts + [len(idx)]):
            spans.append((f"shot{k + 1}", prev, cf))
            prev = cf
        clip = cls(idx, pal, fps, clean=None, spans=spans, hard_cuts=list(cuts), captions=None, metas=None,
                   cap_rows=cap_rows, mp4=mp4, duration=len(idx) / fps)
        clip.captions = detect_captions(clip)
        return clip


def probe(mp4):
    p = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                        "-of", "json", str(mp4)], capture_output=True, text=True)
    s = json.loads(p.stdout)["streams"][0]
    n, d = s["r_frame_rate"].split("/")
    return {"width": s["width"], "height": s["height"], "fps": float(n) / float(d)}


_SNAP = {}


def snap(rgb, pal):
    """Nearest palette index for every pixel (caption inks included), through a 64-level colour cube."""
    key = pal.rgb.tobytes()
    if key not in _SNAP:
        g = np.arange(64, dtype=np.int32) * 4 + 2
        grid = np.stack(np.meshgrid(g, g, g, indexing="ij"), -1).reshape(-1, 3)
        P = pal.rgb.astype(np.int32)
        best = np.zeros(len(grid), np.uint8)
        bd = np.full(len(grid), 1 << 30, np.int64)
        for k, c in enumerate(P):
            d = ((grid - c) ** 2).sum(1)
            m = d < bd
            best[m], bd[m] = k, d[m]
        _SNAP[key] = best.reshape(64, 64, 64)
    q = rgb >> 2
    return _SNAP[key][q[..., 0], q[..., 1], q[..., 2]]


def detect_cuts(idx, pal, thresh=0.55):
    """Frames where most of the picture below the caption changes at once (and not again on the next frame)."""
    body = idx[:, 100:]
    ch = (body[1:] != body[:-1]).mean((1, 2))
    out = []
    for f in range(len(ch)):
        if ch[f] > thresh and (f + 1 >= len(ch) or ch[f + 1] < thresh) and (not out or f + 1 - out[-1] > 6):
            out.append(f + 1)
    return out


def detect_captions(clip):
    """[{t, end, text}] from the caption rows: one entry per stable ink pattern (text is a mask hash)."""
    y0, y1 = clip.cap_rows
    inks = list(clip.pal.inks)
    masks = np.isin(clip.final[:, y0:y1], inks)
    caps, cur, start = [], None, 0
    for f in range(len(masks)):
        m = masks[f]
        if cur is None:
            if m.sum() >= CAPTION_INK_MIN:
                cur, start = m, f
            continue
        inter = (m & cur).sum()
        union = (m | cur).sum()
        if m.sum() < CAPTION_INK_MIN or inter / max(1, union) < 0.6:
            if f - start >= 6:
                caps.append({"t": start / clip.fps, "end": f / clip.fps, "text": f"mask{hash(cur.tobytes()) & 0xffffff:x}"})
            cur, start = (m, f) if m.sum() >= CAPTION_INK_MIN else (None, f)
    if cur is not None and len(masks) - start >= 6:
        caps.append({"t": start / clip.fps, "end": len(masks) / clip.fps, "text": f"mask{hash(cur.tobytes()) & 0xffffff:x}"})
    return caps


# ------------------------------------------------------------------ G37 caption from frame 0
def g37_caption_start(clip):
    y0, y1 = clip.cap_rows
    n = int(np.isin(clip.final[0, y0:y1], list(clip.pal.inks)).sum())
    first = min((c["t"] for c in clip.captions), default=None) if clip.captions else None
    return _r(n >= CAPTION_INK_MIN, f"caption ink pixels in frame 0: {n} (need {CAPTION_INK_MIN}); first caption at "
              f"{first if first is None else round(first, 2)} s", "hard", ink_px=n, first_caption_s=first)


# ------------------------------------------------------------------ G38 aliveness
def changed_series(frames, fps, cap_rows=None, lag_s=0.1):
    """Share of pixels that differ from the frame lag_s earlier, captions excluded. -> array (len = frames)."""
    lag = max(1, int(round(lag_s * fps)))
    body = frames if cap_rows is None else np.concatenate([frames[:, :cap_rows[0]], frames[:, cap_rows[1]:]], 1)
    out = np.full(len(frames), np.nan)
    out[lag:] = (body[lag:] != body[:-lag]).mean((1, 2))
    return out


def still_windows(series, fps, cuts=(), freeze=None, frac=ALIVE_FRAC):
    """1 s windows (0.5 s step) whose mean changed share is under frac. Frames next to a cut and frames inside the
    declared freeze are ignored."""
    s = series.copy()
    lag = 3
    for c in cuts:
        s[max(0, c - 1):c + lag] = np.nan
    if freeze:
        a, b = int(freeze["t"] * fps), int((freeze["t"] + freeze["dur"]) * fps) + lag
        s[a:b] = np.nan
    win, low = int(round(fps)), []
    for st in range(0, len(s) - win + 1, max(1, win // 2)):
        seg = s[st:st + win]
        if np.isfinite(seg).sum() < win // 3:
            continue
        v = float(np.nanmean(seg))
        if v < frac:
            low.append((round(st / fps, 1), round(v * 100, 3)))
    return low


def g38_aliveness(clip):
    """Structured motion (phase 4): no stretch of STRUCT_RUN_S or more where every 1 s window has under STRUCT_LEVEL of
    the picture in coherent moving regions (noise, rain streaks and flicker do not count); 2 or more declared
    continuous layers per shot, and every declared kit or particle layer moves when drawn alone. One declared freeze
    of 0.5 s or less is exempt."""
    fz = clip.film.get("freeze")
    bad_freeze = bool(fz) and (not isinstance(fz, dict) or float(fz.get("dur", 0)) > FREEZE_MAX_S)
    frames = clip.clean if clip.clean is not None else clip.final
    skip = 0 if clip.clean is not None else clip.cap_rows[1]
    lum = clip.L(frames)
    ser = structured_series(lum, clip.fps, skip)
    runs, worst = still_runs(ser, clip.fps, clip.cuts, fz if not bad_freeze else None)
    layer_rows, short, dead = [], [], []
    if clip.metas:
        from .refkit import continuous_layers
        for sid, _, _ in clip.spans:
            m = clip.metas.get(sid, {})
            n, names = continuous_layers(m)
            layer_rows.append((sid, n))
            if n < ALIVE_LAYERS:
                short.append((sid, names))
            # a declared kit layer that does not move fails; an archetype system at 0 is switched off by a param
            dead += [(sid, k) for k, v in (m.get("layer_motion") or {}).items() if v <= 0 and k.startswith(("amb_", "particles:amb"))]
    ok = not runs and not short and not dead and not bad_freeze
    det = (f"longest still stretch {worst:.1f} s (structured motion under {STRUCT_LEVEL * 100:g}% in every 1 s window; fail at {STRUCT_RUN_S:g} s)"
           + (f"; still stretches (from s, length s): {runs[:6]}" if runs else "")
           + (f"; continuous layers per shot: {layer_rows} (need {ALIVE_LAYERS})" if layer_rows else "; layers not declared (file only)")
           + (f"; short of layers: {short}" if short else "") + (f"; declared layers that do not move: {dead}" if dead else "")
           + ("; declared freeze over 0.5 s" if bad_freeze else ""))
    return _r(ok, det, "hard", still_runs=runs[:20], layers=layer_rows, dead_layers=dead, longest_still_s=round(worst, 2))


def still_runs(ser, fps, cuts=(), freeze=None):
    """[(start s, length s)] of stretches of STRUCT_RUN_S or more whose 1 s windows (0.5 s step) all sit under
    STRUCT_LEVEL; windows that touch a cut or the declared freeze end a stretch. -> (runs, longest length)."""
    s = ser.copy()
    for c in cuts:
        s[max(0, c - 1):c + 2] = np.inf                  # a cut is motion: it ends a still stretch
    if freeze:
        a, b = int(freeze["t"] * fps), int((freeze["t"] + freeze["dur"]) * fps)
        s[a:b] = np.inf
    win, step = int(round(fps)), max(1, int(round(fps)) // 2)
    starts = list(range(0, len(s) - win + 1, step))
    low = []
    for i in starts:
        seg = s[i:i + win]
        low.append(bool(not np.isinf(seg).any() and np.isfinite(seg).sum() > win // 3 and np.nanmean(seg) < STRUCT_LEVEL))
    runs, cur, best = [], None, 0.0
    for k, (i, lw) in enumerate(zip(starts, low)):
        if lw and cur is None:
            cur = k
        if (not lw or k == len(low) - 1) and cur is not None:
            end = k if not lw else k + 1
            length = (end - cur - 1) * step / fps + win / fps
            best = max(best, length)
            if length >= STRUCT_RUN_S:
                runs.append((round(starts[cur] / fps, 1), round(length, 1)))
            cur = None
    return runs, best


def w5_pixel_change(clip):
    """The phase 3 raw changed-pixel windows, kept as a warning: rain and noise can satisfy it."""
    frames = clip.clean if clip.clean is not None else clip.final
    rows = None if clip.clean is not None else clip.cap_rows
    series = changed_series(frames, clip.fps, rows)
    low = still_windows(series, clip.fps, clip.cuts, clip.film.get("freeze"))
    minwin = _min_window(series, clip.fps, clip.cuts)
    return _r(not low, f"lowest 1 s window {minwin * 100:.3f}% raw changed pixels per 0.1 s (flag under {ALIVE_FRAC * 100:.1f}%)", "warn",
              min_window_pct=round(minwin * 100, 4))


def _min_window(series, fps, cuts):
    s = series.copy()
    for c in cuts:
        s[max(0, c - 1):c + 3] = np.nan
    win = int(round(fps))
    vals = [np.nanmean(s[i:i + win]) for i in range(0, len(s) - win + 1, max(1, win // 2)) if np.isfinite(s[i:i + win]).sum() >= win // 3]
    return float(min(vals)) if vals else float("nan")


# ------------------------------------------------------------------ G38 structured motion (phase 4)
STRUCT_T = 0.04               # luma change (0..1) of a blurred 4x4 cell that counts
STRUCT_LAG_S = 0.25
STRUCT_LEVEL = 0.003          # share of cells in coherent moving regions (calibrated, docs/refstudy_phase4.md)
STRUCT_RUN_S = 5.0            # a still stretch this long fails (calibrated: fails the draft hold of 5.5 s; see docs)


def _blocks(lum, k=4):
    H, W = lum.shape[-2:]
    H2, W2 = H - H % k, W - W % k
    return lum[..., :H2, :W2].reshape(*lum.shape[:-2], H2 // k, k, W2 // k, k).mean((-3, -1))


def _blur3(a):
    p = np.pad(a, [(0, 0)] * (a.ndim - 2) + [(1, 1), (1, 1)], mode="edge")
    return sum(p[..., dy:dy + a.shape[-2], dx:dx + a.shape[-1]] for dy in range(3) for dx in range(3)) / 9.0


def _open2(m):
    """2x2 opening: keeps changed regions at least 2x2 cells (8x8 logical px), drops lines and specks."""
    e = m[..., :-1, :-1] & m[..., 1:, :-1] & m[..., :-1, 1:] & m[..., 1:, 1:]
    out = np.zeros_like(m)
    out[..., :-1, :-1] |= e
    out[..., 1:, :-1] |= e
    out[..., :-1, 1:] |= e
    out[..., 1:, 1:] |= e
    return out


def _dilate1(m):
    out = m.copy()
    out[..., 1:, :] |= m[..., :-1, :]
    out[..., :-1, :] |= m[..., 1:, :]
    out[..., :, 1:] |= m[..., :, :-1]
    out[..., :, :-1] |= m[..., :, 1:]
    return out


def structured_series(lum, fps, skip_rows=0):
    """Share of 4x4 cells (captions excluded) in a changed region of 2x2 cells or more whose change persists into the
    next interval: noise, rain streaks and flicker do not count, moving objects and drifting layers do. -> array."""
    lag = max(1, int(round(STRUCT_LAG_S * fps)))
    b = _blocks(lum[:, skip_rows:])
    if lum.dtype == np.uint8:
        b = b / 255.0
    b = _blur3(b)
    n = len(b)
    out = np.full(n, np.nan)
    if n <= 2 * lag:
        return out
    m = _open2(np.abs(b[lag:] - b[:-lag]) > STRUCT_T)           # m[i]: change from i to i+lag
    pers = m[:-lag] & _dilate1(m[lag:])                         # still changing over the next interval
    out[2 * lag:] = pers.mean((1, 2))
    return out


# ------------------------------------------------------------------ G39 label legibility
def rel_lum(rgb):
    c = np.asarray(rgb, np.float64) / 255.0
    c = np.where(c <= 0.03928, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return c @ np.array([0.2126, 0.7152, 0.0722])


def label_metrics(frame_idx, box, pal, scale_out=4):
    """(glyph height at output px, contrast ratio) of one label: the brightest ink inside the box against the median
    of a ring 2 to 4 px outside it."""
    H, W = frame_idx.shape
    x0, y0, x1, y1 = (int(round(v)) for v in box)
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(W, x1), min(H, y1)
    if x1 - x0 < 2 or y1 - y0 < 2:
        return None, None
    inside = frame_idx[y0:y1, x0:x1]
    lum = rel_lum(pal.rgb[inside])
    ink_hi, ink_lo = float(np.percentile(lum, 95)), float(np.percentile(lum, 5))   # light text or dark text
    ring = np.zeros((H, W), bool)
    ring[max(0, y0 - 4):min(H, y1 + 4), max(0, x0 - 4):min(W, x1 + 4)] = True
    ring[max(0, y0 - 1):min(H, y1 + 1), max(0, x0 - 1):min(W, x1 + 1)] = False
    bg = float(np.median(rel_lum(pal.rgb[frame_idx[ring]]))) if ring.any() else 0.0

    def ratio(a, b):
        return (max(a, b) + 0.05) / (min(a, b) + 0.05)
    return (y1 - y0) * scale_out, max(ratio(ink_hi, bg), ratio(ink_lo, bg))


def ocr_labels(clip, step_s=0.5):
    """Label boxes found by OCR below the caption rows (file mode). Needs rapidocr; returns None without it."""
    try:
        from rapidocr_onnxruntime import RapidOCR
    except Exception:
        try:
            from rapidocr import RapidOCR
        except Exception:
            return None
    eng = RapidOCR()
    out = []
    step = max(1, int(step_s * clip.fps))
    for f in range(0, len(clip.final), step):
        rgb = clip.pal.rgb[clip.final[f]]
        big = np.repeat(np.repeat(rgb, 4, 0), 4, 1)
        res = eng(big)
        if hasattr(res, "boxes"):                      # rapidocr 2+: an output object
            items = [] if res.boxes is None else list(zip(res.boxes, res.txts, res.scores))
        else:
            res = res[0] if isinstance(res, tuple) else res
            items = [(it[0], it[1], it[2]) for it in (res or [])]
        for box_pts, text, score in items:
            if score < 0.6 or len(str(text).strip()) < 2:
                continue
            pts = np.array(box_pts, dtype=float) / 4.0
            x0, y0 = pts.min(0)
            x1, y1 = pts.max(0)
            if y0 < clip.cap_rows[1] + 2:
                continue
            # tighten to the bright glyph rows inside the OCR box
            sub = clip.L(clip.final[f, int(y0):int(math.ceil(y1)), int(x0):int(math.ceil(x1))])
            if sub.size == 0:
                continue
            rows = np.where((sub > sub.mean() + 0.15).any(1))[0]
            if len(rows):
                y0, y1 = int(y0) + rows[0], int(y0) + rows[-1] + 1
            out.append((f, (x0, y0, x1, y1), text, "ocr"))
    return out


def label_safe_area(clip, W, H):
    """(x0, y0, x1, y1) a label box must stay inside on every frame: clear of the frame edge by 2 px (its outline
    included) and below the caption rows."""
    return (2, int(clip.cap_rows[1]), W - 2, H - 2)


def off_safe(box, safe):
    x0, y0, x1, y1 = box
    return x0 < safe[0] or y0 < safe[1] or x1 > safe[2] or y1 > safe[3]


def g39_labels(clip):
    """Every label over its whole time on screen: its box stays inside the safe area on every logged frame, and its
    glyph height and contrast pass at the start, the middle and the end of that time (flash and transition frames
    left out). A label that drifts off the frame during a camera move fails."""
    labels = clip.labels
    source = "text log"
    if labels is None:
        labels = ocr_labels(clip)
        source = "ocr"
    if labels is None:
        return _r(True, "labels not measurable (no text log and no OCR engine)", "hard", skipped=True)
    frames = clip.clean if (clip.clean is not None and source == "text log") else clip.final
    H, W = frames.shape[1:3]
    safe = label_safe_area(clip, W, H)
    seen, bad, rows, outside = {}, [], [], {}
    for f, box, text, sid in labels:
        if f >= len(frames):
            continue
        if source == "text log" and off_safe(box, safe) and (sid, text) not in outside:
            outside[(sid, text)] = (round(f / clip.fps, 2), text[:18], tuple(int(v) for v in box))
        if f not in clip.skip:                          # never judge size or contrast on a flash or transition frame
            seen.setdefault((sid, text), []).append((f, box))
    for (sid, text), occ in seen.items():
        picks = sorted({0, len(occ) // 2, len(occ) - 1})
        worst = None
        for i in picks:                                 # start, middle and end of the label's time on screen
            f, box = occ[i]
            gh, cr = label_metrics(frames[f], box, clip.pal)
            if gh is None:
                continue
            fail = gh < GLYPH_MIN_OUT_PX or cr < CONTRAST_MIN
            if worst is None or (fail and not worst[0]) or (fail == worst[0] and cr < worst[3]):
                worst = (fail, f, gh, cr)
        if worst is None:
            continue
        fail, f, gh, cr = worst
        rows.append((text[:18], gh, round(cr, 1)))
        if fail:
            bad.append((round(f / clip.fps, 2), text[:18], gh, round(cr, 1)))
    out = list(outside.values())
    ok = not bad and not out
    return _r(ok, f"{len(rows)} labels ({source}); glyph >= {GLYPH_MIN_OUT_PX} px at 1080x1920 and contrast >= {CONTRAST_MIN}:1 "
              f"at start, middle and end; box inside {safe} on every frame"
              + (f"; failing (s, text, glyph px, contrast): {bad[:8]}" if bad else "")
              + (f"; outside the safe area (first s, text, box): {out[:6]}" if out else ""), "hard",
              count=len(rows), failing=bad[:30], outside=out[:30])


# ------------------------------------------------------------------ G40 tiled sprites
def repeated_patches(idx, size=8, stride=2, min_colours=4, min_copies=6, skip_rows=(0, 100)):
    """Exact copies of non-flat size x size patches at distinct positions (at least size apart): a hint of tiled
    identical sprites that no declaration covers. Textures repeat too, so this is evidence, not a verdict."""
    H, W = idx.shape
    ys = range(skip_rows[1], H - size, stride)
    xs = range(0, W - size, stride)
    pats, pos = [], []
    for y in ys:
        for x in xs:
            p = idx[y:y + size, x:x + size]
            if len(np.unique(p)) >= min_colours and not _checker(p):
                pats.append(p.tobytes())
                pos.append((x, y))
    groups = {}
    for b, xy in zip(pats, pos):
        groups.setdefault(b, []).append(xy)
    worst = 0
    for b, xy in groups.items():
        if len(xy) < min_copies:
            continue
        keep = []
        for p in xy:
            if all(abs(p[0] - q[0]) >= size or abs(p[1] - q[1]) >= size for q in keep):
                keep.append(p)
        worst = max(worst, len(keep))
    return worst


def _checker(p):
    a = p[::2, ::2]
    b = p[1::2, 1::2]
    return len(np.unique(p)) <= 3 and (a == a.flat[0]).all() and (b == b.flat[0]).all()


def g40_tiles(clip):
    from .refkit import tile_rule_problems
    problems, declared = [], 0
    for sid, (m) in (clip.metas or {}).items():
        groups = m.get("sprite_groups", [])
        declared += len(groups)
        problems += [f"{sid}: {p}" for p in tile_rule_problems(groups)]
    frames = clip.clean if clip.clean is not None else clip.final
    rep = [(sid, repeated_patches(frames[(f0 + f1) // 2])) for sid, f0, f1 in clip.spans]
    hint = [r for r in rep if r[1] >= 6]
    return _r(not problems, f"{declared} declared sprite groups" + (f"; breaking the variation rule: {problems}" if problems else ", all varied")
              + f"; undeclared exact repeats per shot (copies of one 8 px patch, evidence only): {hint or 'none >= 6'}",
              "hard", undeclared=rep)


# ------------------------------------------------------------------ W1 grid fidelity
def grid_fidelity(img, k, tol=0):
    """Share of pixels equal (within tol) to the nearest-neighbour upsample of the k x k block mean."""
    H, W = img.shape[:2]
    H2, W2 = H - H % k, W - W % k
    a = img[:H2, :W2].astype(np.float32)
    if a.ndim == 2:
        a = a[..., None]
    blk = a.reshape(H2 // k, k, W2 // k, k, -1).mean((1, 3))
    up = np.repeat(np.repeat(blk, k, 0), k, 1)
    return float((np.abs(a - up).max(-1) <= tol + 1e-6).mean())


def w1_grid(clip, samples=8):
    rows, bad = [], []
    if clip.mp4:
        n = len(clip.final)
        for f in np.linspace(0, n - 1, samples).astype(int):
            img = _frame_at(clip.mp4, f / clip.fps)
            if img is None:
                continue
            v = grid_fidelity(img, 4, tol=12)
            rows.append(("output", round(f / clip.fps, 1), round(v, 4)))
            if v < GRID_FIDELITY_MIN:
                bad.append(rows[-1])
    for sid, f0, f1 in clip.spans:
        k = int((clip.metas or {}).get(sid, {}).get("grid_px", 1))
        if k > 1:
            frames = clip.clean if clip.clean is not None else clip.final
            v = grid_fidelity(clip.pal.rgb[frames[(f0 + f1) // 2]], k)
            rows.append((sid, f"grid {k}", round(v, 4)))
            if v < GRID_FIDELITY_MIN:
                bad.append(rows[-1])
    return _r(not bad, f"grid fidelity (layer, at, share on grid): {rows} (flag under {GRID_FIDELITY_MIN})", "warn", rows=rows)


def _frame_at(mp4, t):
    p = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(mp4), "-frames:v", "1", "-f", "rawvideo",
                        "-pix_fmt", "rgb24", "-"], capture_output=True)
    if not p.stdout:
        return None
    info = probe(mp4)
    return np.frombuffer(p.stdout, np.uint8).reshape(info["height"], info["width"], 3)


# ------------------------------------------------------------------ W2 flash on hard cuts
def flash_at(clip, cut, frames=3):
    """True when one of the first `frames` frames after the cut is brighter than the incoming shot by FLASH_RISE and
    at least as bright as the outgoing shot."""
    m = clip.L(clip.final[:, clip.cap_rows[1]:]).mean((1, 2))
    if cut < 2 or cut + frames + 3 > len(m):
        return False
    before = m[cut - 2:cut].mean()
    after = m[cut + frames:cut + frames + 3].mean()
    peak = m[cut:cut + frames].max()
    return bool(peak >= after + FLASH_RISE and peak >= before)


def w2_flash(clip):
    hc = clip.hard_cuts
    if not hc:
        return _r(True, "no hard cuts", "warn")
    hits = [c for c in hc if flash_at(clip, c)]
    share = len(hits) / len(hc)
    return _r(share >= FLASH_SHARE_MIN, f"flash on {len(hits)} of {len(hc)} hard cuts ({share:.0%}, want {FLASH_SHARE_MIN:.0%})",
              "warn", share=round(share, 3))


# ------------------------------------------------------------------ W3 glow style (ring-step detector)
def _maxfilter(a, r):
    out = a.copy()
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out = np.maximum(out, np.roll(np.roll(a, dy, 0), dx, 1))
    return out


def sector_spread(lum, cx, cy, rmax):
    """Per annulus, the spread (max - min) of the four quadrant means: near 0 for a round halo."""
    H, W = lum.shape
    y0, y1 = max(0, int(cy - rmax)), min(H, int(cy + rmax + 1))
    x0, x1 = max(0, int(cx - rmax)), min(W, int(cx + rmax + 1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2).astype(int)
    q = (xx >= cx).astype(int) + 2 * (yy >= cy).astype(int)
    sub = lum[y0:y1, x0:x1]
    out = np.full(rmax, np.nan)
    for r in range(1, rmax):
        ring = d == r
        ms = [sub[ring & (q == k)].mean() for k in range(4) if (ring & (q == k)).sum() >= 2]
        if len(ms) == 4:
            out[r] = max(ms) - min(ms)
    return out


def ring_profile(lum, cx, cy, rmax):
    """Trimmed mean luminance (0..1) in 1 px annuli around (cx, cy), r = 0 .. rmax-1."""
    H, W = lum.shape
    y0, y1 = max(0, int(cy - rmax)), min(H, int(cy + rmax + 1))
    x0, x1 = max(0, int(cx - rmax)), min(W, int(cx + rmax + 1))
    yy, xx = np.mgrid[y0:y1, x0:x1]
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2).astype(int)
    sub = lum[y0:y1, x0:x1]
    prof = np.full(rmax, np.nan)
    for r in range(rmax):
        v = np.sort(sub[d == r])
        if len(v) >= 4:
            k = len(v) // 5
            prof[r] = v[k:len(v) - k].mean() if len(v) - 2 * k > 0 else v.mean()
    return prof


def classify_profile(prof, jump=0.022, flat=0.010, min_drop=0.06):
    """Ring analysis of one radial profile. -> dict(kind, steps, radius, smooth_share, drop).
    kind: none (no halo), stepped (2 to 6 hard steps, mostly flat between), smooth (mostly gradual falloff),
    disc (one step), many (more than 6 steps)."""
    p = prof[np.isfinite(prof)]
    if len(p) < 8:
        return {"kind": "none", "steps": 0, "radius": 0, "smooth_share": 0.0, "drop": 0.0}
    peak = p[:3].max()
    core = int(np.argmax(p < peak - 0.04)) if (p < peak - 0.04).any() else len(p)
    bg = float(np.median(p[-5:]))
    drop = float(p[min(core, len(p) - 1)] - bg) if core < len(p) else 0.0
    # end of halo: first radius after which the profile stays within 0.02 of the background
    near = np.abs(p - bg) <= 0.02
    end = len(p)
    for r in range(core, len(p)):
        if near[r:].all():
            end = r
            break
    lo = p[min(core, len(p) - 1)]
    for r in range(core + 1, end):                     # a rise means another object, not the halo
        lo = min(lo, p[r - 1])
        if p[r] > lo + 0.03:
            end = r - 1
            bg = float(lo)
            drop = float(p[min(core, len(p) - 1)] - bg)
            break
    seg = p[max(0, core - 1):end + 1]
    d = -np.diff(seg)
    steps, i, grad = 0, 0, 0
    while i < len(d):
        if d[i] >= jump:
            j = i
            while j + 1 < len(d) and d[j + 1] >= jump:
                j += 1
            run = j - i + 1
            if run <= 2:
                steps += 1
            else:
                grad += run
            i = j + 1
            continue
        if d[i] > flat * 0.4:
            grad += 1
        i += 1
    span = max(1, end - core)
    smooth = grad / span
    if drop < min_drop or end - core < 2:
        kind = "none"
    elif smooth >= 0.5:
        kind = "smooth"
    elif steps > GLOW_MAX_STEPS:
        kind = "many"
    elif steps >= 2:
        kind = "stepped"
    else:
        kind = "disc"
    return {"kind": kind, "steps": int(steps), "radius": int(end), "smooth_share": round(float(smooth), 3), "drop": round(drop, 3)}


def find_glows(lum, rmax=48, max_seeds=6, min_lum=0.6, sep=14, skip_top=0):
    """Halo analysis around the brightest local maxima of a luminance frame (0..1, logical size)."""
    H, W = lum.shape
    work = lum.copy()
    work[:skip_top] = 0
    thr = max(min_lum, float(np.percentile(work, 99.5)))
    mx = _maxfilter(work, 2)
    ys, xs = np.where((work >= thr) & (work >= mx - 1e-6))
    order = np.argsort(-work[ys, xs])
    seeds = []
    for k in order:
        y, x = int(ys[k]), int(xs[k])
        if all((y - a) ** 2 + (x - b) ** 2 >= sep * sep for a, b in seeds):
            seeds.append((y, x))
        if len(seeds) >= 4 * max_seeds:
            break
    out = []
    for y, x in seeds:
        if len(out) >= max_seeds:
            break
        # centre of the bright blob around the seed
        cy, cx = float(y), float(x)
        for _ in range(2):
            y0, y1 = max(0, int(cy) - 12), min(H, int(cy) + 13)
            x0, x1 = max(0, int(cx) - 12), min(W, int(cx) + 13)
            m = work[y0:y1, x0:x1] >= thr - 0.05
            yy, xx = np.nonzero(m)
            cy, cx = y0 + yy.mean(), x0 + xx.mean()
        if any((cy - g["y"]) ** 2 + (cx - g["x"]) ** 2 < max(sep, g["radius"] + 2) ** 2 for g in out):
            continue                                   # inside a halo already measured
        res = classify_profile(ring_profile(lum, cx, cy, rmax))
        if res["kind"] != "none":
            sp = sector_spread(lum, cx, cy, max(4, min(rmax, res["radius"] + 1)))
            spread = float(np.nanmedian(sp[2:res["radius"] + 1])) if np.isfinite(sp[2:res["radius"] + 1]).any() else 1.0
            res["spread"] = round(spread, 3)
            if spread > max(0.05, 0.25 * res["drop"]):
                res["kind"] = "none"                   # not round: scene structure, not a halo
        res.update({"x": round(float(cx), 1), "y": round(float(cy), 1)})
        out.append(res)
    return out


def w3_glow(clip):
    frames = clip.clean if clip.clean is not None else clip.final
    rows, bad = [], []
    for sid, f0, f1 in clip.spans:
        lum = clip.L(frames[(f0 + f1) // 2])
        gl = [g for g in find_glows(lum, skip_top=clip.cap_rows[1]) if g["kind"] != "none"]
        kinds = [f"{g['kind']}:{g['steps']}@{g['radius']}" for g in gl]
        rows.append((sid, kinds))
        if any(g["kind"] in ("smooth", "many") for g in gl):
            bad.append(sid)
    return _r(not bad, f"halos per shot (kind:steps@radius px): {rows}" + (f"; smooth or over {GLOW_MAX_STEPS} steps in {bad}" if bad else "")
              + " (informational: glow style is a style option, not a finding)", "info", rows=rows)


# ------------------------------------------------------------------ W4 caption cadence
def w4_cadence(clip):
    from .refkit import caption_changes_per_10s
    caps = clip.captions or []
    v = caption_changes_per_10s(caps, clip.duration)
    return _r(CADENCE[0] <= v <= CADENCE[1], f"{v:.2f} caption changes per 10 s (guidance {CADENCE[0]} to {CADENCE[1]})", "warn",
              per_10s=round(v, 2))


# ------------------------------------------------------------------ W6 match-cut framing
def w6_match_framing(clip):
    rep = getattr(clip, "match_report", None)
    if not rep:
        return _r(True, "no match cuts", "warn")
    bad = [(r[0], r[4]) for r in rep if len(r) > 4 and r[4]]
    rows = [(r[0], r[1], r[2], r[3] if len(r) > 3 else None) for r in rep]
    return _r(not bad, f"match cuts (scene, anchor offset before, after px, subject height share out/in): {rows}; "
              "want the subject 5 to 60% of frame height" + (f"; framing: {bad}" if bad else ""), "warn")


# ------------------------------------------------------------------ G43 opening motion, G44 coherent-motion floor
# Calibration (docs/refstudy_phase1.md, hook.first_event_s over the reference shorts): median 2.25 s, IQR 0.1 to
# 4.52 s. The opening rule asks for a first event by OPEN_FIRST_S (between the lower quartile and the median, so the
# hook sits in the faster part of the reference spread) and an event in every OPEN_WIN_S window of the first
# OPEN_SPAN_S: 1.5 s is two thirds of the reference median, so no window may wait as long as a median reference hook.
# The event detector is the reference one made local: luma change over 0.1 s (the reference lag) above COH_T in a
# blurred 4x4 cell, kept only in regions of 2x2 cells or more (lines, specks, dither and whole-frame glow pulses fall
# below COH_T or are opened away). An event frame has at least OPEN_EVENT_SHARE of the cells below the captions in
# such regions (about 19 cells, a 17x17 px moving object); the floor is one 2x2-cell region on average (COH_FLOOR).
# Both were checked on sunlight-age phase 4: the hook 0 to 2.75 s reads 0.0 and the range hold 39 to 41 s reads
# under 0.0003, while the scenes a viewer calls moving read 0.002 to 0.9.
COH_T = 0.08
COH_LAG_S = 0.1
OPEN_FIRST_S = 0.5
OPEN_WIN_S = 1.5
OPEN_SPAN_S = 3.0
OPEN_EVENT_SHARE = 0.003
COH_FLOOR = 0.0006
COH_FLOOR_WIN_S = 2.0


def coherent_series(lum, fps, skip_rows=0):
    """Per frame: share of 4x4 cells (rows above skip_rows left out) in a region of 2x2 cells or more whose blurred
    luma changed by more than COH_T over the last 0.1 s. Frame 0 to lag-1 read 0. -> array (len(lum),)."""
    lag = max(1, int(round(COH_LAG_S * fps)))
    lum = np.asarray(lum, np.float32)
    if lum.max() > 1.5:
        lum = lum / 255.0
    b = _blur3(_blocks(lum[:, skip_rows:]))
    out = np.zeros(len(b))
    if len(b) > lag:
        out[lag:] = _open2(np.abs(b[lag:] - b[:-lag]) > COH_T).mean((1, 2))
    return out


def _blank_cuts(ser, fps, cuts, skip=()):
    s = np.asarray(ser, np.float64).copy()
    lag = max(1, int(round(COH_LAG_S * fps)))
    for c in cuts:                                      # a cut is a change of picture, not motion inside it
        s[max(0, c):c + lag + 1] = np.nan
    for f in skip:
        if 0 <= f < len(s):
            s[f] = np.nan
    return s


def opening_problems(ser, fps, cuts=(), skip=()):
    """-> (first event s or None, [(window start s, max share)] of OPEN_WIN_S windows in the first OPEN_SPAN_S with
    no event frame). Windows start every OPEN_WIN_S / 2."""
    s = _blank_cuts(ser, fps, cuts, skip)
    ev = np.where(np.nan_to_num(s, nan=0.0) >= OPEN_EVENT_SHARE)[0]
    first = float(ev[0] / fps) if len(ev) else None
    win, step = int(round(OPEN_WIN_S * fps)), int(round(OPEN_WIN_S * fps / 2))
    bad = []
    for a in range(0, int(round(OPEN_SPAN_S * fps)) - win + 1, step):
        seg = np.nan_to_num(s[a:a + win], nan=0.0)
        if not len(seg) or seg.max() < OPEN_EVENT_SHARE:
            bad.append((round(a / fps, 2), round(float(seg.max()) if len(seg) else 0.0, 5)))
    return first, bad


def floor_windows(ser, fps, cuts=(), skip=()):
    """[(start s, mean share)] of every COH_FLOOR_WIN_S window (0.25 s step) whose mean coherent share sits under
    COH_FLOOR. Cut frames are left out of the mean (a cut alone does not make a held shot move)."""
    s = _blank_cuts(ser, fps, cuts, skip)
    win, step = int(round(COH_FLOOR_WIN_S * fps)), max(1, int(round(0.25 * fps)))
    low = []
    for a in range(0, len(s) - win + 1, step):
        seg = s[a:a + win]
        if np.isfinite(seg).sum() < win // 2:
            continue
        v = float(np.nanmean(seg))
        if v < COH_FLOOR:
            low.append((round(a / fps, 2), round(v, 5)))
    return low


def _coh(clip):
    if getattr(clip, "_coh", None) is None:
        frames = clip.clean if clip.clean is not None else clip.final
        skip = clip.cap_rows[1] if clip.clean is None else 100
        clip._coh = coherent_series(clip.L(frames), clip.fps, skip)
    return clip._coh


def g43_opening(clip):
    """A visible, coherent event by 0.5 s and in every 1.5 s window of the first 3 s (calibrated above)."""
    first, bad = opening_problems(_coh(clip), clip.fps, clip.cuts, clip.skip)
    ok = first is not None and first <= OPEN_FIRST_S + 1e-6 and not bad
    return _r(ok, f"first coherent event at {first if first is None else round(first, 2)} s (limit {OPEN_FIRST_S} s; reference median 2.25 s, "
              f"IQR 0.1 to 4.52 s); {OPEN_WIN_S} s windows of the first {OPEN_SPAN_S:g} s without an event (event: "
              f"{OPEN_EVENT_SHARE * 100:g}% of cells in coherent motion): {bad if bad else 'none'}", "hard",
              first_event_s=first, empty_windows=bad)


def g44_floor(clip):
    """No 2 s window anywhere below the coherent-motion floor."""
    low = floor_windows(_coh(clip), clip.fps, clip.cuts, clip.skip)
    s = _blank_cuts(_coh(clip), clip.fps, clip.cuts, clip.skip)
    win = int(round(COH_FLOOR_WIN_S * clip.fps))
    means = [float(np.nanmean(s[a:a + win])) for a in range(0, len(s) - win + 1, 6) if np.isfinite(s[a:a + win]).sum() >= win // 2]
    return _r(not low, f"lowest {COH_FLOOR_WIN_S:g} s window mean coherent share {min(means) if means else float('nan'):.5f} "
              f"(floor {COH_FLOOR})" + (f"; low windows (start s, share): {low[:8]}" if low else ""), "hard", low=low[:30])


# ------------------------------------------------------------------ G45 caption length against the scale bar
LEN_UNITS = {"KM": 1e3, "KILOMETRES": 1e3, "M": 1.0, "METRES": 1.0, "CM": 1e-2, "CENTIMETRES": 1e-2, "MM": 1e-3,
             "MILLIMETRES": 1e-3, "NM": 1e-9, "NANOMETRES": 1e-9}
_LEN_RE = None


def length_in(text):
    """Metres named by a caption or label ('SUN: *695,700 KM* ...' -> 6.957e8), or None."""
    import re
    global _LEN_RE
    if _LEN_RE is None:
        _LEN_RE = re.compile(r"(\d[\d,]*(?:\.\d+)?)\s*(" + "|".join(sorted(LEN_UNITS, key=len, reverse=True)) + r")\b")
    m = _LEN_RE.search(text.replace("*", "").upper())
    return float(m.group(1).replace(",", "")) * LEN_UNITS[m.group(2)] if m else None


def caption_scale_problems(captions, bars, fps, max_ratio=10.0):
    """captions: [(t0, t1, text)]; bars: {frame: metres of the scale bar on screen}. A caption that names a length may
    not be on screen while a scale bar more than max_ratio larger or smaller is. -> [(t, caption, bar metres)]."""
    out = []
    for t0, t1, text in captions:
        L = length_in(text)
        if L is None:
            continue
        for f in range(int(math.ceil(t0 * fps)), int(math.floor(t1 * fps))):
            m = bars.get(f)
            if m and max(L / m, m / L) > max_ratio:
                out.append((round(f / fps, 2), text.replace("*", "")[:34], m))
                break
    return out


def g45_caption_scale(clip):
    bars = {}
    for sid, f0, _ in clip.spans:
        for fr, m in ((clip.metas or {}).get(sid, {}).get("scale_bar_log") or {}).items():
            bars[f0 + int(fr)] = float(m)
    caps = [(c["t"], c["end"], c["text"]) for c in (clip.captions or []) if "t" in c and "end" in c]
    bad = caption_scale_problems(caps, bars, clip.fps)
    return _r(not bad, f"captions naming a length checked against {len(bars)} frames with a scale bar (limit 10x apart)"
              + (f"; mismatched (s, caption, bar m): {bad[:6]}" if bad else ""), "hard", mismatched=bad[:20])


# ------------------------------------------------------------------ run
def run(clip, scale_gate=None):
    """All phase 3 gates. G41 (scale consistency against scale.json) is the existing scale_measure gate; when a
    result for it is passed in, it is reported under its new number too."""
    out = {
        "G37_caption_start": g37_caption_start(clip),
        "G38_aliveness": g38_aliveness(clip),
        "W5_pixel_change": w5_pixel_change(clip),
        "G39_label_legibility": g39_labels(clip),
        "G40_tiled_sprites": g40_tiles(clip),
        "W1_grid_fidelity": w1_grid(clip),
        "W2_cut_flash": w2_flash(clip),
        "W3_glow_style": w3_glow(clip),
        "W4_caption_cadence": w4_cadence(clip),
        "W6_match_framing": w6_match_framing(clip),
        "G43_opening_motion": g43_opening(clip),
        "G44_coherent_floor": g44_floor(clip),
        "G45_caption_scale": g45_caption_scale(clip),
    }
    if clip.metas:
        from .scalegate import g42
        out["G42_scale"] = g42(clip.metas, clip.film)
    if scale_gate is not None:
        out["G41_scale_consistency"] = dict(scale_gate, severity="hard", note="existing scale_measure gate, kept")
    return out


def run_ctx(c, mp4):
    gates = run(Clip.from_ctx(c, mp4))
    return gates
