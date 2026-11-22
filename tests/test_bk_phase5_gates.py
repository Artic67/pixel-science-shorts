"""Phase 5 (sunlight-age) gate and kit rules: G39 measures every text the kit draws (layer text and screen-fixed scale
bar labels, not only annotations), G43 opening motion, G44 no 2 s window under the coherent-motion floor, G45 a
caption naming a length against the scale bar on screen, and scale-bar unit style."""
import numpy as np
import pytest

from psl import refgates as RG, refkit, render
from psl.font import font
from psl.palette import Palette

H, W, FPS = 480, 270, 24
PHASE5_LABELS = ["STRAIGHT", "ZIGZAG", "YEARS", "NASA", "SUN", "EARTH", "MITALAS AND SILLS", "200,000 KM", "100,000 KM",
                 "10,000 KM", "0.05 CM", "0.2 CM"]


@pytest.fixture(scope="module")
def pal():
    return Palette()


# ---------------------------------------------------------------- G39 on every text object
def _clip_with_text(pal, texts, scale):
    """One frame of navy with each text drawn by the kit font at `scale`, logged the way Canvas.text logs it."""
    from psl.font import draw_text
    rgb = np.zeros((H, W, 3), np.uint8)
    rgb[:] = pal.c("navy")[:3]
    labels = []
    for i, t in enumerate(texts):
        box = draw_text(rgb, t, 20, 110 + i * 28, pal.c("cream1"), font("label8"), pal.c("ink"), scale=scale)
        labels.append((0, box, t, "s1"))
    idx = pal.quantize(rgb.astype(np.float32))[None]
    c = RG.Clip(idx, pal, FPS, cap_rows=(37, 91), labels=labels)
    c.clean, c.skip = idx, set()
    return c


def test_g39_fails_phase4_size_layer_text(pal):
    # phase 4 drew STRAIGHT, ZIGZAG, YEARS, NASA and the bar labels at scale 1: 5 px caps = 20 px at 1080x1920
    r = RG.g39_labels(_clip_with_text(pal, PHASE5_LABELS, 1))
    assert not r["ok"] and len(r["failing"]) == len(PHASE5_LABELS)
    assert all(gh < RG.GLYPH_MIN_OUT_PX for _, _, gh, _ in r["failing"])          # 20 px caps (24 with a comma)


def test_g39_passes_phase5_size_layer_text(pal):
    r = RG.g39_labels(_clip_with_text(pal, PHASE5_LABELS, 2))
    assert r["ok"] and r["count"] == len(PHASE5_LABELS)


def test_canvas_and_scene_log_layer_text(pal):
    # a race scene: the column titles and the panel scale bars are layer text; all must reach the log at >= 32 px
    scene = {"id": "t", "archetype": "bk_sun_interior", "dur": 0.5, "frames": 12, "params": {"mode": "race"},
             "motion": [{"param": "straight", "keys": [[0, 0], [0.5, 0.2, "linear"]]}]}
    _, meta = render.render_scene(scene, {"kit_version": 2, "seed": 1})
    log = meta["layer_text_log"]
    texts = {t for items in log.values() for _, _, t in items}
    assert {"STRAIGHT", "ZIGZAG"} <= texts
    assert any(t.endswith(" KM") for t in texts) and any(t.endswith((" CM", " MM")) for t in texts)
    for items in log.values():
        for _, (x0, y0, x1, y1), t in items:
            assert (y1 - y0) * 4 >= RG.GLYPH_MIN_OUT_PX, (t, y1 - y0)


def test_zoom_scale_bar_label_logged(pal):
    scene = {"id": "z", "archetype": "bk_sun_interior", "dur": 0.5, "frames": 12, "params": {"mode": "zoom"},
             "motion": [{"param": "zoom_log", "keys": [[0, 0], [0.5, 0.3, "linear"]]}]}
    _, meta = render.render_scene(scene, {"kit_version": 2, "seed": 1})
    bars = meta["scale_bar_log"]
    assert len(bars) == 12
    labels = {t for items in meta["layer_text_log"].values() for n, _, t in items if n == "fx:scale_bar"}
    assert "200,000 KM" in labels


# ---------------------------------------------------------------- G43 opening, G44 floor
def _frames_with_events(times, n=72, size=12):
    """Luma frames: a still field, plus a bright square that jumps to a new place at each event time."""
    lum = np.full((n, H, W), 0.3, np.float32)
    pos = None
    for f in range(n):
        if any(abs(f / FPS - t) < 0.5 / FPS for t in times):
            pos = (120 + 37 * f) % 200 + 20
        if pos is not None and any(0 <= f / FPS - t < 0.4 for t in times):
            lum[f, 200:200 + size, pos:pos + size] = 0.9
    return lum


def test_g43_static_hook_fails():
    ser = RG.coherent_series(np.full((72, H, W), 0.4, np.float32), FPS, 100)
    first, bad = RG.opening_problems(ser, FPS)
    assert first is None and len(bad) == 3


def test_g43_late_or_sparse_events_fail_and_dense_pass():
    first, bad = RG.opening_problems(RG.coherent_series(_frames_with_events([1.0, 2.4]), FPS, 100), FPS)
    assert first > RG.OPEN_FIRST_S                                  # first event after 0.5 s
    first, bad = RG.opening_problems(RG.coherent_series(_frames_with_events([0.2]), FPS, 100), FPS)
    assert first <= RG.OPEN_FIRST_S and bad                         # nothing after 0.6 s: later windows are empty
    first, bad = RG.opening_problems(RG.coherent_series(_frames_with_events([0.15, 0.5, 1.35, 1.7, 2.55]), FPS, 100), FPS)
    assert first <= RG.OPEN_FIRST_S and not bad


def test_g43_ignores_glow_pulse_and_dither():
    # a whole-frame brightness pulse of 6% and one-pixel dither flicker are not coherent motion
    n = 72
    lum = np.full((n, H, W), 0.4, np.float32)
    for f in range(n):
        lum[f] += 0.06 * np.sin(f / FPS * 6.0)
        lum[f, ::2, (f % 2)::2] += 0.05
    ser = RG.coherent_series(lum, FPS, 100)
    assert ser.max() < RG.OPEN_EVENT_SHARE
    assert RG.opening_problems(ser, FPS)[1]


def test_g44_two_second_still_window_fails():
    n = 6 * FPS
    lum = np.full((n, H, W), 0.3, np.float32)
    for f in range(n):                                              # a moving block for 0 to 3 s, then a 3 s hold
        if f < 3 * FPS:
            x = (f * 6) % 220
            lum[f, 240:256, x:x + 16] = 0.9
    low = RG.floor_windows(RG.coherent_series(lum, FPS, 100), FPS)
    assert low and min(a for a, _ in low) >= 2.0
    lum2 = lum.copy()
    for f in range(3 * FPS, n):
        x = (f * 6) % 220
        lum2[f, 240:256, x:x + 16] = 0.9
    assert not RG.floor_windows(RG.coherent_series(lum2, FPS, 100), FPS)


def test_g44_cut_alone_does_not_count():
    n = 4 * FPS
    lum = np.full((n, H, W), 0.3, np.float32)
    lum[2 * FPS:] = 0.7                                             # a cut at 2 s between two still shots
    assert RG.floor_windows(RG.coherent_series(lum, FPS, 100), FPS, cuts=[2 * FPS])


# ---------------------------------------------------------------- G45 caption length against the scale bar
def test_length_in_captions():
    assert RG.length_in("SUN: *695,700 KM* CENTRE TO SURFACE") == pytest.approx(6.957e8)
    assert RG.length_in("ONE STEP: *0.09 CM*") == pytest.approx(9e-4)
    assert RG.length_in("TO EARTH: *8 MIN 20 S*") is None
    assert RG.length_in("ZOOMING INTO THE *CORE*") is None


def test_stale_radius_caption_fails_against_10_km_bar():
    caps = [(10.9, 15.2, "SUN: *695,700 KM* CENTRE TO SURFACE")]
    bars = {int(t * FPS): m for t, m in ((11.0, 2e8), (13.0, 5e7), (14.6, 1e4), (14.9, 500.0))}
    bad = RG.caption_scale_problems(caps, bars, FPS)
    assert bad and bad[0][2] == 5e7
    fixed = [(10.9, 12.8, "SUN: *695,700 KM* CENTRE TO SURFACE"), (12.8, 15.2, "ZOOMING INTO THE *CORE*")]
    assert not RG.caption_scale_problems(fixed, {int(11.0 * FPS): 2e8, int(12.5 * FPS): 1e8, int(14.6 * FPS): 1e4}, FPS)
    assert not RG.caption_scale_problems([(17.0, 20.0, "ONE STEP: *0.09 CM*")], {int(18 * FPS): 5e-4}, FPS)


# ---------------------------------------------------------------- F3 units
def test_scale_bar_units():
    assert refkit.fmt_m(2e8) == "200,000 KM"
    assert refkit.fmt_m(1e8) == "100,000 KM"
    assert refkit.fmt_m(1e7) == "10,000 KM"
    assert refkit.fmt_m(5e-4) == "0.05 CM"
    assert refkit.fmt_m(2e-3) == "2 MM" and refkit.fmt_m(500) == "500 M" and refkit.fmt_m(0.02) == "2 CM"
    for m in (2e8, 3e5, 10, 1e-3, 5e-4, 2e-5, 1e-6, 5e-9):
        unit = refkit.fmt_m(m).split()[-1]
        assert unit in ("KM", "M", "CM", "MM")                      # no UM or NM, no micro sign
        assert all(ch in font("label8").glyphs for ch in refkit.fmt_m(m))


def test_g43_on_rendered_hook():
    # sunlight-age s1 (2.92 s cutaway, caption rows left out): the phase 4 hook (no beats) fails, the F1 hook passes
    from psl.palette import Palette as _P
    p = _P()
    base = {"id": "s1", "archetype": "bk_sun_interior", "dur": 2.92, "frames": 70,
            "motion": [{"param": "walk_steps", "keys": [[0, 0], [2.92, 10, "linear"]]},
                       {"param": "rays", "keys": [[0, 0.2], [2.63, 1.0]]}], "camera": {"setup": "rest"}}
    out = {}
    for hook in (0, 1):
        sc = dict(base, params={"mode": "cutaway", "hook": hook})
        frames, _ = render.render_scene(sc, {"kit_version": 2, "seed": 1})
        lum = (p.rgb[frames].astype(np.float32) @ RG.LUMA) / 255.0
        out[hook] = RG.opening_problems(RG.coherent_series(lum, FPS, 100), FPS)
    first, bad = out[0]
    assert first is None or first > RG.OPEN_FIRST_S or bad
    first, bad = out[1]
    assert first is not None and first <= RG.OPEN_FIRST_S and not bad
