"""Workshop with a machine cut open so its moving parts show. The parts are driven by kinematics."""
import math

from psl import props, sims

NAME = "cutaway_machine"
DOC = ("Night workshop: brick wall, tool board, window, hanging lamp, bench. In the middle a machine in cutaway. "
       "Subjects: clock (pendulum clock movement: pendulum ODE, escapement, gear train, hands; g and length are "
       "physical), engine (pistons, rods and crank from slider-crank kinematics, four-stroke colours).")
PARAMS = {
    "subject": ("clock", "clock or engine"),
    "length_m": (0.25, "clock: pendulum length in metres"),
    "g": (9.81, "clock: gravity in m/s^2 (Moon 1.62)"),
    "theta0_deg": (9.0, "clock: swing angle in degrees"),
    "time_scale": (1.0, "simulated seconds per film second; a tag shows it when it is not 1"),
    "rpm": (40.0, "engine: crank speed in turns per minute"),
    "cylinders": (3, "engine: 1 to 4"),
    "lamp": (0.75, "hanging lamp strength (animatable)"),
    "window": ("night", "window view: night, dusk, moon"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -10, "zoom": 1.0}, "to": {"x": 0, "y": 16, "zoom": 1.18}, "ease": "inout"}],
    "bench_pan": [{"f0": 0, "f1": 1, "from": {"x": -26, "y": 20, "zoom": 1.1}, "to": {"x": 26, "y": 20, "zoom": 1.1}, "ease": "inout"}],
    "cutaway_zoom": [{"f0": 0, "f1": 0.25, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.0}},
                     {"f0": 0.25, "f1": 0.6, "to": {"anchor": "subject", "zoom": 1.9}, "ease": "anticipate_overshoot"},
                     {"f0": 0.6, "f1": 1, "to": {"anchor": "subject", "y": 8, "zoom": 2.0}, "ease": "linear"}],
    "hold_drift": [{"f0": 0, "f1": 1, "from": {"x": -6, "y": 14, "zoom": 1.25}, "to": {"x": 6, "y": 18, "zoom": 1.3}, "ease": "linear"}],
}
ANCHORS = ["subject", "bob", "escapement", "hands", "piston", "crank", "lamp", "window"]
VALUES = ["ticks", "period_s", "angle_deg", "elapsed_s", "revs", "rpm"]
FLOOR = 404
BENCH = 356


def build(sc):
    P, pal = sc.P, sc.pal
    subject = P("subject")

    def wall(cv, t):
        cv.bricks(-48, -48, cv.w, FLOOR + 48 - 60, 14, 7, ("rose", "maroon", "mauve", "salmon"), "maroon", sc.rng("bricks"))
        cv.rect(-48, FLOOR - 62, cv.w, 62, "slate2")
        cv.rect(-48, FLOOR - 62, cv.w, 2, "slate3")
        for x in range(-48, 320, 16):
            cv.rect(x, FLOOR - 58, 1, 56, "slate1")
        cv.rect(-48, -48, cv.w, 78, "maroon")                   # the wall darkens toward the ceiling, behind the caption
        for y in range(-48, 30, 7):
            cv.rect(-48, y, cv.w, 1, "umber")
        cv.rect(-48, 30, cv.w, 8, "brown")
        cv.rect(-48, 30, cv.w, 1, "ochre")
        cv.rect(-48, 38, cv.w, 2, "umber")
        # window
        wx, wy, ww, wh = 176, 120, 70, 84
        cv.rect(wx - 4, wy - 4, ww + 8, wh + 10, "slate0")
        view = P("window")
        cv.vgrad(wx, wy, ww, wh, props.SKIES["dusk" if view == "dusk" else "night"])
        r = sc.rng("wstars")
        for _ in range(16):
            cv.px(wx + int(r.integers(2, ww - 2)), wy + int(r.integers(2, wh - 30)), "cream1")
        if view == "moon":
            cv.ellipse(wx + 48, wy + 22, 9, 9, "cream0")
            cv.ellipse(wx + 45, wy + 20, 2, 2, "grey4")
            cv.ellipse(wx + 51, wy + 26, 3, 2, "grey4")
        else:
            cv.ellipse(wx + 50, wy + 20, 7, 7, "cream0")
            cv.ellipse(wx + 47, wy + 18, 6, 6, pal.c("indigo"))
        hill = [(wx, wy + wh), (wx, wy + 64), (wx + 18, wy + 54), (wx + 34, wy + 66), (wx + 52, wy + 50), (wx + ww, wy + 62), (wx + ww, wy + wh)]
        cv.poly(hill, "ink")
        for k in range(7):
            cv.px(wx + 6 + k * 9, wy + 72 + (k % 3) * 3, "gold")
        cv.rect(wx + ww // 2 - 1, wy, 2, wh, "slate0")
        cv.rect(wx, wy + wh // 2 - 1, ww, 2, "slate0")
        cv.rect(wx - 8, wy + wh + 4, ww + 16, 4, "grey0")
        cv.rect(wx - 8, wy + wh + 4, ww + 16, 1, "grey3")
        cv.rect(wx + 8, wy + wh - 6, 5, 10, "rust")              # plant pot on the sill
        cv.rect(wx + 9, wy + wh - 14, 1, 8, "green1")
        cv.rect(wx + 11, wy + wh - 11, 1, 5, "green2")
        # tool board
        bx, by = 18, 132
        cv.rect(bx, by, 96, 70, "brown")
        cv.frame(bx, by, 96, 70, "umber")
        for yy in range(by + 5, by + 68, 6):
            for xx in range(bx + 5, bx + 94, 6):
                cv.px(xx, yy, "umber")
        cv.rect(bx + 10, by + 10, 3, 26, "ochre")
        cv.rect(bx + 6, by + 8, 11, 6, "grey1")                  # hammer
        cv.rect(bx + 26, by + 10, 2, 30, "red")
        cv.rect(bx + 34, by + 10, 2, 24, "gold")
        cv.rect(bx + 42, by + 10, 2, 28, "sky")
        cv.line([(bx + 58, by + 12), (bx + 52, by + 40)], "grey3", 2)   # pliers
        cv.line([(bx + 58, by + 12), (bx + 64, by + 40)], "grey3", 2)
        cv.ellipse(bx + 78, by + 26, 9, 9, "orange")
        cv.ellipse(bx + 78, by + 26, 4, 4, "brown")
        cv.rect(bx + 8, by + 50, 40, 3, "grey1")                 # saw
        cv.rect(bx + 48, by + 46, 12, 10, "ochre")
        # shelf
        cv.rect(150, 232, 110, 3, "umber")
        cv.rect(150, 232, 110, 1, "ochre")
        for i, (c, h) in enumerate((("red", 12), ("teal", 9), ("gold", 14), ("grey2", 8), ("green1", 11))):
            cv.rect(158 + i * 19, 232 - h, 9, h, c)
            cv.rect(158 + i * 19, 232 - h, 9, 1, "cream0")
    sc.layer("wall", wall, depth=0.6)
    sc.kind("brick", "wainscot", "window", "tool board", "hammer", "screwdriver", "pliers", "saw", "shelf jar", "beam")
    sc.anchor("window", (211, 160), 0.6)

    sc.particles("wstars", (178, 122, 64, 40), 7, vel=(0, 0), life=5, colors=("cream1",), sway=(0, 0), depth=0.6, twinkle=0.5)

    def floor(cv, t):
        cv.rect(-48, FLOOR, cv.w, 130, "slate1")
        for y in range(FLOOR, 530, 14):
            cv.rect(-48, y, cv.w, 1, "slate0")
            off = 20 if (y // 14) % 2 else 0
            for x in range(-48 + off, 320, 40):
                cv.rect(x, y, 1, 14, "slate0")
        cv.rect(-48, FLOOR, cv.w, 2, "slate2")
        # bench
        cv.rect(34, BENCH, 202, 8, "ochre")
        cv.rect(34, BENCH, 202, 2, "tan")
        cv.rect(34, BENCH + 8, 202, 2, "umber")
        for x in (40, 222):
            cv.rect(x, BENCH + 10, 8, FLOOR - BENCH - 6, "brown")
            cv.rect(x, BENCH + 10, 2, FLOOR - BENCH - 6, "ochre")
        cv.rect(48, BENCH + 26, 174, 3, "umber")
        for cx_, cw, ch_, col in ((2, 30, 26, "ochre"), (238, 34, 30, "brown"), (212, 22, 18, "ochre")):   # crates on the floor
            cv.rect(cx_, FLOOR - ch_ + 16, cw, ch_, col)
            cv.frame(cx_, FLOOR - ch_ + 16, cw, ch_, "umber")
            cv.line([(cx_, FLOOR - ch_ + 16), (cx_ + cw - 1, FLOOR + 15)], "umber")
            cv.rect(cx_, FLOOR - ch_ + 16, cw, 1, "tan")
        for y in range(FLOOR + 6, 530, 14):                      # worn light streaks on the boards
            cv.rect(60 + (y * 7) % 90, y, 26, 1, "slate2")
        cv.rect(60, BENCH + 12, 22, 14, "red")                   # toolbox under the bench
        cv.rect(60, BENCH + 12, 22, 2, "salmon")
        cv.rect(190, BENCH + 14, 18, 12, "slate3")
        cv.ellipse(135, FLOOR + 10, 120, 9, "slate0")
    sc.layer("floor", floor, depth=1.0)
    sc.kind("floor plank", "bench", "toolbox")

    lamp_at = (135, 86)
    sc.anchor("lamp", lamp_at)
    sc.layer("lamp", lambda cv, t: props.lamp(cv, lamp_at[0], lamp_at[1] - 6, 26), depth=1.0)
    sc.shaft((135, 88), (135, 400), 26, 230, "gold", 0.16, depth=1.0)
    sc.light((lamp_at[0], lamp_at[1] + 60), 150, "gold", 1.0, flicker=0.05, gate=lambda t: P("lamp", t))
    sc.kind("lamp")
    sc.secondary("lamp flicker")

    ts = float(P("time_scale"))
    if abs(ts - 1) > 1e-6:
        sc.time_scale_note = f"SPEED X{ts:g}"
    if subject == "clock":
        _clock(sc, ts)
    else:
        _engine(sc, ts)

    sc.particles("dust", (40, 96, 190, 250), 34, vel=(1.5, 2.5), life=7, colors=("gold", "cream1"), sway=(4, 0.3),
                 depth=1.0, twinkle=0.3)
    sc.secondary("dust in lamp light")

    def near(cv, t):
        cv.rect(-48, 440, 70, 90, "ink")
        cv.rect(-48, 440, 70, 2, "slate2")
        cv.rect(-30, 420, 30, 20, "slate0")
        cv.rect(-30, 420, 30, 2, "slate3")
        cv.rect(262, 452, 60, 80, "ink")
        cv.rect(262, 452, 60, 2, "slate2")
    sc.layer("near", near, depth=1.3)
    sc.kind("crate")
    sc.vignette(0.22, "soot")


def _clock(sc, ts):
    P = sc.P
    sim = sims.pendulum(P("length_m"), P("g"), P("theta0_deg"), dur=sc.dur * ts + 2)
    sc.info["sim"] = "pendulum ODE (RK4) driving the escapement"
    cx, top = 135, 118
    case = (cx - 46, top, 92, BENCH - top)
    pivot = (cx, top + 86)
    Lp = 118
    gain = math.radians(17) / math.radians(max(P("theta0_deg"), 0.1))

    def theta(t):
        return sim.at(t * ts, "theta") * gain

    def bob(t):
        a = theta(t)
        return pivot[0] + Lp * math.sin(a), pivot[1] + Lp * math.cos(a)

    def ticks(t):                                     # two ticks for every full swing
        return math.floor(sim.at(t * ts, "swings") * 2 + (1 if sim.at(t * ts, "theta") < 0 else 0) + 1e-6)
    sc.anchor("bob", bob)
    sc.anchor("subject", (cx, top + 110))
    sc.anchor("escapement", (cx, top + 74))
    sc.anchor("hands", (cx, top + 34))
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
        cv.rect(x - 4, y - 4, w + 8, h + 4, "umber")
        cv.rect(x, y, w, h, "slate3")                  # the cut-open inside
        for yy in range(y + 70, y + h - 2, 6):
            cv.rect(x, yy, w, 1, "slate2")
        cv.rect(x - 4, y - 4, w + 8, 3, "ochre")
        cv.rect(x - 4, y - 4, 3, h + 4, "brown")
        cv.rect(x + w + 1, y - 4, 3, h + 4, "ochre")
        cv.poly([(x - 8, y - 4), (x + w + 8, y - 4), (cx, y - 26)], "brown")
        cv.line([(cx, y - 26), (x + w + 8, y - 4)], "tan")
        cv.rect(x + 2, y + 2, w - 4, 62, "slate2")
        cv.frame(x + 2, y + 2, w - 4, 62, "ochre")
        cv.rect(x, y + 66, w, 2, "ochre")
        for yy in range(y + 72, y + h - 4, 9):          # back-plate rivets
            cv.px(x + 4, yy, "brown")
            cv.px(x + w - 5, yy, "brown")
        cv.rect(x + 2, y + h - 3, w - 4, 3, "brown")
        cv.rect(x - 10, y + h - 6, w + 20, 6, "brown")             # plinth: the clock stands on the bench
        cv.rect(x - 10, y + h - 6, w + 20, 1, "tan")
    sc.layer("clock_case", body, depth=1.0)

    def works(cv, t):
        n = ticks(t)
        tick_ang = n * (2 * math.pi / 30)
        a = theta(t)
        # dial with hands (cut away on the left half so the train shows)
        dx, dy = cx, top + 34
        cv.ellipse(dx, dy, 27, 27, "cream0", outline="ochre")
        cv.ellipse(dx, dy, 24, 24, None, outline="tan")
        for k in range(12):
            h = k * math.pi / 6
            cv.px(dx + math.sin(h) * 22, dy - math.cos(h) * 22, "soot")
            cv.px(dx + math.sin(h) * 21, dy - math.cos(h) * 21, "soot")
        # a round window cut into the dial shows the wheels behind it
        cv.ellipse(dx - 11, dy + 9, 9, 9, "slate1", outline="umber")
        props.gear(cv, dx - 13, dy + 7, 5, -tick_ang * 0.5, 6, "ochre", "umber", "brown")
        props.gear(cv, dx - 8, dy + 13, 3, tick_ang * 0.9, 5, "tan", "umber", "brown")
        m = n * (2 * math.pi / 60)
        cv.line([(dx, dy), (dx + math.sin(m / 12 + 1.0) * 13, dy - math.cos(m / 12 + 1.0) * 13)], "soot", 2)
        cv.line([(dx, dy), (dx + math.sin(m) * 21, dy - math.cos(m) * 21)], "red", 1)
        cv.ellipse(dx, dy, 2, 2, "ochre")
        # escape wheel and anchor
        ex, ey = cx, top + 86
        props.gear(cv, ex, ey + 14, 12, tick_ang, 15, "gold", "brown", "ochre")
        rock = a * 1.1
        for s in (-1, 1):
            px_, py_ = ex + s * 15 * math.cos(rock) , ey + s * 15 * math.sin(rock)
            cv.line([(ex, ey), (px_, py_)], "grey3", 2)
            cv.line([(px_, py_), (px_ - s * 2, py_ + 7)], "grey3", 2)
        cv.ellipse(ex, ey, 2, 2, "cream1")
        props.gear(cv, ex + 27, ey + 28, 9, -tick_ang * 0.6, 10, "tan", "umber", "brown")
        props.gear(cv, ex - 28, ey + 30, 10, -tick_ang * 0.45, 10, "ochre", "umber", "brown")
        # weight on its chain
        wy = top + 150 + (n % 240) * 0.1
        cv.line([(ex + 27, ey + 30), (ex + 27, wy)], "grey1")
        cv.rect(ex + 23, wy, 9, 18, "grey0")
        cv.rect(ex + 23, wy, 2, 18, "grey3")
        # pendulum
        bx, by = bob(t)
        cv.line([pivot, (bx, by)], "tan", 2)
        cv.ellipse(bx, by, 11, 11, "ochre", outline="umber")
        cv.ellipse(bx - 1, by - 1, 8, 8, "gold")
        cv.ellipse(bx - 4, by - 4, 2, 2, "cream1")
    sc.layer("clock_works", works, depth=1.0, static=False)       # mechanism at camera rate
    sc.light("bob", 34, "gold", 0.4)
    sc.light((cx, top + 100), 80, "cream0", 0.22)
    sc.kind("clock case", "dial", "clock hand", "escape wheel", "anchor", "gear", "weight", "pendulum bob")
    sc.secondary("gear train", "weight creeping down")
    sc.subject(lambda t: (cx - 46, top - 4, cx + 46, BENCH))
    sc.inside("clock", lambda t: (cx - 50, top - 26, cx + 50, BENCH), (20, 60, 250, BENCH + 1))
    sc.inside("bob", lambda t: (bob(t)[0] - 11, bob(t)[1] - 11, bob(t)[0] + 11, bob(t)[1] + 11),
              (case[0], case[1], case[0] + case[2], case[1] + case[3] + 1))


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
    sc.subject(lambda t: (x0 - 8, head - 26, x0 + n * bw + 34, crank_y + 30))
    sc.inside("engine", lambda t: (x0 - 16, head - 26, x0 + n * bw + 36, BENCH), (0, 60, 270, BENCH + 1))
    for i in range(n):
        sc.inside(f"piston{i}", lambda t, i=i: (x0 + i * bw + 5, pin(t, i) - 12, x0 + i * bw + bw - 5, pin(t, i) + 2),
                  (x0 + i * bw + 3, head, x0 + i * bw + bw - 3, crank_y))
