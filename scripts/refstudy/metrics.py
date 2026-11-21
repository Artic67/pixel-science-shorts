"""Per-video visual metrics for reference study (phase 1).

Usage: python -P metrics.py --videos DIR --out DIR [--meta DIR] [--workers N] [--files a.mp4 b.mp4]

Writes one json per video into OUT/per_video/<stem>.json, cached by the file's sha1 so reruns resume.
Picture metrics use a normalised decode (540x960, area scaling, 30 fps by timestamp); animation-step and
pixel-grid metrics use native frames. Everything here is generic measurement; nothing is creator specific.
"""
import argparse, hashlib, json, os, subprocess, sys, time, math
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import cv2

W, H, FPS = 540, 960, 30
SMALL = (240, 135)  # (h, w) for flow
VERSION = 4


# ---------------------------------------------------------------- io
def sha1(p, bs=1 << 20):
    h = hashlib.sha1()
    with open(p, "rb") as f:
        while True:
            b = f.read(bs)
            if not b:
                break
            h.update(b)
    return h.hexdigest()


def probe(p):
    out = subprocess.run(["ffprobe", "-v", "error", "-print_format", "json", "-show_streams", "-show_format", str(p)],
                         capture_output=True, text=True).stdout
    d = json.loads(out)
    v = next(s for s in d["streams"] if s["codec_type"] == "video")
    n, _, de = v.get("avg_frame_rate", "30/1").partition("/")
    fps = float(n) / float(de or 1)
    return dict(width=int(v["width"]), height=int(v["height"]), fps=fps,
                duration=float(d["format"]["duration"]),
                has_audio=any(s["codec_type"] == "audio" for s in d["streams"]))


def frames(p, w, h, fps=None, gray=False, ss=None, n=None):
    vf = ([f"fps={fps}"] if fps else []) + [f"scale={w}:{h}:flags=area"]
    cmd = ["ffmpeg", "-v", "error"] + (["-ss", str(ss)] if ss is not None else []) + ["-i", str(p)]
    if n:
        cmd += ["-frames:v", str(n)]
    cmd += ["-vf", ",".join(vf), "-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-"]
    ch = 1 if gray else 3
    size = w * h * ch
    pr = subprocess.Popen(cmd, stdout=subprocess.PIPE, bufsize=size * 4)
    try:
        while True:
            b = pr.stdout.read(size)
            if len(b) < size:
                break
            a = np.frombuffer(b, np.uint8)
            yield a.reshape(h, w) if gray else a.reshape(h, w, 3)
    finally:
        pr.stdout.close()
        pr.wait()


def native_frame(p, t, w, h):
    cmd = ["ffmpeg", "-v", "error", "-ss", f"{t:.3f}", "-i", str(p), "-frames:v", "1",
           "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    b = subprocess.run(cmd, capture_output=True).stdout
    if len(b) < w * h * 3:
        return None
    return np.frombuffer(b[: w * h * 3], np.uint8).reshape(h, w, 3)


# ---------------------------------------------------------------- helpers
def pct(a, q):
    return float(np.percentile(a, q)) if len(a) else None


def runs(mask):
    """list of (start, end_exclusive) for True runs"""
    m = np.concatenate([[0], np.asarray(mask, np.int8), [0]])
    d = np.diff(m)
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


def content_score(a, b):
    ha = cv2.cvtColor(a, cv2.COLOR_RGB2HSV).astype(np.int16)
    hb = cv2.cvtColor(b, cv2.COLOR_RGB2HSV).astype(np.int16)
    dh = np.abs(ha[..., 0] - hb[..., 0])
    dh = np.minimum(dh, 180 - dh) * (255 / 90)
    return float((dh.mean() + np.abs(ha[..., 1] - hb[..., 1]).mean() + np.abs(ha[..., 2] - hb[..., 2]).mean()) / 3)


def similarity_fit(flow):
    """fit u = a + s*x, v = b + s*y (x,y centred, in px of flow grid). returns tx, ty, s"""
    h, w = flow.shape[:2]
    ys, xs = np.mgrid[0:h:4, 0:w:4]
    u = flow[ys, xs, 0].ravel(); v = flow[ys, xs, 1].ravel()
    x = (xs - w / 2).ravel(); y = (ys - h / 2).ravel()
    A = np.zeros((2 * len(x), 3)); A[: len(x), 0] = 1; A[len(x):, 1] = 1
    A[: len(x), 2] = x; A[len(x):, 2] = y
    sol, *_ = np.linalg.lstsq(A, np.concatenate([u, v]), rcond=None)
    return sol


def ssim(a, b):
    a = a.astype(np.float64); b = b.astype(np.float64)
    C1, C2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    mu_a = cv2.GaussianBlur(a, (7, 7), 1.5); mu_b = cv2.GaussianBlur(b, (7, 7), 1.5)
    saa = cv2.GaussianBlur(a * a, (7, 7), 1.5) - mu_a ** 2
    sbb = cv2.GaussianBlur(b * b, (7, 7), 1.5) - mu_b ** 2
    sab = cv2.GaussianBlur(a * b, (7, 7), 1.5) - mu_a * mu_b
    m = ((2 * mu_a * mu_b + C1) * (2 * sab + C2)) / ((mu_a ** 2 + mu_b ** 2 + C1) * (saa + sbb + C2))
    return float(m.mean())


# ---------------------------------------------------------------- pass 1: normalised 30 fps
def pass_normalised(p, out_hook):
    grays, small, cscore = [], [], []
    colour_frames = []  # 1 per second, 540x960 rgb
    prev = None
    lum_thirds, vign, glow, outline, sat, warmcool, distinct, hist8, lo_hi = [], [], [], [], [], [], [], [], []
    for i, f in enumerate(frames(p, W, H, fps=FPS)):
        g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
        grays.append(cv2.resize(g, (270, 480), interpolation=cv2.INTER_AREA))
        small.append(cv2.resize(g, (SMALL[1], SMALL[0]), interpolation=cv2.INTER_AREA))
        sm = cv2.resize(f, (135, 240), interpolation=cv2.INTER_AREA)
        cscore.append(content_score(prev, sm) if prev is not None else 0.0)
        prev = sm
        if i == 15 and out_hook:
            cv2.imwrite(str(out_hook), cv2.cvtColor(f, cv2.COLOR_RGB2BGR))
        if i % FPS == 0:
            colour_frames.append(cv2.resize(f, (270, 480), interpolation=cv2.INTER_AREA))
            st = frame_light_colour(f)
            lum_thirds.append(st["thirds"]); vign.append(st["vignette"]); glow.append(st["glow"])
            outline.append(st["outline"]); sat.append(st["sat"]); warmcool.append(st["warm_cool"])
            distinct.append(st["distinct"]); hist8.append(st["hist8"]); lo_hi.append(st["lo_hi"])
    light = dict(
        lum_top=float(np.mean([t[0] for t in lum_thirds])), lum_mid=float(np.mean([t[1] for t in lum_thirds])),
        lum_bot=float(np.mean([t[2] for t in lum_thirds])),
        vignette=float(np.median(vign)), glow=float(np.median(glow)), outline_share=float(np.median(outline)),
        shadow_p2=float(np.median([x[0] for x in lo_hi])), highlight_p98=float(np.median([x[1] for x in lo_hi])),
        value_range=float(np.median([x[1] - x[0] for x in lo_hi])),
    )
    colour = dict(
        mean_saturation=float(np.mean(sat)),
        warm_cool_ratio=float(np.median([w for w in warmcool if np.isfinite(w)] or [np.nan])),
        distinct_colours_per_frame=float(np.median(distinct)),
        lum_hist8=[float(x) for x in np.mean(hist8, axis=0)],
    )
    return np.array(grays), np.array(small), np.array(cscore), colour_frames, light, colour


def frame_light_colour(f):
    hsv = cv2.cvtColor(f, cv2.COLOR_RGB2HSV)
    L = cv2.cvtColor(f, cv2.COLOR_RGB2LAB)[..., 0].astype(np.float32) / 255.0
    h, w = L.shape
    thirds = [float(L[: h // 3].mean()), float(L[h // 3: 2 * h // 3].mean()), float(L[2 * h // 3:].mean())]
    centre = L[h // 4: 3 * h // 4, w // 4: 3 * w // 4].mean()
    ch, cw = int(h * 0.15), int(w * 0.15)
    corners = np.mean([L[:ch, :cw].mean(), L[:ch, -cw:].mean(), L[-ch:, :cw].mean(), L[-ch:, -cw:].mean()])
    vignette = float(1 - corners / centre) if centre > 1e-3 else 0.0
    # glow: luminance falloff around bright pixels (ring 1-6 px minus ring 6-12 px), at 540 wide
    bright = (L > 0.85).astype(np.uint8)
    glow = 0.0
    if 0.0005 < bright.mean() < 0.4:
        d6 = cv2.dilate(bright, np.ones((13, 13), np.uint8)); d12 = cv2.dilate(bright, np.ones((25, 25), np.uint8))
        r1 = (d6 > 0) & (bright == 0); r2 = (d12 > 0) & (d6 == 0)
        if r1.sum() > 50 and r2.sum() > 50:
            glow = float(L[r1].mean() - L[r2].mean())
    # outline: thin dark lines (dark pixel with brighter pixels 2 px away on both sides, h or v)
    g = (L * 255).astype(np.int16)
    edges = cv2.Canny(g.astype(np.uint8), 40, 120) > 0
    dark = g < 60
    hz = dark & (np.roll(g, 2, 1) > g + 50) & (np.roll(g, -2, 1) > g + 50)
    vt = dark & (np.roll(g, 2, 0) > g + 50) & (np.roll(g, -2, 0) > g + 50)
    thin = (hz | vt)
    outline = float(thin.sum() / max(edges.sum(), 1))
    s = hsv[..., 1].astype(np.float32) / 255
    hue = hsv[..., 0].astype(np.float32) * 2
    col = s > 0.2
    warm = col & ((hue < 70) | (hue >= 300)); cool = col & (hue >= 170) & (hue < 280)
    wc = float(warm.sum() / cool.sum()) if cool.sum() > 100 else float("nan")
    q = (f[::2, ::2] >> 4).astype(np.int32)
    code = (q[..., 0] << 8) | (q[..., 1] << 4) | q[..., 2]
    cnt = np.bincount(code.ravel(), minlength=4096)
    distinct = int((cnt >= max(1, int(0.0005 * code.size))).sum())
    hist8 = np.histogram(L, bins=8, range=(0, 1))[0] / L.size
    return dict(thirds=thirds, vignette=vignette, glow=glow, outline=outline, sat=float(s.mean()), warm_cool=wc,
                distinct=distinct, hist8=hist8, lo_hi=(float(np.percentile(L, 2)), float(np.percentile(L, 98))))


# ---------------------------------------------------------------- cuts, events, motion
def detect_cuts(cs, min_len=12):
    """adaptive content detector (PySceneDetect AdaptiveDetector style): score / mean of +-2 neighbours"""
    cuts = []
    n = len(cs)
    for i in range(1, n):
        nb = [cs[j] for j in range(max(1, i - 2), min(n, i + 3)) if j != i]
        avg = np.mean(nb) if nb else 0
        ratio = cs[i] / (avg + 1e-6)
        if cs[i] > 18 and ratio > 3.0 and (not cuts or i - cuts[-1] >= min_len):
            cuts.append(i)
    return cuts


def events_and_holds(grays, cuts):
    n = len(grays)
    lag = 3  # 0.1 s
    frac = np.zeros(n)
    for i in range(lag, n):
        d = cv2.absdiff(grays[i], grays[i - lag])
        frac[i] = (d > 12).mean()
    ev_frame = frac >= 0.03
    for c in cuts:
        ev_frame[c: c + 1] = True
    onsets = [s for s, e in runs(ev_frame)]
    merged = []
    for s in onsets:
        if not merged or s - merged[-1] > 6:
            merged.append(s)
    onsets_t = np.array(merged) / FPS
    dur = n / FPS
    edges = np.concatenate([[0.0], onsets_t, [dur]])
    gaps = np.diff(edges)
    win = [int(((onsets_t >= a) & (onsets_t < a + 10)).sum()) for a in np.arange(0, dur - 5, 10)]
    still = frac < 0.002
    held = sum(e - s for s, e in runs(still) if (e - s) / FPS > 2.5)
    return dict(
        first_event_s=float(onsets_t[onsets_t > 0.05][0]) if (onsets_t > 0.05).any() else None,
        events_per_10s_median=float(np.median(win)) if win else None,
        events_per_10s_min=int(min(win)) if win else None,
        events_total=int(len(onsets_t)),
        longest_event_gap_s=float(gaps.max()),
        hold_share_over_2_5s=float(held / n),
        changed_frac_median=float(np.median(frac)),
    ), frac


def camera_motion(small, cuts):
    n = len(small)
    cutset = set(cuts)
    h, w = small[0].shape
    rows = []
    for i in range(1, n):
        if i in cutset:
            continue
        fl = cv2.calcOpticalFlowFarneback(small[i - 1], small[i], None, 0.5, 3, 15, 3, 5, 1.2, 0)
        tx, ty, s = similarity_fit(fl)
        mag = np.abs(fl[..., 0])
        bands = [float(mag[: h // 3].mean()), float(mag[h // 3: 2 * h // 3].mean()), float(mag[2 * h // 3:].mean())]
        rows.append((tx, ty, s, *bands))
    if not rows:
        return {}
    r = np.array(rows)
    tnorm = np.hypot(r[:, 0], r[:, 1]) / h          # frame heights per frame
    zoom = np.abs(r[:, 2]) * (h / 2) / h            # edge displacement in frame heights per frame
    is_zoom = zoom > 0.0008
    is_pan = (~is_zoom) & (tnorm > 0.0015)
    bands = r[:, 3:6]
    moving = bands.max(1) > 0.15
    ratio = bands[moving].max(1) / np.maximum(bands[moving].min(1), 0.05) if moving.any() else np.array([1.0])
    pan_frames = is_pan & moving
    pratio = bands[pan_frames].max(1) / np.maximum(bands[pan_frames].min(1), 0.05) if pan_frames.any() else np.array([np.nan])
    return dict(pan_share=float(is_pan.mean()), zoom_share=float(is_zoom.mean()),
                static_share=float((~is_pan & ~is_zoom).mean()),
                band_motion_top=float(bands[:, 0].mean()), band_motion_mid=float(bands[:, 1].mean()),
                band_motion_bot=float(bands[:, 2].mean()),
                parallax_ratio_moving=float(np.median(ratio)),
                parallax_ratio_pan=float(np.nanmedian(pratio)) if pan_frames.any() else None)


def easing_signature(frac, cuts):
    """proxy: shape of the changed-pixel curve inside motion segments >= 0.5 s"""
    labels = []
    cutset = set(cuts)
    moving = frac > 0.004
    for s, e in runs(moving):
        if e - s < 15 or any(c in cutset for c in range(s, e)):
            continue
        seg = frac[s:e]
        k = len(seg) // 3
        a, b, c = seg[:k].mean(), seg[k:2 * k].mean(), seg[2 * k:].mean()
        if b > 1.25 * a and b > 1.25 * c:
            labels.append("ease_in_out")
        elif a > 1.25 * c:
            labels.append("ease_out")
        elif c > 1.25 * a:
            labels.append("ease_in")
        else:
            labels.append("linear")
    tot = max(len(labels), 1)
    return {f"easing_{k}": labels.count(k) / tot for k in ("ease_in_out", "ease_out", "ease_in", "linear")} | {"easing_segments": len(labels)}


# ---------------------------------------------------------------- native: animation steps, grid, dither
def native_animation(p, info):
    w = 270; h = int(round(info["height"] * w / info["width"]))
    prev = None
    same = []
    for f in frames(p, w, h, gray=True):
        if prev is not None:
            same.append(cv2.absdiff(f, prev).mean() < 0.35)
        prev = f
    same = np.array(same)
    unique_frac = float(1 - same.mean()) if len(same) else None
    # step: in moving stretches, typical run length of held frames + 1
    lens = []
    i = 0
    change = ~same
    # run lengths of identical frames between changes, only where change density is high (moving stretches)
    idx = np.where(change)[0]
    if len(idx) > 2:
        d = np.diff(idx)
        d = d[d <= 6]
        lens = d
    step = float(np.median(lens)) if len(lens) else None
    return dict(native_fps=info["fps"], unique_frame_frac=unique_frac,
                animation_step=step, animation_fps=float(info["fps"] / step) if step else None)


def grid_period(gray):
    g = gray.astype(np.float32)
    best = (0, 0.0)
    scores = {}
    for axis in (1, 0):
        d = np.abs(np.diff(g, axis=axis))
        prof = d.sum(axis=1 - axis)
        prof = prof - prof.mean()
        if prof.std() < 1e-6:
            continue
        ac = np.correlate(prof, prof, "full")[len(prof) - 1:]
        ac = ac / ac[0]
        for per in range(2, min(25, len(ac))):
            scores.setdefault(per, []).append(float(ac[per]))
    if not scores:
        return None, 0.0
    sc = {p: np.mean(v) for p, v in scores.items()}
    # a true grid shows peaks at per and its multiples above neighbours
    cand = []
    for per, v in sc.items():
        nb = [sc.get(per - 1, 0), sc.get(per + 1, 0)]
        cand.append((v - max(nb), per))
    cand.sort(reverse=True)
    prom, per = cand[0]
    return per, float(prom)


def native_style(p, info):
    w, h = info["width"], info["height"]
    ts = np.linspace(info["duration"] * 0.08, info["duration"] * 0.92, 8)
    pers, proms, dith, band, aa, flatness = [], [], [], [], [], []
    for t in ts:
        f = native_frame(p, t, w, h)
        if f is None:
            continue
        g = cv2.cvtColor(f, cv2.COLOR_RGB2GRAY)
        per, prom = grid_period(g)
        pers.append(per); proms.append(prom)
        # dither / banding / smooth in the top 30% (sky proxy), at native res
        sky = g[: int(h * 0.3)].astype(np.int16)
        blur = cv2.blur(sky, (9, 9))
        hp = sky - blur
        flat = np.abs(cv2.Sobel(blur.astype(np.float32), cv2.CV_32F, 0, 1, ksize=3)) < 6
        a = sky[:-1:2, :-1:2]; b = sky[:-1:2, 1::2]; c = sky[1::2, :-1:2]; d = sky[1::2, 1::2]
        checker = (np.abs(a - d) < 4) & (np.abs(b - c) < 4) & (np.abs(a - b) > 6)
        dith.append(float(checker.mean()))
        lv = np.unique(blur[flat][::7]) if flat.any() else np.array([])
        band.append(len(lv))
        # anti-aliasing: share of intermediate values on strong edges
        e = cv2.Canny(g, 60, 150) > 0
        ed = cv2.dilate(e.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0
        loc_min = cv2.erode(g, np.ones((5, 5), np.uint8)).astype(np.int16)
        loc_max = cv2.dilate(g, np.ones((5, 5), np.uint8)).astype(np.int16)
        span = loc_max - loc_min
        mid = (g.astype(np.int16) - loc_min > 0.2 * span) & (loc_max - g.astype(np.int16) > 0.2 * span) & (span > 40)
        aa.append(float((mid & ed).sum() / max(ed.sum(), 1)))
        flatness.append(float((np.abs(hp) < 2).mean()))
    proms = np.array(proms)
    good = proms > 0.08
    if good.sum() >= 3:
        vals, cnts = np.unique([pp for pp, gd in zip(pers, good) if gd], return_counts=True)
        gp = int(vals[np.argmax(cnts)])
        grid = dict(grid_native_px=gp, grid_logical_width=int(round(w / gp)), grid_strength=float(np.median(proms)))
    else:
        grid = dict(grid_native_px=None, grid_logical_width=None, grid_strength=float(np.median(proms)) if len(proms) else 0.0)
    grid["grid_low_confidence"] = bool(w < 700)
    aa_m = float(np.median(aa)); fl_m = float(np.median(flatness)); dm = float(np.median(dith))
    # style class heuristic
    scores = {
        "pixel": (1.0 if grid["grid_native_px"] else 0.0) * 0.6 + max(0, 0.35 - aa_m) + (0.2 if dm > 0.02 else 0),
        "flat_vector": max(0, fl_m - 0.55) * 1.5 + max(0, aa_m - 0.2) * 0.8,
        "3d": max(0, 0.6 - fl_m) * 1.5 + max(0, aa_m - 0.25),
    }
    srt = sorted(scores.items(), key=lambda kv: -kv[1])
    top, second = srt[0], srt[1]
    conf = float(min(1.0, (top[1] - second[1]) / (top[1] + 1e-6)))
    cls = top[0] if conf >= 0.25 else "hybrid"
    if grid["grid_low_confidence"]:
        conf *= 0.6
    return grid | dict(style_class=cls, style_confidence=round(conf, 3), style_scores={k: round(v, 3) for k, v in scores.items()},
                       antialias_share=aa_m, flat_share=fl_m, dither_checker_share=dm,
                       sky_levels=float(np.median(band)) if band else None,
                       sky_render=("dither" if dm > 0.02 else ("banded" if band and np.median(band) <= 12 else "smooth")))


# ---------------------------------------------------------------- colour palette
def palette(colour_frames, cuts, n_frames):
    from sklearn.cluster import KMeans
    px = np.concatenate([cv2.cvtColor(f, cv2.COLOR_RGB2LAB).reshape(-1, 3)[::23] for f in colour_frames]).astype(np.float32)
    km = KMeans(16, n_init=3, random_state=0).fit(px[:: max(1, len(px) // 40000)])
    cen = km.cluster_centers_
    share = np.bincount(km.predict(px), minlength=16) / len(px)
    order = np.argsort(-share)
    pal = [[round(float(c[0] * 100 / 255), 1), round(float(c[1] - 128), 1), round(float(c[2] - 128), 1), round(float(s), 4)]
           for c, s in zip(cen[order], share[order])]
    # drift between shots: Hellinger distance of palette-share histograms between consecutive shots
    bounds = [0] + list(cuts) + [n_frames]
    shot_of = lambda sec: np.searchsorted(bounds, sec * FPS, side="right") - 1
    hists = {}
    for sec, f in enumerate(colour_frames):
        lab = cv2.cvtColor(f, cv2.COLOR_RGB2LAB).reshape(-1, 3)[::7].astype(np.float32)
        hst = np.bincount(km.predict(lab), minlength=16).astype(float)
        hists.setdefault(shot_of(sec), []).append(hst)
    keys = sorted(hists)
    H_ = [np.sum(hists[k], axis=0) / np.sum(hists[k]) for k in keys]
    drift = [float(np.sqrt(0.5 * np.sum((np.sqrt(a) - np.sqrt(b)) ** 2))) for a, b in zip(H_, H_[1:])]
    chroma = np.hypot(cen[:, 1] - 128, cen[:, 2] - 128)
    return dict(palette_lab16=pal, palette_chroma_mean=float(np.sum(chroma[order] * share[order])),
                palette_drift_median=float(np.median(drift)) if drift else 0.0,
                palette_drift_max=float(max(drift)) if drift else 0.0)


# ---------------------------------------------------------------- OCR
_OCR = None


def ocr_engine():
    global _OCR
    if _OCR is None:
        import logging
        logging.disable(logging.WARNING)
        from rapidocr import RapidOCR
        n = int(os.environ.get("REFSTUDY_OCR_THREADS", "2"))
        try:
            _OCR = RapidOCR(params={"EngineConfig.onnxruntime.intra_op_num_threads": n,
                                    "EngineConfig.onnxruntime.inter_op_num_threads": 1})
        except Exception:
            _OCR = RapidOCR()
    return _OCR


def text_metrics(p, info, cuts):
    eng = ocr_engine()
    # one decode pass at 4 fps; OCR at 0.25 s for the first 3 s, then 1 per second
    want = set([round(x, 2) for x in np.arange(0, 3, 0.25)] + [float(x) for x in np.arange(3, info["duration"] - 0.2, 1.0)])
    samples = []
    last_small = None; last_r = None
    for i, f in enumerate(frames(p, W, H, fps=4)):
        t = round(i / 4, 2)
        if t not in want:
            continue
        sm = cv2.resize(cv2.cvtColor(f, cv2.COLOR_RGB2GRAY), (135, 240), interpolation=cv2.INTER_AREA)
        if last_small is not None and cv2.absdiff(sm, last_small).mean() < 0.6:
            r = last_r  # frame unchanged: reuse the previous OCR result
        else:
            r = eng(cv2.cvtColor(f, cv2.COLOR_RGB2BGR))
        last_small, last_r = sm, r
        boxes = [] if r.boxes is None else r.boxes
        txts = [] if r.txts is None else list(r.txts)
        scores = [] if r.scores is None else list(r.scores)
        items = [(b, t_, s) for b, t_, s in zip(boxes, txts, scores) if s >= 0.6 and len(t_.strip()) >= 2]
        area = 0.0; ys = []; heights = []
        for b, t_, s in items:
            x0, y0 = b[:, 0].min(), b[:, 1].min(); x1, y1 = b[:, 0].max(), b[:, 1].max()
            a = (x1 - x0) * (y1 - y0); area += a; ys.append(((y0 + y1) / 2, a)); heights.append(y1 - y0)
        samples.append(dict(t=t, text=" ".join(t_ for _, t_, _ in items), area=area / (W * H), ys=ys,
                            heights=heights, boxes=[b.tolist() for b, _, _ in items], frame=f if items else None))
    has = [s for s in samples if s["text"]]
    first_text = min((s["t"] for s in has), default=None)
    per_sec = [s for s in samples if s["t"] >= 3 or s["t"] == 0]
    tot_a = sum(a for s in has for _, a in s["ys"]) or 1
    pos = {"top": 0.0, "middle": 0.0, "bottom": 0.0}
    for s in has:
        for y, a in s["ys"]:
            pos["top" if y < H / 3 else ("middle" if y < 2 * H / 3 else "bottom")] += a / tot_a
    present = np.mean([bool(s["text"]) for s in per_sec]) if per_sec else 0
    # text changes
    import difflib
    changes = 0
    prev = ""
    for s in per_sec:
        cur = s["text"].upper()
        if cur and difflib.SequenceMatcher(None, cur, prev).ratio() < 0.6:
            changes += 1
        if cur:
            prev = cur
    dur = info["duration"]
    # pixel font: on native frame crop, grid periodicity + low anti-aliasing inside text boxes
    pf_votes = []
    for s in has[:: max(1, len(has) // 6)][:6]:
        f = native_frame(p, s["t"], info["width"], info["height"])
        if f is None:
            continue
        sx = info["width"] / W
        for b in s["boxes"][:2]:
            b = np.array(b) * sx
            x0, y0 = int(max(0, b[:, 0].min())), int(max(0, b[:, 1].min()))
            x1, y1 = int(b[:, 0].max()), int(b[:, 1].max())
            crop = cv2.cvtColor(f[y0:y1, x0:x1], cv2.COLOR_RGB2GRAY)
            if crop.size < 400:
                continue
            per, prom = grid_period(crop)
            lo, hi = np.percentile(crop, 5), np.percentile(crop, 95)
            span = hi - lo
            mid = ((crop > lo + 0.25 * span) & (crop < hi - 0.25 * span)).mean() if span > 40 else 1
            pf_votes.append((prom > 0.1 and per >= 2) or mid < 0.06)
    return dict(
        first_text_s=first_text,
        text_present_share=float(present),
        text_area_share=float(np.mean([s["area"] for s in per_sec])) if per_sec else 0.0,
        text_pos_top=pos["top"], text_pos_middle=pos["middle"], text_pos_bottom=pos["bottom"],
        caption_band=bool(present >= 0.4),
        chars_on_screen=float(np.mean([len(s["text"].replace(" ", "")) for s in per_sec])) if per_sec else 0.0,
        text_changes_per_10s=float(changes / dur * 10),
        text_height_px540=float(np.median([h for s in has for h in s["heights"]])) if has else None,
        pixel_font=(None if not pf_votes else bool(np.mean(pf_votes) >= 0.5)),
        pixel_font_votes=f"{sum(pf_votes)}/{len(pf_votes)}",
    ), [dict(t=s["t"], text=s["text"]) for s in samples]


# ---------------------------------------------------------------- audio
def audio_metrics(p, info, cuts_t):
    if not info["has_audio"]:
        return dict(has_audio=False, speech=None)
    sr = 16000
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "1", "-ar", str(sr), "-f", "s16le", "-"],
                         capture_output=True).stdout
    a = np.frombuffer(raw, np.int16)
    out = dict(has_audio=True)
    # speech: faster-whisper tiny on a 20 s excerpt
    st = int(min(10, max(0, info["duration"] - 25)) * sr)
    ex = a[st: st + 20 * sr].astype(np.float32) / 32768
    try:
        from faster_whisper import WhisperModel
        global _WM
        if "_WM" not in globals():
            _WM = WhisperModel("tiny", device="cpu", compute_type="int8")
        segs, inf = _WM.transcribe(ex, language="en", vad_filter=True, beam_size=1)
        segs = list(segs)
        words = sum(len(s.text.split()) for s in segs)
        speech_s = sum(s.end - s.start for s in segs if s.no_speech_prob < 0.6)
        out.update(speech_words_20s=words, speech_seconds_20s=round(speech_s, 2),
                   speech=bool(words >= 8 and speech_s >= 4), speech_engine="faster-whisper tiny")
    except Exception as e:  # fallback
        import webrtcvad
        v = webrtcvad.Vad(3)
        fr = int(0.03 * sr)
        pcm = (ex * 32768).astype(np.int16)
        flags = [v.is_speech(pcm[i:i + fr].tobytes(), sr) for i in range(0, len(pcm) - fr, fr)]
        out.update(vad_speech_frac=float(np.mean(flags)), speech=bool(np.mean(flags) > 0.5), speech_engine=f"webrtcvad ({e})")
    # beat proxy: spectral-flux onset peaks, share of cuts within 80 ms of one vs chance
    hop = 160
    x = a.astype(np.float32) / 32768
    nfr = len(x) // hop - 4
    if nfr > 100 and len(cuts_t):
        win = np.hanning(512)
        S = np.abs(np.fft.rfft(np.stack([x[i * hop: i * hop + 512] * win for i in range(nfr) if i * hop + 512 <= len(x)]), axis=1))
        flux = np.maximum(np.diff(np.log1p(S), axis=0), 0).sum(1)
        cand = [i for i in range(10, len(flux) - 10) if flux[i] == flux[i - 10:i + 11].max()]
        keep = int(2 * info["duration"])  # strongest ~2 onsets per second
        peaks = sorted(sorted(cand, key=lambda i: -flux[i])[:keep])
        pt = np.array(peaks) * hop / sr
        near = [np.min(np.abs(pt - c)) <= 0.08 for c in cuts_t] if len(pt) else []
        tl = np.zeros(int(info["duration"] * 100) + 1, bool)
        for t in pt:
            tl[max(0, int((t - 0.08) * 100)): int((t + 0.08) * 100) + 1] = True
        out.update(cuts_on_onset_share=float(np.mean(near)) if near else None, onset_chance_share=float(tl.mean()),
                   onsets_per_s=float(len(pt) / info["duration"]))
    return out


# ---------------------------------------------------------------- engagement
def engagement(meta_dir, stem):
    if not meta_dir:
        return {}
    j = Path(meta_dir) / f"{stem}.info.json"
    if not j.exists():
        return {}
    d = json.loads(j.read_text(encoding="utf-8"))
    up = d.get("timestamp")
    ep = d.get("epoch")
    age = (ep - up) / 86400 if up and ep else None
    v = d.get("view_count")
    return dict(views=v, likes=d.get("like_count"), comments=d.get("comment_count"),
                shares=d.get("repost_count"), upload_date=d.get("upload_date"),
                age_days=round(age, 2) if age else None,
                views_per_day=round(v / max(age, 0.5), 1) if v and age else None)


# ---------------------------------------------------------------- main per video
def analyse(path, out_dir, meta_dir):
    path = Path(path); out_dir = Path(out_dir)
    pv = out_dir / "per_video"; pv.mkdir(parents=True, exist_ok=True)
    (out_dir / "hook").mkdir(exist_ok=True); (out_dir / "ocr").mkdir(exist_ok=True)
    oj = pv / f"{path.stem}.json"
    h = sha1(path)
    if oj.exists():
        old = json.loads(oj.read_text())
        if old.get("sha1") == h and old.get("version") == VERSION:
            return path.name, "cached", 0.0
    t0 = time.time(); tm = {}
    info = probe(path)
    grays, small, cs, cframes, light, colour = pass_normalised(path, out_dir / "hook" / f"{path.stem}.jpg")
    tm["normalised"] = time.time() - t0
    n = len(grays)
    cuts = detect_cuts(cs)
    bounds = [0] + cuts + [n]
    shots = np.diff(bounds) / FPS
    dur = n / FPS
    cut_m = dict(cuts=len(cuts), cuts_per_min=len(cuts) / dur * 60,
                 shot_len_median=float(np.median(shots)), shot_len_iqr=float(pct(shots, 75) - pct(shots, 25)),
                 shot_len_max=float(shots.max()), share_in_shots_over_4s=float(shots[shots > 4].sum() / dur))
    ev, frac = events_and_holds(grays, cuts)
    t1 = time.time(); cam = camera_motion(small, cuts); tm["flow"] = time.time() - t1
    ease = easing_signature(frac, cuts)
    loop = dict(loop_ssim=float(np.mean([ssim(grays[i], grays[n - 15 + i]) for i in range(15)])) if n > 30 else None)
    t1 = time.time(); pal = palette(cframes, cuts, n); tm["palette"] = time.time() - t1
    t1 = time.time(); anim = native_animation(path, info); sty = native_style(path, info); tm["native"] = time.time() - t1
    t1 = time.time(); txt, ocr_rows = text_metrics(path, info, cuts); tm["ocr"] = time.time() - t1
    (out_dir / "ocr" / f"{path.stem}.json").write_text(json.dumps(ocr_rows, ensure_ascii=False, indent=0), encoding="utf-8")
    t1 = time.time(); aud = audio_metrics(path, info, np.array(cuts) / FPS); tm["audio"] = time.time() - t1
    eng = engagement(meta_dir, path.stem)
    res = dict(file=path.name, sha1=h, version=VERSION,
               source=dict(width=info["width"], height=info["height"], fps=info["fps"], duration=info["duration"]),
               hook=dict(first_event_s=ev["first_event_s"], first_text_s=txt["first_text_s"],
                         hook_frame=f"hook/{path.stem}.jpg"),
               cuts=cut_m, cut_frames=cuts, events=ev, camera=cam, easing=ease, animation=anim, style=sty,
               colour=colour | pal, light=light, text=txt, loop=loop, audio=aud, engagement=eng,
               timing_s={k: round(v, 1) for k, v in tm.items()} | {"total": round(time.time() - t0, 1)})
    oj.write_text(json.dumps(res, indent=1, default=lambda o: o.item() if hasattr(o, "item") else str(o)))
    return path.name, "done", time.time() - t0


def _work(a):
    try:
        return analyse(*a)
    except Exception as e:
        import traceback
        return a[0], "ERROR " + "".join(traceback.format_exception(e))[-800:], 0.0


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--videos"); ap.add_argument("--files", nargs="*")
    ap.add_argument("--out", required=True); ap.add_argument("--meta")
    ap.add_argument("--workers", type=int, default=3)
    a = ap.parse_args()
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    cv2.setNumThreads(2)
    files = [Path(f) for f in a.files] if a.files else sorted(Path(a.videos).glob("*.mp4"))
    t0 = time.time()
    jobs = [(str(f), a.out, a.meta) for f in files]
    with ProcessPoolExecutor(a.workers) as ex:
        for name, st, dt in ex.map(_work, jobs):
            print(f"{name}: {st} {dt:.0f}s", flush=True)
    print(f"total {time.time() - t0:.0f}s")
