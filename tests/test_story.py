"""kit_version 3 story checks (psl.story): the icefire fixture must fail for the defects found in its review, the
heuristics must behave on its lines, and films below kit_version 3 must not see any of it."""
import copy
import json
import subprocess
import sys

import pytest

from conftest import ROOT, tiny_facts, tiny_film
from psl import checks, film_format, read_json, set_film_overrides, spec
from psl import story as S

FX = ROOT / "tests" / "fixtures" / "icefire_v2"


@pytest.fixture()
def icefire():
    return tuple(read_json(FX / n) for n in ("film.json", "facts.json", "story.json", "timeline.json"))


def _all(film, facts, story, tl):
    fmt = film_format("standard")
    out = []
    for e, _ in (S.check_angle(facts), S.check_story(story, facts, fmt, film.get("ending")),
                 S.check_script_v3(film, story, facts, fmt), S.check_timing(film, story, tl, fmt)):
        out += e
    return out


def test_icefire_fails_for_the_reviewed_defects(icefire):
    errs = "\n".join(_all(*icefire))
    assert "answered too early" in errs                                  # answer at 6 s
    assert "open loop v3 opens no question" in errs and "open loop v10 opens no question" in errs   # empty loops
    assert "surprise v9 is not in the wow beat" in errs
    assert "v7 and v8 are both procedure steps" in errs                  # the recipe run
    assert "8 headline numbers" in errs                                  # number budget
    assert "v1: show is missing" in errs                                 # no picture jobs
    assert "number 1.31 is spoken or captioned without a numbers entry" in errs   # no meaning anchor
    assert "lines after the payoff beat" in errs
    assert "turn lines" in errs


def test_icefire_curiosity_debt_is_a_warning(icefire):
    film, facts, story, tl = icefire
    errs, warns = S.check_timing(film, story, tl, film_format("standard"))
    assert any("curiosity debt" in w for w in warns)
    assert not any("curiosity debt" in e for e in errs)


def test_procedural_heuristic_on_icefire_lines(icefire):
    lines = {v["id"]: v["text"] for v in S.voice_lines(icefire[0])}
    assert S.is_procedural(lines["v7"]) and S.is_procedural(lines["v8"])
    assert not S.is_procedural(lines["v3"])           # "Light slows down": a noun, not an order
    assert not S.is_procedural(lines["v6"]) and not S.is_procedural(lines["v1"])
    assert S.is_procedural("Next, pour the water.") and not S.is_procedural("Heat rises through the pot.")


def test_angle_topic_gate():
    facts = read_json(FX / "facts.json")
    assert S.check_angle(facts)[0] == []
    bad = copy.deepcopy(facts)
    bad["angle"]["topic_gate"].update({"object": False, "stake": False})
    assert any("2 of 4" in e for e in S.check_angle(bad)[0])
    bad = copy.deepcopy(facts)
    bad["angle"]["wow_fact"] = "Z9"
    assert any("not a fact id" in e for e in S.check_angle(bad)[0])
    assert "angle" in S.check_angle({"facts": []})[0][0]


def _good(icefire):
    """The icefire film rewritten into an inversion that should pass: tighter story, picture jobs, meanings."""
    film, facts, story, tl = (copy.deepcopy(x) for x in icefire)
    story = {"structure": "inversion", "format": "standard",
             "package": {"title": "Ice That Starts a Fire", "frame0": "ice cube hisses out a flame", "tease": "smoke under the lens",
                         "hooks": [{"type": t, "line": "This ice lens will light a fire" + "!" * i} for i, t in
                                   enumerate(["statement", "question", "payoff_first", "myth", "stake"])],
                         "chosen_hook": 0, "last_lines": ["a", "b", "c"], "last_line": "x", "loop_bridge": None},
             "questions": [{"id": "q1", "main": True, "text": "how?", "opened_by": "b1", "closed_by": "b5"},
                           {"id": "q2", "text": "why not glass?", "opened_by": "b2", "closed_by": "b3"},
                           {"id": "q3", "text": "why no melt?", "opened_by": "b3", "closed_by": "b4"}],
             "beats": [{"id": "b1", "role": "hook_tease", "job": "j", "window": [0.0, 0.1], "opens": ["q1"], "picture": "p"},
                       {"id": "b2", "role": "gap_stake", "job": "j", "window": [0.1, 0.25], "opens": ["q2"], "picture": "p"},
                       {"id": "b3", "role": "mechanism", "job": "j", "window": [0.25, 0.45], "opens": ["q3"], "closes": ["q2"], "picture": "p"},
                       {"id": "b4", "role": "turn", "job": "j", "window": [0.45, 0.62], "fact": "F4", "closes": ["q3"], "picture": "p"},
                       {"id": "b5", "role": "payoff", "job": "j", "window": [0.62, 0.95], "closes": ["q1"], "picture": "p"},
                       {"id": "b6", "role": "button", "job": "j", "window": [0.95, 1.0], "picture": "p"}],
             "wow_beat": "b4", "payoff_beat": "b5"}
    # 13 lines of the old film: rebind beats on the old timing (payoff starts with v9 at 37 s = 65%)
    beat_of = {"v1": "b1", "v2": "b1", "v3": "b2", "v4": "b2", "v5": "b3", "v6": "b3", "v7": "b3", "v8": "b4",
               "v9": "b5", "v10": "b5", "v11": "b5", "v12": "b5", "v13": "b6"}
    texts = {"v1": "This ice lens will light a fire", "v7": "So the light passes through.", "v8": "But the lens stays cold.",
             "v3": "But glass bends light more.", "v5": "So ice focuses farther away.", "v11": "But cloudy ice blurs it.",
             "v13": "Clear wins."}
    for s in film["scenes"]:
        for v in s["voice"]:
            v["beat"] = beat_of[v["id"]]
            v["show"] = f"picture for {v['id']}"
            if v["id"] in texts:
                v["text"] = texts[v["id"]]
                v["captions"] = [{"text": "*" + texts[v["id"]].upper().rstrip(".").split()[0] + "*"}]
            if v["id"] in ("v3", "v8", "v11"):
                v["turn"] = "but"
            if v["id"] in ("v5", "v7"):
                v["turn"] = "so"
            v.pop("numbers", None)
            nums = [n for c in v["captions"] for n in spec.signed_number_tokens(c["text"])] + spec.signed_number_tokens(v["text"])
            if nums:                                     # keep the fixture inside the number budget: drop number lines' digits
                v["text"] = "The numbers go here."
                v["captions"] = [{"text": "THE *NUMBERS*"}]
    film.pop("beats")
    story["package"]["last_line"] = "Clear wins."
    return film, facts, story, tl


def test_a_good_story_passes(icefire):
    errs = _all(*_good(icefire))
    assert errs == [], errs


def test_payoff_window_bounds(icefire):
    film, facts, story, tl = _good(icefire)
    late = copy.deepcopy(story)
    for s in film["scenes"]:
        for v in s["voice"]:
            if v["id"] in ("v9", "v10", "v11"):
                v["beat"] = "b4"
    errs, _ = S.check_timing(film, late, tl, film_format("standard"))
    assert any("too late" in e for e in errs), errs


def test_numbers_need_fact_and_meaning(icefire):
    film, facts, story, tl = _good(icefire)
    v = film["scenes"][3]["voice"][0]
    v["text"], v["captions"] = "Ice focuses about 1.7 times farther.", [{"text": "*1.7X* FARTHER"}]
    v["numbers"] = [{"text": "1.7X", "fact": "D2"}]
    errs = "\n".join(S.check_script_v3(film, story, facts, film_format("standard"))[0])
    assert "has no 'means'" in errs
    v["numbers"] = [{"text": "1.7X", "fact": "D2", "means": "so the ice lens sits farther from the tinder"}]
    assert not [e for e in S.check_script_v3(film, story, facts, film_format("standard"))[0] if "1.7" in e]
    v["numbers"] = [{"text": "1.9X", "fact": "D2", "means": "m"}]
    assert any("display forms" in e for e in S.check_script_v3(film, story, facts, film_format("standard"))[0])


def test_hook_rules(icefire):
    film, facts, story, tl = _good(icefire)
    v = film["scenes"][0]["voice"][0]
    v["text"] = "Most people think fire needs a match in the cold winter woods"
    errs = "\n".join(S.check_script_v3(film, story, facts, film_format("standard"))[0])
    assert "does not name the object" in errs
    v["text"] = "This ice lens will light a fire with sunlight alone in the snow today"
    assert any("words" in e and "hook" in e for e in S.check_script_v3(film, story, facts, film_format("standard"))[0])


def test_derive_beats_for_old_consumers(icefire):
    film, facts, story, tl = _good(icefire)
    b = S.derive_beats(story, S.voice_lines(film))
    assert b == {"open_loops": ["v1", "v3", "v5"], "surprise": "v8", "loop_back": "v13"}


def test_log_axis_warning(icefire):
    film, facts, story, tl = _good(icefire)
    s = film["scenes"][8]
    s["archetype"] = "bk_split_ab"
    v = s["voice"][0]
    v["text"], v["captions"] = "About 200 times sunlight.", [{"text": "ABOUT *200X*"}]
    v["numbers"] = [{"text": "200X", "fact": "D5", "means": "a spot 200 times brighter than the Sun alone"}]
    warns = S.check_script_v3(film, story, facts, film_format("standard"))[1]
    assert any("log axis" in w for w in warns)


def test_old_films_keep_the_v2_rules():
    film, facts = tiny_film(), tiny_facts()
    film["scenes"][0]["voice"][0]["text"] = "A clock keeps time."
    errs, _ = checks.check_script(film, facts)
    assert any("question hook" in e for e in errs)
    film["kit_version"] = 3
    errs, _ = checks.check_script(film, facts)
    assert not any("question hook" in e or "beats." in e for e in errs)
    assert checks.check_beats(film, {"duration": 50, "voice": [{"id": "v1", "t": 0.2, "speech": [0.2, 2.0]}]}) == \
        ["story.json is missing (kit_version 3)"]


def test_named_formats():
    try:
        set_film_overrides({"format": "tight"})
        f = film_format()
        assert f["name"] == "tight" and f["words"] == [80, 110] and f["headline_numbers"] == 4
        from psl import preset
        assert preset()["duration_s"] == {"min": 30, "max": 40}
        set_film_overrides({"format": "tight", "format_overrides": {"script": {"words": [70, 100]}}})
        assert film_format()["words"] == [70, 100]
        with pytest.raises(ValueError):
            set_film_overrides({"format": "epic"})
    finally:
        set_film_overrides({})
    assert film_format()["name"] == "standard"


def test_pause_before_moves_the_line():
    film = tiny_film()
    _, tl0 = spec.resolve(film)
    film["scenes"][0]["voice"][0]["delivery"] = {"pause_before": 0.4}
    _, tl1 = spec.resolve(film)
    assert abs((tl1["voice"][0]["t"] - tl0["voice"][0]["t"]) - 0.4) < 1e-6


def test_delivery_goes_to_the_speech_instructions():
    from psl.audio import tts
    cfg = {"instructions": "Warm narrator."}
    line = {"id": "v1", "text": "It stays cold.", "delivery": {"stress": "cold", "energy": "high"}}
    got = tts.line_config(cfg, line, "openrouter", log=lambda *_: None)
    assert "stress the word 'cold'" in got["instructions"] and got["instructions"].startswith("Warm narrator.")
    logged = []
    assert tts.line_config(cfg, line, "kokoro", log=logged.append) is cfg and "ignored" in logged[0]
    assert tts.line_hash(line, got) != tts.line_hash(line, cfg)


def test_new_makes_a_v3_film_with_a_story(tmp_path):
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "psci.py"), "new", "bubbles", "--topic", "t", "--format", "tight",
                        "--into", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    d = tmp_path / "bubbles"
    assert read_json(d / "film.json")["kit_version"] == 3
    assert read_json(d / "brief.json")["format"] == "tight" and read_json(d / "brief.json")["length_s"] == 35
    assert read_json(d / "story.json")["format"] == "tight" and read_json(d / "script.json")["kit_version"] == 3
    assert "angle" in read_json(d / "facts.json")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "psci.py"), "story-check", str(d)], capture_output=True, text=True)
    assert r.returncode == 1 and "angle" in r.stdout


def test_cold_read_writes_only_viewer_text(tmp_path):
    import shutil
    d = tmp_path / "f"
    d.mkdir()
    film, facts, story, tl = _good((read_json(FX / "film.json"), read_json(FX / "facts.json"),
                                    read_json(FX / "story.json"), read_json(FX / "timeline.json")))
    lines = S.voice_lines(film)
    (d / "story.json").write_text(json.dumps(story), encoding="utf-8")
    (d / "script.json").write_text(json.dumps({"kit_version": 3, "lines": lines}), encoding="utf-8")
    (d / "film.json").write_text(json.dumps({"kit_version": 3, "ending": "hold", "scenes": []}), encoding="utf-8")
    r = subprocess.run([sys.executable, str(ROOT / "scripts" / "psci.py"), "cold-read", str(d)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr + r.stdout
    parts = sorted((d / "coldread" / "pass2").glob("*.txt"))
    assert len(parts) == len({v["beat"] for v in lines})
    text = "".join(p.read_text(encoding="utf-8") for p in d.glob("coldread/**/*.txt"))
    assert "F4" not in text and "wow" not in text.lower() and "means" not in text
    assert "on screen:" in text and "PART 1" in text
    shutil.rmtree(d)
