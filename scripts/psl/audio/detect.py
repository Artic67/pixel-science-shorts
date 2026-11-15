"""Audio detectors that fail the build: tonal beep, voice doubling, mains hum, voice schedule.

Each returns {"ok": bool, ...evidence}. They run on the stems and the mix that mix.py writes."""
import numpy as np

from . import SR, band, db


def _mono(x):
    return x.mean(1) if x.ndim > 1 else x


def tonal_beep(x, sr=SR, min_s=0.5, prominence_db=20.0, level_db=-50.0, flat_db=1.5):
    """A steady pure tone between 300 Hz and 8 kHz: one spectral line that stands prominence_db above its third-octave
    surroundings and holds its level within flat_db for min_s or longer. Music notes here decay or shimmer and
    speech moves; a test tone, a stuck oscillator or a codec whine does neither."""
    x = _mono(x)
    n, hop = 4096, 1024
    if len(x) < n * 2:
        return {"ok": True, "events": []}
    win = np.hanning(n).astype(np.float32)
    frames = 1 + (len(x) - n) // hop
    idx = np.arange(n)[None, :] + hop * np.arange(frames)[:, None]
    f = np.fft.rfftfreq(n, 1 / sr)
    sel = np.where((f >= 300) & (f <= 8000))[0]
    lo, hi = max(0, sel[0] - 12), sel[-1] + 120
    P = np.empty((frames, hi - lo), dtype=np.float32)
    for i in range(0, frames, 256):
        sp = np.abs(np.fft.rfft(x[idx[i:i + 256]] * win, axis=1)[:, lo:hi]) ** 2
        P[i:i + 256] = 10 * np.log10(sp / (win.sum() ** 2 / 4) + 1e-20)
    need = int(np.ceil(min_s * sr / hop))
    events = []
    loud = (P > level_db).sum(0) >= need
    for j in np.where(loud)[0]:
        fb = f[lo + j]
        if fb < 300 or fb > 8000:
            continue
        w = max(6, int(j + lo) // 8)                         # about a third of an octave, in bins
        col = P[:, j]
        nb = np.concatenate([P[:, max(0, j - w):max(0, j - 3)], P[:, j + 4:j + w]], axis=1)
        peak = (col >= P[:, max(0, j - 1)]) & (col >= P[:, min(P.shape[1] - 1, j + 1)])
        hit = peak & (col > level_db) & (col - np.median(nb, axis=1) > prominence_db)
        start = None
        for i in range(frames + 1):
            on = i < frames and hit[i]
            if on and start is None:
                start = i
            if not on and start is not None:
                if i - start >= need:
                    seg = col[start:i]
                    # longest stretch inside the run whose level stays within flat_db
                    k0 = 0
                    for k1 in range(len(seg)):
                        while seg[k0:k1 + 1].max() - seg[k0:k1 + 1].min() > flat_db:
                            k0 += 1
                        if k1 - k0 + 1 >= need:
                            events.append({"t": round((start + k0) * hop / sr, 2), "dur": round((k1 - k0 + 1) * hop / sr, 2),
                                           "hz": round(float(fb), 1), "level_db": round(float(seg[k0:k1 + 1].mean()), 1)})
                            break
                start = None
    events.sort(key=lambda e: e["t"])
    return {"ok": not events, "events": events[:10]}


def voice_doubling(voice, sr=SR, lo_ms=5.0, hi_ms=300.0):
    """The same speech mixed twice a few milliseconds apart shows as a narrow autocorrelation peak at that delay.
    Normalized autocorrelation of the voice stem, lags 5 to 300 ms. Above 15 ms speech has no periodicity of its
    own, so a plain threshold works; from 5 to 15 ms the pitch period lives there too, so the peak must also stand
    out from its neighbourhood (an echo peak is a fraction of a millisecond wide, pitch is a broad bump)."""
    v = _mono(voice)
    if len(v) < sr or float(np.abs(v).max()) < 1e-4:
        return {"ok": True, "peak": 0.0, "lag_ms": 0.0, "note": "no voice"}
    v = band(v, 250, 5000, sr)
    nfft = 1 << int(np.ceil(np.log2(len(v) * 2)))
    S = np.fft.rfft(v, nfft)
    r = np.fft.irfft(S * np.conj(S), nfft)
    r = r / (r[0] + 1e-20)
    a, b = int(lo_ms * sr / 1000), int(hi_ms * sr / 1000)
    seg = r[a:b]
    half = int(0.0015 * sr)
    guard = int(0.0003 * sr)
    best = (0.0, 0.0, 0.0)
    cand = np.argsort(seg)[-200:]
    for i in cand:
        lag = a + i
        nb = np.concatenate([r[max(1, lag - half):lag - guard], r[lag + guard:lag + half]])
        sharp = float(seg[i] - np.median(nb))
        lag_ms = lag * 1000 / sr
        score = float(seg[i]) if lag_ms >= 15 else min(float(seg[i]), sharp + 0.1)
        if score > best[0]:
            best = (score, lag_ms, sharp)
    thr = 0.3
    bad = best[0] > thr and best[2] > 0.2
    return {"ok": not bad, "peak": round(best[0], 3), "lag_ms": round(best[1], 2), "sharpness": round(best[2], 3), "threshold": thr}


def hum(x, sr=SR, lines=(50.0, 55.0, 60.0), ratio_db=12.0, level_db=-62.0, share=0.6):
    """Mains-style hum: a narrow line at 50, 55 or 60 Hz that stands above its neighbours most of the time."""
    x = _mono(x)
    n = sr * 2
    if len(x) < n * 2:
        return {"ok": True, "lines": []}
    hop = n // 2
    frames = 1 + (len(x) - n) // hop
    win = np.hanning(n).astype(np.float32)
    f = np.fft.rfftfreq(n, 1 / sr)
    found = []
    spec = np.empty((frames, int(np.searchsorted(f, 90.0))), dtype=np.float64)
    for i in range(frames):
        seg = x[i * hop:i * hop + n] * win
        spec[i] = np.abs(np.fft.rfft(seg)[:spec.shape[1]]) ** 2
    fl = f[:spec.shape[1]]
    for f0 in lines:
        line = spec[:, (fl >= f0 - 1.0) & (fl <= f0 + 1.0)].max(1)
        nb = np.median(spec[:, ((fl >= f0 - 12) & (fl <= f0 - 3.5)) | ((fl >= f0 + 3.5) & (fl <= f0 + 12))], axis=1) + 1e-20
        lvl = 10 * np.log10(line / (win.sum() ** 2 / 4) + 1e-20)
        on = (10 * np.log10(line / nb) > ratio_db) & (lvl > level_db)
        if on.mean() > share:
            found.append({"hz": f0, "share_of_time": round(float(on.mean()), 2), "level_db": round(float(np.median(lvl)), 1)})
    return {"ok": not found, "lines": found}


def schedule(plan, voice_ids):
    """Every voice file of the film is scheduled exactly once in the mix plan."""
    used = [L["id"] for L in plan["layers"] if L["bus"] == "voice"]
    twice = sorted({i for i in used if used.count(i) > 1})
    missing = sorted(set(voice_ids) - set(used))
    extra = sorted(set(used) - set(voice_ids))
    overlap = []
    v = sorted((L for L in plan["layers"] if L["bus"] == "voice"), key=lambda L: L["t"])
    for p, q in zip(v, v[1:]):
        if q["t"] < p["t"] + p["dur"] - 0.02:
            overlap.append([p["id"], q["id"]])
    return {"ok": not (twice or missing or extra or overlap), "scheduled": len(used), "twice": twice, "missing": missing,
            "unknown": extra, "overlapping": overlap}


def run_all(mix, voice_stem, bed_stem, plan, voice_ids):
    out = {"tonal_beep_mix": tonal_beep(mix), "tonal_beep_bed": tonal_beep(bed_stem),
           "voice_doubling": voice_doubling(voice_stem), "hum_mix": hum(mix), "voice_schedule": schedule(plan, voice_ids)}
    out["ok"] = all(v["ok"] for v in out.values())
    return out
