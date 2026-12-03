"""bk_moon: every mode builds, is deterministic, meets the detail floor and the luma floors."""
import numpy as np
import pytest

import archetypes
from psl import preset

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
MODES = ["hook", "gravity", "split", "suit", "arc", "apex", "pull", "escape"]


@pytest.mark.parametrize("mode", MODES)
def test_mode(mode, pal):
    mod = archetypes.load()["bk_moon"]
    for cam in mod.CAMERAS:
        archetypes.build_scene({"id": "t", "archetype": "bk_moon", "dur": 4.0, "camera": {"setup": cam},
                                "params": {"mode": mode}}, pal, film_seed=5)
    sc = archetypes.build_scene({"id": "t", "archetype": "bk_moon", "dur": 4.0, "params": {"mode": mode}}, pal, film_seed=5)
    d = sc.describe()
    assert d["depth_layers"] >= 3 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    a = pal.quantize(sc.render(30))
    sc.render(60)
    assert (a == pal.quantize(sc.render(30))).all()
    lum = pal.rgb[a].astype(np.float32) @ LUMA
    lim = preset()["light"]
    assert lum.mean() >= lim["mean_luma_min"], f"mean luma {lum.mean():.0f}"
    assert lum[144:336, 81:189].mean() >= lim["center40_luma_min"]
