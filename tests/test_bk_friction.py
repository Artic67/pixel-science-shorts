"""bk_friction: every mode builds, deterministic, detail and light floors, numbers equal the model."""
import math

import numpy as np
import pytest

import archetypes
from psl import preset

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
MODES = ["floor", "hill", "bolt", "knot", "sand", "race"]


def _scene(pal, mode, camera=None, **extra):
    spec = {"id": "t", "archetype": "bk_friction", "dur": 4.0, "params": {"mode": mode}}
    spec.update(extra)
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("mode", MODES)
def test_floors_determinism_and_luma(pal, mode):
    sc = _scene(pal, mode)
    d = sc.describe()
    assert d["depth_layers"] >= 3 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    lim = preset()["light"]
    for f in (10, 50, 90):
        a = pal.quantize(sc.render(f))
        sc.render(5)
        assert (a == pal.quantize(sc.render(f))).all()
        lum = pal.rgb[a].astype(np.float32) @ LUMA
        assert lum.mean() >= lim["mean_luma_min"] * 0.8


@pytest.mark.parametrize("camera", ["wide_push", "push_in", "pan", "hold_drift", "pull_back"])
def test_cameras(pal, camera):
    _scene(pal, "hill", camera).render(30)


def test_numbers_match_model(pal):
    hill = _scene(pal, "hill", params={"mode": "hill", "run": 10.0})
    assert abs(hill.values["speed_kmh"](3.9) - 113.41) < 0.3          # model.py with drag
    assert hill.values["speed_kmh_floor10"](3.9) == 110.0
    race = _scene(pal, "race", params={"mode": "race", "run": 10.0})
    assert abs(race.values["dist_l_m"](3.9) - 56.20) < 0.05
    assert abs(race.values["dist_r_m"](3.9) - 277.78) < 0.05
    floor = _scene(pal, "floor", params={"mode": "floor", "run": 10.0, "push_at": 0.0})
    assert abs(floor.values["glide_m"](3.9) - 15.0) < 1e-6
    sand = _scene(pal, "sand", params={"mode": "sand", "flat": 0.0})
    assert abs(sand.values["angle_deg"](1.0) - 33.0) < 0.5
    assert math.isclose(_scene(pal, "sand", params={"mode": "sand", "flat": 1.0}).values["angle_deg"](1.0), 0.0)
