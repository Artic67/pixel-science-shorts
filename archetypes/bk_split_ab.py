"""Split-screen data A/B from library primitives (library v1; house style section 0, R17, R22, R23).

Planes: dithered wall with texture (0.0), panel seams and shelf (0.3), one shadowed backdrop panel per half (0.5), the
two log bars with live counters on one shared log axis (subject 0.75), a desk edge occluder placed by depth.occluder
(1.0), and drifting motes (ambient motion). A thin light divider splits the frame; labels sit at the top of each half.
Built for the hold ending: the bars settle and the last second is still."""
import numpy as np

from psl import dataviz as D
from psl import depth, style

NAME = "bk_split_ab"
DOC = ("Split-screen A/B on one log scale: two extruded log bars grow (grow 0..1) to a_value and b_value between lo and hi, "
       "live counters in chips, labels at the top of each half, a shared LOG SCALE axis on the divider, textured backdrop, "
       "desk-edge occluder.")
PARAMS = {
    "a_value": (2.3, "value of the left bar"),
    "b_value": (1.7e5, "value of the right bar"),
    "lo": (1.0, "bottom of the log scale"),
    "hi": (1e6, "top of the log scale"),
    "unit": ("", "unit shown in the counters"),
    "a_label": ("A", "label at the top of the left half"),
    "b_label": ("B", "label at the top of the right half"),
    "grow": (1.0, "bar growth 0..1 (animatable)"),
    "palette": ("windows", "style palette for the wall: water, windows, sun, storm"),
}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -4, "zoom": 1.1}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 18, "y": 0, "zoom": 1.06}, "to": {"x": -18, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "settle": [{"f0": 0, "f1": 0.8, "from": {"x": 0, "y": 10, "zoom": 1.02}, "to": {"x": 0, "y": 0, "zoom": 1.1}, "ease": "out"}],
    "push_hold": [{"f0": 0, "f1": 0.66, "from": {"x": 0, "y": 8, "zoom": 1.0}, "to": {"x": 0, "y": -2, "zoom": 1.12}, "ease": "linear"}],
    "locked": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.06}, "to": {"x": 0, "y": 0, "zoom": 1.06}, "ease": "linear"}],
}
ANCHORS = ["subject", "a_bar", "b_bar", "axis"]
VALUES = ["a_shown", "b_shown"]
BASE, BAR_H, BAR_W = 392, 210, 44
AX, BX = 68, 202                   # bar centres of the two halves


def fmt_value(v):
    """Counter text: 5 significant decimals for tiny values (0.00001), one decimal below 100, thousands separators above."""
    if v < 0.01:
        return f"{v:.5f}" if v >= 1e-5 else f"{v:.0e}".upper()
    if v < 1:
        return f"{v:.2f}"
    return f"{v:,.1f}" if v < 100 else f"{v:,.0f}"


def _plated(cv, text, x, y):
    """Dark plate 4 px around a chip so the text reads against any wall (G39 measures a ring outside the chip)."""
    x0, y0, x1, y1 = style.text_box(cv, text, x, y)
    cv.rect(x0 - 4, y0 - 4, x1 - x0 + 8, y1 - y0 + 8, "ink")


def _shown(sc, t, key):
    """Counter value: the bar's log height read back, so the number follows the bar."""
    g = max(0.0, min(1.0, sc.P("grow", t)))
    lo, v = float(sc.P("lo")), float(sc.P(key))
    return lo * (v / lo) ** g


def build(sc):
    pal = style.palette(sc.P("palette"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75, strength=0.45)
    sc.calm_y = 96
    sc.lights(key="warm lamp from the upper left on the bars", rim="cool bounce on the bar sides", practicals=["counter glow"])
    base = pal["base"]

    def wall(cv, t):                                   # textured backdrop (kit fix 8): gradient, blotches, texture
        style.dither_gradient(cv, -48, 40, (base[0], base[1]))            # dither only on a short gradient band
        cv.rect(-48, 40, 366, 490, base[1])
        style.blotch(cv, (-48, 100, 318, 528), (base[1], base[2]), seed=7, scale=9, thresholds=(0.62,))
        style.texture(cv)
    depth.plane(sc, "wall", 0.0, wall, role="backdrop", haze=0)

    def seams(cv, t):                                  # far wall structure: shelf with boxes, panel seams
        for x in range(-40, 330, 54):
            cv.rect(x, 96, 1, 420, base[0])
        cv.rect(-48, 128, 366, 5, base[3] if len(base) > 3 else "slate2")
        r = np.random.default_rng(4)
        for x in range(-30, 310, 26):
            h = int(r.uniform(8, 20))
            cv.rect(x, 128 - h, 18, h, base[2])
            cv.rect(x, 128 - h, 18, 2, base[3] if len(base) > 3 else "grey2")
    depth.plane(sc, "shelf", 0.3, seams, role="far")

    def panels(cv, t):
        D.backdrop_panel(cv, 8, 160, 130, 420)
        D.backdrop_panel(cv, 140, 160, 262, 420)
    depth.plane_flat(sc, "panels", 0.5, panels, role="mid")          # hazed then snapped: no dither from the haze

    lo, hi = float(sc.P("lo")), float(sc.P("hi"))

    def bars(cv, t):
        g = sc.P("grow", t)
        for x0, x1 in ((12, 126), (144, 258)):                         # graph paper on the panels (detail floor)
            for y in range(168, 414, 10):
                cv.rect(x0, y, x1 - x0, 1, "slate2" if (y - 168) % 50 else "slate3")
            for x in range(x0 + 6, x1, 12):
                cv.rect(x, 166, 1, 250, "slate2")
        ticks = {10 ** k: "" for k in range(int(np.floor(np.log10(lo))), int(np.ceil(np.log10(hi))) + 1)}  # decade ticks, no small text (G39)
        D.log_axis(cv, 135, BASE, BASE - BAR_H, lo, hi, ticks=ticks, side=1)
        for cx, key, cols in ((AX, "a_value", ("teal", "sky", "blue0")), (BX, "b_value", ("amber", "gold", "orange"))):
            cv.ellipse(cx + 4, BASE + 2, BAR_W * 0.7, 4, "ink")                 # contact shadow (R15)
            D.log_bar(cv, cx - BAR_W // 2, BASE, BAR_W, BAR_H, float(sc.P(key)), lo, hi, grow=g, colors=cols,
                      qualifier=False, axis=False)
        x0, y0, x1, y1 = style.text_box(cv, "LOG SCALE", 0, 0)
        _plated(cv, "LOG SCALE", 135 - (x1 - x0) // 2, 160)
        style.boxed(cv, "LOG SCALE", 135 - (x1 - x0) // 2, 160, border="grey4")   # full-size chip above the shared axis
    depth.plane(sc, "bars", 0.75, bars, static=False, role="subject")
    depth.contact_shadow(sc, "bars")

    def chips(cv, t):
        u = sc.P("unit")
        for cx, key, acc in ((AX, "a_value", False), (BX, "b_value", True)):
            v = _shown(sc, t, key)
            s = fmt_value(v) + (f" {u}" if u else "")
            x0, y0, x1, y1 = style.text_box(cv, s, 0, 0)
            _plated(cv, s, cx - (x1 - x0) // 2, 136)
            style.value_chip(cv, s, cx - (x1 - x0) // 2, 136, accent=acc)
    depth.plane(sc, "counters", 1.0, chips, static=False, role="ui", k=0.0, haze=0.0)

    def divider_labels(cv, t):
        cv.rect(D.SPLIT_X, -48, 1, 202, "grey4")                       # divider, broken around the LOG SCALE chip
        cv.rect(D.SPLIT_X, 182, 1, 346, "grey4")
        for lab, cx in ((sc.P("a_label"), AX), (sc.P("b_label"), BX)):
            x0, y0, x1, y1 = style.text_box(cv, lab, 0, 0)
            _plated(cv, lab, cx - (x1 - x0) // 2, 112)
            style.boxed(cv, lab, cx - (x1 - x0) // 2, 112)
    depth.plane(sc, "divider", 1.0, divider_labels, role="ui", k=0.0, haze=0.0)

    def desk(cv, t, w, h, c):
        x0 = -cv.ox if c == "bl" else sc.W + cv.ox - w
        top = sc.H - h
        cv.poly([(x0, top + 10), (x0 + w, top), (x0 + w, top + h + cv.oy), (x0, top + h + cv.oy)], "ink")
        cv.line([(x0, top + 10), (x0 + w, top)], "slate2", 2)
        for k in range(int(w // 18)):                              # wood grain on the desk front
            cv.line([(x0 + k * 18 + 6, top + 14), (x0 + k * 18 + 14, top + h)], "soot")
    depth.occluder(sc, corner="bl", share=0.09, draw=desk,
                   avoid=[(AX - BAR_W, BASE - BAR_H - 20, BX + BAR_W, BASE + 6)], name="desk_edge")
    depth.ambient(sc, "motes", z=0.6, n=26, color="cream1", speed=(2.0, -3.0), seed=3, name="dust")
    sc.light((AX - 40, 120), 90, "gold", 0.18, depth=0.75)
    sc.anchor("a_bar", (AX, BASE - BAR_H // 2), depth=0.75)
    sc.anchor("subject", (AX, BASE - BAR_H // 2), depth=0.75)
    sc.anchor("b_bar", (BX, BASE - BAR_H // 2), depth=0.75)
    sc.anchor("axis", (135, BASE - BAR_H), depth=0.75)
    sc.subject(lambda t: (AX - BAR_W, BASE - BAR_H, BX + BAR_W, BASE + 6), depth=0.75)
    sc.value("a_shown", lambda t: _shown(sc, t, "a_value"))
    sc.value("b_shown", lambda t: _shown(sc, t, "b_value"))
    sc.kind("wall", "shelf", "panel", "log bar", "counter", "divider", "desk", "dust")
    sc.secondary("bar growth", "counter roll", "dust drift")
    sc.info["sim"] = "values from the scene params (declare each with its fact ID in film.json numbers)"
    depth.finish(sc)
