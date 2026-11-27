"""Magnet lab: what sticks to a magnet, from pocket change to a tube drop, with a thought-experiment switch."""
import math

import numpy as np

from psl import props
from psl.canvas import perspective_floor

NAME = "bk_magnet_lab"
DOC = ("A warm-lit lab under a cool window for magnetism. Modes: table (a tabletop of generic coins with plain "
       "numerals, a foil ball, a steel nail and, with extra, spoons, a key and a can; a red horseshoe magnet descends "
       "and the objects its rule attracts jump to the poles; release drops them back), lattice (a zoom from a coin "
       "into atoms, then two panels: iron domains whose spins line up, and a 75/25 copper-nickel coin with "
       "disordered nickel spins), bars (log-scale response chart: iron up, aluminum a stub, copper on the pushed "
       "away side, bar heights from log10 values), conveyor (recycling line: an overhead magnet lifts steel cans, "
       "an eddy rotor flings aluminum cans; rule all makes every can cling and the line jam), mri (generic scanner "
       "room, a paper clip streaks into the bore, pull drags trolley, chair and tools toward it; no people), "
       "tubes (two upright aluminum tubes at true scale: a magnet sinking at tube_m/fall_s with eddy rings, a "
       "free-fall ghost, a stopwatch driven by the clock param; the right tube's magnet clamps to the wall).")
PARAMS = {
    "mode": ("table", "table, lattice, bars, conveyor, mri or tubes"),
    "rule": ("real", "real: only steel things are attracted; all: every metal acts like iron (thought experiment)"),
    "extra": (False, "table: add spoons, a key and a can to the four base objects"),
    "magnet": (0.0, "table: magnet height 0 (high) to 1 (low over the objects) (animatable)"),
    "release": (0.0, "table: past 0.5 stuck objects fall back to the table (animatable)"),
    "zoom": (1.0, "lattice: 0 shows the coin, 1 the atom lattice (animatable)"),
    "split": (1.0, "lattice: 0 one coin lattice, 1 iron panel on top and coin panel below (animatable)"),
    "align": (0.0, "lattice: 0 random domain directions, 1 every iron domain points up (animatable)"),
    "nickel_share": (0.25, "lattice: share of nickel atoms in the coin panel (fact: 25%)"),
    "log_fe": (3.699, "bars: log10 of iron's response (model.py d4a)"),
    "log_al": (-4.654, "bars: log10 of aluminum's response (model.py d4b)"),
    "log_cu": (-5.036, "bars: log10 of the size of copper's response (model.py d4c)"),
    "log_floor": (-6.0, "bars: log10 value at the baseline"),
    "grow_al": (1.0, "bars: share of the aluminum bar shown (animatable)"),
    "grow_cu": (1.0, "bars: share of the copper bar shown (animatable)"),
    "grow_fe": (1.0, "bars: share of the iron bar shown (animatable)"),
    "belt": (1.0, "conveyor: belt speed share 0..1 (animatable)"),
    "jam": (0.0, "conveyor: past 0.5 the magnet grabs every can (animatable)"),
    "clip": (0.0, "mri: paper clip path 0 (on the floor) to 1 (in the bore) (animatable)"),
    "pull": (0.0, "mri: thought-experiment drift of trolley, chair and tools toward the bore 0..1 (animatable)"),
    "clock": (0.0, "tubes: seconds since both magnets were let go; drive it with a linear track (animatable)"),
    "tube_m": (1.524, "tubes: tube length in metres (fact f12)"),
    "fall_s": (6.0, "tubes: fall time through the aluminum tube in seconds (fact f13)"),
    "g": (9.80665, "tubes: gravity for the free-fall ghost (fact f15)"),
    "focus": (0.0, "tubes: 0 the subject is both tubes, 1 the lower tubes and the stopwatch, kept clear of the caption by the camera (animatable)"),
    "lamp": (0.8, "warm lamp strength (animatable)"),
}
CAMERAS = {
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.15}, "ease": "inout"}],
    "rest_drift": [{"f0": 0, "f1": 1, "from": {"x": -6, "y": 0, "zoom": 1.05}, "to": {"x": 6, "y": -2, "zoom": 1.08}, "ease": "inout"}],
    "push_low": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 40, "zoom": 1.5}, "ease": "inout"}],
    "rise": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 40, "zoom": 1.4}, "to": {"x": 0, "y": -10, "zoom": 1.05}, "ease": "inout"}],
    "pan_lr": [{"f0": 0, "f1": 1, "from": {"x": -30, "y": 0, "zoom": 1.25}, "to": {"x": 30, "y": 0, "zoom": 1.25}, "ease": "inout"}],
    "subject_zoom": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.04}, "ease": "linear"},
                     {"f0": 0.3, "f1": 1, "to": {"anchor": "subject", "zoom": 1.45}, "ease": "inout"}],
}
ANCHORS = ["subject", "magnet", "cent", "nickel", "foil", "nail", "iron_panel", "coin_panel", "coin",
           "fe_top", "al_top", "cu_end", "base", "rotor", "overhead", "jam", "bore", "clip", "trolley",
           "tube_l", "tube_r", "magnet_l", "magnet_r", "ghost", "watch", "tube_top", "tube_bottom"]
VALUES = ["elapsed_s", "ghost_s", "depth_m", "nickel_pct"]

TABLE_Y = 380          # table surface line where objects rest


def _sm(e0, e1, x):
    x = max(0.0, min(1.0, (x - e0) / (e1 - e0)))
    return x * x * (3 - 2 * x)


def _cross(sc, name, thr, step=1 / 96):
    """First time the param reaches thr (None if never). Pure: read from the spec's track, not from state."""
    n = int(sc.dur / step) + 2
    for i in range(n):
        t = i * step
        if float(sc.P(name, t)) >= thr:
            return t
    return None


# ---------- small sprites ----------
GLYPH = {"1": ["010", "110", "010", "010", "111"], "2": ["111", "001", "111", "100", "111"],
         "5": ["111", "100", "111", "001", "111"], "0": ["111", "101", "101", "101", "111"]}


def _numeral(cv, s, cx, cy, color, k=2):
    """Plain pixel numerals drawn with rects (a coin face, no text logging)."""
    w = len(s) * 4 * k - k
    x = int(cx - w / 2)
    for ch in s:
        for j, row in enumerate(GLYPH[ch]):
            for i, b in enumerate(row):
                if b == "1":
                    cv.rect(x + i * k, int(cy - 5 * k / 2) + j * k, k, k, color)
        x += 4 * k


SEG = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgedc",
       "7": "abc", "8": "abcdefg", "9": "abcfgd"}


def _seg_digit(cv, d, x, y, w, h, on, off):
    th = 2
    segs = {"a": (x + th, y, w - 2 * th, th), "d": (x + th, y + h - th, w - 2 * th, th),
            "g": (x + th, y + h // 2 - 1, w - 2 * th, th), "f": (x, y + th, th, h // 2 - th),
            "b": (x + w - th, y + th, th, h // 2 - th), "e": (x, y + h // 2, th, h // 2 - th),
            "c": (x + w - th, y + h // 2, th, h // 2 - th)}
    lit = SEG.get(d, "")
    for k, r in segs.items():
        cv.rect(*r, on if k in lit else off)


def _coin(cv, x, y, r, face, rim, dark, numeral, ncol, tilt=1.0):
    k = 3 if r >= 18 else 2
    ry = max(2, int(r * tilt))
    cv.ellipse(x, y + 2, r, ry, dark)
    cv.ellipse(x, y, r, ry, rim)
    cv.ellipse(x, y, r - 2, max(1, ry - 2), face)
    cv.arc(x, y, r - 2, max(1, ry - 2), 200, 290, "cream1")
    if tilt >= 0.6:
        _numeral(cv, numeral, x, y, ncol, k=k)


def _horseshoe(cv, x, y, w=118, h=74, arm=30):
    """Red horseshoe magnet; (x, y) is the centre of the pole faces' bottom edge."""
    top = y - h
    r = w // 2 - arm // 2                                  # centre line radius of the bend
    cy = top + r * 0.7 + arm // 2
    cv.arc(x, int(cy), r, int(r * 0.7), 180, 360, "red", width=arm)
    cv.rect(x - w // 2, int(cy), arm, int(y - cy), "red")
    cv.rect(x + w // 2 - arm, int(cy), arm, int(y - cy), "red")
    cv.rect(x - w // 2, int(cy), 3, int(y - cy) - 14, "salmon")
    cv.rect(x + w // 2 - 3, int(cy), 3, int(y - cy) - 14, "maroon")
    cv.rect(x - w // 2 + arm - 3, int(cy), 3, int(y - cy) - 14, "maroon")
    cv.rect(x - w // 2, y - 14, arm, 14, "grey4")
    cv.rect(x + w // 2 - arm, y - 14, arm, 14, "grey4")
    cv.rect(x - w // 2, y - 14, arm, 2, "white")
    cv.rect(x + w // 2 - arm, y - 14, arm, 2, "white")
    cv.rect(x - 2, top - 30, 4, 32, "slate1")              # the rod it hangs from
    cv.rect(x - 6, top - 2, 12, 4, "slate2")


def _nail(cv, x, y, ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    pts = [(x + c * k, y + s * k) for k in (-22, 22)]
    cv.line(pts, "slate3", 4)
    cv.line([(pts[0][0], pts[0][1] - 1), (pts[1][0], pts[1][1] - 1)], "grey3", 1)
    cv.ellipse(int(pts[0][0]), int(pts[0][1]), 3, 5, "grey1")


def _foil(cv, x, y, r=9):
    cv.ellipse(x, y, r, r - 1, "grey3", outline="grey1")
    for dx, dy in ((-3, -3), (2, -1), (-1, 3), (3, 3)):
        cv.px(x + dx, y + dy, "white")
    cv.line([(x - 5, y), (x - 1, y - 2), (x + 3, y + 1)], "grey2")


def _spoon(cv, x, y, ang=0.0):
    c, s = math.cos(ang), math.sin(ang)
    cv.line([(x - c * 32, y - s * 32), (x + c * 12, y + s * 12)], "grey3", 3)
    cv.line([(x - c * 32, y - s * 32 - 1), (x + c * 12, y + s * 12 - 1)], "white", 1)
    cv.ellipse(int(x + c * 22), int(y + s * 22), 10, 6, "grey4", outline="grey1")


def _key(cv, x, y):
    cv.ellipse(x - 12, y, 8, 8, "gold", outline="ochre")
    cv.ellipse(x - 12, y, 3, 3, "tan")
    cv.rect(x - 4, y - 2, 22, 4, "gold")
    cv.rect(x + 10, y + 2, 3, 4, "ochre")
    cv.rect(x + 15, y + 2, 3, 3, "ochre")


def _can(cv, x, y, kind, ang=0.0):
    """Upright can, (x, y) its base centre. kind steel (ribbed grey) or alu (silver with a band)."""
    w, h = 16, 24
    if abs(ang) > 0.01:                                   # lying or tumbling: draw as a short tilted capsule
        c, s = math.cos(ang), math.sin(ang)
        a = (x - s * 0 - c * 0, y - h / 2)
        p = [(a[0] - c * 8, a[1] - s * 8), (a[0] + c * 8, a[1] + s * 8)]
        cv.line(p, "grey1" if kind == "steel" else "grey4", 14)
        cv.line(p, "slate3" if kind == "steel" else "teal", 3)
        return
    body, lit, dark = (("grey1", "grey3", "slate2") if kind == "steel" else ("grey4", "white", "grey1"))
    cv.rect(x - w // 2, y - h, w, h, body)
    cv.rect(x - w // 2, y - h, 2, h, lit)
    cv.rect(x + w // 2 - 2, y - h, 2, h, dark)
    cv.rect(x - w // 2, y - h, w, 2, dark)
    if kind == "steel":
        for k in range(y - h + 4, y - 2, 4):
            cv.rect(x - w // 2 + 2, k, w - 4, 1, "slate3")
    else:
        cv.rect(x - w // 2, y - h + 6, w, 5, "teal")
        cv.rect(x - w // 2, y - h + 7, w, 1, "sky")


# ---------- shared room ----------
def _room(sc, wall_top=96, floor_y=300, window=True, dark=False):
    pal = sc.pal
    base, line, top, spk = (("blue0", "slate3", "slate2", "slate3") if dark else ("blue1", "blue0", "blue0", "blue0"))

    def wall(cv, t):
        cv.rect(-48, -48, cv.w, floor_y + 48, base)
        cv.rect(-48, -48, cv.w, wall_top + 48, top)
        cv.rect(-48, wall_top, cv.w, 2, "grey3")
        props.noise_tex(cv, -48, wall_top + 2, cv.w, floor_y - wall_top - 20, (spk,), 12, scale=3, thresholds=(0.76,))
        for x in range(-48, 320, 36):
            for y in range(wall_top + 12, floor_y - 20, 40):
                cv.px(x + 3, y, "grey3")
                cv.px(x - 3, y, "grey3")
        for x in range(-48, 320, 36):
            cv.rect(x, wall_top, 1, floor_y - wall_top, line)
        cv.rect(-48, floor_y - 18, cv.w, 3, "grey1")
        cv.rect(-48, floor_y, cv.w, 530 - floor_y, "tan")
        for y in range(floor_y + 6, 530, 10):
            cv.rect(-48, y, cv.w, 1, "ochre")
        if window:
            cv.rect(178, 112, 70, 86, "slate2")
            cv.vgrad(182, 116, 62, 78, [(0, "orange"), (0.55, "gold"), (1, "cream0")])
            cv.rect(212, 116, 2, 78, "slate2")
            cv.rect(182, 152, 62, 2, "slate2")
            props.mountains(cv, 194, 14, 31, "rose", shade="mauve")
            cv.rect(176, 196, 74, 4, "grey2")
    sc.layer("wall", wall, depth=0.55)
    sc.kind("wall panel", "window", "far hills")
    if window:
        sc.light((213, 150), 34, "gold", 0.35, depth=0.55)


def _shelf(sc, y=150, x0=-30, x1=150):
    def shelf(cv, t):
        cv.rect(x0, y, x1 - x0, 4, "umber")
        cv.rect(x0, y + 4, x1 - x0, 1, "soot")
        r = sc.rng("jars")
        x = x0 + 6
        while x < x1 - 14:
            w = int(r.integers(8, 15))
            h = int(r.integers(12, 26))
            col = ("teal", "green1", "ochre", "rose", "sky")[int(r.integers(0, 5))]
            cv.rect(x, y - h, w, h, col)
            cv.rect(x, y - h, 2, h, "cream0")
            cv.rect(x, y - h, w, 2, "grey4")
            x += w + int(r.integers(3, 8))
    sc.layer("shelf", shelf, depth=0.7)
    sc.kind("shelf", "glass jar")


def _dust(sc, region=(0, 110, 270, 250)):
    sc.particles("dust", region, 34, vel=(2, -2), life=7, colors=("gold", "cream1"), sway=(3, 0.3), depth=0.9, twinkle=0.3)


# ---------- modes ----------
def _table(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="window light from the right", rim="warm lamp rim on the magnet and coins",
              practicals=["desk lamp pool on the table"])
    _room(sc, floor_y=330)
    _shelf(sc, y=168, x0=-40, x1=150)

    def table(cv, t):
        cv.poly([(-48, 328), (318, 328), (318, 528), (-48, 528)], "tan")
        for k, y in enumerate(range(328, 470, 9)):
            cv.rect(-48, y, cv.w, 1, "ochre")
            off = (k * 37) % 70
            for x in range(-48 + off, 320, 70):
                cv.rect(x, y + 1, 1, 8, "ochre")
        r = sc.rng("grain")
        for _ in range(320):
            gx_, gy_ = int(r.integers(-40, 310)), int(r.integers(332, 464))
            cv.rect(gx_, gy_, int(r.integers(4, 12)), 1, "brown" if r.random() < 0.4 else "ochre")
        cv.rect(-48, 466, cv.w, 3, "brown")
        cv.rect(-48, 469, cv.w, 60, "umber")
        # desk lamp at the left edge
        cv.rect(-30, 180, 6, 160, "slate1")
        cv.poly([(-40, 180), (10, 168), (20, 196), (-30, 200)], "green1")
        cv.rect(-34, 334, 30, 6, "slate1")
    sc.layer("table", table, depth=1.0)
    sc.kind("table plank", "desk lamp")
    sc.light((0, 184), 30, "gold", 0.6, flicker=0.03, depth=1.3, gate=lambda t: P("lamp", t))
    sc.light((160, TABLE_Y), 110, "gold", 0.35, squash=0.35, gate=lambda t: P("lamp", t))
    sc.shaft((213, 160), (160, TABLE_Y), 40, 120, "gold", 0.12, depth=0.9)

    rule = P("rule")
    base = [("cent", 58, TABLE_Y, True), ("nickel", 106, TABLE_Y + 6, False), ("foil", 160, TABLE_Y + 2, False),
            ("nail", 212, TABLE_Y + 4, True)]
    extra = [("spoon", 82, TABLE_Y + 34, False), ("key", 186, TABLE_Y + 36, False), ("can", 236, TABLE_Y + 40, False),
             ("spoon2", 136, TABLE_Y + 44, False)] if P("extra") else []
    objs = [(n, x, y, steel or rule == "all") for n, x, y, steel in base + extra]

    def mag_y(t):
        return 150 + 128 * float(P("magnet", t))

    # each attracted object jumps once the magnet is close enough; nearer objects first
    jump = {}
    for i, (n, x, y, att) in enumerate(objs):
        if not att:
            continue
        thr = 0.55 + 0.25 * min(1.0, abs(x - 135) / 120) + (0.08 if y > TABLE_Y + 20 else 0.0)
        jump[n] = _cross(sc, "magnet", min(thr, 0.98))
    t_rel = _cross(sc, "release", 0.5)
    slots = {}
    att_names = [n for n, x, y, a in objs if a]
    for k, n in enumerate(att_names):
        slots[n] = (-44 + 88 * (k + 0.5) / max(1, len(att_names)), 4 + 6 * (k % 2))

    def pos(n, x, y, t):
        tj = jump.get(n)
        if tj is None or t < tj:
            if tj is not None and t > tj - 0.4:          # tremble just before it goes
                return x + math.sin(t * 70 + x) * 1.0, y, 0.0
            return x, y, 0.0
        sx, sy = slots[n]
        tx, ty = 135 + math.sin(t * 1.6) * 4.0 + sx, mag_y(t) + sy
        a = min(1.0, (t - tj) / 0.22)
        a = a * a
        px_, py_ = x + (tx - x) * a, y + (ty - y) * a - math.sin(math.pi * a) * 10
        if t_rel is not None and t >= t_rel:              # falls back to its place with one bounce
            b = min(1.0, (t - t_rel) / 0.35)
            hx, hy = 135 + sx, mag_y(t_rel) + sy
            px_ = hx + (x - hx) * b
            py_ = hy + (y - hy) * b * b
            if b >= 1:
                bounce = max(0.0, 1 - (t - t_rel - 0.35) / 0.3)
                py_ = y - abs(math.sin((t - t_rel) * 18)) * 4 * bounce
            return px_, py_, 0.0
        sway = math.sin((t - tj) * 9 + x) * 2.0 * math.exp(-(t - tj) * 1.5) + math.sin(t * 3.2 + x) * 3.0
        return px_ + sway, py_, 1.0 if a >= 1 else 0.0

    def draw_obj(cv, n, x, y, stuck):
        if n == "cent":
            _coin(cv, int(x), int(y), 20, "orange", "rust", "brown", "1", "maroon", 1.0 if stuck else 0.6)
        elif n == "nickel":
            _coin(cv, int(x), int(y), 22, "grey3", "grey1", "slate2", "5", "slate1", 0.6)
        elif n == "foil":
            _foil(cv, int(x), int(y) - 11, 13)
        elif n == "nail":
            _nail(cv, x, y - 2, 1.5708 if stuck else 0.0)
        elif n in ("spoon", "spoon2"):
            _spoon(cv, x, y - 2, 1.5708 if stuck else 0.3)
        elif n == "key":
            _key(cv, int(x), int(y) - 3)
        elif n == "can":
            _can(cv, int(x), int(y), "alu")

    def objects(cv, t):
        m = float(P("magnet", t))
        props.dither_shadow(cv, 135, TABLE_Y + 4, int(30 + 30 * m), int(4 + 3 * m), color="ochre")
        for n, x, y, att in objs:                          # shadows first
            px_, py_, _ = pos(n, x, y, t)
            lift = max(0.0, y - py_)
            r = max(3, 12 - int(lift / 14))
            cv.ellipse(int(x if lift > 2 else px_), y + 3, r, 2, "ochre")
        for n, x, y, att in sorted(objs, key=lambda o: o[2]):
            px_, py_, stuck = pos(n, x, y, t)
            draw_obj(cv, n, px_, py_, stuck)
    sc.layer("objects", objects, depth=1.0, static=False)

    def field(cv, t):
        m = float(P("magnet", t))
        if m < 0.05:
            return
        y = mag_y(t)
        for k in range(4):
            ph = (t * 0.8 + k / 3) % 1.0
            r = 28 + 22 * k
            for a in range(200, 341, 10):
                if (a // 10 + int(ph * 6)) % 3 == 0:
                    ang = math.radians(a)
                    cv.rect(int(135 + math.cos(ang) * (r + 14)), int(y + 2 - math.sin(ang) * r * 0.55), 3, 3, "sky")
    sc.layer("field", field, depth=1.0, static=False)

    def magnet(cv, t):
        y = mag_y(t)
        swing = math.sin(t * 1.6) * 4.0
        _horseshoe(cv, int(135 + swing), int(y))
    sc.layer("magnet", magnet, depth=1.0, static=False)
    sc.kind("horseshoe magnet", "copper coin", "silver coin", "foil ball", "steel nail", "field dots")
    if P("extra"):
        sc.kind("spoon", "key", "can")
    sc.secondary("objects jump to the poles", "magnet sway", "field dots crawl")
    _dust(sc)
    sc.particles("snap", (60, 250, 150, 60), 14, vel=(0, -10), life=1.2, colors=("white", "gold"), sway=(4, 1.5), depth=1.0,
                 twinkle=0.5, gate=lambda t: 1.0 if any(tj is not None and 0 <= t - tj < 0.6 for tj in jump.values()) else 0.0)

    def fore(cv, t):
        cv.rect(-48, 150, 70, 330, "slate1")                      # lamp post at the left edge
        cv.rect(16, 150, 4, 330, "slate3")
        cv.rect(-48, 300, 64, 6, "slate2")
        cv.poly([(-48, 150), (16, 136), (28, 172), (-40, 180)], "green1")
        cv.poly([(-40, 180), (28, 172), (26, 176), (-38, 184)], "green0")
        cv.rect(-6, 178, 12, 6, "gold")
        x, y = 246, 478                                          # mug at the right edge
        cv.rect(x - 22, y - 44, 44, 44, "teal")
        cv.rect(x - 22, y - 44, 4, 44, "sky")
        cv.rect(x - 22, y - 46, 44, 4, "cream0")
        cv.ellipse(x - 26, y - 22, 7, 10, None, outline="teal")
    sc.layer("foreground", fore, depth=1.3)
    sc.kind("lamp post", "mug")
    sc.anchor("magnet", lambda t: (135 + math.sin(t * 1.6) * 4.0, mag_y(t) - 40))
    for n, x, y, a in objs:
        sc.anchor(n, lambda t, n=n, x=x, y=y: pos(n, x, y, t)[:2])
    sc.anchor("subject", lambda t: (135, (mag_y(t) - 74 + TABLE_Y + 10) / 2))
    sc.subject(lambda t: (40, mag_y(t) - 74, 230, TABLE_Y + 12),
               parts=lambda t: [(76, mag_y(t) - 74, 194, mag_y(t))] + [
                   (pos(n, x, y, t)[0] - 14, pos(n, x, y, t)[1] - 14, pos(n, x, y, t)[0] + 14, pos(n, x, y, t)[1] + 6)
                   for n, x, y, a in objs[:4]])
    for tj in jump.values():
        if tj is not None:
            sc.event(tj, "object jumps")
    if t_rel is not None:
        sc.event(t_rel, "objects drop")
    for n, x, y, a in objs:
        sc.inside(n, lambda t, n=n, x=x, y=y: (pos(n, x, y, t)[0] - 8, pos(n, x, y, t)[1] - 8,
                                               pos(n, x, y, t)[0] + 8, pos(n, x, y, t)[1] + 2), (-10, 100, 280, 480))
    sc.info["sim"] = "jump times from the magnet track crossing each object's distance threshold"


def _lattice(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="cool microscope light from above", rim="warm rim on the iron panel frame",
              practicals=["lamp glow behind the coin"])
    _room(sc, floor_y=480, window=False)
    share = float(P("nickel_share"))
    r = sc.rng("alloy")
    gx, gy = 15, 20
    nick = np.zeros(gx * gy, bool)
    nick[r.choice(gx * gy, int(round(share * gx * gy)), replace=False)] = True
    nick = nick.reshape(gy, gx)
    phase = r.random((gy, gx)) * 6.28
    freq = 0.6 + r.random((gy, gx)) * 1.4
    seeds = sc.rng("domains").random((6, 2)) * [270, 170]
    dang = sc.rng("dang").random(6) * 6.28
    sc.value("nickel_pct", lambda t: share * 100)

    def arrow(cv, x, y, a, col, L=5):
        c, s = math.cos(a), math.sin(a)
        x0, y0, x1, y1 = x - c * L, y - s * L, x + c * L, y + s * L
        cv.line([(x0, y0), (x1, y1)], col, 1)
        cv.line([(x1, y1), (x1 - c * 3 - s * 2, y1 - s * 3 + c * 2)], col, 1)
        cv.line([(x1, y1), (x1 - c * 3 + s * 2, y1 - s * 3 - c * 2)], col, 1)

    def panel_box(t):
        sp = _sm(0, 1, float(P("split", t)))
        top_h = int(140 * sp)
        return top_h

    def scene(cv, t):
        z = float(P("zoom", t))
        th = panel_box(t)
        # coin stage
        if z < 0.75:
            R = int(48 * math.exp(4.2 * z))
            cv.ellipse(135, 290, min(R, 400), min(R, 400), "grey1")
            cv.ellipse(135, 290, min(R - 3, 397), min(R - 3, 397), "grey3")
            if R < 160:
                _numeral(cv, "5", 135, 290, "slate1", k=max(2, R // 10))
        a = _sm(0.45, 0.85, z)
        if a <= 0:
            return
        # coin lattice (bottom, or full before the split)
        y0 = 110 + th + (36 if th > 4 else 0)
        h = 420 - y0
        cv.rect(8, y0, 254, h, "cream0" if a > 0.5 else "grey3")
        cv.frame(8, y0, 254, h, "slate2")
        sp = 16.5
        for j in range(gy):
            for i in range(gx):
                x = 19 + i * sp
                y = y0 + 12 + j * sp * 1.02
                if y > y0 + h - 8:
                    continue
                if nick[j, i]:
                    cv.ellipse(int(x), int(y), 4, 4, "grey4", outline="slate3")
                    arrow(cv, x, y, phase[j, i] + t * freq[j, i] * (1 if (i + j) % 2 else -1), "teal", 7)
                else:
                    cv.ellipse(int(x), int(y), 4, 4, "orange", outline="rust")
        if th <= 4:
            return
        # iron panel (top) with domains
        y1 = 110
        cv.rect(8, y1, 254, th, "blue1")
        cv.frame(8, y1, 254, th, "gold")
        al = _sm(0, 1, float(P("align", t)))
        sd = seeds + np.array([[math.sin(t * 0.5 + k) * 6, math.cos(t * 0.4 + k) * 4] for k in range(6)])
        for j in range(int((th - 12) / 17) + 1):
            for i in range(15):
                x = 20 + i * 16.5
                y = y1 + 12 + j * 17
                if y > y1 + th - 6:
                    continue
                d = np.argmin(((sd - [x, y - y1]) ** 2).sum(1))
                ang = dang[d] * (1 - al) + (-math.pi / 2) * al
                cv.ellipse(int(x), int(y), 2, 2, "slate3")
                arrow(cv, x, y, ang, "rust", 7)
    sc.layer("lattice", scene, depth=1.0, static=False)
    sc.kind("coin", "copper atom", "nickel atom", "iron atom", "spin arrow", "domain", "panel frame")
    sc.secondary("nickel spins turn at random", "domain walls drift", "domains align")
    sc.light((262, 108), 14, "gold", 0.4, gate=lambda t: P("lamp", t))
    _dust(sc, (0, 110, 270, 360))
    sc.anchor("coin", (135, 290))
    sc.anchor("iron_panel", lambda t: (135, 110 + panel_box(t) / 2))
    sc.anchor("coin_panel", lambda t: (135, (110 + panel_box(t) + 470) / 2))
    sc.anchor("gap", (135, 268))
    sc.anchor("below", (135, 436))
    sc.anchor("subject", (135, 290))

    def parts(t):
        th = panel_box(t)
        if th <= 4:
            return [(8, 110, 262, 420)]
        return [(8, 110, 262, 110 + th), (8, 146 + th, 262, 420)]
    sc.subject(lambda t: (8, 110, 262, 470), parts=parts)
    sc.inside("lattice", lambda t: (8, 110, 262, 470), (0, 100, 270, 480))
    sc.info["sim"] = "nickel atoms chosen as exactly nickel_share of the sites; domains from a seeded Voronoi map"


def _bars(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="warm spot on the chart from the left", rim="cool window rim on the bar edges",
              practicals=["lamp over the iron bar"])
    _room(sc, floor_y=430, dark=True)
    base_y, dec = 340, 22.0
    lf = float(P("log_floor"))
    xs = {"fe": 76, "al": 142, "cu": 202}

    def hpx(key, t):
        v = {"fe": float(P("log_fe")), "al": float(P("log_al")), "cu": float(P("log_cu"))}[key]
        g = {"fe": P("grow_fe", t), "al": P("grow_al", t), "cu": P("grow_cu", t)}[key]
        return (v - lf) * dec * max(0.0, min(1.0, float(g)))

    def board(cv, t):
        cv.rect(14, 106, 246, 276, "cream1")
        cv.frame(14, 106, 246, 276, "grey1")
        for gx_ in range(40, 258, 8):
            cv.rect(gx_, 112, 1, base_y - 112, "grey4")
        for gy_ in range(base_y - 8, 112, -8):
            cv.rect(36, gy_, 220, 1, "grey4")
        cv.rect(14, base_y + 2, 246, 32, "grey4")         # pushed-away zone
        for gx_ in range(18, 258, 6):
            cv.line([(gx_, base_y + 33), (gx_ + 6, base_y + 3)], "grey3")
        for k in range(0, 11):
            y = int(base_y - k * dec)
            if y < 112:
                break
            cv.rect(28, y, 6, 1, "slate2")
            cv.rect(36, y, 220, 1, "grey4")
        cv.rect(32, 112, 2, base_y - 110, "slate2")
        cv.rect(28, base_y, 228, 2, "slate1")
        cv.poly([(33, 108), (28, 118), (38, 118)], "slate2")
        # easel legs
        cv.rect(30, 382, 4, 40, "umber")
        cv.rect(236, 382, 4, 40, "umber")
    def desk(cv, t):
        cv.rect(-48, 412, cv.w, 118, "umber")                   # desk edge in front of the chart
        cv.rect(-48, 412, cv.w, 3, "ochre")
        for x in range(-40, 320, 23):
            cv.rect(x, 420, 12, 1, "brown")
            cv.rect(x + 8, 440, 10, 1, "brown")
    sc.layer("desk", desk, depth=1.3)
    sc.kind("desk edge")
    def lamp(cv, t):
        cv.rect(118, 100, 4, 12, "slate1")
        cv.poly([(104, 112), (136, 112), (142, 124), (98, 124)], "green1")
        cv.rect(100, 123, 40, 2, "gold")
    sc.layer("board", board, depth=1.0)
    sc.layer("lamp", lamp, depth=1.0)
    sc.light((120, 126), 16, "gold", 0.8, gate=lambda t: P("lamp", t))
    sc.kind("chart board", "decade tick", "axis", "pushed zone", "easel")

    def bars(cv, t):
        # the magnet every bar answers to, hanging over the chart, with its field crawling
        mx, my = 186, 196
        for k in range(3):
            r = 24 + 16 * k
            for a in range(200, 341, 12):
                if (a // 12 + int(t * 5) + k) % 3 == 0:
                    ang = math.radians(a)
                    cv.rect(int(mx + math.cos(ang) * (r + 10)), int(my + 30 - math.sin(ang) * r * 0.7), 3, 3, "sky")
        _horseshoe(cv, mx + int(math.sin(t * 1.4) * 2), my, w=84, h=56, arm=22)
        h = hpx("fe", t)
        if h > 0:
            x = xs["fe"]
            top = base_y - h
            cv.rect(x - 20, int(top), 40, int(h), "slate2")
            for y in range(int(base_y) - 12, int(top), -12):
                cv.rect(x - 20, y, 40, 1, "slate0")
            cv.rect(x - 20, int(top), 40, 3, "grey3")
            cv.rect(x - 20, int(top), 3, int(h), "blue1")
            cv.rect(x + 17, int(top), 3, int(h), "slate0")
            if 0 < float(P("grow_fe", t)) < 1:
                cv.rect(x - 22, int(top) - 2, 44, 2, "gold")
        if h > 8:
            for k in range(int(h // 14) + 1):
                yy = base_y - ((t * 46 + k * 14) % max(8.0, h))
                cv.rect(x + 22, int(yy) - 5, 4, 8, "gold")
                cv.rect(x - 26, int(yy) - 5, 4, 8, "gold")
        h = hpx("al", t)
        if h > 0:
            x = xs["al"]
            cv.rect(x - 20, int(base_y - h), 40, int(h), "grey4")
            cv.rect(x - 20, int(base_y - h), 40, 2, "white")
            cv.rect(x + 17, int(base_y - h), 3, int(h), "grey1")
        h = hpx("cu", t)
        if h > 0:
            x = xs["cu"]
            cv.rect(x - 20, base_y + 2, 40, int(h), "orange")
            cv.rect(x - 20, base_y + 2 + int(h) - 2, 40, 2, "rust")
            cv.rect(x - 20, base_y + 2, 3, int(h), "gold")
        # objects at the bar feet: nail, foil, wire coil
        _nail(cv, xs["fe"], base_y + 14)
        _foil(cv, xs["al"] - 28, base_y + 14, 6)
        for k in range(4):
            cv.ellipse(xs["cu"] - 30 + k * 3, base_y + 22, 4, 6, None, outline="rust")
    sc.layer("bars", bars, depth=1.0, static=False)
    sc.kind("iron bar", "aluminum bar", "copper bar", "nail", "foil", "wire coil", "horseshoe magnet")
    sc.secondary("bars grow", "growth tip glows")
    _dust(sc, (0, 120, 270, 260))
    sc.anchor("fe_top", lambda t: (xs["fe"], base_y - hpx("fe", t)))
    sc.anchor("fe_mid", lambda t: (xs["fe"] + 30, base_y - hpx("fe", t) / 2))
    sc.anchor("al_top", lambda t: (xs["al"], base_y - hpx("al", t)))
    sc.anchor("cu_end", lambda t: (xs["cu"], base_y + 2 + hpx("cu", t)))
    sc.anchor("base", (135, base_y))
    sc.anchor("lowboard", (139, 300))
    sc.anchor("subject", lambda t: (135, base_y - max(40, hpx("fe", t)) / 2))
    sc.subject(lambda t: (14, 106, 260, 382),
               parts=lambda t: [(xs["fe"] - 20, base_y - max(6, hpx("fe", t)), xs["fe"] + 20, base_y),
                                (xs["al"] - 20, base_y - max(6, hpx("al", t)), xs["al"] + 20, base_y),
                                (xs["cu"] - 20, base_y, xs["cu"] + 20, base_y + 4 + hpx("cu", t))])
    for k in ("fe", "al", "cu"):
        tk = _cross(sc, "grow_" + k, 0.05)
        if tk:
            sc.event(tk, f"{k} bar grows")
    sc.inside("iron bar", lambda t: (xs["fe"] - 20, base_y - hpx("fe", t), xs["fe"] + 20, base_y), (14, 106, 260, 382))
    sc.info["sim"] = "bar heights are (log10 value - log_floor) decades x 26 px"


def _conveyor(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="high factory windows, cool", rim="warm rim from the sodium lamps", practicals=["sodium lamps", "red jam beacon"])
    BELT_Y, MAG_X, ROT_X = 404, (40, 150), 214
    step = 1 / 96
    n = int(sc.dur / step) + 2
    sp = [max(0.0, float(P("belt", i * step))) for i in range(n)]
    S = np.concatenate([[0.0], np.cumsum(sp) * step * 34.0])   # belt travel in px (34 px/s at full speed)

    def belt_s(t):
        k = max(0, min(len(S) - 1, int(t / step)))
        return S[k]
    t_jam = _cross(sc, "jam", 0.5)
    rule_all = P("rule") == "all"
    pattern = "sasassasaas"
    cans = []
    for k in range(-20, 32):
        kind = "steel" if pattern[k % len(pattern)] == "s" else "alu"
        cans.append((k, kind, -40.0 - k * 22.0))           # start offset along the belt at t = 0

    def times_for(x0):
        """When a can with start x0 reaches the magnet line and the rotor (by belt travel)."""
        out = {}
        for name, target in (("mag", 80.0), ("rot", float(ROT_X))):
            need = target - x0
            if need <= 0:
                out[name] = -1.0 - need / 34.0
                continue
            k = int(np.searchsorted(S, need))
            out[name] = k * step if k < len(S) else None
        return out
    plan = [(k, kind, x0, times_for(x0)) for k, kind, x0 in cans]
    jam_slots = {}

    def grabbed(kind, tm):
        if tm is None:
            return False
        if kind == "steel":
            return True
        return rule_all and t_jam is not None and tm >= t_jam
    sweep = {}
    if rule_all and t_jam is not None:
        for k, kind, x0, tm in plan:
            xj = x0 + belt_s(t_jam)
            done = tm["mag"] is not None and tm["mag"] < t_jam and kind == "steel"
            if 0 <= xj < ROT_X - 4 and not done and xj > 84:
                sweep[k] = (t_jam + 0.1 + (xj - 80) / 170.0, xj)
            elif 0 <= xj <= 84 and not done:
                sweep[k] = (t_jam + 0.1 + (80 - xj) / 170.0, xj)
    order = [(sweep[p[0]][0], p[0]) for p in plan if p[0] in sweep]
    order += [(p[3]["mag"], p[0]) for p in plan if p[0] not in sweep and grabbed(p[1], p[3]["mag"])
              and t_jam is not None and p[3]["mag"] >= t_jam]
    for j, (_, k) in enumerate(sorted(order)):
        jam_slots[k] = j

    def can_state(k, kind, x0, tm, t):
        x = x0 + belt_s(t)
        if k in sweep and t >= sweep[k][0]:                  # yanked off the belt onto the pile
            ts, xs_ = sweep[k]
            a = min(1.0, (t - ts) / 0.25)
            j = jam_slots[k]
            tx, ty = 44 + (j % 7) * 16, 300 + (j // 7) * 20
            rat = math.sin(t * 31 + j * 1.7) * 1.2 if a >= 1 else 0.0
            return xs_ + (tx - xs_) * a + rat, BELT_Y + (ty - BELT_Y) * a, 0.0, True
        if grabbed(kind, tm["mag"]) and t >= tm["mag"]:
            a = min(1.0, (t - tm["mag"]) / 0.2)
            if k in jam_slots:                                # clings and piles up under the magnet
                j = jam_slots[k]
                tx, ty = 44 + (j % 7) * 16, 300 + (j // 7) * 20
                rat = math.sin(t * 31 + j * 1.7) * 1.2 if a >= 1 else 0.0
                return 80 + (tx - 80) * a + rat, BELT_Y + (ty - BELT_Y) * a, 0.0, True
            if a < 1:
                return 80.0, BELT_Y - (BELT_Y - 300) * a, 0.0, True
            u = (t - tm["mag"] - 0.2) * 40.0                 # carried right under the overhead belt
            if u < 70:
                return 80 + u, 300.0, 0.0, True
            fall = (t - tm["mag"] - 0.2 - 70 / 40.0)
            return 150.0, 300 + 200 * fall * fall, 0.0, fall < 0.35
        if tm["rot"] is not None and t >= tm["rot"]:
            if kind == "alu":                                # flung by the eddy rotor
                u = t - tm["rot"]
                return ROT_X + 70 * u, BELT_Y - 70 * u + 160 * u * u, u * 7, u < 0.7
            u = t - tm["rot"]
            return ROT_X + 6, BELT_Y + 140 * u * u, 0.0, u < 0.5
        jig = math.sin(t * 25 + k) * 0.8 if (t_jam is not None and t > t_jam + 1.0) else 0.0
        return x + jig, float(BELT_Y), 0.0, -30 < x < 300

    def hall(cv, t):
        cv.rect(-48, -48, cv.w, 490, "blue0")
        cv.rect(-48, -48, cv.w, 150, "slate2")
        cv.bricks(-48, 196, cv.w, 104, 16, 8, ("blue0", "slate3"), "slate2", sc.rng("bricks"))
        cv.rect(-48, 300, cv.w, 140, "grey3")
        cv.rect(-48, 300, cv.w, 2, "grey4")
        props.noise_tex(cv, -48, 302, cv.w, 138, ("grey2",), 9, scale=7, thresholds=(0.66,))
        rl = sc.rng("lockers")
        x = -44
        while x < 320:
            w = int(rl.integers(22, 40))
            h = int(rl.integers(30, 52))
            col = ("slate1", "teal", "green1", "slate2", "maroon")[int(rl.integers(0, 5))]
            cv.rect(x, 372 - h, w, h, col)
            cv.rect(x + 2, 374 - h, w - 4, 2, "grey2")
            kind = int(rl.integers(0, 3))
            if kind == 0:
                for vy in range(380 - h, 368, 4):
                    cv.rect(x + 4, vy, w - 8, 1, "slate0")
            elif kind == 1:
                cv.ellipse(x + w // 2, 372 - h // 2, 5, 5, "cream0", outline="slate0")
                cv.line([(x + w // 2, 372 - h // 2), (x + w // 2 + 3, 372 - h // 2 - 2)], "red")
            else:
                cv.rect(x + w // 2 - 3, 372 - h // 2 - 3, 6, 6, "ochre")
            cv.rect(x + w, 372 - h + 6, 3, h - 6, "slate0")              # pipe between units
            x += w + int(rl.integers(6, 14))
        rw = sc.rng("winds")
        for k, x in enumerate(range(-40, 320, 64)):
            cv.rect(x, 110, 48, 40, "slate1")
            glass = ("blue0", "sky", "blue0", "teal")[k % 4]
            cv.rect(x + 3, 113, 42, 34, glass)
            for gx in (x + 16, x + 30):
                cv.rect(gx, 113, 1, 34, "slate1")
            cv.rect(x + 3, 129, 42, 1, "slate1")
            if k % 2 == 0:
                cv.line([(x + 6, 144), (x + 14, 116)], "blue1")
            if rw.random() < 0.5:
                cv.rect(x + 18, 131, 11, 14, "slate2")               # a dark pane
        for x in range(-48, 320, 32):
            cv.line([(x, 160), (x + 32, 186)], "slate3")
            cv.line([(x + 32, 160), (x, 186)], "slate3")
        cv.rect(-48, 158, cv.w, 3, "slate1")
        cv.rect(-48, 186, cv.w, 3, "slate1")
        for lx in (88, 216):
            cv.rect(lx - 1, 189, 2, 14, "slate1")
            cv.poly([(lx - 9, 211), (lx + 9, 211), (lx + 5, 203), (lx - 5, 203)], "slate2")
            cv.rect(lx - 4, 211, 8, 2, "gold")
        cv.rect(-48, 440, cv.w, 90, "grey2")
        props.noise_tex(cv, -48, 440, cv.w, 90, ("grey1",), 4, scale=10, thresholds=(0.66,))
    sc.layer("hall", hall, depth=0.6)

    def machine(cv, t):
        # overhead magnet and its short belt
        cv.rect(MAG_X[0] - 8, 266, MAG_X[1] - MAG_X[0] + 16, 26, "slate1")
        cv.rect(MAG_X[0] - 8, 266, MAG_X[1] - MAG_X[0] + 16, 3, "grey1")
        cv.rect(MAG_X[0], 270, 52, 18, "red")
        cv.rect(MAG_X[0], 270, 52, 2, "salmon")
        for x in (MAG_X[0], MAG_X[1]):
            cv.rect(x, 200, 3, 66, "slate0")
        cv.rect(MAG_X[0] - 8, 290, MAG_X[1] - MAG_X[0] + 16, 3, "soot")
        on = t_jam is not None and t > t_jam and math.sin(t * 9) > 0
        cv.rect(MAG_X[1] - 2, 252, 10, 14, "slate1")
        cv.rect(MAG_X[1], 254, 6, 8, "red" if on else "maroon")
        if on:
            cv.rect(MAG_X[1] - 4, 257, 2, 2, "orange")
            cv.rect(MAG_X[1] + 8, 257, 2, 2, "orange")
        # steel bin on its bracket
        cv.rect(132, 330, 40, 30, "slate3")
        cv.rect(132, 330, 40, 3, "grey2")
        cv.rect(150, 360, 4, 44, "slate1")
        # main belt
        off = belt_s(t) % 12
        cv.rect(-48, BELT_Y, ROT_X + 48, 8, "slate1")
        for x in np.arange(-48 + off, ROT_X, 12):
            cv.rect(int(x), BELT_Y, 1, 3, "slate3")
        cv.rect(-48, BELT_Y, ROT_X + 48, 1, "grey1")
        for x in range(-40, ROT_X, 30):
            cv.ellipse(x, BELT_Y + 12, 4, 4, "slate2", outline="slate0")
        cv.rect(-48, BELT_Y + 18, ROT_X + 48, 4, "slate1")
        for x in range(-30, ROT_X, 60):
            cv.rect(x, BELT_Y + 22, 4, 50, "slate1")
        # eddy rotor drum
        ang = belt_s(t) * 0.35
        cv.ellipse(ROT_X, BELT_Y + 6, 13, 13, "slate2", outline="ink")
        for k in range(6):
            a = ang + k * math.pi / 3
            cv.rect(int(ROT_X + math.cos(a) * 9) - 1, int(BELT_Y + 6 + math.sin(a) * 9) - 1, 3, 3,
                    "red" if k % 2 else "sky")
        # bins
        cv.rect(186, 440, 34, 36, "green1")
        cv.rect(186, 440, 34, 3, "green2")
        cv.rect(232, 446, 60, 30, "teal")
        cv.rect(232, 446, 60, 3, "sky")
    def hooks(cv, t):
        for k, hx in enumerate((24, 190, 252)):
            a = math.sin(t * 1.3 + k * 1.7) * 0.18
            ex, ey = hx + math.sin(a) * 44, 189 + math.cos(a) * 44
            cv.line([(hx, 189), (ex, ey)], "slate0", 1)
            cv.rect(int(ex) - 3, int(ey), 6, 4, "grey1")
            cv.arc(int(ex), int(ey) + 7, 4, 4, 0, 200, "grey1", width=2)
    sc.layer("machine", machine, depth=1.0, static=False)
    sc.layer("hooks", hooks, depth=0.8, static=False)
    sc.kind("crane hook", "locker")
    sc.kind("factory window", "roof truss", "overhead magnet", "belt roller", "eddy rotor", "bin", "steel can", "aluminum can")

    def cans_layer(cv, t):
        for k, kind, x0, tm in plan:
            x, y, ang, vis = can_state(k, kind, x0, tm, t)
            if vis and -40 < x < 310:
                _can(cv, int(x), int(y), kind, ang)
    sc.layer("cans", cans_layer, depth=1.0, static=False)
    sc.secondary("belt runs", "rotor spins", "cans lift and fly")
    sc.light((88, 212), 9, "gold", 0.6, gate=lambda t: P("lamp", t))
    sc.light((216, 212), 9, "gold", 0.6, gate=lambda t: P("lamp", t))
    sc.particles("grit", (0, 200, 270, 220), 30, vel=(4, -1), life=6, colors=("grey4", "gold"), sway=(2, 0.4), depth=0.9, twinkle=0.3)
    sc.anchor("overhead", (96, 280))
    sc.anchor("rotor", (ROT_X, BELT_Y))

    def alu_can(t):
        best = None
        for k, kind, x0, tm in plan:
            if kind != "alu":
                continue
            x, y, ang, vis = can_state(k, kind, x0, tm, t)
            if vis and y == BELT_Y and 110 < x < ROT_X - 6 and (best is None or x > best[0]):
                best = (x, y - 14)
        return best or (ROT_X - 20, BELT_Y - 14)
    sc.anchor("alu_can", alu_can)
    sc.anchor("jam", (96, 320))
    sc.anchor("subject", (130, 350))
    sc.subject(lambda t: (20, 266, 260, 440),
               parts=lambda t: [(MAG_X[0] - 8, 266, MAG_X[1] + 8, 292), (-20, BELT_Y - 26, ROT_X + 14, BELT_Y + 20),
                                (40, 296, 150, 360)])
    if t_jam is not None:
        sc.event(t_jam, "magnet grabs every can")
    for k, kind, x0, tm in plan:
        if tm["mag"] is not None and 0 < tm["mag"] < sc.dur and grabbed(kind, tm["mag"]):
            sc.event(tm["mag"], "can lifts")
    sc.inside("belt", lambda t: (-20, BELT_Y, ROT_X, BELT_Y + 8), (-48, 100, 318, 480))
    sc.info["sim"] = "can positions from integrated belt travel; lift and fling events from that travel"


def _mri(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="cool ceiling panels", rim="blue bore glow on the table edge", practicals=["warm control window", "warning lamp"])
    CX, CY, BR = 150, 262, 40

    def room(cv, t):
        cv.rect(-48, -48, cv.w, 152, "blue0")
        cv.rect(-48, 104, cv.w, 240, "blue1")
        cv.rect(-48, 104, cv.w, 3, "grey3")
        props.noise_tex(cv, -48, 108, cv.w, 230, ("grey4",), 21, scale=3, thresholds=(0.74,))
        for x in range(-48, 320, 40):
            cv.rect(x, 108, 1, 232, "blue0")
        cv.rect(-30, 140, 70, 60, "slate2")                   # control window, warm
        cv.vgrad(-26, 144, 62, 52, [(0, "gold"), (1, "orange")])
        cv.rect(4, 144, 2, 52, "slate2")
        perspective_floor(cv, 338, 530, 150, 26, ("cream0", "grey3"), "grey4", cam_h=70.0)
        cv.rect(198, 230, 46, 110, "grey3")                   # cabinet
        cv.rect(198, 230, 46, 3, "white")
        cv.rect(220, 236, 2, 100, "grey1")
        cv.rect(214, 280, 4, 10, "slate2")
        cv.rect(224, 280, 4, 10, "slate2")
        cv.poly([(221, 150), (236, 176), (206, 176)], "gold", outline="slate1")   # generic warning sign
        cv.rect(220, 158, 2, 10, "slate1")
        cv.rect(220, 170, 2, 2, "slate1")
        for x in (40, 230):
            cv.rect(x - 22, 104, 44, 6, "white")
    sc.layer("room", room, depth=0.8)

    def scanner(cv, t):
        cv.rect(CX - 82, CY - 86, 164, 172, "grey4")
        cv.rect(CX - 82, CY - 86, 164, 4, "white")
        props.noise_tex(cv, CX - 80, CY - 82, 152, 166, ("grey3",), 33, scale=3, thresholds=(0.82,))
        for yy in range(CY - 40, CY + 86, 12):
            cv.rect(CX - 82, yy, 164, 1, "grey3")
        for xx in range(CX - 78, CX + 78, 10):
            cv.rect(xx, CY + 70, 6, 2, "grey2")
        cv.rect(CX + 74, CY - 86, 8, 172, "grey2")
        for k in range(5):
            cv.rect(CX - 74, CY - 76 + k * 6, 30, 2, "grey3")
            cv.rect(CX + 40, CY - 76 + k * 6, 30, 2, "grey3")
        cv.rect(CX - 82, CY + 60, 164, 3, "grey3")
        cv.rect(CX - 60, CY + 66, 14, 8, "sky")
        cv.rect(CX - 42, CY + 66, 14, 8, "green2")
        cv.ellipse(CX, CY, BR + 10, BR + 10, "grey2")
        cv.ellipse(CX, CY, BR, BR, "navy")
        cv.ellipse(CX, CY, BR - 6, BR - 6, "indigo")
        cv.arc(CX, CY, BR - 3, BR - 3, 200, 340, "sky")
        # table out of the bore
        cv.poly([(CX - 20, CY + 18), (CX + 20, CY + 18), (CX + 44, 430), (CX - 44, 430)], "cream1")
        cv.poly([(CX - 44, 430), (CX + 44, 430), (CX + 44, 440), (CX - 44, 440)], "grey2")
        cv.rect(CX - 10, 440, 20, 30, "grey1")
        for k in range(4):
            cv.rect(CX - 26 + k * 3, 330 + k * 22, 52 - k * 6 + k * 12, 2, "blue1")
        cv.rect(CX - 14, CY + 24, 28, 8, "cream0")
    sc.layer("scanner", scanner, depth=1.0)
    sc.kind("wall panel", "control window", "floor tile", "scanner housing", "bore", "patient table")

    def drift(x, y, k, t):
        p = _sm(0, 1, float(P("pull", t))) * k
        return x + (CX - x) * p, y + (CY - y) * p

    def movers(cv, t):
        # trolley
        x, y = drift(46, 412, 0.55, t)
        tilt = int(_sm(0, 1, float(P("pull", t))) * 4)
        cv.rect(int(x) - 26, int(y) - 46, 52, 4, "grey1")
        cv.rect(int(x) - 26, int(y) - 20, 52, 4, "grey1")
        cv.rect(int(x) - 24, int(y) - 46, 3, 46, "slate3")
        cv.rect(int(x) + 21, int(y) - 46 + tilt, 3, 46 - tilt, "slate3")
        cv.ellipse(int(x) - 20, int(y) + 2, 4, 4, "slate1")
        cv.ellipse(int(x) + 20, int(y) + 2, 4, 4, "slate1")
        tx, ty = drift(46, 360, 0.75, t)                      # tools on the tray fly ahead
        cv.line([(tx - 14, ty), (tx - 4, ty - 6)], "grey1", 2)
        cv.ellipse(int(tx - 2), int(ty - 6), 3, 2, None, outline="grey1")
        cv.rect(int(tx) + 4, int(ty) - 3, 12, 3, "grey3")
        cv.rect(int(tx) + 14, int(ty) - 5, 3, 7, "grey1")
        # chair
        x, y = drift(236, 420, 0.5, t)
        cv.rect(int(x) - 14, int(y) - 22, 28, 5, "teal")
        cv.rect(int(x) + 10, int(y) - 50, 5, 30, "teal")
        cv.rect(int(x) - 12, int(y) - 17, 3, 17, "slate2")
        cv.rect(int(x) + 9, int(y) - 17, 3, 17, "slate2")
        # paper clip
        c = float(P("clip", t))
        e = c ** 2
        x0, y0 = 78, 396
        x, y = x0 + (CX - 6 - x0) * e, y0 + (CY + 10 - y0) * e - math.sin(math.pi * e) * 20
        if 0.02 < c < 0.999:
            for k in range(1, 7):
                ce = max(0.0, c - k * 0.03) ** 2
                px_, py_ = x0 + (CX - 6 - x0) * ce, y0 + (CY + 10 - y0) * ce - math.sin(math.pi * ce) * 20
                cv.rect(int(px_) - 1, int(py_) - 1, 3, 2, "gold" if k < 3 else "grey3")
        cv.frame(int(x) - 6, int(y) - 3, 12, 7, "ink")
        cv.frame(int(x) - 5, int(y) - 2, 10, 5, "white")
        cv.rect(int(x) - 2, int(y), 5, 1, "white")
    def field(cv, t):
        for k in range(4):
            a0 = math.degrees(t * 1.8) + k * 90
            cv.arc(CX, CY, BR + 22, BR + 20, a0, a0 + 50, "sky", width=5)
            a1 = -math.degrees(t * 1.3) + k * 90 + 45
            cv.arc(CX, CY, BR + 38, BR + 33, a1, a1 + 40, "white", width=4)
    sc.layer("field", field, depth=1.0, static=False)
    sc.kind("field dots")
    sc.layer("movers", movers, depth=1.0, static=False)
    sc.kind("trolley", "chair", "tools", "paper clip")
    sc.secondary("clip streaks to the bore", "trolley and chair drift", "bore glow pulses")
    sc.light((CX, CY), 70, "sky", 0.5, gate=lambda t: 0.7 + 0.3 * math.sin(t * 3.0))
    sc.light((4, 170), 32, "gold", 0.5, gate=lambda t: P("lamp", t))
    _dust(sc, (0, 120, 270, 220))
    sc.anchor("bore", (CX, CY))
    sc.anchor("clip", lambda t: (78 + (CX - 6 - 78) * float(P("clip", t)) ** 2, 396 + (CY + 10 - 396) * float(P("clip", t)) ** 2))
    sc.anchor("trolley", lambda t: drift(46, 380, 0.55, t))
    sc.anchor("subject", (CX, 300))
    sc.subject(lambda t: (CX - 82, CY - 100, CX + 82, 440),
               parts=lambda t: [(CX - 82, CY - 86, CX + 82, CY + 86), (CX - 44, CY + 18, CX + 44, 440)])
    tc = _cross(sc, "clip", 0.05)
    if tc:
        sc.event(tc, "clip flies")
    tp = _cross(sc, "pull", 0.05)
    if tp:
        sc.event(tp, "trolley drifts")
    sc.inside("trolley", lambda t: (drift(46, 412, 0.55, t)[0] - 26, drift(46, 412, 0.55, t)[1] - 46,
                                    drift(46, 412, 0.55, t)[0] + 26, drift(46, 412, 0.55, t)[1] + 6), (-30, 100, 300, 480))
    sc.info["sim"] = "clip path eases in with the cube of its track (the pull grows as it nears the bore)"


def _tubes(sc):
    P = sc.P
    sc.calm_y = 104
    sc.lights(key="window light from the right", rim="warm lamp rim on the tube edges", practicals=["desk lamp", "eddy glow"])
    _room(sc, floor_y=470, window=False, dark=True)
    TOP, H = 136, 304                                  # tube top y and length in px
    L = float(P("tube_m"))
    ppm = H / L
    XL, XR = 82, 192
    T = float(P("fall_s"))
    v = L / T
    g = float(P("g"))
    tff = math.sqrt(2 * L / g)
    sc.size("aluminum tube", L, H)

    def clock(t):
        return max(0.0, float(P("clock", t)))

    def depth_l(t):
        return min(L, v * clock(t))

    def ghost(t):
        c = clock(t)
        return min(L, 0.5 * g * c * c)

    sc.value("elapsed_s", lambda t: min(T, clock(t)))
    sc.value("ghost_s", lambda t: min(tff, clock(t)))
    sc.value("depth_m", depth_l)

    def stand(cv, t):
        props.noise_tex(cv, -48, 108, cv.w, 334, ("blue0",), 41, scale=3, thresholds=(0.68,))
        for ty in range(118, 440, 18):                            # tiled lab wall
            cv.rect(-48, ty, cv.w, 1, "slate3")
            off = 9 if (ty // 18) % 2 else 0
            for tx in range(-48 + off, 320, 18):
                cv.rect(tx, ty, 1, 18, "slate3")
        for x in (XL, XR):                                         # cast shadows of the tubes, lamp at the left
            for yy in range(TOP + 4, TOP + H, 1):
                for xx in range(x + 14, x + 22):
                    if (xx + yy) % 2 == 0:
                        cv.px(xx, yy, "slate2")
        # desk lamp clamped at the top left, the key light of the scene
        cv.rect(-48, 104, 70, 6, "slate1")
        cv.rect(14, 108, 4, 14, "slate1")
        cv.poly([(2, 120), (30, 120), (36, 134), (-4, 134)], "green1")
        cv.rect(4, 133, 28, 2, "gold")
        cv.rect(98, 250, 78, 190, "grey3")                       # pegboard behind the stopwatch
        cv.frame(98, 250, 78, 190, "grey1")
        for py in range(256, 436, 6):
            for px_ in range(103, 172, 6):
                cv.px(px_, py, "slate2")
        cv.rect(-48, 446, cv.w, 84, "tan")
        for y in range(450, 530, 9):
            cv.rect(-48, y, cv.w, 1, "ochre")
        for x in (XL, XR):
            cv.rect(x - 24, 440, 48, 8, "umber")
            cv.rect(x - 24, 440, 48, 2, "brown")
            cv.rect(x + 18, 110, 4, 330, "slate1")
            cv.rect(x + 8, TOP + 6, 14, 5, "slate2")
    sc.layer("stand", stand, depth=1.0)

    def tube(cv, x, cut=True):
        cv.rect(x - 13, TOP, 26, H, "grey3")
        cv.rect(x - 13, TOP, 4, H, "white")
        cv.rect(x + 9, TOP, 4, H, "grey1")
        if cut:
            cv.rect(x - 6, TOP + 4, 12, H - 8, "grey2")
            cv.rect(x - 6, TOP + 4, 1, H - 8, "slate1")
        cv.ellipse(x, TOP, 13, 4, "grey4", outline="grey1")
        cv.ellipse(x, TOP, 6, 2, "slate1")

    def magnet(cv, x, y):
        cv.rect(x - 7, int(y) - 6, 14, 12, "slate0")
        cv.rect(x - 7, int(y) - 6, 14, 6, "red")
        cv.rect(x - 7, int(y) - 6, 14, 1, "salmon")

    def scene(cv, t):
        tube(cv, XL)
        tube(cv, XR)
        c = clock(t)
        # left: sinking magnet with eddy rings, free-fall ghost
        yl = TOP + 8 + depth_l(t) * ppm * (H - 16) / H
        if 0 < c < T:
            for k, off in enumerate((-12, 12)):
                ph = (t * 3 + k * 0.5) % 1
                cv.ellipse(XL, int(yl + off), 15 + int(ph * 3), 4, None, outline="orange" if ph < 0.6 else "gold")
        magnet(cv, XL, yl)
        yg = TOP + 8 + ghost(t) * ppm * (H - 16) / H
        cv.frame(XL - 8, int(yg) - 7, 16, 14, "white")
        cv.frame(XL - 7, int(yg) - 6, 14, 12, "white")
        gx0, gy0 = 14, 412                                   # free-fall readout, white like the ghost
        cv.rect(gx0 - 3, gy0 - 3, 44, 20, "soot")
        cv.frame(gx0 - 3, gy0 - 3, 44, 20, "white")
        xx = gx0
        for ch in f"{min(tff, c):.2f}":
            if ch == ".":
                cv.rect(xx, gy0 + 11, 2, 2, "white")
                xx += 4
            else:
                _seg_digit(cv, ch, xx, gy0, 7, 14, "white", "slate1")
                xx += 10
        # right: clamps to the wall almost at once
        a = min(1.0, c / 0.12)
        wob = math.sin(c * 30) * 2 * math.exp(-c * 4) if c > 0.12 else 0.0
        magnet(cv, int(XR + 2 * a + wob), TOP + 8 + 4 * a)
        if c > 0.1:
            cv.rect(XR + 5, TOP + 3, 2, 14, "gold")
        # scale bar for the tube length
        cv.rect(57, TOP, 2, H, "slate1")
        cv.rect(52, TOP, 12, 2, "slate1")
        cv.rect(52, TOP + H - 2, 12, 2, "slate1")
        # stopwatch between the tubes
        wx, wy = 137, 300
        cv.rect(wx - 1, wy - 40, 2, 10, "slate1")                 # hook on the pegboard
        cv.ellipse(wx, wy, 26, 26, "slate1")
        cv.ellipse(wx, wy, 23, 23, "cream1")
        cv.rect(wx - 4, wy - 32, 8, 6, "slate1")
        for k in range(12):
            ang = k * math.pi / 6
            cv.rect(int(wx + math.cos(ang) * 20) - 1, int(wy + math.sin(ang) * 20) - 1, 2, 2, "slate2")
        cv.rect(wx + 18, wy - 30, 6, 5, "slate1")
        s = f"{min(T, c):.1f}"
        x0 = wx - 16
        for ch in s:
            if ch == ".":
                cv.rect(x0, wy + 7, 2, 2, "red")
                x0 += 4
            else:
                _seg_digit(cv, ch, x0, wy - 9, 9, 18, "red", "cream0")
                x0 += 12
        # wall plaques: the left tube is today, the right tube is the model
        for txt, y0, side in (("TODAY", TOP + 6, -1), ("MODEL", TOP + 34, 1)):
            cv.rect(105, y0, 64, 22, "soot")
            tip = 98 if side < 0 else 176
            base = 105 if side < 0 else 168
            cv.poly([(tip, y0 + 11), (base, y0 + 4), (base, y0 + 18)], "soot")
            cv.text(txt, 137, y0 + 6, color="gold", outline="soot", align="center", scale=2)
    sc.layer("tubes", scene, depth=1.0, static=False)
    sc.kind("aluminum tube", "magnet", "eddy ring", "ghost marker", "stopwatch", "clamp stand", "bench")
    sc.secondary("magnet sinks", "eddy rings pulse", "right magnet wobbles")
    _dust(sc, (0, 110, 270, 300))
    sc.anchor("tube_l", (XL, TOP + H / 2))
    sc.anchor("tube_r", (XR, TOP + H / 2))
    sc.anchor("tube_top", (XL, TOP))
    sc.anchor("tube_bottom", (XL, TOP + H))
    sc.anchor("magnet_l", lambda t: (XL, TOP + 8 + depth_l(t) * ppm * (H - 16) / H))
    sc.anchor("magnet_r", (XR + 2, TOP + 12))
    sc.anchor("ghost", lambda t: (XL, TOP + 8 + ghost(t) * ppm * (H - 16) / H))
    sc.anchor("watch", (137, 300))
    sc.anchor("ff_readout", (36, 410))
    sc.anchor("dim_mid", (58, TOP + H / 2))
    sc.anchor("dim_top", (58, TOP))
    sc.anchor("dim_bottom", (58, TOP + H))
    sc.light((137, 300), 30, "cream1", 0.35)
    sc.light((16, 136), 16, "gold", 0.8, gate=lambda t: P("lamp", t))
    sc.shaft((16, 136), (90, 440), 26, 120, "gold", 0.16)
    sc.anchor("subject", (137, TOP + H / 2))
    def sbox(t):
        k = _sm(0, 1, float(P("focus", t)))
        return (XL - 14, TOP + (TOP + H - 150 - TOP) * k, XR + 14, TOP + H)

    def sparts(t):
        b = sbox(t)
        return [(XL - 14, b[1], XL + 14, TOP + H), (XR - 14, b[1], XR + 14, TOP + H), (111, 270, 163, 326)]
    sc.subject(sbox, parts=sparts)
    t0 = _cross(sc, "clock", 0.001)
    if t0 is not None:
        sc.event(t0, "both magnets let go")
        sc.event(t0 + tff, "ghost lands")
        if t0 + T < sc.dur:
            sc.event(t0 + T, "magnet lands")
    sc.inside("magnet_l", lambda t: (XL - 6, TOP + 8 + depth_l(t) * ppm * (H - 16) / H - 5, XL + 6,
                                     TOP + 8 + depth_l(t) * ppm * (H - 16) / H + 5), (XL - 13, TOP, XL + 13, TOP + H))
    sc.info["sim"] = "left magnet sinks at tube_m / fall_s; ghost falls as g t^2 / 2; stopwatch shows the clock until fall_s"


def _fore(sc, mode):
    """A foreground plane (depth 1.3) at the bottom corners: a beaker, a railing, a door edge."""
    def fore(cv, t):
        if mode != "mri":
            cv.rect(248, 104, 22, 380, "slate2")               # a pipe down the right edge
            cv.rect(250, 104, 4, 380, "grey1")
            cv.rect(266, 104, 4, 380, "slate0")
            for y in (170, 300, 420):
                cv.rect(244, y, 30, 8, "slate1")
                cv.rect(244, y, 30, 2, "grey2")
        if mode in ("bars", "tubes", "lattice"):
            x, y = 214, 480                                   # glass beaker with a stir rod
            cv.rect(x - 22, y - 50, 44, 50, "blue1")
            cv.rect(x - 22, y - 50, 4, 50, "white")
            cv.rect(x - 22, y - 22, 44, 22, "teal")
            cv.rect(x - 24, y - 52, 48, 3, "grey4")
            cv.line([(x - 8, y - 66), (x + 6, y - 6)], "grey3", 2)
            cv.rect(-40, 444, 82, 40, "umber")                 # book stack
            cv.rect(-40, 444, 82, 3, "ochre")
            cv.rect(-36, 428, 70, 16, "teal")
            cv.rect(-36, 428, 70, 2, "sky")
        elif mode == "conveyor":
            cv.rect(-48, 448, 380, 6, "ochre")                 # yellow guard rail in front
            for x in range(-40, 330, 46):
                cv.rect(x, 448, 6, 40, "ochre")
                cv.rect(x, 448, 2, 40, "gold")
            cv.rect(-48, 468, 380, 5, "ochre")
            cv.rect(-48, 448, 380, 1, "gold")
        elif mode == "mri":
            cv.rect(236, 104, 50, 380, "grey2")                # door frame edge at the right
            cv.rect(236, 104, 3, 380, "white")
            cv.rect(250, 104, 2, 380, "grey1")
            cv.rect(242, 260, 4, 30, "grey4")
            cv.rect(-48, 458, 380, 30, "grey1")
            cv.rect(-48, 458, 380, 2, "grey3")
    sc.layer("foreground", fore, depth=1.3)
    sc.kind("foreground prop")


def build(sc):
    mode = sc.P("mode")
    {"table": _table, "lattice": _lattice, "bars": _bars, "conveyor": _conveyor, "mri": _mri, "tubes": _tubes}[mode](sc)
    if mode != "table":
        _fore(sc, mode)
