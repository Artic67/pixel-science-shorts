"""Generic skin-panel cutaway from library primitives (library v1, from airplane-windows): sky (0.0), cloud bank
(0.3), a riveted skin panel with a rounded window cut open to show its pane stack (subject 0.75), a frame-edge occluder
(1.0). Ambient: clouds drift, motes."""
import numpy as np

from psl import depth, sprites, style

NAME = "bk_cutaway_panel"
DOC = "Cutaway panel: riveted skin with a rounded opening, the pane stack shown edge-on in the cut (open 0..1)."
PARAMS = {"open": (1.0, "how far the cut opens 0..1 (animatable)"), "panes": (3, "number of panes"), "palette": ("windows", "style palette")}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -4, "zoom": 1.12}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 20, "y": 0, "zoom": 1.06}, "to": {"x": -20, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "orbit": [{"f0": 0, "f1": 1, "from": {"x": -16, "y": 8, "zoom": 1.02}, "to": {"x": 16, "y": -6, "zoom": 1.1}, "ease": "linear"}],
}
ANCHORS = ["subject", "window", "cut"]
VALUES = []
CX, CY = 140, 280


def build(sc):
    pal = style.palette(sc.P("palette"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75, strength=0.5)
    sc.calm_y = 96
    sc.lights(key="sun from the upper left", rim="sky bounce on the cut edge", practicals=["lit cabin window"])
    depth.plane(sc, "sky", 0.0, lambda cv, t: style.dither_gradient(cv, -48, 528, pal["sky"]), role="backdrop", haze=0)

    def clouds(cv, t):
        sprites.cloud_bank(cv, 400, ("white", "grey4", "grey3"), 5, 1.0)
        sprites.cloud_bank(cv, 460, ("grey4", "grey3", "slate3"), 9, 1.3)
    depth.plane_flat(sc, "clouds", 0.3, clouds, role="far", drift=(-12.0, 0.0))

    def panel(cv, t):
        sprites.skin_panel(cv, (-48, 150, 318, 430), seed=3)
        o = sc.P("open", t)
        w, h = 70, 96
        cv.poly(style.rrect_pts(CX, CY, w, h, 26), "ink")
        n = int(sc.P("panes"))
        for k in range(n):                                     # pane stack edge-on, outside on the left
            x = CX - 24 + k * 16 * o
            cv.rect(x, CY - h / 2 + 6, 5 - k, h - 12, ("blue1", "sky", "cream0")[k % 3])
            cv.rect(x, CY - h / 2 + 6, 1, h - 12, "white")
        cv.poly(style.rrect_pts(CX, CY, w + 8, h + 8, 30), None, outline="grey1")
    depth.plane(sc, "skin", 0.75, panel, static=False, twos=True, role="subject")

    def frame(cv, t, w, h, c):
        x0 = -cv.ox if c == "bl" else sc.W + cv.ox - w
        cv.rect(x0, sc.H - h, w, h + cv.oy, "slate0")
        cv.rect(x0, sc.H - h, w, 3, "slate2")
        for k in range(int(w // 10)):
            sprites.rivet(cv, x0 + 5 + k * 10, sc.H - h + 8)
    depth.occluder(sc, corner="bl", share=0.09, draw=frame, avoid=[(CX - 50, CY - 60, CX + 50, CY + 60)])
    depth.ambient(sc, "motes", z=0.6, n=20, color="white", speed=(-8.0, 0.0))
    sc.anchor("window", (CX, CY), depth=0.75)
    sc.anchor("subject", (CX, CY), depth=0.75)
    sc.anchor("cut", (CX - 24, CY), depth=0.75)
    sc.subject(lambda t: (CX - 45, CY - 56, CX + 45, CY + 56), depth=0.75)
    sc.kind("sky", "cloud bank", "skin", "rivets", "window", "panes", "frame")
    sc.secondary("cloud drift", "panes open")
    depth.finish(sc)
