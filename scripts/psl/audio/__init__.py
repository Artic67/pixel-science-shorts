"""Audio chain: narration (tts), procedural music and effects, mix, master, detectors. 48 kHz float32 throughout."""
import wave

import numpy as np

SR = 48000


def read_wav(path):
    """-> (float32 array [n] or [n, 2], sample rate). 16-bit PCM only (everything this kit writes)."""
    with wave.open(str(path), "rb") as w:
        n, ch, sr, sw = w.getnframes(), w.getnchannels(), w.getframerate(), w.getsampwidth()
        raw = w.readframes(n)
    if sw != 2:
        raise ValueError(f"{path}: only 16-bit WAV is read here")
    a = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768.0
    return (a.reshape(-1, ch) if ch > 1 else a), sr


def write_wav(path, a, sr=SR):
    a = np.clip(np.asarray(a, dtype=np.float32), -1.0, 1.0)
    pcm = (a * 32767.0).round().astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1 if pcm.ndim == 1 else pcm.shape[1])
        w.setsampwidth(2)
        w.setframerate(sr)
        w.writeframes(pcm.tobytes())


def resample(a, sr_from, sr_to=SR):
    """Band-limited resample by zero-padding or truncating the spectrum (exact for these short clips)."""
    if sr_from == sr_to or len(a) == 0:
        return a.astype(np.float32)
    n_out = int(round(len(a) * sr_to / sr_from))
    spec = np.fft.rfft(a)
    out = np.zeros(n_out // 2 + 1, dtype=np.complex128)
    k = min(len(spec), len(out))
    out[:k] = spec[:k]
    return (np.fft.irfft(out, n_out) * (n_out / len(a))).astype(np.float32)


def db(x):
    return 20 * np.log10(np.maximum(np.abs(x), 1e-12))


def band(a, lo=None, hi=None, sr=SR, soft=0.15):
    """Zero-phase FFT band filter with raised-cosine edges (soft = edge width as a share of the corner)."""
    n = len(a)
    spec = np.fft.rfft(a, axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    g = np.ones_like(f)
    if lo:
        w = lo * soft
        g *= np.clip((f - (lo - w)) / (2 * w), 0, 1) ** 2 * (3 - 2 * np.clip((f - (lo - w)) / (2 * w), 0, 1))
    if hi:
        w = hi * soft
        x = np.clip(((hi + w) - f) / (2 * w), 0, 1)
        g *= x * x * (3 - 2 * x)
    if spec.ndim > 1:
        g = g[:, None]
    return np.fft.irfft(spec * g, n, axis=0).astype(np.float32)


def highpass_butter(a, fc=80.0, sr=SR, order=2):
    """Zero-phase Butterworth-shaped high-pass applied in the frequency domain (12 dB/oct per order pair)."""
    n = len(a)
    spec = np.fft.rfft(a, axis=0)
    f = np.fft.rfftfreq(n, 1 / sr)
    g = 1.0 / np.sqrt(1.0 + (fc / np.maximum(f, 1e-6)) ** (2 * order))
    if spec.ndim > 1:
        g = g[:, None]
    return np.fft.irfft(spec * g, n, axis=0).astype(np.float32)
