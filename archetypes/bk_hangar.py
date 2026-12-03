"""Generic hangar from library primitives (library v1, from the sun-bombs hangar): lit back wall (0.0), roof trusses
(0.3), racks and a forklift crossing (0.5), a hero object on the floor with the orange-suit worker for scale (subject
0.75), a crate-edge occluder placed by depth.occluder (1.0). The hero is drawn to scale from size_m and ppm."""
import numpy as np

from psl import dataviz, depth, sprites, style

NAME = "bk_hangar"
DOC = "Hangar: hero object (cylinder or box, size_m metres at ppm px/m) beside a 1.8 m worker for scale, trusses, racks, forklift."
PARAMS = {"hero": ("cylinder", "cylinder or box"), "size_m": (8.0, "hero length in metres"), "ppm": (22.0, "px per metre"),
          "fork_t0": (0.0, "forklift start offset (s)"), "palette": ("windows", "style palette")}
CAMERAS = {
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -2, "zoom": 1.12}, "ease": "inout"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": 22, "y": 0, "zoom": 1.06}, "to": {"x": -22, "y": 0, "zoom": 1.06}, "ease": "linear"}],
    "orbit": [{"f0": 0, "f1": 1, "from": {"x": -18, "y": 8, "zoom": 1.02}, "to": {"x": 18, "y": -6, "zoom": 1.12}, "ease": "linear"}],
}
ANCHORS = ["subject", "hero", "worker"]
VALUES = []
FLOOR = 330


def build(sc):
    pal = style.palette(sc.P("palette"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75, strength=0.5)
    sc.calm_y = 96
    sc.lights(key="roof lamps from above left", rim="door light on the hero edge", practicals=["roof lamps"])

    def wall(cv, t):
        style.dither_gradient(cv, -48, FLOOR, (pal["base"][0], pal["base"][2], pal["base"][3]))
        for x in range(-40, 330, 30):
            cv.rect(x, 60, 2, FLOOR - 60, pal["base"][1])
        cv.rect(90, 150, 90, FLOOR - 150, "cream0")
        style.texture(cv)
    depth.plane(sc, "wall", 0.0, wall, role="backdrop", haze=0)

    def trusses(cv, t):
        for y in (70, 110):
            cv.rect(-48, y, 366, 3, "slate1")
        for x in range(-48, 318, 24):
            cv.line([(x, 70), (x + 12, 110), (x + 24, 70)], "slate1")
        for x in (40, 135, 230):
            cv.rect(x - 6, 112, 12, 4, "grey4")
    depth.plane_flat(sc, "trusses", 0.3, trusses, role="far")

    def racks(cv, t):
        for x0 in (-40, 210):
            for k in range(3):
                cv.rect(x0, 200 + k * 34, 100, 3, "slate2")
                for j in range(4):
                    cv.rect(x0 + 4 + j * 24, 182 + k * 34, 18, 18, ("brown", "ochre", "taupe")[(j + k) % 3])
        sprites.forklift(cv, t, sc)
    depth.plane_flat(sc, "racks", 0.5, racks, role="mid")
    ppm, L = float(sc.P("ppm")), float(sc.P("size_m"))

    def floor_hero(cv, t):
        cv.rect(-60, FLOOR - 70, 420, 330, pal["base"][2])
        y, gap = FLOOR - 68, 3.0
        while y < 528:
            cv.rect(-60, y, 420, 1, pal["base"][1])
            y, gap = y + gap, gap * 1.2
        w, h = L * ppm, max(18, L * ppm * 0.22)
        x0 = 130 - w / 2
        cv.ellipse(x0 + w / 2 + 6, FLOOR + 2, w * 0.55, 6, "ink")
        if sc.P("hero") == "box":
            dataviz.box3(cv, x0, FLOOR - h, w, h, 10, ("grey3", "grey4", "slate2"))
        else:
            cv.rect(x0, FLOOR - h, w, h, "grey3")
            cv.rect(x0, FLOOR - h, w, 3, "grey4")
            cv.rect(x0, FLOOR - 4, w, 4, "slate2")
            cv.ellipse(x0 + w, FLOOR - h / 2, h * 0.3, h / 2, "grey2")
            cv.ellipse(x0, FLOOR - h / 2, h * 0.3, h / 2, "grey4")
        sprites.worker(cv, x0 + w + 22, FLOOR, 1.8 * ppm, t)
    depth.plane(sc, "floor_hero", 0.75, floor_hero, static=False, twos=True, role="subject")
    depth.contact_shadow(sc, "hero")

    def crate(cv, t, w, h, c):
        x0 = -cv.ox if c == "bl" else sc.W + cv.ox - w
        top = sc.H - h
        cv.rect(x0, top, w, h + cv.oy, "umber")
        cv.rect(x0, top, w, 3, "ochre")
        for k in range(int(w // 14)):
            cv.rect(x0 + k * 14, top + 3, 1, h + cv.oy, "soot")
    w0 = L * ppm
    depth.occluder(sc, corner="bl", share=0.10, draw=crate, avoid=[(130 - w0 / 2 - 4, FLOOR - 60, 130 + w0 / 2 + 50, FLOOR + 6)])
    depth.ambient(sc, "motes", z=0.6, n=30, color="cream0", speed=(2.0, -2.0))
    sc.anchor("hero", (130, FLOOR - 20), depth=0.75)
    sc.anchor("subject", (130, FLOOR - 20), depth=0.75)
    sc.anchor("worker", (130 + w0 / 2 + 22, FLOOR - 1.8 * ppm), depth=0.75)
    sc.subject(lambda t: (130 - w0 / 2, FLOOR - max(18, w0 * 0.22), 130 + w0 / 2 + 30, FLOOR), depth=0.75)
    sc.sizes.append({"name": "worker", "meters": 1.8, "px": 1.8 * ppm, "plane": "floor_hero", "symbol": False})
    sc.kind("wall", "trusses", "racks", "forklift", "floor", "hero", "worker", "crate")
    sc.secondary("forklift", "motes", "worker idle")
    depth.finish(sc)
