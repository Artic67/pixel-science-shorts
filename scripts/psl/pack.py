"""Review pack: what the manager and the independent reviewer look at instead of the whole film.

review/
  sheets/sheet_NN.png      contact sheets: frames at 0.5 s steps around every scene cut and every caption or
                           annotation change, each cell stamped with its time
  keyframes/<scene>.png    one keyframe per scene (x2)
  style/<scene>.png        the keyframe beside the reference screenshots, when a refs folder is available
  crops/<scene>_<id>.png   100% crops (output pixels) of every annotation
  qc_report.md / .json     every gate with its numbers
  audio_report.md          loudness, detectors, voice schedule
  fact_ledger.md           every number, its unit, type, source and re-run arithmetic
  pack.json                index with the pack hash (review files must quote it, so a stale review cannot pass)"""
import hashlib
import os
from pathlib import Path

import numpy as np
from PIL import Image

from . import ROOT, read_json, write_json
from .font import draw_text, font
from .palette import Palette
from .render import film_frames


def refs_dir():
    for c in (os.environ.get("PIXELSCI_REFS"), Path.home() / ".pixelsci" / "refs", ROOT.parent / "refs" / "bsl"):
        if c and Path(c).is_dir() and any(Path(c).iterdir()):
            return Path(c)
    return None


def _stamp(rgb, text, pal):
    out = rgb.copy()
    out[-11:, :60] = (out[-11:, :60] * 0.35).astype(np.uint8)
    draw_text(out, text, 3, out.shape[0] - 8, pal.c("cream1"), font("label8"))
    return out


def event_times(tl, metas):
    ev = set()
    for s in tl["scenes"]:
        ev.add(round(s["t"], 2))
        for n_t, label in metas[s["id"]]["events"]:
            if label.startswith("annotation"):
                ev.add(round(s["t"] + n_t, 2))
    for c in tl["captions"]:
        ev.add(round(c["t"], 2))
        ev.add(round(c.get("reveal_t", c["t"]), 2))
    times = set()
    for e in ev:
        for d in (-0.5, 0.0, 0.5):
            t = e + d
            if 0 <= t < tl["duration"]:
                times.add(round(t * 4) / 4)
    return sorted(times)


def scene_hashes(final, tl):
    """Per-scene render hash for scene-scoped re-review: the final frames of the scene's span (captions and
    transitions included) plus its caption texts. -> [{"id", "t", "dur", "hash"}] in film order."""
    fps, out = tl["fps"], []
    for s in tl["scenes"]:
        a = int(round(s["t"] * fps))
        h = hashlib.sha1(final[a:a + s["frames"]].tobytes())
        h.update(str([(c["text"], round(c["t"] - s["t"], 3), round(c["end"] - s["t"], 3)) for c in tl["captions"] if c["scene"] == s["id"]]).encode())
        out.append({"id": s["id"], "t": round(s["t"], 3), "dur": round(s["dur"], 3), "hash": h.hexdigest()[:12]})
    return out


def scoped(film_dir, scene_ids, name="scoped"):
    """Scene-filtered review pack in review/<name>/: contact sheets cut down to the cells of the given scenes, their
    keyframes, annotation crops and motion strips, and a pack.json with "scope". The whole-film sheets stay in
    review/sheets/ for the meaning audit. -> the scoped index. Saves the reviewer from reading unchanged scenes."""
    import json
    import shutil
    rdir = Path(film_dir) / "review"
    idx = json.loads((rdir / "pack.json").read_text(encoding="utf-8"))
    want = list(scene_ids)
    span = {s["id"]: (s["t"], s["t"] + s["dur"]) for s in idx["scenes"]}
    out = rdir / name
    if out.exists():
        shutil.rmtree(out)
    for sub in ("sheets", "keyframes", "crops", "motion"):
        (out / sub).mkdir(parents=True)
    cells = []
    for sh in idx["sheets"]:
        im = Image.open(rdir / sh["file"]).convert("RGB")
        for k, t in enumerate(sh.get("cell_t", [])):
            if any(span[s][0] - 1e-6 <= t < span[s][1] for s in want if s in span):
                x, y = (k % 6) * 274, (k // 6) * 484
                cells.append(im.crop((x, y, x + 270, y + 480)))
    sheets = []
    for i in range(0, len(cells), 18):
        chunk = cells[i:i + 18]
        r = (len(chunk) + 5) // 6
        sheet = Image.new("RGB", (6 * 274 - 4, r * 484 - 4), (8, 8, 12))
        for k, c in enumerate(chunk):
            sheet.paste(c, ((k % 6) * 274, (k // 6) * 484))
        nm = f"sheets/sheet_{len(sheets) + 1:02d}.png"
        sheet.save(out / nm)
        sheets.append(nm)
    keep = {"keyframes": [], "crops": [], "motion": []}
    for key in keep:
        for row in idx.get(key, []):
            if row["scene"] in want:
                shutil.copy(rdir / row["file"], out / row["file"])
                keep[key].append(row)
    sub = {"pack": idx["pack"], "scope": want, "scenes": [s for s in idx["scenes"] if s["id"] in want],
           "sheets": sheets, "film_sheets": [f"../{s['file']}" for s in idx["sheets"]], **keep}
    (out / "pack.json").write_text(json.dumps(sub, indent=1), encoding="utf-8")
    return sub


def build(film, tl, paths, film_dir, gates=None, ctx=None, audio_report=None, facts_rows=None, log=print):
    from .render import load_scene
    pal = Palette()
    rdir = Path(film_dir) / "review"
    for sub in ("sheets", "keyframes", "style", "crops"):
        (rdir / sub).mkdir(parents=True, exist_ok=True)
        for old in (rdir / sub).glob("*.png"):
            old.unlink()
    fps = tl["fps"]
    metas = {s["id"]: load_scene(paths[s["id"]])[1] for s in tl["scenes"]}
    final = ctx.final if ctx is not None else np.stack([fr for _, fr in film_frames(film, tl, paths, True, pal)])
    # contact sheets
    times = event_times(tl, metas)
    cols, rows_per = 6, 3
    cells = [(t, _stamp(pal.rgb[final[min(len(final) - 1, int(round(t * fps)))]], f"{t:05.2f}", pal)) for t in times]
    sheets = []
    for i in range(0, len(cells), cols * rows_per):
        chunk = cells[i:i + cols * rows_per]
        r = (len(chunk) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * 274 - 4, r * 484 - 4), (8, 8, 12))
        for k, (t, rgb) in enumerate(chunk):
            sheet.paste(Image.fromarray(rgb), ((k % cols) * 274, (k // cols) * 484))
        name = f"sheets/sheet_{len(sheets) + 1:02d}.png"
        sheet.save(rdir / name)
        sheets.append({"file": name, "from_s": chunk[0][0], "to_s": chunk[-1][0], "cells": len(chunk),
                       "cell_t": [round(float(t), 3) for t, _ in chunk]})
    # keyframes, style comparisons, annotation crops
    refs = refs_dir()
    ref_imgs = [Image.open(p).convert("RGB") for p in sorted(refs.iterdir())[:3] if p.suffix.lower() in (".webp", ".png", ".jpg")] if refs else []
    keyframes, crops = [], []
    for s in tl["scenes"]:
        start = int(round(s["t"] * fps))
        scene = next(x for x in film["scenes"] if x["id"] == s["id"])
        kt = scene.get("keyframe_t", s["dur"] * 0.6)
        caps = [c for c in tl["captions"] if c["scene"] == s["id"]]
        if caps and "keyframe_t" not in scene:                 # prefer a moment with a caption and an annotation up
            kt = min(s["dur"] - 0.1, (caps[0]["t"] + min(caps[0]["end"], caps[0]["t"] + 2.0)) / 2 - s["t"] + 0.3)
            notes = scene.get("annotations", [])
            if notes:
                kt = min(s["dur"] - 0.1, max(kt, notes[0]["t"][0] + 0.8))
        kf = pal.rgb[final[min(len(final) - 1, start + int(kt * fps))]]
        im = Image.fromarray(kf).resize((540, 960), Image.NEAREST)
        im.save(rdir / "keyframes" / f"{s['id']}.png")
        keyframes.append({"scene": s["id"], "file": f"keyframes/{s['id']}.png", "t": round(s["t"] + kt, 2), "archetype": s["archetype"]})
        if ref_imgs:                                   # one composite per scene: references left, our keyframe right
            h = 960
            parts = [r.resize((int(r.width * h / r.height), h), Image.LANCZOS) for r in ref_imgs] + [im]
            sheet = Image.new("RGB", (sum(p.width for p in parts) + 8 * (len(parts) - 1) + 16, h), (8, 8, 12))
            x = 0
            for k, p_ in enumerate(parts):
                if k == len(parts) - 1:
                    x += 16                                # a wider gap before ours
                sheet.paste(p_, (x, 0))
                x += p_.width + 8
            k = min(1.0, 1568 / max(sheet.size))           # longest side at most 1568 px
            sheet = sheet.resize((int(sheet.width * k), int(sheet.height * k)), Image.LANCZOS)
            sheet.save(rdir / "style" / f"{s['id']}.png")
        seen = set()
        for f, items in sorted(metas[s["id"]]["text_log"].items(), key=lambda kv: -int(kv[0])):
            for nid, box, text in items:
                if nid in seen:
                    continue
                seen.add(nid)
                fr = pal.rgb[final[min(len(final) - 1, start + int(f))]]
                x0, y0 = max(0, box[0] - 24), max(0, box[1] - 24)
                x1, y1 = min(270, box[2] + 24), min(480, box[3] + 24)
                crop = Image.fromarray(fr[y0:y1, x0:x1]).resize(((x1 - x0) * 4, (y1 - y0) * 4), Image.NEAREST)
                name = f"crops/{s['id']}_{nid}.png"
                crop.save(rdir / name)
                crops.append({"scene": s["id"], "annotation": nid, "text": text, "file": name})
    # motion strips: 12 frames at 0.25 s steps and the frame-difference curve of the whole scene
    (rdir / "motion").mkdir(exist_ok=True)
    for old in (rdir / "motion").glob("*.png"):
        old.unlink()
    lum_lut = pal.rgb.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    motion = []
    for s in tl["scenes"]:
        start, n = int(round(s["t"] * fps)), s["frames"]
        t0 = max(0.0, min(s["dur"] - 3.0, s["dur"] * 0.25))
        cell_w, cell_h = 130, 231
        sheet = Image.new("RGB", (12 * cell_w + 8, cell_h + 150), (8, 8, 12))
        picks = []
        for k in range(12):
            f = min(n - 1, int(round((t0 + k * 0.25) * fps)))
            picks.append(f)
            fr = Image.fromarray(pal.rgb[final[start + f]]).resize((cell_w - 2, cell_h), Image.NEAREST)
            sheet.paste(fr, (4 + k * cell_w, 0))
        L = lum_lut[final[start:start + n]]
        d = np.abs(np.diff(L, axis=0)).mean((1, 2))
        arr = np.array(sheet)
        y0, ph, W_ = cell_h + 14, 110, 12 * cell_w
        arr[y0 + ph, 4:4 + W_] = (90, 90, 110)
        top = max(1.5, float(d.max()))
        for i, v in enumerate(d):
            x = 4 + int(i / max(1, len(d) - 1) * (W_ - 1))
            hbar = int(min(1.0, v / top) * ph)
            arr[y0 + ph - hbar:y0 + ph, x:x + max(1, W_ // len(d))] = (237, 177, 89)
        for f in picks:                                           # marks where the 12 frames sit on the curve
            x = 4 + int(f / max(1, len(d) - 1) * (W_ - 1))
            arr[y0 + ph + 2:y0 + ph + 8, x:x + 2] = (246, 245, 248)
        draw_text(arr, f"FRAME DIFFERENCE PER FRAME, 0 TO {top:.1f} OF 255. SCENE {s['id'].upper()}, {s['dur']:.1f} S. WHITE TICKS: THE 12 FRAMES ABOVE ({t0:.2f} S ON, 0.25 S STEPS)",
                  6, y0 + ph + 14, pal.c("cream1"), font("label8"))
        Image.fromarray(arr).save(rdir / "motion" / f"{s['id']}.png")
        motion.append({"scene": s["id"], "file": f"motion/{s['id']}.png", "from_s": round(t0, 2), "mean_diff": round(float(d.mean()), 2)})
    h = hashlib.sha1()
    h.update(final.tobytes())
    h.update(str(tl["captions"]).encode())
    pack_hash = h.hexdigest()[:12]
    scene_rows = scene_hashes(final, tl)
    # reports
    if gates is not None:
        write_json(rdir / "qc_report.json", {"pack": pack_hash, "ok": all(g["ok"] for g in gates.values()), "gates": gates})
        lines = ["# QC report", "", f"Pack `{pack_hash}`. {sum(g['ok'] for g in gates.values())} of {len(gates)} automatic gates pass.", "",
                 "| Gate | Result | Detail |", "|---|---|---|"]
        for name, g in gates.items():
            lines.append(f"| {name} | {'pass' if g['ok'] else '**FAIL**'} | {g['detail'].replace('|', '/')} |")
        (rdir / "qc_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if audio_report is not None:
        a = audio_report
        d = a["detectors"]
        lines = ["# Audio report", "", f"- Loudness: {a['lufs']:.1f} LUFS integrated (target {a['target_lufs']}), range {a['lra']:.1f} LU, true peak {a['true_peak_db']:.1f} dB",
                 f"- High-pass {a['highpass_hz']} Hz, limiter worked up to {abs(a['limiter_max_reduction_db']):.1f} dB, music ducks {abs(a['duck_db']):.0f} dB under the voice",
                 f"- Voice sits {a['voice_over_bed_db']} dB over the bed while speaking; voice is {a['voice_share_of_time'] * 100:.0f}% of the runtime",
                 f"- Music: mood {a['music']['mood']}, seed {a['music']['seed']} (synthesized, original)",
                 f"- Effects (filtered noise): {', '.join(f'{x['name']} at {x['t']:.1f} s' for x in a['sfx']) or 'none'}", "",
                 "| Detector | Result | Evidence |", "|---|---|---|",
                 f"| tonal beep | {'pass' if d['tonal_beep_mix']['ok'] and d['tonal_beep_bed']['ok'] else 'FAIL'} | {d['tonal_beep_mix']['events'] + d['tonal_beep_bed']['events']} |",
                 f"| voice doubling (5 to 300 ms) | {'pass' if d['voice_doubling']['ok'] else 'FAIL'} | peak {d['voice_doubling'].get('peak')} at {d['voice_doubling'].get('lag_ms')} ms |",
                 f"| 50/55/60 Hz hum | {'pass' if d['hum_mix']['ok'] else 'FAIL'} | {d['hum_mix']['lines']} |",
                 f"| each voice file once | {'pass' if d['voice_schedule']['ok'] else 'FAIL'} | {d['voice_schedule']['scheduled']} scheduled, twice {d['voice_schedule']['twice']}, missing {d['voice_schedule']['missing']} |"]
        (rdir / "audio_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    if facts_rows is not None:
        lines = ["# Fact ledger", "", "| Id | Statement | Value | Unit | Type | Arithmetic | Source |", "|---|---|---|---|---|---|---|"]
        for r in facts_rows:
            lines.append(f"| {r['id']} | {r['statement'].replace('|', '/')} | {r['value'] if r['value'] is not None else ''} | {r['unit']} | {r['type']} | {r['check']} | {r['source']} |")
        (rdir / "fact_ledger.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    index = {"pack": pack_hash, "duration": tl["duration"], "scenes": scene_rows, "sheets": sheets, "keyframes": keyframes, "crops": crops,
             "motion": motion, "refs_available": bool(ref_imgs), "style_sheets": [f"style/{s['id']}.png" for s in tl["scenes"]] if ref_imgs else [],
             "reports": ["qc_report.md", "audio_report.md", "fact_ledger.md"],
             "ending": film.get("ending", "loop"), "hold_s": 1.0 if film.get("ending") == "hold" else 0.0}
    write_json(rdir / "pack.json", index)
    log(f"  review pack {pack_hash}: {len(sheets)} contact sheets ({len(cells)} frames), {len(keyframes)} keyframes, {len(crops)} annotation crops")
    return index
