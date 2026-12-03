"""bk_night_booth: an original night-shift security booth and the arithmetic of its battery.

Seven modes share one pixel world (violet walls, checker floor, warm lamp, cool monitor glow):
booth (wide booth with two doorways, steel door slabs, a desk with a CRT and a fan, wall clock, power panel or
a milestone plan on the desk front), meters (two battery cells side by side draining by the power model),
switch (usage bars and a spare-battery tube that empties at the cost of one extra bar), rates (a CRT screen with
paired bars per threat), dice (a 20-sided die and a 1 to 20 ladder with a sliding AI threshold), hall (a long
corridor seen through the left doorway, an abstract sprinter, a door slab and three knocks against a spare bar),
race (two identical booths side by side, one battery, live tallies of expected movement rolls won).
Threats are abstract lettered diamonds. Every number comes from params that the film fills from its model.
"""
import math

import numpy as np

from psl.font import font

NAME = "bk_night_booth"
KEY = "dark"            # night scene: checked against the dark-key brightness floors (refkit.DARK_KEY)
DOC = ("Original night-shift security booth (violet walls, checker floor, warm lamp, CRT glow) and the arithmetic of "
       "its battery. Modes: booth (wide booth, two doorways with steel slabs, desk, CRT, fan, wall clock, power panel "
       "or milestone plan), meters (two battery cells draining by the power model), switch (usage bars and a spare "
       "tube emptying at one extra bar), rates (CRT screen, paired bars per threat), dice (20-sided die, 1 to 20 "
       "ladder, sliding AI threshold), hall (corridor through the left doorway, abstract sprinter, slab, knocks "
       "against a spare bar), race (two identical booths, one battery, live tallies of movement rolls won). "
       "Threats are abstract lettered diamonds.")

AI5 = [[3, 5, 7, 5], [3, 5, 7, 5], [3, 6, 7, 5], [3, 7, 8, 6], [3, 8, 9, 7], [3, 8, 9, 7]]
AI6 = [[4, 10, 12, 6], [4, 10, 12, 6], [4, 11, 12, 6], [4, 12, 13, 7], [4, 13, 14, 8], [4, 13, 14, 8]]
PARAMS = {
    "mode": ("booth", "booth, panel, door, meters, switch, rates, dice, hall, race or plan"),
    "layout": ("split", "race: split (two booths) or tallies (two tall tally columns only)"),
    "panel": ("power", "booth: desk-front panel, power (battery and usage bars) or plan (milestone graph)"),
    "hour": (0.0, "booth: clock hour index 0..6 for 12 AM..6 AM (animatable)"),
    "power": (100.0, "booth: battery percent on the panel (animatable)"),
    "usage": (1.0, "booth, switch: usage bars lit 1..4 (animatable)"),
    "door_l": (0.0, "booth: left steel slab 0 open .. 1 shut (animatable)"),
    "door_r": (0.0, "booth: right steel slab 0 open .. 1 shut (animatable)"),
    "threat_l": (0.0, "booth: threat B glow in the left doorway 0..1 (animatable)"),
    "threat_r": (0.0, "booth: threat C glow in the right doorway 0..1 (animatable)"),
    "plan": (0.0, "booth plan panel: share of the milestone line drawn 0..1 (animatable)"),
    "milestones": ([80, 60, 44, 25, 9], "booth plan panel: battery percent at 1 AM..5 AM (from facts)"),
    "night": (0.0, "meters, race: share of the night elapsed 0..1 (animatable)"),
    "idle_s": (9.6, "seconds per 1% of the unstoppable 1-bar drain"),
    "extra_pct_hr": (3.0, "extra drain in percent per in-game hour (Night 5 and up)"),
    "hour_s": (86.0, "real seconds per in-game hour"),
    "spare0": (28.25, "switch, hall: spare percent at 6 AM with no actions (from the model)"),
    "spend": (0.0, "switch: share of the spare spent on one extra bar 0..1 (animatable)"),
    "door_on": (0.0, "switch: door toggle 0..1 (animatable)"),
    "monitor_on": (0.0, "switch: monitor toggle 0..1 (animatable)"),
    "rates5": ([2.98, 3.02, 4.22, 2.99], "rates: Night 5 rolls won per minute A..D (from the model)"),
    "rates6": ([3.97, 6.04, 7.23, 3.59], "rates: Night 6 rolls won per minute A..D (from the model)"),
    "reveal": (1.0, "rates: share of every bar grown 0..1 (animatable)"),
    "ai": (5.0, "dice: AI level threshold on the 1..20 ladder (animatable)"),
    "rolls": ([14, 3, 9, 17, 6, 12, 2, 19, 8, 11], "dice: the die's results in order"),
    "roll_every": (1.1, "dice: seconds between landings"),
    "roll_t0": (0.6, "dice: time of the first landing"),
    "outcome": (True, "dice: show the MOVE or STAY plate under the die"),
    "focus": ("all", "dice: subject box, all (die and ladder) or ladder (lower ladder only, for a close camera)"),
    "run": (0.0, "hall: sprinter position 0 far .. 1 at the door (animatable)"),
    "door": (0.0, "hall: slab 0 open .. 1 shut (animatable)"),
    "knocks": (0.0, "hall: knocks landed 0..3, use step eases (animatable)"),
    "knock_costs": ([1, 6, 11], "hall: percent each knock drains (from facts)"),
    "ai5": (AI5, "race: Night 5 AI table, rows 12 AM..5 AM, cols A..D"),
    "ai6": (AI6, "race: Night 6 AI table"),
    "intervals": ([3.02, 4.97, 4.98, 5.01], "race: movement opportunity seconds A..D"),
    "tally_max": (200.0, "race: rolls that fill the tally column"),
    "tag": ("MODEL", "race: plate text over the divider"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.1}, "ease": "inout"}],
    "drift": [{"f0": 0, "f1": 1, "from": {"x": -10, "y": 0, "zoom": 1.06}, "to": {"x": 10, "y": 0, "zoom": 1.06}, "ease": "inout"}],
    "pull_back": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.22}, "to": {"x": 0, "y": 4, "zoom": 1.0}, "ease": "out"}],
    "rise": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 24, "zoom": 1.08}, "to": {"x": 0, "y": -6, "zoom": 1.08}, "ease": "inout"}],
    "rest": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.02}, "ease": "linear"}],
}
ANCHORS = ["subject", "power", "usage", "clock", "door_l", "door_r", "monitor", "plan", "plan_end", "cell5_top", "cell6_top",
           "tube_top", "meter", "total5", "total6", "die", "ladder", "threshold", "slab", "bar_end", "sprinter",
           "tally5_top", "tally6_top"]
VALUES = ["power", "hour", "power5", "power6", "spare", "spend_min", "sum5", "sum6", "ai", "chance", "chance_start", "last_roll",
          "spare_left", "knock_cost", "rolls5", "rolls6"]
HOURS = ["12 AM", "1 AM", "2 AM", "3 AM", "4 AM", "5 AM", "6 AM"]
W, H = 270, 480


# ------------------------------------------------------------------ shared drawing helpers
def _txt(cv, s, x, y, color="cream1", align="left", outline="ink"):
    cv.text(s, x, y, color=color, outline=outline, align=align, scale=2)


def _plate_txt(cv, s, x, y, color, align="center"):
    w = _tw(s)
    x0 = x - w // 2 if align == "center" else x
    cv.rect(x0 - 4, y - 3, w + 8, 16, "ink")
    _txt(cv, s, x, y, color=color, align=align)


def _tw(s):
    return font("label8").width(s) * 2


def _floor(cv, y0, vx, vy, c0, c1, tile=34.0, depth_k=900.0, y1=528):
    """One-point perspective checker floor from y0 down, vanishing at (vx, vy)."""
    a = cv.get()
    ox, oy = cv.ox, cv.oy
    ys = np.arange(max(int(y0), -oy), min(int(y1), a.shape[0] - oy))
    if not len(ys):
        return
    xs = np.arange(-ox, a.shape[1] - ox)
    z = (ys - vy).astype(np.float32)[:, None]
    u = np.floor((xs[None, :] - vx) / z * (depth_k / tile) / 8.0)
    v = np.floor(depth_k / z / tile * 2.0)
    par = ((u + v) % 2).astype(bool)
    rgb0 = np.array(cv.pal.c(c0), dtype=np.uint8)
    rgb1 = np.array(cv.pal.c(c1), dtype=np.uint8)
    sub = a[ys[0] + oy:ys[-1] + oy + 1, :, :]
    sub[..., :3] = np.where(par[..., None], rgb1, rgb0)
    sub[..., 3] = 255
    cv.set(a)


def _diamond(cv, x, y, r, letter, glow):
    """Abstract threat token: a lettered diamond with two glowing eye pixels."""
    body = "violet1" if glow < 0.5 else "mauve"
    cv.poly([(x, y - r), (x + r, y), (x, y + r), (x - r, y)], body, outline="ink")
    cv.poly([(x, y - r + 3), (x + r - 3, y), (x, y + r - 3), (x - r + 3, y)], "violet0")
    eye = "orange" if glow > 0.25 else "rose"
    cv.rect(x - 5, y - 6, 3, 2, eye)
    cv.rect(x + 3, y - 6, 3, 2, eye)
    _txt(cv, letter, x, y - 1, color="gold" if glow > 0.25 else "grey3", align="center")


def _battery(cv, x, y, w, h, frac, horizontal=True, empty="ink", edge="grey3"):
    """Battery outline with a fill; colour follows the level."""
    frac = max(0.0, min(1.0, frac))
    col = "green2" if frac > 0.5 else ("gold" if frac > 0.25 else "red")
    cv.rect(x, y, w, h, empty)
    cv.frame(x, y, w, h, edge)
    if horizontal:
        cv.rect(x + w, y + h // 3, 3, h - 2 * (h // 3), edge)
        fw = int(round((w - 4) * frac))
        if fw > 0:
            cv.rect(x + 2, y + 2, fw, h - 4, col)
            cv.rect(x + 2, y + 2, fw, 1, "cream0")
    else:
        cv.rect(x + w // 3, y - 4, w - 2 * (w // 3), 4, "grey3")
        fh = int(round((h - 4) * frac))
        if fh > 0:
            cv.rect(x + 2, y + h - 2 - fh, w - 4, fh, col)
            cv.rect(x + 2, y + h - 2 - fh, w - 4, 2, "cream0")
            for yy in range(y + h - 2 - fh + 6, y + h - 2, 12):
                cv.rect(x + 3, yy, w - 6, 1, "green1" if col == "green2" else ("ochre" if col == "gold" else "maroon"))
    return col


def _usage(cv, x, y, n, bw=13, bh=18):
    cols = ["green2", "green2", "gold", "red"]
    for i in range(4):
        lit = i < int(round(n))
        cv.rect(x + i * (bw + 3), y, bw, bh, cols[i] if lit else "slate1")
        cv.frame(x + i * (bw + 3), y, bw, bh, "ink")
        if lit:
            cv.rect(x + i * (bw + 3) + 1, y + 1, bw - 2, 2, "cream0")


def _swing_bulb(sc, x, y0, length, period=2.6, amp=0.32, depth=1.05, color="gold", intensity=0.35, radius=56, light=True):
    """A bare bulb on a wire that swings: the bulb and its light pool move together (continuous structured motion)."""
    def pos(t):
        a = min(0.7, amp * 1.25) * math.sin(2 * math.pi * t / (period * 0.45))
        return (x + length * math.sin(a), y0 + length * math.cos(a))

    def draw(cv, t):
        bx, by = pos(t)
        cv.line([(x, y0), (bx, by)], "ink", 1)
        cv.rect(int(bx) - 3, int(by) - 2, 7, 4, "slate1")
        cv.ellipse(int(bx), int(by) + 5, 4, 5, "cream1", outline="gold")
    sc.layer("bulb", draw, depth=depth, static=False, twos=False)
    if light:
        sc.light(lambda t: (pos(t)[0], pos(t)[1] + 6), radius, color, intensity, depth=depth)
    sc.kind("bare bulb")
    sc.secondary("bulb swing")
    return pos


def _power_at(sc, t_s):
    return 100.0 - t_s / float(sc.P("idle_s")) - float(sc.P("extra_pct_hr")) * t_s / float(sc.P("hour_s"))


def _hour_label(i):
    return HOURS[max(0, min(6, int(math.floor(i + 1e-6))))]


def _wall(cv, sc, y0=96, y1=300):
    cv.rect(-48, -48, W + 96, y0 + 48 + 24, "indigo")                    # ceiling
    for x in range(-40, W + 48, 30):
        cv.rect(x, y0 + 8, 2, 16, "violet0")
    cv.rect(-48, y0 + 22, W + 96, 2, "ink")
    cv.rect(-48, y0 + 24, W + 96, y1 - y0 - 24, "violet1")               # back wall
    for x in range(-44, W + 48, 22):
        cv.rect(x, y0 + 24, 1, y1 - y0 - 24, "violet0")
    cv.rect(-48, y1 - 40, W + 96, 3, "maroon")                           # dado rail
    cv.rect(-48, y1 - 37, W + 96, 37, "mauve")
    for yy in range(y0 + 30, y1 - 44, 12):                               # wallpaper diamonds
        for xx in range(-44 + (6 if (yy // 12) % 2 else 0), W + 48, 12):
            cv.px(xx, yy, "mauve")
            cv.px(xx - 1, yy + 1, "violet0")
            cv.px(xx + 1, yy + 1, "violet0")
    for yy in range(y1 - 33, y1, 8):                                      # wainscot boards
        cv.rect(-48, yy, W + 96, 1, "rose")
    cv.speckle(-48, y0 + 24, W + 96, y1 - y0 - 24, ("violet0", "mauve"), 0.02, sc.rng("wall"))


def _doorway(cv, x, y, w, h, slab, side, bright=False):
    cv.rect(x - 3, y - 3, w + 6, h + 3, "slate3")
    if bright:
        cv.rect(x, y, w, h, "violet0")
        cv.rect(x, y + h // 2, w, h - h // 2, "violet1")
    else:
        cv.vgrad(x, y, w, h, [(0, "navy"), (1, "indigo")])
    for k in range(4):                                                   # corridor depth lines
        cv.rect(x + 4 + k * 3, y + 10 + k * 8, w - 8 - k * 6, 1, "violet0")
    sh = int(round(h * max(0.0, min(1.0, slab))))
    if sh > 0:
        cv.rect(x, y, w, sh, "slate3")
        for yy in range(y + 6, y + sh, 10):
            cv.rect(x, yy, w, 1, "grey0")
            if bright:
                for xx in range(x + 6, x + w - 4, 18):
                    cv.px(xx, yy + 4, "grey3")
        cv.rect(x, y + sh - 6, w, 6, "gold")
        for xx in range(x, x + w, 8):
            cv.poly([(xx, y + sh), (xx + 4, y + sh), (xx + 8, y + sh - 6), (xx + 4, y + sh - 6)], "ink")
        cv.rect(x, y + sh - 1, w, 1, "ink")


# ------------------------------------------------------------------ modes
def _booth(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="warm ceiling lamp over the desk", rim="cool CRT glow on the desk edge and the slabs",
              practicals=["door buttons", "wall clock", "CRT monitor"])

    def room(cv, t):
        _wall(cv, sc)
        _floor(cv, 300, 135, 200, "slate2", "violet0")
        cv.rect(-48, 300, W + 96, 2, "ink")
        cv.rect(98, 138, 74, 70, "slate3")                               # window
        cv.vgrad(101, 141, 68, 64, [(0, "navy"), (1, "violet0")])
        for k in range(3):
            cv.line([(108 + k * 18, 143), (100 + k * 18, 203)], "violet1")
        cv.rect(101, 172, 68, 2, "slate3")
        for px_, py_, c in ((74, 150, "teal"), (184, 154, "rust")):      # two abstract posters
            cv.rect(px_, py_, 16, 24, "cream0")
            cv.rect(px_ + 2, py_ + 2, 12, 12, c)
            cv.rect(px_ + 2, py_ + 16, 12, 2, "grey1")
            cv.rect(px_ + 2, py_ + 20, 8, 2, "grey1")
    sc.layer("room", room, depth=0.9)
    sc.info["perspective_floor"] = True
    sc.kind("ceiling beam", "wall panel", "floor tile", "window", "poster")

    def doors(cv, t):
        _doorway(cv, 6, 142, 48, 188, P("door_l", t), -1)
        _doorway(cv, 216, 142, 48, 188, P("door_r", t), 1)
        for bx in (58, 204):                                             # door and light buttons
            cv.rect(bx, 214, 9, 34, "slate1")
            cv.frame(bx, 214, 9, 34, "ink")
            cv.ellipse(bx + 4, 222, 3, 3, "red", outline="ink")
            cv.ellipse(bx + 4, 239, 3, 3, "cream1", outline="ink")
        for x, nm in ((30, "threat_l"), (240, "threat_r")):
            g = P(nm, t)
            slab = P("door_l" if x < 135 else "door_r", t)
            if g > 0.02 and slab < 0.6:
                _diamond(cv, x, 236, 15, "B" if x < 135 else "C", g)
    sc.layer("doors", doors, depth=1.0, static=False, twos=True)
    sc.kind("doorway", "steel slab", "door button", "threat token")
    for bx in (62, 208):
        sc.light((bx, 222), 10, "red", 0.5, flicker=0.05, seed=bx)

    def clock(cv, t):
        cv.rect(96, 106, 78, 22, "ink")
        cv.frame(96, 106, 78, 22, "slate3")
        lab = _hour_label(P("hour", t))
        _txt(cv, lab, 135, 111, color="orange", align="center")
    sc.layer("clock", clock, depth=0.9, static=False, twos=True)
    sc.kind("wall clock")

    def desk(cv, t):
        cv.poly([(40, 318), (230, 318), (252, 352), (18, 352)], "brown", outline="ink")
        cv.rect(18, 352, 234, 3, "umber")
        cv.rect(18, 355, 234, 92, "maroon")
        cv.frame(18, 355, 234, 92, "ink")
        cv.rect(22, 359, 226, 84, "soot")
        for xx in range(26, 246, 8):
            cv.rect(xx, 444, 4, 2, "umber")
        cv.rect(106, 266, 58, 54, "slate2")                               # CRT body
        cv.frame(106, 266, 58, 54, "ink")
        cv.rect(126, 318, 18, 4, "slate1")
        r = np.random.default_rng(int(t * 12) + 3)                         # screen static at 12 fps
        cv.rect(112, 272, 46, 32, "teal")
        for _ in range(40):
            cv.px(112 + int(r.integers(0, 46)), 272 + int(r.integers(0, 32)), "sky")
        yy = 272 + int((t * 24) % 32)
        cv.rect(112, yy, 46, 1, "blue1")
        cv.rect(184, 304, 10, 14, "cream0")                               # paper cup and papers
        cv.rect(184, 304, 10, 2, "rust")
        cv.poly([(198, 314), (222, 312), (224, 318), (200, 320)], "grey4", outline="grey1")
        cx, cy = 66, 300                                                  # desk fan
        cv.rect(cx - 2, cy + 4, 4, 14, "slate3")
        cv.rect(cx - 8, cy + 16, 16, 3, "slate1")
        cv.ellipse(cx, cy, 13, 13, None, outline="grey1")
        a = t * 9.0
        for k in range(3):
            ang = a + k * 2.094
            cv.poly([(cx, cy), (cx + 11 * math.cos(ang), cy + 11 * math.sin(ang)),
                     (cx + 11 * math.cos(ang + 0.6), cy + 11 * math.sin(ang + 0.6))], "grey3")
        cv.ellipse(cx, cy, 2, 2, "ink")
        if P("panel") == "plan":
            _plan(cv, P, t)
        else:
            _txt(cv, "POWER", 30, 364)
            _battery(cv, 30, 384, 86, 26, P("power", t) / 100.0)
            _txt(cv, "USAGE", 140, 364)
            _usage(cv, 140, 386, P("usage", t), bw=20, bh=22)
    sc.layer("desk", desk, depth=1.1, static=False, twos=True)
    sc.kind("desk", "CRT monitor", "desk fan", "paper cup", "battery", "usage bar")
    sc.secondary("fan blades", "CRT static", "rolling scanline")
    sc.light((135, 250), 90, "gold", 0.3, flicker=0.06, seed=3)
    _swing_bulb(sc, 70, 104, 42, period=2.6, amp=0.42)
    sc.light((135, 290), 46, "sky", 0.35, flicker=0.12, seed=5)
    sc.particles("dust", (60, 150, 150, 160), 60, vel=(1.5, 3.0), life=5, colors=("gold", "cream0"), sway=(3, 0.4),
                 depth=1.0, twinkle=0.3, size=2)
    sc.vignette(0.16, "navy")
    sc.anchor("subject", (135, 300))
    sc.anchor("power", (72, 396))
    sc.anchor("usage", (180, 396))
    sc.anchor("clock", (135, 117))
    sc.anchor("door_l", (30, 236))
    sc.anchor("door_r", (240, 236))
    sc.anchor("monitor", (135, 290))
    pts = _plan_pts(P("milestones"))
    sc.anchor("plan", (135, 400))
    sc.anchor("plan_end", pts[-1])
    sc.value("power", lambda t: float(P("power", t)))
    sc.value("hour", lambda t: float(P("hour", t)))
    sc.subject(lambda t: (8, 140, 262, 446))
    sc.inside("crt", lambda t: (106, 266, 164, 320), (18, 250, 252, 352))
    sc.inside("left slab", lambda t: (6, 142, 54, 142 + 188 * P("door_l", t)), (0, 140, 60, 332))
    sc.inside("right slab", lambda t: (216, 142, 264, 142 + 188 * P("door_r", t)), (210, 140, 270, 332))


def _plan_pts(ms):
    xs = [32 + 40 * i for i in range(6)]
    vals = [100] + list(ms)[:5]
    return [(x, 436 - 0.62 * v) for x, v in zip(xs, vals)]


def _plan(cv, P, t):
    """Milestone graph on the desk front: 12 AM 100%, then the plan's battery at 1 AM..5 AM."""
    pts = _plan_pts(P("milestones"))
    for x, _ in pts:
        cv.rect(int(x), 432, 1, 6, "grey1")
    cv.rect(30, 437, 214, 1, "grey1")
    prog = max(0.0, min(1.0, P("plan", t))) * (len(pts) - 1)
    k = int(math.floor(prog))
    drawn = pts[:k + 1]
    if k < len(pts) - 1:
        f = prog - k
        (x0, y0), (x1, y1) = pts[k], pts[k + 1]
        drawn = drawn + [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)]
    if len(drawn) > 1:
        cv.line(drawn, "ink", 3)
        cv.line(drawn, "gold", 1)
    ms = list(P("milestones"))
    for i, (x, y) in enumerate(pts[1:k + 1], start=1):
        cv.rect(int(x) - 2, int(y) - 2, 5, 5, "orange")
        _txt(cv, str(ms[i - 1]), int(x), int(y) - 15, color="cream1", align="center")
    cv.rect(int(pts[0][0]) - 2, int(pts[0][1]) - 2, 5, 5, "green2")


def _meters(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="work lamp from the upper left", rim="green glow of the cells on the panel edges",
              practicals=["status LEDs", "panel clock"])
    hour_s = float(P("hour_s"))

    def t_s(t):
        return max(0.0, min(1.0, P("night", t))) * 6 * hour_s

    def panel(cv, t):
        cv.rect(-48, -48, W + 96, 576, "violet0")
        cv.rect(14, 102, 242, 368, "slate1")
        cv.frame(14, 102, 242, 368, "ink")
        for x in (20, 248):
            for y in range(110, 466, 40):
                cv.ellipse(x, y, 2, 2, "slate3")
        for x in (6, 262):                                                # conduits
            cv.rect(x - 3, -48, 6, 576, "slate2")
            cv.rect(x - 3, -48, 1, 576, "grey0")
        for yy in range(108, 456, 6):                                       # brushed plate grooves
            cv.rect(16, yy, 238, 1, "slate2")
        for x in range(30, 250, 40):
            cv.rect(x, 104, 1, 350, "slate0")
    sc.layer("panel", panel, depth=0.8)
    sc.kind("panel plate", "rivet", "conduit", "hazard strip")

    def cells(cv, t):
        p = _power_at(sc, t_s(t)) / 100.0
        for x, lab in ((44, "NIGHT 5"), (154, "NIGHT 6")):
            cv.rect(x - 2, 152, 84, 236, "ink")
            cv.rect(x - 6, 148, 84, 236, "slate0")
            _battery(cv, x, 156, 72, 220, p, horizontal=False)
            fill_top = 156 + 220 - 2 - int(round(216 * p))
            for yy in range(160, fill_top - 2, 11):                          # empty-cell gridlines
                cv.rect(x + 3, yy, 66, 1, "slate1")
            for k in range(4):                                               # drain chevrons scroll down
                cy = 162 + ((t * 34 + k * 26) % max(1, fill_top - 172))
                if cy < fill_top - 10:
                    cv.line([(x + 20, cy), (x + 36, cy + 10), (x + 52, cy)], "red", 3)
            for yy in range(160, 372, 22):                                   # side scale ticks
                cv.rect(x - 5, yy, 3, 1, "grey3")
            _txt(cv, lab, x + 36, 392, align="center")
        cv.rect(92, 112, 86, 24, "ink")
        cv.frame(92, 112, 86, 24, "slate3")
        _txt(cv, _hour_label(t_s(t) / hour_s), 135, 118, color="orange", align="center")
        for i in range(10):                                               # status LEDs blink
            on = (int(t * 4) + i * 3) % 7 < 3
            cv.rect(30 + i * 22, 142, 4, 3, "green2" if on else "green0")
    sc.layer("cells", cells, depth=1.0, static=False, twos=True)
    sc.kind("battery cell", "cell plinth", "night label", "panel clock", "status LED")
    sc.secondary("LED blink", "cell level", "drain chevrons")
    sc.light((40, 150), 70, "gold", 0.22, seed=2)
    _swing_bulb(sc, 135, 100, 30, period=2.4, amp=0.4)
    for x in (80, 190):
        sc.light((x, 300), 60, "green2", 0.25, gate=lambda t: _power_at(sc, t_s(t)) / 100.0, seed=x)
    sc.particles("motes", (20, 140, 230, 300), 26, vel=(0.5, -2.0), life=7, colors=("grey3", "cream0"), depth=1.2, twinkle=0.4)

    def top(x, t):
        p = _power_at(sc, t_s(t)) / 100.0
        return (x + 36, 156 + 220 - 2 - 216 * p)
    sc.anchor("cell5_top", lambda t: top(44, t))
    sc.anchor("cell6_top", lambda t: top(154, t))
    sc.anchor("subject", (135, 270))
    sc.anchor("clock", (135, 124))
    sc.value("power5", lambda t: _power_at(sc, t_s(t)))
    sc.value("power6", lambda t: _power_at(sc, t_s(t)))
    sc.value("power", lambda t: _power_at(sc, t_s(t)))
    sc.value("hour", lambda t: t_s(t) / hour_s)
    def fill_top(t):
        return 156 + 220 - 2 - 216 * _power_at(sc, t_s(t)) / 100.0
    sc.subject(lambda t: (38, 148, 232, 404),
               parts=lambda t: [(44, fill_top(t), 116, 376), (154, fill_top(t), 226, 376), (40, 390, 230, 404)])
    sc.inside("cell 5", lambda t: (44, 156, 116, 376), (14, 102, 256, 470))
    sc.inside("cell 6", lambda t: (154, 156, 226, 376), (14, 102, 256, 470))

    def cables(cv, t):                                                    # foreground ledge and cable bundle
        cv.rect(-48, 442, W + 96, 88, "slate0")
        cv.rect(-48, 442, W + 96, 2, "slate3")
        for xx in range(-48, W + 48, 12):
            cv.poly([(xx, 466), (xx + 6, 466), (xx + 12, 456), (xx + 6, 456)], "gold")
        for k, c in enumerate(("ink", "slate1", "maroon", "slate2")):
            cv.line([(-48, 440 + k * 5), (40, 432 + k * 5), (90, 470 + k * 5), (130, 528)], c, 4)
    sc.layer("cables", cables, depth=1.3)
    sc.kind("cable")


def _switch(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="bare bulb over the breaker wall", rim="amber spill from the lit usage bars",
              practicals=["usage lamps", "toggle lamps"])
    spare0, idle = float(P("spare0")), float(P("idle_s"))

    def spare(t):
        return spare0 * (1 - max(0.0, min(1.0, P("spend", t))))

    def wall(cv, t):
        cv.rect(-48, -48, W + 96, 576, "soot")
        cv.bricks(-48, 100, W + 96, 330, 18, 8, ["maroon", "umber", "rose"], "soot", sc.rng("bricks"))
        cv.rect(-48, 430, W + 96, 100, "slate1")
        cv.rect(-48, 430, W + 96, 2, "grey0")
        cv.rect(16, 140, 132, 290, "slate2")                               # breaker cabinet
        cv.frame(16, 140, 132, 290, "ink")
        cv.rect(20, 144, 124, 282, "slate3")
        for yy in range(150, 424, 9):
            cv.rect(22, yy, 120, 1, "grey0")
    sc.layer("wall", wall, depth=0.85)
    sc.kind("brick", "cabinet", "floor strip")

    def gear(cv, t):
        for i, (lab, nm) in enumerate((("DOOR", "door_on"), ("MONITOR", "monitor_on"))):
            y = 154 + i * 66
            on = P(nm, t) > 0.5
            _txt(cv, lab, 28, y)
            cv.rect(30, y + 18, 44, 22, "ink")
            cv.frame(30, y + 18, 44, 22, "grey1")
            kx = 52 if on else 32
            cv.rect(kx, y + 20, 20, 18, "orange" if on else "grey1")
            cv.ellipse(108, y + 29, 8, 8, "gold" if on else "slate0", outline="ink")
        _txt(cv, "USAGE", 28, 300)
        _usage(cv, 28, 320, P("usage", t), bw=24, bh=26)
        cv.rect(175, 133, 70, 300, "ink")
        cv.rect(170, 128, 70, 300, "slate0")                               # spare tube
        cv.frame(170, 128, 70, 300, "ink")
        frac = spare(t) / spare0
        fh = int(round(284 * frac))
        cv.rect(176, 136, 58, 284, "navy")
        for yy in range(142, 420, 14):
            cv.rect(178, yy, 54, 1, "indigo")
            cv.rect(176, yy, 6, 1, "slate3")
        if fh > 0:
            col = "gold" if frac > 0.3 else "red"
            cv.rect(176, 136 + 284 - fh, 58, fh, col)
            cv.rect(176, 136 + 284 - fh, 58, 2, "cream1")
            for k in range(4):                                             # bubbles rise in the fill
                by = 136 + 284 - ((t * 30 + k * 71) % max(1, fh))
                cv.rect(186 + k * 12, int(by), 2, 2, "cream0")
        _txt(cv, "SPARE", 205, 434, align="center")
        _txt(cv, f"OF {spare0:.0f}%", 205, 448, align="center")
        u = P("usage", t)
        for k in range(6):                                                 # current dots along the wire
            ph = (t * (0.6 + 0.6 * max(0.0, u - 1)) + k / 6.0) % 1.0
            x = 136 + ph * 34
            cv.rect(int(x), 332, 3, 3, "gold" if u > 1.5 else "grey1")
        cv.rect(136, 333, 34, 1, "slate3")
        gx, gy = 82, 396                                                   # needle gauge follows the usage
        cv.ellipse(gx, gy, 22, 16, "cream0", outline="ink")
        for k in range(7):
            a = math.pi * (1.1 + 0.8 * k / 6)
            cv.px(int(gx + 18 * math.cos(a)), int(gy + 13 * math.sin(a)), "ink")
        a = math.pi * (1.15 + 0.7 * (u - 1) / 3 + 0.03 * math.sin(t * 11))
        cv.line([(gx, gy), (gx + 17 * math.cos(a), gy + 12 * math.sin(a))], "red", 2)
        cv.ellipse(gx, gy, 2, 2, "ink")
    sc.layer("gear", gear, depth=1.0, static=False, twos=True)
    sc.kind("toggle", "toggle lamp", "usage lamp", "spare tube", "current dot")
    sc.secondary("bubbles", "current dots", "needle")
    sc.light((84, 150), 70, "gold", 0.25, flicker=0.05, seed=4)
    _swing_bulb(sc, 150, 100, 40, period=2.0, amp=0.45)
    sc.light((80, 333), 50, "orange", 0.3, gate=lambda t: max(0.0, P("usage", t) - 1) / 3.0)
    sc.particles("dust", (20, 120, 230, 300), 24, vel=(0.4, 1.5), life=7, colors=("grey3", "gold"), depth=1.2, twinkle=0.3)
    sc.anchor("tube_top", lambda t: (205, 136 + 284 - 284 * spare(t) / spare0))
    sc.anchor("meter", (80, 333))
    sc.anchor("subject", (130, 280))
    sc.value("spare", spare)
    sc.value("spend_min", lambda t: (spare0 - spare(t)) * idle / 60.0)
    sc.subject(lambda t: (20, 128, 240, 430),
               parts=lambda t: [(26, 150, 120, 290), (26, 296, 128, 350), (60, 378, 106, 414),
                                (176, 136 + 284 - 284 * spare(t) / spare0, 234, 420)])

    def tools(cv, t):                                                     # foreground toolbox and cable coil
        cv.rect(-48, 458, W + 96, 70, "slate0")
        cv.rect(-48, 458, W + 96, 1, "grey0")
        cv.rect(-48, 436, 120, 92, "red")
        cv.rect(-48, 436, 120, 4, "salmon")
        cv.rect(2, 428, 30, 8, "slate1")
        cv.rect(-48, 462, 120, 2, "maroon")
        cv.ellipse(258, 482, 30, 16, None, outline="ink")
        cv.ellipse(258, 482, 24, 12, None, outline="slate1")
        cv.ellipse(258, 482, 18, 9, None, outline="ink")
    sc.layer("tools", tools, depth=1.3)
    sc.kind("toolbox", "cable coil", "needle gauge")
    sc.inside("tube fill", lambda t: (176, 136, 234, 420), (170, 128, 240, 428))


def _rates(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="CRT screen light", rim="desk lamp edge on the bezel", practicals=["CRT screen"])
    r5, r6 = [float(x) for x in P("rates5")], [float(x) for x in P("rates6")]
    k = 196.0 / max(r5 + r6)
    names = ["A STAGE", "B LEFT", "C RIGHT", "D HALL"]

    def rv(t):
        return max(0.0, min(1.0, P("reveal", t)))

    def bezel(cv, t):
        cv.rect(-48, -48, W + 96, 576, "violet0")
        cv.rect(-48, 450, W + 96, 80, "umber")                             # desk edge
        cv.rect(-48, 450, W + 96, 2, "brown")
        cv.rect(4, 100, 262, 352, "navy")
        cv.frame(4, 100, 262, 352, "ink")
        cv.rect(4, 100, 262, 1, "slate1")
        cv.rect(250, 430, 8, 8, "green2")
    sc.layer("bezel", bezel, depth=0.9)

    def screen(cv, t):
        cv.rect(12, 108, 246, 334, "violet0")
        for y in range(108, 442, 2):
            cv.rect(12, y, 246, 1, "indigo")
        for x in range(20, 258, 16):
            cv.rect(x, 108, 1, 334, "violet1")
        for y in range(116, 442, 16):
            cv.rect(12, y, 246, 1, "violet1")
        roll = 108 + int((t * 40) % 334)
        cv.rect(12, roll, 246, 2, "violet1")
        band = 108 + int((t * 70 + 160) % 326)
        for yy in range(band, min(442, band + 8), 2):
            cv.rect(12, yy, 246, 1, "violet1")
        for i in range(4):
            y0 = 122 + i * 72
            _txt(cv, names[i], 20, y0)
            g = rv(t)
            w5, w6 = int(round(r5[i] * k * g)), int(round(r6[i] * k * g))
            cv.rect(22, y0 + 20, max(1, w5), 14, "ink")
            cv.rect(22, y0 + 38, max(1, w6), 14, "ink")
            cv.rect(20, y0 + 18, max(1, w5), 14, "sky")
            cv.rect(20, y0 + 18, max(1, w5), 2, "blue1")
            cv.rect(20, y0 + 36, max(1, w6), 14, "orange")
            cv.rect(20, y0 + 36, max(1, w6), 2, "gold")
            for w_, r_, yy in ((w5, r5[i], y0 + 18), (w6, r6[i], y0 + 36)):
                if w_ > 12:
                    n_ = max(1, int(round(r_)))
                    for j in range(n_):
                        px_ = 20 + ((t * 70.0 + j * (w_ - 6) / n_) % (w_ - 6))
                        cv.rect(int(px_), yy + 3, 4, 8, "cream1")
        cv.rect(20, 418, 12, 12, "sky")
        _txt(cv, "N5", 38, 419)
        cv.rect(140, 418, 12, 12, "orange")
        _txt(cv, "N6", 158, 419)
        r = np.random.default_rng(int(t * 12) + 11)
        for _ in range(70):
            cv.px(12 + int(r.integers(0, 246)), 108 + int(r.integers(0, 334)), "blue0")
    sc.layer("screen", screen, depth=1.0, static=False, twos=True)
    sc.kind("bezel", "desk edge", "scanline", "N5 bar", "N6 bar", "row label", "legend", "power LED", "static")
    sc.secondary("rolling scanline", "static", "bars growing", "rate pips")

    def fore(cv, t):
        cv.poly([(-48, 446), (318, 446), (318, 528), (-48, 528)], "slate0")   # keyboard edge
        for row in range(4):
            for xx in range(-40 + row * 4, 310, 14):
                cv.rect(xx, 456 + row * 9, 11, 7, "slate2")
                cv.rect(xx, 456 + row * 9, 11, 1, "slate3")
    sc.layer("keyboard", fore, depth=1.3)
    sc.kind("keyboard key", "keyboard")
    sc.light((135, 270), 120, "sky", 0.18, flicker=0.08, seed=9)
    sc.particles("screen_dust", (20, 120, 230, 300), 20, vel=(0.3, -0.8), life=8, colors=("blue1", "cream0"), depth=1.25, twinkle=0.5)
    sc.anchor("total5", (60, 424))
    sc.anchor("total6", (180, 424))
    sc.anchor("subject", (135, 270))
    sc.value("sum5", lambda t: sum(r5) * rv(t))
    sc.value("sum6", lambda t: sum(r6) * rv(t))
    sc.subject(lambda t: (12, 108, 258, 442),
               parts=lambda t: [(16, 120 + i * 72, 240, 172 + i * 72) for i in range(4)])
    sc.inside("screen", lambda t: (12, 108, 258, 442), (4, 100, 266, 452))


def _dice(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="desk lamp from the upper left", rim="orange spill from the lit ladder cells",
              practicals=["desk lamp", "ladder cells"])
    rolls = [int(x) for x in P("rolls")]
    every, t0 = float(P("roll_every")), float(P("roll_t0"))

    def state(t):
        """-> (index of the last landed roll or -1, seconds since it landed, tumbling?)"""
        k = int(math.floor((t - t0) / every)) if t >= t0 else -1
        k = min(k, len(rolls) - 1)
        since = t - (t0 + k * every) if k >= 0 else 0.0
        tumble = (t < t0) or (since > every * 0.4 and k < len(rolls) - 1)
        return k, since, tumble

    def room(cv, t):
        cv.rect(-48, -48, W + 96, 300, "violet1")
        cv.speckle(-48, 96, W + 96, 200, ("violet0",), 0.03, sc.rng("dw"))
        cv.rect(-48, 250, W + 96, 3, "maroon")
        _floor(cv, 253, 120, 150, "green0", "teal", tile=40)
        cv.speckle(-48, 254, W + 96, 280, ("green1",), 0.04, sc.rng("felt"))
        cv.rect(-48, 253, W + 96, 1, "ink")
        for yy in range(108, 248, 12):                                    # wallpaper
            for xx in range(-44 + (6 if (yy // 12) % 2 else 0), W + 48, 12):
                cv.px(xx, yy, "mauve")
                cv.px(xx, yy + 1, "violet0")
    sc.layer("room", room, depth=0.85)
    sc.info["perspective_floor"] = True
    sc.kind("wall", "felt tile")

    def shelf(cv, t):
        cv.rect(14, 160, 70, 4, "brown")
        for i, (h_, c) in enumerate(((22, "teal"), (18, "rust"), (24, "ochre"), (16, "green1"), (20, "rose"))):
            cv.rect(18 + i * 12, 160 - h_, 10, h_, c)
            cv.rect(18 + i * 12, 160 - h_, 10, 2, "cream0")
    sc.layer("shelf", shelf, depth=0.9)
    sc.kind("shelf", "book")

    big = P("focus") == "ladder"
    LX, LY, CELL, LW = (122, 130, 15, 96) if big else (196, 140, 14, 46)
    DX, DY, DR = (58, 240, 24) if big else (96, 270, 32)

    def die_and_ladder(cv, t):
        ai = float(P("ai", t))
        thr = int(math.floor(ai + 1e-6))
        k, since, tumble = state(t)
        x0, y0, cell = LX, LY, CELL
        for n in range(1, 21):
            y = y0 + (20 - n) * cell
            col = "orange" if n <= thr else "grey0"
            cv.rect(x0, y, LW, cell - 2, col)
            cv.rect(x0, y, LW, 1, "gold" if n <= thr else "grey0")
        _txt(cv, "20", x0 + LW // 2, y0 - 14, align="center")
        _txt(cv, "1", x0 + LW // 2, y0 + 20 * cell + 2, align="center")
        ty = y0 + (20 - thr) * cell - 1
        cv.rect(x0 - 10, ty, LW + 20, 2, "cream1")
        _txt(cv, "AI", x0 - 14, ty - 6, align="right")
        if k >= 0 and not tumble:
            n = rolls[k]
            y = y0 + (20 - n) * cell
            if int(t * 8) % 2 == 0 or since > 0.6:
                cv.frame(x0 - 2, y - 1, LW + 4, cell + 1, "cream1")
        cx, cy, r = DX, DY, DR                                            # the die
        if tumble:
            ang = t * 7.0
            face = int((t * 13) % 20) + 1
            jump = abs(math.sin(t * 9.0)) * 10
        else:
            ang, face, jump = 0.0, rolls[k] if k >= 0 else 1, 0.0
        cy2 = cy - jump
        cv.ellipse(cx, cy + r - 2, r - 6, 6, "ink")
        pts = [(cx + r * math.cos(ang + i * math.pi / 3 + math.pi / 6), cy2 + r * math.sin(ang + i * math.pi / 3 + math.pi / 6))
               for i in range(6)]
        cv.poly(pts, "cream0", outline="ink")
        tri = [(cx + 0.55 * r * math.cos(ang - math.pi / 2 + i * 2.094), cy2 + 0.55 * r * math.sin(ang - math.pi / 2 + i * 2.094))
               for i in range(3)]
        for i in range(6):
            cv.line([pts[i], tri[(i + 1) // 2 % 3]], "grey2")
        cv.poly(tri, "cream1", outline="grey2")
        cv.poly([pts[3], pts[4], tri[2]], "grey3")
        _txt(cv, str(face), cx, int(cy2) - 5, color="navy", align="center", outline="cream1")
        if k >= 0 and not tumble and P("outcome"):
            move = rolls[k] <= thr
            _plate_txt(cv, "MOVE" if move else "STAY", cx, cy + r + 18, "orange" if move else "cream1")
    sc.layer("die", die_and_ladder, depth=1.0, static=False, twos=True)
    sc.kind("die face", "die facet", "ladder cell", "threshold line", "outcome label", "shadow")
    sc.secondary("die tumble", "landing flash")
    for i in range(len(rolls)):
        sc.event(t0 + i * every, "die lands")
    sc.light((DX, DY - 10), 70, "gold", 0.4, flicker=0.04, seed=6)
    sc.light((LX + LW // 2, 330), 60, "orange", 0.25, gate=lambda t: float(P("ai", t)) / 20.0)
    sc.particles("dust", (10, 120, 160, 200), 24, vel=(1.0, 1.5), life=6, colors=("gold", "cream0"), depth=1.2, twinkle=0.3)
    sc.anchor("die", (DX, DY))
    sc.anchor("ladder", (LX + LW // 2, LY + 10 * CELL))
    sc.anchor("threshold", lambda t: (LX, LY + (20 - int(math.floor(float(P("ai", t)) + 1e-6))) * CELL))
    sc.anchor("subject", (150, 280))
    sc.value("ai", lambda t: float(P("ai", t)))
    sc.value("chance", lambda t: 5.0 * int(math.floor(float(P("ai", t)) + 1e-6)))
    sc.value("chance_start", lambda t: 5.0 * int(math.floor(float(P("ai", t)) + 1e-6)))
    sc.value("last_roll", lambda t: float(rolls[max(0, state(t)[0])]))
    if big:
        sc.subject(lambda t: (LX - 2, LY - 4, LX + LW + 2, LY + 20 * CELL + 2),
                   parts=lambda t: [(LX - 2, LY - 4, LX + LW + 2, LY + 20 * CELL + 2), (DX - DR, DY - DR, DX + DR, DY + DR)])
    else:
        sc.subject(lambda t: (46, 126, 244, 420),
                   parts=lambda t: [(50, 206, 142, 318), (194, 126, 244, 422)])

    def notes(cv, t):                                                     # foreground table edge, notepad and pencil
        cv.rect(-48, 438, W + 96, 90, "brown")
        cv.rect(-48, 438, W + 96, 3, "ochre")
        for yy in range(446, 528, 7):
            cv.rect(-48, yy, W + 96, 1, "umber")
        cv.poly([(-48, 414), (72, 402), (92, 528), (-48, 528)], "cream1", outline="grey2")
        for k in range(7):
            cv.line([(-40, 424 + k * 10), (74, 412 + k * 10)], "blue1")
        cv.line([(70, 470), (120, 440)], "gold", 3)
        cv.line([(118, 441), (124, 437)], "ink", 3)
    sc.layer("notes", notes, depth=1.3)

    def mug(cv, t):
        cv.rect(250, 352, 70, 176, "teal")
        cv.rect(250, 352, 70, 4, "sky")
        cv.rect(250, 352, 3, 176, "green0")
        cv.ellipse(285, 354, 35, 5, "ink")
    sc.layer("mug", mug, depth=1.3)
    sc.kind("notepad", "pencil", "mug")
    sc.inside("die", lambda t: (DX - DR + 4, DY - DR - 10, DX + DR - 4, DY + DR + 10), (0, 150, 190, 330))


def _hall(sc):
    P = sc.P
    sc.calm_y = 104
    vx, vy = 135, 236
    sc.lights(key="flickering ceiling lamps down the hall", rim="warm booth light on the doorframe",
              practicals=["hall lamps", "exit sign"])
    costs = [float(c) for c in P("knock_costs")]
    spare0 = float(P("spare0"))

    def cost(t):
        n = max(0, min(len(costs), int(math.floor(float(P("knocks", t)) + 1e-6))))
        return sum(costs[:n]), n

    def hall(cv, t):
        cv.rect(-48, -48, W + 96, 576, "indigo")
        _floor(cv, vy + 4, vx, vy, "slate2", "violet0", tile=30)
        cv.poly([(-48, -48), (vx - 18, vy - 30), (vx - 18, vy + 4), (-48, 528)], "violet1")     # left wall
        cv.poly([(318, -48), (vx + 18, vy - 30), (vx + 18, vy + 4), (318, 528)], "mauve")       # right wall
        cv.poly([(-48, -48), (318, -48), (vx + 18, vy - 30), (vx - 18, vy - 30)], "violet0")    # ceiling
        cv.rect(vx - 18, vy - 30, 36, 34, "navy")                                              # far end
        for s in (0.2, 0.35, 0.55, 0.8):                                                         # receding frames
            def at(px_, py_):
                return (vx + (px_ - vx) * s, vy + (py_ - vy) * s)
            a, b, c, d = at(-48, -48), at(318, -48), at(318, 528), at(-48, 528)
            cv.line([a, d], "violet0")
            cv.line([b, c], "maroon")
        for s, colr in ((0.45, "teal"), (0.7, "rust")):                                         # posters
            x0, x1 = vx + (-30 - vx) * s, vx + (-30 - vx) * (s + 0.08)
            cv.poly([(x0, vy - 60 * s), (x1, vy - 60 * (s + 0.08)), (x1, vy + 20 * (s + 0.08)), (x0, vy + 20 * s)], colr)
        cv.rect(vx - 8, vy - 26, 16, 6, "green1")
    sc.layer("hall", hall, depth=0.7)
    sc.info["perspective_floor"] = True
    sc.kind("hall wall", "hall floor", "door frame", "poster", "exit sign")

    def lamps(cv, t):
        for i, s in enumerate((0.14, 0.24, 0.36, 0.48)):
            on = (int(t * 12) * 7 + i * 13) % 17 > 2
            x, y = vx, vy + (-48 - vy) * s
            cv.rect(int(x - 14 * s * 2), int(y), int(28 * s * 2), max(2, int(5 * s)), "cream1" if on else "slate3")
    sc.layer("lamps", lamps, depth=0.75, static=False, twos=True)
    sc.kind("ceiling lamp")
    for i, s in enumerate((0.24, 0.36, 0.48)):
        sc.light((vx, vy + (-48 - vy) * s + 6), 30 * s + 14, "cream0", 0.25, flicker=0.25, seed=i + 1, depth=0.75)

    def runner(cv, t):
        r = max(0.0, min(1.0, float(P("run", t))))
        if r <= 0 or float(P("door", t)) > 0.98:
            return
        s = 0.12 + 0.88 * r ** 2
        x, y = vx, vy + 4 + (430 - vy) * s * 0.55
        h, w = 150 * s, 46 * s
        for k in range(1, 4):                                             # speed lines behind
            cv.rect(int(x - w / 2 - 6 * k), int(y - h * 0.7 + k * 6), int(4 + 3 * s), 1, "rose")
            cv.rect(int(x + w / 2 + 6 * k - 4), int(y - h * 0.6 + k * 7), int(4 + 3 * s), 1, "rose")
        cv.poly([(x, y - h), (x + w / 2, y - h * 0.55), (x + w * 0.3, y), (x - w * 0.3, y), (x - w / 2, y - h * 0.55)],
                "rust", outline="ink")
        cv.poly([(x, y - h * 0.85), (x + w * 0.25, y - h * 0.55), (x, y - h * 0.2), (x - w * 0.25, y - h * 0.55)], "orange")
        cv.rect(int(x - w * 0.2), int(y - h * 0.72), max(1, int(w * 0.12)), max(1, int(h * 0.03)), "gold")
        cv.rect(int(x + w * 0.08), int(y - h * 0.72), max(1, int(w * 0.12)), max(1, int(h * 0.03)), "gold")
        if s > 0.5:
            _plate_txt(cv, "D", int(x), int(y - h * 0.5), "cream1")
    sc.layer("runner", runner, depth=1.0, static=False, twos=False)
    sc.kind("sprinter", "speed line")
    sc.secondary("sprinter run", "lamp flicker")

    def frame_(cv, t):
        d = max(0.0, min(1.0, float(P("door", t))))
        sh = int(round(320 * d))
        if sh > 0:
            cv.rect(30, 132, 210, sh, "grey1")
            for xx in range(56, 240, 26):
                cv.rect(xx, 132, 1, sh, "grey0")
            for yy in range(140, 132 + sh, 14):
                cv.rect(30, yy, 210, 1, "grey0")
                for xx in range(36, 236, 20):
                    cv.px(xx, yy + 4, "grey3")
            cv.rect(80, 132, 2, sh, "grey0")
            cv.rect(188, 132, 2, sh, "grey0")
            if sh > 120:
                cv.rect(30, 220, 210, 10, "slate1")
                for xx in range(30, 240, 14):
                    cv.rect(xx, 222, 7, 6, "gold")
            cv.rect(30, 132 + sh - 10, 210, 10, "gold")
            for xx in range(30, 240, 12):
                cv.poly([(xx, 132 + sh), (xx + 6, 132 + sh), (xx + 12, 132 + sh - 10), (xx + 6, 132 + sh - 10)], "ink")
            c, n = cost(t)
            for j in range(n):                                            # dents from each knock
                cx_, cy_ = 100 + j * 36, 250 + (j % 2) * 30
                cv.ellipse(cx_, cy_, 9, 6, "grey0", outline="slate1")
                cv.line([(cx_ - 12, cy_ - 8), (cx_ - 4, cy_ - 3)], "slate1")
        cv.rect(-48, 128, 78, 420, "soot")                                # booth doorframe, near
        cv.rect(240, 128, 78, 420, "soot")
        for yy in range(136, 452, 10):
            cv.rect(-48, yy, 74, 1, "violet0")
            cv.rect(244, yy, 74, 1, "violet0")
        cv.rect(26, 128, 4, 400, "gold")
        cv.rect(240, 128, 4, 400, "gold")
        cv.rect(-48, 452, W + 96, 80, "umber")
        cv.rect(-48, 452, W + 96, 2, "brown")
        c, n = cost(t)                                                    # spare bar
        left = max(0.0, spare0 - c)
        cv.rect(30, 106, 210, 16, "ink")
        cv.frame(30, 106, 210, 16, "grey3")
        fw = int(round(206 * left / spare0))
        if fw > 0:
            blink = n >= len(costs) and int(t * 6) % 2 == 0
            cv.rect(32, 108, fw, 12, "cream1" if blink else ("gold" if left / spare0 > 0.4 else "red"))
        _plate_txt(cv, "SPARE", 36, 128, "cream1", align="left")
    sc.layer("frame", frame_, depth=1.15, static=False, twos=True)
    sc.kind("steel slab", "dent", "booth doorframe", "spare bar")
    sc.light((20, 320), 60, "gold", 0.2, seed=12)
    sc.light((135, 280), 90, "cream0", 0.35, seed=13, gate=lambda t: float(P("door", t)))
    sc.particles("dust", (40, 140, 190, 260), 26, vel=(0.5, 1.0), life=7, colors=("grey3", "cream0"), depth=1.2, twinkle=0.4)
    sc.anchor("slab", (135, 260))
    sc.anchor("bar_end", lambda t: (32 + 206 * max(0.0, spare0 - cost(t)[0]) / spare0, 114))
    sc.anchor("sprinter", (135, 330))
    sc.anchor("subject", (135, 300))
    sc.value("spare_left", lambda t: max(0.0, spare0 - cost(t)[0]))
    sc.value("knock_cost", lambda t: cost(t)[0])
    def slab_edge(t):
        return 132 + 320 * max(0.0, min(1.0, float(P("door", t))))
    sc.subject(lambda t: (30, 128, 240, 452),
               parts=lambda t: [(30, slab_edge(t) - 12, 240, slab_edge(t))] + [(88 + j * 36, 240 + (j % 2) * 30, 112 + j * 36, 262 + (j % 2) * 30) for j in range(cost(t)[1])])
    sc.inside("slab", lambda t: (30, 132, 240, 132 + 320 * float(P("door", t))), (26, 128, 244, 456))


def _cum_rolls(ai, iv, hour_s, t_s):
    """Expected movement rolls won after t_s seconds of the night (piecewise by hour)."""
    total, left = 0.0, t_s
    for h in range(6):
        if left <= 0:
            break
        dt = min(hour_s, left)
        total += sum(dt / iv[i] * ai[h][i] / 20.0 for i in range(4))
        left -= dt
    return total


def _race(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="one warm lamp over each desk", rim="CRT glow on the slabs", practicals=["door flashes", "clocks"])
    hour_s = float(P("hour_s"))
    iv = [float(x) for x in P("intervals")]
    ai5, ai6 = P("ai5"), P("ai6")
    tmax = float(P("tally_max"))

    def t_s(t):
        return max(0.0, min(1.0, float(P("night", t)))) * 6 * hour_s

    def n_of(side, t):
        return _cum_rolls(ai5 if side == 0 else ai6, iv, hour_s, t_s(t))

    def bg(cv, t):
        cv.rect(-48, -48, W + 96, 576, "indigo")
        for side in (0, 1):
            ox = side * 135
            cv.rect(ox + 4, 128, 127, 120, "mauve")
            for x in range(ox + 8, ox + 131, 14):
                cv.rect(x, 128, 1, 120, "violet0")
            _floor(cv, 248, ox + 67, 200, "slate2", "violet0", tile=26)
        cv.rect(-48, 300, W + 96, 230, "violet0")
        for yy in range(304, 470, 8):
            cv.rect(-48, yy, W + 96, 1, "indigo")
        cv.rect(133, 96, 4, 440, "ink")
    sc.layer("bg", bg, depth=0.85)
    sc.info["perspective_floor"] = True
    sc.kind("wall panel", "floor tile", "divider")

    def booths(cv, t):
        for side in (0, 1):
            ox = side * 135
            _txt(cv, "NIGHT 5" if side == 0 else "NIGHT 6", ox + 67, 106, color="cream1" if side == 0 else "gold", align="center")
            n = n_of(side, t)
            seg = int(n // 5)
            flash = (n / 5.0 - seg) < 0.35 and n > 1
            for j, x in enumerate((ox + 8, ox + 103)):
                cv.rect(x - 2, 156, 28, 94, "slate3")
                hit = flash and (seg + j) % 2 == 0
                cv.vgrad(x, 158, 24, 92, [(0, "navy"), (1, "rose" if hit else "indigo")])
                if hit:
                    _diamond(cv, x + 12, 196, 9, "B" if j == 0 else "C", 1.0)
            cv.poly([(ox + 28, 248), (ox + 106, 248), (ox + 114, 264), (ox + 20, 264)], "brown", outline="ink")
            cv.rect(ox + 52, 222, 30, 26, "slate2")
            cv.rect(ox + 55, 225, 24, 16, "teal")
            cv.rect(ox + 33, 134, 68, 18, "ink")
            _txt(cv, _hour_label(t_s(t) / hour_s), ox + 67, 139, color="orange", align="center")
            p = _power_at(sc, t_s(t)) / 100.0
            _battery(cv, ox + 16, 276, 98, 16, p)
            th = int(round(118 * min(1.0, n / tmax)))
            cv.rect(ox + 42, 322, 58, 124, "ink")
            cv.rect(ox + 38, 318, 58, 124, "indigo")
            cv.frame(ox + 38, 318, 58, 124, "slate3")
            for yy in range(440 - th, 440, 4):
                cv.rect(ox + 41, yy, 52, 3, "sky" if side == 0 else "orange")
            if th > 12:
                for j in range(2):
                    band = 440 - ((t * 90 + side * 17 + j * th / 2.0) % th)
                    cv.rect(ox + 41, int(band) - 7, 52, 7, "cream1")
        _plate_txt(cv, str(P("tag")), 135, 300, "cream1")
    sc.layer("booths", booths, depth=1.0, static=False, twos=True)

    def strip(cv, t):
        cv.rect(-48, 457, W + 96, 71, "umber")
        cv.rect(-48, 457, W + 96, 2, "brown")
        for xx in range(-40, 310, 18):
            cv.rect(xx, 470, 10, 3, "maroon")
    sc.layer("desk strip", strip, depth=1.3)
    sc.kind("desk strip")
    sc.kind("mini booth", "door flash", "threat token", "desk", "CRT", "clock", "battery", "tally segment", "header")
    sc.secondary("door flashes", "tally growing")
    for side in (0, 1):
        sc.light((side * 135 + 67, 210), 64, "gold", 0.45, flicker=0.05, seed=side + 20)
    sc.particles("dust", (10, 130, 250, 160), 30, vel=(0.5, 1.2), life=6, colors=("gold", "cream0"), depth=1.2, twinkle=0.35)

    def top(side, t):
        th = 118 * min(1.0, n_of(side, t) / tmax)
        return (side * 135 + 67, 440 - th)
    sc.anchor("tally5_top", lambda t: top(0, t))
    sc.anchor("tally6_top", lambda t: top(1, t))
    sc.anchor("subject", (135, 300))
    sc.value("rolls5", lambda t: n_of(0, t))
    sc.value("rolls6", lambda t: n_of(1, t))
    sc.value("power", lambda t: _power_at(sc, t_s(t)))
    sc.value("hour", lambda t: t_s(t) / hour_s)
    sc.subject(lambda t: (6, 104, 264, 466),
               parts=lambda t: [(4, 104, 131, 296), (139, 104, 266, 296), (38, 318, 96, 442), (173, 318, 231, 442)])
    _swing_bulb(sc, 135, 100, 22, period=2.3, amp=0.4, light=False)
    for side in (0, 1):
        sc.inside(f"tally {side}", lambda t, s=side: (s * 135 + 41, top(s, t)[1], s * 135 + 93, 440),
                  (side * 135 + 38, 318, side * 135 + 96, 442))


def _panel(sc):
    """Close-up of the desk-front power panel: one big battery, the clock, the usage bars."""
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="desk lamp from the upper left", rim="green glow of the battery on the plate edge",
              practicals=["battery glow", "clock", "usage lamps"])

    def back(cv, t):
        cv.rect(-48, -48, W + 96, 576, "violet0")
        for yy in range(110, 176, 12):
            for xx in range(-44 + (6 if (yy // 12) % 2 else 0), W + 48, 12):
                cv.px(xx, yy, "violet1")
        cv.rect(-48, 176, W + 96, 290, "maroon")
        cv.rect(-48, 176, W + 96, 3, "brown")
        cv.rect(10, 186, 250, 268, "mauve")
        cv.frame(10, 186, 250, 268, "ink")
        for x in (16, 254):
            for y in range(194, 450, 24):
                cv.ellipse(x, y, 2, 2, "umber")
        for yy in range(192, 452, 7):
            cv.rect(20, yy, 230, 1, "rose")
    sc.layer("back", back, depth=0.85)
    sc.kind("wall", "panel plate", "screw", "plate groove")

    def gauges(cv, t):
        _txt(cv, "POWER", 24, 200)
        cv.rect(150, 196, 96, 22, "ink")
        cv.frame(150, 196, 96, 22, "slate3")
        _txt(cv, _hour_label(P("hour", t)), 198, 201, color="orange", align="center")
        p = max(0.0, min(1.0, P("power", t) / 100.0))
        _battery(cv, 24, 232, 206, 74, p, empty="slate2")
        fw = int(round(202 * p))
        if fw > 10:
            hx = 26 + int((t * 60) % fw)
            cv.rect(hx, 236, 5, 66, "cream0")
        for xx in range(30, 226, 20):
            cv.rect(xx, 310, 1, 5, "grey3")
        _txt(cv, "USAGE", 24, 334)
        _usage(cv, 24, 356, P("usage", t), bw=44, bh=40)
        for i in range(8):
            on = (int(t * 5) + i * 3) % 6 < 3
            cv.rect(24 + i * 26, 420, 14, 5, "green2" if on else "green0")
    sc.layer("gauges", gauges, depth=1.0, static=False, twos=True)
    sc.kind("big battery", "clock", "usage bar", "status LED", "tick")
    sc.secondary("LED chase", "battery level")

    def desk(cv, t):
        cv.rect(-48, 448, W + 96, 80, "brown")
        cv.rect(-48, 448, W + 96, 3, "ochre")
        for xx in range(-40, 310, 26):
            cv.rect(xx, 460, 18, 1, "umber")
        cv.ellipse(232, 476, 20, 7, None, outline="umber")
    sc.layer("desk", desk, depth=1.3)
    sc.kind("desk edge")
    sc.light((126, 268), 90, "green2", 0.25, gate=lambda t: P("power", t) / 100.0)
    sc.light((30, 120), 70, "gold", 0.25, seed=31)
    _swing_bulb(sc, 200, 100, 40, period=2.5, amp=0.4)
    sc.particles("dust", (10, 110, 250, 300), 40, vel=(0.6, 1.4), life=6, colors=("gold", "cream0"), depth=1.2, twinkle=0.3)
    sc.anchor("power", lambda t: (24 + 206 * max(0.0, min(1.0, P("power", t) / 100.0)), 269))
    sc.anchor("subject", (128, 300))
    sc.value("power", lambda t: float(P("power", t)))
    sc.value("hour", lambda t: float(P("hour", t)))
    sc.subject(lambda t: (14, 190, 256, 430),
               parts=lambda t: [(22, 228, 236, 310), (22, 352, 200, 398), (148, 194, 248, 220)])
    sc.inside("battery", lambda t: (24, 232, 233, 306), (10, 186, 260, 454))


def _door(sc):
    """Close-up of the left doorway: steel slab, button panel, threat token, usage lamps."""
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="warm booth lamp from the right", rim="red door-button glow on the frame",
              practicals=["door buttons", "usage lamps"])

    def wall(cv, t):
        _wall(cv, sc, y0=96, y1=470)
        _floor(cv, 440, 120, 300, "slate2", "violet0", tile=30)
    sc.layer("wall", wall, depth=0.85)
    sc.info["perspective_floor"] = True
    sc.kind("wall panel", "floor tile")

    def door(cv, t):
        _doorway(cv, 40, 128, 150, 312, P("door_l", t), -1, bright=True)
        sh = int(round(312 * max(0.0, min(1.0, P("door_l", t)))))
        if sh > 8:
            cv.rect(40, 128 + sh, 150, 5, "ink")
            for xx in (78, 115, 152):
                cv.rect(xx, 128, 1, sh - 8, "grey0")
        g = P("threat_l", t)
        if g > 0.02 and P("door_l", t) < 0.7:
            _diamond(cv, 115, 300, 26, "B", g)
        cv.rect(206, 214, 28, 90, "slate1")
        cv.frame(206, 214, 28, 90, "ink")
        shut = P("door_l", t) > 0.5
        cv.ellipse(220, 238, 9, 9, "red" if shut else "maroon", outline="ink")
        cv.ellipse(220, 278, 9, 9, "cream1", outline="ink")
        cv.rect(204, 330, 54, 100, "slate0")
        cv.frame(204, 330, 54, 100, "ink")
        cols = ["green2", "green2", "gold", "red"]
        for i in range(4):
            lit = i < int(round(P("usage", t)))
            cv.rect(212, 410 - i * 22, 38, 16, cols[i] if lit else "slate1")
            cv.frame(212, 410 - i * 22, 38, 16, "ink")
    sc.layer("door", door, depth=1.0, static=False, twos=True)
    sc.kind("doorway", "steel slab", "door button", "threat token", "usage lamp")

    def frame_(cv, t):
        cv.rect(-48, 96, 70, 432, "soot")
        cv.rect(20, 112, 3, 416, "gold")
        for yy in range(104, 528, 12):
            cv.rect(-48, yy, 68, 1, "violet0")
    sc.layer("near frame", frame_, depth=1.3)
    sc.kind("near doorframe")
    sc.secondary("slab slam", "threat glow")
    sc.light((220, 238), 16, "red", 0.4, gate=lambda t: float(P("door_l", t)))
    sc.light((240, 200), 90, "gold", 0.25, seed=41)
    _swing_bulb(sc, 160, 100, 22, period=2.3, amp=0.42)
    sc.particles("dust", (40, 130, 150, 300), 30, vel=(0.5, 1.6), life=6, colors=("grey3", "cream0"), depth=1.1, twinkle=0.35)
    sc.anchor("door_l", (115, 300))
    sc.anchor("usage", (231, 380))
    sc.anchor("subject", (130, 290))
    sc.subject(lambda t: (40, 128, 258, 440), parts=lambda t: [(40, 128, 190, 440), (204, 214, 258, 430)])
    sc.inside("slab", lambda t: (40, 128, 190, 128 + 312 * P("door_l", t)), (36, 124, 194, 444))


def _plan_wall(sc):
    """A wall chart of the winning pace: battery at 12 AM then the plan's milestones at 1 AM..5 AM."""
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="desk lamp from below left", rim="lamp edge on the paper", practicals=["desk lamp"])
    ms = list(P("milestones"))
    xs = [44 + 38 * i for i in range(6)]
    vals = [100] + ms[:5]
    pts = [(x, 400 - 2.3 * v) for x, v in zip(xs, vals)]

    def board(cv, t):
        cv.rect(-48, -48, W + 96, 576, "umber")
        for yy in range(100, 528, 6):
            for xx in range(-48 + (3 if (yy // 6) % 2 else 0), W + 48, 6):
                cv.rect(xx, yy, 2, 2, "brown")
        cv.rect(21, 131, 242, 316, "ink")
        cv.rect(14, 124, 242, 316, "teal")
        cv.frame(14, 124, 242, 316, "ink")
        for yy in range(136, 438, 12):
            cv.rect(16, yy, 238, 1, "green0")
        for xx in range(24, 254, 12):
            cv.rect(xx, 126, 1, 312, "green0")
        cv.rect(36, 160, 1, 242, "cream0")
        cv.rect(36, 401, 214, 1, "cream0")
        for x in xs:
            cv.rect(x, 401, 1, 5, "cream0")
        for i, x in enumerate(xs):
            _txt(cv, ("12", "1", "2", "3", "4", "5")[i], x, 410, color="cream1", align="center")
        _txt(cv, "AM", 135, 424, color="cream1", align="center")
        _txt(cv, "POWER", 44, 136, color="cream1")
        for px_ in (24, 246):
            cv.ellipse(px_, 132, 4, 4, "red", outline="ink")
    sc.layer("board", board, depth=0.9)
    sc.kind("cork", "chart paper", "grid line", "pushpin", "axis label")

    def line(cv, t):
        prog = max(0.0, min(1.0, P("plan", t))) * (len(pts) - 1)
        k = int(math.floor(prog))
        drawn = pts[:k + 1]
        if k < len(pts) - 1:
            f = prog - k
            (x0, y0), (x1, y1) = pts[k], pts[k + 1]
            drawn = drawn + [(x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)]
        if len(drawn) > 1:
            cv.line(drawn, "ink", 4)
            cv.line(drawn, "gold", 2)
        cv.rect(int(pts[0][0]) - 3, int(pts[0][1]) - 3, 7, 7, "green2")
        for i, (x, y) in enumerate(pts[1:k + 1], start=1):
            cv.rect(int(x) - 3, int(y) - 3, 7, 7, "orange")
            _txt(cv, f"{ms[i - 1]}%", int(x) + 4, int(y) - 18, color="cream1", align="center")
        ex, ey = drawn[-1]
        if int(t * 6) % 2 == 0:
            cv.rect(int(ex) - 2, int(ey) - 2, 5, 5, "gold")
    sc.layer("line", line, depth=1.0, static=False, twos=True)
    sc.kind("plan line", "milestone dot")
    sc.secondary("line drawing", "pen blink")

    def desk(cv, t):
        cv.rect(-48, 450, W + 96, 78, "brown")
        cv.rect(-48, 450, W + 96, 3, "ochre")

    sc.layer("desk", desk, depth=1.3)
    sc.kind("desk edge", "paper cup")
    sc.light((60, 470), 50, "gold", 0.25, seed=51)
    _swing_bulb(sc, 120, 100, 30, period=2.0, amp=0.5, light=False)
    sc.particles("dust", (10, 110, 250, 300), 30, vel=(0.6, 1.2), life=6, colors=("gold", "cream0"), depth=1.2, twinkle=0.3)
    sc.anchor("plan_end", pts[-1])
    sc.anchor("subject", (135, 280))
    sc.subject(lambda t: (14, 124, 256, 440), parts=lambda t: [(36, 150, 250, 404)])
    sc.inside("chart", lambda t: (36, 160, 250, 402), (14, 124, 256, 440))


def _tallies(sc):
    """Race close-up: two tall tally columns of expected movement rolls won, one battery icon each."""
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="CRT glow from below", rim="warm lamp edge on the columns", practicals=["column scan light"])
    hour_s = float(P("hour_s"))
    iv = [float(x) for x in P("intervals")]
    ai5, ai6 = P("ai5"), P("ai6")
    tmax = float(P("tally_max"))
    H_ = 250

    def n_of(side, t):
        return _cum_rolls(ai5 if side == 0 else ai6, iv, hour_s, max(0.0, min(1.0, float(P("night", t)))) * 6 * hour_s)

    def bg(cv, t):
        cv.rect(-48, -48, W + 96, 576, "indigo")
        cv.rect(-48, 96, W + 96, 130, "navy")
        cv.rect(-48, 226, W + 96, 130, "indigo")
        cv.rect(-48, 356, W + 96, 120, "violet0")
        for x in range(-44, W + 48, 12):
            cv.rect(x, 96, 1, 432, "violet0")
        for y in range(104, 470, 12):
            cv.rect(-48, y, W + 96, 1, "violet0")
    sc.layer("bg", bg, depth=0.85)
    sc.kind("grid wall")

    def cols(cv, t):
        p = _power_at(sc, 6 * hour_s) / 100.0
        for side in (0, 1):
            x0 = 30 + side * 122
            _battery(cv, x0 + 10, 126, 70, 18, p, edge="slate3")
            cv.rect(x0 + 5, 161, 88, H_ + 8, "ink")
            cv.rect(x0, 156, 88, H_ + 8, "navy")
            cv.frame(x0, 156, 88, H_ + 8, "slate3")
            th = int(round(H_ * min(1.0, n_of(side, t) / tmax)))
            for yy in range(160 + H_ - th, 160 + H_, 5):
                cv.rect(x0 + 4, yy, 80, 4, "sky" if side == 0 else "orange")
            if th > 12:
                for j in range(3):
                    band = 160 + H_ - ((t * 80 + side * 23 + j * th / 3.0) % th)
                    cv.rect(x0 + 4, int(band) - 5, 80, 5, "cream1")
            _txt(cv, "NIGHT 5" if side == 0 else "NIGHT 6", x0 + 44, 424, color="cream1" if side == 0 else "gold", align="center")
    sc.layer("cols", cols, depth=1.0, static=False, twos=True)
    sc.kind("tally column", "tally segment", "battery", "night label", "scan band", "column frame")
    sc.secondary("scan bands", "tally growing")

    def strip(cv, t):
        cv.rect(-48, 446, W + 96, 82, "umber")
        cv.rect(-48, 446, W + 96, 2, "brown")
        for xx in range(-40, 310, 18):
            cv.rect(xx, 456, 10, 3, "maroon")
    sc.layer("desk strip", strip, depth=1.3)
    sc.kind("desk strip")
    _swing_bulb(sc, 135, 100, 30, period=2.2, amp=0.42, light=False)
    sc.light((135, 474), 20, "gold", 0.2, seed=62)
    sc.particles("dust", (10, 120, 250, 300), 30, vel=(0.5, 1.2), life=6, colors=("gold", "cream0"), depth=1.2, twinkle=0.35, size=2)

    def top(side, t):
        return (30 + side * 122 + 44, 160 + H_ - H_ * min(1.0, n_of(side, t) / tmax))
    sc.anchor("tally5_top", lambda t: top(0, t))
    sc.anchor("tally6_top", lambda t: top(1, t))
    sc.anchor("subject", (135, 290))
    sc.value("rolls5", lambda t: n_of(0, t))
    sc.value("rolls6", lambda t: n_of(1, t))
    sc.subject(lambda t: (30, 124, 240, 434), parts=lambda t: [(30, 124, 118, 414), (152, 124, 240, 414)])
    for side in (0, 1):
        sc.inside(f"tally {side}", lambda t, s_=side: (30 + s_ * 122 + 4, top(s_, t)[1], 30 + s_ * 122 + 84, 160 + H_),
                  (30 + side * 122, 156, 30 + side * 122 + 88, 164 + H_))


MODES = {"booth": _booth, "panel": _panel, "door": _door, "plan": _plan_wall, "meters": _meters, "switch": _switch, "rates": _rates, "dice": _dice, "hall": _hall,
         "race": _race}


def build(sc):
    mode = sc.P("mode")
    if mode not in MODES:
        raise ValueError(f"bk_night_booth: unknown mode {mode!r}; modes: {sorted(MODES)}")
    if mode == "race" and sc.P("layout") == "tallies":
        _tallies(sc)
    else:
        MODES[mode](sc)
    sc.info["sim"] = "battery model and expected movement rolls from the film's model.py values"
