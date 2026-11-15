"""Original procedural music, seeded. Every note is synthesized here from sines and filtered noise; nothing is sampled.

score(duration, mood, seed) -> float32 stereo [n, 2] at 48 kHz, peak about 0.5.
The piece is built in bars from a mood preset (tempo, chord loop, which voices play), with an arc that follows the
film: sparse opening, arp and bass join, a lift near the middle, and a last bar that lands on the first chord so
the short loops cleanly. Lowest written note stays above 80 Hz (the master has an 80 Hz high-pass)."""
import math

import numpy as np

from . import SR, band

# chord roots as semitones from the key root, quality: M, m, M7, m7, sus
MOODS = {
    "wonder": {"bpm": 84, "key": 57, "chords": [(0, "M"), (9, "m"), (5, "M"), (7, "sus")], "arp": "up", "drums": 0.0, "bell": 0.9, "pad": 1.0},
    "night": {"bpm": 72, "key": 57, "chords": [(0, "m"), (8, "M"), (3, "M"), (10, "M")], "arp": "updown", "drums": 0.0, "bell": 0.7, "pad": 1.1},
    "bright": {"bpm": 104, "key": 60, "chords": [(0, "M"), (7, "M"), (9, "m"), (5, "M")], "arp": "up", "drums": 0.7, "bell": 0.8, "pad": 0.7},
    "tense": {"bpm": 96, "key": 50, "chords": [(0, "m"), (8, "M"), (5, "m"), (7, "M")], "arp": "pulse", "drums": 0.5, "bell": 0.5, "pad": 0.9},
    "calm": {"bpm": 66, "key": 53, "chords": [(0, "M7"), (9, "m7"), (5, "M7"), (7, "sus")], "arp": "updown", "drums": 0.0, "bell": 1.0, "pad": 1.2},
}
QUAL = {"M": (0, 4, 7), "m": (0, 3, 7), "M7": (0, 4, 7, 11), "m7": (0, 3, 7, 10), "sus": (0, 5, 7)}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def _env(n, attack, release):
    e = np.ones(n, dtype=np.float32)
    a, r = min(n // 2, int(attack * SR)), min(n // 2, int(release * SR))
    if a > 0:
        e[:a] = np.linspace(0, 1, a) ** 1.5
    if r > 0:
        e[-r:] *= np.linspace(1, 0, r) ** 1.5
    return e


def pluck(f, dur, bright=1.0):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for k in range(1, 7):
        if f * k > 9000:
            break
        out += np.sin(2 * math.pi * f * k * t) * np.exp(-t * (2.6 + k * 2.4 / bright)) / k
    return (out * _env(len(t), 0.004, 0.03)).astype(np.float32)


def pad(f, dur, detune=0.0):
    t = np.arange(int(dur * SR)) / SR
    out = np.zeros_like(t)
    for cents in (-5 + detune, 0, 6 + detune):
        ff = f * 2 ** (cents / 1200)
        for k, amp in ((1, 1.0), (2, 0.32), (3, 0.16), (4, 0.07)):
            out += amp * np.sin(2 * math.pi * ff * k * t + cents)
    out *= 1 + 0.34 * np.sin(2 * math.pi * (2.3 + (f % 7) * 0.13) * t + f)      # shimmer: a pad never sits flat
    return (out / 4.6 * _env(len(t), min(0.7, dur * 0.3), min(0.9, dur * 0.35))).astype(np.float32)


def bell(f, dur):
    t = np.arange(int(dur * SR)) / SR
    out = np.sin(2 * math.pi * f * t) * np.exp(-t * 3.0) + 0.45 * np.sin(2 * math.pi * f * 2.76 * t) * np.exp(-t * 6.5) \
        + 0.22 * np.sin(2 * math.pi * f * 5.4 * t) * np.exp(-t * 11)
    return (out * _env(len(t), 0.003, 0.05)).astype(np.float32)


def bass(f, dur):
    t = np.arange(int(dur * SR)) / SR
    out = np.sin(2 * math.pi * f * t) + 0.35 * np.sin(2 * math.pi * 2 * f * t) + 0.12 * np.sin(2 * math.pi * 3 * f * t)
    return (out * np.exp(-t * 1.6) * _env(len(t), 0.008, 0.06)).astype(np.float32)


def kick():
    t = np.arange(int(0.22 * SR)) / SR
    f = 82 + 90 * np.exp(-t * 30)
    return (np.sin(2 * math.pi * np.cumsum(f) / SR) * np.exp(-t * 16)).astype(np.float32)


def hat(rng, dur=0.05):
    n = int(dur * SR)
    x = band(rng.standard_normal(n).astype(np.float32), lo=6500, hi=13000)
    return (x * np.exp(-np.arange(n) / SR * 70)).astype(np.float32)


def _put(buf, start, sig, gain=1.0, pan=0.0):
    i = int(start * SR)
    if i >= len(buf) or i < 0:
        return
    sig = sig[:len(buf) - i]
    l, r = math.cos((pan + 1) * math.pi / 4), math.sin((pan + 1) * math.pi / 4)
    buf[i:i + len(sig), 0] += sig * gain * l
    buf[i:i + len(sig), 1] += sig * gain * r


def score(duration, mood="wonder", seed=0):
    m = MOODS[mood]
    rng = np.random.default_rng(seed * 7919 + sum(map(ord, mood)))
    beat = 60.0 / m["bpm"]
    bar = 4 * beat
    nbars = int(math.ceil(duration / bar)) + 1
    n = int((duration + 2.5) * SR)
    buf = np.zeros((n, 2), dtype=np.float32)
    echo = np.zeros((n, 2), dtype=np.float32)
    key = m["key"]
    motif = [int(v) for v in rng.choice([0, 1, 2, 2, 3, 4], 8)]             # indices into a chord-scale ladder
    for b in range(nbars):
        t0 = b * bar
        frac = t0 / max(duration, 1e-6)
        root, q = m["chords"][b % len(m["chords"])]
        if frac >= 0.93:
            root, q = m["chords"][0]                                         # land on the first chord: loop seam
        tones = [key + root + iv for iv in QUAL[q]]
        lift = 1.0 if 0.42 <= frac < 0.82 else 0.0
        # pad: the whole bar, two registers
        for i, tone in enumerate(tones[:3]):
            _put(buf, t0, pad(hz(tone), bar * 1.08, detune=i), 0.11 * m["pad"], pan=(-0.5, 0.5, 0.0)[i])
        # bass: from 12% on, kept above 80 Hz
        if frac >= 0.12:
            bn = key + root - 12
            while hz(bn) < 84:
                bn += 12
            for k in ((0, 2) if m["arp"] != "pulse" else (0, 1, 2, 3)):
                _put(buf, t0 + k * beat, bass(hz(bn), beat * (1.8 if m["arp"] != "pulse" else 0.9)), 0.16)
        # arp: from 10% on, eighth notes
        if 0.10 <= frac < 0.95:
            ladder = [t + 12 for t in tones] + [tones[0] + 24]
            order = {"up": [0, 1, 2, 3, 2, 1, 2, 1], "updown": [0, 2, 1, 3, 1, 2, 0, 2], "pulse": [0, 0, 2, 0, 1, 0, 2, 0]}[m["arp"]]
            for k, idx in enumerate(order):
                if rng.random() < 0.1 and not lift:
                    continue
                note = pluck(hz(ladder[idx % len(ladder)]), beat * 0.9, 1.0 + 0.5 * lift)
                _put(buf, t0 + k * beat / 2, note, 0.085 + 0.02 * lift, pan=-0.35 if k % 2 else 0.35)
                _put(echo, t0 + k * beat / 2 + beat * 0.75, note, 0.03, pan=0.5 if k % 2 else -0.5)
        # bell melody: sparse, on a seeded motif, denser in the lift
        scale = sorted({t % 12 for t in tones} | {(tones[0] + 2) % 12, (tones[0] + 9) % 12})
        for k in range(8):
            if rng.random() < (0.22 + 0.25 * lift) * m["bell"] and (frac < 0.9 or k == 0):
                deg = scale[(motif[k] + b) % len(scale)]
                midi = 72 + deg + (12 if rng.random() < 0.2 else 0)
                _put(buf, t0 + k * beat / 2, bell(hz(midi), 1.4), 0.07, pan=0.25)
                _put(echo, t0 + k * beat / 2 + beat * 1.5, bell(hz(midi), 1.0), 0.02, pan=-0.3)
        # light drums in the lift for moods that have them
        if m["drums"] and frac >= 0.3 and frac < 0.93:
            for k in range(4):
                if k in (0, 2):
                    _put(buf, t0 + k * beat, kick(), 0.2 * m["drums"])
                _put(buf, t0 + k * beat + beat / 2, hat(rng), 0.05 * m["drums"], pan=0.2)
    buf += echo
    fade = int(1.2 * SR)
    end = int(duration * SR)
    buf[max(0, end - fade):end] *= np.linspace(1, 0.0, min(fade, end))[:, None] ** 0.8
    buf = buf[:end]
    buf[:int(0.05 * SR)] *= np.linspace(0, 1, int(0.05 * SR))[:, None]
    peak = float(np.abs(buf).max()) or 1.0
    return (buf * (0.5 / peak)).astype(np.float32)
