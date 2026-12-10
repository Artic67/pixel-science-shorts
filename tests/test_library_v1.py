"""Library v1 (psl.style, depth, sprites, dataviz, fields, numbers, plan, reviewer) and kit fixes 1 to 10."""
import json
import sys
from pathlib import Path

import numpy as np
import pytest

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "scripts"))
sys.path.insert(0, str(KIT))

from archetypes import build_scene  # noqa: E402
from psl import dataviz, depth, fields, numbers, plan, style  # noqa: E402
from psl.palette import Palette, grade  # noqa: E402

PAL = Palette()
NEW = ["bk_space", "bk_storm", "bk_split_ab", "bk_industry", "bk_hangar", "bk_cutaway_panel", "bk_field_ab"]


def scene(arch, params=None, cam="push", dur=4.0):
    return build_scene({"id": "t", "archetype": arch, "params": params or {}, "dur": dur, "camera": {"setup": cam}}, PAL, 1, 24)


# ---------------- style
def test_version_and_tokens():
    assert style.LIB_VERSION.count(".") == 2
    assert set(style.PALETTES) >= {"water", "windows", "sun", "storm"}
    for p in style.PALETTES.values():
        for c in p["base"] + (p["haze"], p["band"]):
            PAL.c(c)                                   # every token is a palette colour
    assert style.SAFE["caption"][3] == round(480 * 0.22)


def test_keyword_marks_exactly_one():
    assert style.keyword("RAIN IS ACID", "acid") == "RAIN IS *ACID*"
    with pytest.raises(ValueError):
        style.keyword("RAIN IS *ACID*", "RAIN")
    with pytest.raises(ValueError):
        style.keyword("RAIN", "SNOW")


def test_value_chip_leader_line():
    sc = scene("bk_split_ab")
    cv = sc.canvas()
    box = style.value_chip(cv, "20X", 20, 200, target=(150, 300))
    a = np.array(cv.im)
    assert a[300 + cv.oy, 150 + cv.ox, 3] == 255                    # leader reaches the target
    assert box[2] > box[0] and box[3] > box[1]


# ---------------- depth (R10 to R13, R22, R24)
def test_k_of_z_table():
    assert [depth.k_of_z(z) for z in (0, 0.3, 0.5, 0.75, 1.0)] == [0.1, 0.3, 0.6, 1.0, 1.6]


@pytest.mark.parametrize("arch", NEW)
def test_archetype_depth_contract(arch):
    sc = scene(arch)
    names = [p["name"] for p in sc.planes if p["role"] != "ui"]
    assert len(names) >= 5, names
    occ = sc.info.get("occluders")
    assert occ and 0.08 <= occ[0]["share_cam"] <= 0.12, occ        # R24 under the scene camera
    assert sc.info.get("ambient"), "R22: an ambient motion layer"
    img = sc.render(int(sc.frames * 0.6))
    assert img.shape == (480, 270, 3) and img.std() > 8


def test_occluder_avoids_boxes():
    sc = scene("bk_split_ab")
    it = next(i for i in sc.items if "occluder" in i)
    m = it["arr"][sc.M:sc.M + sc.H, sc.M:sc.M + sc.W, 3] > 127
    from archetypes import bk_split_ab as S
    assert not m[S.BASE - S.BAR_H - 20:S.BASE + 6, S.AX - S.BAR_W:S.BX + S.BAR_W].any()
    assert not m[:style.SAFE["caption"][3]].any()


def test_ambient_moves():
    sc = scene("bk_space")
    it = next(i for i in sc.items if i.get("name") == "motes")
    a, b = sc.canvas(), sc.canvas()
    it["draw"](a, 0.0)
    it["draw"](b, 1.0)
    assert (np.array(a.im) != np.array(b.im)).any()


def test_plane_id_buffer():
    sc = scene("bk_storm", {"strike": 0.62})
    ids, planes, layers = depth.plane_ids(sc, 1.0)
    assert ids.shape == (480, 270) and len(planes) == len(layers)
    assert len(np.unique(ids[ids >= 0])) >= 4


def test_depth_check_haze_share_passes_on_library_scenes():
    import depth_check
    for arch, p in (("bk_space", {}), ("bk_storm", {"strike": 0.62}), ("bk_split_ab", {})):
        r = depth_check.check_scene(scene(arch, p), PAL)
        assert r["ok"], (arch, r)


def test_depth_check_ignores_dark_saturation():
    """Kit fix 2: chroma, not HSV ratio: navy (dark, HSV-saturated) is not more saturated than a lit orange."""
    import depth_check
    navy = np.array([[PAL.c("navy")[:3]] * 4] * 4, np.float32)
    orange = np.array([[PAL.c("orange")[:3]] * 4] * 4, np.float32)
    assert depth_check._sat_lum(navy)[0] < depth_check._sat_lum(orange)[0]


# ---------------- dataviz and fields
def test_log_bar_height():
    sc = scene("bk_split_ab")
    cv = sc.canvas()
    top = dataviz.log_bar(cv, 40, 400, 30, 200, 1e3, 1, 1e6, qualifier=False, axis=False)
    assert abs((400 - top) - 100) < 1e-6                              # 3 of 6 decades


def test_bands_and_streamlines():
    v = np.linspace(0, 4, 100).reshape(10, 10)
    b = fields.bands(v, np.linspace(1.0, 3.4, len(fields.HEAT) - 1), mask=v < 3.9)
    assert b.max() == fields.HOLE and b[0, 0] == 0
    vx, vy = np.zeros((40, 40)), np.ones((40, 40))
    lines = fields.streamlines(vx, vy, [(20, 2)])
    assert len(lines) == 1 and np.allclose(lines[0][:, 0], 20) and lines[0][-1, 1] > 30


def test_split_ab_mirrors_halves():
    sc = scene("bk_split_ab")
    cv = sc.canvas()
    dataviz.split_ab(cv, lambda c, t, x0, x1: c.rect(-48, 0, 400, 50, "red"),
                     lambda c, t, x0, x1: c.rect(-48, 0, 400, 50, "teal"), 0.0, labels=("A", "B"))
    a = np.array(cv.im)
    assert tuple(a[20 + cv.oy, 40 + cv.ox, :3]) == PAL.c("red")[:3]
    assert tuple(a[20 + cv.oy, 230 + cv.ox, :3]) == PAL.c("teal")[:3]


# ---------------- kit fix 1: hold ending
def test_hold_ending_rules():
    from psl import checks, gates
    film = {"scenes": [{"archetype": "bk_space"}, {"archetype": "bk_split_ab"}], "ending": "hold"}
    errs, _ = checks.check_script(dict(film, scenes=[dict(s, voice=[]) for s in film["scenes"]]), None)
    assert not any(e.startswith("loop-friendly") for e in errs)
    still = [np.zeros((10, 10), np.uint8)] * 30
    assert gates.hold_problems(still, 24)[0]
    moving = [np.full((10, 10), i % 2, np.uint8) for i in range(30)]
    assert not gates.hold_problems(moving, 24)[0]


# ---------------- kit fix 4: numbers gate
FACTS = {"facts": [{"id": "f5", "value": 2.8, "unit": "pH", "display": ["2.8"]},
                   {"id": "d2", "value": 31.6, "unit": "ratio", "display": ["32X", "32"]}]}


def test_numbers_strict_catches_vinegar():
    film = {"scenes": [{"id": "s5", "numbers": [{"text": "VINEGAR 3", "fact": "f5"}, {"text": "20X", "fact": "d2"}],
                        "annotations": [{"text": "VINEGAR 3"}, {"text": "20X"}]}]}
    probs = numbers.check(film, FACTS)
    assert len(probs) == 2 and "f5" in probs[0] and "d2" in probs[1]


def test_numbers_undeclared_and_audit():
    film = {"scenes": [{"id": "s1", "annotations": [{"text": "ABOUT 32X"}, {"text": "PH 9"}]}], "numbers_gate": True}
    assert any("not declared" in p for p in numbers.check(film, FACTS))
    rows = numbers.audit(film, FACTS)
    assert rows[0][3] == ["d2"] and rows[1][3] == []


# ---------------- kit fix 5: word-level caption timing
def test_caption_word_offsets():
    from psl import gates
    aligned = {"lines": {"v1": {"t": 0, "words": [["Vinegar", 1.0, 1.4, "m"], ["is", 1.4, 1.5, "m"], ["20", 1.6, 1.9, "m"]]}}}
    caps = [{"text": "*VINEGAR* 20X", "t": 0.3, "voice": "v1"}, {"text": "*VINEGAR* 20X", "t": 1.0, "voice": "v1"}]
    rows, _ = gates.caption_word_offsets(caps, aligned)
    offs = {(r[2], r[1]): r[4] for r in rows}
    assert offs[(0.3, "VINEGAR")] == -0.7                              # 0.7 s early: R20 fail
    assert -0.15 <= offs[(1.0, "VINEGAR")] <= 0.25


# ---------------- kit fix 6: plan check
def test_plan_check():
    a = {"id": "s1", "archetype": "bk_space", "camera": {"setup": "push"}, "plan": {"scale": "wide", "hue": "navy"}}
    b = dict(a, id="s2")
    c = {"id": "s3", "archetype": "bk_storm", "camera": {"setup": "truck"}, "plan": {"scale": "wide", "hue": "grey"}}
    probs, _ = plan.check({"scenes": [a, b, c]})
    assert len(probs) == 1 and probs[0].startswith("s1 -> s2")


# ---------------- kit fix 9: reviewer
def test_reviewer_unavailable(monkeypatch, tmp_path):
    from psl import reviewer
    (tmp_path / "review").mkdir()
    (tmp_path / "review" / "pack.json").write_text(json.dumps({"pack": "p1"}), encoding="utf-8")
    monkeypatch.setattr(reviewer.headless, "find_claude", lambda which=None: None)
    ran, note, _ = reviewer.run(tmp_path)
    assert not ran and "unavailable" in note
    assert reviewer.stale(tmp_path)


# ---------------- kit fix 10: scaffold
def test_new_film_scaffold(tmp_path):
    import subprocess
    r = subprocess.run([sys.executable, str(KIT / "scripts" / "psci.py"), "new", "demo-film", "--into", str(tmp_path),
                        "--ending", "hold", "--palette", "storm"], capture_output=True, text=True,
                       env={**__import__("os").environ, "PSCI_NO_VENV": "1", "PYTHONUTF8": "1"})
    assert r.returncode == 0, r.stderr
    d = tmp_path / "demo-film"
    fj = json.loads((d / "film.json").read_text(encoding="utf-8"))
    assert fj["ending"] == "hold" and fj["palette"] == "storm" and fj["numbers_gate"] is True
    assert (d / "proposals").is_dir() and (d / "script.json").exists() and (d / "facts.json").exists()
    stub = (d / "scene_stub.py").read_text(encoding="utf-8")
    assert "from psl import dataviz, depth, sprites, style" in stub
    compile(stub, "scene_stub.py", "exec")


def test_split_counter_format():
    from archetypes.bk_split_ab import fmt_value
    assert [fmt_value(v) for v in (1.14e-5, 0.5, 10.0, 170000)] == ["0.00001", "0.50", "10.0", "170,000"]
