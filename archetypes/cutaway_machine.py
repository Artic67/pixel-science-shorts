"""Workshop with a machine cut open so its moving parts show. The parts are driven by kinematics."""
import math

from psl import craft, props, sims
from psl.canvas import perspective_floor
from psl.ease import EASES

NAME = "cutaway_machine"
DOC = ("Night workshop in three planes: lamp-lit brick back wall with a window recess, a side wall with shelves, a "
       "board floor in perspective. Subjects: clock (a floor-standing pendulum clock cut open: pendulum ODE, "
       "escapement, gear train, hands; drawn at true scale, 118 px per metre, so a 1 m pendulum is honest), "
       "engine (pistons, rods and crank from slider-crank kinematics, four-stroke colours, on a bench).")
PARAMS = {
    "subject": ("clock", "clock or engine"),
    "length_m": (1.0, "clock: pendulum length in metres (drawn to scale; keep it between 0.6 and 1.1)"),
    "g": (9.81, "clock: gravity in m/s^2 (Moon 1.62)"),
    "theta0_deg": (9.0, "clock: swing angle in degrees"),
    "time_scale": (1.0, "simulated seconds per film second; a tag shows it when it is not 1"),
    "rpm": (40.0, "engine: crank speed in turns per minute"),
    "cylinders": (3, "engine: 1 to 4"),
    "lamp": (0.85, "hanging lamp strength (animatable)"),
    "window": ("night", "window view: night, dusk, moon"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -6, "zoom": 1.0}, "to": {"x": 6, "y": 20, "zoom": 1.16}, "ease": "inout"}],
    "bench_pan": [{"f0": 0, "f1": 1, "from": {"x": -24, "y": 24, "zoom": 1.1}, "to": {"x": 24, "y": 24, "zoom": 1.1}, "ease": "inout"}],
    "cutaway_zoom": [{"f0": 0, "f1": 0.25, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                     {"f0": 0.25, "f1": 0.6, "to": {"anchor": "subject", "y": 0, "zoom": 1.18}, "ease": "anticipate_overshoot"},
                     {"f0": 0.6, "f1": 1, "to": {"anchor": "subject", "y": 4, "zoom": 1.22}, "ease": "linear"}],
    "hold_drift": [{"f0": 0, "f1": 1, "from": {"x": -6, "y": 30, "zoom": 1.25}, "to": {"x": 6, "y": 34, "zoom": 1.3}, "ease": "linear"}],
}
ANCHORS = ["subject", "bob", "escapement", "hands", "piston", "crank", "lamp", "window"]
VALUES = ["ticks", "period_s", "angle_deg", "elapsed_s", "revs", "rpm"]
WALL_FLOOR = 340               # where the back wall meets the floor
FLOOR = 404                    # engine bench feet (kept for the engine subject)
BENCH = 356
CORNER = 66                    # x of the corner between side wall and back wall
LAMP = (150, 112)
PPM = 118.0                    # pixels per metre in the clock's plane


def build(sc):
    P, pal = sc.P, sc.pal
    subject = P("subject")
    cx = 150 if subject == "clock" else 135
    shadow_x = (cx + 44, cx + 70)

    def cast(x, y):                                    # the machine's shadow on the back wall, thrown right and down
        s = 1.5 if (shadow_x[0] < x < shadow_x[1] and 200 < y < WALL_FLOOR) else 0.0
        if y < 104:                                    # flat and dark behind the caption
            s += 9
        if x < CORNER + 10:                            # baked occlusion in the corner
            s += 0.8
        if y > WALL_FLOOR - 12:
            s += 0.7
        return s

    def wall(cv, t):
        rng = sc.rng("bricks")
        craft.lit_surface(cv, CORNER, -48, 320 - CORNER, WALL_FLOOR + 48, "brick", (14, 7), (LAMP[0], LAMP[1] + 70), 210, rng,
                          base=1.5, gain=1.7, shade=cast, mortar="violet0", jitter=0.45)
        # side wall: boards running to the vanishing point, darker than the back wall
        cv.poly([(-48, -48), (CORNER, -48), (CORNER, WALL_FLOOR), (-48, WALL_FLOOR + 96)], "violet1")
        cv.poly([(-48, 96), (CORNER, 120), (CORNER, WALL_FLOOR), (-48, WALL_FLOOR + 96)], "mauve")     # lit lower part
        cv.poly([(-48, 250), (CORNER, 236), (CORNER, WALL_FLOOR), (-48, WALL_FLOOR + 96)], "taupe")    # wainscot boards, nearer the lamp pool
        cv.line([(-48, 250), (CORNER, 236)], "tan")
        for k in range(8):
            xk = -48 + k * 15
            cv.line([(xk, 250 - (xk + 48) * 0.123), (xk, WALL_FLOOR + 96 - (xk + 48) * 0.84)], "mauve")
        for k in range(9):
            y0 = -48 + k * 52
            cv.line([(-48, y0 + (y0 - 250) * 0.42), (CORNER, y0)], "violet1" if y0 > 110 else "violet0")
        for sy in (170, 232):                                           # two shelves seen at an angle, with jars
            cv.poly([(-48, sy + 16), (CORNER - 4, sy), (CORNER - 4, sy + 3), (-48, sy + 20)], "brown")
            cv.line([(-48, sy + 16), (CORNER - 4, sy)], "ochre")
            for j, col in enumerate(("teal", "rust", "ochre")):
                jx = -40 + j * 24
                jy = sy + 15 - (jx + 48) * 0.17
                craft.box(cv, jx, jy - 13, 10, 13, ["navy", "slate0", col, "cream0", "cream1"], light="right", base=2)
        cv.rect(CORNER - 1, -48, 2, WALL_FLOOR + 48, "indigo")           # the corner itself
        # window recess in the back wall: deep frame, lit sill, night outside
        wx, wy, ww, wh = 196, 150, 58, 76
        craft.box(cv, wx - 6, wy - 6, ww + 12, wh + 14, "wood", light="left", base=1)
        view = P("window")
        cv.vgrad(wx, wy, ww, wh, props.SKIES["dusk" if view == "dusk" else "night"])
        r = sc.rng("wstars")
        for _ in range(12):
            cv.px(wx + int(r.integers(2, ww - 2)), wy + int(r.integers(2, wh - 30)), "cream1")
        cv.ellipse(wx + 40, wy + 20, 8, 8, "cream0")
        if view != "moon":
            cv.ellipse(wx + 37, wy + 18, 7, 7, "indigo")
        cv.poly([(wx, wy + wh), (wx, wy + 58), (wx + 16, wy + 48), (wx + 30, wy + 60), (wx + 44, wy + 46), (wx + ww, wy + 56), (wx + ww, wy + wh)], "navy")
        for k in range(6):
            cv.px(wx + 6 + k * 9, wy + 66 + (k % 3) * 3, "gold")
        cv.rect(wx, wy, 4, wh, "violet0")                                # recess side in shadow
        cv.rect(wx + ww // 2 - 1, wy, 2, wh, "umber")
        cv.rect(wx, wy + wh // 2 - 1, ww, 2, "umber")
        cv.rect(wx - 9, wy + wh + 6, ww + 18, 4, "grey1")                # sill, moonlit on top
        cv.rect(wx - 9, wy + wh + 6, ww + 18, 1, "blue1")
        craft.box(cv, wx + 6, wy + wh - 5, 7, 11, "roof", light="right")  # plant pot
        cv.rect(wx + 8, wy + wh - 14, 1, 9, "green1")
        cv.rect(wx + 10, wy + wh - 11, 1, 6, "green2")
        # tool board on the back wall, with its own contact shadow
        bx, by = 74, 162
        cv.rect(bx + 2, by + 54, 58, 3, "violet0")
        craft.box(cv, bx, by, 58, 54, "wood", light="right", base=2)
        for yy in range(by + 5, by + 52, 6):
            for xx in range(bx + 5, bx + 56, 6):
                cv.px(xx, yy, "umber")
        cv.rect(bx + 9, by + 8, 3, 24, "tan")
        cv.rect(bx + 5, by + 6, 11, 6, "grey1")                          # hammer
        cv.rect(bx + 22, by + 8, 2, 28, "red")
        cv.rect(bx + 29, by + 8, 2, 22, "gold")
        cv.rect(bx + 36, by + 8, 2, 26, "sky")
        cv.line([(bx + 50, by + 10), (bx + 45, by + 36)], "grey3", 2)    # pliers
        cv.line([(bx + 50, by + 10), (bx + 55, by + 36)], "grey3", 2)
        cv.rect(bx + 8, by + 42, 36, 3, "grey1")                         # saw
        craft.box(cv, bx + 44, by + 39, 11, 9, "wood", light="right", base=3)
        cv.rect(CORNER, WALL_FLOOR - 8, 320, 8, "umber")                 # skirting board
        cv.rect(CORNER, WALL_FLOOR - 8, 320, 1, "brown")
    sc.layer("walls", wall, depth=0.8)
    sc.kind("brick", "side wall board", "shelf", "jar", "window recess", "sill", "plant", "tool board", "hammer", "screwdriver",
            "pliers", "saw", "skirting")
    sc.anchor("window", (225, 188), 0.8)
    sc.light((225, 240), 46, "blue1", 0.32, depth=0.8)                   # moonlight spilling under the window
    sc.particles("wstars", (198, 152, 54, 36), 6, vel=(0, 0), life=5, colors=("cream1",), sway=(0, 0), depth=0.8, twinkle=0.5)

    def floor(cv, t):
        perspective_floor(cv, WALL_FLOOR, 528, 135, 15, ("brown", "umber", "brown"), "umber", angle=0.0, cam_h=66)
        cv.poly([(-48, WALL_FLOOR + 96), (CORNER, WALL_FLOOR), (CORNER + 6, WALL_FLOOR), (-48, WALL_FLOOR + 110)], "soot")   # side wall foot
        cv.rect(CORNER, WALL_FLOOR, 320, 2, "soot")                      # occlusion where wall meets floor
        # work bench at the left, behind the machine's plane
        craft.box(cv, 46, 302, 64, 7, "wood", light="right", base=4)
        cv.rect(46, 309, 64, 2, "umber")
        for lx in (50, 100):
            craft.box(cv, lx, 311, 6, 50, "wood", light="right", base=2)
            craft.contact(cv, lx - 2, 361, 12, "wood")
        cv.rect(54, 336, 48, 3, "umber")
        craft.box(cv, 60, 288, 20, 14, "roof", light="right", base=2)    # toolbox on the bench
        cv.rect(66, 285, 8, 3, "soot")
        craft.cylinder(cv, 88, 290, 8, 12, "iron", light="right")        # oil can
        # stool at the right
        craft.box(cv, 216, 352, 30, 5, "wood", light="left", base=3)
        for lx in (219, 240):
            craft.box(cv, lx, 357, 4, 34, "wood", light="left", base=2)
        craft.contact(cv, 214, 391, 34, "wood")
    sc.layer("floor", floor, depth=1.0)
    sc.info["perspective_floor"] = True
    sc.kind("floor board", "work bench", "toolbox", "oil can", "stool")

    # the lamp: cable, enamel shade, bulb, a cone of light, a pool on the floor
    def sway(t):                                        # the lamp swings a little on its cable
        return 4.0 * math.sin(t * 1.7) + 1.5 * math.sin(t * 0.6 + 1.0)

    def lamp(cv, t):
        lx = LAMP[0] + round(sway(t))
        cv.line([(LAMP[0], -48), (lx, LAMP[1] - 8)], "soot")
        cv.poly([(lx - 15, LAMP[1] + 2), (lx + 15, LAMP[1] + 2), (lx + 5, LAMP[1] - 8), (lx - 5, LAMP[1] - 8)], "green0")
        cv.line([(lx - 5, LAMP[1] - 8), (lx - 15, LAMP[1] + 2)], "green2")
        cv.rect(lx - 13, LAMP[1] + 2, 26, 2, "gold")
        cv.rect(lx - 4, LAMP[1] + 4, 8, 3, "cream1")
    sc.layer("lamp", lamp, depth=1.0, static=False, twos=True)
    sc.anchor("lamp", LAMP)
    sc.shaft(lambda t: (LAMP[0] + sway(t), LAMP[1] + 4), lambda t: (LAMP[0] + 4 * sway(t), 420), 24, 210, "gold", 0.24, depth=1.0)
    sc.light(lambda t: (LAMP[0] + sway(t), LAMP[1] + 6), 34, "cream1", 1.0, flicker=0.05, gate=lambda t: P("lamp", t))
    sc.light(lambda t: (cx + 3 * sway(t), 418), 120, "gold", 1.0, squash=0.34, gate=lambda t: 0.6 * P("lamp", t))      # pool on the floor, moving with the lamp
    sc.secondary("lamp sway", "light pool drifting")
    sc.calm_y = 102
    sc.shadow([(40, 361), (112, 361), (124, 372), (36, 372)], 0.4)                              # bench shadow
    sc.kind("lamp", "lamp cable", "light pool")
    sc.secondary("lamp flicker")
    sc.lights(key="hanging lamp above the machine: warm light from top centre, pool on the floor",
              rim="cool moonlight through the window recess on the right",
              practicals=["hanging lamp with cone, floor pool and cast shadows on wall and floor", "moonlit window"])

    ts = float(P("time_scale"))
    if abs(ts - 1) > 1e-6:
        sc.time_scale_note = f"SPEED X{ts:g}"
    if subject == "clock":
        _clock(sc, ts, cx)
    else:
        def bench(cv, t):
            craft.box(cv, 34, BENCH, 202, 8, "wood", light="left", base=3)
            cv.rect(34, BENCH + 8, 202, 2, "umber")
            for lx in (40, 222):
                craft.box(cv, lx, BENCH + 10, 8, FLOOR - BENCH - 6, "wood", light="left", base=2)
            cv.rect(48, BENCH + 26, 174, 3, "umber")
        sc.layer("engine_bench", bench, depth=1.0)
        _engine(sc, ts)

    sc.particles("dust", (60, 130, 180, 250), 54, vel=(2.5, 4.0), life=7, colors=("gold", "cream1"), sway=(4, 0.3),
                 depth=1.0, twinkle=0.3)
    sc.secondary("dust in lamp light")

    def near(cv, t):                                    # foreground: a bench edge with tools, dark, rimmed warm by the lamp
        cv.rect(-48, 410, 96, 130, "navy")
        cv.rect(-48, 410, 96, 2, "ochre")
        cv.rect(-48, 412, 96, 1, "brown")
        cv.rect(-36, 380, 30, 30, "indigo")                                      # jar
        cv.rect(-36, 380, 30, 1, "ochre")
        cv.rect(-6, 380, 1, 30, "brown")
        cv.poly([(2, 410), (10, 372), (16, 372), (24, 410)], "indigo")            # mallet handle and head
        cv.rect(4, 364, 20, 10, "indigo")
        cv.rect(4, 364, 20, 1, "ochre")
        cv.rect(218, 430, 100, 110, "navy")                                      # crate at the right
        cv.rect(218, 430, 100, 2, "ochre")
        cv.line([(218, 432), (318, 520)], "indigo")
        cv.poly([(236, 430), (258, 404), (280, 404), (280, 430)], "indigo")      # vise
        cv.line([(258, 404), (280, 404)], "ochre")
        cv.rect(264, 392, 6, 12, "indigo")
        cv.rect(256, 100, 9, 330, "navy")                                        # a pipe down the right edge, with a valve
        cv.rect(256, 100, 1, 330, "ochre")
        cv.rect(251, 250, 19, 8, "indigo")
        cv.rect(251, 250, 19, 1, "ochre")
        cv.ellipse(260, 240, 8, 3, "indigo", outline="ochre")
        cv.rect(-48, 100, 14, 310, "navy")                                       # a door post at the left edge
        cv.rect(-35, 100, 1, 310, "ochre")
    sc.layer("near", near, depth=1.3)
    sc.kind("foreground crate", "vise")
    sc.vignette(0.12, "indigo")


def _clock(sc, ts, cx):
    P = sc.P
    sim = sims.pendulum(P("length_m"), P("g"), P("theta0_deg"), dur=sc.dur * ts + 2)
    sc.info["sim"] = "pendulum ODE (RK4) driving the escapement"
    base, top = 424, 196                               # the clock stands on the floor: 228 px, about 1.9 m
    case = (cx - 40, top, 80, base - top)
    pivot = (cx, top + 78)
    Lp = float(P("length_m")) * PPM                    # drawn to scale
    Lp_draw = max(60.0, min(128.0, Lp))
    sc.size("pendulum length", P("length_m"), Lp_draw, "main")
    sc.size("clock case height", (base - top) / PPM, base - top, "main")
    gain = math.radians(11.5) / math.radians(max(P("theta0_deg"), 0.1))

    def theta(t):
        return sim.at(t * ts, "theta") * gain

    def bob(t):
        a = theta(t)
        return pivot[0] + Lp_draw * math.sin(a), pivot[1] + Lp_draw * math.cos(a)

    def ticks(t):                                     # two ticks for every full swing
        return math.floor(sim.at(t * ts, "swings") * 2 + (1 if sim.at(t * ts, "theta") < 0 else 0) + 1e-6)
    sc.anchor("bob", bob)
    sc.anchor("subject", (cx, top + 112))
    sc.anchor("escapement", (cx, top + 70))
    sc.anchor("hands", (cx, top + 32))
    sc.value("ticks", ticks)
    sc.value("period_s", lambda t: sim.period)
    sc.value("angle_deg", lambda t: math.degrees(sim.at(t * ts, "theta")))
    sc.value("elapsed_s", lambda t: t * ts)
    k = 1
    while k * sim.period / 2 / ts < sc.dur:
        sc.event(k * sim.period / 2 / ts, "tick")
        k += 1

    def body(cv, t):
        x, y, w, h = case
        craft.contact(cv, x - 12, base, w + 30, "wood", depth=3)           # the clock's shadow pooling at its foot
        craft.box(cv, x - 5, y, w + 10, h, "wood", light="left", base=2)   # case
        cv.rect(x, y + 4, w, h - 14, "violet1")                            # the cut-open inside: lit back board
        for yy in range(y + 68, y + h - 12, 8):
            cv.rect(x, yy, w, 1, "violet0")
        cv.rect(x, y + 4, 3, h - 14, "indigo")                             # inner wall in shadow
        cv.rect(x + w - 2, y + 4, 2, h - 14, "violet1")
        craft.box(cv, x - 9, y - 6, w + 18, 7, "wood", light="left", base=3)      # cornice
        cv.poly([(x - 9, y - 6), (x + w + 9, y - 6), (cx, y - 24)], craft.level("wood", 2))
        cv.line([(x - 9, y - 6), (cx, y - 24)], craft.level("wood", 4))
        cv.line([(cx, y - 24), (x + w + 9, y - 6)], craft.level("wood", 0))
        cv.rect(x - 4, y + 62, w + 8, 3, craft.level("wood", 3))           # rail under the dial
        craft.box(cv, x - 9, base - 10, w + 18, 10, "wood", light="left", base=2)  # plinth
        cv.rect(x, y + 4, w, 2, "indigo")
    sc.layer("clock_case", body, depth=1.0)

    half = sim.period / 2 / ts                        # film seconds between ticks

    def since_tick(t):
        return (t - half * 0.5) % half if half > 0 else 1.0

    def works(cv, t):
        n = ticks(t)
        u = min(1.0, since_tick(t) / 0.22)             # the wheel jumps a tooth, overshoots and settles
        tick_ang = (n - 1 + EASES["settle"](u)) * (2 * math.pi / 30)
        a = theta(t)
        dx, dy = cx, top + 32
        craft.ball(cv, dx, dy, 26, "brass", base=1, spec=False)            # bezel
        cv.ellipse(dx, dy, 22, 22, "cream0")
        cv.ellipse(dx, dy, 22, 22, None, outline="tan")
        cv.arc(dx, dy, 21, 21, 20, 160, "taupe")                           # shade inside the lower rim
        for k in range(12):
            h = k * math.pi / 6
            cv.rect(dx + math.sin(h) * 18 - 1, dy - math.cos(h) * 18 - 1, 2, 2, "umber" if k % 3 == 0 else "taupe")
        cv.ellipse(dx - 9, dy + 8, 8, 8, "violet0", outline="umber")       # round window in the dial: wheels behind it
        props.gear(cv, dx - 11, dy + 6, 4, -tick_ang * 0.5, 6, "gold", "umber", "ochre")
        props.gear(cv, dx - 6, dy + 11, 3, tick_ang * 0.9, 5, "ochre", "umber", "brown")
        m = n * (2 * math.pi / 60)
        cv.line([(dx, dy), (dx + math.sin(m / 12 + 1.0) * 11, dy - math.cos(m / 12 + 1.0) * 11)], "soot", 2)
        cv.line([(dx, dy), (dx + math.sin(m) * 18, dy - math.cos(m) * 18)], "red", 1)
        cv.rect(dx - 1, dy - 1, 3, 3, "umber")
        # escape wheel, anchor, train
        ex, ey = cx, top + 78
        props.gear(cv, ex, ey + 13, 11, tick_ang, 15, "gold", "umber", "ochre")
        cv.ellipse(ex - 3, ey + 10, 3, 3, "cream0")
        rock = a * 1.1
        for s_ in (-1, 1):
            px_, py_ = ex + s_ * 14 * math.cos(rock), ey + s_ * 14 * math.sin(rock)
            cv.line([(ex, ey), (px_, py_)], "blue1", 2)
            cv.line([(px_, py_), (px_ - s_ * 2, py_ + 6)], "blue1", 2)
        cv.rect(ex - 1, ey - 1, 3, 3, "cream1")
        if since_tick(t) < 0.13:                       # tick: a small spark where pallet meets tooth
            sx_ = ex + (12 if n % 2 else -12)
            for dx_, dy_ in ((0, -4), (3, -2), (-3, -2), (0, 3)):
                cv.rect(sx_ + dx_, ey + 2 + dy_, 2, 2, "cream1")
        props.gear(cv, ex + 24, ey + 26, 8, -tick_ang * 0.6, 10, "ochre", "umber", "brown")
        props.gear(cv, ex - 25, ey + 28, 9, -tick_ang * 0.45, 10, "gold", "umber", "ochre")
        wy = top + 132 + (n % 240) * 0.1                                   # the weight creeping down its chain
        cv.line([(ex + 24, ey + 28), (ex + 24, wy)], "grey1")
        craft.cylinder(cv, ex + 20, wy, 9, 20, "iron", light="left")
        # pendulum: rod and brass bob
        bx, by = bob(t)
        cv.line([pivot, (bx, by)], "ochre", 2)
        cv.line([(pivot[0] + 1, pivot[1]), (bx + 1, by)], "umber", 1)
        craft.ball(cv, bx, by, 10, "brass", base=2)
    sc.layer("clock_works", works, depth=1.0, static=False)       # the mechanism at camera rate
    sc.light("bob", 30, "gold", 0.5)
    sc.light((cx, top + 84), 30, "cream1", 1.0, gate=lambda t: 0.5 * max(0.0, 1 - since_tick(t) / 0.18))    # the tick flashes
    sc.light((cx, top + 60), 95, "gold", 0.34)                             # the lamp's pool falls on the clock itself
    sc.kind("clock case", "cornice", "dial", "clock hand", "escape wheel", "anchor", "gear", "weight", "pendulum bob")
    sc.secondary("gear train", "weight creeping down")
    sc.subject(lambda t: (cx - 46, top - 24, cx + 46, base),
               parts=lambda t: [(cx - 28, top + 4, cx + 28, top + 60), (cx - 36, top + 66, cx + 36, top + 118),
                                (cx - 34, top + 118, cx + 34, pivot[1] + Lp_draw + 12)])      # dial, train, the pendulum's whole sweep
    sc.inside("clock", lambda t: (cx - 50, top - 24, cx + 50, base), (20, 98, 260, base + 1))
    sc.inside("bob", lambda t: (bob(t)[0] - 10, bob(t)[1] - 10, bob(t)[0] + 10, bob(t)[1] + 10),
              (case[0], case[1], case[0] + case[2], case[1] + case[3] - 8))


def _engine(sc, ts):
    P = sc.P
    n = max(1, min(4, int(P("cylinders"))))
    sim = sims.piston_crank(P("rpm"), 1.0, 3.2, dur=sc.dur * ts + 2)
    sc.info["sim"] = "slider-crank kinematics"
    bw = 40
    x0 = 135 - n * bw // 2
    head, crank_y = 190, 312
    R, rod = 11, 36
    phases = [0, 2, 3, 1][:n]                                  # firing order offsets in strokes

    def ang(t, i):
        return sim.at(t * ts, "angle") + phases[i] * math.pi

    def pin(t, i):
        a = ang(t, i)
        return crank_y - (R * math.cos(a) + math.sqrt(rod * rod - (R * math.sin(a)) ** 2))
    sc.anchor("piston", lambda t: (x0 + bw // 2, pin(t, 0)))
    sc.anchor("crank", (x0 + bw // 2, crank_y))
    sc.anchor("subject", (135, 262))
    sc.value("revs", lambda t: sim.at(t * ts, "revs"))
    sc.value("rpm", lambda t: P("rpm"))
    k = 1
    while k * 60 / P("rpm") / ts < sc.dur:
        sc.event(k * 60 / P("rpm") / ts, "revolution")
        k += 1

    def block(cv, t):
        cv.rect(x0 - 8, head - 14, n * bw + 16, crank_y - head + 44, "slate3")
        cv.rect(x0 - 8, head - 14, n * bw + 16, 3, "grey2")
        cv.rect(x0 - 8, crank_y + 20, n * bw + 16, 10, "slate1")
        for i in range(n):
            cv.rect(x0 + i * bw + 5, head, bw - 10, crank_y - head - 26, "ink")
            cv.rect(x0 + i * bw + 3, head, 2, crank_y - head - 26, "grey1")
            cv.rect(x0 + i * bw + bw - 5, head, 2, crank_y - head - 26, "grey1")
            cv.rect(x0 + i * bw + bw // 2 - 2, head - 22, 4, 12, "cream0")      # spark plug
            cv.rect(x0 + i * bw + bw // 2 - 1, head - 26, 2, 4, "grey1")
        cv.rect(x0 - 4, crank_y - 24, n * bw + 8, 44, "soot")
        cv.rect(x0 - 16, BENCH - 8, n * bw + 32, 8, "slate1")
        for x in (x0 - 10, x0 + n * bw + 4):
            cv.rect(x, crank_y + 30, 6, BENCH - crank_y - 38, "grey0")
    sc.layer("engine_block", block, depth=1.0)

    def moving(cv, t):
        for i in range(n):
            a = ang(t, i)
            cyc = (a / math.pi) % 4
            cxp = x0 + i * bw + bw // 2
            py = pin(t, i)
            top_y = py - 12
            gas = {0: "sky", 1: "blue0", 2: "orange", 3: "grey0"}[int(cyc)]
            if top_y > head:
                cv.rect(cxp - bw // 2 + 5, head, bw - 10, top_y - head, gas)
                if int(cyc) == 2:
                    cv.rect(cxp - bw // 2 + 7, head, bw - 14, max(1, (top_y - head) // 2), "gold")
                    if cyc < 2.25:
                        cv.rect(cxp - 4, head, 8, 5, "cream1")
            jx, jy = cxp + R * math.sin(a), crank_y - R * math.cos(a)
            cv.line([(cxp, py), (jx, jy)], "grey3", 3)
            cv.rect(cxp - bw // 2 + 5, top_y, bw - 10, 14, "grey2")
            cv.rect(cxp - bw // 2 + 5, top_y, bw - 10, 2, "cream0")
            cv.rect(cxp - bw // 2 + 5, top_y + 5, bw - 10, 1, "slate1")
            cv.ellipse(cxp, py, 3, 3, "slate1")
            cv.ellipse(cxp, crank_y, R + 3, R + 3, "slate2", outline="ink")
            cv.ellipse(jx, jy, 4, 4, "grey1", outline="ink")
            cv.ellipse(cxp, crank_y, 2, 2, "cream0")
        fa = sim.at(t * ts, "angle")
        props.gear(cv, x0 + n * bw + 18, crank_y, 16, fa, 12, "grey0", "slate1", "slate3")
        cv.rect(x0, crank_y - 1, n * bw + 18, 3, "grey1")
    sc.layer("engine_moving", moving, depth=1.0, static=False)

    def fire(t):
        return max(0.0, 1 - ((sim.at(t * ts, "angle") / math.pi) % 1) * 3) if n else 0
    sc.light((135, head + 16), 60, "orange", 0.5, gate=fire)
    sc.particles("exhaust", (x0 + n * bw + 10, head - 40, 12, 10), 12, vel=(5, -14), life=2.2,
                 colors=("grey2", "grey1", "slate3"), sway=(3, 0.6), size=2)
    sc.kind("engine block", "cylinder", "piston", "rod", "crank", "flywheel", "spark plug", "combustion")
    sc.secondary("exhaust smoke", "combustion flash")
    sc.size("engine block", (crank_y + 30 - head + 26) / 300.0, crank_y + 30 - head + 26, "main")
    sc.subject(lambda t: (x0 - 8, head - 26, x0 + n * bw + 34, crank_y + 30))
    sc.inside("engine", lambda t: (x0 - 16, head - 26, x0 + n * bw + 36, BENCH), (0, 60, 270, BENCH + 1))
    for i in range(n):
        sc.inside(f"piston{i}", lambda t, i=i: (x0 + i * bw + 5, pin(t, i) - 12, x0 + i * bw + bw - 5, pin(t, i) + 2),
                  (x0 + i * bw + 3, head, x0 + i * bw + bw - 3, crank_y))
