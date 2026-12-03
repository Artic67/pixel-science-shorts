"""bk_water and psl.depth: every mode builds with 5+ depth planes, is deterministic, meets the detail floor;
the depth helpers map z to parallax, haze far planes and sort by ground contact; the skiff sprite is hero size."""
import numpy as np
import pytest

import archetypes
from psl import depth

MODES = ["ocean", "slab", "ribbons", "fft", "reflect", "shore", "probes", "split"]


@pytest.mark.parametrize("mode", MODES)
def test_mode(mode, pal):
    sc = archetypes.build_scene({"id": "t", "archetype": "bk_water", "dur": 2.0, "params": {"mode": mode}}, pal, film_seed=5)
    d = sc.describe()
    assert d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    planes = [p for p in sc.planes if p["role"] != "ui"]
    assert len(planes) >= 5
    assert any(p["role"] == "foreground" for p in planes)
    assert sc.info["contact_shadows"]
    a = pal.quantize(sc.render(20))
    sc.render(40)
    assert (a == pal.quantize(sc.render(20))).all()


def test_depth_helpers(pal):
    assert depth.k_of_z(0.0) == pytest.approx(0.1) and depth.k_of_z(1.0) == pytest.approx(1.6)
    ks = [depth.k_of_z(z) for z in (0.0, 0.3, 0.5, 0.75, 1.0)]
    assert ks == sorted(ks) and len(set(ks)) == 5
    arr = np.zeros((4, 4, 4), np.uint8)
    arr[..., 0] = 200
    arr[..., 3] = 255
    out = depth.apply_haze(arr, (100, 100, 100), 0.5)
    assert out[..., 0].max() < 200 and out[..., 1].min() > 0
    sc = archetypes.build_scene({"id": "t", "archetype": "bk_water", "dur": 1.0, "params": {"mode": "slab"}}, pal)
    sc.items[:] = [{"kind": "layer", "name": n, "group": "g", "ground_y": y} for n, y in (("near", 300), ("far", 200))]
    assert depth.sort_by_ground(sc) == ["far", "near"]


def test_skiff_hero_size():
    from archetypes import bk_water_art as A
    a, _, _ = A.skiff_sprite("default", 3, 3)
    rows = np.where(a[..., 3].any(1))[0]
    assert rows.max() - rows.min() >= 120          # 25% of the 480 px frame (R5)
    p0 = A.skiff_pose(0.0, 0.0, 9.0)
    assert 0 <= p0["pi"] < 7 and 0 <= p0["ri"] < 7
