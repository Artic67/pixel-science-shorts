"""Every archetype: builds with defaults, 3 or more cameras, deterministic, meets the detail and light floors."""
import numpy as np
import pytest

import archetypes
from psl import preset

NAMES = sorted(archetypes.load())
LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
REQUIRED = {"interior_floor", "cutaway_machine", "harbor_skyline", "terrain_diorama", "space_orbit", "microscope_cell",
            "data_world", "human_scale"}


def test_library_has_the_eight_archetypes():
    assert REQUIRED <= set(NAMES)


def _scene(name, pal, camera=None, **extra):
    spec = {"id": "t", "archetype": name, "dur": 4.0}
    if camera:
        spec["camera"] = {"setup": camera}
    spec.update(extra)
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("name", NAMES)
def test_contract(name):
    mod = archetypes.load()[name]
    assert len(mod.CAMERAS) >= 3, "3 or more camera setups"
    assert mod.DOC and all(isinstance(v, tuple) and len(v) == 2 for v in mod.PARAMS.values())
    assert "subject" in mod.ANCHORS


@pytest.mark.parametrize("name", NAMES)
def test_detail_floor_light_and_determinism(name, pal):
    sc = _scene(name, pal)
    d = sc.describe()
    assert d["depth_layers"] >= 3 or d["perspective_floor"]
    assert d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    assert sc.subject_fn is not None and sc.asserts
    a = pal.quantize(sc.render(30))
    sc.render(60)
    b = pal.quantize(sc.render(30))
    assert (a == b).all(), "a frame rendered out of order equals the same frame in order"
    f0 = pal.quantize(sc.render(0, freeze=2.0))
    f1 = pal.quantize(sc.render(7, freeze=2.0))
    assert (f0 == f1).all(), "with time frozen nothing moves: no temporal noise in the dither"
    lum = pal.rgb[a].astype(np.float32) @ LUMA
    lim = preset()["light"]
    if getattr(archetypes.load()[name], "KEY", "") == "dark":         # night archetypes declare the dark key
        from psl.refkit import DARK_KEY
        lim = dict(lim, **DARK_KEY["light"])
    assert lum.mean() >= lim["mean_luma_min"], f"mean luma {lum.mean():.0f}"
    assert lum[144:336, 81:189].mean() >= lim["center40_luma_min"], f"centre luma {lum[144:336, 81:189].mean():.0f}"
    assert not set(np.unique(a)) & set(pal.inks)
    moving = pal.quantize(sc.render(40))
    assert (moving != a).mean() > 0.002, "the scene has motion"
    for item in sc.asserts:
        name_, fn, region = item
        x0, y0, x1, y1 = fn(1.0)
        r = region(1.0) if callable(region) else region
        assert x0 >= r[0] - 0.5 and y0 >= r[1] - 0.5 and x1 <= r[2] + 0.5 and y1 <= r[3] + 0.5, name_


@pytest.mark.parametrize("name", NAMES)
def test_every_camera_setup_renders(name, pal):
    for cam in archetypes.load()[name].CAMERAS:
        sc = _scene(name, pal, camera=cam)
        assert sc.render(48).shape == (480, 270, 3)
        z = [sc.camera_at(t)[2] for t in (0, 2, 4)]
        assert 1.0 <= min(z) and max(z) <= 2.5


def test_sprites_hold_on_twos(pal):
    sc = _scene("harbor_skyline", pal, params={"subject": "clock"})
    sc.render(10)
    held = sc._twos_cache["boats"][1].copy()
    sc.render(11)
    assert (sc._twos_cache["boats"][1] == held).all(), "a sprite layer keeps its pose on the odd frame"
    sc.render(12)
    assert sc._twos_cache["boats"][0] == 12 / 24


def test_simulated_values_are_what_counters_show(pal):
    sc = _scene("interior_floor", pal, params={"g": 1.62, "length_m": 1.0})
    assert abs(sc.values["period_s"](1.0) - 4.94) < 0.06
    sc2 = _scene("terrain_diorama", pal, params={"terminal_ms": 9.0, "time_scale": 60.0})
    assert abs(sc2.values["speed_ms"](3.5) - 9.0) < 0.1
    assert sc2.time_scale_note == "SPEED X60"


def test_unknown_param_and_non_animatable_motion_are_refused(pal):
    with pytest.raises(KeyError):
        _scene("harbor_skyline", pal, params={"nope": 1})
    with pytest.raises(KeyError):
        _scene("harbor_skyline", pal, motion=[{"param": "tod", "keys": [[0, 0], [1, 1]]}])
