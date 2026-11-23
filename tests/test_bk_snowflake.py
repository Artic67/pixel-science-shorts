"""bk_snowflake: every mode builds and renders deterministically, detail and light floors, six-fold symmetry exact in
the core by construction, nearly (not exactly) alike outside it, two paths give two shapes, the zoom scale is honest."""
import numpy as np
import pytest

import archetypes
from archetypes import bk_snowflake as B

LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
FLAKE = {"params": {"mode": "flake", "strip": 1.0}, "motion": [{"param": "grow", "keys": [[0, 0], [3.5, 1]]},
                                                               {"param": "pulse", "keys": [[2.0, 0], [3.0, 1]]}]}
HOOK = {"params": {"mode": "flake", "cell_px": 7, "tilt": 0.7, "facets": 1, "grow": 0.0}}
PAIR = {"params": {"mode": "pair"}, "motion": [{"param": "grow", "keys": [[0, 0], [3.5, 1]]}]}
ZOOM = {"params": {"mode": "zoom", "cell_px": 1.0, "start_x": 68, "size_mm": 4.0},
        "motion": [{"param": "zoom_log", "keys": [[0, 0], [3.8, 1]]}]}


def _scene(pal, extra, camera=None):
    spec = {"id": "t", "archetype": "bk_snowflake", "dur": 4.0}
    spec.update(extra)
    if camera:
        spec["camera"] = {"setup": camera}
    return archetypes.build_scene(spec, pal, film_seed=5)


@pytest.mark.parametrize("extra", [FLAKE, HOOK, PAIR, ZOOM])
def test_floors_determinism_and_luma(pal, extra):
    sc = _scene(pal, extra)
    d = sc.describe()
    assert d["depth_layers"] >= 3 and d["lights"] >= 1 and d["particles"] >= 1 and len(d["kinds"]) >= 8 and d["secondary"]
    for f in (10, 50, 90):
        a = pal.quantize(sc.render(f))
        sc.render(5)
        assert (a == pal.quantize(sc.render(f))).all()
        lum = pal.rgb[a].astype(np.float32) @ LUMA
        assert lum.mean() >= 35 and lum[144:336, 81:189].mean() >= 43          # dark-key floors (before its grade)
    for name, fn, region in sc.asserts:
        for t in (0.5, 1.7, 3.3):
            x0, y0, x1, y1 = fn(t)
            assert x0 >= region[0] - 0.5 and y0 >= region[1] - 0.5 and x1 <= region[2] + 0.5 and y1 <= region[3] + 0.5, name


def _images(sim, cells):
    """Value of each of the 12 symmetry images of cells (q, r) in the birth map."""
    c = sim["N"] // 2
    out = []
    for q, r in cells:
        X, Y, Z = q, -q - r, r
        vals = []
        for _ in range(6):
            for a, b in ((X, Z), (X, Y)):
                vals.append(int(sim["birth"][a + c, b + c]))
            X, Y, Z = -Z, -X, -Y
        out.append(vals)
    return out


def test_core_is_six_fold_by_construction_and_outside_nearly():
    sim = B.grow_crystal(B.DEF_PATH, 56, 3, 0.1, 11)
    core = [(q, r) for q in range(-20, 21) for r in range(-20, 21) if max(abs(q), abs(r), abs(q + r)) <= 22]
    assert all(len(set(v)) == 1 for v in _images(sim, core))
    outer = [(q, r) for q in range(-52, 53) for r in range(-52, 53) if 25 <= max(abs(q), abs(r), abs(q + r)) <= 52]
    n = sim["steps"]
    states = [[b <= n for b in v] for v in _images(sim, outer)]
    touched = [s for s in states if any(s)]
    agree = sum(max(sum(s), 12 - sum(s)) for s in touched) / (12 * len(touched))
    assert 0.75 < agree < 0.99                            # nearly alike: side branches differ a little between arms
    exact = B.grow_crystal(B.DEF_PATH, 56, 3, 0.0, 11)
    assert all(len(set(v)) == 1 for v in _images(exact, outer))
    assert (sim["birth"] <= n).sum() > 1500


def test_two_paths_two_shapes_same_seed():
    a = B.grow_crystal(B.DEF_PATH, 56, 3, 0.1, 11)
    b = B.grow_crystal(B.DEF_PATH_B, 56, 3, 0.1, 23)
    assert (a["birth"] == 0).sum() == (b["birth"] == 0).sum()          # the same hexagonal seed
    ma, mb = a["birth"] <= a["steps"], b["birth"] <= b["steps"]
    assert (ma ^ mb).sum() > 0.3 * min(ma.sum(), mb.sum())


def test_growth_is_stepped_and_monotone(pal):
    sc = _scene(pal, FLAKE)
    steps = [sc.values["steps"](f / 24) for f in range(0, 96)]
    assert steps == sorted(steps) and len(set(steps)) <= 37 and len(set(steps)) > 10
    assert sc.values["temp_c"](0.0) == -2 and any(sc.values["temp_c"](f / 24) == -15 for f in range(96))


def test_zoom_scale_bar_and_declared_sizes(pal):
    sc = _scene(pal, ZOOM)
    sizes = {s["name"]: s for s in sc.sizes}
    assert abs(sizes["ice lattice spacing a"]["meters"] - 0.45176e-9) < 1e-15
    assert sizes["snow crystal tip to tip"]["meters"] == pytest.approx(0.004)
    bars = []
    for f in (0, 30, 60, 94):
        sc.render(f)
        bars.append(sc.scale_bar_log[f])
    assert bars == sorted(bars, reverse=True) and bars[0] >= 1e-4 and bars[-1] <= 1e-9
    assert B._fmt_bar(0.5e-9) == "0.5 NM" and B._fmt_bar(1e-3) == "1 MM" and B._fmt_bar(2e-5) == "0.02 MM"
    mpp = B.prerender_mpp(lambda n, t=0.0: sc.P(n, t))
    assert mpp(3.9) == pytest.approx(sc.values["m_per_px"](3.9))


def test_every_camera(pal):
    for cam in B.CAMERAS:
        sc = _scene(pal, FLAKE, camera=cam)
        sc.render(12)


def test_length_gates_read_nanometres():
    from psl.lookgates import size_numbers
    from psl.refgates import caption_scale_problems, length_in
    assert length_in("HEXAGONS *0.45 NM* APART") == pytest.approx(0.45e-9)
    assert size_numbers("HEXAGONS 0.45 NM APART") == [pytest.approx(0.45e-9)]
    assert caption_scale_problems([(0.0, 1.0, "*0.45 NM*")], {f: 1e-4 for f in range(24)}, 24)
    assert not caption_scale_problems([(0.0, 1.0, "*0.45 NM*")], {f: 5e-10 for f in range(24)}, 24)


def test_zoom_macro_times_take_voice_expressions():
    """film-spec: any time field takes voice-relative expressions; the zoom macro's t did not (a 'v6' crashed the build)."""
    from psl import spec
    film = {"format": spec.FORMAT, "title": "T?", "slug": "t", "seed": 1, "audio": {"mood": "wonder"},
            "scenes": [{"id": "s1", "archetype": "bk_snowflake", "params": {"mode": "flake"},
                        "zoom_macro": {"dir": "push", "t": ["v2", "end"], "zoom": [1.0, 1.5], "anchor": "tip1"},
                        "voice": [{"id": "v1", "text": "One two three four.", "caption": "*ONE*"},
                                  {"id": "v2", "text": "Five six seven eight.", "caption": "*FIVE*"}]}]}
    res, _ = spec.resolve(film)
    t0, t1 = res["scenes"][0]["zoom_macro"]["t"]
    assert 0.5 < t0 < t1 == pytest.approx(res["scenes"][0]["dur"], abs=0.01)


def _graded(pal, sc, f):
    from psl import refkit
    from psl.palette import grade
    return pal.quantize(grade(sc.render(f), refkit.preset_grade({"palette_preset": "dark-key"}, {})))


@pytest.mark.parametrize("extra", [FLAKE, PAIR, ZOOM])
def test_dither_stays_on_edges_under_the_dark_key_grade(pal, extra):
    """Film snowflake-growth: a long indigo-violet sky ramp, a blue0 sky band and a 1 px checker dissolve in the zoom
    each made orphan dither (blue0, grey3, salmon, rose and amber grade to two-colour checkers under dark-key)."""
    from psl import lookgates as LG
    sc = _scene(pal, extra)
    for f in (24, 60, 90):
        r = LG.dither_report(_graded(pal, sc, f), 0.145, 0.304)
        assert r["ok"], (f, r)


def test_strip_labels_wait_for_the_strip_to_land(pal):
    """G39 measured '-2 C' with its box cut by the frame bottom while the strip slid in."""
    sc = _scene(pal, {"params": {"mode": "flake"}, "motion": [{"param": "strip", "keys": [[0, 0], [1.0, 1]]}]})
    sc.render(12)
    assert not any("C" in str(it[-1]) for it in sc.layer_text_log.get(12, []))
    sc.render(48)
    labels = [it for it in sc.layer_text_log.get(48, []) if str(it[-1]).endswith(" C")]
    assert len(labels) == 3 and all(b[3] <= 478 for _, b, _ in labels)


def test_foreground_plane_and_coherent_motion_in_the_lattice_hold(pal):
    """depth_planes wants a framing foreground; G44 wants coherent motion even while the zoom holds on the lattice."""
    from psl import refgates as RG
    hold = {"params": {"mode": "zoom", "cell_px": 1.0, "start_x": 68, "size_mm": 4.0},
            "motion": [{"param": "zoom_log", "keys": [[0, 1], [4.0, 1]]}]}
    sc = _scene(pal, hold)
    assert any(it["kind"] == "layer" and it["depth"] > 1.0 and it.get("static") for it in sc.items)
    lum = np.stack([pal.rgb[_graded(pal, sc, f)].astype(np.float32) @ LUMA for f in range(0, 48)])
    s = RG.coherent_series(lum, 24, skip_rows=100)
    assert float(s[3:].mean()) > RG.COH_FLOOR


def test_spacing_anchors_are_lattice_neighbours_clear_of_the_subject(pal):
    """label_layout: the SPACING dimension sat inside the subject box; its anchors were not ring centres either."""
    sc = _scene(pal, ZOOM)
    t = 3.95
    (ax, ay), (bx, by) = sc.anchors["cell_a"][0](t), sc.anchors["cell_b"][0](t)
    assert np.hypot(bx - ax, by - ay) == pytest.approx(B.LATTICE_PX, rel=0.02)
    x0, y0, x1, y1 = sc.subject_fn(t)
    assert min(ay, by) > y1 + 10


def test_dim_text_takes_a_plate(pal):
    """G39 read the SPACING dimension at 4.1:1 over the lattice; labels and tags had an opt-in plate, dims did not."""
    from psl import refgates as RG
    base = {"params": {"mode": "zoom", "cell_px": 1.0, "start_x": 68, "size_mm": 4.0},
            "motion": [{"param": "zoom_log", "keys": [[0, 1], [4.0, 1]]}]}
    out = {}
    for plate in (False, True):
        n = {"type": "dim", "anchor": "cell_a", "b": "cell_b", "text": "SPACING", "size": 2, "t": [0.5, 4.0]}
        if plate:
            n["plate"] = True
        sc = _scene(pal, dict(base, annotations=[n]))
        idx = _graded(pal, sc, 60)
        box = next(b for _, b, txt in sc.text_log[60] if txt == "SPACING")
        out[plate] = RG.label_metrics(idx, box, pal)[1]
    assert out[True] >= 4.5 and out[True] > out[False]
