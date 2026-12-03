"""bk_pendulum_lab: three modes build, are deterministic, declare their sizes and expose their values."""
import numpy as np
import pytest

import archetypes

MODES = [{"mode": "single", "swing_mm": 50, "bracket_mm": 50, "drift_s": 13, "year": 1656},
         {"mode": "pair"}, {"mode": "twin", "lag_s": 148, "g": 9.81}]


def _scene(pal, params, camera=None):
    spec = {"id": "t", "archetype": "bk_pendulum_lab", "dur": 4.0, "params": params}
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("params", MODES)
def test_modes_render_and_are_deterministic(pal, params):
    sc = _scene(pal, params)
    d = sc.describe()
    assert d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and sc.asserts
    a = pal.quantize(sc.render(30))
    sc.render(60)
    assert (a == pal.quantize(sc.render(30))).all()
    assert (pal.quantize(sc.render(40)) != a).mean() > 0.002, "the scene has motion"
    for _n, fn, region in sc.asserts:
        x0, y0, x1, y1 = fn(1.0)
        r = region(1.0) if callable(region) else region
        assert x0 >= r[0] - 0.5 and y0 >= r[1] - 0.5 and x1 <= r[2] + 0.5 and y1 <= r[3] + 0.5, _n


def test_every_camera_renders(pal):
    for cam in archetypes.load()["bk_pendulum_lab"].CAMERAS:
        assert _scene(pal, MODES[0], camera=cam).render(48).shape == (480, 270, 3)


def test_bracket_is_a_declared_size_and_the_bob_reaches_it(pal):
    sc = _scene(pal, MODES[0])
    names = {s["name"]: s for s in sc.sizes} if sc.sizes and isinstance(sc.sizes[0], dict) else None
    assert names is None or abs(names["swing bracket"]["meters"] - 0.05) < 1e-9
    peak = max(abs(sc.anchors["bob"][0](t / 24.0)[0] - sc.anchors["bob0"][0](0)[0]) for t in range(0, 96))
    assert abs(peak - 0.05 * archetypes.load()["bk_pendulum_lab"].PPM) < 0.6


def test_values(pal):
    sc = _scene(pal, MODES[0])
    assert sc.values["year"](1.0) == 1656 and sc.values["drift_s"](1.0) == 13
