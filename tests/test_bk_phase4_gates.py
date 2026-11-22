"""Gate fixes from the sunlight-age phase 4 diagnosis: label samples off flash frames, an in-order label log, whole-word
label reveals (the '0.09 C' frame at 17.5 s), and transition frames left out of the brightness samples."""
import numpy as np
import pytest

from psl import gates as G, refgates as RG, refkit, render
from psl.palette import Palette
from psl.scene import reveal_text

H, W, FPS = 480, 270, 24


@pytest.fixture(scope="module")
def pal():
    return Palette()


def _old_reveal(text, age):                      # the reveal before the fix: character by character
    return text if age >= 0.25 + 0.03 * len(text) else text[:max(0, int((age - 0.2) / 0.03))]


def test_0p09_cm_frame_shows_whole_words():
    # sunlight-age s5: label '0.09 CM' starts at the cue 17.10 s; the review keyframe at 17.50 s showed '0.09 C'
    age = 17.50 - 17.10
    assert _old_reveal("0.09 CM", age) == "0.09 C"
    assert reveal_text("0.09 CM", age) == "0.09 CM" and reveal_text("0.09 CM", 0.0) == "0.09"
    assert G.reveal_problems(["0.09 CM"], reveal=_old_reveal)          # the gate catches the old reveal
    assert not G.reveal_problems(["0.09 CM", "40,000 YR", "170,000 YR", "39 STEPS", "CENTRE TO SURFACE"])


def test_transition_frames_declared(pal):
    film = {"kit_version": 2, "cuts": {"flash": {"frames": 2}}}
    tl = {"scenes": [{"frames": 10}, {"frames": 10, "transition": "cut"}, {"frames": 10, "transition": "dither"}]}
    assert refkit.transition_frames(film, tl, pal) == {10, 11, 20, 21, 22}
    assert refkit.transition_frames(dict(film, cuts={"flash": False}), tl, pal) == {20, 21, 22}


def test_g39_skips_flash_frames(pal):
    fr = np.full((60, H, W), pal.index["navy"], np.uint8)
    box = (100, 200, 150, 210)
    fr[40, 200:210, 100:150] = pal.index["cream1"]                    # the label is drawn only on its real frame
    labels = [(f, box, "39 STEPS", "s6") for f in (10, 11, 40)]       # 10, 11: flash frames logged by mistake
    c = RG.Clip(fr, pal, FPS, cap_rows=(37, 91), labels=labels)
    c.clean = fr
    c.skip = set()
    assert not RG.g39_labels(c)["ok"]                                  # before: judged on frame 11, contrast 1.0
    c.skip = {10, 11}
    assert RG.g39_labels(c)["ok"]


def test_label_log_keeps_in_order_frames():
    # the static-layer probe renders frames 0, 1, 7 at frozen mid-scene time; the log must keep the in-order labels
    scene = {"id": "t", "archetype": "bk_sun_interior", "dur": 1.0, "frames": 24, "params": {"mode": "walk"},
             "motion": [{"param": "walk_steps", "keys": [[0, 0], [1.0, 80, "linear"]]}],
             "annotations": [{"type": "counter", "anchor": "photon", "value": "steps", "fmt": "{v:.0f} STEPS",
                              "t": [0, 1.0], "x": 150, "y": 186, "size": 2, "plate": True}]}
    _, meta = render.render_scene(scene, {"kit_version": 2, "seed": 1})
    log = meta["text_log"]
    texts = {int(f): items[0][2] for f, items in log.items() if items}
    shown = [texts[f] for f in sorted(texts)]
    nums = [int(t.split()[0]) for t in shown if t.split()[0].isdigit()]
    assert nums == sorted(nums), shown                                  # counts only rise frame by frame
    assert texts.get(7, "0 STEPS") != texts.get(12)                     # frame 7 is not the frozen mid-scene label


def test_number_sync_prefers_measured_times():
    tl = {"voice": [{"id": "v12", "t": 41.2}]}
    aligned = {"lines": {"v12": {"t": 41.2, "words": [["in", 42.16, 42.4, "matched"], ["8", 42.48, 42.7, "matched"],
                                                    ["minutes", 42.74, 42.9, "matched"], ["20", 43.0, 43.3, "matched"]]}}}
    assert G.measured_spoken(aligned, tl, {"voice": "v12", "number": "20", "spoken_t": 43.24}) == 43.0
    assert G.measured_spoken(aligned, tl, {"voice": "v12", "number": "8", "spoken_t": 42.68}) == 42.48
    assert G.measured_spoken(aligned, tl, {"voice": "v12", "number": "straight_s", "spoken_t": 42.6}) == 42.48
    moved = {"voice": [{"id": "v12", "t": 41.5}]}
    assert G.measured_spoken(aligned, moved, {"voice": "v12", "number": "20", "spoken_t": 43.24}) is None


def test_flash_opacity_and_label_keep(pal):
    idx = np.full((H, W), pal.index["navy"], np.uint8)
    idx[200:210, 100:150] = pal.index["cream1"]
    full = refkit.flash_frame(idx, pal, "cream1", 0, 1)
    soft = refkit.flash_frame(idx, pal, "cream1", 0, 1, opacity=0.3, keep=[(100, 200, 150, 210)])
    L = pal.rgb.astype(np.float32) @ np.array([0.2126, 0.7152, 0.0722])
    assert L[soft[50, 50]] < L[full[50, 50]]                         # lower opacity: a paler frame is avoided
    assert (soft[196:214, 95:155] == idx[196:214, 95:155]).all()      # the label and its plate keep their pixels
    assert refkit.flash_opacity({"cuts": {"flash": {"frames": 1, "opacity": 0.3}}}) == 0.3
