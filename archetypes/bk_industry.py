"""Generic industry scene from library primitives (library v1, from the acid-rain plant scenes).

Planes: dithered sky (0.0), far ridge (0.3), a pine belt (0.5), the plant on a ground plane: cooling tower, stack with
a drifting plume, a road with a moving car (subject 0.75), a rock occluder placed by depth.occluder (1.0). Ambient
motion: the plume, the car and drifting motes."""
import numpy as np

from psl import depth, sprites, style
from psl.canvas import ridge

NAME = "bk_industry"
DOC = "Industry: cooling tower and stack with a drifting plume (plume 0..1), a road with a car, pines, ridge, rock occluder."
PARAMS = {"plume": (1.0, "plume strength 0..1 (animatable)"), "palette": ("storm", "style palette"), "seed": (2, "layout seed")}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 4, "y": -4, "zoom": 1.12}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 24, "y": 0, "zoom": 1.06}, "to": {"x": -24, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "crane": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -20, "zoom": 1.04}, "to": {"x": 0, "y": 14, "zoom": 1.1}, "ease": "inout"}],
}
ANCHORS = ["subject", "stack", "tower", "road"]
VALUES = []
HOR = 210


def build(sc):
    pal, seed = style.palette(sc.P("palette")), int(sc.P("seed"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75, strength=0.5)
    sc.calm_y = 96
    sc.lights(key="overcast sun from the upper left", rim="pale sky light on the tower rim", practicals=["stack lamp"])
    depth.plane(sc, "sky", 0.0, lambda cv, t: style.dither_gradient(cv, -48, HOR + 20, pal["sky"]), role="backdrop", haze=0)

    def far(cv, t):
        hs = ridge(420, HOR, 26, seed=seed + 4)
        for x in range(-60, 360):
            cv.rect(x, 2 * HOR - hs[x + 60] - 10, 1, 80, "slate1")
    depth.plane_flat(sc, "ridge", 0.3, far, role="far")

    def pines(cv, t):
        cv.rect(-60, HOR + 8, 420, 30, pal["ground"][1])
        for i, x in enumerate(range(-50, 340, 13)):
            sprites.pine(cv, x, HOR + 22 + (i % 3) * 3, 22 + (i * 7) % 10)
    depth.plane_flat(sc, "pines", 0.5, pines, role="mid")

    def plant(cv, t):
        cv.rect(-60, HOR + 30, 420, 340, pal["ground"][0])
        y, gap = HOR + 32, 3.0
        while y < 528:
            cv.rect(-60, y, 420, 1, pal["ground"][1])
            y, gap = y + gap, gap * 1.2
        cv.ellipse(96, 318, 56, 7, "ink")
        sprites.cooling_tower(cv, 92, 316, 120, 84)
        cv.ellipse(196, 318, 14, 4, "ink")
        sprites.stack(cv, 192, 316, 150, 14)
        sprites.plume(cv, 192, 168, t, length=180, grow=sc.P("plume", t), seed=seed)
        cv.poly([(-60, 372), (360, 358), (360, 372), (-60, 388)], "slate1")
        sprites.car(cv, (-40 + 60 * t) % 380 - 40, 372 - ((-40 + 60 * t) % 380) * 0.035, "teal", t)
    depth.plane(sc, "plant", 0.75, plant, static=False, twos=True, role="subject")
    depth.contact_shadow(sc, "plant")
    depth.occluder(sc, kind="rock", corner="bl", share=0.10, avoid=[(30, 160, 240, 330)], seed=seed)
    depth.ambient(sc, "motes", z=0.6, n=24, color="grey4", speed=(5.0, -1.0), seed=seed)
    sc.anchor("stack", (192, 170), depth=0.75)
    sc.anchor("subject", (192, 170), depth=0.75)
    sc.anchor("tower", (92, 220), depth=0.75)
    sc.anchor("road", (150, 370), depth=0.75)
    sc.subject(lambda t: (36, 160, 210, 320), depth=0.75)
    sc.kind("sky", "ridge", "pines", "cooling tower", "stack", "plume", "road", "car", "rock")
    sc.secondary("plume drift", "car", "motes")
    depth.finish(sc)
