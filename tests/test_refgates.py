"""Synthetic pass and fail frames for the phase 3 gates (G37 to G40, W1 to W4) and the ring-step glow detector."""
import numpy as np
import pytest

from psl import refgates as RG
from psl.palette import Palette

H, W, FPS = 480, 270, 24


@pytest.fixture(scope="module")
def pal():
    return Palette()


def frames(pal, n=48, bg="navy"):
    return np.full((n, H, W), pal.index[bg], np.uint8)


def clip(pal, fr, **kw):
    return RG.Clip(fr, pal, FPS, cap_rows=(37, 91), **kw)


# ---------------- G37
def test_g37_pass_and_fail(pal):
    fr = frames(pal)
    fr[0, 50:58, 40:80] = pal.inks[0]
    assert RG.g37_caption_start(clip(pal, fr, captions=[{"t": 0, "end": 2, "text": "A"}]))["ok"]
    fr2 = frames(pal)
    fr2[10:, 50:58, 40:80] = pal.inks[0]
    r = RG.g37_caption_start(clip(pal, fr2, captions=[{"t": 0.4, "end": 2, "text": "A"}]))
    assert not r["ok"] and r["severity"] == "hard"


# ---------------- G38 (structured motion)
def moving(pal, n=120, step=2):
    fr = frames(pal, n)
    for f in range(n):
        x = 20 + (f * step) % 200
        fr[f, 200:230, x:x + 30] = pal.index["gold"]
    return fr


def rainy_still(pal, n=240, streaks=80):
    """A still scene with 1 px rain streaks that move every frame: many pixels change, nothing coherent moves."""
    fr = frames(pal, n)
    fr[:, 250:400, 40:200] = pal.index["slate2"]
    rng = np.random.default_rng(5)
    for f in range(n):
        for _ in range(streaks):
            x, y = int(rng.integers(0, W)), int(rng.integers(100, H - 8))
            fr[f, y:y + 6, x] = pal.index["grey3"]
    return fr


LAYERS = {"all": {"ambient": ["particles", "drift"], "layer_motion": {"amb_drift1": 1.0, "particles:amb0": 0.01}}}


def test_g38_moving_passes_still_fails(pal):
    assert RG.g38_aliveness(clip(pal, moving(pal), metas=LAYERS))["ok"]
    r = RG.g38_aliveness(clip(pal, frames(pal, 168), metas=LAYERS))
    assert not r["ok"] and r["still_runs"]


def test_g38_rain_noise_cannot_pass(pal):
    c = clip(pal, rainy_still(pal), metas=LAYERS)
    assert not RG.g38_aliveness(c)["ok"]
    assert not RG.w5_pixel_change(c)["flag"]               # the old raw measure is fooled by the rain


def test_g38_layers_dead_and_freeze(pal):
    r = RG.g38_aliveness(clip(pal, moving(pal), metas={"all": {"ambient": ["particles"]}}))
    assert not r["ok"] and "short of layers" in r["detail"]
    dead = {"all": {"ambient": ["particles", "drift"], "layer_motion": {"amb_drift1": 0.0, "particles:amb0": 0.01}}}
    r = RG.g38_aliveness(clip(pal, moving(pal), metas=dead))
    assert not r["ok"] and r["dead_layers"]
    fr = moving(pal, 120)
    fr[48:59] = fr[48]                                     # 0.46 s held
    ok = RG.g38_aliveness(clip(pal, fr, metas=LAYERS, film={"freeze": {"t": 2.0, "dur": 0.46}}))
    assert ok["ok"], ok["detail"]
    bad = RG.g38_aliveness(clip(pal, fr, metas=LAYERS, film={"freeze": {"t": 2.0, "dur": 0.9}}))
    assert not bad["ok"]


def test_still_windows_ignores_cut(pal):
    s = np.full(48, 0.01)
    s[20:23] = 0.0
    assert not RG.still_windows(s, FPS, cuts=[21])


# ---------------- G39
def label_frame(pal, h, text="cream1", bg="navy"):
    fr = frames(pal, 4, bg)
    fr[:, 200:200 + h, 100:150] = pal.index[bg]
    for x in range(100, 150, 3):
        fr[:, 200:200 + h, x] = pal.index[text]
    return fr


def test_g39_size(pal):
    ok = RG.g39_labels(clip(pal, label_frame(pal, 10), labels=[(0, (100, 200, 150, 210), "BIG", "s1")]))
    assert ok["ok"]
    bad = RG.g39_labels(clip(pal, label_frame(pal, 5), labels=[(0, (100, 200, 150, 205), "TINY", "s1")]))
    assert not bad["ok"] and bad["failing"][0][2] == 20


def test_g39_contrast(pal):
    bad = RG.g39_labels(clip(pal, label_frame(pal, 10, text="slate3", bg="slate2"), labels=[(0, (100, 200, 150, 210), "LOW", "s1")]))
    assert not bad["ok"]


# ---------------- G40
def test_g40_declared_groups(pal):
    fr = frames(pal, 4)
    same = {"name": "elephant", "count": 12, "variants": 1, "palette_shift": False, "jitter_px": 0, "phase": False}
    assert not RG.g40_tiles(clip(pal, fr, metas={"all": {"sprite_groups": [same]}}))["ok"]
    varied = dict(same, variants=3, jitter_px=1, phase=True)
    assert RG.g40_tiles(clip(pal, fr, metas={"all": {"sprite_groups": [varied]}}))["ok"]
    few = dict(same, count=4)
    assert RG.g40_tiles(clip(pal, fr, metas={"all": {"sprite_groups": [few]}}))["ok"]


def test_repeated_patch_hint(pal):
    fr = frames(pal, 1)[0]
    rng = np.random.default_rng(1)
    spr = rng.choice([pal.index[c] for c in ("gold", "rust", "tan", "cream0", "ochre")], (8, 8)).astype(np.uint8)
    for k in range(8):
        fr[150 + (k // 4) * 40:158 + (k // 4) * 40, 20 + (k % 4) * 50:28 + (k % 4) * 50] = spr
    assert RG.repeated_patches(fr) >= 6


# ---------------- W1
def test_w1_grid(pal):
    fr = frames(pal, 4)
    blocks = np.random.default_rng(2).integers(0, 30, (H // 2, W // 2)).astype(np.uint8)
    fr[:] = np.repeat(np.repeat(blocks, 2, 0), 2, 1)
    r = RG.w1_grid(clip(pal, fr, metas={"all": {"grid_px": 2}}))
    assert not r["flag"] and r["severity"] == "warn"
    fr[:] = np.random.default_rng(3).integers(0, 30, (H, W))
    r2 = RG.w1_grid(clip(pal, fr, metas={"all": {"grid_px": 2}}))
    assert r2["flag"] and r2["ok"]                          # a warning never fails the build


def test_grid_fidelity_values():
    a = np.repeat(np.repeat(np.arange(16).reshape(4, 4), 4, 0), 4, 1)
    assert RG.grid_fidelity(a, 4) == 1.0
    b = a.copy()
    b[::3, ::3] += 1
    assert RG.grid_fidelity(b, 4) < 0.98


# ---------------- W2
def cut_clip(pal, flash):
    fr = frames(pal, 48, "navy")
    fr[24:] = pal.index["indigo"]
    if flash:
        fr[24] = pal.index["cream1"]
        fr[25] = pal.index["grey3"]
    return clip(pal, fr, spans=[("a", 0, 24), ("b", 24, 48)], hard_cuts=[24])


def test_w2_flash(pal):
    assert not RG.w2_flash(cut_clip(pal, True))["flag"]
    r = RG.w2_flash(cut_clip(pal, False))
    assert r["flag"] and r["ok"]


# ---------------- W3 and the ring-step detector
def glow_lum(kind, r=24, steps=3):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - 135) ** 2 + (yy - 260) ** 2)
    lum = np.full((H, W), 0.12)
    if kind == "stepped":
        for k in range(steps):
            lum[d < r * (steps - k) / steps] = 0.12 + 0.5 * (k + 1) / steps
    elif kind == "smooth":
        lum += np.clip(1 - d / r, 0, 1) ** 1.5 * 0.5
    lum[d < 3] = 0.95
    return lum


def test_detector_stepped():
    g = RG.find_glows(glow_lum("stepped", 30, 3))[0]
    assert g["kind"] == "stepped" and g["steps"] in (2, 3, 4) and 26 <= g["radius"] <= 34


def test_detector_smooth():
    g = RG.find_glows(glow_lum("smooth", 30))[0]
    assert g["kind"] == "smooth"


def test_detector_none():
    lum = np.full((H, W), 0.2)
    lum[260, 135] = 0.9
    assert all(g["kind"] in ("none", "disc") for g in RG.find_glows(lum))


def test_w3_flags_smooth(pal):
    fr = frames(pal, 2)
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.sqrt((xx - 135) ** 2 + (yy - 260) ** 2)
    ramp = ["white", "cream1", "grey4", "grey3", "grey2", "grey1", "grey0", "slate3", "slate2", "slate1", "slate0", "deep", "navy"]
    for k, c in enumerate(ramp):
        fr[:, d >= k * 2.5] = pal.index[c]
    r = RG.w3_glow(clip(pal, fr))
    assert r["flag"]
    fr2 = frames(pal, 2)
    for k, c in enumerate(["cream1", "gold", "ochre"]):
        fr2[:, d < 30 - k * 10] = pal.index[c]
    fr2[:, d < 3] = pal.index["white"]
    r2 = RG.w3_glow(clip(pal, fr2))
    assert not r2["flag"], r2["detail"]


# ---------------- W4
def test_w4_cadence(pal):
    caps = [{"t": i * 4.0, "end": i * 4.0 + 4, "text": f"C{i}"} for i in range(10)]
    assert not RG.w4_cadence(clip(pal, frames(pal, 2), captions=caps, duration=40.0))["flag"]
    fast = [{"t": i * 2.0, "end": i * 2.0 + 2, "text": f"C{i}"} for i in range(20)]
    assert RG.w4_cadence(clip(pal, frames(pal, 2), captions=fast, duration=40.0))["flag"]


def test_detect_captions_from_pixels(pal):
    fr = frames(pal, 72)
    fr[0:30, 50:58, 40:80] = pal.inks[0]
    fr[30:72, 50:58, 100:160] = pal.inks[0]
    c = clip(pal, fr)
    caps = RG.detect_captions(c)
    assert len(caps) == 2 and caps[0]["t"] == 0
