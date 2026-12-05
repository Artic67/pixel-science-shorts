"""bk_calibrate_cold.py on a tiny fake dataset (never the channel's rows)."""
import csv
import json

import pytest

import bk_calibrate_cold as C

FAKE = [("alpha", 60.0, "science"), ("bravo", 55.0, "science"), ("charlie", 50.0, "gaming"), ("delta", 45.0, "science"),
        ("echo", 40.0, "science"), ("fox", 35.0, "science"), ("golf", 30.0, "science"), ("hotel", 25.0, "science")]


def test_spearman_and_ties():
    assert C.spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert C.spearman([4, 3, 2, 1], [10, 20, 30, 40]) == pytest.approx(-1.0)
    assert C.ranks([5, 5, 1]) == [2.5, 2.5, 1.0]
    assert C.spearman([1, 2], [1, 2]) is None


def test_pairwise_skips_close_pairs_and_halves_ties():
    real = [50.0, 49.0, 40.0]
    assert C.pairwise([3, 2, 1], real) == 1.0              # the 50 vs 49 pair is under 3 points and is skipped
    assert C.pairwise([1, 1, 1], real) == 0.5
    assert C.pairwise([1, 2, 3], real) == 0.0


def test_top_bottom_hits():
    assert C.top_bottom_hits([6, 5, 4, 3, 2, 1], [60, 50, 40, 30, 20, 10], 2) == 4
    assert C.top_bottom_hits([1, 2, 3, 4, 5, 6], [60, 50, 40, 30, 20, 10], 2) == 0


def test_drop_hit_uses_the_steepest_segment_and_its_neighbours():
    curve = [(10 * i, 5.0 * i, v) for i, v in enumerate([120, 100, 60, 50, 45, 40, 36, 33, 30, 28, 25])]
    assert C.steepest_segment(curve) == 1                   # 10 to 20% of runtime
    assert C.drop_hit(7.0, 50, curve) and C.drop_hit(2.0, 50, curve) and C.drop_hit(12.0, 50, curve)
    assert not C.drop_hit(30.0, 50, curve)


def test_split_is_stratified_and_seeded():
    stay = {s: v for s, v, _ in FAKE}
    tune, test = C.split_films(stay, seed=7)
    assert len(test) == 4 and len(tune) == 4 and not set(tune) & set(test)
    order = sorted(stay, key=lambda s: -stay[s])
    assert [sum(1 for s in test if s in order[2 * i:2 * i + 2]) for i in range(4)] == [1, 1, 1, 1]
    assert C.split_films(stay, seed=7) == (tune, test)


def test_loo_feature_and_random_band():
    xs = [1, 2, 3, 4, 5, 6]
    assert C.loo_feature(xs, [10, 20, 30, 40, 50, 60]) == pytest.approx(1.0)
    band = C.random_band(8, trials=400)
    assert band["p05"] < 0 < band["p95"] and abs(band["mean"]) < 0.1


def _fake_world(tmp_path):
    films, data = tmp_path / "films", tmp_path / "analytics"
    data.mkdir()
    cols = ["slug", "title", "topic_type", "duration_s", "stayed_to_watch_pct", "avg_pct_viewed", "ret_10s", "ret_50pct",
            "data_quality"]
    with open(data / "channel_stats.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for i, (s, v, t) in enumerate(FAKE):
            w.writerow([s, f"Title {s} #tag", t, 40, v, 60 - i, 90 - 3 * i, 50 - 2 * i, "ok"])
    with open(data / "retention_curves.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["slug", "duration_s", "pct_of_runtime", "second", "retention_pct"])
        for s, _, _ in FAKE:
            for j, v in enumerate([120, 100, 60, 50, 45, 40, 36, 33, 30, 28, 25]):
                w.writerow([s, 40, 10 * j, 4.0 * j, v])
    for s, _, _ in FAKE + [("future", 0, "science")]:
        d = films / s
        d.mkdir(parents=True)
        (d / "script.json").write_text(json.dumps({"title": f"Title {s}", "lines": [
            {"id": "v1", "text": f"What does {s} do?", "captions": [{"text": f"WHAT DOES *{s.upper()}* DO?"}]},
            {"id": "v2", "text": "It does 3 things.", "caption": "*3* THINGS"}]}), encoding="utf-8")
    return films, data


def test_packets_split_and_score_on_fake_data(tmp_path):
    films, data = _fake_world(tmp_path)
    base = ["--films", str(films), "--analytics", str(data)]
    C.main(base + ["packets", "--no-media", "--no-describe", "--forecast", "future"])
    C.main(base + ["split", "--seed", "3"])
    key = json.loads((films / "_calibration" / "key.json").read_text(encoding="utf-8"))
    assert key["forecast"] == ["future"] and len(key["split"]["test"]) == 4
    pkt = films / "_calibration" / "packets" / key["ids"]["alpha"]
    text = (pkt / "package.txt").read_text(encoding="utf-8") + (pkt / "script.txt").read_text(encoding="utf-8")
    assert "Title alpha #tag" in text and "alpha" not in str(pkt) and "60" not in text and "*" not in text
    assert "estimated" in text                              # no timeline: times from word counts
    with pytest.raises(SystemExit):
        C.main(base + ["split"])                            # the split stays locked
    stay = {s: v for s, v, _ in FAKE}
    for run in (1, 2):
        rd = films / "_calibration" / "runs" / "vt" / "A" / str(run)
        rd.mkdir(parents=True)
        for s in key["split"]["tune"]:
            p = {"stay_pct": stay[s] + run, "retention_pct": {"3s": 100, "10s": 80, "50pct": 40, "end": 20},
                 "biggest_drop": {"second": 6, "line_id": "v2"}, "swipe_second": 10, "hook_ok": True}
            (rd / f"{key['ids'][s]}.json").write_text(json.dumps(p), encoding="utf-8")
    C.main(base + ["score", "--version", "vt"])
    res = json.loads((films / "_calibration" / "scores" / "vt_tune.json").read_text(encoding="utf-8"))
    m = res["modes"]["A"]["metrics"]
    assert res["modes"]["A"]["runs"] == 2 and m["H_spearman"]["mean"] == pytest.approx(1.0)
    assert m["H_pairwise"]["mean"] == 1.0 and m["B_drop_hit"]["mean"] == 1.0


def test_review_flags_follow_the_calibration_weights():
    from psl import story as S
    review = {"runtime_s": 50, "package": {"title_answers_question": True},
              "prediction": {"wow_predicted": False}, "loop": {"swipe_at": 12, "swipe_reason": "slow"},
              "feed": {"stay_pct": 30, "hook_ok": False, "stay_reason": "tiny subject",
                       "biggest_drop": {"second": 6, "line_id": "v2", "reason": "setup"}}}
    flags, warns, notes = S._review_flags(review)
    assert flags == []                                       # hook verdicts are warnings, body verdicts advisory
    assert any("answers the hook" in w for w in warns) and any("stay 30" in w for w in warns)
    assert any("swipe at 12" in n for n in notes) and any("biggest drop at 6" in n for n in notes)
    flags, _, _ = S._review_flags(dict(review, prediction={"wow_predicted": True}, feed={}))
    assert any("wow fact" in f for f in flags) and any("feed forecast missing" in f for f in flags)


def test_frame0_subject_warning():
    from psl import story as S
    qc = lambda px: {"gates": {"subject_visibility": {"detail": f"per scene (id, visible share, size px, separation): "
                                                                f"[('s1', 1.0, {px}, 20.0), ('s2', 1.0, 150, 30.0)]"}}}
    assert S.frame0_subject_warning(qc(40)) and "40 px" in S.frame0_subject_warning(qc(40))
    assert S.frame0_subject_warning(qc(200)) is None and S.frame0_subject_warning({}) is None
