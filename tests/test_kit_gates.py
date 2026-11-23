"""New gates (caption placeholders, visual events, text margin), caption wrapping, and deliver --best-effort."""
import argparse
import json

import numpy as np
import pytest

from psl import preset
from psl import gates as G
from psl.captions import layout, margin_px, max_line_width, render


# ---------- K1 caption placeholders ----------
def test_placeholder_text_fails():
    caps = [{"t": 1.0, "end": 3.0, "text": "THE BALL WEIGHS *____* TONNES"}]
    assert G.caption_placeholder_problems(caps)


def test_hidden_number_fails_and_clean_caption_passes():
    hidden = [{"t": 1.0, "end": 3.0, "reveal_t": 1.8, "text": "A *660-TONNE* BALL"}]
    assert G.caption_placeholder_problems(hidden)
    clean = [{"t": 1.0, "end": 3.0, "reveal_t": 1.0, "text": "A *660-TONNE* BALL"},
             {"t": 3.0, "end": 5.0, "text": "WHY A GOLDEN BALL?"}]
    assert G.caption_placeholder_problems(clean) == []


def test_number_sync_reads_caption_track():
    class C:
        tl = {"cues": [{"number": "660", "voice": "v1", "kind": "caption", "spoken_t": 2.0, "shown_t": 2.0}],
              "captions": [{"t": 1.0, "end": 4.0, "reveal_t": 3.0, "text": "A *660* BALL", "voice": "v1"}]}
    r = G.g_number_sync(C())
    assert not r["ok"] and r["worst"] == 1.0
    C.tl["captions"][0]["reveal_t"] = 1.8
    assert G.g_number_sync(C())["ok"]


# ---------- K2 visual events ----------
def _tl(caps):
    return {"fps": 24, "duration": 20.0, "scenes": [{"id": "a", "t": 0.0}, {"id": "b", "t": 10.0}], "captions": caps}


def test_camera_moves_do_not_count():
    tl = _tl([{"t": 0.2, "end": 9.0, "text": "ONE"}, {"t": 10.2, "end": 19.0, "text": "TWO"}])
    metas = {"a": {"events": [(3.0, "camera"), (6.0, "camera")], "text_log": {}}, "b": {"events": [], "text_log": {}}}
    ev = sorted({t for t, _ in G.event_list(tl, {"scenes": []}, metas)})
    gaps = G.event_gaps(ev, tl["duration"], 4.0)
    assert (0.2, 10.0, 9.8) in gaps and any(a == 10.2 for a, _, _ in gaps)


def test_annotations_labels_and_reveal_tracks_count():
    tl = _tl([{"t": 0.2, "end": 9.0, "text": "ONE"}, {"t": 10.2, "end": 19.0, "text": "TWO"}])
    film = {"scenes": [{"id": "a", "annotations": [{"type": "ring", "t": [3.5, 9.0]}],
                        "motion": [{"param": "reveal", "keys": [[7.0, 0.0], [8.0, 1.0]]}, {"param": "wind", "keys": [[1.0, 0.0], [2.0, 1.0]]}]},
                       {"id": "b"}]}
    metas = {"a": {"events": [], "text_log": {}},
             "b": {"events": [], "text_log": {"72": [["lbl", [10, 200, 50, 205], "6.6 S"]], "96": [["lbl", [10, 200, 50, 205], "6.6 S"]]}}}
    ev = sorted({t for t, _ in G.event_list(tl, film, metas)})
    assert 3.5 in ev and 7.0 in ev and 13.0 in ev and 1.0 not in ev
    assert 14.0 not in ev                                   # a label seen again is not new
    gaps = G.event_gaps(ev, tl["duration"], 4.0)
    assert gaps == [(13.0, 20.0, 7.0)]


def test_caption_repeat_is_not_a_change():
    tl = _tl([{"t": 0.0, "end": 2.0, "text": "SAME"}, {"t": 2.0, "end": 4.0, "text": "SAME"}])
    kinds = [k for t, k in G.event_list(tl, {}, {}) if k == "caption"]
    assert len(kinds) == 1


# ---------- K3 text margin and wrapping ----------
def test_caption_wraps_to_keep_margin(pal):
    cfg = dict(preset()["caption"], max_width=400)          # a film override that would let one line run wide
    lim = max_line_width(cfg, 270)
    assert lim == 270 - 2 * (margin_px(270) + cfg["scale"])
    lines = layout("THE BALL MOVES *1.5 M* EACH WAY IN A TYPHOON", cfg, 270)
    assert len(lines) == 2
    assert ("1.5", True) in [w for ln in lines for w in ln]   # highlights survive the wrap
    r = render("8 HYDRAULIC DAMPERS AND *ONE* GOLDEN BALL", pal, cfg, (270, 480))
    probs, worst = G.text_margin_problems([{"t": 0, "text": "8 HYDRAULIC DAMPERS AND *ONE* GOLDEN BALL"}], {}, pal, cfg, (270, 480))
    assert r["lines"] == 2 and not probs and worst >= 24


def test_default_captions_keep_margin(pal):
    cfg = preset()["caption"]
    caps = [{"t": 0, "text": t} for t in ("8 HYDRAULIC DAMPERS", "*1.7%* OF THE TOWER", "THE BALL MOVES *1.5 M* EACH WAY IN A TYPHOON")]
    probs, worst = G.text_margin_problems(caps, {}, pal, cfg, (270, 480))
    assert not probs and worst >= 24


def test_label_at_edge_fails(pal):
    cfg = preset()["caption"]
    logs = {"s1": {"10": [["a0", [0, 200, 40, 205], "EDGE"]], "11": [["a1", [100, 200, 140, 205], "OK"]]}}
    probs, _ = G.text_margin_problems([], logs, pal, cfg, (270, 480))
    assert len(probs) == 1 and "a0" in probs[0]


# ---------- K6 deliver --best-effort ----------
def _film_dir(tmp_path, gates_ok):
    import psci  # noqa: F401
    d = tmp_path / "f"
    (d / "build").mkdir(parents=True)
    (d / "review").mkdir()
    (d / "build" / "film.mp4").write_bytes(b"\0" * 16)
    (d / "build" / "gates.json").write_text(json.dumps({
        "pack": "p1", "draft": False, "ok": gates_ok, "failed": [] if gates_ok else ["visual_events"],
        "gates": {"visual_events": {"ok": gates_ok, "detail": "gap 20.1-26.0 (5.9 s)"}}}))
    (d / "review" / "pack.json").write_text(json.dumps({"pack": "p1", "keyframes": [{"scene": "s1"}]}))
    axes = preset()["style_match"]["axes"]
    (d / "review" / "checklist.json").write_text(json.dumps({"pack": "p1", "items": {"depth_layers": {"answer": "no", "evidence": "flat sky"}}}))
    (d / "review" / "viewer.json").write_text(json.dumps({"pack": "p1", "verdict": "fail", "defects": ["ball looks outdoors"],
                                                          "confusions": ["3-9 s: where is the ball"]}))
    (d / "film.json").write_text(json.dumps({"title": "WHY A BALL?", "scenes": []}))
    (d / "facts.json").write_text(json.dumps({"claim": "c", "facts": [
        {"id": "f2", "statement": "mass", "value": 660, "unit": "t", "type": "measured", "source": "https://example.org/a"},
        {"id": "f3", "statement": "short tons", "value": 727.5, "unit": "short ton", "type": "computed", "from": ["f2"],
         "check": {"expr": "f2*1000/907.18474"}}]}))
    return d


def test_deliver_strict_refuses(tmp_path):
    import psci
    d = _film_dir(tmp_path, gates_ok=True)
    with pytest.raises(SystemExit) as e:
        psci.cmd_deliver(argparse.Namespace(film_dir=str(d), best_effort=False))
    assert "STOPPED" in str(e.value.code)
    assert not (d / "out" / "film.mp4").exists()


@pytest.mark.parametrize("gates_ok", [True, False])
def test_deliver_best_effort_writes_defects(tmp_path, capsys, gates_ok):
    import psci
    d = _film_dir(tmp_path, gates_ok)
    psci.cmd_deliver(argparse.Namespace(film_dir=str(d), best_effort=True))
    out = d / "out"
    for name in ("film.mp4", "sources.md", "description.txt", "DEFECTS.md"):
        assert (out / name).exists(), name
    assert "BEST-EFFORT" in capsys.readouterr().out
    src = (out / "sources.md").read_text(encoding="utf-8")
    assert "f2*1000/907.18474" in src and "f2 = 660 t (https://example.org/a)" in src
    df = (out / "DEFECTS.md").read_text(encoding="utf-8")
    assert "| checklist | depth_layers | flat sky |" in df and "ball looks outdoors" in df and "where is the ball" in df
    assert ("visual_events" in df) == (not gates_ok)
    desc = (out / "description.txt").read_text(encoding="utf-8")
    foot = desc.rstrip().splitlines()[-1]
    assert foot == psci.desc_footer(d)
    assert "music" not in foot and "voice" not in foot           # the fixture has no audio mix: no layer is named


def _mix_plan(d, buses):
    (d / "audio").mkdir(parents=True, exist_ok=True)
    (d / "audio" / "mix_plan.json").write_text(json.dumps({"duration": 1.0, "layers": [{"bus": b, "id": b} for b in buses]}))


@pytest.mark.parametrize("buses", [(), ("voice",), ("voice", "music"), ("voice", "sfx"), ("voice", "music", "sfx"),
                                   ("music", "sfx")])
def test_description_footer_names_only_the_layers_in_the_mix(tmp_path, buses):
    """The footer said 'Pixel art, animation and music generated by code.': a list of three, and it named music for
    every film. Now it is built from audio/mix_plan.json and passes the prose rules."""
    import psci
    from psl import checks
    _mix_plan(tmp_path, buses)
    foot = psci.desc_footer(tmp_path)
    assert checks.prose_problems(foot) == []                      # covers the tricolon rule
    assert ("music" in foot) == ("music" in buses)
    assert ("sound effects" in foot) == ("sfx" in buses)
    assert ("synthetic narration" in foot) == ("voice" in buses)
    assert foot.endswith("Every spoken or captioned number is checked against its source.")
    assert "Every number is checked" not in foot                  # the fact check does not read archetype-drawn text


def test_description_footer_without_an_audio_mix():
    import psci
    from pathlib import Path
    d = Path(psci.__file__).parent  # no audio folder here: falls back to the picture sentence
    assert psci.desc_footer(d) == "The picture is generated by code. Every spoken or captioned number is checked against its source."


def test_old_description_footer_fails_the_prose_rules():
    from psl import checks
    assert checks.prose_problems("Pixel art, animation and music generated by code.")
