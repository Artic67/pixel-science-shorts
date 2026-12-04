"""kit_version 3 storyboard gates: composition run length, text budget, unit mix, labels named by the line, payoff peak."""
from psl import gates as G
from psl import lookgates as LG


def _sc(i, arch="bk_split_ab", params=None, setup=None):
    s = {"id": f"s{i}", "archetype": arch, "params": params or {}}
    if setup:
        s["camera"] = {"setup": setup}
    return s


def test_composition_runs():
    scenes = [_sc(1), _sc(2), _sc(3, "bk_space")]
    assert LG.composition_runs(scenes, [3.5, 3.0, 4.0]) and "6.5 s" in LG.composition_runs(scenes, [3.5, 3.0, 4.0])[0]
    assert LG.composition_runs(scenes, [3.0, 3.0, 4.0]) == []
    assert LG.composition_runs([_sc(1), _sc(2, setup="push")], [4, 4]) == []          # another camera setup
    assert LG.composition_runs([_sc(1), _sc(2, params={"grow": 1})], [4, 4]) == []      # other params
    assert LG.composition_runs([_sc(1), _sc(2)], [3.5, 3.4], hold_s=1.0) == []          # the final hold is not counted
    assert LG.composition_runs([_sc(1)], [7.6])                                         # one long scene


def test_text_budget():
    items = [(1, (0, 0, 1, 1), "ILLUSTRATIVE MODEL"), (2, (0, 0, 1, 1), "ASSUMES 15 CM LENS"), (3, (0, 0, 1, 1), "SRC: NIST")]
    assert LG.text_budget_report(items) == []
    assert "3 chips" in LG.text_budget_report(items + [(4, (0, 0, 1, 1), "LOG SCALE"), ("_speed", (0, 0, 1, 1), "X2")])[0]


def test_unit_mix():
    assert LG.unit_mix(["*6 INCH* LENS", "ASSUMES 15 CM LENS"])
    assert LG.unit_mix(["1 CM SPOT", "15 CM LENS", "200X"]) == []
    assert LG.unit_mix(["20 C", "68 F"]) and LG.unit_mix(["90 KM/H", "56 MPH"])


def test_named_labels():
    labels = {"a": "SUN", "b": "3 CM", "c": "1 CM"}
    frame = [("a", (10, 120, 40, 130), "SUN"), ("c", (50, 120, 90, 130), "1 CM")]
    probs = LG.named_labels_report(labels, frame, "Blur the spot to 3 centimeters and it drops to about 22.")
    assert probs == ["label '3 CM' is named by the line but is not on screen"]
    frame.append(("b", (250, 120, 290, 130), "3 CM"))
    assert "cut by the frame edge" in LG.named_labels_report(labels, frame, "Blur the spot to 3 centimeters.")[0]
    assert LG.named_labels_report(labels, frame, "Same Sun, same shape.") == []


def test_peak_report():
    stats = {"s1": (100, 120.0, 0.5), "s9": (200, 150.0, 1.2)}
    assert LG.peak_report(stats, "s9") == []
    small = dict(stats, s9=(120, 150.0, 1.2))
    assert "of frame height" in LG.peak_report(small, "s9")[0]
    dim = dict(stats, s1=(100, 200.0, 0.5))
    assert any("brightest" in p for p in LG.peak_report(dim, "s9"))
    assert LG.peak_report(stats, "s4") == ["payoff scene s4 has no subject"]


def test_payoff_scene_and_v3_only():
    film = {"payoff_beat": "b6", "scenes": [{"id": "s1", "voice": [{"id": "v1", "beat": "b1"}]},
                                            {"id": "s7", "voice": [{"id": "v9", "beat": "b6"}]}]}
    assert G.payoff_scene(film) == "s7"

    class C:
        film = {"kit_version": 2}
    assert G.story_gates(C()) == {}


def test_music_energy_follows_beats():
    import numpy as np
    from psl.audio import mix
    film = {"scenes": [{"id": "s1", "voice": [{"id": "v1", "beat": "b1"}, {"id": "v2", "beat": "b4"}]}]}
    tl = {"voice": [{"id": "v1", "t": 0.2}, {"id": "v2", "t": 2.0}]}
    g = mix.energy_envelope([{"at": 0, "db": 0}, {"at": "b4", "db": -6}, {"at": 3.0, "db": 0}], film, tl, mix.SR * 4)
    assert abs(g[0] - 1) < 1e-6 and abs(g[2 * mix.SR] - 10 ** (-6 / 20)) < 1e-3 and abs(g[-1] - 1) < 1e-6
    assert mix.energy_envelope(None, film, tl, 10) is None
    import pytest
    with pytest.raises(ValueError):
        mix.energy_envelope([{"at": "b9", "db": 0}], film, tl, 10)
    assert np.all(np.diff(g[:2 * mix.SR]) <= 1e-9)
