"""bk_sun_interior: every mode builds, deterministic, detail floor, dark-key luma floors, tiled ions, G42 size records."""
import numpy as np
import pytest

import archetypes
from psl import refkit, scalegate

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
MODES = {
    "cutaway": {"motion": [{"param": "walk_steps", "keys": [[0, 0], [4.0, 12]]}, {"param": "rays", "keys": [[0, 0.2], [2, 1]]}]},
    "zoom": {"motion": [{"param": "zoom_log", "keys": [[0.5, 0], [3.5, 1]]}],
             "zoom_macro": {"dir": "push", "t": [0.5, 3.5], "zoom": [1, 1.2], "anchor": "core", "bar": False}},
    "walk": {"motion": [{"param": "walk_steps", "keys": [[0, 0], [4.0, 30]]}, {"param": "years", "keys": [[0, 0], [4, 2500]]}]},
    "race": {"motion": [{"param": "straight", "keys": [[0.5, 0], [2.82, 1, "linear"]]}, {"param": "years", "keys": [[0, 2500], [4, 12000]]},
                        {"param": "walk_steps", "keys": [[0, 0], [4, 30]]}]},
    "range": {"motion": [{"param": "years", "keys": [[0, 12000], [2, 40000], [3, 170000]]}, {"param": "reveal", "keys": [[3, 0], [3.6, 1]]}]},
    "travel": {"motion": [{"param": "light", "keys": [[0, 0], [3.5, 1]]}]},
}


def _scene(pal, mode, camera=None):
    spec = {"id": "t", "archetype": "bk_sun_interior", "dur": 4.0, "params": {"mode": mode}}
    spec.update(MODES[mode])
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("mode", list(MODES))
def test_floors_determinism_luma_and_sizes(pal, mode):
    sc = _scene(pal, mode)
    d = sc.describe()
    assert d["depth_layers"] >= 3 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    lim = refkit.DARK_KEY["light"]
    for f in (10, 50, 90):
        a = pal.quantize(sc.render(f))
        sc.render(5)
        assert (a == pal.quantize(sc.render(f))).all()
        lum = pal.rgb[a].astype(np.float32) @ LUMA
        assert lum.mean() >= lim["mean_luma_min"] and lum[144:336, 81:189].mean() >= lim["center40_luma_min"], mode
    assert (pal.quantize(sc.render(60)) != pal.quantize(sc.render(30))).mean() > 0.002
    assert all(v > 0 for v in refkit.layer_motion(sc).values())
    meta = dict(d, **refkit.meta_extras(sc))
    problems, _, _ = scalegate.check_scene("t", meta, sc.spec)
    assert not problems, problems
    for name, fn, region in sc.asserts:
        x0, y0, x1, y1 = fn(1.0)
        assert x0 >= region[0] and y0 >= region[1] and x1 <= region[2] and y1 <= region[3], name


@pytest.mark.parametrize("mode", ["cutaway", "walk", "race"])
def test_plasma_is_a_varied_tile_group(pal, mode):
    groups = _scene(pal, mode).info["sprite_groups"]
    assert groups and not refkit.tile_rule_problems(groups) and groups[0]["count"] >= 6


def test_race_numbers_are_the_sourced_ones(pal):
    sc = _scene(pal, "race")
    assert sc.values["straight_s"](0.4) == 0
    assert abs(sc.values["straight_s"](3.0) - 2.3206) < 1e-6
    assert abs(sc.values["front_pct"](4.0) - 100 * (12000 / 170000) ** 0.5) < 0.01


def test_zoom_crosses_from_the_sun_to_one_step(pal):
    sc = _scene(pal, "zoom")
    m0, m1 = sc.values["m_per_px"](0.0), sc.values["m_per_px"](3.9)
    assert abs(m0 * 96 - 695700e3) < 1 and abs(m1 * 60 - 0.0009) < 1e-9
    assert sc.info["scale_bar"]


def test_every_camera(pal):
    for cam in archetypes.load()["bk_sun_interior"].CAMERAS:
        _scene(pal, "cutaway", camera=cam).render(12)
