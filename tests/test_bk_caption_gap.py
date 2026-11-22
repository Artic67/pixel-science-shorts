"""Caption band never empty (sunlight-age: empty bands at about 3 s and 10 s): captions run on to the next one, and
the caption_gap gate fails a film that promises captions from frame 0 and leaves the band empty over 0.25 s."""
from types import SimpleNamespace

from psl import gates as G, spec
from psl.refkit import caption_track


def _film(fill=None):
    cap = {"from_zero": True}
    if fill is not None:
        cap["fill_gaps"] = fill
    return {"format": "pixel-science-short/1", "slug": "t", "seed": 1, "kit_version": 2, "caption": cap,
            "audio": {"mood": "wonder"},
            "scenes": [{"id": "s1", "archetype": "bk_sun_interior", "params": {"mode": "cutaway"}, "pad": 1.0,
                        "voice": [{"id": "v1", "text": "Is this sunlight only 8 minutes old?", "caption": "ONLY *8 MINUTES*?"}]},
                       {"id": "s2", "archetype": "bk_sun_interior", "params": {"mode": "travel"}, "lead": 0.6,
                        "voice": [{"id": "v2", "text": "It left the surface 8 minutes ago.", "caption": "*8 MINUTES* AGO"}]}]}


def test_caption_gaps_function():
    caps = [{"t": 0.0, "end": 2.6}, {"t": 3.0, "end": 6.9}, {"t": 7.0, "end": 9.0}]
    assert G.caption_gaps(caps, 9.0) == [(2.6, 3.0, 0.4)]               # 0.1 s gap passes, 0.4 s fails
    assert G.caption_gaps(caps, 10.0)[-1] == (9.0, 10.0, 1.0)            # the end counts
    assert G.caption_gaps([{"t": 0.5, "end": 9.0}], 9.0) == [(0.0, 0.5, 0.5)]


def test_resolve_fills_gaps_and_keeps_starts():
    _, tl_off = spec.resolve(_film(fill=False))
    _, tl_on = spec.resolve(_film())
    f_off, f_on = _film(fill=False), _film()
    assert G.caption_gaps(caption_track(tl_off, f_off), tl_off["duration"])   # a gap across the cut, and at the end
    assert not G.caption_gaps(caption_track(tl_on, f_on), tl_on["duration"])
    assert [c["t"] for c in tl_on["captions"]] == [c["t"] for c in tl_off["captions"]]
    assert tl_on["cues"] == tl_off["cues"]                               # number timing unchanged


def test_gate_only_for_captions_from_zero():
    film = _film(fill=False)
    _, tl = spec.resolve(film)
    c = SimpleNamespace(film=film, tl=tl)
    assert not G.g_caption_gap(c)["ok"]
    film2 = dict(film, caption={"from_zero": False})
    assert G.g_caption_gap(SimpleNamespace(film=film2, tl=tl))["ok"]
