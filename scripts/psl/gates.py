"""QC gates. Every gate is a function that returns {"ok": bool, "detail": str, ...numbers}; a False fails the build.

Picture gates read the cached scene frames (palette indices, no captions) and the assembled frames (with captions).
run_all() runs every automatic gate; the two review gates (style scores, independent viewer) read files the
reviewer agent writes and are checked at delivery. references/qc.md documents each gate and the defect it catches."""
import json
import re
import subprocess
from pathlib import Path

import numpy as np

from . import lookgates as LG
from . import preset, read_json
from .captions import render as caption_render
from .font import font
from .palette import Palette
from .render import caption_cfg, film_frames, load_scene
from .spec import number_tokens

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)


def _ok(ok, detail, **extra):
    return dict({"ok": bool(ok), "detail": detail}, **extra)


class Ctx:
    """Everything the picture gates need, loaded once."""

    def __init__(self, film, tl, paths, film_dir):
        self.film, self.tl, self.paths, self.dir = film, tl, paths, Path(film_dir)
        self.pal = Palette()
        self.p = preset()
        self.p["caption"] = caption_cfg(film)
        from .refkit import preset_light
        self.p["light"] = preset_light(film, self.p["light"])        # dark-key declares its own brightness floors
        self.luma_lut = (self.pal.rgb.astype(np.float32) @ LUMA)
        self.scenes = {}
        for s in tl["scenes"]:
            frames, meta = load_scene(paths[s["id"]])
            self.scenes[s["id"]] = (frames[:s["frames"]], meta)
        self.final = np.stack([fr for _, fr in film_frames(film, tl, paths, True, self.pal)])
        self.clean = np.concatenate([self.scenes[s["id"]][0] for s in tl["scenes"]])
        self.fps = tl["fps"]
        self.cuts = [int(round(s["t"] * self.fps)) for s in tl["scenes"]][1:]
        from .refkit import transition_frames
        self.skip = transition_frames(film, tl, self.pal)      # flash and transition frames: not sampled by look gates

    def L(self, idx):
        return self.luma_lut[idx]


# ---------------- picture ----------------
def g_palette(c):
    n = len(c.pal.rgb)
    inks = set(c.pal.inks)
    scene_vals = set(np.unique(c.clean).tolist())
    bad_scene = sorted(scene_vals & inks)
    final_vals = set(np.unique(c.final).tolist())
    cap_rows = np.zeros(c.final.shape[1], bool)
    cfg = c.p["caption"]
    cap_rows[max(0, cfg["top_y"] - cfg["band_pad_y"]):cfg["top_y"] + cfg["line_pitch"] + 16 + cfg["band_pad_y"]] = True
    ink_outside = int(np.isin(c.final[:, ~cap_rows], list(inks)).sum())
    ok = max(final_vals) < n and not bad_scene and ink_outside == 0
    return _ok(ok, f"{len(final_vals)} of {n} palette colours used; caption inks in scene art: {len(bad_scene)}; "
               f"caption ink outside the caption rows: {ink_outside} px", colors_used=len(final_vals))


def g_integer_scale(c, mp4):
    """The delivered file is the internal frame times an integer, and decoded frames are made of flat blocks."""
    info = probe(mp4)
    W, H = c.final.shape[2], c.final.shape[1]
    sx, sy = info["width"] / W, info["height"] / H
    if sx != sy or sx != int(sx):
        return _ok(False, f"output {info['width']}x{info['height']} is not an integer multiple of {W}x{H}")
    k = int(sx)
    f = min(len(c.final) - 1, int(1.0 * c.fps))
    raw = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", f"{f / c.fps:.4f}", "-i", str(mp4), "-frames:v", "1",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    img = np.frombuffer(raw, np.uint8).reshape(info["height"], info["width"], 3).astype(np.float32)
    blocks = img.reshape(H, k, W, k, 3)
    within = float(np.abs(blocks - blocks.mean((1, 3), keepdims=True)).mean())
    return _ok(within < 4.0, f"scale x{k}; mean deviation inside a {k}x{k} block after H.264: {within:.2f} of 255 (limit 4)",
               scale=k, block_dev=round(within, 2))


def g_static(c):
    bad = [(sid, m["static_diff_px"], m["determinism_diff_px"]) for sid, (_, m) in c.scenes.items()
           if m["static_diff_px"] or m["determinism_diff_px"]]
    return _ok(not bad, "frozen-time frames identical and out-of-order render identical in every scene" if not bad
               else f"scenes with pixel differences (scene, frozen diff, order diff): {bad}")


def g_shimmer(c, limit=0.012):
    """Dither shimmer: share of pixels that flip A-B-A over three frames while the camera is still."""
    worst = (0.0, None)
    for sid, (fr, m) in c.scenes.items():
        cams = m["cams"]
        flips, n = 0.0, 0
        for i in range(0, len(fr) - 2, 3):
            if cams[i] == cams[i + 1] == cams[i + 2]:
                aba = (fr[i] != fr[i + 1]) & (fr[i] == fr[i + 2])
                flips += aba.mean()
                n += 1
        if n and flips / n > worst[0]:
            worst = (flips / n, sid)
    return _ok(worst[0] <= limit, f"worst A-B-A flip share with a still camera: {worst[0] * 100:.2f}% in {worst[1]} (limit {limit * 100:.1f}%)",
               worst=round(worst[0], 4))


def _mad_series(c):
    L = c.L(c.clean)
    return np.abs(np.diff(L, axis=0)).mean((1, 2))


def g_motion_floor(c):
    d = _mad_series(c)
    for cut in c.cuts:
        if 0 < cut <= len(d):
            d[cut - 1] = np.nan
    win = c.fps
    floor = c.p["motion"]["mad_floor"]
    if c.film.get("ending", "loop") == "hold":                     # R22: the final hold is meant to be still
        d = d[:max(win, len(d) - int(round(HOLD_S * c.fps)))]
    low = []
    for s in range(0, len(d) - win + 1, win // 2):
        v = float(np.nanmean(d[s:s + win]))
        if v < floor:
            low.append((round(s / c.fps, 1), round(v, 2)))
    return _ok(not low, f"mean abs frame difference per 1 s window, captions excluded: min {float(np.nanmin([np.nanmean(d[s:s + win]) for s in range(0, len(d) - win + 1, win // 2)])):.2f} (floor {floor})"
               + (f"; still windows at {low[:6]}" if low else ""), low=low[:20])


ADDS_ELEMENT = re.compile(r"reveal|show|visible|appear|spawn|count|build|add|grow|num")


def event_list(tl, film, metas):
    """[(t, kind)] of visual events from timeline data: cuts, caption text changes, annotations and labels
    appearing, motion keys that bring an element in (a rising reveal/show/count track), and archetype beats.
    A camera zoom or pan alone is not an event. metas: {scene id: scene meta} (text_log, events)."""
    ev = [(0.0, "start")]
    specs = {s["id"]: s for s in (film or {}).get("scenes", [])}
    fps = tl["fps"]
    for s in tl["scenes"]:
        t0 = s["t"]
        if t0 > 0:
            ev.append((t0, f"cut to {s['id']}"))
        m = metas.get(s["id"]) or {}
        for t, label in m.get("events", []):
            if label != "camera":
                ev.append((t0 + t, f"{s['id']} {label}"))
        spec = specs.get(s["id"], {})
        for i, n in enumerate(spec.get("annotations", [])):
            t = n.get("t")
            if isinstance(t, (list, tuple)) and t and isinstance(t[0], (int, float)):
                ev.append((t0 + float(t[0]), f"{s['id']} {n.get('type', 'label')} {n.get('id', i)} appears"))
        seen = set()
        for f, items in sorted((m.get("text_log") or {}).items(), key=lambda kv: int(kv[0])):
            for nid, _, _ in items:
                if nid not in seen:
                    seen.add(nid)
                    ev.append((t0 + int(f) / fps, f"{s['id']} label {nid} appears"))
        for mo in spec.get("motion", []):
            if not ADDS_ELEMENT.search(str(mo.get("param", ""))):
                continue
            keys = [k for k in mo.get("keys", []) if isinstance(k[0], (int, float))]
            for a, b in zip(keys, keys[1:]):
                try:
                    rising = float(b[1]) > float(a[1])
                except (TypeError, ValueError):
                    rising = b[1] != a[1]
                if rising:
                    ev.append((t0 + float(a[0]), f"{s['id']} {mo['param']} brings an element in"))
    prev = None
    for cap in tl["captions"]:
        if cap["text"] != prev:
            ev.append((cap["t"], "caption"))
        if cap.get("reveal_t", cap["t"]) > cap["t"] + 0.05:
            ev.append((cap["reveal_t"], "caption number"))
        prev = cap["text"]
    dur = tl["duration"]
    return sorted({(round(t, 3), k) for t, k in ev if 0 <= t <= dur})


def visual_events(c):
    """Sorted times of visual events (see event_list)."""
    metas = {sid: m for sid, (_, m) in c.scenes.items()}
    return sorted({t for t, _ in event_list(c.tl, c.film, metas)})


def event_gaps(times, duration, limit=4.0):
    """[(from_t, to_t, gap)] for every stretch longer than limit between events (the end counts as an event)."""
    pts = sorted(set(times) | {0.0, round(duration, 3)})
    return [(a, b, round(b - a, 2)) for a, b in zip(pts, pts[1:]) if b - a > limit + 1e-6]


def g_events(c, limit=4.0):
    """No stretch longer than 4 s without a visual event: a cut, a new element appearing (annotation, label,
    prop or scene element) or a caption text change. A camera zoom or pan alone does not count."""
    ev = visual_events(c)
    gaps = event_gaps(ev, c.tl["duration"], limit)
    pts = sorted(set(ev) | {0.0, round(c.tl["duration"], 3)})
    worst = max((b - a for a, b in zip(pts, pts[1:])), default=0.0)
    return _ok(not gaps, f"{len(ev)} visual events, longest gap {worst:.2f} s (limit {limit}; camera moves not counted)"
               + ("; gaps over the limit (from s, to s, length): " + ", ".join(f"{a:.1f}-{b:.1f} ({g:.1f} s)" for a, b, g in gaps)
                  if gaps else ""), worst=round(worst, 2), declared=len(ev), gaps=gaps)


def g_pops(c):
    """One-frame pops: a frame unlike both neighbours while the neighbours agree with each other."""
    L = c.L(c.clean)
    ratio = c.p["motion"]["pop_ratio"]
    pops = []
    cuts = set(c.cuts) | {x - 1 for x in c.cuts} | {x + 1 for x in c.cuts}
    for i in range(1, len(L) - 1):
        if i in cuts:
            continue
        a = np.abs(L[i] - L[i - 1]).mean()
        b = np.abs(L[i + 1] - L[i]).mean()
        s = np.abs(L[i + 1] - L[i - 1]).mean()
        if min(a, b) > 3.0 and min(a, b) > ratio * max(s, 0.25):
            pops.append(round(i / c.fps, 2))
    return _ok(not pops, "no one-frame pops" if not pops else f"one-frame pops at {pops[:8]} s")


def g_loop(c):
    """Loop seam: the last frame should sit close to the first (same place, same palette mood)."""
    a, b = c.clean[0], c.clean[-1]
    n = len(c.pal.rgb)
    ha, hb = np.bincount(a.ravel(), minlength=n).astype(float), np.bincount(b.ravel(), minlength=n).astype(float)
    hist = float((np.minimum(ha, hb)).sum() / ha.sum())
    la, lb = c.L(a).reshape(48, 10, 27, 10).mean((1, 3)), c.L(b).reshape(48, 10, 27, 10).mean((1, 3))
    corr = float(np.corrcoef(la.ravel(), lb.ravel())[0, 1])
    sim = 0.5 * hist + 0.5 * max(0.0, corr)
    need = c.p["motion"]["loop_seam_min"]
    return _ok(sim >= need, f"first/last frame similarity {sim:.2f} (palette overlap {hist:.2f}, layout correlation {corr:.2f}; need {need})",
               similarity=round(sim, 3))


HOLD_S = 1.0                 # R23: the last second of a hold ending is stable
HOLD_CHANGE_MAX = 0.02       # share of pixels that may change between consecutive frames (ambient motes, dust)


def hold_problems(frames, fps, hold_s=HOLD_S, limit=HOLD_CHANGE_MAX):
    """-> (ok, worst change share) for the last hold_s seconds of palette-index frames."""
    n = max(2, int(round(hold_s * fps)))
    tail = frames[-n:]
    worst = max(float((tail[i] != tail[i - 1]).mean()) for i in range(1, len(tail)))
    return worst <= limit, worst


def g_hold(c):
    """Hold ending (film.json "ending": "hold", R23): replaces loop_seam. The last 1.0 s is stable (at most 2 % of
    pixels change between frames) and the film does not cut back to its opening."""
    ok, worst = hold_problems(c.clean, c.fps)
    return _ok(ok, f"last {HOLD_S:.1f} s: at most {worst * 100:.2f} % of pixels change per frame (limit {HOLD_CHANGE_MAX * 100:.0f} %)",
               worst=round(worst, 4))


def ending_gate(c):
    """(name, result): loop_seam for loop endings, hold_ending for a declared hold."""
    if c.film.get("ending", "loop") == "hold":
        return "hold_ending", g_hold(c)
    return "loop_seam", g_loop(c)


# ---------------- light ----------------
def g_luma(c):
    lo_mean, lo_center = c.p["light"]["mean_luma_min"], c.p["light"]["center40_luma_min"]
    H, W = c.final.shape[1:]
    ys, xs = slice(int(H * 0.3), int(H * 0.7)), slice(int(W * 0.3), int(W * 0.7))
    rows, bad = [], []
    for s in c.tl["scenes"]:
        a = int(round(s["t"] * c.fps))
        idx = [f for f in range(a, a + s["frames"], 3) if f not in c.skip] or [a + s["frames"] - 1]
        L = c.L(c.final[idx])
        mean, center = float(L.mean()), float(L[:, ys, xs].mean())
        rows.append((s["id"], round(mean), round(center)))
        if mean < lo_mean or center < lo_center:
            bad.append((s["id"], round(mean), round(center)))
    return _ok(not bad, f"per scene (id, mean luma, centre-40% luma): {rows}; floors {lo_mean}/{lo_center}"
               + (f"; too dark: {bad}" if bad else ""), scenes=rows)


def g_band_alpha(c):
    """Caption band darkness measured from the render: with-caption against without, text pixels excluded."""
    cfg = c.p["caption"]
    worst, n = 0.0, 0
    for cap in c.tl["captions"]:
        f = min(len(c.final) - 1, int(round((cap["t"] + cap["end"]) / 2 * c.fps)))
        r = caption_render(cap["text"], c.pal, cfg, (c.final.shape[2], c.final.shape[1]))
        y0, y1 = r["band"]
        text = (r["ink"] | r["amber"] | r["rim"])[y0 + 1:y1 - 1]
        a = c.L(c.clean[f][y0 + 1:y1 - 1])[~text]
        b = c.L(c.final[f][y0 + 1:y1 - 1])[~text]
        alpha = 1 - float(b.mean()) / max(1.0, float(a.mean()))
        worst, n = max(worst, alpha), n + 1
    lim = cfg["band_alpha_max"]
    return _ok(worst <= lim + 1e-6, f"caption band alpha by render difference: worst {worst:.3f} over {n} captions (limit {lim})",
               worst=round(worst, 3))


def _rel_lum(rgb):
    v = np.asarray(rgb, dtype=np.float64) / 255
    v = np.where(v <= 0.03928, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)
    return v @ np.array([0.2126, 0.7152, 0.0722])


def g_text_contrast(c):
    """WCAG contrast of caption ink against the two pixels around each letter (its outline and the banded scene)."""
    cfg = c.p["caption"]
    need = c.p["light"]["text_contrast_min"]
    worst = (99.0, None)
    for cap in c.tl["captions"]:
        f = min(len(c.final) - 1, int(round((cap["t"] + cap["end"]) / 2 * c.fps)))
        r = caption_render(cap["text"], c.pal, cfg, (c.final.shape[2], c.final.shape[1]))
        text = r["ink"] | r["amber"]
        near = np.zeros_like(text)                          # what the eye sees around a letter: outline and band
        for dy in range(-2, 3):
            for dx in range(-2, 3):
                near |= np.roll(np.roll(text, dy, 0), dx, 1)
        near &= ~text
        back = _rel_lum(c.pal.rgb[c.final[f][near]]).mean()
        for name, mask in (("ink", r["ink"]), ("highlight", r["amber"])):
            if mask.any():
                fg = _rel_lum(c.pal.c(cfg[name]))
                ratio = (max(fg, back) + 0.05) / (min(fg, back) + 0.05)
                if ratio < worst[0]:
                    worst = (float(ratio), f"{name} in '{cap['text'][:30]}'")
    return _ok(worst[0] >= need, f"lowest caption contrast {worst[0]:.1f}:1 ({worst[1]}); need {need}:1", worst=round(worst[0], 2))


# ---------------- text ----------------
def g_text_layout(c):
    """Annotation text: no jitter (top-left fixed while shown), whole pixels, at most two blocks at once, clear of
    the caption band and of each other. Captions: one at a time, on screen long enough to read."""
    cfg = c.p["caption"]
    band_bottom = cfg["top_y"] + cfg["line_pitch"] + 10 + cfg["band_pad_y"]
    problems = []
    for sid, (_, m) in c.scenes.items():
        first = {}
        for f, items in sorted(m["text_log"].items(), key=lambda kv: int(kv[0])):
            if len(items) > 2:
                problems.append(f"{sid} f{f}: {len(items)} text blocks at once")
            for i, (nid, box, text) in enumerate(items):
                if nid in first and first[nid] != box[:2]:
                    problems.append(f"{sid}: text '{nid}' moved from {first[nid]} to {box[:2]} (jitter)")
                first.setdefault(nid, box[:2])
                if any(v != int(v) for v in box):
                    problems.append(f"{sid}: text '{nid}' is not on whole pixels")
                if box[1] < band_bottom and nid != "_speed":
                    problems.append(f"{sid}: text '{nid}' sits in the caption band rows")
                for nid2, b2, _ in items[i + 1:]:
                    if box[0] < b2[2] and b2[0] < box[2] and box[1] < b2[3] and b2[1] < box[3]:
                        problems.append(f"{sid}: text blocks '{nid}' and '{nid2}' overlap")
    caps = c.tl["captions"]
    for a, b in zip(caps, caps[1:]):
        if b["t"] < a["end"] - 1e-6:
            problems.append(f"captions overlap at {b['t']} s")
    for cap in caps:
        if cap["end"] - cap["t"] < 0.7:
            problems.append(f"caption '{cap['text'][:24]}' is up for only {cap['end'] - cap['t']:.2f} s")
    problems = sorted(set(problems))
    return _ok(not problems, "annotation text is fixed, on whole pixels, clear of the caption; captions one at a time"
               if not problems else "; ".join(problems[:6]), count=len(problems))


def g_tabular(c):
    bad = []
    for name in (c.p["caption"]["font"], c.p["label"]["font"]):
        f = font(name)
        adv = {f.glyph(d)[0] for d in "0123456789"}
        if len(adv) != 1:
            bad.append(name)
    widths = []
    for sid, (_, m) in c.scenes.items():
        by = {}
        for f, items in m["text_log"].items():
            for nid, box, text in items:
                by.setdefault((nid, len(text)), set()).add(box[2] - box[0])
        widths += [f"{sid}:{k[0]}" for k, v in by.items() if len(v) > 1]
    return _ok(not bad and not widths, "digits share one advance in both fonts; counters keep their width"
               if not (bad or widths) else f"fonts without tabular digits: {bad}; counters that change width: {widths[:5]}")


CAPTION_GAP_MAX_S = 0.25


def caption_gaps(captions, duration, limit=CAPTION_GAP_MAX_S):
    """[(from s, to s, length s)] where no caption is on screen for longer than limit, start and end of the film
    included. captions: [{"t", "end"}] as shown (caption_track)."""
    spans = sorted((float(c["t"]), float(c["end"])) for c in captions)
    out, cur = [], 0.0
    for a, b in spans:
        if a - cur > limit + 1e-6:
            out.append((round(cur, 2), round(a, 2), round(a - cur, 2)))
        cur = max(cur, b)
    if duration - cur > limit + 1e-6:
        out.append((round(cur, 2), round(duration, 2), round(duration - cur, 2)))
    return out


def g_caption_gap(c):
    """A film that shows captions from frame 0 keeps text in its caption band: no stretch over 0.25 s without a
    caption (the band area, calm strip and all, reads as an empty band)."""
    from .refkit import caption_track
    if not (c.film.get("caption") or {}).get("from_zero", False):
        return _ok(True, "n/a: captions are not promised from frame 0 (caption.from_zero false)")
    gaps = caption_gaps(caption_track(c.tl, c.film), c.tl["duration"])
    return _ok(not gaps, f"caption band empty for more than {CAPTION_GAP_MAX_S} s: " + (f"{gaps[:6]}" if gaps else "never"),
               gaps=gaps[:20])


def g_caption_coverage(c):
    """The film works on mute: captions cover the narration, and what a caption shows was said in its line."""
    v = c.tl["voice"]
    total = sum(x["speech"][1] - x["speech"][0] for x in v) or 1.0
    covered = 0.0
    for x in v:
        for cap in c.tl["captions"]:
            covered += max(0.0, min(x["speech"][1], cap["end"]) - max(x["speech"][0], cap["t"]))
    share = covered / total
    text = {x["id"]: x["text"] for x in v}
    mismatch = []
    for cap in c.tl["captions"]:
        said = set(number_tokens(text[cap["voice"]]))
        for num in number_tokens(cap["text"]):
            if num not in said:
                mismatch.append(f"caption '{cap['text']}' shows {num}, line {cap['voice']} does not say it")
    ok = share >= 0.85 and not mismatch
    return _ok(ok, f"captions cover {share * 100:.0f}% of narration time (need 85%)" + ("; " + "; ".join(mismatch[:4]) if mismatch else ""),
               share=round(share, 3))


def _shown_t(c, q):
    """When a cue's number is really readable: for a caption number, the moment its caption is fully drawn
    (caption start, or its reveal if later), taken from the caption track rather than the cue's own note."""
    if q.get("kind") != "caption":
        return q["shown_t"]
    for cap in c.tl["captions"]:
        if cap.get("voice") == q["voice"] and str(q["number"]) in number_tokens(cap["text"]):
            return max(cap["t"], cap.get("reveal_t", cap["t"]))
    return q["shown_t"]


def _norm_word(w):
    return re.sub(r"[^\w.]", "", w.lower().replace(",", "")).strip(".")


def measured_spoken(aligned, tl, q):
    """Spoken time of a cue's number from forced alignment (build/aligned_words.json, scripts/bk_align.py), or None
    when there is none or the voice line has moved since it was measured. A counter cue (its number is a value name)
    takes the line's number word nearest the estimate."""
    if not aligned:
        return None
    line = aligned.get("lines", {}).get(q["voice"])
    v = next((x for x in tl["voice"] if x["id"] == q["voice"]), None)
    if not line or not v or abs(line["t"] - v["t"]) > 0.02:
        return None
    nums = [(w, s0) for w, s0, _, _ in line["words"] if re.fullmatch(r"\d[\d.]*", _norm_word(w))]
    tok = _norm_word(str(q["number"]).split()[0])
    hit = [s0 for w, s0 in nums if _norm_word(w) == tok]
    if hit:
        return min(hit, key=lambda s0: abs(s0 - q["spoken_t"]))
    return min(nums, key=lambda p: abs(p[1] - q["spoken_t"]))[1] if nums else None


def g_number_sync(c, limit=0.5):
    """Every number (caption or annotation) appears within limit seconds of the moment it is spoken. Spoken times
    are measured by forced alignment when build/aligned_words.json matches the voice timeline, else estimated."""
    path = Path(c.dir) / "build" / "aligned_words.json" if getattr(c, "dir", None) else None
    aligned = json.loads(path.read_text(encoding="utf-8")) if path and path.exists() else None
    cues = []
    for q in c.tl["cues"]:
        m = measured_spoken(aligned, c.tl, q)
        cues.append(dict(q, shown_t=_shown_t(c, q), spoken_t=q["spoken_t"] if m is None else m, measured=m is not None))
    late = [(q["number"], q["voice"], q["kind"] if "kind" in q else "", round(q["shown_t"] - q["spoken_t"], 2))
            for q in cues if abs(q["shown_t"] - q["spoken_t"]) > limit]
    worst = max((abs(q["shown_t"] - q["spoken_t"]) for q in cues), default=0.0)
    nm = sum(q["measured"] for q in cues)
    return _ok(not late, f"{len(cues)} number cues ({nm} measured by alignment), worst offset {worst:.2f} s (limit {limit})" + (f"; off: {late[:5]}" if late else ""),
               cues=len(cues), worst=round(worst, 2))


WORD_EARLY, WORD_LATE = 0.15, 0.25      # R20: shown 0.15 s before to 0.25 s after the spoken word onset


def caption_word_offsets(captions, aligned):
    """-> (rows, unmatched). rows: (caption text, word, shown_t, onset, offset) for every highlighted keyword and
    every number of each caption, timed against the forced-alignment onset of that word in the caption's voice line."""
    from .captions import parse
    rows, unmatched = [], []
    lines = (aligned or {}).get("lines", {})
    for cap in captions:
        words = (lines.get(cap.get("voice")) or {}).get("words") or []
        if not words:
            continue
        shown = max(cap["t"], cap.get("reveal_t", cap["t"]))
        toks = parse(cap["text"])
        want = [w for w, hi in toks if hi][:1] + [w for w, hi in toks if any(ch.isdigit() for ch in w) and not hi]
        for w in want:
            key = _norm_word(w)
            hit = [s0 for ww, s0, *_ in words if _norm_word(ww) == key or (key and _norm_word(ww).startswith(key.rstrip("x")))]
            if not hit:
                unmatched.append(w)
                continue
            onset = min(hit, key=lambda s0: abs(s0 - shown))
            rows.append((cap["text"], w, round(shown, 2), round(onset, 2), round(shown - onset, 2)))
    return rows, unmatched


def g_caption_words(c):
    """R20, word level: a caption's keyword or number appears between 0.15 s before and 0.25 s after the onset of its
    spoken word in build/aligned_words.json (forced alignment, scripts/bk_align.py)."""
    path = Path(c.dir) / "build" / "aligned_words.json"
    if not path.exists():
        return _ok(False, "no forced alignment (build/aligned_words.json): run scripts/bk_align.py <film_dir>")
    rows, unmatched = caption_word_offsets(c.tl["captions"], json.loads(path.read_text(encoding="utf-8")))
    bad = [r for r in rows if not (-WORD_EARLY <= r[4] <= WORD_LATE)]
    worst = min((r[4] for r in rows), default=0.0)
    return _ok(not bad, f"{len(rows)} caption words timed, {len(bad)} outside -{WORD_EARLY}/+{WORD_LATE} s; earliest {worst:+.2f} s"
               + (f"; off: {[(r[1], r[4]) for r in bad[:5]]}" if bad else "") + (f"; not found in alignment: {unmatched[:5]}" if unmatched else ""),
               timed=len(rows), off=len(bad), earliest=worst)


def g_numbers(c):
    """R19: every number on screen is declared with a fact ID and matches facts.json (psl/numbers.py). Films that
    declare no numbers and do not set numbers_gate get an audit: numbers matching no fact fail."""
    from . import numbers
    fp = Path(c.dir) / "facts.json"
    facts = json.loads(fp.read_text(encoding="utf-8")) if fp.exists() else {}
    if numbers.strict(c.film):
        probs = numbers.check(c.film, facts)
        return _ok(not probs, f"{len(probs)} number problems" + (f": {probs[:4]}" if probs else ""), problems=probs[:30])
    rows = numbers.audit(c.film, facts)
    miss = [f"{sid} {num} in '{txt}'" for sid, txt, num, hits in rows if not hits]
    return _ok(not miss, f"audit (no declarations): {len(rows)} numbers, {len(miss)} match no fact" + (f": {miss[:4]}" if miss else ""),
               problems=miss[:30])


PLACEHOLDER = re.compile(r"_|\?{2,}|\[\s*\]|\bX{2,}\b|#{2,}")


def caption_placeholder_problems(captions):
    """Blanks in caption text ("_", "____", "??", "XX", "[ ]") and captions that would be drawn with a hidden
    number (reveal after start draws a placeholder rule where the digits will land)."""
    from .captions import parse
    problems = []
    for cap in captions:
        if PLACEHOLDER.search(cap["text"].replace("*", "")):
            problems.append(f"caption '{cap['text'][:30]}' at {cap['t']:.1f} s has a blank or placeholder")
        hidden = [w for w, hi in parse(cap["text"]) if hi and any(ch.isdigit() for ch in w)]
        if hidden and cap.get("reveal_t", cap["t"]) > cap["t"] + 1e-3:
            problems.append(f"caption '{cap['text'][:30]}' shows a placeholder for {hidden} from {cap['t']:.2f} to {cap['reveal_t']:.2f} s")
    return problems


def g_caption_placeholders(c):
    """No blanks and no hidden numbers in any caption: by text, and by the rendered caption (no placeholder rule
    in the amber layer: every amber pixel in the hidden-number render must also be in the full render)."""
    problems = caption_placeholder_problems(c.tl["captions"])
    cfg = c.p["caption"]
    size = (c.final.shape[2], c.final.shape[1])
    for cap in c.tl["captions"]:
        if cap.get("reveal_t", cap["t"]) > cap["t"] + 1e-3:
            full = caption_render(cap["text"], c.pal, cfg, size)
            hid = caption_render(cap["text"], c.pal, cfg, size, hide_numbers=True)
            extra = int((hid["amber"] & ~full["amber"]).sum())
            if extra:
                problems.append(f"caption '{cap['text'][:30]}' renders a {extra} px placeholder rule")
    problems = sorted(set(problems))
    return _ok(not problems, f"{len(c.tl['captions'])} captions, no blanks or hidden numbers" if not problems else "; ".join(problems[:5]),
               count=len(problems))


# ---------------- scene ----------------
def g_scene_load(c):
    """Load assertions (objects inside their ground and walls) and the detail floor of every scene."""
    problems = []
    for sid, (_, m) in c.scenes.items():
        for a in m["asserts"]:
            if not a["ok"]:
                problems.append(f"{sid}: '{a['name']}' leaves its region by {a['outside_px']} px at {a['t']} s")
        if not (m["depth_layers"] >= 3 or m["perspective_floor"]):
            problems.append(f"{sid}: {m['depth_layers']} depth layers and no perspective floor (need 3)")
        if m["lights"] < 1:
            problems.append(f"{sid}: no light source")
        if m["particles"] < 1:
            problems.append(f"{sid}: no ambient particle system")
        if len(m["kinds"]) < 8:
            problems.append(f"{sid}: only {len(m['kinds'])} sprite or tile types (need 8)")
        if not m["secondary"]:
            problems.append(f"{sid}: no secondary motion")
        if max(z for _, _, z in m["cams"]) > 2.5:
            problems.append(f"{sid}: camera zoom above 2.5 breaks the shared pixel size")
    n = sum(len(m["asserts"]) for _, m in c.scenes.values())
    return _ok(not problems, f"{n} load assertions hold; every scene meets the detail floor" if not problems else "; ".join(problems[:6]),
               count=len(problems))


def g_subject(c):
    """The subject is on screen, big enough, clear of the caption and separable from what is around it."""
    cfg = c.p["caption"]
    band_bottom = cfg["top_y"] + cfg["line_pitch"] + 10 + cfg["band_pad_y"]
    H, W = c.clean.shape[1:]
    problems, rows = [], []
    for sid, (fr, m) in c.scenes.items():
        if not m["subject"]:
            problems.append(f"{sid}: archetype declares no subject")
            continue
        vis, contrast, size = 0, [], []
        n = len(fr)
        for f in range(0, n, 6):
            x0, y0, x1, y1 = m["subject"][f]
            w, h = x1 - x0, y1 - y0
            ix0, iy0, ix1, iy1 = max(0, x0), max(band_bottom, y0), min(W, x1), min(H, y1)
            inside = max(0, ix1 - ix0) * max(0, iy1 - iy0) / max(1.0, w * h)
            size.append(min(w, h))
            if inside >= 0.6:
                vis += 1
                a, b, cc, d = int(ix0), int(iy0), int(ix1), int(iy1)
                L = c.L(fr[f])
                box = L[b:d, a:cc]
                pad = 8
                ring = L[max(0, b - pad):min(H, d + pad), max(0, a - pad):min(W, cc + pad)]
                ring_mean = (ring.sum() - box.sum()) / max(1, ring.size - box.size)
                edges = (np.abs(np.diff(box, axis=1)) > 12).mean() if box.shape[1] > 1 else 0
                contrast.append(max(abs(float(box.mean()) - float(ring_mean)), float(edges) * 100))
        share = vis / max(1, len(range(0, n, 6)))
        cmean = float(np.mean(contrast)) if contrast else 0.0
        rows.append((sid, round(share, 2), round(float(np.median(size))), round(cmean, 1)))
        if share < 0.6:
            problems.append(f"{sid}: subject mostly out of frame or under the caption ({share * 100:.0f}% of the time visible)")
        elif np.median(size) < 10:
            problems.append(f"{sid}: subject only {np.median(size):.0f} px across (invisible small object)")
        elif cmean < 6:
            problems.append(f"{sid}: subject does not separate from its surroundings (score {cmean:.1f})")
    return _ok(not problems, f"per scene (id, visible share, size px, separation): {rows}" + ("; " + "; ".join(problems[:5]) if problems else ""))


def style_metrics(c):
    """Measured look per scene keyframe, the same numbers style_extract.py takes from the references."""
    out = {}
    for s in c.tl["scenes"]:
        fr, m = c.scenes[s["id"]]
        k = fr[int(len(fr) * 0.6)]
        L = c.L(k)[96:]
        edges = (np.abs(np.diff(L, axis=1))[:-1] > 10) | (np.abs(np.diff(L, axis=0))[:, :-1] > 10)
        cell = 16
        hh, ww = edges.shape[0] // cell, edges.shape[1] // cell
        flat = float((edges[:hh * cell, :ww * cell].reshape(hh, cell, ww, cell).mean((1, 3)) < 0.04).mean())
        cc = k[1:-1, 1:-1]
        orth = [(k[:-2, 1:-1] != cc), (k[2:, 1:-1] != cc), (k[1:-1, :-2] != cc), (k[1:-1, 2:] != cc)]
        diag = [(k[:-2, :-2] == cc), (k[:-2, 2:] == cc), (k[2:, :-2] == cc), (k[2:, 2:] == cc)]
        checker = float((np.all(orth, 0) & np.all(diag, 0)).mean())
        out[s["id"]] = {"edge_share": round(float(edges.mean()), 3), "flat_cell_share": round(flat, 3),
                        "dither_checker_share": round(checker, 3), "colors": int(len(np.unique(k))),
                        "mean_luma": round(float(c.L(k).mean()), 1), "depth_layers": m["depth_layers"]}
    return out


def g_detail(c):
    bible = read_json(Path(__file__).resolve().parents[2] / "references" / "style_bible.json")
    lo, hi = bible["detail"]["edge_share_floor"], bible["detail"]["flat_cell_share_ceiling"]
    sm = style_metrics(c)
    bad = [(sid, v["edge_share"], v["flat_cell_share"]) for sid, v in sm.items() if v["edge_share"] < lo or v["flat_cell_share"] > hi]
    return _ok(not bad, f"edge share >= {lo} and flat cells <= {hi} in every keyframe" if not bad
               else f"flat or empty scenes (id, edge share, flat cells): {bad}", metrics=sm)


# ---------------- look gates (lookgates.py) ----------------
def _bible():
    return read_json(Path(__file__).resolve().parents[2] / "references" / "style_bible.json")


def g_dither(c):
    """Dither only on gradient bands and light edges, within the reference range, never over the whole frame."""
    lim = _bible()["dither"]["gate"]
    rows, bad = [], []
    for s in c.tl["scenes"]:
        fr, _ = c.scenes[s["id"]]
        worst = None
        for k in (0.25, 0.6, 0.9):
            r = LG.dither_report(fr[int((len(fr) - 1) * k)], lim["coverage_max"], lim["dense_max"])
            if worst is None or r["coverage"] > worst["coverage"]:
                worst = r
            if not r["ok"]:
                worst = r
                break
        rows.append((s["id"], worst["coverage"], worst["dense"], worst["orphan"]))
        if not worst["ok"]:
            bad.append(rows[-1])
    return _ok(not bad, f"per scene (id, isolated-pixel share, dense cells, orphan dither): {rows}; limits {lim['coverage_max']}, {lim['dense_max']}, 0.25"
               + (f"; over the limit: {bad}" if bad else ""))


def g_caption_safe(c):
    """Under every caption the picture is calm, and the subject is out of the caption rows."""
    cfg = c.p["caption"]
    starts = {s["id"]: int(round(s["t"] * c.fps)) for s in c.tl["scenes"]}
    bad, worst = [], (0.0, 0.0)
    for cap in c.tl["captions"]:
        f = min(len(c.final) - 1, int(round((cap["t"] + cap["end"]) / 2 * c.fps)))
        while f in c.skip and f + 1 < len(c.final):
            f += 1
        r = caption_render(cap["text"], c.pal, cfg, (c.final.shape[2], c.final.shape[1]))
        _, m = c.scenes[cap["scene"]]
        lf = min(len(m["subject"]) - 1, f - starts[cap["scene"]]) if m["subject"] else None
        boxes = [m["subject"][lf]] if lf is not None and lf >= 0 else []
        rep = LG.caption_zone_report(c.L(c.clean[f]), r["band"], boxes)
        worst = (max(worst[0], rep["edge_share"]), max(worst[1], rep["luma_std"]))
        if not rep["ok"]:
            bad.append(f"{cap['scene']} at {cap['t']:.1f} s ('{cap['text'][:22]}'): edges {rep['edge_share']}, luma spread {rep['luma_std']}"
                       + (", subject in the caption rows" if rep["subject_in_zone"] else ""))
    return _ok(not bad, f"picture under the caption: worst edge share {worst[0]} (limit 0.16), worst luma spread {worst[1]} (limit 26); subject never in the caption rows"
               if not bad else "; ".join(bad[:5]), count=len(bad))


def reveal_problems(texts, reveal=None, fps=24):
    """Every frame of each label's typed reveal shows whole words only. The edge-clipping check (text_margin) looks at
    the label box, which always holds the full text, so a frame showing '0.09 C' mid-reveal passed it."""
    if reveal is None:
        from .scene import reveal_text as reveal
    bad = []
    for text in sorted(set(texts)):
        words = text.split()
        for k in range(int(2.0 * fps)):
            shown = reveal(text, k / fps)
            if shown.strip() and shown != text and shown.split()[-1] not in words:
                bad.append((text, shown, round(k / fps, 3)))
                break
    return bad


def g_label_reveal(c):
    texts = [t for _, (_, m) in c.scenes.items() for items in m["text_log"].values() for _, _, t in items]
    bad = reveal_problems(texts)
    return _ok(not bad, f"{len(set(texts))} label texts: every reveal frame shows whole words"
               + (f"; cut words (text, shown, age s): {bad[:6]}" if bad else ""), count=len(bad))


def g_label_layout(c):
    """Labels never cover the subject, each other or the caption zone."""
    problems = []
    for sid, (_, m) in c.scenes.items():
        for f, items in m["text_log"].items():
            labels = [(nid, box) for nid, box, _ in items if nid != "_speed"]
            boxes = m["parts"][int(f)] if m.get("parts") and int(f) < len(m["parts"]) else [None]
            for subj in boxes or [None]:
                rep = LG.label_report(labels, subj)
                problems += [f"{sid}: {p}" for p in rep["problems"]]
    problems = sorted(set(problems))
    return _ok(not problems, "labels clear of subject, caption zone, frame edge and each other" if not problems else "; ".join(problems[:6]),
               count=len(problems))


def text_margin_problems(captions, text_logs, pal, cfg, size, out_width=1080):
    """Caption boxes keep 24 px (output) each side, outline included, and stay inside the frame top to bottom;
    annotation label boxes (plus their 1 px outline) neither touch nor cross the frame edge."""
    from .captions import MARGIN_OUT_PX
    W, H = size
    k = out_width / W
    problems, worst = [], None
    for cap in captions:
        try:
            r = caption_render(cap["text"], pal, cfg, size)
        except ValueError as e:
            problems.append(str(e))
            continue
        m = r["ink"] | r["amber"] | r["rim"]
        cols, rows = np.where(m.any(0))[0], np.where(m.any(1))[0]
        if not len(cols):
            continue
        # np.roll wraps: a caption wider than the frame shows ink in column 0 and W-1 at once
        left, right = int(cols.min()) * k, (W - 1 - int(cols.max())) * k
        worst = min(worst, left, right) if worst is not None else min(left, right)
        if min(left, right) < MARGIN_OUT_PX:
            problems.append(f"caption '{cap['text'][:30]}' at {cap['t']:.1f} s: side margin {min(left, right):.0f} px (need {MARGIN_OUT_PX})")
        if rows.min() == 0 or rows.max() >= H - 1:
            problems.append(f"caption '{cap['text'][:30]}' touches the top or bottom edge")
    for sid, log in text_logs.items():
        for f, items in log.items():
            for nid, box, text in items:
                x0, y0, x1, y1 = box
                if x0 - 1 <= 0 or y0 - 1 <= 0 or x1 + 1 >= W or y1 + 1 >= H:
                    problems.append(f"{sid}: label '{nid}' ('{str(text)[:16]}') touches or crosses the frame edge at {box}")
    return sorted(set(problems)), worst


def g_text_margin(c):
    """No caption or label touches the frame edge or is clipped; captions keep >= 24 px (at 1080 wide) each side."""
    logs = {sid: m["text_log"] for sid, (_, m) in c.scenes.items()}
    out_w = c.p["frame"]["output"][0]
    problems, worst = text_margin_problems(c.tl["captions"], logs, c.pal, c.p["caption"], (c.final.shape[2], c.final.shape[1]), out_w)
    return _ok(not problems, f"narrowest caption side margin {worst if worst is not None else 0:.0f} px at {out_w} wide (need 24); labels clear of the edge"
               if not problems else "; ".join(problems[:6]), count=len(problems))


def g_scale(c):
    """Scale honesty: declared object sizes share one scale per plane; lengths in captions and labels match them."""
    problems = []
    n = 0
    for s in c.film["scenes"]:
        _, m = c.scenes[s["id"]]
        texts = [cap["text"] for cap in c.tl["captions"] if cap["scene"] == s["id"]] + [a.get("text", "") for a in s.get("annotations", [])]
        rep = LG.scale_report(m.get("sizes", []), texts)
        n += len(m.get("sizes", []))
        problems += [f"{s['id']}: {p}" for p in rep["problems"]]
    from . import honesty                        # kit 3.1: compared sizes against the facts' ratio
    facts = _facts_by_id(c)
    for s in c.film["scenes"]:
        p_, _ = honesty.scale_problems(s, facts, c.scenes[s["id"]][1])
        problems += p_
    return _ok(not problems, f"{n} declared sizes consistent; every length on screen matches a declared size within 5%; "
               "compared sizes within 2x of the facts' ratio or declared as exaggerated" if not problems
               else "; ".join(problems[:5]), count=len(problems))


def _facts_by_id(c):
    import json
    p = c.dir / "facts.json"
    if not p.exists():
        return {}
    return {f["id"]: f for f in json.loads(p.read_text(encoding="utf-8")).get("facts", [])}


def g_exaggeration(c):
    """Exaggeration chip (kit 3.1): a scene that declares "exaggeration" shows its chip text whenever the exaggerated
    object is visible (psl.honesty.chip_problems), and any scene that has shown a not-to-scale qualifier keeps one on
    screen to its end, declared or not (psl.honesty.qualifier_problems)."""
    from . import honesty
    problems, n, q = [], 0, 0
    for s in c.film["scenes"]:
        ts = next(x for x in c.tl["scenes"] if x["id"] == s["id"])
        meta = c.scenes[s["id"]][1]
        qp = honesty.qualifier_problems(s, meta, ts, c.tl["captions"], c.fps)
        q += bool(qp)
        problems += qp
        if s.get("exaggeration"):
            n += 1
            problems += honesty.chip_problems(s, meta, ts, c.tl["captions"], c.fps)
    return _ok(not problems, (f"{n} exaggerated scene(s), chip on screen throughout; qualifiers stay on screen" if n
                              else "no scene declares an exaggeration; qualifiers stay on screen")
               if not problems else "; ".join(problems[:5]), count=len(problems))


def scale_measure_problems(sizes, ruler_ppm=None, tol=0.10):
    """Measured drawn size against the labelled size: every size record with a `drawn` measurement must be within
    tol of its expected px (or 1 px for tiny things); in the main plane the expected px must follow the ruler."""
    problems, rows = [], []
    for s in sizes:
        if "drawn" not in s:
            continue
        exp, got = s["px"], s["drawn"]
        rows.append((s["name"], round(exp, 1), round(got, 1)))
        if abs(got - exp) > max(tol * exp, 1.0):
            problems.append(f"{s['name']} is labelled {s['meters']:g} m = {exp:.1f} px but measures {got:.1f} px")
        if ruler_ppm and s.get("plane", "main") == "main" and not s.get("symbol"):
            if abs(exp / s["meters"] - ruler_ppm) > 0.01 * ruler_ppm:
                problems.append(f"{s['name']} uses {exp / s['meters']:.3g} px/m but the ruler marks {ruler_ppm:.3g} px/m")
    return problems, rows


def g_scale_measure(c, tol=0.10):
    """Scale consistency (R2): what is painted matches what is labelled. Each declared size measured from the
    painted pixels is within 10% of its labelled size on the scene's ruler."""
    problems, n, rows = [], 0, []
    for sid, (_, m) in c.scenes.items():
        p, r = scale_measure_problems(m.get("sizes", []), m.get("ruler_ppm"), tol)
        n += len(r)
        rows += [(sid,) + x for x in r]
        problems += [f"{sid}: {x}" for x in p]
    return _ok(not problems, (f"{n} measured sizes within {tol:.0%} of their labels: {rows}" if not problems else "; ".join(problems[:5])),
               count=len(problems))


EXTERIOR = ("terrain_diorama", "human_scale", "bk_elephant_herd")


def g_parallax(c, need=5, drift_px=4.0):
    """Exterior depth (R1): every outdoor scene has at least `need` moving layers at distinct depths and a camera
    drift of at least `drift_px` px, so the layers slide at different speeds."""
    rows, bad = [], []
    for sid, (_, m) in c.scenes.items():
        if m.get("archetype") not in EXTERIOR:
            continue
        moving = [d for d in m.get("parallax_depths", []) if d > 0]
        xs = [cm[0] for cm in m.get("cams", [])] or [0.0]
        drift = max(xs) - min(xs)
        rows.append((sid, len(moving), round(drift, 1)))
        if len(moving) < need or drift < drift_px:
            bad.append(rows[-1])
    return _ok(not bad, f"exterior scenes (id, moving depth layers, camera drift px): {rows} (need {need} and {drift_px:g})"
               + (f"; short: {bad}" if bad else ""))


def g_depth_planes(c, need=0.025):
    """A foreground silhouette frames every scene: its mean share of the frame over start, middle and end
    (space and the microscope are exempt: star layers and the eyepiece ring are their depth)."""
    rows = [(sid, m.get("foreground_share", 0.0)) for sid, (_, m) in c.scenes.items()]
    bad = [r for r in rows if r[1] < need and c.scenes[r[0]][1]["archetype"] not in ("space_orbit", "microscope_cell")]
    return _ok(not bad, f"foreground share per scene: {rows} (need {need})" + (f"; no foreground: {bad}" if bad else ""))


def g_focal_light(c):
    """The subject carries the light: its box is at least as bright as the rest of the picture below the caption zone."""
    rows, bad = [], []
    for sid, (fr, m) in c.scenes.items():
        if not m["subject"]:
            continue
        ratios = []
        for f in range(0, len(fr), 12):
            x0, y0, x1, y1 = (int(v) for v in m["subject"][f])
            x0, y0, x1, y1 = max(0, x0), max(LG.CAPTION_ZONE_Y, y0), min(fr.shape[2], x1), min(fr.shape[1], y1)
            if x1 - x0 < 4 or y1 - y0 < 4:
                continue
            L = c.L(fr[f])
            box = L[y0:y1, x0:x1]
            rest = (L[LG.CAPTION_ZONE_Y:].sum() - box.sum()) / max(1, L[LG.CAPTION_ZONE_Y:].size - box.size)
            ratios.append(float(box.mean()) / max(1.0, float(rest)))
        r = float(np.median(ratios)) if ratios else 1.0
        rows.append((sid, round(r, 2)))
        if r < 1.0:
            bad.append(rows[-1])
    return _ok(not bad, f"subject brightness over the rest of the frame, per scene: {rows} (need 1.0)" + (f"; subject darker than its scene: {bad}" if bad else ""))


def g_light_plan(c):
    """Every scene states its light: a key direction, a rim or backlight, and one practical light or more."""
    bad = []
    for sid, (_, m) in c.scenes.items():
        lp = m.get("light_plan") or {}
        if not (lp.get("key") and lp.get("rim") and lp.get("practicals")):
            bad.append(sid)
    return _ok(not bad, "every scene has a key light, a rim or backlight and a practical light" if not bad else f"scenes without a full light plan: {bad}")


# ---------------- file ----------------
def probe(mp4):
    p = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate,nb_frames:format=duration",
                        "-of", "json", str(mp4)], capture_output=True, text=True)
    j = json.loads(p.stdout or "{}")
    v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    a = [s for s in j.get("streams", []) if s.get("codec_type") == "audio"]
    num, den = (v.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    return {"width": int(v.get("width", 0)), "height": int(v.get("height", 0)), "fps": float(num) / float(den or 1),
            "duration": float(j.get("format", {}).get("duration", 0)), "audio": bool(a), "frames": int(v.get("nb_frames", 0) or 0)}


def g_file(c, mp4, need_audio=True):
    i = probe(mp4)
    d = c.p["duration_s"]
    out = c.p["frame"]["output"]
    ok = [i["width"], i["height"]] == out and abs(i["fps"] - c.p["frame"]["fps"]) < 0.01 and d["min"] <= i["duration"] <= d["max"] + 0.05 \
        and (i["audio"] or not need_audio)
    return _ok(ok, f"{i['width']}x{i['height']} at {i['fps']:.0f} fps, {i['duration']:.2f} s, audio {'yes' if i['audio'] else 'no'} "
               f"(need {out[0]}x{out[1]}, 24 fps, {d['min']} to {d['max']} s, audio)", **i)


def g_storyboard(c):
    """A visual change every 2 to 4 s: no scene, and no stretch between declared events, runs past 4 s unbroken."""
    ev = np.array(visual_events(c) + [c.tl["duration"]])
    gaps = np.diff(ev)
    worst = float(gaps.max())
    return _ok(worst <= 4.0, f"longest stretch between declared visual changes: {worst:.2f} s at {float(ev[int(gaps.argmax())]):.1f} s (limit 4.0)",
               worst=round(worst, 2))


# ---------------- kit_version 3: storyboard couplings (story beats, payoff peak, text and unit load)
def _scene_frames(c):
    """[(scene id, first film frame, frames)] in film order."""
    out, f = [], 0
    for s in c.tl["scenes"]:
        out.append((s["id"], f, s["frames"]))
        f += s["frames"]
    return out


def _texts(m, f):
    return list((m.get("text_log") or {}).get(str(f), [])) + list((m.get("layer_text_log") or {}).get(str(f), []))


def g_composition_run(c):
    """One composition (archetype plus camera setup) holds at most 6 s in a row; the final 1 s hold is not counted."""
    durs = [s["frames"] / c.fps for s in c.tl["scenes"]]
    scenes = {s["id"]: s for s in c.film["scenes"]}
    bad = LG.composition_runs([scenes[s["id"]] for s in c.tl["scenes"]], durs, hold_s=1.0 if c.film.get("ending") == "hold" else 0.0)
    return _ok(not bad, "no composition holds over 6 s" if not bad else "; ".join(bad[:4]), count=len(bad))


def g_text_budget(c, step=6):
    """At most 2 chips plus the source chip on screen at once (annotations and archetype chips counted)."""
    bad = []
    for sid, (_, m) in c.scenes.items():
        frames = sorted({int(k) for k in (m.get("text_log") or {})} | {int(k) for k in (m.get("layer_text_log") or {})})
        for f in frames[::step]:
            for p in LG.text_budget_report(_texts(m, f)):
                bad.append(f"{sid} at {f / c.fps:.1f} s: {p}")
                break
    bad = list(dict.fromkeys(bad))
    return _ok(not bad, "at most 2 chips plus the source chip on every frame" if not bad else "; ".join(bad[:4]), count=len(bad))


def g_unit_mix(c, step=6):
    """A caption and a chip never show one kind of quantity in two unit systems on the same frame."""
    from .refkit import caption_track
    caps = caption_track(c.tl, c.film)
    bad = []
    for sid, f0, n in _scene_frames(c):
        m = c.scenes[sid][1]
        for f in range(0, n, step):
            t = (f0 + f) / c.fps
            texts = [cp["text"].replace("*", "") for cp in caps if cp["t"] <= t < cp.get("end", cp["t"] + 2)]
            texts += [x[2] for x in _texts(m, f)]
            for p in LG.unit_mix(texts):
                bad.append(f"{sid} at {t:.1f} s: {p}")
    bad = list(dict.fromkeys(bad))
    return _ok(not bad, "one unit system per frame" if not bad else "; ".join(bad[:4]), count=len(bad))


def g_named_labels(c, step=6):
    """While a line names a label (its words or numbers), that label stays on screen and inside the frame."""
    bad = []
    voice = c.tl["voice"]
    for sid, f0, n in _scene_frames(c):
        m = c.scenes[sid][1]
        labels = {}
        for key in ("text_log", "layer_text_log"):
            for items in (m.get(key) or {}).values():
                for nid, _, text in items:
                    labels.setdefault(nid, text)
        if not labels:
            continue
        for f in range(0, n, step):
            t = (f0 + f) / c.fps
            line = next((v for v in voice if v["speech"][0] <= t <= v["speech"][1]), None)
            if line is None:
                continue
            for p in LG.named_labels_report(labels, _texts(m, f), line["text"]):
                bad.append(f"{sid} at {t:.1f} s ({line['id']}): {p}")
    bad = list(dict.fromkeys(bad))
    return _ok(not bad, "labels named by the narration stay in frame" if not bad else "; ".join(bad[:4]), count=len(bad))


def payoff_scene(film):
    """The scene that carries the first line of the payoff beat (film['payoff_beat'], copied from story.json)."""
    pb = film.get("payoff_beat")
    for s in film.get("scenes", []):
        if any(isinstance(v, dict) and v.get("beat") == pb for v in s.get("voice", [])):
            return s["id"]
    return None


def peak_stats(c, step=4):
    """{scene id: (median subject height px, mean subject luma, mean subject motion)} from the clean frames."""
    out = {}
    for sid, (fr, m) in c.scenes.items():
        if not m["subject"]:
            continue
        hs, ls, ms = [], [], []
        for f in range(0, len(fr) - step, step):
            x0, y0, x1, y1 = (int(v) for v in m["subject"][f])
            x0, y0, x1, y1 = max(0, x0), max(LG.CAPTION_ZONE_Y, y0), min(fr.shape[2], x1), min(fr.shape[1], y1)
            if x1 - x0 < 2 or y1 - y0 < 2:
                continue
            a, b = c.L(fr[f])[y0:y1, x0:x1], c.L(fr[f + step])[y0:y1, x0:x1]
            hs.append(m["subject"][f][3] - m["subject"][f][1])
            ls.append(float(a.mean()))
            ms.append(float(np.abs(a - b).mean()))
        if hs:
            out[sid] = (float(np.median(hs)), float(np.mean(ls)), float(np.mean(ms)))
    return out


def g_payoff_peak(c):
    """The payoff scene's subject fills at least 35% of the frame height and is the brightest and most moving subject
    of the film (within 5%): the peak of the film is its payoff."""
    sid = payoff_scene(c.film)
    if sid is None:
        return _ok(False, "no scene carries the payoff beat (film.json voice lines need their story beats)")
    stats = peak_stats(c)
    bad = LG.peak_report(stats, sid)
    row = stats.get(sid)
    return _ok(not bad, f"payoff scene {sid}: " + (f"height {row[0]:.0f} px, luma {row[1]:.0f}, motion {row[2]:.2f}" if row else "no subject")
               + ("; " + "; ".join(bad) if bad else ""))


def story_gates(c):
    """The kit_version 3 gates; older films do not run them."""
    from .story import is_v3
    if not is_v3(c.film):
        return {}
    return {"payoff_peak": g_payoff_peak(c), "composition_run": g_composition_run(c), "text_budget": g_text_budget(c),
            "unit_mix": g_unit_mix(c), "named_labels": g_named_labels(c)}


def run_all(film, tl, paths, film_dir, mp4, audio_report=None, log=print):
    c = Ctx(film, tl, paths, film_dir)
    gates = {
        "palette": g_palette(c), "integer_scale": g_integer_scale(c, mp4), "static_layers": g_static(c),
        "dither_shimmer": g_shimmer(c), "motion_floor": g_motion_floor(c), "visual_events": g_events(c),
        "storyboard_pace": g_storyboard(c), "pops": g_pops(c), **dict([ending_gate(c)]),
        "text_layout": g_text_layout(c), "tabular_numerals": g_tabular(c), "caption_coverage": g_caption_coverage(c), "caption_gap": g_caption_gap(c),
        "number_sync": g_number_sync(c), "caption_word_timing": g_caption_words(c), "numbers": g_numbers(c), "caption_placeholders": g_caption_placeholders(c), "text_margin": g_text_margin(c),
        "band_alpha": g_band_alpha(c), "luma": g_luma(c), "text_contrast": g_text_contrast(c),
        "scene_load": g_scene_load(c), "subject_visibility": g_subject(c), "detail_density": g_detail(c),
        "dither_placement": g_dither(c), "caption_safe": g_caption_safe(c), "label_layout": g_label_layout(c), "label_reveal": g_label_reveal(c),
        "scale_honesty": g_scale(c), "exaggeration_chip": g_exaggeration(c), "scale_measure": g_scale_measure(c), "parallax": g_parallax(c), "light_plan": g_light_plan(c), "depth_planes": g_depth_planes(c), "focal_light": g_focal_light(c),
        "file": g_file(c, mp4, need_audio=audio_report is not None),
    }
    if audio_report is not None:
        d = audio_report["detectors"]
        gates["audio_loudness"] = _ok(audio_report["loudness_ok"], f"{audio_report['lufs']:.1f} LUFS (target {audio_report['target_lufs']}), "
                                      f"true peak {audio_report['true_peak_db']:.1f} dB, 80 Hz high-pass on")
        gates["audio_beep"] = _ok(d["tonal_beep_mix"]["ok"] and d["tonal_beep_bed"]["ok"], f"steady tones found: {d['tonal_beep_mix']['events'] + d['tonal_beep_bed']['events']}")
        gates["audio_voice_doubling"] = _ok(d["voice_doubling"]["ok"], f"autocorrelation peak {d['voice_doubling'].get('peak')} at {d['voice_doubling'].get('lag_ms')} ms (5 to 300 ms searched)")
        gates["audio_hum"] = _ok(d["hum_mix"]["ok"], f"hum lines: {d['hum_mix']['lines']}")
        gates["audio_voice_schedule"] = _ok(d["voice_schedule"]["ok"] and not audio_report["voice_missing_files"],
                                            f"{d['voice_schedule']['scheduled']} voice files, each scheduled once; missing files {audio_report['voice_missing_files']}")
    from . import refgates as RG                   # G37 to G40 (hard) and W1 to W4 (warnings); G41 is scale_measure
    gates.update(RG.run(RG.Clip.from_ctx(c, mp4)))
    gates.update(story_gates(c))
    return gates, c
