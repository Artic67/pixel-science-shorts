"""Look gates: one passing and one failing fixture for each."""
import numpy as np

import archetypes
from psl import lookgates as LG


def _bands(h=120, w=120):
    """Three flat bands with a checker transition between each pair: dither where it belongs."""
    idx = np.zeros((h, w), dtype=np.uint8)
    idx[40:80] = 1
    idx[80:] = 2
    yy, xx = np.mgrid[0:h, 0:w]
    even = (yy + xx) % 2 == 0
    for y0, a, b in ((38, 0, 1), (78, 1, 2)):
        rows = slice(y0, y0 + 4)
        idx[rows] = np.where(even[rows], a, b)
    return idx


# ---------- a) dither ----------
def test_dither_on_gradient_bands_passes():
    r = LG.dither_report(_bands())
    assert r["ok"] and 0.03 < r["coverage"] < 0.15 and r["orphan"] < 0.05


def test_dither_over_the_whole_frame_fails():
    yy, xx = np.mgrid[0:120, 0:120]
    full = ((yy + xx) % 2).astype(np.uint8)                    # checker stipple everywhere: no flat area at all
    r = LG.dither_report(full)
    assert not r["ok"] and r["coverage"] > 0.9 and r["dense"] > 0.9


def test_dither_as_texture_on_a_flat_fill_fails():
    idx = np.zeros((120, 120), dtype=np.uint8)
    yy, xx = np.mgrid[0:120, 0:120]
    patch = (slice(40, 80), slice(40, 80))
    idx[patch] = np.where(((yy + xx) % 2 == 0)[patch], 0, 5)   # colour 5 exists nowhere as a flat area
    r = LG.dither_report(idx)
    assert not r["ok"] and r["orphan"] > 0.5


def test_engine_dither_is_inside_the_reference_range(pal):
    from psl import ROOT, read_json
    lim = read_json(ROOT / "references" / "style_bible.json")["dither"]["gate"]
    for name in ("harbor_skyline", "interior_floor", "cutaway_machine"):
        sc = archetypes.build_scene({"id": "t", "archetype": name, "dur": 4.0}, pal, 5)
        r = LG.dither_report(pal.quantize(sc.render(40)), lim["coverage_max"], lim["dense_max"])
        assert r["ok"], (name, r)


# ---------- b) caption-safe zone ----------
def test_calm_sky_under_the_caption_passes():
    luma = np.full((480, 270), 60.0, dtype=np.float32) + np.linspace(0, 12, 480, dtype=np.float32)[:, None]
    assert LG.caption_zone_report(luma, (37, 81), [(100, 200, 160, 300)])["ok"]


def test_busy_picture_or_subject_under_the_caption_fails():
    rng = np.random.default_rng(0)
    busy = rng.integers(0, 2, (480, 270)).astype(np.float32) * 120
    r = LG.caption_zone_report(busy, (37, 81))
    assert not r["ok"] and r["edge_share"] > 0.16
    calm = np.full((480, 270), 60.0, dtype=np.float32)
    r = LG.caption_zone_report(calm, (37, 81), [(100, 50, 160, 140)])
    assert not r["ok"] and r["subject_in_zone"]


def test_camera_keeps_the_subject_out_of_the_caption_rows(pal):
    spec = {"id": "t", "archetype": "cutaway_machine", "dur": 4.0,
            "camera": {"moves": [{"t0": 0, "t1": 4, "from": {"x": 0, "y": 40, "zoom": 2.0}, "to": {"x": 0, "y": 40, "zoom": 2.0}}]}}
    sc = archetypes.build_scene(spec, pal, 5)
    for t in (0.0, 2.0, 3.9):
        cam = sc.camera_at(t)
        b = sc.subject_fn(t)
        top = sc.project(b[0], b[1], sc.subject_depth, cam)[1]
        assert top >= 97, (t, top, cam)


# ---------- c) labels ----------
def test_label_layout_pass_and_fail():
    subject = (100, 200, 170, 320)
    good = [("a", (20, 150, 70, 160)), ("b", (190, 340, 250, 350))]
    assert LG.label_report(good, subject)["ok"]
    assert not LG.label_report([("a", (120, 220, 180, 230))], subject)["ok"]                  # on the subject
    assert not LG.label_report([("a", (20, 60, 70, 70))], subject)["ok"]                      # in the caption zone
    assert not LG.label_report([("a", (20, 150, 70, 160)), ("b", (60, 152, 110, 162))], subject)["ok"]   # on each other
    assert not LG.label_report([("a", (262, 150, 269, 160))], subject)["ok"]                  # at the frame edge


def test_label_placer_avoids_the_subject(pal):
    spec = {"id": "t", "archetype": "harbor_skyline", "dur": 4.0, "params": {"subject": "clock"},
            "annotations": [{"type": "label", "anchor": "clock", "text": "RUNS SLOW", "size": 2, "t": [0.5, 4.0], "dx": 0, "dy": 0},
                            {"type": "label", "anchor": "clock", "text": "TOWER CLOCK", "t": [0.5, 4.0], "dx": 0, "dy": 0}]}
    sc = archetypes.build_scene(spec, pal, 5)
    sc.render(60)
    b = sc.subject_fn(2.5)
    a_, b_ = sc.project(b[0], b[1], sc.subject_depth), sc.project(b[2], b[3], sc.subject_depth)
    labels = [(nid, box) for nid, box, _ in sc.text_log[60]]
    assert len(labels) == 2
    rep = LG.label_report(labels, (a_[0], a_[1], b_[0], b_[1]))
    assert rep["ok"], rep
    first = dict(sc._placed)
    sc2 = archetypes.build_scene(spec, pal, 5)
    sc2.render(90)
    sc2.render(60)
    assert {k: v[:2] for k, v in sc2._placed.items()} == {k: v[:2] for k, v in first.items()}, "placement does not depend on render order"


# ---------- d) scale honesty ----------
def test_scale_report_pass_and_fail():
    sizes = [{"name": "person", "meters": 1.7, "px": 48, "plane": "main"}, {"name": "pendulum", "meters": 12.0, "px": 338, "plane": "main"}]
    assert LG.scale_report(sizes, ["A *12 M* PENDULUM", "FALLS AT *9 M/S*"])["ok"], "speeds are not sizes"
    bad = [{"name": "person", "meters": 1.7, "px": 48, "plane": "main"}, {"name": "pendulum", "meters": 1.0, "px": 338, "plane": "main"}]
    r = LG.scale_report(bad, ["A *1 METRE* PENDULUM"])
    assert not r["ok"] and "px/m" in r["problems"][0]
    r = LG.scale_report(sizes, ["A *96 M* TOWER"])
    assert not r["ok"] and "96" in r["problems"][0]
    assert LG.size_numbers("ABOUT *2.5 KM* UP, 5 MM WIDE, 9 M/S") == [2500.0, 0.005]


def test_hall_pendulum_and_clock_declare_honest_sizes(pal):
    hall = archetypes.build_scene({"id": "t", "archetype": "interior_floor", "dur": 3.0}, pal, 5)
    assert LG.scale_report(hall.sizes)["ok"], hall.sizes
    wrong = archetypes.build_scene({"id": "t", "archetype": "interior_floor", "dur": 3.0, "params": {"length_m": 1.0, "people": 1}}, pal, 5)
    assert not LG.scale_report(wrong.sizes, ["A *1 METRE* PENDULUM"])["ok"], "a 1 m pendulum cannot be drawn hall-high beside a person"
    clock = archetypes.build_scene({"id": "t", "archetype": "cutaway_machine", "dur": 3.0, "params": {"length_m": 1.0}}, pal, 5)
    assert LG.scale_report(clock.sizes, ["A *1 METRE* PENDULUM"])["ok"], clock.sizes


# ---------- e) light plan ----------
def test_every_archetype_states_its_light(pal):
    for name in archetypes.load():
        sc = archetypes.build_scene({"id": "t", "archetype": name, "dur": 2.0}, pal, 5)
        lp = sc.light_plan
        assert lp.get("key") and lp.get("rim") and lp.get("practicals"), name
