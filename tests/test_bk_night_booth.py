"""bk_night_booth: every mode builds, is deterministic, meets the detail floor and exposes model values."""
import pytest

import archetypes

MODES = [{"mode": "booth"}, {"mode": "booth", "panel": "plan", "plan": 1.0}, {"mode": "meters", "night": 0.5},
         {"mode": "switch", "usage": 2, "spend": 0.5}, {"mode": "rates", "reveal": 0.7}, {"mode": "dice", "ai": 10},
         {"mode": "hall", "run": 0.6, "door": 0.5, "knocks": 2}, {"mode": "race", "night": 0.7},
         {"mode": "panel", "power": 60, "hour": 2}, {"mode": "door", "door_l": 0.5, "threat_l": 1, "usage": 2},
         {"mode": "plan", "plan": 0.6}, {"mode": "race", "layout": "tallies", "night": 1.0}]


def _scene(pal, params, camera=None, dur=4.0):
    spec = {"id": "t", "archetype": "bk_night_booth", "dur": dur, "params": params}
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
    for cam in archetypes.load()["bk_night_booth"].CAMERAS:
        assert _scene(pal, MODES[0], camera=cam).render(48).shape == (480, 270, 3)


def test_power_model_matches_the_film_model(pal):
    sc = _scene(pal, {"mode": "meters", "night": 1.0})
    assert abs(sc.values["power5"](1.0) - 28.25) < 0.01


def test_race_totals_match_the_film_model(pal):
    sc = _scene(pal, {"mode": "race", "night": 1.0})
    assert abs(sc.values["rolls5"](1.0) - 130.0) < 0.2
    assert abs(sc.values["rolls6"](1.0) - 195.5) < 0.2


def test_hall_knocks_cost(pal):
    sc = _scene(pal, {"mode": "hall", "knocks": 3})
    assert sc.values["knock_cost"](1.0) == 18 and abs(sc.values["spare_left"](1.0) - 10.25) < 1e-9
