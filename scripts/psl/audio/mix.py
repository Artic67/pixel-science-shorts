"""Mix and master: narration centred, music ducked under it, effects, 80 Hz high-pass, limiter, -14 LUFS.

build(film, timeline, film_dir) writes audio/mix.wav plus stems, mix_plan.json and audio_report.json, and returns
the report. numpy does the mixing; ffmpeg only measures loudness (EBU R128)."""
import re
import subprocess
from pathlib import Path

import numpy as np

from .. import preset, read_json, write_json
from . import SR, db, highpass_butter, read_wav, write_wav
from . import detect, music, sfx

BUS_DB = {"voice": 0.0, "music": -15.0, "sfx": -13.0}


def loudness(path):
    """-> {"I": LUFS, "LRA": LU, "TP": dBTP} measured by ffmpeg ebur128."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-i", str(path), "-filter_complex", "ebur128=peak=true", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    tail = p.stderr[p.stderr.rfind("Summary:"):]
    out = {}
    for key in ("I", "LRA", "Peak"):
        m = re.search(rf"\b{key}:\s+(-?[\d.]+|-inf)", tail)
        out["TP" if key == "Peak" else key] = float(m.group(1)) if m and m.group(1) != "-inf" else -99.0
    return out


def _envelope(v, attack=0.06, release=0.35):
    """Smoothed 0..1 presence of the voice, for ducking."""
    win = int(0.03 * SR)
    n = len(v) // win
    rms = np.sqrt((v[:n * win].reshape(n, win) ** 2).mean(1))
    on = (rms > 0.012).astype(np.float32)
    k_a, k_r = max(1, int(attack / 0.03)), max(1, int(release / 0.03))
    lead = np.convolve(on, np.ones(k_a + 1), "full")[k_a:] > 0          # open slightly before the voice starts
    hold = np.convolve(lead.astype(np.float32), np.ones(k_r), "full")[:n] > 0
    env = np.convolve(hold.astype(np.float32), np.hanning(2 * k_r + 1) / np.hanning(2 * k_r + 1).sum(), "same")
    return np.interp(np.arange(len(v)), (np.arange(n) + 0.5) * win, env).astype(np.float32)


def limiter(x, ceiling_db=-1.5, look=0.004):
    thr = 10 ** (ceiling_db / 20)
    peak = np.abs(x).max(1) if x.ndim > 1 else np.abs(x)
    need = np.minimum(1.0, thr / np.maximum(peak, 1e-9))
    k = max(1, int(look * SR))
    pad = np.pad(need, (k, k), mode="edge")
    # running minimum over the look window, then a short smooth so gain changes never click
    mins = np.lib.stride_tricks.sliding_window_view(pad, 2 * k + 1).min(1)
    g = np.convolve(np.pad(mins, (k, k), mode="edge"), np.ones(2 * k + 1) / (2 * k + 1), "valid")
    g = np.minimum(g, need)
    return (x * (g[:, None] if x.ndim > 1 else g)).astype(np.float32), float(db(g.min()))


def plan_layers(film, tl):
    """The mix plan: every voice line once, the music bed, effects named in the film plus a whoosh on each whip."""
    layers = []
    for v in tl["voice"]:
        layers.append({"bus": "voice", "id": v["id"], "t": v["t"], "dur": v["dur"], "file": f"voice/{v['id']}.wav"})
    starts = {s["id"]: s["t"] for s in tl["scenes"]}
    for s in film["scenes"]:
        for i, fx in enumerate(s.get("sfx", [])):
            layers.append({"bus": "sfx", "id": f"{s['id']}.{fx['name']}{i}", "name": fx["name"], "t": round(starts[s["id"]] + fx["t"], 3),
                           "gain_db": float(fx.get("gain_db", 0.0)), "seed": i})
    for s in tl["scenes"][1:]:
        if s["transition"] in ("whip", "iris"):
            layers.append({"bus": "sfx", "id": f"{s['id']}.transition", "name": "whoosh", "t": max(0.0, s["t"] - 0.22),
                           "gain_db": -4.0, "seed": 1})
    a = film.get("audio", {})
    layers.append({"bus": "music", "id": "music", "t": 0.0, "mood": a.get("mood", "wonder"), "seed": int(a.get("seed", film.get("seed", 0))),
                   "gain_db": float(a.get("music_db", 0.0))})
    return {"duration": tl["duration"], "layers": layers}


def energy_envelope(cues, film, tl, n):
    """Music gain over time from film.json "audio": {"energy": [{"at": ..., "db": ...}]} (kit_version 3: the bed
    follows the story beats). at: seconds, a voice id ("v9", the start of that line) or a story beat id ("b6", the
    start of its first line). Linear between cues, held before the first and after the last. -> gain per sample."""
    if not cues:
        return None
    starts = {v["id"]: v["t"] for v in tl["voice"]}
    beat_first = {}
    for s in film.get("scenes", []):
        for v in s.get("voice", []):
            if isinstance(v, dict) and v.get("beat") and v["id"] in starts:
                beat_first.setdefault(v["beat"], starts[v["id"]])
    pts = []
    for c in cues:
        at = c.get("at")
        t = float(at) if isinstance(at, (int, float)) else starts.get(at, beat_first.get(at))
        if t is None:
            raise ValueError(f"audio.energy cue at {at!r}: not a time, a voice id or a beat id")
        pts.append((t, float(c.get("db", 0.0))))
    pts.sort()
    ts = np.arange(n) / SR
    db_curve = np.interp(ts, [p[0] for p in pts], [p[1] for p in pts])
    return (10 ** (db_curve / 20)).astype(np.float32)


def build(film, tl, film_dir, log=print):
    cfg = preset()["audio"]
    adir = Path(film_dir) / "audio"
    (adir / "stems").mkdir(parents=True, exist_ok=True)
    plan = plan_layers(film, tl)
    n = int(round(tl["duration"] * SR))
    voice = np.zeros(n, dtype=np.float32)
    fx = np.zeros(n, dtype=np.float32)
    bed = np.zeros((n, 2), dtype=np.float32)
    silent_voice = []
    for L in plan["layers"]:
        i = int(round(L["t"] * SR))
        if L["bus"] == "voice":
            path = adir / L["file"]
            if not path.exists():
                silent_voice.append(L["id"])
                continue
            a, sr = read_wav(path)
            a = a[:max(0, n - i)]
            voice[i:i + len(a)] += a
        elif L["bus"] == "sfx":
            a = sfx.make(L["name"], L.get("seed", 0)) * 10 ** ((BUS_DB["sfx"] + L.get("gain_db", 0)) / 20)
            a = a[:max(0, n - i)]
            fx[i:i + len(a)] += a
        else:
            m = music.score(tl["duration"], L["mood"], L["seed"]) * 10 ** ((BUS_DB["music"] + L.get("gain_db", 0) + 6) / 20)
            bed[:len(m)] += m[:n]
    energy = energy_envelope((film.get("audio") or {}).get("energy"), film, tl, n)
    if energy is not None:
        bed *= energy[:, None]
    duck = 10 ** (cfg["duck_db"] / 20)
    env = _envelope(voice)
    bed_ducked = bed * (1 - (1 - duck) * env)[:, None]
    mix = bed_ducked + (voice + fx)[:, None]
    mix = highpass_butter(mix, cfg["highpass_hz"])
    tmp = adir / "mix_pre.wav"
    out = adir / "mix.wav"
    gain, limited = 1.0, 0.0
    ceiling = cfg["true_peak_db"] - 0.6
    for attempt in range(8):                                # gain to -14 LUFS, limit, measure again
        y, limited = limiter(mix * gain, ceiling)
        write_wav(out, y)
        m = loudness(out)
        if m["I"] < -70:
            break
        err = cfg["lufs"] - m["I"]
        over = m["TP"] - (cfg["true_peak_db"] - 0.05)       # the limiter is sample-peak; inter-sample peaks can pass it
        if over > 0:
            ceiling -= over + 0.1
        if abs(err) <= 0.3 and over <= 0:
            break
        gain *= 10 ** (err / 20)
    tmp.unlink(missing_ok=True)
    write_wav(adir / "stems" / "voice.wav", voice)
    write_wav(adir / "stems" / "bed.wav", np.clip(bed_ducked + fx[:, None], -1, 1))
    det = detect.run_all(y, voice, bed_ducked + fx[:, None], plan, [v["id"] for v in tl["voice"]])
    voiced = env > 0.5
    v_rms = float(db(np.sqrt((voice[voiced] ** 2).mean()))) if voiced.any() else -99.0
    b_rms = float(db(np.sqrt((bed_ducked[voiced] ** 2).mean()))) if voiced.any() else -99.0
    report = {"file": "audio/mix.wav", "duration": tl["duration"], "lufs": m["I"], "lra": m["LRA"], "true_peak_db": m["TP"],
              "target_lufs": cfg["lufs"], "highpass_hz": cfg["highpass_hz"], "limiter_max_reduction_db": round(limited, 2),
              "duck_db": cfg["duck_db"], "voice_over_bed_db": round(v_rms - b_rms, 1), "voice_share_of_time": round(float(voiced.mean()), 3),
              "music": {k: next(L for L in plan["layers"] if L["bus"] == "music")[k] for k in ("mood", "seed")},
              "sfx": [{"name": L["name"], "t": L["t"]} for L in plan["layers"] if L["bus"] == "sfx"],
              "voice_lines": len(tl["voice"]), "voice_missing_files": silent_voice, "detectors": det,
              "loudness_ok": abs(m["I"] - cfg["lufs"]) <= 1.0 and m["TP"] <= cfg["true_peak_db"] + 0.05}
    report["ok"] = bool(det["ok"] and report["loudness_ok"] and not silent_voice)
    write_json(adir / "mix_plan.json", plan)
    write_json(adir / "audio_report.json", report)
    log(f"  audio: {m['I']:.1f} LUFS, true peak {m['TP']:.1f} dB, voice over bed {report['voice_over_bed_db']} dB, detectors {'ok' if det['ok'] else 'FAIL'}")
    return report
