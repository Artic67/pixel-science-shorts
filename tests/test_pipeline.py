"""End to end on a tiny film without TTS: cache, selective re-render, transitions, encode, gates, review pack, CLI."""
import copy
import shutil
import subprocess
import sys

import numpy as np
import pytest

from conftest import ROOT, tiny_facts, tiny_film
from psl import checks, gates as G, pack, render, spec, write_json

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="ffmpeg not installed")


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    d = tmp_path_factory.mktemp("film")
    film = tiny_film()
    film["caption"] = {"from_zero": True}                              # G37: text from frame 0
    for sc in film["scenes"]:                                          # G39: labels at 32 px or more
        for n in sc.get("annotations", []):
            if n.get("type") in ("label", "counter"):
                n["size"], n["plate"] = 2, True                         # plate: contrast 4.5:1 on any sky
    res, tl = spec.resolve(film)
    paths, rendered = render.render_film(res, d / "build", workers=1, log=lambda *_: None)
    mp4 = d / "build" / "draft.mp4"
    render.encode(res, tl, paths, mp4, log=lambda *_: None)
    return {"dir": d, "film": film, "res": res, "tl": tl, "paths": paths, "rendered": rendered, "mp4": mp4}


def test_first_build_renders_everything_then_nothing(built):
    assert built["rendered"] == ["s1", "s2", "s3"]
    paths, rendered = render.render_film(built["res"], built["dir"] / "build", workers=1, log=lambda *_: None)
    assert rendered == [] and paths == built["paths"]


def test_revision_re_renders_only_the_touched_scene(built):
    film = copy.deepcopy(built["film"])
    film["scenes"][0]["grade"] = {"warmth": 0.2}                       # "make the sunset warmer"
    film["caption"] = {"band_alpha": 0.18}                             # "caption is too dark"
    res, tl = spec.resolve(film)
    _, rendered = render.render_film(res, built["dir"] / "build", workers=1, log=lambda *_: None)
    assert rendered == ["s1"]
    film["scenes"][1]["params"] = {"time_scale": 0.6}                  # "slow the pendulum"
    res, tl = spec.resolve(film)
    _, rendered = render.render_film(res, built["dir"] / "build", workers=1, log=lambda *_: None)
    assert rendered == ["s2"]


def test_output_file_and_gates(built):
    info = G.probe(built["mp4"])
    assert (info["width"], info["height"]) == (1080, 1920) and abs(info["fps"] - 24) < 0.01
    gates, ctx = G.run_all(built["res"], built["tl"], built["paths"], built["dir"], built["mp4"], None)
    expected_fail = {"file"}                                            # the tiny film is far shorter than 50 s
    expected_fail |= {"G43_opening_motion", "G44_coherent_floor"}      # its slow pendulum has no hook beats (phase 5 gates)
    expected_fail |= {"caption_word_timing"}                          # the test voice has no forced alignment (R20)
    failed = {k for k, g in gates.items() if not g["ok"]}
    assert failed <= expected_fail, {k: gates[k]["detail"] for k in failed - expected_fail}
    for k in ("palette", "integer_scale", "static_layers", "dither_shimmer", "motion_floor", "visual_events", "pops",
              "loop_seam", "text_layout", "tabular_numerals", "caption_coverage", "number_sync", "band_alpha", "luma",
              "text_contrast", "scene_load", "subject_visibility", "detail_density"):
        assert gates[k]["ok"], (k, gates[k]["detail"])
    assert gates["band_alpha"]["worst"] <= 0.35
    index = pack.build(built["res"], built["tl"], built["paths"], built["dir"], gates, ctx, None, checks.check_facts(tiny_facts())[1], log=lambda *_: None)
    r = built["dir"] / "review"
    assert index["sheets"] and len(index["keyframes"]) == 3 and index["crops"]
    for name in ("qc_report.md", "fact_ledger.md", "pack.json", index["sheets"][0]["file"], index["keyframes"][0]["file"], index["crops"][0]["file"]):
        assert (r / name).exists(), name


def test_transitions_blend_two_scenes(built):
    a = np.zeros((480, 270), dtype=np.uint8)
    b = np.ones((480, 270), dtype=np.uint8)
    for kind in ("dither", "iris", "whip"):
        early, late = render.transition(kind, a, b, 0.15).mean(), render.transition(kind, a, b, 0.85).mean()
        assert 0 <= early < late <= 1, kind
    assert (render.transition("cut", a, b, 0.5) == b).all()


def test_dark_caption_band_is_caught(built):
    """The defect that sank an earlier film: an overlay too dark. The ceiling holds even if a film asks for more."""
    film = copy.deepcopy(built["film"])
    film["caption"] = {"band_alpha": 0.8}
    assert render.caption_cfg(film)["band_alpha"] <= 0.35


def test_cli_check_and_diff(tmp_path):
    d = tmp_path / "films" / "t"
    d.mkdir(parents=True)
    write_json(d / "film.json", tiny_film())
    write_json(d / "facts.json", tiny_facts())
    write_json(d / "brief.json", {"topic": "t"})
    cli = [sys.executable, str(ROOT / "scripts" / "psci.py")]
    p = subprocess.run(cli + ["check", str(d)], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 1 and "spoken words" in p.stdout and "facts.json: ok" in p.stdout
    p = subprocess.run(cli + ["catalog"], capture_output=True, text=True, encoding="utf-8")
    assert p.returncode == 0 and "harbor_skyline" in p.stdout and "human_scale" in p.stdout
    (d / "build").mkdir()
    write_json(d / "build" / "film.last.json", tiny_film())
    film = tiny_film()
    film["scenes"][0]["grade"] = {"warmth": 0.2}
    write_json(d / "film.json", film)
    p = subprocess.run(cli + ["diff", str(d)], capture_output=True, text=True, encoding="utf-8")
    assert "scene s1.grade" in p.stdout and "['s1']" in p.stdout
