import copy

import archetypes
from conftest import tiny_facts, tiny_film
from psl import checks, render, spec


def test_valid_film_and_errors():
    film = tiny_film()
    assert spec.validate(film, archetypes.load()) == []
    bad = copy.deepcopy(film)
    bad["scenes"][0]["archetype"] = "nowhere"
    bad["scenes"][1]["transition"] = "sparkle"
    bad["scenes"][2]["voice"][0]["id"] = "v1"
    errs = " ".join(spec.validate(bad, archetypes.load()))
    assert "unknown archetype" in errs and "transition" in errs and "unique" in errs


def test_resolve_times_follow_the_voice():
    film = tiny_film()
    voice = {"v1": {"dur": 2.0, "lead": 0.04, "trail": 0.04}, "v2": {"dur": 3.0, "lead": 0.04, "trail": 0.04},
             "v3": {"dur": 2.0, "lead": 0.04, "trail": 0.04}}
    res, tl = spec.resolve(film, voice)
    assert [s["id"] for s in tl["scenes"]] == ["s1", "s2", "s3"]
    assert abs(tl["duration"] - sum(s["dur"] for s in tl["scenes"])) < 1e-6
    note = res["scenes"][1]["annotations"][0]
    assert 0 < note["t"][0] < note["t"][1] <= res["scenes"][1]["dur"]
    cue = next(c for c in tl["cues"] if c["kind"] == "caption" and c["number"] == "2")
    assert abs(cue["shown_t"] - cue["spoken_t"]) <= 0.5, "a number caption appears when the number is spoken"
    caps = tl["captions"]
    assert all(b["t"] >= a["end"] - 1e-6 for a, b in zip(caps, caps[1:])), "one caption at a time"
    longer = dict(voice, v2={"dur": 4.0, "lead": 0.04, "trail": 0.04})
    res2, tl2 = spec.resolve(film, longer)
    assert tl2["scenes"][1]["dur"] > tl["scenes"][1]["dur"] and tl2["scenes"][0]["dur"] == tl["scenes"][0]["dur"]


def test_cache_key_changes_only_with_pixels():
    film = tiny_film()
    res, _ = spec.resolve(film)
    k = [render.scene_key(s, res) for s in res["scenes"]]
    edited = copy.deepcopy(film)
    edited["scenes"][0]["voice"][0]["caption"] = "A *NEW* CAPTION"
    edited["scenes"][0]["sfx"] = [{"t": 0.5, "name": "tick"}]
    edited["caption"] = {"band_alpha": 0.2}
    edited["audio"]["mood"] = "calm"
    res2, _ = spec.resolve(edited)
    assert [render.scene_key(s, res2) for s in res2["scenes"]] == k, "captions, sound and caption look never re-render a scene"
    edited["scenes"][1]["grade"] = {"warmth": 0.15}
    res3, _ = spec.resolve(edited)
    k3 = [render.scene_key(s, res3) for s in res3["scenes"]]
    assert k3[0] == k[0] and k3[2] == k[2] and k3[1] != k[1], "a scene edit re-renders that scene only"


def test_facts_gate():
    ok, rows = checks.check_facts(tiny_facts())
    assert ok == [] and len(rows) == 3
    bad = tiny_facts()
    bad["facts"][0]["value"] = 2.5                       # arithmetic no longer matches
    bad["facts"][2].pop("source")                        # unsourced number
    bad["facts"][1].pop("unit")
    errs = " ".join(checks.check_facts(bad)[0])
    assert "arithmetic" in errs and "source" in errs and "unit" in errs
    evil = tiny_facts()
    evil["facts"][0]["check"]["expr"] = "__import__('os').system('echo hi')"
    assert any("check expression" in e or "not allowed" in e for e in checks.check_facts(evil)[0])


def test_script_gate_numbers_and_prose():
    film = tiny_film()
    errs, stats = checks.check_script(film, tiny_facts())
    assert any("spoken words" in e for e in errs) and stats["words"] < 140     # the tiny film is too short on purpose
    assert not any("no fact behind it" in e for e in errs)
    film["scenes"][1]["voice"][0]["text"] = "One swing takes 7 seconds here."
    errs, _ = checks.check_script(film, tiny_facts())
    assert any("number 7 has no fact" in e for e in errs)
    assert checks.prose_problems("It is fast — very fast.")
    assert checks.prose_problems("It is not a rock but a planet.")
    assert checks.prose_problems("Fast, bright, and loud.")
    assert checks.prose_problems("An incredible journey.")
    assert checks.prose_problems("A pendulum swings once every 2 seconds.") == []


def test_signed_numbers_need_a_signed_fact():
    """'-5 C' is looked up as -5: a fact that displays only '5' does not back it, and a range '2-4' stays two numbers."""
    from psl.spec import signed_number_tokens
    assert signed_number_tokens("NEAR -5 C") == ["-5"]
    assert signed_number_tokens("NEAR −15 C") == ["-15"]
    assert signed_number_tokens("2-4 MM") == ["2", "4"]
    assert signed_number_tokens("1,000 KM, 0.45 NM") == ["1000", "0.45"]


def test_caption_numbers_follow_measured_words(tmp_path):
    """A character-count estimate put '0.45' at 78% of 'Zoom in ... about 0.45 nm apart.' while the voice said it at
    about 51%: with build/aligned_words.json the caption lands on the measured word; a line whose audio changed
    (another duration) keeps the estimate."""
    import json
    import pytest
    import psci
    from psl import spec
    line = {"id": "v1", "text": "Zoom in, and its ice sits in hexagons about 0.45 nm apart.", "caption": "HEXAGONS *0.45 NM* APART"}
    film = {"format": spec.FORMAT, "title": "T?", "slug": "t", "seed": 1, "audio": {"mood": "wonder"},
            "scenes": [{"id": "s1", "archetype": "bk_snowflake", "params": {"mode": "zoom"}, "voice": [line]}]}
    reg = {"v1": {"dur": 5.0, "lead": 0.0, "trail": 0.0}}
    (tmp_path / "build").mkdir()
    (tmp_path / "build" / "aligned_words.json").write_text(json.dumps(
        {"lines": {"v1": {"t": 0.2, "dur": 5.0, "words": [["about", 2.2, 2.6, "matched"], ["0.45", 2.75, 3.3, "matched"]]}}}))
    _, est = spec.resolve(film, reg)
    _, meas = spec.resolve(film, psci.with_alignment(reg, tmp_path))
    assert est["cues"][0]["spoken_t"] == pytest.approx(0.2 + 5.0 * line["text"].index("0.45") / len(line["text"]), abs=0.01)
    assert meas["cues"][0]["spoken_t"] == pytest.approx(2.75)
    assert meas["captions"][0]["t"] == pytest.approx(2.75 - spec.LEAD_S, abs=0.01)   # R20: lands 0.1 s before the word
    changed = {"v1": {"dur": 5.3, "lead": 0.0, "trail": 0.0}}
    _, stale = spec.resolve(film, psci.with_alignment(changed, tmp_path))
    assert "aligned" not in psci.with_alignment(changed, tmp_path)["v1"]
    assert stale["cues"][0]["spoken_t"] != pytest.approx(2.75)
