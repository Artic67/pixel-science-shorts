"""bk_magnet_lab: every mode builds, renders deterministically, meets the floors; the simulated values hold."""
import numpy as np
import pytest

import archetypes
from psl import preset

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
MODES = ["table", "lattice", "bars", "conveyor", "mri", "tubes"]


def _scene(pal, mode, dur=6.0, **extra):
    spec = {"id": "t", "archetype": "bk_magnet_lab", "dur": dur, "params": {"mode": mode}}
    spec["params"].update(extra.pop("params", {}))
    spec.update(extra)
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("mode", MODES)
def test_mode_floors_and_determinism(mode, pal):
    sc = _scene(pal, mode)
    d = sc.describe()
    assert d["depth_layers"] >= 3 or d["perspective_floor"]
    assert d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    a = pal.quantize(sc.render(30))
    sc.render(70)
    assert (a == pal.quantize(sc.render(30))).all()
    f0 = pal.quantize(sc.render(0, freeze=2.0))
    f1 = pal.quantize(sc.render(7, freeze=2.0))
    assert (f0 == f1).all()
    lum = pal.rgb[a].astype(np.float32) @ LUMA
    lim = preset()["light"]
    assert lum.mean() >= lim["mean_luma_min"], f"{mode} mean luma {lum.mean():.0f}"
    assert lum[144:336, 81:189].mean() >= lim["center40_luma_min"], f"{mode} centre luma {lum[144:336, 81:189].mean():.0f}"


def test_tube_magnet_lands_at_fall_time(pal):
    sc = _scene(pal, "tubes", dur=9.0, motion=[{"param": "clock", "keys": [[1.0, 0], [9.0, 8.0, "linear"]]}])
    assert abs(sc.values["elapsed_s"](4.0) - 3.0) < 1e-6
    assert abs(sc.values["elapsed_s"](8.5) - 6.0) < 1e-6            # stops at fall_s
    assert abs(sc.values["depth_m"](7.0) - 1.524) < 1e-6             # 1.524 m at 6 s
    assert abs(sc.values["depth_m"](4.0) - 1.524 / 2) < 1e-6
    assert abs(sc.values["ghost_s"](8.0) - 0.5575) < 1e-3            # free fall over 1.524 m
    assert sc.px_per_m() and abs(sc.px_per_m() * 1.524 - 324) < 1e-6


def test_lattice_nickel_share_is_exact(pal):
    sc = _scene(pal, "lattice")
    assert sc.values["nickel_pct"](0.0) == 25.0


def test_table_real_rule_moves_only_steel(pal):
    sc = _scene(pal, "table", motion=[{"param": "magnet", "keys": [[0, 0], [3, 1]]}])
    for name, moves in (("cent", True), ("nail", True), ("nickel", False), ("foil", False)):
        p0 = sc.anchors[name][0](0.0) if isinstance(sc.anchors[name], tuple) else None
        pos = sc._pos(name, 0.0)[:2], sc._pos(name, 5.5)[:2]
        moved = abs(pos[0][1] - pos[1][1]) > 20
        assert moved == moves, name


def test_table_all_rule_moves_everything(pal):
    sc = _scene(pal, "table", params={"rule": "all"}, motion=[{"param": "magnet", "keys": [[0, 0], [3, 1]]}])
    for name in ("cent", "nail", "nickel", "foil"):
        assert abs(sc._pos(name, 0.0)[1] - sc._pos(name, 5.5)[1]) > 20, name
