"""Kit options from the reference study: stepped glow, flash, captions from frame 0, dark-key, tiles, rim edge,
zoom macro and scale bar, validation."""
import numpy as np

from psl import refkit as K
from psl.canvas import Canvas
from psl.palette import Palette
from psl.render import render_scene


def test_ring_levels_are_flat_steps():
    lv = K.ring_levels(4, 0.6)
    assert len(lv) == 4 and lv[0] > lv[-1] > 0 and len(set(lv)) == 4


def test_validate():
    assert K.validate({"scenes": [{"id": "s1", "glow": [{"radius": 20, "steps": 3}], "ambient": [{"type": "gauge"}]}]}) == []
    errs = K.validate({"palette_preset": "neon", "freeze": {"t": 1, "dur": 2},
                       "scenes": [{"id": "s1", "glow": [{"radius": 20, "steps": 9}], "ambient": [{"type": "blur"}],
                                   "zoom_macro": {"dir": "sideways", "t": [0, 0.5]}}]})
    assert len(errs) >= 5


def test_caption_from_zero():
    tl = {"captions": [{"t": 0.6, "end": 2.0, "text": "A"}, {"t": 2.0, "end": 4.0, "text": "B"}]}
    assert K.caption_track(tl, {"caption": {"from_zero": True}})[0]["t"] == 0.0
    assert K.caption_track(tl, {})[0]["t"] == 0.6
    assert abs(K.caption_changes_per_10s(tl["captions"], 8.0) - 2.5) < 1e-9


def test_flash_frame_is_paler():
    pal = Palette()
    idx = np.full((20, 20), pal.index["navy"], np.uint8)
    lum = lambda a: (pal.rgb[a].astype(float) @ [0.2126, 0.7152, 0.0722]).mean()
    f0 = K.flash_frame(idx, pal, "cream1", 0, 2)
    f1 = K.flash_frame(idx, pal, "cream1", 1, 2)
    assert lum(f0) > lum(f1) > lum(idx)
    assert K.flash_settings({"cuts": {"flash": False}}, pal) is None
    assert K.flash_settings({}, pal) is None                     # a film made before the option keeps hard cuts
    assert K.flash_settings({"kit_version": 2}, pal)[0] == 2
    assert K.flash_settings({"cuts": {"flash": {"frames": 3}}}, pal)[0] == 3


def test_nice_bar_steps():
    lens = [K.nice_bar(1.0 / (2.0 * z)) for z in (1.0, 1.3, 1.7, 2.0)]
    assert all(18 <= px <= 56 for _, px in lens)
    assert len({m for m, _ in lens}) >= 2
    assert K.fmt_m(0.001) == "1 MM" and K.fmt_m(2000) == "2 KM"


def test_tile_rule():
    bad = [{"name": "e", "count": 10, "variants": 1, "palette_shift": False, "jitter_px": 1, "phase": True}]
    good = [{"name": "e", "count": 10, "variants": 3, "palette_shift": False, "jitter_px": 1, "phase": True}]
    assert K.tile_rule_problems(bad) and not K.tile_rule_problems(good)


def test_rim_edge_replaces_outline():
    pal = Palette()
    cv = Canvas(20, 20, pal)
    cv.rect(4, 4, 10, 10, "ink")
    cv.rect(5, 5, 8, 8, "tan")
    K.rim_edge(cv, light=(-1, -1), rim="cream0")
    a = cv.get()
    ink = np.array(pal.c("ink"))
    assert not np.all(a[..., :3] == ink, -1)[a[..., 3] > 0].any()
    assert np.all(a[..., :3] == np.array(pal.c("cream0")), -1).any()


def test_scene_options_render():
    spec = {"id": "s1", "archetype": "space_orbit", "dur": 1.0,
            "ambient": [{"type": "particles"}, {"type": "gauge"}], "glow": [{"radius": 18, "steps": 3}],
            "zoom_macro": {"dir": "push", "t": [0, "end"]}}
    fr, meta = render_scene(spec, {"seed": 1})
    assert meta["ambient"] == ["particles", "gauge"] and meta["glows"][0]["steps"] == 3
    assert meta["zoom_macro"]["dir"] == "push" and meta["cams"][-1][2] > meta["cams"][0][2]
    n, names = K.continuous_layers(meta)
    assert n >= 2


def test_dark_key_tints_shadows():
    pal = Palette()
    spec = {"id": "s1", "archetype": "space_orbit", "dur": 0.5}
    fr0, _ = render_scene(spec, {"seed": 1})
    fr1, _ = render_scene(spec, {"seed": 1, "palette_preset": "dark-key"})
    lum = lambda a: (pal.rgb[a].astype(float) @ [0.2126, 0.7152, 0.0722]).mean()
    assert lum(fr1) < lum(fr0)
    assert not np.isin(fr1, [pal.index["ink"], pal.index["soot"]]).any()
