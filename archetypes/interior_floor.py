"""Grand interior with a perspective floor, tall windows, light shafts and one subject on a round dais."""
import math

from psl import craft, props, sims
from psl.canvas import perspective_floor

NAME = "interior_floor"
DOC = ("Hall seen from the floor: checker tiles in one-point perspective, columns, three tall windows with light "
       "shafts and dust. Settings: hall (stone museum) or moonbase (metal panels, Earth in the window). "
       "Subjects: pendulum (nonlinear pendulum ODE; numbers come from the simulation), globe (turning), none.")
PARAMS = {
    "setting": ("hall", "hall or moonbase"),
    "tod": ("dusk", "sky in the windows (hall): dusk, night, dawn, day"),
    "subject": ("pendulum", "pendulum, globe or none"),
    "length_m": (12.0, "pendulum: physical length in metres. The hall is drawn at 28 px per metre, so only a pendulum near 12 m is honest here; use cutaway_machine for a clock-sized one"),
    "g": (9.81, "pendulum: gravity in m/s^2 (Moon 1.62, Mars 3.71)"),
    "theta0_deg": (12.0, "pendulum: release angle in degrees"),
    "damping": (0.0, "pendulum: damping per second"),
    "time_scale": (1.0, "simulated seconds per film second; a tag shows it when it is not 1"),
    "swing_px": (62, "pendulum: half-width of the drawn swing in px"),
    "globe_spin": (0.6, "globe: radians per second (animatable)"),
    "people": (0, "figures by the dais, 0 to 2. The pendulum is drawn hall-sized whatever length_m says, so add figures only for a long pendulum (10 m or more)"),
    "shafts": (0.11, "light shaft strength (animatable)"),
    "lamp": (0.4, "warm glow on the subject (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -8, "zoom": 1.0}, "to": {"x": 0, "y": 10, "zoom": 1.16}, "ease": "inout"}],
    "floor_pan": [{"f0": 0, "f1": 1, "from": {"x": -30, "y": 22, "zoom": 1.08}, "to": {"x": 30, "y": 22, "zoom": 1.08}, "ease": "inout"}],
    "subject_zoom": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                     {"f0": 0.3, "f1": 1, "to": {"x": 0, "y": 62, "zoom": 1.7}, "ease": "inout"}],
    "tilt_down": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -40, "zoom": 1.05}, "to": {"x": 0, "y": 30, "zoom": 1.05}, "ease": "out"}],
}
ANCHORS = ["subject", "bob", "pivot", "dais", "window", "person"]
VALUES = ["angle_deg", "period_s", "swings", "elapsed_s", "g"]
FLOOR_Y = 236
DAIS = (135, 372, 88, 30)


def build(sc):
    P, pal = sc.P, sc.pal
    moon = P("setting") == "moonbase"
    tod = "night" if moon else P("tod")
    subject = P("subject")
    wall, wall2, wall3 = ("slate2", "slate3", "slate1") if moon else ("mauve", "rose", "violet1")
    wins = [(84, 122), (135, 114), (186, 122)]

    def back(cv, t):
        cv.rect(-48, -48, cv.w, FLOOR_Y + 48, wall)
        cv.rect(-48, -48, cv.w, 140, "violet0" if not moon else "slate1")            # the vault: dark and calm behind the caption
        cv.rect(-48, 92, cv.w, 2, "violet1" if not moon else "slate2")
        rng = sc.rng("wall")
        if moon:
            for x in range(-48, 320, 30):
                cv.rect(x, 40, 1, FLOOR_Y - 40, "slate1")
                for y in range(60, FLOOR_Y, 44):
                    cv.rect(x + 1, y, 29, 1, "slate3")
                    cv.px(x + 4, y + 4, "grey1")
                    cv.px(x + 26, y + 4, "grey1")
            cv.rect(-48, 196, cv.w, 3, "teal")
            cv.rect(-48, 199, cv.w, 1, "sky")
        else:
            # stone blocks whose tone is baked from the window light: a pool of dusk on the wall
            craft.lit_surface(cv, -48, 92, cv.w, FLOOR_Y - 92, "plaster", (22, 11), (135, 196), 200, rng, base=1.4, gain=2.2, jitter=0.5, mortar="violet1")
        for wx, wy in wins:
            w, h = 32, FLOOR_Y - wy - 46
            if moon:
                cv.rect(wx - w // 2 - 3, wy - 3, w + 6, h + 6, "grey1")
                cv.rect(wx - w // 2, wy, w, h, "ink")
                r2 = sc.rng(f"st{wx}")
                for _ in range(18):
                    cv.px(wx - w // 2 + int(r2.integers(1, w - 1)), wy + int(r2.integers(1, h - 1)), "cream1" if r2.random() < 0.6 else "blue1")
                cv.rect(wx - w // 2, wy + h - 14, w, 14, "grey2")
                cv.rect(wx - w // 2, wy + h - 14, w, 1, "cream0")
                for k in range(5):
                    cv.ellipse(wx - 14 + k * 8, wy + h - 7 + (k % 2) * 3, 3, 1, "grey0")
            else:
                cv.rect(wx - w // 2 - 3, wy - 3, w + 6, h + 6, "slate1")
                cv.ellipse(wx, wy, w // 2 + 3, w // 2 + 3, "slate1")
                cv.vgrad(wx - w // 2, wy - w // 2, w, h + w // 2, props.SKIES[tod][1:])
                a = cv.get()
                yy, xx = wy - w // 2 + cv.oy, wx - w // 2 + cv.ox
                for j in range(w // 2):                       # round the top corners into an arch
                    cut = int(w / 2 - math.sqrt(max(0, (w / 2) ** 2 - (w / 2 - j) ** 2)))
                    a[yy + j, xx:xx + cut, :3] = pal.c("slate1")[:3]
                    a[yy + j, xx + w - cut:xx + w, :3] = pal.c("slate1")[:3]
                cv.set(a)
                cv.rect(wx - 1, wy - w // 2, 2, h + w // 2, "slate1")
                for y in range(wy + 8, wy + h, 26):
                    cv.rect(wx - w // 2, y, w, 2, "slate1")
            cv.rect(wx - w // 2 - 6, wy + h + 3, w + 12, 4, "grey1" if moon else "taupe")
            cv.rect(wx - w // 2 - 6, wy + h + 3, w + 12, 1, "cream0")
        cv.rect(-48, FLOOR_Y - 12, cv.w, 12, "slate1" if moon else "maroon")
        cv.rect(-48, FLOOR_Y - 12, cv.w, 1, "grey1" if moon else "taupe")
        for px_ in (110, 160):                                   # pilasters between the windows, with lamps
            craft.cylinder(cv, px_ - 5, 96, 10, FLOOR_Y - 108, "iron" if moon else "plaster", light="left" if px_ < 135 else "right", base=3)
            cv.rect(px_ - 7, 92, 14, 5, "grey1" if moon else "tan")
            cv.rect(px_ - 3, 150, 6, 9, "slate1")
            cv.rect(px_ - 2, 152, 4, 5, "sky" if moon else "gold")
        for x_ in range(-44, 316, 26):                          # wainscot panels under the sills
            if abs(x_ + 11 - 110) > 16 and abs(x_ + 11 - 160) > 16:
                cv.rect(x_, FLOOR_Y - 52, 22, 36, "violet1" if not moon else "slate1")
                cv.rect(x_ + 1, FLOOR_Y - 51, 20, 1, "taupe" if not moon else "grey1")
                cv.rect(x_ + 1, FLOOR_Y - 51, 1, 34, "taupe" if not moon else "grey1")
                cv.rect(x_ + 3, FLOOR_Y - 48, 16, 28, "mauve" if not moon else "slate2")
        cv.rect(-48, FLOOR_Y - 56, cv.w, 2, "tan" if not moon else "grey1")
        for px_ in (110, 160):                                   # pilaster bases
            cv.rect(px_ - 8, FLOOR_Y - 22, 16, 10, "grey1")
            cv.rect(px_ - 8, FLOOR_Y - 22, 16, 1, "cream0")
        for bx_ in (68, 120, 172):
            cv.rect(bx_ + 2, FLOOR_Y - 13, 30, 2, "violet0" if not moon else "slate0")    # bench shadow on the wall
        for bx_ in (68, 120, 172):                              # benches along the wall
            cv.rect(bx_, FLOOR_Y - 24, 30, 4, "grey0" if moon else "ochre")
            cv.rect(bx_, FLOOR_Y - 24, 30, 1, "grey3" if moon else "tan")
            cv.rect(bx_ + 3, FLOOR_Y - 20, 3, 8, "slate1" if moon else "brown")
            cv.rect(bx_ + 24, FLOOR_Y - 20, 3, 8, "slate1" if moon else "brown")
    sc.layer("back_wall", back, depth=0.6)

    def sides(cv, t):
        """Side walls running back to the end wall: courses and pilasters shrink toward the corner."""
        dark, mid, lit, line = (("slate1", "slate2", "slate3", "slate0") if moon else ("violet1", "mauve", "taupe", "violet0"))
        for sgn, corner, edge in ((-1, 56, -48), (1, 214, 318)):
            def yy(x, y_corner):                               # a horizontal on the end wall, carried out along the side wall
                return y_corner + (y_corner - 168) * 0.62 * (corner - x) * sgn * -1 / 104.0 * -1
            top_c, mid_c, base_c = 92, 184, FLOOR_Y
            cv.poly([(corner, -48), (edge, -48), (edge, yy(edge, top_c)), (corner, top_c)], "violet0" if not moon else "slate1")
            cv.poly([(corner, top_c), (edge, yy(edge, top_c)), (edge, yy(edge, mid_c)), (corner, mid_c)], dark)
            cv.poly([(corner, mid_c), (edge, yy(edge, mid_c)), (edge, yy(edge, base_c)), (corner, base_c)], mid)
            for yc in range(top_c, base_c, 13):                # stone courses converging on the corner
                cv.line([(corner, yc), (edge, yy(edge, yc))], line)
            cv.line([(corner, mid_c), (edge, yy(edge, mid_c))], lit)
            for k, f in enumerate((0.3, 0.72)):                # two pilasters, the nearer one larger
                x = corner + (edge - corner) * f
                wpx = 7 + k * 5
                cv.poly([(x - wpx / 2, yy(x, top_c)), (x + wpx / 2, yy(x, top_c)), (x + wpx / 2, yy(x, base_c)), (x - wpx / 2, yy(x, base_c))], lit)
                cv.line([(x + sgn * wpx / 2, yy(x, top_c)), (x + sgn * wpx / 2, yy(x, base_c))], line)
                cv.rect(x - wpx / 2 - 2, yy(x, top_c) - 3, wpx + 4, 4, "cream0" if not moon else "grey3")
                cv.rect(x - wpx / 2 - 2, yy(x, base_c) - 5, wpx + 4, 5, "grey1")
            xa, xb = corner + (edge - corner) * 0.42, corner + (edge - corner) * 0.6   # a tall side window, lit
            cv.poly([(xa, yy(xa, 118)), (xb, yy(xb, 118)), (xb, yy(xb, 176)), (xa, yy(xa, 176))], "gold" if not moon else "navy")
            cv.poly([(xa, yy(xa, 118)), (xb, yy(xb, 118)), (xb, yy(xb, 140)), (xa, yy(xa, 140))], "orange" if not moon else "ink")
            cv.line([(xa, yy(xa, 118)), (xa, yy(xa, 176))], line)
            cv.line([(xb, yy(xb, 118)), (xb, yy(xb, 176))], line)
            cv.line([(corner, -48), (corner, base_c)], line)   # the corner itself, in shadow
    sc.layer("side_walls", sides, depth=0.7)
    sc.kind("side wall", "side pilaster", "side window", "stone course")
    sc.kind("wall block", "window", "mullion", "sill", "skirting", "pilaster", "wall lamp", "bench")

    def ropes(cv, t):                                           # stanchions and rope around the dais, mid depth
        for sx_ in (38, 232):
            cv.rect(sx_, 330, 3, 26, "ochre")
            cv.rect(sx_ - 1, 327, 5, 4, "gold")
            cv.rect(sx_ - 3, 355, 9, 3, "slate1")
        for k in range(12):
            cv.px(41 + k * 3, 336 + round(5 * math.sin(k / 11 * math.pi)), "red")
            cv.px(232 - k * 3, 336 + round(5 * math.sin(k / 11 * math.pi)), "red")
    sc.layer("stanchions", ropes, depth=0.92)
    sc.kind("stanchion", "rope")
    for px_ in (110, 160):
        sc.light((px_, 154), 26, "sky" if moon else "gold", 0.45, depth=0.6, flicker=0.08, seed=px_)
    if moon:
        def earth(cv, t):
            props.sphere(cv, 135, 108, 15, spin=t * 0.25, seed=11, light=(-0.6, -0.3))
        sc.layer("earth", earth, depth=0.6, static=False, twos=True)
        sc.light((135, 108), 40, "sky", 0.16, depth=0.6)
        sc.kind("earth", "star", "regolith")
        sc.secondary("earth turning")
    else:
        for wx, wy in wins:
            sc.light((wx, wy + 40), 26, "gold" if tod in ("dusk", "dawn") else "blue1", 0.12, depth=0.6)
    sc.anchor("window", (135, 100), 0.6)

    def floor(cv, t):
        perspective_floor(cv, FLOOR_Y, 528, 135, 12,
                          ("grey3", "slate3", "grey2", "blue0") if not moon else ("grey1", "slate2", "grey0", "slate3"),
                          wall, angle=0.42, accent="red" if not moon else "teal", cam_h=64)
        cx, cy, rx, ry = DAIS
        cv.ellipse(cx, cy + 4, rx + 4, ry + 3, "slate1")
        cv.ellipse(cx, cy, rx + 4, ry + 2, "ochre")
        cv.ellipse(cx, cy - 1, rx, ry, "gold")
        cv.ellipse(cx, cy - 1, rx - 4, ry - 2, "slate1")
        cv.ellipse(cx, cy - 1, rx - 7, ry - 3, "cream0")
        cv.ellipse(cx, cy - 1, rx - 16, ry - 6, "grey4")                    # inlaid rings
        cv.ellipse(cx, cy - 1, rx - 20, ry - 8, "cream0")
        for k in range(16):                                               # sixteen inlaid wedges, alternating stone
            a0, a1 = k * math.pi / 8, (k + 0.5) * math.pi / 8
            cv.poly([(cx, cy - 1), (cx + math.cos(a0) * (rx - 22), cy - 1 + math.sin(a0) * (ry - 9)),
                     (cx + math.cos(a1) * (rx - 22), cy - 1 + math.sin(a1) * (ry - 9))], "grey3" if k % 2 else "tan")
        cv.ellipse(cx, cy - 1, rx - 52, ry - 19, "cream1", outline="ochre")
        cv.ellipse(cx, cy - 1, rx - 62, ry - 23, "gold", outline="ochre")
        cv.ellipse(cx, cy - 1, rx - 30, ry - 11, None, outline="taupe")
        for k in range(60):                                               # inlaid dashes on the brass rim
            a_ = k * math.pi / 30
            if k % 2:
                cv.px(cx + math.cos(a_) * (rx - 2), cy - 1 + math.sin(a_) * (ry - 1), "umber")
                cv.px(cx + math.cos(a_) * (rx - 1), cy - 1 + math.sin(a_) * (ry - 0.5), "umber")
        for k in range(36):
            a = k * math.pi / 18
            x0, y0 = cx + math.cos(a) * (rx - 9), cy - 1 + math.sin(a) * (ry - 4)
            ln = 0.86 if k % 3 else 0.74
            cv.line([(x0, y0), (cx + math.cos(a) * (rx - 9) * ln, cy - 1 + math.sin(a) * (ry - 4) * ln)],
                    "maroon" if k % 9 == 0 else "taupe")
    sc.layer("floor", floor, depth=1.0)
    sc.info["perspective_floor"] = True
    sc.kind("floor tile", "tile inlay", "dais ring", "tick mark")
    sc.anchor("dais", (DAIS[0], DAIS[1]), 1.0)

    def columns(cv, t):
        for x in (47, 205):
            cv.rect(x, -48, 18, FLOOR_Y + 60, "grey1" if not moon else "slate3")
            for k in (3, 8, 13):
                cv.rect(x + k, -48, 1, FLOOR_Y + 56, "slate3" if not moon else "slate1")
            cv.rect(x + 15, -48, 3, FLOOR_Y + 60, "cream0" if x < 100 else "slate1")
            cv.rect(x, -48, 2, FLOOR_Y + 60, "slate1" if x < 100 else "cream0")
            cv.rect(x - 2, -48, 22, 146, "violet0" if not moon else "slate1")          # above the capital: dark, calm vault
            craft.cylinder(cv, x, 98, 18, FLOOR_Y - 94, "iron" if moon else "stone", light="right" if x < 100 else "left", base=3)
            cv.rect(x - 3, 94, 24, 5, "grey1")
            cv.rect(x - 4, FLOOR_Y + 4, 26, 9, "grey0")
            cv.rect(x - 4, FLOOR_Y + 4, 26, 1, "cream0")
            cv.rect(x - 6, FLOOR_Y + 13, 30, 4, "slate1")
    sc.layer("columns", columns, depth=0.85)
    sc.kind("column", "plinth")

    for i, (wx, wy) in enumerate(wins):
        dx = (wx - 135) * 0.5 + 34
        sc.shaft((wx + 4, FLOOR_Y - 40), (wx + dx, 322), 26, 70, "gold" if not moon else "blue1", 1.0, depth=0.8, seed=i)
        sc.light((wx + dx, 300), 54, "gold" if not moon else "blue1", 1.0, squash=0.32, depth=1.0, gate=lambda t: 0.3 * P("shafts", t) / 0.11)
        fn = sc.items[-1]["fn"]
        sc.items[-1]["fn"] = (lambda frame, t, s, fn=fn, i=i: _scaled(fn, frame, t, s, P("shafts", t) * (1 + 0.3 * math.sin(t * 0.9 + i * 2.1))))
    sc.particles("dust", (40, 200, 220, 150), 70, vel=(5.0, 7.0), life=5.0,
                 colors=("cream1", "gold") if not moon else ("cream1", "blue1"), sway=(5, 0.3), depth=0.9, twinkle=0.3)
    sc.particles("motes", (60, 230, 180, 110), 16, vel=(4.0, 5.0), life=6.0, size=2,
                 colors=("gold", "cream0") if not moon else ("blue1", "cream0"), sway=(6, 0.2), depth=1.1, twinkle=0.2)
    sc.secondary("dust in light shafts", "shaft shimmer")

    n_people = int(P("people"))
    spots = [(44, 396, 46, 1, "look_up"), (228, 404, 50, -1, "point")][:n_people]

    def people(cv, t):
        for i, (x, y, h, face, mode) in enumerate(spots):
            cv.ellipse(x, y, 9, 2, "slate1")
            props.human(cv, x, y, h, t, mode=mode if subject != "none" else "idle", look=i + 1, facing=face, phase=i * 0.37)
    if spots:
        sc.layer("people", people, depth=1.0, static=False, twos=True)
        sc.kind("person")
        sc.secondary("figure idle")
        sc.anchor("person", (spots[0][0], spots[0][1] - spots[0][2]), 1.0)
        for i, (x, y, h, face, mode) in enumerate(spots):
            sc.inside(f"person{i}", lambda t, x=x, y=y, h=h: (x - 10, y - h, x + 10, y), (-20, FLOOR_Y - 30, 290, 470))

    pivot = (135, 8)
    if subject == "pendulum":
        ts = float(P("time_scale"))
        sim = sims.pendulum(P("length_m"), P("g"), P("theta0_deg"), P("damping"), dur=sc.dur * ts + 2)
        sc.info["sim"] = "pendulum ODE (RK4)"
        if abs(ts - 1) > 1e-6:
            sc.time_scale_note = f"SPEED X{ts:g}"
        Lp = DAIS[1] - 26 - pivot[1]
        sc.size("pendulum length", P("length_m"), Lp, "main")
        sc.size("hall height", 12.6, Lp * 1.05, "main")
        gain = math.asin(min(0.95, P("swing_px") / Lp)) / math.radians(max(P("theta0_deg"), 0.1))

        def bob(t):
            a = sim.at(t * ts, "theta") * gain
            return pivot[0] + Lp * math.sin(a), pivot[1] + Lp * math.cos(a)
        sc.anchor("bob", bob)
        sc.anchor("pivot", pivot)
        sc.anchor("subject", bob)
        sc.value("angle_deg", lambda t: math.degrees(sim.at(t * ts, "theta")))
        sc.value("period_s", lambda t: sim.period)
        sc.value("swings", lambda t: sim.at(t * ts, "swings"))
        sc.value("elapsed_s", lambda t: t * ts)
        sc.value("g", lambda t: P("g"))
        k = 1
        while k * sim.period / ts < sc.dur:
            sc.event(k * sim.period / ts, "swing complete")
            k += 1

        def shadow(cv, t):
            bx, by = bob(t)
            cv.ellipse(bx + 5, DAIS[1] + 2, 11, 3, "slate2")
        sc.layer("bob_shadow", shadow, depth=1.0, static=False)

        def pend(cv, t):
            bx, by = bob(t)
            cv.line([pivot, (bx, by - 10)], "slate0", 1)
            cv.line([(pivot[0] + 1, pivot[1]), (bx + 1, by - 10)], "cream0", 1)
            craft.ball(cv, bx, by, 11, "brass", base=2)
            cv.poly([(bx - 2, by + 11), (bx + 2, by + 11), (bx, by + 17)], "ochre")
            cv.rect(bx - 2, by - 13, 5, 3, "umber")
        sc.layer("pendulum", pend, depth=1.0, static=False)     # camera-rate: the mechanism itself reads smooth
        sc.light("bob", 34, "gold", 1.0, gate=lambda t: P("lamp", t))
        sc.kind("pendulum bob", "wire", "bob shadow")
        sc.secondary("bob shadow travel")
        sc.subject(lambda t: (bob(t)[0] - 12, bob(t)[1] - 12, bob(t)[0] + 12, bob(t)[1] + 17))
        sc.inside("bob", lambda t: (bob(t)[0] - 11, bob(t)[1] - 11, bob(t)[0] + 11, bob(t)[1] + 17),
                  (DAIS[0] - DAIS[2], 40, DAIS[0] + DAIS[2], DAIS[1] + 4))
    elif subject == "globe":
        gc = (135, 316)

        def spin_at(t):
            n = max(1, int(t * 12))
            return sum(P("globe_spin", (i + 0.5) * t / n) for i in range(n)) * t / n if t > 0 else 0.0

        def globe(cv, t):
            cv.ellipse(gc[0] + 6, DAIS[1] + 2, 30, 6, "slate2")
            cv.rect(gc[0] - 2, gc[1] + 30, 5, 22, "umber")
            cv.poly([(gc[0] - 16, DAIS[1]), (gc[0] + 16, DAIS[1]), (gc[0] + 6, DAIS[1] - 8), (gc[0] - 6, DAIS[1] - 8)], "brown")
            cv.arc(gc[0], gc[1], 37, 37, 300, 110, "ochre", 2)
            props.sphere(cv, gc[0], gc[1], 32, spin=spin_at(t), seed=5, tilt=0.2)
        sc.layer("globe", globe, depth=1.0, static=False, twos=True)
        sc.light(gc, 60, "gold", 1.0, gate=lambda t: P("lamp", t))
        sc.anchor("subject", gc)
        sc.value("turns", lambda t: spin_at(t) / (2 * math.pi))
        sc.kind("globe", "globe stand")
        sc.secondary("globe turning")
        sc.subject((gc[0] - 34, gc[1] - 34, gc[0] + 34, gc[1] + 34))
        sc.inside("globe", lambda t: (gc[0] - 34, gc[1] - 34, gc[0] + 34, DAIS[1]), (30, 150, 240, DAIS[1] + 6))
    else:
        sc.anchor("subject", (DAIS[0], DAIS[1] - 20))
        sc.light((DAIS[0], DAIS[1] - 30), 60, "gold", 1.0, gate=lambda t: P("lamp", t))
        sc.subject((DAIS[0] - 60, DAIS[1] - 40, DAIS[0] + 60, DAIS[1] + 20))

    def near(cv, t):
        for x, flip in ((-20, False), (248, True)):
            cv.rect(x, -48, 42, 580, "navy")
            cv.rect(x + (0 if flip else 39), -48, 3, 580, "slate2")
            cv.rect(x + (3 if flip else 36), -48, 1, 580, "ochre")
            cv.rect(x - 4, 452, 50, 80, "ink")
            cv.rect(x - 4, 452, 50, 2, "slate2")
    sc.layer("near_columns", near, depth=1.3)
    sc.calm_y = 92
    sc.lights(key="dusk light through three tall windows in the back wall" if not moon else "Earthlight through the ports in the back wall",
              rim="warm lamp glow on the subject from above",
              practicals=["wall lamps on the pilasters", "window shafts with pools on the floor"])
    sc.kind("near column")
    sc.vignette(0.12, "indigo")


def _scaled(fn, frame, t, sc, k):
    """Run an additive light fx at strength k (the fx itself was built at strength 1)."""
    if k <= 0:
        return
    before = frame.copy()
    fn(frame, t, sc)
    frame[:] = before + (frame - before) * k
