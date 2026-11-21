"""bk_elephant_herd: both modes build, deterministic, detail and light floors, counter equals count x mass, sprite to scale."""
import numpy as np
import pytest

import archetypes
from psl import preset, props

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
HERD = {"params": {"mode": "herd"}, "motion": [{"param": "count", "keys": [[0.2, 0], [1.5, 10], [2.0, 10], [3.5, 100]]},
                                               {"param": "lift", "keys": [[1.6, 0], [2.4, 1]]}]}
ROWS = {"params": {"mode": "rows"}, "motion": [{"param": "rows_shown", "keys": [[0.2, 0], [0.6, 1], [1.7, 1], [2.1, 2]]},
                                               {"param": "fill", "keys": [[0.3, 0], [1.2, 1], [2.2, 1], [3.2, 2]]}]}


def _scene(pal, extra, camera=None):
    spec = {"id": "t", "archetype": "bk_elephant_herd", "dur": 4.0}
    spec.update(extra)
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("extra", [HERD, ROWS])
def test_floors_determinism_and_luma(pal, extra):
    sc = _scene(pal, extra)
    d = sc.describe()
    assert d["depth_layers"] >= 5 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    for f in (10, 50, 90):
        a = pal.quantize(sc.render(f))
        sc.render(5)
        assert (a == pal.quantize(sc.render(f))).all()
        lum = pal.rgb[a].astype(np.float32) @ LUMA
        lim = preset()["light"]
        assert lum.mean() >= lim["mean_luma_min"] and lum[144:336, 81:189].mean() >= lim["center40_luma_min"]
    assert (pal.quantize(sc.render(48)) != pal.quantize(sc.render(30))).mean() > 0.002
    for name, fn, region in sc.asserts:
        for t in (0.5, 1.7, 3.3):
            x0, y0, x1, y1 = fn(t)
            assert x0 >= region[0] - 0.5 and y0 >= region[1] - 0.5 and x1 <= region[2] + 0.5 and y1 <= region[3] + 0.5, name


def test_counter_is_count_times_mass(pal):
    sc = _scene(pal, HERD)
    assert sc.values["kg"](0.0) == 0
    assert sc.values["kg"](1.5) == 10 * 5000
    assert sc.values["kg"](3.6) == 100 * 5000


def test_sprite_is_drawn_to_its_shoulder_height(pal):
    for S in (14, 36):
        shoulder, length = props.elephant_extent(pal, S)
        assert abs(shoulder - S) <= max(1, 0.1 * S)
        assert 1.0 * S <= length <= 1.8 * S


def test_every_camera(pal):
    for cam in archetypes.load()["bk_elephant_herd"].CAMERAS:
        sc = _scene(pal, HERD, camera=cam)
        sc.render(12)
