import math

import numpy as np

from psl import ease, preset, sims
from psl.captions import draw_caption, layout, render
from psl.font import caps, font
from psl.palette import Palette, grade


def test_palette_size_and_bible_order():
    from psl import ROOT, read_json
    p = preset()["palette"]["colors"]
    assert 24 <= len(p) <= 40
    bible = [s["hex"] for s in read_json(ROOT / "references" / "style_bible.json")["palette"]["swatches"]]
    assert list(p.values())[:len(bible)] == bible, "the first palette colours are the measured style bible swatches"


def test_quantize_keeps_exact_colours_and_dithers_gradients(pal):
    flat = np.tile(np.array(pal.c("gold"), dtype=np.float32), (16, 16, 1))
    assert (pal.quantize(flat) == pal.index["gold"]).all()
    ramp = np.linspace(np.array(pal.c("navy")), np.array(pal.c("violet1")), 64).astype(np.float32)[None].repeat(16, 0)
    q = pal.quantize(ramp)
    assert len(np.unique(q)) >= 2
    assert not set(np.unique(q)) & set(pal.inks), "caption inks never appear in scene art"


def test_dither_is_anchored_to_the_screen(pal):
    rng = np.random.default_rng(0)
    img = rng.uniform(0, 255, (32, 32, 3)).astype(np.float32)
    assert (pal.quantize(img) == pal.quantize(img.copy())).all()


def test_grade_warmth_moves_red_up_and_blue_down():
    img = np.full((2, 2, 3), 120, dtype=np.float32)
    g = grade(img, {"warmth": 0.3})
    assert g[0, 0, 0] > 120 > g[0, 0, 2]
    assert grade(img, None) is img


def test_eases_hit_their_ends_and_overshoot():
    for name, fn in ease.EASES.items():
        assert abs(fn(0.0)) < 1e-6 and abs(fn(1.0) - 1) < 1e-6, name
    assert max(ease.overshoot(x / 50) for x in range(51)) > 1.02
    assert min(ease.anticipate(x / 50) for x in range(51)) < -0.02
    assert max(ease.settle(x / 100) for x in range(101)) > 1.0


def test_track_and_twos():
    t = ease.Track([[0, 0], [1, 10, "linear"], [2, 10]])
    assert t.at(0.5) == 5 and t.at(5) == 10
    assert ease.on_twos(3 / 24) == 2 / 24 and ease.on_twos(4 / 24) == 4 / 24
    assert ease.snap(2.5) == 3 and ease.snap(-0.4) == 0


def test_fonts_have_tabular_digits_and_integer_metrics():
    for name in ("label8",):
        f = font(name)
        assert len({f.glyph(d)[0] for d in "0123456789"}) == 1
        assert f.width("111") == f.width("888")
    assert font("label8").cap_height * preset()["caption"]["scale"] == 10
    assert caps("10 µm") == "10 µM"


def test_caption_layout_and_band(pal):
    cfg = preset()["caption"]
    assert len(layout("WOULD A *CLOCK* KEEP TIME ON THE MOON?")) == 2
    try:
        layout("THIS CAPTION IS FAR TOO LONG TO FIT IN TWO LINES OF THE NARROW VERTICAL FRAME AT ALL")
        assert False, "an over-long caption must be refused"
    except ValueError:
        pass
    base = np.full((480, 270), pal.index["grey3"], dtype=np.uint8)
    out = draw_caption(base, pal, "ONE SWING: *2 SECONDS*")
    r = render("ONE SWING: *2 SECONDS*", pal)
    y0, y1 = r["band"]
    text = (r["ink"] | r["amber"] | r["rim"])[y0 + 1:y1 - 1]
    lum = pal.rgb.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
    alpha = 1 - lum[out[y0 + 1:y1 - 1]][~text].mean() / lum[base[y0 + 1:y1 - 1]][~text].mean()
    assert 0.1 < alpha <= cfg["band_alpha_max"]
    assert (out[y1 + 2:] == base[y1 + 2:]).all(), "nothing below the band is touched"
    assert (out == pal.index["amber"]).any() and (out == pal.index["white"]).any()
    for x0, yy, x1, _ in r["boxes"]:
        assert abs((x0 + x1) / 2 - 135) <= 1, "caption lines are centred"


def test_pendulum_matches_theory():
    e = sims.pendulum(1.0, 9.81, 5)
    assert abs(e.period - 2 * math.pi * math.sqrt(1 / 9.81)) < 0.01
    m = sims.pendulum(1.0, 1.62, 5)
    assert abs(m.period / e.period - math.sqrt(9.81 / 1.62)) < 0.01


def test_ballistics_with_and_without_air():
    air = sims.ballistic(0, h0=2000, drag_k=9.81 / 9.0 ** 2, dur=400, dt=1 / 60)
    assert abs(air.impact_speed - 9.0) < 0.05
    vac = sims.ballistic(0, h0=2000, dur=40)
    assert abs(vac.impact_speed - math.sqrt(2 * 9.81 * 2000)) < 0.5


def test_kepler_and_crank():
    k = sims.kepler_orbit(1, 0.0549, 27.32, dur=60)
    assert abs(k.cols["r"].min() - (1 - 0.0549)) < 1e-3 and abs(k.cols["r"].max() - (1 + 0.0549)) < 1e-3
    locked = sims.kepler_orbit(1, 0.0, 10, dur=30)
    assert np.abs(locked.cols["libration"]).max() < 1e-6, "a circular locked orbit has no libration"
    c = sims.piston_crank(60)
    assert abs(c.cols["stroke"].min()) < 1e-6 and abs(c.cols["stroke"].max() - 1) < 1e-6
