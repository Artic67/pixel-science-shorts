"""G42 scale gate: synthetic pass and fail cases for each rule."""
from psl.scalegate import g42


def meta(sizes, kinds=(), **kw):
    return dict({"sizes": sizes, "kinds": list(kinds)}, **kw)


def rec(name, m, px, drawn=None, **kw):
    r = {"name": name, "meters": m, "px": px, "plane": "main", "symbol": False}
    if drawn is not None:
        r["drawn"] = drawn
    r.update(kw)
    return r


def test_a_drawn_within_tolerance():
    ok = g42({"s1": meta([rec("person", 1.7, 170, drawn=165), rec("cube", 1.0, 100, drawn=104)])}, {})
    assert ok["ok"], ok["detail"]
    bad = g42({"s1": meta([rec("person", 1.7, 170, drawn=120), rec("cube", 1.0, 100, drawn=100)])}, {})
    assert not bad["ok"] and "person" in bad["detail"]


def test_a_part_and_axis():
    m = meta([rec("person", 1.7, 255, drawn=239), rec("person", 0.23, None, drawn=44, part="head"),
              rec("cube", 1.0, 150, drawn=151), rec("cube", 1.0, None, drawn=75, axis="w")])
    r = g42({"s5": m}, {})
    assert not r["ok"]
    assert any("head" in p for p in r["problems"]) and any("(w)" in p for p in r["problems"])
    assert not any(p.startswith("s5: person is") for p in r["problems"])        # height alone is within 10%


def test_a_symbol_outside_inset_fails():
    r = g42({"s7": meta([rec("person", 1.7, 17, drawn=17), rec("raindrop", 0.005, 8, drawn=8, symbol=True)])}, {})
    assert not r["ok"] and "symbol" in r["detail"]
    film = {"scenes": [{"id": "s7", "insets": [{"objects": ["raindrop"], "scale_bar": True}]}]}
    assert g42({"s7": meta([rec("person", 1.7, 17, drawn=17), rec("raindrop", 0.005, 8, drawn=8, symbol=True)])}, film)["ok"]


def test_b_mixed_scales():
    r = g42({"s1": meta([rec("person", 1.7, 17), rec("marble", 0.016, 0.16)])}, {})
    assert not r["ok"] and "share the shot" in r["detail"]
    film = {"scenes": [{"id": "s1", "zoom_macro": {"dir": "push", "t": [0, 3]}}]}
    assert g42({"s1": meta([rec("person", 1.7, 17), rec("marble", 0.016, 0.16)])}, film)["ok"]
    close = g42({"s1": meta([rec("person", 1.7, 17), rec("dog", 0.5, 5)])}, {})
    assert close["ok"]


def test_b_default_sizes_for_undeclared_kinds():
    r = g42({"s7": meta([rec("raindrop", 0.002, 0.2)], kinds=["cottage", "fence"])}, {})
    assert not r["ok"] and r["flag"] and "undeclared size" in r["detail"]


def test_c_scale_bar():
    film = {"scenes": [{"id": "s8", "scale_bars": [{"label_m": 2e-5, "px": 47.5, "names": "droplet"}]}]}
    bad = g42({"s8": meta([rec("droplet", 2e-5, None, drawn=19, plane="micro")])}, film)
    assert not bad["ok"] and "bar" in bad["detail"]
    good = g42({"s8": meta([rec("droplet", 2e-5, None, drawn=47, plane="micro")])}, film)
    assert good["ok"], good["detail"]


def test_d_flag_only():
    r = g42({"s1": meta([rec("person", 1.7, 17, drawn=17)], kinds=["person", "pine"])}, {})
    assert r["ok"] and r["flag"] and "pine" in r["detail"]


def test_b_callout_with_scale_bar_is_an_inset():
    m = meta([rec("person", 1.7, 181, drawn=183), rec("marble", 0.00985, 1.0, drawn=1.0),
              rec("marble (callout)", 0.00985, 40, drawn=41, plane="callout"), rec("callout scale bar", 0.01, 40.6, drawn=41, plane="callout")])
    assert g42({"s2": m}, {})["ok"]
