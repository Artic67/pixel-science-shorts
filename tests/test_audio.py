import shutil

import numpy as np
import pytest

from psl.audio import SR, detect, mix, music, sfx


def _speechlike(seconds=6.0, seed=0):
    """Noise bursts with a moving formant: enough like speech for the doubling detector, no TTS needed."""
    rng = np.random.default_rng(seed)
    n = int(seconds * SR)
    t = np.arange(n) / SR
    carrier = np.sin(2 * np.pi * np.cumsum(110 + 25 * np.sin(2 * np.pi * 0.7 * t) + 15 * rng.standard_normal(n).cumsum() / 400) / SR)
    x = (carrier * 0.5 + rng.standard_normal(n) * 0.5)
    env = (np.sin(2 * np.pi * 3.1 * t + rng.random()) > -0.2) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.4 * t) ** 2)
    return (x * env * 0.3).astype(np.float32)


def test_music_is_seeded_and_passes_the_detectors():
    a = music.score(16, "wonder", 3)
    b = music.score(16, "wonder", 3)
    c = music.score(16, "wonder", 4)
    assert a.shape == (16 * SR, 2) and np.array_equal(a, b) and not np.array_equal(a, c)
    assert detect.tonal_beep(a)["ok"] and detect.hum(a)["ok"]
    spec = np.abs(np.fft.rfft(a.mean(1)))
    f = np.fft.rfftfreq(len(a), 1 / SR)
    assert spec[f < 70].max() < 0.05 * spec.max(), "nothing is written under 80 Hz"


@pytest.mark.parametrize("mood", sorted(music.MOODS))
def test_every_mood_renders(mood):
    m = music.score(8, mood, 1)
    assert np.isfinite(m).all() and 0.3 < np.abs(m).max() <= 0.51


def test_beep_detector():
    m = music.score(10, "calm", 2).mean(1)
    assert detect.tonal_beep(m)["ok"]
    t = np.arange(SR) / SR
    m[3 * SR:4 * SR] += 0.05 * np.sin(2 * np.pi * 1000 * t)
    r = detect.tonal_beep(m)
    assert not r["ok"] and abs(r["events"][0]["hz"] - 1000) < 15


def test_sfx_are_noise_without_tones():
    for name in sfx.NAMES:
        x = sfx.make(name, 1)
        assert np.isfinite(x).all() and abs(np.abs(x).max() - 1.0) < 1e-5
        assert abs(x[0]) < 0.05 and abs(x[-1]) < 0.05, f"{name} starts and ends at silence"
        long = np.concatenate([x, np.zeros(SR, dtype=np.float32)] * 3)
        assert detect.tonal_beep(long)["ok"], name


def test_voice_doubling_detector():
    v = _speechlike()
    assert detect.voice_doubling(v)["ok"]
    for ms in (8, 40, 250):
        d = int(ms * SR / 1000)
        dbl = v.copy()
        dbl[d:] += v[:-d]
        r = detect.voice_doubling(dbl)
        assert not r["ok"] and abs(r["lag_ms"] - ms) < 1.0, ms


def test_hum_detector():
    m = music.score(10, "wonder", 1).mean(1)
    assert detect.hum(m)["ok"]
    t = np.arange(len(m)) / SR
    assert not detect.hum(m + 0.01 * np.sin(2 * np.pi * 55 * t))["ok"]
    assert not detect.hum(m + 0.01 * np.sin(2 * np.pi * 50 * t))["ok"]


def test_schedule_detector():
    plan = {"layers": [{"bus": "voice", "id": "v1", "t": 0.0, "dur": 2.0}, {"bus": "voice", "id": "v2", "t": 2.2, "dur": 2.0}]}
    assert detect.schedule(plan, ["v1", "v2"])["ok"]
    assert detect.schedule(plan, ["v1", "v2", "v3"])["missing"] == ["v3"]
    twice = {"layers": plan["layers"] + [{"bus": "voice", "id": "v1", "t": 5.0, "dur": 2.0}]}
    assert detect.schedule(twice, ["v1", "v2"])["twice"] == ["v1"]
    over = {"layers": [{"bus": "voice", "id": "v1", "t": 0.0, "dur": 2.0}, {"bus": "voice", "id": "v2", "t": 1.0, "dur": 2.0}]}
    assert detect.schedule(over, ["v1", "v2"])["overlapping"] == [["v1", "v2"]]


def test_limiter_holds_the_ceiling():
    x = np.zeros((SR, 2), dtype=np.float32)
    x[1000:1200] = 1.4
    y, red = mix.limiter(x, -1.5)
    assert np.abs(y).max() <= 10 ** (-1.5 / 20) + 1e-4 and red < 0


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")
def test_mix_reaches_minus_14_lufs(tmp_path):
    from conftest import tiny_film
    from psl import spec
    from psl.audio import write_wav
    film = tiny_film()
    vdir = tmp_path / "audio" / "voice"
    vdir.mkdir(parents=True)
    voice = {}
    for i, vid in enumerate(("v1", "v2", "v3")):
        clip = _speechlike(2.0, i)
        write_wav(vdir / f"{vid}.wav", clip)
        voice[vid] = {"dur": 2.0, "lead": 0.0, "trail": 0.0}
    res, tl = spec.resolve(film, voice)
    rep = mix.build(res, tl, tmp_path, log=lambda *_: None)
    assert abs(rep["lufs"] + 14.0) <= 1.0 and rep["true_peak_db"] <= -0.95
    assert rep["detectors"]["voice_schedule"]["ok"] and rep["ok"], rep["detectors"]
    assert rep["voice_over_bed_db"] > 6
