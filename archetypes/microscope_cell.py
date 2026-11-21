"""Microscope view: a bright round field full of small drifting things."""
import math

import numpy as np

from psl import sims
from psl.font import caps
from psl.canvas import value_noise

NAME = "microscope_cell"
DOC = ("Looking down a microscope: a lit circular field inside a brass eyepiece ring, with a scale bar. "
       "Subjects: cells (membrane, nucleus, organelles, slow pulsing), droplets (tiny water droplets that grow by "
       "a growth law and merge), bacteria (rods that swim). Positions come from a seeded particle-flow model.")
PARAMS = {
    "subject": ("cells", "cells, droplets or bacteria"),
    "count": (9, "number of main objects, 3 to 16"),
    "tint": ("blue", "field colour: blue, green, rose or amber"),
    "grow": (1.0, "size factor of the objects, 0.3 to 2 (animatable)"),
    "base_um": (20.0, "real size in micrometres at grow = 1, for the diameter value"),
    "scale_label": ("10 µm", "text on the scale bar (written by the art director, must match a fact)"),
    "flow": (0.02, "drift speed of the field, box widths per second"),
    "light": (0.5, "illumination strength (animatable)"),
    "bar_px": (0, "droplets: when > 0, the scale bar is this many px long and the droplets are drawn at that diameter "
                  "(within 10%), so the bar equals one droplet of base_um; 0 keeps the default 44 px bar"),
    "fall": (0.0, "px per second the droplets and specks sink (negative rises), integrated over time (animatable)"),
    "updraft": (0.0, "0..1 strength of rising air arrows drawn across the field (animatable)"),
}
CAMERAS = {
    "push_in": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.3}, "ease": "inout"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -14, "y": -8, "zoom": 1.12}, "to": {"x": 14, "y": 8, "zoom": 1.12}, "ease": "linear"}],
    "focus_pull": [{"f0": 0, "f1": 0.4, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                   {"f0": 0.4, "f1": 0.7, "to": {"anchor": "subject", "zoom": 1.8}, "ease": "anticipate_overshoot"},
                   {"f0": 0.7, "f1": 1, "to": {"anchor": "subject", "zoom": 1.9}, "ease": "linear"}],
    "hold": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 4, "zoom": 1.05}, "to": {"x": 0, "y": -4, "zoom": 1.08}, "ease": "linear"}],
}
ANCHORS = ["subject", "field", "scale_bar"]
VALUES = ["diameter_um", "count"]
C = (135, 276)
R = 128
TINTS = {"blue": ("cream1", "grey4", "blue1", "blue0", "sky", "teal"), "green": ("cream1", "cream0", "green2", "green1", "green2", "green0"),
         "rose": ("cream1", "cream0", "salmon", "rose", "salmon", "maroon"), "amber": ("cream1", "cream0", "gold", "tan", "gold", "ochre")}


def build(sc):
    sc.calm_y = 96
    sc.lights(key='transmitted light from under the stage, centre of the field', rim='bright rim of the brass eyepiece ring', practicals=['lit field', 'panel lamps'])
    P, pal = sc.P, sc.pal
    tint = TINTS[P("tint")]
    subject = P("subject")
    n = int(max(3, min(16, int(P("count")))) * 1.7)          # the model box is wider than the field, so more are simulated
    flow = sims.Flow(n, sc.seed % 9999, drift=(float(P("flow")), float(P("flow")) * 0.4), jitter=0.035)
    small = sims.Flow(46, sc.seed % 9999 + 1, drift=(float(P("flow")) * 1.8, -float(P("flow"))), jitter=0.06)
    sc.info["sim"] = "seeded particle flow (drift plus jitter)"
    rng = sc.rng("cells")
    sizes = 13 + rng.random(n) * 9
    bar_px = int(P("bar_px") or 0)
    if bar_px > 0 and subject == "droplets":            # drawn diameter = bar length within 10%
        sizes = (bar_px / 2 / 0.55) * (0.95 + rng.random(n) * 0.06)
    span = 2 * R * 1.22
    _off = {}

    def drift_y(t):
        """Integrated vertical offset in box units (positive is down) from the animatable fall speed."""
        k = int(round(t * 24))
        if k not in _off:
            acc, j = 0.0, max([q for q in _off if q <= k] or [0])
            acc = _off.get(j, 0.0)
            for q in range(j, k):
                acc += float(P("fall", q / 24)) / 24 / span
                _off[q + 1] = acc
            _off[k] = acc
        return _off[k]
    phases = rng.random(n) * 6.28

    def bench(cv, t):
        cv.vgrad(-48, -48, cv.w, cv.h, [(0, "slate2"), (0.5, "slate3"), (1, "slate1")])
        for y in range(-48, 530, 22):
            cv.rect(-48, y, cv.w, 1, "slate1")
        r2 = sc.rng("bench")
        for _ in range(40):
            cv.px(int(r2.integers(-48, 318)), int(r2.integers(-48, 528)), "grey1")
        # lens turret above the field
        cv.rect(92, -48, 86, 150, "slate1")
        cv.rect(92, -48, 4, 150, "grey1")
        cv.rect(174, -48, 4, 150, "slate0")
        for y in range(20, 100, 9):
            cv.rect(96, y, 78, 1, "slate0")
        cv.rect(84, 100, 102, 10, "ochre")
        cv.rect(84, 100, 102, 2, "gold")
        cv.rect(100, 110, 70, 26, "slate0")
        cv.rect(100, 110, 3, 26, "grey1")
        # stage controls below it
        cv.rect(-48, 430, cv.w, 100, "slate1")
        cv.rect(-48, 430, cv.w, 2, "grey1")
        for kx in (40, 230):
            cv.ellipse(kx, 462, 17, 17, "slate0", outline="ink")
            cv.ellipse(kx, 462, 12, 12, "grey0")
            cv.ellipse(kx - 3, 459, 5, 5, "grey2")
            for k in range(12):
                a_ = k * 0.5236
                cv.px(kx + math.cos(a_) * 15, 462 + math.sin(a_) * 15, "grey1")
        cv.rect(96, 448, 78, 26, "cream0")
        cv.rect(96, 448, 78, 2, "cream1")
        cv.rect(102, 456, 44, 1, "grey1")
        cv.rect(102, 462, 60, 1, "grey1")
        cv.rect(102, 468, 30, 1, "grey1")
        cv.rect(152, 453, 16, 5, "red")
    sc.layer("bench", bench, depth=0.3)

    def field(cv, t):
        cv.ellipse(C[0], C[1], R + 9, R + 9, "umber")
        cv.ellipse(C[0], C[1], R + 7, R + 7, "ochre")
        cv.arc(C[0], C[1], R + 7, R + 7, 200, 320, "gold", 2)
        cv.ellipse(C[0], C[1], R + 2, R + 2, "soot")
        a = cv.get().astype(np.float32)
        yy, xx = np.mgrid[0:cv.h, 0:cv.w]
        d = np.sqrt((xx - cv.ox - C[0]) ** 2 + (yy - cv.oy - C[1]) ** 2)
        inside = d <= R
        tex = value_noise(cv.w, cv.h, 34, sc.seed % 500 + 2, 3)
        c0, c1, c2 = (np.array(pal.c(k)[:3], np.float32) for k in tint[:3])
        k = np.clip(d / R, 0, 1)[..., None] ** 2
        col = c0 * (1 - k) + c1 * k
        col = col * (1 - 0.35 * (tex[..., None] - 0.5)) + (c2 - col) * np.clip(tex[..., None] - 0.62, 0, 1) * 1.2
        a[inside, :3] = np.clip(col, 0, 255)[inside]
        cv.set(a)
        for k in range(24):                                     # tick marks on the ring
            ang = k * math.pi / 12
            cv.line([(C[0] + math.cos(ang) * (R + 3), C[1] + math.sin(ang) * (R + 3)),
                     (C[0] + math.cos(ang) * (R + 6), C[1] + math.sin(ang) * (R + 6))], "cream0")
    sc.layer("field", field, depth=1.0)
    sc.kind("bench", "eyepiece ring", "ring tick", "lit field", "field texture", "lens turret", "focus knob", "slide label")

    def lights(cv, t):
        for i, x in enumerate((70, 80, 190, 200)):
            on = math.sin(t * (1.1 + i * 0.7) + i) > 0
            cv.rect(x, 440, 4, 3, ("green2" if i % 2 else "gold") if on else "slate0")
        a_ = t * 0.4
        cv.line([(40, 462), (40 + math.cos(a_) * 10, 462 + math.sin(a_) * 10)], "cream1")
        cv.line([(230, 462), (230 + math.cos(-a_ * 1.6) * 10, 462 + math.sin(-a_ * 1.6) * 10)], "cream1")
    sc.layer("panel_lights", lights, depth=0.3, static=False, twos=True)
    sc.secondary("panel lights", "focus knob turning")
    sc.anchor("field", C)
    sc.light(C, R * 1.15, "cream1", 1.0, gate=lambda t: 0.35 * P("light", t) * 2)

    def to_px(x, y):
        return C[0] + (x - 0.5) * 2 * R * 1.22, C[1] + (y - 0.5) * 2 * R * 1.22     # wraps happen outside the field

    def debris(cv, t):
        xs, ys = small.positions(t)
        ys = (np.asarray(ys) + drift_y(t) * 0.8) % 1.0
        for i, (x, y) in enumerate(zip(xs, ys)):
            px_, py_ = to_px(x, y)
            if (px_ - C[0]) ** 2 + (py_ - C[1]) ** 2 < (R - 6) ** 2:
                if i % 5 == 0:
                    cv.rect(px_, py_, 2, 2, tint[3])
                else:
                    cv.px(px_, py_, tint[3] if i % 2 else tint[2])
    sc.layer("debris", debris, depth=1.0, static=False)
    sc.kind("debris speck", "debris clump")
    sc.secondary("brownian debris")
    sc.info["particles"] += 1                                    # the debris layer is this scene's ambient particles

    def main_pos(t, i):
        xs, ys = flow.positions(t)
        return to_px(xs[i], (ys[i] + drift_y(t)) % 1.0)

    def objects(cv, t):
        g = float(P("grow", t))
        order = np.argsort(sizes)
        for i in order:
            x, y = main_pos(t, i)
            r = sizes[i] * g * (1 + 0.05 * math.sin(t * 1.3 + phases[i]))
            if (x - C[0]) ** 2 + (y - C[1]) ** 2 > (R - r * 0.6) ** 2:
                continue
            if subject == "droplets":
                r *= 0.55
                cv.ellipse(x + r * 0.25, y + r * 0.3, r, r * 0.9, "grey3", alpha=90)     # soft shadow, light from upper left
                cv.ellipse(x, y, r, r, "blue1", outline="blue0")
                cv.ellipse(x - r * 0.1, y - r * 0.1, r * 0.72, r * 0.72, "grey4")
                cv.ellipse(x - r * 0.35, y - r * 0.38, max(1, r * 0.22), max(1, r * 0.18), "cream1")
                cv.arc(x, y, r - 1, r - 1, 20, 100, "sky")
            elif subject == "bacteria":
                ang = phases[i] + 0.6 * math.sin(t * 0.9 + phases[i])
                dx, dy = math.cos(ang) * r * 0.9, math.sin(ang) * r * 0.9
                cv.line([(x - dx, y - dy), (x + dx, y + dy)], tint[5], 7)
                cv.line([(x - dx, y - dy), (x + dx, y + dy)], tint[4], 5)
                cv.line([(x - dx * 0.5, y - dy * 0.5 - 1), (x + dx * 0.4, y + dy * 0.4 - 1)], tint[2], 1)
                for k in range(1, 6):                           # flagellum
                    w = 3 * math.sin(t * 9 + k * 1.2 + phases[i])
                    cv.px(x - dx - math.cos(ang) * k * 2.4 - math.sin(ang) * w, y - dy - math.sin(ang) * k * 2.4 + math.cos(ang) * w, tint[5])
            else:
                wob = [(x + math.cos(a) * r * (1 + 0.09 * math.sin(3 * a + t * 1.1 + phases[i])),
                        y + math.sin(a) * r * (0.92 + 0.09 * math.cos(2 * a - t * 0.9 + phases[i]))) for a in np.linspace(0, 6.283, 22, endpoint=False)]
                cv.poly(wob, tint[2], outline=tint[5])
                inner = [(x + (px_ - x) * 0.86, y + (py_ - y) * 0.86) for px_, py_ in wob]
                cv.poly(inner, tint[4] if i % 3 else tint[3])
                nx, ny = x + r * 0.2 * math.sin(t * 0.6 + phases[i]), y + r * 0.15 * math.cos(t * 0.5 + phases[i])
                cv.ellipse(nx, ny, r * 0.36, r * 0.32, tint[5])
                cv.ellipse(nx - 1, ny - 1, r * 0.14, r * 0.12, "cream0")
                for k in range(5):                              # organelles
                    a = phases[i] + k * 1.26 + t * 0.35
                    cv.rect(x + math.cos(a) * r * 0.62, y + math.sin(a) * r * 0.55, 2, 2, "cream0" if k % 2 else tint[3])
    sc.layer("objects", objects, depth=1.0, static=False, twos=True)
    sc.kind({"cells": "cell membrane", "droplets": "droplet", "bacteria": "bacterium"}[subject],
            {"cells": "nucleus", "droplets": "droplet highlight", "bacteria": "flagellum"}[subject], "organelle")
    sc.secondary("membrane wobble" if subject == "cells" else "object drift")

    mid = [main_pos(sc.dur / 2, i) for i in range(n)]      # the subject is the object nearest the centre mid-scene
    big = int(np.argmin([(x - C[0]) ** 2 + (y - C[1]) ** 2 for x, y in mid]))
    sc.anchor("subject", lambda t: main_pos(t, big))
    sc.value("diameter_um", lambda t: float(P("base_um")) * float(P("grow", t)))
    sc.value("count", lambda t: int(P("count")))

    def rim(cv, t):
        a = cv.get()
        yy, xx = np.mgrid[0:cv.h, 0:cv.w]
        d = np.sqrt((xx - cv.ox - C[0]) ** 2 + (yy - cv.oy - C[1]) ** 2)
        edge = (d > R - 9) & (d <= R)
        a[edge, :3] = pal.c("slate3")[:3]
        a[edge, 3] = (((d[edge] - (R - 9)) / 9) * 150).astype(np.uint8)
        cv.set(a)
        bl = bar_px if bar_px > 0 else 44
        big_lbl = bar_px > 0                                     # legible label (40 px caps at 1080 wide), bar centred
        bx, by = (C[0] - bl // 2, C[1] + R - 30) if big_lbl else (C[0] + 56 - bl // 2, C[1] + R - 34)
        cv.rect(bx, by, bl, 2, "ink")
        cv.rect(bx, by - 3, 1, 8, "ink")
        cv.rect(bx + bl - 1, by - 3, 1, 8, "ink")
        cv.text(caps(P("scale_label")), bx + bl // 2, by - (16 if big_lbl else 10), color="ink", outline="cream1", align="center",
                scale=2 if big_lbl else 1)
    sc.layer("rim_scale", rim, depth=1.0)

    def updraft(cv, t):
        u = float(P("updraft", t))
        if u <= 0.02:
            return
        for col in range(5):
            x = C[0] - 88 + col * 44 + (col % 2) * 6
            for k in range(4):
                y = C[1] + R - ((t * 46 + k * 64 + col * 23) % 256)
                if (x - C[0]) ** 2 + (y - C[1]) ** 2 > (R - 14) ** 2:
                    continue
                for w in range(2):                               # a two-pixel chevron pointing up
                    cv.line([(x - 6, y + 6 + w), (x, y + w), (x + 6, y + 6 + w)], "teal", 1)
                cv.rect(x, y + 2, 1, 12, "teal")
    sc.layer("updraft", updraft, depth=1.0, static=False)
    sc.kind("updraft arrow")
    sc.kind("scale bar", "vignette rim")
    sc.anchor("scale_bar", (C[0], C[1] + R - 30) if bar_px > 0 else (C[0] + 56, C[1] + R - 34))

    def blur(cv, t):
        for i in range(3):
            x = C[0] - 110 + i * 110 + 14 * math.sin(t * 0.3 + i * 2)
            y = C[1] - 90 + i * 80 + 10 * math.cos(t * 0.25 + i)
            cv.ellipse(x, y, 20 + i * 4, 18 + i * 3, tint[3], alpha=70)
    sc.layer("out_of_focus", blur, depth=1.5, static=False, twos=True)
    sc.kind("out-of-focus blob")
    sc.particles("motes", (C[0] - 90, C[1] - 90, 180, 180), 20, vel=(2, 3), life=5, colors=("cream1", tint[2]), sway=(3, 0.4), depth=1.0, twinkle=0.4)

    r0 = sizes[big]
    sc.subject((C[0] - R * 0.7, C[1] - R * 0.7, C[0] + R * 0.7, C[1] + R * 0.7))
    sb = (C[0] - 80, C[1] + R - 48, C[0] + 80, C[1] + R - 26) if bar_px > 0 else (C[0] + 34, C[1] + R - 46, C[0] + 78, C[1] + R - 30)
    sc.inside("scale bar", lambda t: sb, (C[0] - R, C[1] - R, C[0] + R, C[1] + R))
