"""Kit hardening after sunlight-age phase 5: deliver --manual-review (K1), G39 over a label's whole time on screen
(K2, the s3 label that drifted off the bottom in a camera push-in), the tempo lock default (K4) and the pre-render
caption/scale-bar lint (K5)."""
import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from psl import checks, refgates as RG, render, spec
from psl.palette import Palette

KIT = Path(__file__).resolve().parents[1]
FPS = 24


@pytest.fixture(scope="module")
def psci():
    sp = importlib.util.spec_from_file_location("psci_mod", KIT / "scripts" / "psci.py")
    mod = importlib.util.module_from_spec(sp)
    sp.loader.exec_module(mod)
    return mod


@pytest.fixture(scope="module")
def pal():
    return Palette()


# ---------------------------------------------------------------- K1 deliver --manual-review
def _film_dir(tmp):
    d = Path(tmp)
    (d / "build").mkdir(parents=True)
    (d / "build" / "gates.json").write_text(json.dumps({"ok": True, "failed": [], "pack": "abc123"}), encoding="utf-8")
    (d / "build" / "film.mp4").write_bytes(b"\0" * 16)
    (d / "film.json").write_text(json.dumps({"title": "T", "description": "D", "scenes": []}), encoding="utf-8")
    (d / "facts.json").write_text(json.dumps({"claim": "C", "facts": [{"id": "f1", "source": "https://example.org"}]}), encoding="utf-8")
    (d / "run_notes.md").write_text("# notes\n", encoding="utf-8")
    return d


def test_deliver_default_still_needs_reviews(psci, tmp_path, monkeypatch):
    d = _film_dir(tmp_path)
    monkeypatch.setattr(psci, "review_state", lambda d: (False, ["checklist: missing"], None))
    monkeypatch.setattr(psci, "sources_md", lambda film, facts: "")
    with pytest.raises(SystemExit) as e:
        psci.cmd_deliver(SimpleNamespace(film_dir=str(d), best_effort=False, manual_review=None, reviewer="user"))
    assert "reviews are not green" in str(e.value)
    assert not (d / "out" / "film.mp4").exists()


def test_deliver_manual_review_logs_and_warns(psci, tmp_path, monkeypatch, capsys):
    d = _film_dir(tmp_path)
    monkeypatch.setattr(psci, "review_state", lambda d: (False, ["checklist: missing"], None))
    monkeypatch.setattr(psci, "sources_md", lambda film, facts: "")
    psci.cmd_deliver(SimpleNamespace(film_dir=str(d), best_effort=False, manual_review="watched the cut twice, mute and sound",
                                     reviewer="sirar"))
    out = capsys.readouterr().out
    assert sum("WARNING: delivering on a manual review by sirar" in ln for ln in out.splitlines()) == 1
    notes = (d / "run_notes.md").read_text(encoding="utf-8")
    assert "## Manual review (deliver)" in notes and "reviewer: sirar" in notes and "watched the cut twice" in notes
    assert "pack abc123" in notes
    assert (d / "out" / "film.mp4").exists() and not (d / "out" / "DEFECTS.md").exists()


def test_deliver_manual_review_needs_gates(psci, tmp_path, monkeypatch):
    d = _film_dir(tmp_path)
    (d / "build" / "gates.json").write_text(json.dumps({"ok": False, "failed": ["G39"], "pack": "x"}), encoding="utf-8")
    monkeypatch.setattr(psci, "review_state", lambda d: (False, [], None))
    with pytest.raises(SystemExit) as e:
        psci.cmd_deliver(SimpleNamespace(film_dir=str(d), best_effort=False, manual_review="ok", reviewer="user"))
    assert "gates failed" in str(e.value)


# ---------------------------------------------------------------- K2 G39 over the whole time on screen
def test_g39_label_drifting_off_the_bottom_fails(pal):
    n, H, W = 48, 480, 270
    fr = np.full((n, H, W), pal.index["navy"], np.uint8)
    labels = []
    for f in range(n):                                   # a 40 px label sinks 1 px a frame from y 430 (camera push-in)
        y = 430 + f
        fr[f, y:y + 10, 100:150] = pal.index["cream1"]
        labels.append((f, (100, y, 150, y + 10), "2 MM", "s3"))
    c = RG.Clip(fr, pal, FPS, cap_rows=(37, 91), labels=labels)
    c.clean, c.skip = fr, set()
    r = RG.g39_labels(c)
    assert not r["ok"] and r["outside"] and r["outside"][0][1] == "2 MM"
    assert r["outside"][0][0] == pytest.approx((H - 2 - 10 - 430 + 1) / FPS, abs=0.05)
    # the phase 5 gate judged one middle frame: there the label was still whole
    mid = labels[n // 2]
    assert mid[1][3] <= H - 2


def test_g39_end_of_life_contrast_fails(pal):
    n, H, W = 30, 480, 270
    fr = np.full((n, H, W), pal.index["navy"], np.uint8)
    for f in range(n):
        fr[f, 300:310, 60:110] = pal.index["cream1"]
    fr[25:, 290:320, 50:120] = pal.index["cream0"]        # a bright layer slides behind the label late in its life
    fr[25:, 300:310, 60:110] = pal.index["cream1"]
    labels = [(f, (60, 300, 110, 310), "NASA", "s8") for f in range(n)]
    c = RG.Clip(fr, pal, FPS, cap_rows=(37, 91), labels=labels)
    c.clean, c.skip = fr, set()
    r = RG.g39_labels(c)
    assert not r["ok"] and r["failing"][0][1] == "NASA" and r["failing"][0][0] >= 25 / FPS


def _s3(zoom):
    return {"id": "s3", "archetype": "bk_sun_interior", "dur": 3.2, "frames": 77, "params": {"mode": "cutaway"},
            "motion": [{"param": "walk_steps", "keys": [[0, 10], [3.2, 20, "linear"]]}],
            "camera": {"moves": [{"t0": 0, "t1": 3.2, "from": {"x": 0, "y": 0, "zoom": 1.0},
                                  "to": {"anchor": "core", "zoom": zoom}, "ease": "inout"}]}}


@pytest.mark.parametrize("zoom,drifts", [(1.2, True), (1.1, False)])
def test_g39_sunlight_s3_push_in(pal, zoom, drifts):
    # sunlight-age s3: the core push-in to 1.2x carried the callout's '2 MM' bar label off the bottom edge
    frames, meta = render.render_scene(_s3(zoom), {"kit_version": 2, "seed": 1})
    labels = [(int(f), tuple(b), t, "s3") for f, items in meta["layer_text_log"].items() for _, b, t in items]
    c = RG.Clip(frames, pal, FPS, cap_rows=(37, 91), labels=labels)
    c.clean, c.skip = frames, set()
    r = RG.g39_labels(c)
    assert bool(r["outside"]) == drifts, r["detail"]
    if drifts:
        assert any(t.endswith("MM") for _, t, _ in r["outside"])


# ---------------------------------------------------------------- K4 tempo lock by default
def test_template_locks_tempo():
    tpl = json.loads((KIT / "templates" / "film.json").read_text(encoding="utf-8"))
    assert tpl["audio"]["tempo_lock"] is True


def test_fit_length_never_speeds_up_by_default(psci, tmp_path):
    film = {"format": "pixel-science-short/1", "slug": "t", "seed": 1, "kit_version": 2, "audio": {"mood": "wonder"},
            "scenes": [{"id": "s1", "archetype": "bk_sun_interior", "params": {"mode": "cutaway"},
                        "voice": [{"id": "v1", "text": "A line.", "caption": "A LINE"}]}]}
    reg = {"v1": {"dur": 90.0, "lead": 0.0, "trail": 0.0, "tempo": 1.0}}
    with pytest.raises(SystemExit) as e:                  # over the window: stop, never retime the voice
        psci.fit_length(film, reg, tmp_path, "openrouter", lambda *_: None)
    assert "tempo_lock" in str(e.value)


# ---------------------------------------------------------------- K5 pre-render caption/scale-bar lint
def _zoom_film(caption_text, at=None):
    cap = {"text": caption_text}
    if at:
        cap["at"] = at
    return {"format": "pixel-science-short/1", "slug": "t", "seed": 1, "kit_version": 2, "audio": {"mood": "wonder"},
            "scenes": [{"id": "s4", "archetype": "bk_sun_interior", "params": {"mode": "zoom"}, "min_dur": 5.0,
                        "voice": [{"id": "v4", "text": "The Sun is 695,700 kilometres from centre to surface.",
                                   "captions": [{"text": "SUN: *695,700 KM* CENTRE TO SURFACE"}] + ([cap] if at else [])}],
                        "motion": [{"param": "zoom_log", "keys": [["45%", 0], ["end", 0.6, "in"]]}],
                        "zoom_macro": {"dir": "push", "t": ["45%", "end"], "zoom": [1.0, 1.1], "anchor": "core", "bar": False}}]}


def test_prerender_bars_from_the_zoom_keys():
    res, tl = spec.resolve(_zoom_film(""))
    bars = checks.prerender_bars(res)
    assert bars[0] == pytest.approx(2e8)                  # whole Sun: the 200,000 KM bar
    assert min(bars.values()) < 1e5                       # the zoom ends far below 100 km


def test_prerender_lint_catches_the_stale_radius_caption():
    res, tl = spec.resolve(_zoom_film(""))
    assert checks.caption_scale_prerender(res, tl)        # the radius caption outlives the 200,000 KM bar
    res, tl = spec.resolve(_zoom_film("ZOOMING INTO THE *CORE*", at="from centre"))
    assert not checks.caption_scale_prerender(res, tl)


def test_prerender_bars_zoom_macro_with_m_per_px():
    res = {"scenes": [{"id": "a", "archetype": "space_orbit", "dur": 2.0, "params": {}, "motion": [],
                       "zoom_macro": {"dir": "push", "t": [0, "end"], "zoom": [1.0, 10.0], "m_per_px": 1000.0}}]}
    bars = checks.prerender_bars(res)
    assert bars[0] == pytest.approx(2e4) and bars[max(bars)] <= 5e3


def test_layer_text_hidden_by_a_later_layer_is_not_logged(pal):
    # Taipei s2: floor labels inside the damper chamber were logged while the exterior intro still covered them
    from psl.scene import Scene

    def make(cover):
        sc = Scene({"id": "t", "archetype": "x", "dur": 0.5}, pal)
        sc.layer("chamber", lambda cv, t: cv.text("88F", 40, 300, scale=2), static=False)
        if cover:
            sc.layer("exterior", lambda cv, t: cv.rect(-20, -20, 320, 520, "slate2"), static=False)
        sc.render(0)
        return [txt for _, _, txt in sc.layer_text_log[0]]
    assert make(False) == ["88F"]
    assert make(True) == []
