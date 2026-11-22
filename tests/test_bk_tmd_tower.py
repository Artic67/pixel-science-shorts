"""bk_tmd_tower: builds in both views and modes, deterministic, detail and light floors, the sim matches its inputs."""
import numpy as np
import pytest

import archetypes
from psl import preset, sims

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
CASES = [{"view": "damper", "mode": "sim"}, {"view": "tower", "mode": "still"}, {"view": "tower", "mode": "sim"},
         {"view": "damper", "mode": "still"}]


def _scene(pal, params, camera=None):
    spec = {"id": "t", "archetype": "bk_tmd_tower", "dur": 4.0, "params": params}
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("params", CASES)
def test_floors_determinism_and_luma(pal, params):
    sc = _scene(pal, params)
    d = sc.describe()
    assert d["depth_layers"] >= 3 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    a = pal.quantize(sc.render(30))
    sc.render(70)
    assert (a == pal.quantize(sc.render(30))).all()
    lum = pal.rgb[a].astype(np.float32) @ LUMA
    lim = preset()["light"]
    assert lum.mean() >= lim["mean_luma_min"] and lum[144:336, 81:189].mean() >= lim["center40_luma_min"]
    assert (pal.quantize(sc.render(48)) != a).mean() > 0.002
    for name, fn, region in sc.asserts:
        for t in (0.5, 1.7, 3.3):
            x0, y0, x1, y1 = fn(t)
            r = region(t) if callable(region) else region
            assert x0 >= r[0] - 0.5 and y0 >= r[1] - 0.5 and x1 <= r[2] + 0.5 and y1 <= r[3] + 0.5, name


def test_every_camera(pal):
    for cam in archetypes.load()["bk_tmd_tower"].CAMERAS:
        sc = _scene(pal, {"view": "damper"}, camera=cam)
        assert sc.render(48).shape == (480, 270, 3)


def test_sim_values_are_the_inputs(pal):
    sc = _scene(pal, {"view": "damper"})
    assert abs(sc.values["period_s"](1.0) - 6.58) < 0.05
    assert abs(sc.values["mass_ratio_pct"](1.0) - 1.66) < 1e-6
    assert abs(sc.values["tuning"](1.0) - 1 / 1.0166) < 1e-6
    s = sims.coupled_tmd(6.58, 0.0166, 0.015, 0.037, dur=20)
    assert 90 < s.phase_deg < 180, "the sphere lags the floor by more than a quarter swing"


def test_new_views_and_beats(pal):
    tw = _scene(pal, {"view": "twin", "mode": "still", "time_scale": 3.0})
    assert tw.render(30).shape == (480, 270, 3) and tw.time_scale_note == "SPEED X3"
    sm = _scene(pal, {"view": "damper", "rest_marks": True, "slowmo": -1})
    a, b, r = sm.info["slowmo"]
    assert abs(b - a - 1.0) < 1e-6 and r == 0.4
    ch = _scene(pal, {"view": "damper", "person": True, "intro_s": 2.0, "sky_style": "bands"})
    assert any(s["name"] == "person on the viewing deck" for s in ch.sizes)
    assert (ch.render(5) != ch.render(70)).any()


def test_end_at_start_matches_opening(pal):
    p = {"view": "tower", "mode": "still", "sky_style": "bands"}
    first = _scene(pal, p).render(0)
    last = archetypes.build_scene({"id": "t", "archetype": "bk_tmd_tower", "dur": 4.0, "params": dict(p, end_at_start=True)},
                                  pal, film_seed=5)
    assert (pal.quantize(last.render(last.frames - 1)) == pal.quantize(first)).all()


def test_fix4_options_build_and_stay_in_frame(pal):
    """label_scale, ball_key, sun_halo and inset_callout build, keep the sphere inside its box, and change pixels."""
    for params in ({"view": "damper", "mode": "sim", "label_scale": 2, "ball_key": 1.0, "rest_marks": True},
                   {"view": "tower", "mode": "still", "sky_style": "bands", "sun_halo": 1.0, "inset_callout": True,
                    "inset_scale": 1.9},
                   {"view": "twin", "mode": "still", "time_scale": 3.0, "label_scale": 2}):
        sc = _scene(pal, params)
        base = _scene(pal, dict({k: v for k, v in params.items()
                                 if k not in ("label_scale", "ball_key", "sun_halo", "inset_callout")},
                                label_scale=1))           # the old default; label_scale is 2 by default now
        a = sc.render(30)
        assert (a != base.render(30)).any()
        for name, fn, region in sc.asserts:
            for t in (0.5, 1.7, 3.3):
                x0, y0, x1, y1 = fn(t)
                r = region(t) if callable(region) else region
                assert x0 >= r[0] - 0.5 and x1 <= r[2] + 0.5 and y0 >= r[1] - 0.5 and y1 <= r[3] + 0.5, name
                assert 0 <= x0 and x1 <= sc.W, name
