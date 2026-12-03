"""bk_friction: friction switched off for 10 seconds, six modes of one thought experiment."""
import math

import numpy as np

from psl import props

NAME = "bk_friction"
DOC = ("Friction switched off (thought experiment). Modes: globe (Earth at true scale turning in space, a magnifier "
       "callout with its own scale bar shows a person and the ground sharing one arrow), floor (a polished hall floor seen from the side, a person "
       "stands, the first step slips and a push becomes a constant-speed glide with one trail mark per second), hill "
       "(a generic car parked on a street drawn at the true slope angle, houses stepping up the hill; with friction "
       "off it slides down under gravity with air drag, the camera follows), bolt (a bolt and nut in cutaway on a "
       "workbench with the thread incline beside it; the nut turns when hold falls), knot (macro of an overhand knot "
       "in two strands with fibers and tension arrows), sand (a cone of grains at its repose angle slumps flat as "
       "flat rises), race (top-down split screen: two identical cars at the same speed, left brakes with friction "
       "and stops at the stop distance, right keeps its speed and leaves the frame).")
PARAMS = {
    "mode": ("hill", "globe, floor, hill, bolt, knot, sand, race"),
    "run": (-1.0, "model seconds since friction switched off, 0..10 (animatable); -1 runs 0..10 over the scene"),
    "slope_pct": (35.0, "hill: street grade in percent; the street is drawn at atan(grade)"),
    "cd": (0.3, "hill: drag coefficient"),
    "area_m2": (2.2, "hill: frontal area"),
    "mass_kg": (1500.0, "hill: car mass"),
    "rho": (1.2, "hill: air density"),
    "g": (9.80665, "gravity m/s^2"),
    "ppm": (18.0, "hill: pixels per metre along the street (the car is 4.2 m long)"),
    "push_ms": (1.5, "floor: glide speed after the push"),
    "push_at": (1.0, "floor: model second of the push; before it the person stands"),
    "v0_kmh": (100.0, "race: both cars' starting speed"),
    "mu": (0.7, "race: tire friction of the left car"),
    "race_m": (57.0, "race: metres of road from the start line to the top of the frame"),
    "hold": (1.0, "bolt: 1 friction holds the nut, 0 the nut turns down the thread (animatable)"),
    "flat": (0.0, "sand: 0 cone at the repose angle, 1 spread flat (animatable)"),
    "repose_deg": (33.0, "sand: repose angle of the cone"),
    "tension": (0.6, "knot: pull on both strands 0..1, drives arrows and fiber squeeze (animatable)"),
    "lamp": (0.8, "warm practical light strength (animatable)"),
    "tod": ("day", "hill and sand sky: day or dusk"),
    "far": (False, "floor: wide still shot, the person is small and glides across the frame"),
    "follow": (True, "hill: the camera follows the car (the street scrolls); false keeps the street still and the car slides across"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -2, "zoom": 1.12}, "ease": "inout"}],
    "push_in": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"anchor": "subject", "zoom": 1.45}, "ease": "inout"}],
    "pan": [{"f0": 0, "f1": 1, "from": {"x": -24, "y": 4, "zoom": 1.1}, "to": {"x": 24, "y": 4, "zoom": 1.1}, "ease": "inout"}],
    "hold_drift": [{"f0": 0, "f1": 1, "from": {"x": -3, "y": 2, "zoom": 1.04}, "to": {"x": 3, "y": -2, "zoom": 1.06}, "ease": "linear"}],
    "pull_back": [{"f0": 0, "f1": 1, "from": {"anchor": "subject", "zoom": 1.5}, "to": {"x": 0, "y": 0, "zoom": 1.0}, "ease": "inout"}],
}
ANCHORS = ["subject", "car", "person", "nut", "incline", "knot", "cone", "cone_top", "angle", "car_l", "car_r",
           "stop_line", "lane_l", "lane_r", "trail"]
VALUES = ["elapsed_s", "speed_kmh", "speed_kmh_floor10", "dist_m", "glide_m", "dist_l_m", "dist_r_m", "speed_l_kmh",
          "speed_r_kmh", "angle_deg"]


# ---------------- simulations (same equations as the film's model.py) ----------------
def slope_table(sin_t, g, cd, area, mass, rho, dt=0.005, t_end=11.0):
    """Car released from rest on a frictionless slope with quadratic air drag. Returns t, v, x arrays."""
    n = int(round(t_end / dt)) + 1
    v = np.zeros(n)
    x = np.zeros(n)
    k = 0.5 * rho * cd * area / mass
    for i in range(1, n):
        a = g * sin_t - k * v[i - 1] ** 2
        v[i] = v[i - 1] + a * dt
        x[i] = x[i - 1] + v[i] * dt
    return np.linspace(0, t_end, n), v, x


def brake(v0, mu, g, t):
    """Distance and speed of a car braking at mu*g from v0 (m/s)."""
    a = mu * g
    ts = v0 / a
    tt = min(max(t, 0.0), ts)
    return v0 * tt - 0.5 * a * tt * tt, max(0.0, v0 - a * tt)


# ---------------- sprites ----------------
CAR_BODY, CAR_LIT, CAR_DARK = "orange", "gold", "rust"


def car_side(cv, x, y, ang, L=28, spin=0.0, body=CAR_BODY):
    """Generic hatchback seen from the side, rear wheel contact at (x, y), nose toward -x along angle ang (rad,
    positive means the road rises to the right). No badge, no plate."""
    ca, sa = math.cos(ang), math.sin(ang)

    def P(u, v):                                   # u along the road toward the nose (left), v up from the road
        return (x - u * ca - v * sa, y + u * sa - v * ca)
    h = L * 0.42
    body_pts = [P(-1, 3), P(L + 1, 3), P(L + 1, h * 0.55), P(L * 0.78, h * 0.62), P(L * 0.62, h), P(L * 0.2, h),
                P(-1, h * 0.6)]
    cv.poly([P(-3, 0), P(L + 3, 0), P(L + 3, -3), P(-3, -3)], "soot")   # contact shadow on the road
    cv.poly(body_pts, body, outline="ink")
    cv.poly([P(L * 0.6, h * 0.66), P(L * 0.66, h * 0.92), P(L * 0.45, h * 0.92), P(L * 0.45, h * 0.66)], "blue1")
    cv.poly([P(L * 0.4, h * 0.66), P(L * 0.4, h * 0.92), P(L * 0.24, h * 0.92), P(L * 0.18, h * 0.66)], "blue1")
    cv.line([P(0, h * 0.58), P(L, h * 0.58)], CAR_LIT)
    hx, hy = P(L + 0.5, h * 0.4)
    cv.rect(hx - 1, hy - 1, 2, 2, "cream1")       # headlamp
    tx, ty = P(-0.5, h * 0.42)
    cv.rect(tx - 1, ty - 1, 2, 2, "red")          # tail lamp
    for u in (L * 0.18, L * 0.8):
        wx, wy = P(u, 3)
        cv.ellipse(wx, wy, 4, 4, "soot", outline="ink")
        cv.ellipse(wx, wy, 2, 2, "grey2")
        a = spin + u
        cv.px(wx + round(2 * math.cos(a)), wy + round(2 * math.sin(a)), "ink")


def car_top(cv0, cx, cy, body=CAR_BODY, brake_on=False, L=28):
    """Generic car from above, nose up, 14 px wide and L px long (drawn on a 28 px grid, scaled lengthwise)."""
    k = L / 28.0

    class _Scaled:
        def rect(self, x, y, w, h, c):
            cv0.rect(x, cy + (y - cy) * k, w, max(1, h * k), c)
    cv = _Scaled()
    cv.rect(cx - 7, cy - 14, 14, 28, body)
    cv.rect(cx - 7, cy - 14, 14, 1, "ink")
    cv.rect(cx - 7, cy + 13, 14, 1, "ink")
    cv.rect(cx - 7, cy - 14, 1, 28, "ink")
    cv.rect(cx + 6, cy - 14, 1, 28, "ink")
    cv.rect(cx - 5, cy - 8, 10, 5, "blue1")       # windscreen
    cv.rect(cx - 5, cy + 6, 10, 3, "blue0")       # rear window
    cv.rect(cx - 5, cy - 3, 10, 9, CAR_LIT if body == CAR_BODY else "cream0")
    cv.rect(cx - 6, cy - 14, 3, 2, "cream1")
    cv.rect(cx + 3, cy - 14, 3, 2, "cream1")
    tail = "red" if brake_on else "maroon"
    cv.rect(cx - 6, cy + 12, 3, 2, tail)
    cv.rect(cx + 3, cy + 12, 3, 2, tail)
    for dx in (-8, 7):
        for dy in (-10, 7):
            cv.rect(cx + dx, cy + dy, 1, 4, "ink")


def _sky(cv, tod, y1):
    props.sky(cv, tod, -48, y1)


# ---------------- build ----------------
def build(sc):
    sc.calm_y = 104
    P = sc.P
    mode = P("mode")

    def run(t):
        r = float(P("run", t))
        if r < 0:
            return min(10.0, max(0.0, t / max(sc.dur, 0.1) * 10.0))
        return max(0.0, min(11.0, r))
    sc.value("elapsed_s", run)
    {"globe": _globe, "floor": _floor, "hill": _hill, "bolt": _bolt, "knot": _knot, "sand": _sand, "race": _race}[mode](sc, run)
    sc.info["sim"] = f"bk_friction {mode}: friction-free mechanics, same equations as model.py"


def _floor(sc, run):
    P = sc.P
    far = bool(P("far"))
    HP = 28 if far else 200                         # person height in px: the wide shot fits the whole 15 m
    ppm = HP / 1.7                                  # person 1.7 m tall
    vpush = float(P("push_ms"))
    t_push = float(P("push_at"))
    FLOOR = 380 if far else 430
    X0 = 12                                         # wide shot: where the push happens
    sc.lights(key="tall windows on the back wall", rim="cool window light on the person's back",
              practicals=["warm hanging lamp over the hall"])

    def glide(t):                                   # metres glided since the push, constant speed
        return max(0.0, run(t) - t_push) * vpush
    sc.value("glide_m", glide)

    def scroll(t):                                  # px the world has moved under a camera locked on the person
        return 0.0 if far else glide(t) * ppm

    def pxp(t):                                     # person x on screen
        return X0 + glide(t) * ppm if far else 112

    def wall(cv, t):
        off = -(scroll(t) * 0.15) % 90
        cv.rect(-48, -48, cv.w, FLOOR + 48 - 60, "taupe")
        cv.rect(-48, FLOOR - 64, cv.w, 4, "umber")
        for k in range(-1, 6):
            x = int(-48 + k * 90 + off)
            cv.rect(x + 14, 116, 52, 178, "blue0")
            cv.rect(x + 20, 122, 40, 166, "sky")
            cv.rect(x + 36, 122, 8, 166, "umber")
            cv.rect(x + 20, 200, 40, 2, "umber")
            cv.rect(x + 16, 290, 48, 4, "grey1")
            cv.rect(x - 2, 110, 12, FLOOR - 170, "brown")
            cv.rect(x + 70, 150, 16, 22, "umber")
            cv.rect(x + 73, 153, 10, 8, "sky")
            cv.rect(x + 73, 161, 10, 8, "green1")
            cv.rect(x + 76, 158, 4, 4, "gold")
            cv.rect(x + 68, 230, 20, 28, "brown")
            cv.rect(x + 71, 233, 14, 22, "rose")
            cv.rect(x + 74, 240, 8, 10, "maroon")
        for y in range(104, FLOOR - 130, 24):            # wide panel bands (thin lines shimmer under a moving camera)
            cv.rect(-48, y, cv.w, 6, "mauve")
        for y in range(FLOOR - 128, FLOOR - 66, 8):      # horizontal wainscot boards
            cv.rect(-48, y, cv.w, 2, "brown" if (y // 8) % 2 else "umber")
    def wall_far(cv, t):                            # the long hall at the person's scale: doors 2.1 m, windows 2 m
        cv.rect(-48, -48, cv.w, FLOOR + 48, "taupe")
        for y in range(120, FLOOR - 60, 22):
            cv.rect(-48, y, cv.w, 6, "mauve")
        for k in range(-1, 9):
            x = int(-30 + k * 41)                    # 2.5 m bays
            if k % 3 == 1:
                cv.rect(x, FLOOR - 35, 18, 35, "brown")
                cv.rect(x + 2, FLOOR - 33, 14, 33, "umber")
                cv.rect(x + 13, FLOOR - 18, 2, 2, "gold")
            else:
                cv.rect(x, FLOOR - 60, 24, 34, "umber")
                cv.rect(x + 2, FLOOR - 58, 20, 30, "sky")
                cv.rect(x + 11, FLOOR - 58, 2, 30, "umber")
            cv.rect(x + 30, 120, 6, FLOOR - 120, "brown")
        cv.rect(-48, FLOOR - 6, cv.w, 6, "umber")
    if far:
        wall = wall_far
    sc.layer("wall", wall, depth=0.4, static=False)

    def floor(cv, t):
        off = -scroll(t) % 32
        if not far:
            cv.rect(-48, FLOOR - 60, cv.w, 60, "salmon")
        cv.rect(-48, FLOOR, cv.w, 140, "tan")
        for k in range(-2, 14):
            x = int(-48 + k * 32 + off)
            cv.line([(x, FLOOR), (x - 40, 530)], "ochre")
        for y in (FLOOR + 14, FLOOR + 36, FLOOR + 66, FLOOR + 104):
            cv.rect(-48, y, cv.w, 1, "ochre")
        for y in range(FLOOR + 4, FLOOR + 110, 6):
            cv.rect(-48, y, cv.w, 1, "brown" if (y // 6) % 2 else "tan")
        cv.rect(-48, FLOOR, cv.w, 2, "cream0")      # polished edge
    sc.layer("floor", floor, depth=1.0, static=False)

    def trail(cv, t):                               # one mark per model second of glide, equal spacing
        g = glide(t)
        px = pxp(t)
        if far:                                     # tape cross at the push, ticks every 5 m, the 15 m line
            cv.rect(X0 - 6, FLOOR + 8, 13, 3, "cream1")
            cv.rect(X0 - 1, FLOOR + 3, 3, 13, "cream1")
            for m in (5, 10):
                cv.rect(int(X0 + m * ppm) - 1, FLOOR + 4, 3, 8, "cream0")
            cv.rect(int(X0 + 15 * ppm) - 2, FLOOR + 2, 4, 40, "amber")
        for s in range(0, 21):
            d = s * 0.5 * vpush
            if d > g + 1e-6:
                break
            x = px - (g - d) * ppm
            cv.rect(int(x) - 1, FLOOR + 6, 3, 8, "amber")
            cv.rect(int(x) - 1, FLOOR + 6, 3, 1, "gold")
        if g > 0:
            cv.line([(px - g * ppm, FLOOR + 3), (px, FLOOR + 3)], "cream1")
    sc.layer("trail", trail, depth=1.0, static=False)

    def person(cv, t):
        r = run(t)
        if r < 0.5:
            mode = "idle"                           # standing is fine
        elif r < t_push:
            mode = "walk"                           # steps that slip in place: no grip, no progress
        else:
            mode = "idle"
        lean = 0
        x = pxp(t)
        cv.ellipse(int(x) + 4, FLOOR + 2, int(HP * 0.24), max(2, int(HP * 0.025)), "brown")   # cast shadow
        props.human(cv, int(x), FLOOR, HP, t, mode=mode, look=1, facing=1, phase=0.3)
        if r >= t_push:                             # speed lines behind the glider
            k_ = HP / 200.0
            for dy in (-150, -110, -70, -30):
                cv.line([(x - 46 * k_, FLOOR + dy * k_), (x - 28 * k_, FLOOR + dy * k_)], "cream1", 2)
        return lean
    sc.layer("person", person, depth=1.0, static=False, twos=True)
    sc.anchor("person", lambda t: (pxp(t), FLOOR - HP * 0.55))
    sc.anchor("trail", lambda t: (pxp(t) - 22, FLOOR + 10))
    sc.anchor("mark15", (X0 + 15 * ppm, FLOOR + 2))
    sc.anchor("subject", lambda t: (pxp(t), FLOOR - HP * 0.5))
    sc.light((140, 116), 70, "gold", 0.7, flicker=0.0, gate=lambda t: P("lamp", t))
    sc.particles("dust", (0, 120, 270, 260), 24, vel=(-4, -2), life=6, colors=("cream1", "gold"), sway=(3, 0.3), depth=0.8, twinkle=0.0)

    def fore(cv, t):
        off = -(scroll(t) * 1.3) % 150
        for k in range(-1, 4):
            x = int(-48 + k * 150 + off)
            cv.rect(x, 450, 50, 80, "umber")
            cv.rect(x, 450, 50, 3, "ochre")
            cv.rect(x + 44, 450, 6, 80, "brown")
    def rail(cv, t):                                # a near banister along the bottom of the frame
        off = -(scroll(t) * 1.3) % 24
        cv.rect(-48, 440, cv.w, 8, "brown")
        cv.rect(-48, 440, cv.w, 2, "ochre")
        for k in range(-2, 16):
            cv.rect(int(-48 + k * 24 + off), 448, 10, 90, "umber")
    sc.layer("rail", rail, depth=1.3, static=False)
    if not far:
        sc.light((88, FLOOR - 130), 84, "cream1", 0.55)  # window light on the person's back
    sc.kind("picture", "window", "wall pillar", "floor board", "light shaft", "person", "trail mark", "speed line", "bench leg", "dust")
    sc.secondary("person idle breathing", "speed lines flicker", "dust drift")
    if far:
        sc.light(lambda t: (pxp(t) + HP * 0.2, FLOOR - 6), int(HP * 0.35) + 16, "cream1", 0.35)   # window light pooled on the floor
    sc.size("person", 1.7, HP)
    sc.size("glide in 10 s", 15.0, 15.0 * ppm)
    sc.subject(lambda t: (pxp(t) - HP * 0.21, FLOOR - HP * 1.03, pxp(t) + HP * 0.19, FLOOR + 14))
    sc.inside("person", lambda t: (pxp(t) - HP * 0.11, FLOOR - HP * 1.02, pxp(t) + HP * 0.11, FLOOR), (0, 100, 270, FLOOR + 1))


def _hill(sc, run):
    P = sc.P
    g = float(P("g"))
    ang = math.atan(float(P("slope_pct")) / 100.0)
    ppm = float(P("ppm"))
    t_tab, v_tab, x_tab = slope_table(math.sin(ang), g, float(P("cd")), float(P("area_m2")), float(P("mass_kg")), float(P("rho")))
    tod = P("tod")
    CX, CY = 190, 320                               # car rear wheel on screen; the world scrolls past it
    ta = math.tan(ang)
    sc.lights(key="low sun from the upper right", rim="sun rim on the car roof", practicals=["street lamps along the hill"])

    def dist(t):
        return float(np.interp(run(t), t_tab, x_tab))

    def speed(t):
        return float(np.interp(run(t), t_tab, v_tab)) * 3.6
    def speed10(t):                                 # the counter never reads past the 10 s of the experiment
        return float(np.interp(min(run(t), 10.0), t_tab, v_tab)) * 3.6
    sc.value("dist_m", dist)
    sc.value("speed_kmh", speed10)
    sc.value("speed_kmh_floor10", lambda t: math.floor(speed10(t) / 10.0 + 1e-9) * 10.0)

    def road_y(sx, t):                              # screen y of the road surface at screen x
        return CY - (sx - CX) * ta

    follow = bool(P("follow"))
    d0 = dist(0.0) * ppm

    def world_shift(t):                             # car moved d metres down-left; world scrolls up-right
        d = (dist(t) * ppm) if follow else d0
        return d * math.cos(ang), d * math.sin(ang)

    def car_xy(t):                                  # rear wheel on screen
        if follow:
            return CX, CY
        dd = dist(t) * ppm - d0
        return CX - dd * math.cos(ang), CY + dd * math.sin(ang)

    sc.layer("sky", lambda cv, t: _sky(cv, tod, 300), depth=0.0)
    tones = props.SKY_TONES[tod]
    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("cl"), 100, 250, 16, tones[:3]), depth=0.1, drift=(1.5, 0))

    def far(cv, t):
        props.mountains(cv, 330, 80, sc.seed % 97 + 3, tones[3], shade=tones[4], snow="grey4")
        props.town(cv, sc.rng("town2"), -48, 320, 300, 16, 40)
        props.town(cv, sc.rng("town"), -48, 320, 312, 8, 20)
    sc.layer("far", far, depth=0.3)

    def birds(cv, t):
        for k in range(4):
            x = (40 + k * 70 + t * 22) % 330 - 30
            y = 150 + 14 * math.sin(k * 1.7) + 3 * math.sin(t * 2 + k)
            props.bird(cv, x, y, (t * 5 + k) % 1.0)
    sc.layer("birds", birds, depth=0.5, static=False, twos=True)

    def street(cv, t):
        sx, sy = world_shift(t)
        step = abs(dist(t + 1 / 24.0) - dist(t)) * ppm  # true px per frame, time compression included
        slow = (not follow) or step < 5.0
        # ground under the road
        cv.poly([(-60, road_y(-60, t) + 4), (340, road_y(340, t) + 4), (340, 540), (-60, 540)], "slate2")
        bstep = 22
        bo = sx % bstep
        for row in range(0, 12 if slow else 0):      # stone retaining wall below the street, scrolling
            yy = row * 16
            x = -60 + bo + (11 if row % 2 else 0)
            while x < 340:
                top = road_y(x, t) + 12 + yy
                cv.rect(int(x), int(top), 1, 16, "slate1")
                x += bstep
        for row in range(0, 12):
            cv.line([(-60, road_y(-60, t) + 12 + row * 16), (340, road_y(340, t) + 12 + row * 16)], "slate1")
        cv.poly([(-60, road_y(-60, t)), (340, road_y(340, t)), (340, road_y(340, t) + 9), (-60, road_y(-60, t) + 9)], "slate1")
        cv.line([(-60, road_y(-60, t)), (340, road_y(340, t))], "grey2", 2)
        # lane dashes scroll with the world: one dash every 4 m
        step = 4 * ppm * math.cos(ang)
        o = sx % step
        x = -60 + o
        while x < 340:
            cv.line([(x, road_y(x, t) + 5), (x + step * 0.45, road_y(x + step * 0.45, t) + 5)], "cream0")
            x += step
        for k in range(260 if slow else 0):          # asphalt specks fixed to the road surface
            u = (k * 5.3 + sx) % 440 - 70
            cv.rect(int(u), int(road_y(u, t) + 2 + (k * 37) % 6), 2, 1, "slate0" if k % 3 else "grey1")
        rm = sc.rng("midrow")                         # a nearer row of small houses higher up the slope, half speed
        mid = [(int(rm.integers(20, 30)), int(rm.integers(16, 26)), int(rm.integers(0, 4))) for _ in range(40)]
        for i, (w, h, c) in enumerate(mid if slow else []):
            hx = (-300 + i * 36 + (sx * 0.5) % 1440 + 300) % 1440 - 300
            if -60 < hx < 330:
                by = road_y(hx + w / 2, t) - 46
                props.house(cv, int(hx), int(by), w, h, wall=("grey1", "taupe", "salmon", "mauve")[c],
                            roof=("rust", "maroon", "brown", "umber")[c], rng=sc.rng(f"m{i}"))
        # houses step up the hill, seeded, scrolling
        r = sc.rng("houses")
        spec = [(int(r.integers(80, 112)), int(r.integers(100, 150)), int(r.integers(0, 4))) for _ in range(60)]
        if not slow:                                  # contiguous terrace, every block as wide as the gap
            spec = [(112, h, c) for (w, h, c) in spec]
        gap = 128 if slow else 112
        base0 = -400
        for i, (w, h, c) in enumerate(spec if slow else []):
            hx = base0 + i * gap + sx % (gap * 60)
            hx = (hx + 400) % (gap * 60) - 400
            if -60 < hx < 330:
                by = road_y(hx + w / 2, t) - 2
                walls = ("taupe", "grey1", "mauve", "salmon")
                hx_, by_ = int(hx), int(by)            # 2 to 3 storeys, wide windows (fine grids shimmer when scrolled)
                cv.rect(hx_, by_ - h, w, h, walls[c])
                cv.poly([(hx_ - 4, by_ - h), (hx_ + w + 4, by_ - h), (hx_ + w // 2, by_ - h - w // 3)], ("maroon", "rust", "umber", "brown")[c])
                rr = sc.rng(f"h{i}")
                if not follow:                        # brick courses on a still street (would flicker if scrolled)
                    for yy in range(by_ - h + 4, by_ - 2, 6):
                        cv.rect(hx_, yy, w - 4, 1, "mauve" if walls[c] != "mauve" else "taupe")
                if slow:
                    cv.rect(hx_ + w - 4, by_ - h, 4, h, "tan")
                    for yy in range(by_ - h + 12, by_ - 50, 50):     # 3 m storeys, 1.2 m windows
                        for xx in range(hx_ + 8, hx_ + w - 24, 30):
                            cv.rect(xx, yy, 18, 24, "gold" if rr.random() < 0.5 else "navy")
                            cv.rect(xx, yy + 24, 18, 3, "cream0")
                    cv.rect(hx_ + w // 2 - 9, by_ - 40, 18, 38, "brown")   # 2.1 m door
                    cv.rect(hx_ + w // 2 - 9, by_ - 40, 18, 3, "umber")
                else:                                 # storey bands: wide window strips, 18 px tall
                    for k, yy in enumerate(range(by_ - h + 8, by_ - 24, 34)):
                        cv.rect(hx_ + 10, yy, w - 20, 18, "gold" if (k + i) % 2 else "navy")
                cv.rect(int(hx), int(by), w, 6, "green1")
        # street lamps every 25 m
        lstep = 25 * ppm * math.cos(ang)
        lx = -60 + (sx + 40) % lstep
        while lx < 340:
            ly = road_y(lx, t) + 10
            cv.rect(int(lx), int(ly) - 40, 2, 40, "slate0")
            cv.rect(int(lx) - 3, int(ly) - 42, 8, 3, "gold")
            lx += lstep
    sc.layer("street", street, depth=1.0, static=False)

    def car(cv, t):
        v = speed(t)
        d = dist(t)
        cx_, cy_ = car_xy(t)
        car_side(cv, cx_, cy_ - 1, ang, L=4.2 * ppm, spin=0.0)    # frictionless: the wheels do not turn
        if v > 8:
            n = int(min(5, v / 20))
            for k in range(n):
                y0 = CY - 8 - k * 6
                L = 10 + v * 0.2
                x0 = cx_ + 8
                y0 += cy_ - CY
                cv.line([(x0, y0 - (x0 - cx_) * ta), (x0 + L, y0 - (x0 + L - cx_) * ta)], "cream1")
    sc.layer("car", car, depth=1.0, static=False)
    sc.anchor("car", lambda t: (car_xy(t)[0] - 26, car_xy(t)[1] - 14))
    sc.anchor("subject", lambda t: (car_xy(t)[0] - 26, car_xy(t)[1] - 30))
    sc.light(lambda t: (car_xy(t)[0] - 26, car_xy(t)[1] - 10), 50, "cream1", 0.35)
    sc.light((230, 150), 80, "gold", 0.45, gate=lambda t: P("lamp", t))
    sc.particles("leaves", (0, 150, 270, 220), 12, vel=(-10, 6), life=5, colors=("orange", "gold", "rust"), sway=(4, 0.6), depth=1.2, twinkle=0.0)

    def fore(cv, t):
        if follow:                                  # tracking shot: still foliage frames the bottom corners
            for (x, y, rx, ry, c) in ((72, 424, 62, 40, "green0"), (100, 410, 40, 26, "green1"), (64, 392, 26, 20, "green2"),
                                      (282, 426, 58, 40, "green0"), (254, 414, 36, 26, "green1"), (286, 396, 24, 18, "green2")):
                cv.ellipse(x, y, rx, ry, c, outline="ink")
            return
        sx, _ = world_shift(t)
        o = (sx * 1.3) % 180
        for k in range(-1, 4):
            x = -48 + k * 150 + o
            props.tree(cv, int(x), 520, 130, kind="round")
    sc.layer("foreground", fore, depth=1.35, static=False)
    sc.kind("bird", "sky", "cloud", "far town", "house", "road", "lane dash", "street lamp", "car", "tree", "leaf")
    sc.secondary("speed streaks", "leaves blowing", "houses scrolling at parallax")
    sc.size("car", 4.2, 4.2 * ppm)
    def car_box(t):
        x, y = car_xy(t)
        return (x - 60, y - 70, x + 10, y + 10)
    sc.subject(car_box)
    sc.inside("car", lambda t: (car_xy(t)[0] - 52, car_xy(t)[1] - 40, car_xy(t)[0] + 4, car_xy(t)[1] + 2), (-80, 100, 300, 500))


def _bolt(sc, run):
    P = sc.P
    BX, TOP, BOT = 104, 140, 410                   # bolt axis and shank ends
    PITCH = 14
    sc.lights(key="swinging work lamp from the upper right", rim="cool window edge on the steel", practicals=["work lamp"])

    def turn(t):                                    # nut rotation in turns, only while hold is below 1
        h = max(0.0, min(1.0, float(P("hold", t))))
        return (1.0 - h) * max(0.0, run(t) - 3.0) * 1.9

    def wall(cv, t):
        cv.rect(-48, -48, cv.w, 520, "taupe")       # an out-of-focus wood board: grain gives no scale
        rg = sc.rng("grain")
        for k in range(40):
            x = int(rg.integers(-48, 320))
            cv.rect(x, 100, int(rg.integers(3, 9)), 320, ("mauve", "salmon", "mauve", "tan")[k % 4])
        for k in range(6):
            cv.ellipse(int(rg.integers(-20, 300)), int(rg.integers(140, 380)), int(rg.integers(6, 12)), int(rg.integers(14, 26)), "mauve")
        cv.rect(196, 120, 70, 110, "navy")
        cv.rect(198, 122, 66, 106, "sky")             # far plane: rooftops seen through the window
        cv.rect(198, 190, 66, 38, "blue1")
        for k, (hx, hw, hh) in enumerate(((198, 18, 30), (214, 22, 44), (236, 14, 26), (248, 18, 38))):
            cv.rect(hx, 228 - hh, hw, hh, ("slate1", "slate2", "slate1", "slate3")[k])
            cv.rect(hx + 4, 232 - hh, 3, 3, "gold")
        cv.rect(230, 122, 2, 106, "navy")
        cv.rect(198, 174, 66, 2, "navy")
        for k in range(5):
            cv.rect(-30 + k * 12, 300, 8, 6, ("rust", "grey1", "gold", "teal", "maroon")[k])
        cv.rect(-40, 306, 70, 3, "umber")
    sc.layer("wall", wall, depth=0.3)

    def bench(cv, t):
        cv.rect(-48, 410, cv.w, 130, "umber")
        cv.rect(-48, 410, cv.w, 4, "ochre")
        for x in range(-48, 330, 40):
            cv.rect(x, 414, 1, 120, "brown")
    sc.layer("bench", bench, depth=1.0)

    def work_lamp(cv, t):                           # a hanging lamp that swings a little: the room is alive
        a = 0.45 * math.sin(t * 2.2)
        px, py, L = 226, 100, 84
        x, y = px + L * math.sin(a), py + L * math.cos(a)
        cv.line([(px, py), (x, y)], "soot", 2)
        cv.poly([(x - 20, y + 16), (x + 20, y + 16), (x + 8, y), (x - 8, y)], "green1", outline="ink")
        cv.rect(int(x) - 6, int(y) + 16, 12, 4, "gold")
    sc.layer("work_lamp", work_lamp, depth=1.0, static=False)

    def lamp_xy(t):                                 # the bulb of the swinging lamp: the one key light
        a = 0.45 * math.sin(t * 2.2)
        return 226 + 84 * math.sin(a), 100 + 84 * math.cos(a) + 20

    def bolt(cv, t):
        lx, ly = lamp_xy(t)                         # shadow on the wall, thrown away from the lamp
        sx = int(-10 - (lx - 226) * 0.08)
        ny0 = 240 + turn(t) * PITCH
        cv.rect(BX - 26 + sx, TOP - 22 + 8, 52, 22, "umber")
        cv.rect(BX - 20 + sx, TOP + 8, 40, BOT - TOP - 8, "umber")
        cv.rect(BX - 34 + sx, int(ny0) + 8, 68, 34, "umber")
        # head
        cv.rect(BX - 26, TOP - 22, 52, 22, "grey2")
        cv.rect(BX - 26, TOP - 22, 52, 3, "grey4")
        cv.rect(BX - 26, TOP - 2, 52, 2, "slate1")
        # cutaway shank with thread teeth
        cv.rect(BX - 14, TOP, 28, BOT - TOP, "grey1")
        for y in range(TOP + 4, BOT, PITCH):
            cv.poly([(BX - 14, y), (BX - 20, y + PITCH // 2), (BX - 14, y + PITCH)], "grey3", outline="slate1")
            cv.poly([(BX + 14, y + PITCH // 2), (BX + 20, y + PITCH), (BX + 14, y + PITCH + PITCH // 2)], "grey3", outline="slate1")
        for y in range(TOP + 4, BOT - 6, PITCH):    # slanted helix crests across the shank
            cv.line([(BX - 13, y + PITCH // 2), (BX + 13, y)], "grey3", 3)
            cv.line([(BX - 13, y + PITCH // 2 + 3), (BX + 13, y + 3)], "slate1")
        cv.rect(BX + 8, TOP, 3, BOT - TOP, "grey4")   # lamp highlight on the right flank
        # nut: moves down one pitch per turn
        tight = min(1.0, run(t) / 2.5)              # first the nut is turned snug, then friction holds it
        ny = 240 + turn(t) * PITCH + (1.0 - tight) * 10
        cv.rect(BX - 34, int(ny), 68, 34, "ochre")
        cv.rect(BX - 34, int(ny), 68, 3, "gold")
        cv.rect(BX - 34, int(ny) + 31, 68, 3, "brown")
        ph = (turn(t) * 4 + tight * 3) % 1.0
        for k in range(3):                          # flats of the hex sweep as it turns
            fx = BX - 34 + int(((k + ph) / 3.0) * 68)
            cv.rect(fx, int(ny) + 3, 1, 28, "brown")
        cv.rect(BX - 16, int(ny), 32, 34, "amber")   # cut face shows the thread inside the nut
        for y in range(int(ny) + 2, int(ny) + 32, PITCH):
            cv.poly([(BX - 16, y), (BX - 20, y + PITCH // 2), (BX - 16, y + PITCH)], "brown")
    sc.layer("bolt", bolt, depth=1.0, static=False)

    def incline(cv, t):                             # the thread unrolled: a ramp at the lead angle, a block on it
        x0, y0, x1 = 160, 380, 262
        lead = math.radians(14)
        y1 = y0 - (x1 - x0) * math.tan(lead)
        cv.poly([(x0, y0), (x1, y0), (x1, y1)], "grey2", outline="slate1")
        h = max(0.0, min(1.0, float(P("hold", t))))
        s = (1.0 - h) * min(1.0, run(t) / 6.0)
        u = 0.75 - 0.55 * s
        bx = x0 + (x1 - x0) * u
        by = y0 - (bx - x0) * math.tan(lead)
        cv.poly([(bx - 9, by), (bx + 9, by - 18 * math.tan(lead) / 2 - 0), (bx + 9, by - 14), (bx - 9, by - 12)], "ochre", outline="brown")
        cv.line([(x0 + 18, y0), (x0 + 18 + 12, y0 - 12 * math.tan(lead) * 0 - 0)], "amber")
    sc.layer("incline", incline, depth=1.0, static=False)
    sc.anchor("nut", lambda t: (BX + 34, 257 + turn(t) * PITCH))
    sc.anchor("incline", (214, 360))
    sc.anchor("subject", (BX, 270))
    sc.light(lambda t: lamp_xy(t), 90, "gold", 0.8, flicker=0.04, gate=lambda t: P("lamp", t))
    sc.particles("dust", (0, 120, 270, 280), 30, vel=(2, -3), life=6, colors=("gold", "cream1"), sway=(3, 0.3), depth=0.9, twinkle=0.3)

    def fore(cv, t):
        cv.rect(-48, 398, 150, 132, "soot")
        cv.rect(-48, 398, 150, 2, "slate3")
        cv.rect(10, 432, 60, 8, "slate1")
        props.gear(cv, 248, 452, 34, t * 1.6, teeth=10)
    sc.layer("foreground", fore, depth=1.3, static=False)
    sc.kind("work lamp", "wood board", "window", "tool rack", "bench", "bolt head", "thread tooth", "nut", "incline", "gear", "dust")
    sc.secondary("gear turning", "work lamp swinging", "dust drift", "nut flats sweep")
    sc.subject(lambda t: (BX - 34, TOP - 22, BX + 34, BOT))
    sc.inside("nut", lambda t: (BX - 34, 240 + turn(t) * PITCH, BX + 34, 274 + turn(t) * PITCH), (0, 100, 270, BOT + 1))


def _knot(sc, run):
    P = sc.P
    CX, CY = 135, 280
    sc.lights(key="soft macro light from the upper right", rim="warm rim on the rope fibers", practicals=["out of focus lamp behind"])

    def back(cv, t):                                # far: a plank wall with a window patch of light
        cv.rect(-48, -48, cv.w, 580, "umber")
        r = sc.rng("planks")
        for k in range(-2, 12):
            x = -48 + k * 34
            cv.rect(x, -48, 32, 580, ("mauve", "taupe", "mauve")[k % 3])
            cv.rect(x + 32, -48, 2, 580, "slate1")
            for _ in range(3):
                cv.ellipse(x + int(r.integers(8, 24)), int(r.integers(120, 460)), 4, 3, "slate1")
        for k in range(4):                           # window light falls in stepped bands (no smooth gradient)
            cv.poly([(150 + k * 8, 104 + k * 12), (250 - k * 8, 104 + k * 12), (300 - k * 10, 300 - k * 12), (190 + k * 6, 300 - k * 12)],
                    ("grey2", "grey3", "grey3", "grey4")[k])
    sc.layer("planks", back, depth=0.2)

    def table(cv, t):                               # mid: the table edge the rope rests above
        cv.rect(-48, 404, cv.w, 130, "ochre")
        cv.rect(-48, 404, cv.w, 4, "gold")
        cv.rect(-48, 408, cv.w, 3, "brown")
        props.noise_tex(cv, -48, 412, cv.w, 120, ("brown", "tan"), 23, scale=5, thresholds=(0.5, 0.78))
    sc.layer("table", table, depth=0.6)

    import numpy as _np
    _s = _np.linspace(0.35, 2 * math.pi - 0.35, 360)    # an open trefoil: the overhand knot
    _kx = _np.sin(_s + math.pi) + 2 * _np.sin(2 * (_s + math.pi))
    _ky = _np.cos(_s + math.pi) - 2 * _np.cos(2 * (_s + math.pi))
    _ky = -_ky
    _n = len(_s)
    _cross = []                                       # crossing events along the strand, alternating over/under
    for i in range(_n - 1):
        for j in range(i + 6, _n - 1):
            ax, ay, bx, by = _kx[i], _ky[i], _kx[i + 1], _ky[i + 1]
            cx, cy, dx, dy = _kx[j], _ky[j], _kx[j + 1], _ky[j + 1]
            den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
            if abs(den) < 1e-9:
                continue
            ua = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
            ub = ((cx - ax) * (by - ay) - (cy - ay) * (bx - ax)) / den
            if 0 <= ua <= 1 and 0 <= ub <= 1:
                _cross += [i, j]
    _cross.sort()
    _over = [c for k, c in enumerate(_cross) if k % 2 == 0]

    def knot_pts(t):                                 # knot shrinks a little as the tails are pulled
        ten = float(P("tension", t))
        k = 26 * (1.0 - 0.35 * ten)
        pts = [(CX + k * x, CY + k * y) for x, y in zip(_kx, _ky)]
        tail = 30 + 100 * ten
        (x0, y0), (x1, y1) = pts[0], pts[-1]
        left = [(x0 - 200, y0 + 90), (x0 - tail, y0 + 3 + tail * 0.4)]
        right = [(x1 + tail, y1 - tail * 0.4), (x1 + 200, y1 - 90)]
        return left, pts, right

    def strand(cv, pts, body="orange", lit="gold", dark="rust"):
        cv.line(pts, "ink", 24)
        cv.line(pts, dark, 20)
        cv.line(pts, body, 16)
        cv.line([(x - 3, y - 3) for x, y in pts], lit, 3)

    def rope(cv, t):
        left, pts, right = knot_pts(t)
        left = left + [pts[0]]
        right = [pts[-1]] + right
        cv.line([(x + 6, y + 10) for x, y in left + pts + right], "maroon", 16)   # soft shadow on the planks
        full = left + pts + right
        strand(cv, full)
        for c in _over:                              # redraw the over-strand at every second crossing
            a, b = max(0, c - 9), min(len(pts), c + 10)
            strand(cv, pts[a:b])
        for i in range(0, len(full) - 1, 2):         # twisted fibers
            x, y = full[i]
            if i % 6 == 0:
                cv.line([(x - 5, y + 5), (x + 5, y - 5)], "rust")
        r = sc.rng("fib")
        for i in range(0, len(pts), 9):              # loose fiber ends
            x, y = pts[i]
            if r.random() < 0.5:
                a = r.random() * 6.28
                wob = 1.5 * math.sin(t * 3 + i)
                cv.line([(x, y), (x + 10 * math.cos(a) + wob, y + 10 * math.sin(a))], "gold")
    sc.layer("rope", rope, depth=1.0, static=False, twos=True)

    def arrows(cv, t):
        ten = float(P("tension", t))
        L = 16 + 18 * ten
        for (x, y, dx, dy) in ((CX - 112, CY - 34, -1, 0), (CX + 112, CY - 34, 1, 0)):
            x1, y1 = x + dx * L, y + dy * L
            cv.line([(x, y), (x1, y1)], "cream1", 3)
            cv.poly([(x1 + dx * 8, y1 + dy * 8), (x1 - dy * 6, y1 + dx * 6), (x1 + dy * 6, y1 - dx * 6)], "cream1")
        for k in range(6):                           # squeeze marks where the strands cross
            a = k / 6 * 6.28 + t
            r_ = 30 + 3 * math.sin(t * 4)
            cv.px(CX + r_ * math.cos(a), CY + r_ * math.sin(a), "amber")
    sc.layer("arrows", arrows, depth=1.0, static=False)
    sc.anchor("knot", (CX, CY))
    sc.anchor("subject", (CX, CY))
    sc.light((CX + 40, CY - 40), 90, "gold", 0.6, gate=lambda t: P("lamp", t))
    sc.particles("motes", (0, 110, 270, 360), 40, vel=(1, -2), life=7, colors=("cream1", "gold"), sway=(2, 0.3), depth=1.2, twinkle=0.4)

    def fore(cv, t):                                # near: a coil of spare rope at the bottom left
        for cx_, cy_, sc_ in ((24, 440, 1.5), (258, 462, 1.2)):
            for k, rad in enumerate((58, 46, 34, 22)):
                cv.ellipse(cx_, cy_, int(rad * sc_), int(rad * 0.45 * sc_), ("rust", "orange", "rust", "brown")[k], outline="ink")
    sc.layer("foreground", fore, depth=1.4)
    sc.kind("plank", "window light", "table", "rope strand", "twist", "fiber end", "tension arrow", "squeeze mark", "mote", "rope coil")
    sc.secondary("fiber ends waving", "squeeze marks circling", "motes drift")
    sc.subject(lambda t: (CX - 90, CY - 90, CX + 90, CY + 80))


def _sand(sc, run):
    P = sc.P
    tod = P("tod")
    BASE = 400
    CX = 135
    N = 1800
    rep = math.radians(float(P("repose_deg")))
    sc.lights(key="low warm sun from the left", rim="sun rim on the grain crest", practicals=["lantern on a post"])
    r = sc.rng("grains")
    area_h = 80.0
    half = area_h / math.tan(rep)                    # cone half width at the base
    # grains placed uniformly inside the cone; each maps to a spot in the flat layer of equal area
    u = r.random(N)
    v = r.random(N)
    gx = (u * 2 - 1) * half
    gy = v * area_h * (1 - np.abs(gx) / half)
    order = np.argsort(gx)
    flat_w = 340.0
    layer_h = (half * area_h) / flat_w
    fx = np.empty(N)
    fy = np.empty(N)
    fx[order] = np.linspace(-flat_w / 2, flat_w / 2, N)
    fy[order] = (r.random(N)) * layer_h
    ci = r.integers(0, 4, N)
    cols = np.array(["ochre", "gold", "tan", "orange"])[ci]
    cols_sh = np.array(["brown", "ochre", "umber", "rust"])[ci]     # the flank away from the low sun

    def flat(t):
        return max(0.0, min(1.0, float(P("flat", t))))

    def angle(t):
        f = flat(t)
        h = area_h * (1 - f) + layer_h * f
        w = half * (1 - f) + flat_w / 2 * f
        return math.degrees(math.atan(h / w)) if f < 0.999 else 0.0
    sc.value("angle_deg", angle)

    sc.layer("sky", lambda cv, t: _sky(cv, tod, 380), depth=0.0)
    tones = props.SKY_TONES[tod]

    sc.layer("clouds", lambda cv, t: props.cloud_bank(cv, sc.rng("scl"), 140, 260, 7, tones[:3]), depth=0.1, drift=(2.0, 0))

    def dunes(cv, t):
        props.mountains(cv, 380, 60, 41, tones[3], shade=tones[4])
        props.mountains(cv, 392, 30, 77, "tan", shade="ochre")
    sc.layer("dunes", dunes, depth=0.3)

    def table(cv, t):
        cv.rect(-48, BASE, cv.w, 140, "brown")
        cv.rect(-48, BASE, cv.w, 3, "ochre")
        for x in range(-48, 330, 18):
            cv.rect(x, BASE + 3, 1, 130, "umber")
        props.noise_tex(cv, -48, BASE + 3, cv.w, 130, ("umber", "ochre"), 31, scale=5, thresholds=(0.45, 0.75))
    sc.layer("table", table, depth=1.0)

    def grains(cv, t):
        f = flat(t)
        e = f * f * (3 - 2 * f)
        h = area_h * (1 - e) + layer_h * e
        w = half * (1 - e) + flat_w / 2 * e
        top_w = (flat_w / 2 - 6) * e
        cv.poly([(CX - w, BASE), (CX - top_w, BASE - h), (CX + top_w, BASE - h), (CX + w, BASE)], "tan")
        cv.poly([(CX + 2, BASE - h), (CX + top_w + 2, BASE - h), (CX + w, BASE), (CX + 2, BASE)], "ochre")
        cv.ellipse(int(CX + w * 0.9), BASE + 3, int(w * 0.5) + 4, 3, "umber")   # cast shadow to the right
        xs = gx * (1 - e) + fx * e
        ys = gy * (1 - e) + fy * e
        shade = e < 0.6
        for i in range(N):
            c = cols_sh[i] if (shade and xs[i] > 3) else cols[i]
            cv.rect(int(CX + xs[i]), int(BASE - 1 - ys[i]), 2, 2, c)
        # repose angle guide while the cone stands
        a = math.radians(angle(t))
        if a > 0.01:
            w = half * (1 - e) + flat_w / 2 * e
            x0 = CX + w
            cv.line([(x0, BASE - 1), (x0 - 70 * math.cos(a), BASE - 1 - 70 * math.sin(a))], "cream1", 2)
            pts = [(x0 - 44 * math.cos(q), BASE - 1 - 44 * math.sin(q)) for q in np.linspace(0, a, 16)]
            cv.line(pts, "cream1", 3)
            cv.line(pts, "amber", 1)
        cv.line([(CX + half + 6, BASE - 1), (CX + half + 60, BASE - 1)], "cream1")
    sc.layer("grains", grains, depth=1.0, static=False)
    sc.anchor("cone", (CX, BASE - 30))
    sc.anchor("cone_top", lambda t: (CX, BASE - 2 - (area_h * (1 - flat(t)) + layer_h * flat(t))))
    sc.anchor("angle", lambda t: (CX + half * (1 - flat(t)) + flat_w / 2 * flat(t) - 34, BASE - 12))
    sc.anchor("subject", (CX, BASE - 40))
    sc.light((24, 300), 70, "gold", 0.7, flicker=0.05, gate=lambda t: P("lamp", t))
    def trickle(cv, t):                              # grains rolling down both flanks while the cone stands
        a = 1.0 - flat(t)
        if a <= 0.02:
            return
        top = BASE - area_h - 2                      # a thin stream still pours onto the apex from a funnel
        cv.poly([(CX - 16, 150), (CX + 16, 150), (CX + 3, 172), (CX - 3, 172)], "slate1", outline="ink")
        for k in range(26):
            yy = 174 + ((t * 150 + k * 9.1) % (top - 174))
            cv.rect(CX - 1 + (k % 3) - 1, int(yy), 2, 3, "gold" if k % 2 else "ochre")
        for k in range(36):
            u = (t * 0.5 + k / 36.0) % 1.0
            side = 1 if k % 2 else -1
            x = CX + side * half * u
            y = BASE - 2 - area_h * (1 - u)
            cv.rect(int(x) - 2, int(y) - 5, 5, 5, "orange" if k % 3 else "brown")
    sc.layer("trickle", trickle, depth=1.0, static=False)
    sc.particles("sand_dust", (40, 300, 190, 100), 30, vel=(6, -2), life=4, colors=("gold", "tan"), sway=(2, 0.5), depth=1.1, twinkle=0.3)

    def fore(cv, t):
        cv.rect(14, 300, 3, 100, "slate0")
        cv.rect(8, 292, 14, 9, "gold")
        props.rock(cv, 170, 512, 170, 110, "brown", "tan", "ink")
        props.rock(cv, -60, 498, 100, 64, "umber", "tan", "ink")
    sc.layer("foreground", fore, depth=1.3)
    sc.kind("sky", "dune", "table", "sand grain", "angle guide", "lantern", "rock", "dust", "funnel")
    sc.secondary("grains trickling down the flanks", "grains sliding", "dust drift", "lantern flicker")
    sc.subject(lambda t: (CX - half, BASE - area_h - 4, CX + half, BASE))
    sc.inside("cone", lambda t: (CX - half, BASE - area_h - 2, CX + half, BASE), (-60, 100, 330, BASE + 1))


def _race(sc, run):
    P = sc.P
    g = float(P("g"))
    v0 = float(P("v0_kmh")) / 3.6
    mu = float(P("mu"))
    START, TOPY = 462, 120                          # start line and the top of the road on screen
    ppm = (START - TOPY) / float(P("race_m"))
    LX, RX = 70, 200
    CAR_L = 4.5 * ppm
    FOLLOW_Y = 190                                  # the right camera follows its car from here, lagging 3%
    stop_m = v0 * v0 / (2 * mu * g)
    sc.lights(key="overhead noon sun", rim="sun edge on the car roofs", practicals=["roadside lamps"])

    def left(t):
        return brake(v0, mu, g, run(t))

    def right(t):
        return v0 * run(t), v0
    follow_m0 = (START - FOLLOW_Y) / ppm            # distance at which the follow starts
    follow_m1 = v0 * 9.5                            # the follow stops at 9.5 s; the car leaves the frame by 10 s

    def cam_r(t):                                   # metres the right lane has scrolled under its camera
        d = right(t)[0]
        return 0.97 * min(max(0.0, d - follow_m0), follow_m1 - follow_m0)
    sc.value("dist_l_m", lambda t: brake(v0, mu, g, min(run(t), 10.0))[0])
    sc.value("speed_l_kmh", lambda t: brake(v0, mu, g, min(run(t), 10.0))[1] * 3.6)
    sc.value("dist_r_m", lambda t: v0 * min(run(t), 10.0))
    sc.value("speed_r_kmh", lambda t: v0 * 3.6)

    def ground(cv, t):
        cv.rect(-48, -48, cv.w, 580, "green1")
        props.noise_tex(cv, -48, -48, cv.w, 580, ("green0", "green2"), 13, scale=8, thresholds=(0.45, 0.7))
        cv.rect(132, -48, 6, 580, "ink")            # split divider
        cv.rect(134, -48, 2, 580, "cream1")
    sc.layer("ground", ground, depth=0.4)

    def road(cv, cx, scroll):
        cv.rect(cx - 30, -48, 60, 580, "grey1")
        cv.rect(cx - 30, -48, 2, 580, "cream1")
        cv.rect(cx + 28, -48, 2, 580, "cream1")
        for m in range(0, 400, 5):                  # lane dashes every 5 m, fixed to the road
            y = START - (m - scroll) * ppm
            if -48 < y < 530:
                cv.rect(cx - 1, int(y) - 8, 2, 8, "cream1")
        for m in range(10, 400, 10):                # roadside posts every 10 m: they stream past the chased car
            y = START - (m - scroll) * ppm
            if -48 < y < 530:
                cv.rect(cx + 32, int(y) - 8, 5, 10, "cream1")
                cv.rect(cx + 32, int(y) - 8, 5, 3, "red")
                cv.rect(cx + 37, int(y) - 6, 2, 9, "soot")
        y0 = START + scroll * ppm
        if y0 < 530:
            cv.rect(cx - 30, int(y0), 60, 3, "cream1")   # start line

    tufts = [(int(x), int(y)) for x, y in zip(sc.rng("tufts").integers(140, 330, 90), sc.rng("tufts2").integers(0, 256, 90))]

    def roads(cv, t):
        off = (cam_r(t) * ppm) % 256
        for x, y in tufts:                           # grass tufts on the right half move under the right camera
            for rep in (-256, 0, 256, 512):
                yy = y + rep + off
                if -48 < yy < 530 and not (RX - 32 < x < RX + 32):
                    cv.rect(x, int(yy), 3, 2, "green0")
                    cv.rect(x + 1, int(yy) - 1, 1, 1, "green2")
        road(cv, LX, 0.0)
        road(cv, RX, cam_r(t))
        ys = START - stop_m * ppm                    # stop distance line on the left road
        cv.rect(LX - 30, int(ys), 60, 3, "amber")
        for k in range(0, 60, 8):
            cv.rect(LX - 30 + k, int(ys) - 3, 4, 3, "red")
    sc.layer("roads", roads, depth=1.0, static=False)

    def cars(cv, t):
        dl, vl = left(t)
        dr, _ = right(t)
        yl = START - dl * ppm - CAR_L / 2
        yr = START - (dr - cam_r(t)) * ppm - CAR_L / 2
        cv.rect(LX - 4, int(yl) - int(CAR_L / 2) + 4, 14, int(CAR_L), "slate0")    # shadow, sun slightly left
        car_top(cv, LX, int(yl), L=CAR_L, brake_on=run(t) > 0)
        if 0.05 < run(t):                            # skid marks behind the braking car
            n = max(0, int(START - (yl + CAR_L / 2)))   # from the start line, true length
            cv.rect(LX - 7, int(yl + CAR_L / 2), 2, n, "ink")
            cv.rect(LX + 5, int(yl + CAR_L / 2), 2, n, "ink")
        if yr > -60:
            cv.rect(RX - 4, int(yr) - int(CAR_L / 2) + 4, 14, int(CAR_L), "slate0")
            car_top(cv, RX, int(yr), L=CAR_L)
            for k in range(3):
                L = 12 + 6 * math.sin(t * 11 + k)
                y0 = int(yr + CAR_L / 2) + 2
                cv.line([(RX - 6 + k * 6, y0), (RX - 6 + k * 6, y0 + L)], "cream1")
    sc.layer("cars", cars, depth=1.0, static=False)
    sc.anchor("car_l", lambda t: (LX, START - left(t)[0] * ppm - CAR_L / 2))
    sc.anchor("car_r", lambda t: (RX, max(130.0, START - (right(t)[0] - cam_r(t)) * ppm - CAR_L / 2)))
    sc.anchor("stop_line", (LX, START - stop_m * ppm))
    sc.anchor("lane_l", (LX, 200))
    sc.anchor("lane_r", (RX, 200))
    sc.anchor("subject", (135, 300))
    sc.light((LX, START - stop_m * ppm), 26, "amber", 0.35)     # warning lamp on the stop line
    sc.particles("pollen", (0, 110, 270, 360), 30, vel=(3, 2), life=6, colors=("cream1", "gold"), sway=(2, 0.4), depth=1.2, twinkle=0.3)

    def fore(cv, t):
        r = sc.rng("bush")
        off = (cam_r(t) * ppm * 1.2) % 576
        for side in (8, 262):
            for k in range(8):
                y = -30 + k * 72 + int(r.integers(0, 20))
                rx, ry = int(r.integers(16, 30)), int(r.integers(14, 28))
                xo = int(r.integers(-6, 7))
                tone = ("green0", "teal", "green0", "olive")[int(r.integers(0, 4))]
                if side > 135:
                    y = (y + off + 48) % 576 - 48
                cv.ellipse(side + xo + 6, y + 7, rx, ry, "soot")          # bush shadow
                cv.ellipse(side + xo, y, rx, ry, tone if tone != "olive" else "green1")
                cv.ellipse(side + xo - 4, y - 5, int(rx * 0.6), int(ry * 0.5), "green2")
        cv.rect(-48, -48, cv.w, 148, "slate0")       # flat band behind the captions; cars pass under it
        cv.rect(-48, 98, cv.w, 2, "slate3")
        cv.rect(-48, 100, cv.w, 30, "slate0")
        cv.rect(-48, 432, cv.w, 2, "slate3")          # results bar along the bottom; the cars start under it
        cv.rect(-48, 434, cv.w, 120, "slate0")
        cv.rect(132, 434, 6, 120, "ink")
        cv.text("FRICTION", 67, 106, color="cream1", outline="ink", align="center", scale=2)
        cv.text("NO FRICTION", 202, 106, color="amber", outline="ink", align="center", scale=2)
    sc.layer("foreground", fore, depth=1.3)

    def meter(cv, t):                                # distance bars under the lane names, one scale for both
        k = 118.0 / (v0 * 10.0)
        dl = brake(v0, mu, g, min(run(t), 10.0))[0]
        dr = v0 * min(run(t), 10.0)
        cv.rect(8, 123, 120, 5, "slate1")
        cv.rect(142, 123, 120, 5, "slate1")
        cv.rect(9, 124, max(1, int(dl * k)), 3, "cream1")
        cv.rect(143, 124, max(1, int(dr * k)), 3, "amber")
    sc.layer("meter", meter, depth=1.3, static=False)
    sc.kind("lane header", "grass", "road", "lane dash", "start line", "stop line", "car", "skid mark", "bush", "distance tick", "pollen", "distance bar")
    sc.secondary("speed streaks", "pollen drift", "brake lamps", "right lane scrolls under its camera")
    sc.size("car", 4.5, CAR_L)
    sc.size("stop distance", stop_m, stop_m * ppm, "road")
    sc.size("distance in 10 s", v0 * 10.0, v0 * 10.0 * ppm, "road")
    def cars_box(t):
        yl = START - left(t)[0] * ppm
        yr = max(130.0, START - (right(t)[0] - cam_r(t)) * ppm)
        return (LX - 8, min(yl, yr) - CAR_L, RX + 8, max(yl, yr) + 2)
    sc.subject(cars_box)
    sc.inside("car_l", lambda t: (LX - 8, START - left(t)[0] * ppm - CAR_L, LX + 8, START - left(t)[0] * ppm),
              (0, 90, 270, START + 1))


def _globe(sc, run):
    CX, CY, R = 120, 318, 112                       # Earth disc; its radius sets the main-plane scale
    KX, KY, KR = 196, 172, 56                       # magnifier callout
    HP = 64                                         # person height in the callout (1.7 m)
    sc.lights(key="sunlight from the upper left", rim="thin bright rim on the Earth limb", practicals=["sunlit limb glow"])
    def space(cv, t):
        cv.rect(-48, -48, cv.w, 580, "navy")
        props.noise_tex(cv, -48, -48, cv.w, 580, ("indigo", "violet0"), 9, scale=7, thresholds=(0.45, 0.72))
    sc.layer("space", space, depth=0.0)
    sc.particles("stars", (-40, -40, 350, 560), 70, vel=(0, 0), life=9, colors=("cream1", "blue1"), sway=(0, 0),
                 depth=0.0, twinkle=0.4)
    sc.light((10, 120), 140, "cream1", 0.5)

    def earth(cv, t):
        props.sphere(cv, CX, CY, R, spin=t * 0.35, seed=3, land_share=0.35, scale=5)
        for k in range(18):                          # rotation marks along the equator band, moving east
            a = (k / 18.0 + t * 0.15) % 1.0
            x = CX - R * 0.92 + a * R * 1.84
            y = CY + 6 + 5 * math.sin(a * math.pi)
            cv.rect(int(x), int(y), 6, 3, "amber")
        ax = CX + R * 0.88
        cv.poly([(ax + 8, CY + 7), (ax - 2, CY + 1), (ax - 2, CY + 13)], "amber")
    sc.layer("earth", earth, depth=1.0, static=False, twos=True)

    def callout(cv, t):
        lx, ly = CX + R * 0.55, CY - R * 0.83         # point on the surface the callout magnifies
        cv.line([(lx, ly), (KX - KR * 0.7, KY + KR * 0.7)], "gold")
        cv.ellipse(KX, KY, KR + 3, KR + 3, "gold")
        cv.ellipse(KX, KY, KR, KR, "sky")
        g0 = KY + 26
        off = (t * 20) % 12
        for yy in range(g0, KY + KR + 1):            # ground inside the circle
            dx = math.sqrt(max(0.0, KR * KR - (yy - KY) ** 2))
            cv.rect(int(KX - dx), yy, int(2 * dx), 1, "green1")
        for k in range(-4, 6):                       # ground marks and person share one motion
            x = KX - 40 + k * 12 + off
            if abs(x - KX) < 44:
                cv.rect(int(x), g0 + 4, 6, 2, "green0")
        props.human(cv, KX - 6, g0, HP, t, mode="idle", look=2)
        ay = g0 - HP - 10
        cv.line([(KX - 34, ay), (KX + 22, ay)], "amber", 3)
        cv.poly([(KX + 30, ay), (KX + 20, ay - 6), (KX + 20, ay + 6)], "amber")
        bar = HP / 1.7                               # 1 m scale bar inside the callout
        cv.rect(int(KX + 14), g0 + 14, int(bar), 2, "cream1")
        cv.rect(int(KX + 14), g0 + 11, 1, 6, "cream1")
        cv.rect(int(KX + 14 + bar), g0 + 11, 1, 6, "cream1")
        cv.ellipse(KX, KY, KR + 2, KR + 2, None, outline="gold")
    sc.layer("callout", callout, depth=1.15, static=False, twos=True)
    sc.anchor("subject", (CX, CY))
    sc.anchor("person", (KX - 6, KY + 26 - HP // 2))
    sc.anchor("trail", (KX, KY + 26 - HP - 10))
    sc.size("earth", 12756e3, 2 * R)
    sc.size("person (callout)", 1.7, HP, "callout")
    sc.size("callout scale bar", 1.0, HP / 1.7, "callout")
    sc.kind("space", "star", "earth", "land", "rotation mark", "callout ring", "person", "ground", "scale bar")
    sc.secondary("Earth turning", "rotation marks moving east", "person breathing")
    sc.subject(lambda t: (CX - R, CY - R, CX + R, CY + R))
