"""Pendulum lab: the cutaway_machine workshop and clock, extended for the pendulum-clock film. Three modes:
single (one clock; optional true-scale swing bracket, drift bar and year counter), pair (a second, narrow pendulum
hangs beside the wide one in the same case, same length, released together) and twin (two smaller clocks, PARIS and
CAYENNE, with a lag bar under the second). The room, lamp, window and clock case come from cutaway_machine."""
import math

from archetypes import cutaway_machine as cm
from psl import craft, props, sims
from psl.ease import EASES

NAME = "bk_pendulum_lab"
DOC = ("Pendulum lab: the night workshop of cutaway_machine with a pendulum clock cut open. mode single (true-scale "
       "swing bracket of bracket_mm, a drift bar filling to drift_s of drift_max_s, a year counter value), pair (a wide "
       "and a narrow pendulum of one length in step) or twin (two smaller clocks side by side, PARIS and CAYENNE, the "
       "second one lagging, with a lag bar). Drawn at 118 px per metre (twin: 0.75 of that, its own plane).")
PARAMS = dict(cm.PARAMS)
PARAMS.update({
    "mode": ("single", "single, pair or twin"),
    "swing_mm": (0.0, "single: true swing amplitude of the bob in mm (animatable); 0 draws the clock's usual 11.5 degrees"),
    "bracket_mm": (0.0, "single: draw a bracket at +-this many mm on the swing arc and declare it as a size; 0 is off"),
    "drift_s": (0.0, "single: seconds a day the drift bar shows (animatable)"),
    "drift_max_s": (60.0, "single: seconds a day for a full drift bar; 0 hides the bar"),
    "year": (0.0, "single: year value the counter shows (animatable); read it with value 'year'"),
    "narrow_deg": (3.0, "pair: swing angle of the narrow pendulum in degrees; the wide one swings 11.5"),
    "lag_s": (0.0, "twin: seconds the second clock lags, shown as a bar (animatable)"),
    "lag_max_s": (148.0, "twin: seconds for a full lag bar"),
    "lag_view": (0.025, "twin: the second pendulum's period is longer by this fraction, exaggerated so the lag can be seen"),
})
CAMERAS = dict(cm.CAMERAS)
CAMERAS["bracket_zoom"] = [{"f0": 0, "f1": 1, "from": {"anchor": "bracket", "zoom": 1.6}, "to": {"anchor": "bracket", "zoom": 1.7}, "ease": "inout"}]
CAMERAS["twin_wide"] = [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 10, "zoom": 1.0}, "to": {"x": 0, "y": 22, "zoom": 1.1}, "ease": "inout"}]
ANCHORS = ["subject", "bob", "bob0", "bracket", "escapement", "hands", "drift_end", "paris", "cayenne", "lag_end", "lamp", "window"]
VALUES = ["ticks", "period_s", "angle_deg", "elapsed_s", "year", "drift_s", "lag_s"]
PPM = cm.PPM
TW = 0.75                      # twin clocks: scale against the single clock


def build(sc):
    clock = cm._clock
    cm._clock = lambda s, ts, cx: _single(s, ts, cx) if s.P("mode") != "twin" else _twin(s, ts)
    try:
        cm.build(sc)
    finally:
        cm._clock = clock


def _bar(cv, x, y, w, frac, h=5):
    cv.rect(x - 2, y - 2, w + 4, h + 4, "soot")
    cv.rect(x - 1, y - 1, w + 2, h + 2, "violet0")
    n = int(round(w * max(0.0, min(1.0, frac))))
    if n > 0:
        cv.rect(x, y, n, h, "gold")
        cv.rect(x, y, n, 1, "cream1")


def _single(sc, ts, cx):
    P = sc.P
    mode = P("mode")
    sim = sims.pendulum(P("length_m"), P("g"), P("theta0_deg"), dur=sc.dur * ts + 2)
    sc.info["sim"] = "pendulum ODE (RK4) driving the escapement"
    base, top = 424, 196
    case = (cx - 40, top, 80, base - top)
    pivot = (cx, top + 78)
    Lm = float(P("length_m"))
    Lp = max(60.0, min(128.0, Lm * PPM))
    th0 = math.radians(max(P("theta0_deg"), 0.1))
    sc.size("pendulum length", Lm, Lp, "main")
    sc.size("clock case height", (base - top) / PPM, base - top, "main")
    bmm = float(P("bracket_mm"))
    if bmm > 0:
        sc.size("swing bracket", bmm / 1000.0, bmm / 1000.0 * PPM, "main")

    def amp(t):                                        # display amplitude in radians
        s_mm = P("swing_mm", t)
        return math.radians(11.5) if s_mm <= 0 else s_mm / 1000.0 / Lm

    def theta(t):
        return sim.at(t * ts, "theta") / th0 * amp(t)

    def theta2(t):
        return sim.at(t * ts, "theta") / th0 * math.radians(P("narrow_deg"))

    def swing(piv, a_, ln):
        return piv[0] + ln * math.sin(a_), piv[1] + ln * math.cos(a_)

    def bob(t):
        return swing(pivot, theta(t), Lp)
    piv2 = (cx + 30, pivot[1])

    def ticks(t):
        return math.floor(sim.at(t * ts, "swings") * 2 + (1 if sim.at(t * ts, "theta") < 0 else 0) + 1e-6)
    sc.anchor("bob", bob)
    sc.anchor("bob0", (pivot[0], pivot[1] + Lp))
    sc.anchor("bracket", (pivot[0], pivot[1] + Lp + 10))
    sc.anchor("subject", (cx, top + 112))
    sc.anchor("escapement", (cx, top + 70))
    sc.anchor("hands", (cx, top + 32))
    sc.anchor("drift_end", lambda t: (cx - 30 + 60 * min(1.0, P("drift_s", t) / max(P("drift_max_s"), 1e-6)), pivot[1] + Lp - 30))
    sc.value("ticks", ticks)
    sc.value("period_s", lambda t: sim.period)
    sc.value("angle_deg", lambda t: math.degrees(sim.at(t * ts, "theta")))
    sc.value("elapsed_s", lambda t: t * ts)
    sc.value("year", lambda t: round(P("year", t)))
    sc.value("drift_s", lambda t: P("drift_s", t))
    k = 1
    while k * sim.period / 2 / ts < sc.dur:
        sc.event(k * sim.period / 2 / ts, "tick")
        k += 1

    def body(cv, t):
        x, y, w, h = case
        craft.contact(cv, x - 12, base, w + 30, "wood", depth=3)
        craft.box(cv, x - 5, y, w + 10, h, "wood", light="left", base=2)
        cv.rect(x, y + 4, w, h - 14, "violet1")
        for yy in range(y + 68, y + h - 12, 8):
            cv.rect(x, yy, w, 1, "violet0")
        cv.rect(x, y + 4, 3, h - 14, "indigo")
        cv.rect(x + w - 2, y + 4, 2, h - 14, "violet1")
        craft.box(cv, x - 9, y - 6, w + 18, 7, "wood", light="left", base=3)
        cv.poly([(x - 9, y - 6), (x + w + 9, y - 6), (cx, y - 24)], craft.level("wood", 2))
        cv.line([(x - 9, y - 6), (cx, y - 24)], craft.level("wood", 4))
        cv.line([(cx, y - 24), (x + w + 9, y - 6)], craft.level("wood", 0))
        cv.rect(x - 4, y + 62, w + 8, 3, craft.level("wood", 3))
        craft.box(cv, x - 9, base - 10, w + 18, 10, "wood", light="left", base=2)
        cv.rect(x, y + 4, w, 2, "indigo")
    sc.layer("clock_case", body, depth=1.0)
    half = sim.period / 2 / ts

    def since_tick(t):
        return (t - half * 0.5) % half if half > 0 else 1.0

    def works(cv, t):
        n = ticks(t)
        u = min(1.0, since_tick(t) / 0.22)
        tick_ang = (n - 1 + EASES["settle"](u)) * (2 * math.pi / 30)
        a = theta(t)
        dx, dy = cx, top + 32
        craft.ball(cv, dx, dy, 26, "brass", base=1, spec=False)
        cv.ellipse(dx, dy, 22, 22, "cream0")
        cv.ellipse(dx, dy, 22, 22, None, outline="tan")
        cv.arc(dx, dy, 21, 21, 20, 160, "taupe")
        for kk in range(12):
            h = kk * math.pi / 6
            cv.rect(dx + math.sin(h) * 18 - 1, dy - math.cos(h) * 18 - 1, 2, 2, "umber" if kk % 3 == 0 else "taupe")
        cv.ellipse(dx - 9, dy + 8, 8, 8, "violet0", outline="umber")
        props.gear(cv, dx - 11, dy + 6, 4, -tick_ang * 0.5, 6, "gold", "umber", "ochre")
        props.gear(cv, dx - 6, dy + 11, 3, tick_ang * 0.9, 5, "ochre", "umber", "brown")
        m = n * (2 * math.pi / 60)
        cv.line([(dx, dy), (dx + math.sin(m / 12 + 1.0) * 11, dy - math.cos(m / 12 + 1.0) * 11)], "soot", 2)
        cv.line([(dx, dy), (dx + math.sin(m) * 18, dy - math.cos(m) * 18)], "red", 1)
        cv.rect(dx - 1, dy - 1, 3, 3, "umber")
        ex, ey = cx, top + 78
        props.gear(cv, ex, ey + 13, 11, tick_ang, 15, "gold", "umber", "ochre")
        cv.ellipse(ex - 3, ey + 10, 3, 3, "cream0")
        rock = a * 1.1
        for s_ in (-1, 1):
            px_, py_ = ex + s_ * 14 * math.cos(rock), ey + s_ * 14 * math.sin(rock)
            cv.line([(ex, ey), (px_, py_)], "blue1", 2)
            cv.line([(px_, py_), (px_ - s_ * 2, py_ + 6)], "blue1", 2)
        cv.rect(ex - 1, ey - 1, 3, 3, "cream1")
        if since_tick(t) < 0.13:
            sx_ = ex + (12 if n % 2 else -12)
            for dx_, dy_ in ((0, -4), (3, -2), (-3, -2), (0, 3)):
                cv.rect(sx_ + dx_, ey + 2 + dy_, 2, 2, "cream1")
        props.gear(cv, ex + 24, ey + 26, 8, -tick_ang * 0.6, 10, "ochre", "umber", "brown")
        props.gear(cv, ex - 25, ey + 28, 9, -tick_ang * 0.45, 10, "gold", "umber", "ochre")
        wy = top + 132 + (n % 240) * 0.1
        cv.line([(ex + 24, ey + 28), (ex + 24, wy)], "grey1")
        craft.cylinder(cv, ex + 20, wy, 9, 20, "iron", light="left")
        pendulums = [(pivot, bob(t))]
        if mode == "pair":
            pendulums.append((piv2, swing(piv2, theta2(t), Lp)))
        for pv, (bx, by) in pendulums:
            cv.line([pv, (bx, by)], "ochre", 2)
            cv.line([(pv[0] + 1, pv[1]), (bx + 1, by)], "umber", 1)
            craft.ball(cv, bx, by, 10, "brass", base=2)
        if mode == "pair":
            cv.rect(piv2[0] - 2, piv2[1] - 2, 4, 4, "cream1")
    sc.layer("clock_works", works, depth=1.0, static=False)

    def referents(cv, t):                             # bracket on the swing arc and the drift bar, drawn in the clock's plane
        y0 = pivot[1] + Lp
        s_mm = P("swing_mm", t)
        if bmm > 0 and s_mm > 0:                      # two ticks at the bob's height, at the extremes of the swing
            if s_mm > 50.5:                           # the +-50 mm marks stay as dim ghosts while the swing grows
                for sgn in (-1, 1):
                    cv.rect(cx + sgn * 50 / 1000.0 * PPM - 0.5, y0 - 8, 1, 16, "taupe")
            w = s_mm / 1000.0 * PPM
            for sgn in (-1, 1):
                cv.rect(cx + sgn * w - 0.5, y0 - 9, 1, 18, "cream1")
        if P("drift_max_s") > 0 and P("drift_s", t) > 0:
            _bar(cv, cx - 30, y0 - 30, 60, P("drift_s", t) / P("drift_max_s"))
    if bmm > 0 or P("drift_max_s") > 0:
        sc.layer("referents", referents, depth=1.0, static=False)
    sc.light("bob", 30, "gold", 0.5)
    sc.light((cx, top + 84), 30, "cream1", 1.0, gate=lambda t: 0.5 * max(0.0, 1 - since_tick(t) / 0.18))
    sc.light((cx, top + 60), 95, "gold", 0.34)
    sc.kind("clock case", "cornice", "dial", "clock hand", "escape wheel", "anchor", "gear", "weight", "pendulum bob",
            "swing bracket", "drift bar")
    sc.secondary("gear train", "weight creeping down")
    stop = top - 24
    sc.subject(lambda t: (cx - 46, stop, cx + 46, base),
               parts=lambda t: [(cx - 28, top + 4, cx + 28, top + 60), (cx - 36, top + 66, cx + 36, top + 118),
                                (cx - 34, top + 118, cx + 34, pivot[1] + Lp + 40)])
    sc.inside("clock", lambda t: (cx - 50, top - 24, cx + 50, base), (20, 98, 260, base + 1))
    sc.inside("bob", lambda t: (bob(t)[0] - 10, bob(t)[1] - 10, bob(t)[0] + 10, bob(t)[1] + 10),
              (case[0], case[1], case[0] + case[2], case[1] + case[3] - 8))


def _mini(cv, cx, top, base, k, a_pend, Lp, n, hand):
    """One small clock: the same case, dial, escape wheel and brass bob as the large one, drawn at scale k."""
    w, h = 80 * k, base - top
    x = cx - w / 2
    craft.contact(cv, x - 6, base, w + 16, "wood", depth=3)
    craft.box(cv, x - 3, top, w + 6, h, "wood", light="left", base=2)
    cv.rect(x, top + 3, w, h - 8, "violet1")
    cv.rect(x, top + 3, 2, h - 8, "indigo")
    craft.box(cv, x - 5, top - 4, w + 10, 5, "wood", light="left", base=3)
    cv.poly([(x - 5, top - 4), (x + w + 5, top - 4), (cx, top - 15)], craft.level("wood", 2))
    craft.box(cv, x - 5, base - 6, w + 10, 6, "wood", light="left", base=2)
    dy = top + 32 * k
    craft.ball(cv, cx, dy, 26 * k, "brass", base=1, spec=False)
    cv.ellipse(cx, dy, 22 * k, 22 * k, "cream0")
    m = hand * (2 * math.pi / 60)
    cv.line([(cx, dy), (cx + math.sin(m / 12 + 1.0) * 11 * k, dy - math.cos(m / 12 + 1.0) * 11 * k)], "soot", 1)
    cv.line([(cx, dy), (cx + math.sin(m) * 17 * k, dy - math.cos(m) * 17 * k)], "red", 1)
    pv = (cx, top + 78 * k)
    props.gear(cv, cx, pv[1] + 13 * k, 11 * k, n * 2 * math.pi / 30, 15, "gold", "umber", "ochre")
    bx, by = pv[0] + Lp * math.sin(a_pend), pv[1] + Lp * math.cos(a_pend)
    cv.line([pv, (bx, by)], "ochre", 2)
    craft.ball(cv, bx, by, 10 * k, "brass", base=2)


def _twin(sc, ts):
    P = sc.P
    sim = sims.pendulum(P("length_m"), P("g"), P("theta0_deg"), dur=sc.dur * ts + 2)
    sc.info["sim"] = "pendulum ODE (RK4); the second clock runs slow by lag_view (exaggerated)"
    th0 = math.radians(max(P("theta0_deg"), 0.1))
    k = TW
    base = 404
    top = base - 228 * k
    ppm = PPM * k
    Lm = float(P("length_m"))
    Lp = Lm * ppm
    xs = {"paris": 62, "cayenne": 142}
    sc.size("pendulum length", Lm, Lp, "twin")
    sc.size("clock case height", (base - top) / ppm, base - top, "twin")
    lagf = 1.0 + float(P("lag_view"))
    amp = math.radians(11.5)

    def a_of(name, t):
        tt = t * ts / (lagf if name == "cayenne" else 1.0)
        return sim.at(tt, "theta") / th0 * amp

    def ticks(name, t):
        tt = t * ts / (lagf if name == "cayenne" else 1.0)
        return math.floor(sim.at(tt, "swings") * 2 + (1 if sim.at(tt, "theta") < 0 else 0) + 1e-6)
    for nm, x in xs.items():
        sc.anchor(nm, (x, top - 20))
        sc.anchor(nm + "_bob", (lambda nm_, x_: (lambda t: (x_ + Lp * math.sin(a_of(nm_, t)), top + 78 * k + Lp * math.cos(a_of(nm_, t)))))(nm, x))
    sc.anchor("subject", (135, top + 60))
    sc.anchor("hands", (xs["cayenne"], top + 32 * k))
    sc.anchor("escapement", (xs["cayenne"], top + 78 * k))
    sc.anchor("bob", lambda t: (xs["cayenne"] + Lp * math.sin(a_of("cayenne", t)), top + 78 * k + Lp * math.cos(a_of("cayenne", t))))
    bar_y = top + 78 * k + Lp + 24
    sc.anchor("lag_end", lambda t: (xs["cayenne"] - 24 + 48 * min(1.0, P("lag_s", t) / max(P("lag_max_s"), 1e-6)), bar_y))
    sc.value("ticks", lambda t: ticks("cayenne", t))
    sc.value("period_s", lambda t: sim.period)
    sc.value("angle_deg", lambda t: math.degrees(sim.at(t * ts, "theta")))
    sc.value("elapsed_s", lambda t: t * ts)
    sc.value("year", lambda t: round(P("year", t)))
    sc.value("drift_s", lambda t: P("drift_s", t))
    sc.value("lag_s", lambda t: P("lag_s", t))
    half = sim.period / 2 / ts
    kk = 1
    while kk * half < sc.dur:
        sc.event(kk * half, "tick")
        kk += 1

    def clocks(cv, t):
        for nm, x in xs.items():
            _mini(cv, x, top, base, k, a_of(nm, t), Lp, ticks(nm, t), ticks(nm, t) / (1.0 if nm == "paris" else 1.0))
        _bar(cv, xs["cayenne"] - 24, bar_y, 48, P("lag_s", t) / max(P("lag_max_s"), 1e-6))
    sc.layer("twin_clocks", clocks, depth=1.0, static=False)
    sc.light((xs["paris"], top + 40), 70, "gold", 0.34)
    sc.light((xs["cayenne"], top + 40), 70, "gold", 0.34)
    sc.light("cayenne_bob", 22, "gold", 0.5)
    sc.kind("clock case", "cornice", "dial", "clock hand", "escape wheel", "pendulum bob", "lag bar")
    sc.secondary("two pendulums drifting out of step", "gear train")
    sc.subject(lambda t: (xs["paris"] - 32, top - 15, xs["cayenne"] + 32, base),
               parts=lambda t: [(xs["paris"] - 28, top + 4, xs["paris"] + 28, base - 4), (xs["cayenne"] - 28, top + 4, xs["cayenne"] + 28, base - 4)])
    sc.inside("clocks", lambda t: (xs["paris"] - 34, top - 16, xs["cayenne"] + 34, base), (20, 98, 260, base + 1))
