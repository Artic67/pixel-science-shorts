"""Kit 3.1: headless launcher and diagnoses, reviewer-check, scoped review log, flip votes, loop cap, budgets,
exaggeration gate, US spelling, film-local archetypes with a scoped cache key."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

KIT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(KIT / "scripts"))
sys.path.insert(0, str(KIT))

from psl import budget, checks, headless, honesty, reviewlog  # noqa: E402


# ---------------------------------------------------------------- A: launcher
class FakeRun:
    """Records argv and stdin; answers like `claude -p --output-format json`, optionally writing a file in cwd."""

    def __init__(self, stdout=None, rc=0, stderr="", write=None, timeout=False):
        self.calls, self.stdout, self.rc, self.stderr, self.write, self.timeout = [], stdout, rc, stderr, write, timeout

    def __call__(self, cmd, input=None, cwd=None, **kw):
        self.calls.append({"cmd": cmd, "input": input, "cwd": cwd})
        if self.timeout:
            raise subprocess.TimeoutExpired(cmd, 1)
        if self.write:
            name, text = self.write
            (Path(cwd) / name).write_text(text, encoding="utf-8")
        out = self.stdout if self.stdout is not None else json.dumps(
            {"type": "result", "is_error": False, "result": "DONE", "usage": {"input_tokens": 100, "output_tokens": 20}})
        return subprocess.CompletedProcess(cmd, self.rc, out, self.stderr)


def test_find_claude_prefers_native_exe_over_npm_cmd(tmp_path):
    shim = tmp_path / "claude.cmd"
    shim.write_text("@echo off")
    native = tmp_path / headless.NATIVE
    native.parent.mkdir(parents=True)
    native.write_bytes(b"exe")
    assert headless.find_claude(lambda _: str(shim)) == str(native)
    assert headless.find_claude(lambda _: None) is None
    assert headless.find_claude(lambda _: "/usr/bin/claude") == "/usr/bin/claude"


def test_multiline_prompt_goes_on_stdin_with_every_flag(tmp_path):
    fake = FakeRun()
    prompt = "line one\nline two\nline three"
    res = headless.run(prompt, tmp_path, tools="Read,Write", add_dirs=(tmp_path,), runner=fake, which=lambda _: "claude", model="opus")
    call = fake.calls[0]
    assert call["input"] == prompt                         # intact, newlines included
    assert all("\n" not in a for a in call["cmd"])         # nothing multi-line on the command line (cmd.exe cuts it)
    assert "--allowedTools" in call["cmd"] and "--add-dir" in call["cmd"] and "--output-format" in call["cmd"]
    assert call["cmd"][call["cmd"].index("--model") + 1] == "opus"
    assert res["ok"] and res["tokens"] == 120


@pytest.mark.parametrize("stdout,rc,stderr,timeout,expect", [
    (json.dumps({"is_error": True, "result": "Invalid API key. Please run /login"}), 1, "", False, "auth"),
    (json.dumps({"is_error": True, "result": "You are out of usage credits for this model"}), 1, "", False, "credits"),
    (json.dumps({"is_error": True, "result": "You've hit your weekly limit · resets 9am"}), 1, "", False, "credits"),
    ("", 1, "Segmentation fault", False, "crash"),
    ("not json at all", 0, "", False, "malformed"),
    (None, 0, "", True, "timeout"),
])
def test_each_diagnosis(tmp_path, stdout, rc, stderr, timeout, expect):
    res = headless.run("p", tmp_path, runner=FakeRun(stdout=stdout, rc=rc, stderr=stderr, timeout=timeout), which=lambda _: "claude")
    assert res["diagnosis"] == expect and not res["ok"]
    assert expect in headless.explain(res)


def test_session_that_writes_nothing_is_reported_with_its_last_words(tmp_path):
    from psl import reviewer
    rd = tmp_path / "review"
    rd.mkdir()
    (rd / "pack.json").write_text(json.dumps({"pack": "abc", "scenes": []}))
    out = json.dumps({"is_error": False, "result": "I could not read the role file: permission denied, so I stop.",
                      "usage": {"input_tokens": 5}})
    ran, note, _ = reviewer.run(tmp_path, log=lambda *a: None, runner=FakeRun(stdout=out))
    assert not ran
    assert "permissions" in note and "permission denied" in note and "exit code 0" in note


def test_reviewer_check_ok_and_missing_claude():
    ok, msg, _ = headless.check(runner=FakeRun(write=("psci_check.json", '{"ok": true, "n": 7}')), which=lambda _: "claude")
    assert ok and "ok" in msg
    ok, msg, _ = headless.check(runner=FakeRun(), which=lambda _: None)        # PATH without claude
    assert not ok and "not on PATH" in msg
    ok, msg, _ = headless.check(runner=FakeRun(), which=lambda _: "claude")    # answered but wrote nothing
    assert not ok and "malformed" in msg


def test_reviewer_check_with_a_path_override(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))                  # an empty folder: no claude anywhere
    ok, msg, _ = headless.check()
    assert not ok and "not on PATH" in msg


# ---------------------------------------------------------------- B: scoped review, votes, cap
SCENES = [{"id": f"s{i}", "t": 5.0 * (i - 1), "dur": 5.0, "hash": f"h{i}"} for i in range(1, 6)]


def _pack(pid, changed=()):
    return {"pack": pid, "scenes": [dict(s, hash=s["hash"] + ("x" if s["id"] in changed else "")) for s in SCENES]}


def _cl(pid, ans, scope=None, meaning="yes"):
    items = {it: {"answer": "no" if any(v == "no" for v in ans.get(it, {}).values()) else "yes", "evidence": "",
                  "scenes": ans.get(it, {})} for it in reviewlog.CRAFT}
    doc = {"pack": pid, "items": items, "meaning": {m: {"answer": meaning} for m in reviewlog.MEANING}}
    if scope:
        doc["scope"] = scope
    return doc


def _all(v, scenes):
    return {s: v for s in scenes}


def test_scope_is_changed_scenes_plus_neighbours():
    order = [s["id"] for s in SCENES]
    prev = {s["id"]: s["hash"] for s in SCENES}
    cur = dict(prev, s3="new")
    sc = reviewlog.scope(prev, cur, order)
    assert sc["changed"] == ["s3"] and sc["review"] == ["s2", "s3", "s4"] and sc["carry"] == ["s1", "s5"]
    assert reviewlog.scope({}, cur, order)["review"] == order


def test_answers_carry_over_for_unchanged_scenes():
    ids = [s["id"] for s in SCENES]
    log = reviewlog.new_log()
    reviewlog.add(log, _cl("p1", {"depth_layers": dict(_all("yes", ids), s3="no")}), _pack("p1"), "full")
    p2 = _pack("p2", changed=("s3",))
    sc = reviewlog.scope(reviewlog.reviewed_hashes(log), {s["id"]: s["hash"] for s in p2["scenes"]}, ids)
    reviewlog.add(log, _cl("p2", {"depth_layers": _all("yes", sc["review"])}, scope=sc["review"]), p2, "scoped", sc=sc)
    st = reviewlog.state(log, p2)
    assert st["scenes"]["depth_layers"] == _all("yes", ids)    # s1 and s5 carried, s2 to s4 re-reviewed
    assert st["items"]["depth_layers"] == "yes" and not st["pending"]
    assert reviewlog.green(st)


def test_flip_on_unchanged_scene_needs_a_vote_and_majority_decides():
    ids = [s["id"] for s in SCENES]
    log = reviewlog.new_log()
    p = _pack("p1")
    reviewlog.add(log, _cl("p1", {"palette_consistency": _all("yes", ids)}), p, "full")
    reviewlog.add(log, _cl("p1", {"palette_consistency": dict(_all("yes", ids), s4="no")}), p, "full")
    st = reviewlog.state(log, p)
    assert st["items"]["palette_consistency"] == "flip" and st["votes_due"] == [("palette_consistency", ["s4"])]
    assert st["flips"]["palette_consistency"] == 1
    assert st["items"]["depth_layers"] == "yes"                 # items that did not flip are not re-run
    vote = {"pack": "p1", "scope": ["s4"], "items": {"palette_consistency": {"answer": "yes", "scenes": {"s4": "yes"}}}}
    reviewlog.add(log, vote, p, "vote")
    st = reviewlog.state(log, p)
    assert st["items"]["palette_consistency"] == "yes" and not st["votes_due"]


def test_one_meaning_no_fails_the_review():
    ids = [s["id"] for s in SCENES]
    log = reviewlog.new_log()
    p = _pack("p1")
    cl = _cl("p1", {})
    cl["meaning"]["claim_direction"] = {"answer": "no", "evidence": "28 s: the payoff reads backwards"}
    reviewlog.add(log, cl, p, "full")
    st = reviewlog.state(log, p)
    assert all(st["items"][it] == "yes" for it in reviewlog.CRAFT) and not reviewlog.green(st)


def test_no_answers_are_placed_by_time_stamp_without_a_scene_map():
    cl = {"items": {"proportion_scale": {"answer": "no", "evidence": "12.5 s: car on stilts"}}, "defects": []}
    m = reviewlog.per_scene(cl, SCENES, [s["id"] for s in SCENES])["proportion_scale"]
    assert m["s3"] == "no" and m["s1"] == "yes"


def test_loop_cap_and_early_stop():
    ids = [s["id"] for s in SCENES]
    log = reviewlog.new_log()
    reviewlog.add(log, _cl("p1", {"no_cheap_look": dict(_all("yes", ids), s2="no", s3="no")}), _pack("p1"), "full")
    assert reviewlog.loop_status(log)[0] == "fix"
    p2 = _pack("p2", changed=("s2", "s3"))
    reviewlog.add(log, _cl("p2", {"no_cheap_look": dict(_all("yes", ["s1", "s2", "s3", "s4"]), s2="no")},
                       scope=["s1", "s2", "s3", "s4"]), p2, "scoped")
    act, why = reviewlog.loop_status(log)
    assert act == "fix" and "2 -> 1" in why
    p3 = _pack("p3", changed=("s2",))
    reviewlog.add(log, _cl("p3", {"no_cheap_look": dict(_all("yes", ["s1", "s2", "s3"]), s2="no")}, scope=["s1", "s2", "s3"]), p3, "scoped")
    assert reviewlog.loop_status(log)[0] == "stop"                 # round 2 is the cap
    log2 = reviewlog.new_log()
    reviewlog.add(log2, _cl("p1", {"no_cheap_look": dict(_all("yes", ids), s2="no")}), _pack("p1"), "full")
    reviewlog.add(log2, _cl("p2", {"no_cheap_look": dict(_all("yes", ["s1", "s2", "s3"]), s2="no")}, scope=["s1", "s2", "s3"]),
                  _pack("p2", changed=("s2",)), "scoped")
    act, why = reviewlog.loop_status(log2)
    assert act == "stop" and "no progress" in why                  # round 1 did not lower the count


# ---------------------------------------------------------------- C: budget
def test_budget_levels_and_render_stats(tmp_path):
    (tmp_path / "brief.json").write_text(json.dumps({"format": "standard", "budget_tokens": 1000}))
    rep = budget.report(tmp_path)
    assert rep["level"] == "ok" and rep["spent"] == 0
    budget.record(tmp_path, "motion", 700, who="art", estimate=True)
    budget.record(tmp_path, "review_fixes", 150, who="reviewer")
    rep = budget.report(tmp_path)
    assert rep["level"] == "meaning_only" and rep["spent"] == 850
    assert next(r for r in rep["rows"] if r["stage"] == "motion")["estimated"] == 700
    budget.record(tmp_path, "review_fixes", 200)
    assert budget.report(tmp_path)["level"] == "stop"
    with pytest.raises(ValueError):
        budget.record(tmp_path, "lunch", 1)
    doc = json.loads((tmp_path / "build" / "usage.json").read_text())
    doc["builds"] = [{"rendered": ["s1", "s2"], "reused": []}, {"rendered": ["s1"], "reused": ["s2"]}]
    (tmp_path / "build" / "usage.json").write_text(json.dumps(doc))
    assert budget.report(tmp_path)["renders"] == {"builds": 2, "scene_renders": 3, "full_rerenders": 1, "scenes": 2}


def test_preset_budget_defaults():
    total, shares = budget.defaults("tight")
    assert total == 400000 and abs(sum(shares.values()) - 1.0) < 1e-6 and set(shares) == set(budget.STAGES)


# ---------------------------------------------------------------- D: exaggeration and spelling
SOFT_TIRE = {"id": "s7", "compare": [{"a": "normal tire", "b": "soft tire", "drawn_px": [58, 52], "fact": "F13"}]}
FACTS = {"F13": {"id": "F13", "value": 0.3, "unit": "%"}}


def test_wheel_speed_soft_tire_shape_fails_without_a_declaration():
    probs, rows = honesty.scale_problems(SOFT_TIRE, FACTS)
    assert probs and "exaggeration" in probs[0]
    assert rows[0][4] > 30                                         # about 38 times the real gap
    ok = dict(SOFT_TIRE, exaggeration={"what": "soft tire radius gap", "factor": 35, "chip": "DRAWN 35X LARGER"})
    assert honesty.scale_problems(ok, FACTS)[0] == []
    wrong = dict(ok, exaggeration=dict(ok["exaggeration"], factor=5))
    assert "does not match" in honesty.scale_problems(wrong, FACTS)[0][0]
    rev = {"id": "s7", "compare": [{"a": "normal tire", "b": "soft tire", "drawn_px": [52, 58], "fact": "F13"}]}
    assert "reverse" in honesty.scale_problems(rev, FACTS)[0][0]
    fair = {"id": "s1", "compare": [{"a": "a", "b": "b", "drawn_px": [100, 50], "real_m": [3.0, 1.6]}]}
    assert honesty.scale_problems(fair, {})[0] == []


def test_chip_must_be_on_screen_while_the_object_is_visible():
    scene = dict(SOFT_TIRE, exaggeration={"what": "gap", "factor": 35, "chip": "DRAWN 35X LARGER"})
    ts = {"id": "s7", "t": 10.0, "dur": 2.0}
    full = {"text_log": {str(f): [["gap", [0, 0, 1, 1], "DRAWN 35X LARGER"]] for f in range(48)}}
    assert honesty.chip_problems(scene, full, ts, [], 24) == []
    half = {"text_log": {str(f): [["gap", [0, 0, 1, 1], "DRAWN 35X LARGER"]] for f in range(24)}}
    p = honesty.chip_problems(scene, half, ts, [], 24)
    assert p and "off screen for 1.00 s" in p[0]
    cap = [{"scene": "s7", "t": 10.0, "end": 12.0, "text": "GAP *DRAWN 35X LARGER*"}]
    assert honesty.chip_problems(scene, {}, ts, cap, 24) == []    # a caption carries it too
    assert honesty.chip_problems(SOFT_TIRE, {}, ts, [], 24) == []  # nothing declared: nothing to show


def test_us_spelling():
    assert checks.spelling_problems("ONE *KILOMETRE* OF TYRES") == ["UK spelling 'KILOMETRE': write 'KILOMETER'",
                                                                    "UK spelling 'TYRES': write 'TIRES'"]
    assert checks.spelling_problems("a grey colour, one litre, the centre") and checks.spelling_problems("ALUMINIUM")
    assert checks.spelling_problems("1 METER PENDULUM, GRAY ALUMINUM TIRE") == []


# ---------------------------------------------------------------- film-local archetypes
def test_local_archetype_key_covers_only_the_helpers_it_uses(tmp_path):
    import archetypes
    (tmp_path / "local_art.py").write_text("K = 1\n\ndef a():\n    return b()\n\ndef b():\n    return 2\n\ndef c():\n    return 3\n")
    la = tmp_path / "local_archetypes"
    la.mkdir()
    for name, call in (("bk_t31_one", "A.a()"), ("bk_t31_two", "A.c()")):
        (la / f"{name}.py").write_text(f'import local_art as A\nNAME = "{name}"\nDOC = ""\nPARAMS = {{}}\nCAMERAS = {{}}\n\n'
                                       f"def build(sc):\n    {call}\n")
    assert archetypes.load_local(tmp_path) == ["bk_t31_one", "bk_t31_two"]
    one, two = archetypes.local_key("bk_t31_one"), archetypes.local_key("bk_t31_two")
    src = (tmp_path / "local_art.py").read_text()
    (tmp_path / "local_art.py").write_text(src.replace("return 2", "return 22"))   # b is reached from a only
    archetypes.load_local(tmp_path)
    assert archetypes.local_key("bk_t31_one") != one and archetypes.local_key("bk_t31_two") == two
    (tmp_path / "local_art.py").write_text(src.replace("K = 1", "K = 5"))          # module constants reach both
    assert archetypes.local_key("bk_t31_one") != one and archetypes.local_key("bk_t31_two") != two
    for n in ("bk_t31_one", "bk_t31_two"):
        archetypes.REGISTRY.pop(n, None)
        archetypes.LOCAL.pop(n, None)


# ---------------------------------------------------------------- F: merged proposals
def test_worker_kneel_pose():
    from psl import sprites
    from psl.canvas import Canvas
    from psl.palette import Palette
    cv = Canvas(270, 480, Palette())
    box = sprites.worker(cv, 135, 400, 120, pose="kneel")
    assert box[3] == 400 and box[1] > 400 - 120          # shorter than standing, feet on the ground line
    assert box[2] - box[0] > 2 * 120 / 7                 # the shin lies back along the ground
    stand = sprites.worker(Canvas(270, 480, Palette()), 135, 400, 120)
    assert stand[1] < box[1]
    props = sprites.worker_props(120, pose="kneel")
    assert props["leg_width_heads"] >= 0.5 and props["hip_heads"] == 2.0
    with pytest.raises(ValueError):
        sprites.worker(cv, 135, 400, 120, pose="sit")


def test_unit_mix_reads_1_in_10_as_a_ratio():
    from psl import lookgates as LG
    assert LG.unit_mix(["SLOPE 1 IN 10", "A 2 M WIDE ROAD"]) == []
    assert LG.unit_mix(["12 IN", "30 CM"])                 # real inches still count


def test_leader_never_crosses_its_text():
    from psl.scene import leader_end
    assert leader_end(10, 50, 40, 20, 60, 8) == (37, 24)             # anchor left of the text: left edge
    assert leader_end(60, 50, 40, 20, 60, 8) == (60, 29)             # anchor under the text: bottom edge
    assert leader_end(60, 5, 40, 20, 60, 8) == (60, 18)              # anchor above: top edge


def test_split_ab_without_labels_and_ui_last():
    from psl import dataviz, depth
    from psl.canvas import Canvas
    from psl.palette import Palette
    a, b = Canvas(270, 480, Palette()), Canvas(270, 480, Palette())
    dataviz.split_ab(a, lambda cv, t, x0, x1: None, lambda cv, t, x0, x1: None, 0.0, labels=None)
    dataviz.split_ab(b, lambda cv, t, x0, x1: None, lambda cv, t, x0, x1: None, 0.0, labels=("A", "B"))
    assert a.im.tobytes() != b.im.tobytes()

    class S:
        items = [{"role": "ui", "n": 1}, {"role": "foreground", "n": 2}, {"role": None, "n": 3}]
    assert depth.ui_last(S) == 1 and [i["n"] for i in S.items] == [2, 3, 1]


def test_qualifier_swap_is_caught():
    """wheel-speed final s6: GAP DRAWN LARGER gave way to PATENT EXAMPLE while the enlarged gap stayed drawn."""
    from psl import honesty
    fps = 24
    log = {}
    for f in range(int(4.375 * fps)):
        t = f / fps
        if 0.365 <= t < 1.414:
            log[str(f)] = [[0, 0, "GAP DRAWN LARGER"]]
        elif t >= 1.414:
            log[str(f)] = [[0, 0, "PATENT EXAMPLE"]]
    scene, ts = {"id": "s6"}, {"t": 18.58, "dur": 4.375}
    p = honesty.qualifier_problems(scene, {"text_log": log}, ts, [], fps)
    assert p and "s6" in p[0] and "1.42 to 4.38 s" in p[0] and "film 20.00" in p[0]
    for f in range(int(1.414 * fps), int(4.375 * fps)):               # both chips together: passes
        log[str(f)] = [[0, 0, "PATENT EXAMPLE"], [0, 0, "DRAWN 35X LARGER"]]
    assert honesty.qualifier_problems(scene, {"text_log": log}, ts, [], fps) == []
    log[str(60)] = [[0, 0, "PATENT EXAMPLE"]]                          # one frame swap gap: allowed
    assert honesty.qualifier_problems(scene, {"text_log": log}, ts, [], fps) == []
    scene["exaggeration"] = {"chip": "DRAWN 35X LARGER", "t": [0, 1.414]}  # declared window ends at the swap
    for f in range(int(1.414 * fps), int(4.375 * fps)):
        log[str(f)] = [[0, 0, "PATENT EXAMPLE"]]
    assert honesty.qualifier_problems(scene, {"text_log": log}, ts, [], fps) == []
    assert honesty.is_qualifier("*NOT* to scale") and honesty.is_qualifier("10X ENLARGED")
    assert not honesty.is_qualifier("PATENT EXAMPLE") and not honesty.is_qualifier("DRAWN BY HAND")

