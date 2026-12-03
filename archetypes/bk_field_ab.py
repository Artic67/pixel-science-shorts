"""Two scalar fields on one scale (library v1, from airplane-windows): two heat maps side by side with streamlines,
one horizontal legend bar below both. The fields here are illustrative stress concentrations around a round and a
square hole (each pixel's band comes from the data via fields.bands, never recoloured). Planes: textured backdrop
(0.0), panel (0.3), panels shadow (0.5), heat maps (subject 0.75), frame edge occluder (1.0), motes."""
import numpy as np

from psl import dataviz, depth, fields, style

NAME = "bk_field_ab"
DOC = "Two heat maps (round vs square hole, ILLUSTRATIVE MODEL) on one legend scale, flow lines moving at flow 0..1."
PARAMS = {"flow": (1.0, "streamline dash speed 0..1 (animatable)"), "labels": ("ROUND|SQUARE", "two labels split by |"),
          "palette": ("water", "style palette")}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -4, "zoom": 1.1}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 16, "y": 0, "zoom": 1.05}, "to": {"x": -16, "y": 0, "zoom": 1.05}, "ease": "linear"}],
    "settle": [{"f0": 0, "f1": 0.8, "from": {"x": 0, "y": 8, "zoom": 1.02}, "to": {"x": 0, "y": 0, "zoom": 1.08}, "ease": "out"}],
}
ANCHORS = ["subject", "a", "b", "legend"]
VALUES = []
FW, FH, Y0 = 112, 200, 160
EDGES = np.linspace(1.0, 3.4, len(fields.HEAT) - 1)


def _field(kind):
    yy, xx = np.mgrid[0:FH, 0:FW].astype(np.float64)
    x, y = (xx - FW / 2) / 18.0, (yy - FH / 2) / 18.0
    if kind == "round":
        r = np.hypot(x, y)
        th = np.arctan2(y, x)
        s = 1 + 0.5 / np.maximum(r, 1) ** 2 - 1.5 * np.cos(2 * th) / np.maximum(r, 1) ** 4 + 0.6
        hole = r < 1
    else:
        d = np.maximum(np.abs(x), np.abs(y))
        corner = np.hypot(np.abs(x) - 1, np.abs(y) - 1)
        s = 1.4 + 2.2 / (1 + 6 * corner ** 2) * (d > 1)
        hole = d < 1
    band = fields.bands(s, EDGES, mask=~hole)
    vx, vy = np.zeros_like(s), np.ones_like(s)
    vx = vx + 0.8 * x / np.maximum(np.hypot(x, y), 0.5) ** 3 * np.sign(x) * 0
    seeds = [(FW * k / 6, 2) for k in range(1, 6)]
    lines = fields.streamlines(vx + 0.6 * np.sign(x) * np.exp(-(y ** 2)) * (np.abs(x) < 2.2), vy, seeds, mask=~hole, n=260)
    return band, lines


def build(sc):
    pal = style.palette(sc.P("palette"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75, strength=0.45)
    sc.calm_y = 96
    sc.lights(key="panel light from the upper left", rim="cool bounce on the panel edges", practicals=["legend glow"])
    A, B = _field("round"), _field("square")

    def wall(cv, t):
        style.dither_gradient(cv, -48, 528, (pal["base"][1], pal["base"][2], pal["base"][3]))
        style.blotch(cv, (-48, 100, 318, 528), (pal["base"][1], pal["base"][2]), seed=5, scale=9, thresholds=(0.62,))
    depth.plane(sc, "wall", 0.0, wall, role="backdrop", haze=0)
    depth.plane(sc, "shelf", 0.3, lambda cv, t: [cv.rect(x, 130, 1, 330, pal["base"][3]) for x in range(-40, 330, 40)], role="far")
    depth.plane_flat(sc, "panels", 0.5, lambda cv, t: (dataviz.backdrop_panel(cv, 6, Y0 - 8, 132, Y0 + FH + 8),
                                                   dataviz.backdrop_panel(cv, 138, Y0 - 8, 264, Y0 + FH + 8)), role="mid")

    def maps(cv, t):
        f = sc.P("flow", t)
        fields.heat_map(cv, A[0], 12, Y0, A[1], t, f)
        fields.heat_map(cv, B[0], 145, Y0, B[1], t, f)
        dataviz.legend_bar_h(cv, 60, Y0 + FH + 22, w=150, h=8)
        style.qualifier_chip(cv, "ILLUSTRATIVE MODEL", 74, Y0 + FH + 52)
    depth.plane(sc, "maps", 0.75, maps, static=False, twos=True, role="subject")

    def labels(cv, t):
        cv.rect(134, -48, 1, 576, "grey4")
        for lab, cx in zip(str(sc.P("labels")).split("|"), (68, 202)):
            x0, y0, x1, y1 = style.text_box(cv, lab, 0, 0)
            style.boxed(cv, lab, cx - (x1 - x0) // 2, 116)
    depth.plane(sc, "labels", 1.0, labels, role="ui", k=0.0, haze=0.0)

    def edge(cv, t, w, h, c):
        x0 = -cv.ox if c == "bl" else sc.W + cv.ox - w
        cv.rect(x0, sc.H - h, w, h + cv.oy, "ink")
        cv.line([(x0, sc.H - h), (x0 + w, sc.H - h)], "slate2", 2)
    depth.occluder(sc, corner="br", share=0.09, draw=edge, avoid=[(6, Y0 - 8, 264, Y0 + FH + 70)])
    depth.ambient(sc, "motes", z=0.6, n=20, color="cream1", speed=(2.0, -2.0))
    sc.anchor("a", (68, Y0 + FH / 2), depth=0.75)
    sc.anchor("subject", (68, Y0 + FH / 2), depth=0.75)
    sc.anchor("b", (202, Y0 + FH / 2), depth=0.75)
    sc.anchor("legend", (135, Y0 + FH + 26), depth=0.75)
    sc.subject(lambda t: (12, Y0, 257, Y0 + FH), depth=0.75)
    sc.kind("wall", "panel", "heat map", "flow lines", "legend", "divider", "edge")
    sc.secondary("flow dashes", "motes")
    sc.info["sim"] = "illustrative concentration fields, not a solver"
    depth.finish(sc)
