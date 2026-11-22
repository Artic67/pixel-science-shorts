"""Tuned mass damper in a skyscraper: the tower against a dusk typhoon sky, or a cutaway of its top floors with the
sphere on cables and the hydraulic dampers below. Driven by a coupled 2-DOF building + damper simulation."""
import math

from psl import props, sims

NAME = "bk_tmd_tower"
DOC = ("Skyscraper with a tuned mass damper under a dusk typhoon sky. Views: tower (the whole tower sways, a lit "
       "cutaway window near the top shows the sphere; the sphere is drawn larger than life there) and damper (cutaway "
       "of the top floors: steel sphere on cable bundles, hydraulic dampers below that glow as they work, glass "
       "curtain wall with the storm outside). Modes: still (the tower sways, the sphere hangs still in space) and sim "
       "(coupled 2-DOF building + damper ODE under a steady wind push; drawn sway is exaggerated, numbers are the sim's).")
PARAMS = {
    "view": ("damper", "tower, damper or twin (two copies of the tower: NO BALL and BALL, the BALL one swaying "
                       "twin_ratio as far)"),
    "mode": ("sim", "sim (coupled building + damper ODE) or still (tower sways, sphere hangs still)"),
    "period_s": (6.58, "building sway period in seconds"),
    "mass_ratio": (0.0166, "damper mass / building effective mass"),
    "damper_zeta": (0.037, "damper damping ratio"),
    "building_zeta": (0.015, "building structural damping ratio"),
    "tuning": (0.0, "damper / building frequency ratio; 0 uses Den Hartog 1/(1+mass_ratio), a textbook choice"),
    "time_scale": (1.0, "simulated seconds per film second; a tag shows it when it is not 1"),
    "phase_s": (0.0, "start the scene this many simulated seconds into the steady sway"),
    "sway": (1.0, "drawn sway size 0..1.5 (animatable); 0 holds the tower upright"),
    "wind": (0.6, "wind streaks and rain 0..1 (animatable)"),
    "heat": (1.0, "glow of the working dampers 0..1 (animatable)"),
    "highlight": ("none", "none, cables, dampers or ball: brightens that part"),
    "glow": (0.8, "dusk sun glow behind the storm (animatable)"),
    "tower_m": (508.0, "tower view: real height of the tower to the spire tip in metres; declares the drawn tower's scale"),
    "glass_rain": (1.0, "tower view: rain running down the glass in front of the lens (foreground plane) 0..1; 0 turns it "
                        "off. The damper view is an interior: its rain stays outside the curtain wall and dark steel "
                        "columns are its foreground"),
    "sway_px": (12, "tower view: drawn top sway in px at sway = 1"),
    "inset_scale": (1.0, "tower view: size of the cutaway window and its sphere (a symbol), 1 = default"),
    "frame_px": (9, "damper view: drawn building (floors, columns, glass) sway in px at sway = 1"),
    "ball_px": (20, "damper view: drawn sphere swing relative to its floor in px at sway = 1"),
    "rest_marks": (False, "damper view: fixed dashed rest lines; the floor arrow shows the floor's offset from rest, the "
                          "ball arrow the sphere's offset from the floor, and both are drawn only while the sim has them "
                          "pointing opposite ways"),
    "plumb": (False, "tower view: a fixed dashed upright line at the spire, so the sway reads against it"),
    "sky_style": ("flat", "flat (smooth dusk gradient) or bands (dithered gradient bands and a distant cloud layer; low "
                          "clouds kept clear of the sun)"),
    "end_at_start": (False, "run the scene clock so its last frame is the t = 0 frame of a scene with the same params "
                            "and seed (a closing scene that loops back to the opening one)"),
    "person": (False, "damper view: a 1.7 m person on the 88F viewing deck at the sphere's scale, walking in then idle"),
    "person_walk": ([0.5, 2.5], "damper view: [start, end] seconds of the person's walk-in"),
    "intro_s": (0.0, "damper view: open on the tower exterior, dissolve to its window at 2x, then into the chamber, "
                     "over this many seconds (fixed scales only, no fractional zoom); 0 is off"),
    "slowmo": (0.0, "film second at the centre of a slow-motion beat (sim time slows); -1 picks the first sphere "
                    "peak after 1.5 s with floor and sphere opposite; 0 is off"),
    "slowmo_s": (1.0, "length of the slow-motion beat in film seconds"),
    "slowmo_rate": (0.4, "sim speed during the slow-motion beat"),
    "label_scale": (2, "scale of the archetype's own labels (floor numbers, FLOOR/BALL, slow-motion and speed tags); "
                       "above 1 they also get a dark plate"),
    "ball_key": (0.0, "damper view: key light on the sphere 0..1 (the sphere is the brightest area, with a lit rim on "
                      "its upper right; the ceiling pool dims to match); 0 is off"),
    "sun_halo": (0.0, "tower view, bands sky: dithered glow rings round the sun and a warm light on the tower's lit face "
                      "0..1; 0 is off"),
    "inset_callout": (False, "tower view: the window on the tower stays tower-sized and a framed callout beside the tower "
                             "(left side) shows it at inset_scale, with leader lines from the window"),
    "twin_ratio": (0.663, "twin view: sway of the BALL tower relative to the NO BALL tower"),
}
CAMERAS = {
    "hold_breathe": [{"f0": 0, "f1": 0.5, "from": {"x": 0, "y": 0, "zoom": 1.04}, "to": {"x": 0, "y": -3, "zoom": 1.08}, "ease": "inout"},
                     {"f0": 0.5, "f1": 1, "to": {"x": 0, "y": 0, "zoom": 1.04}, "ease": "inout"}],
    "wide_push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 6, "zoom": 1.0}, "to": {"x": 0, "y": -6, "zoom": 1.16}, "ease": "inout"}],
    "ball_zoom": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 2, "zoom": 1.05}, "ease": "linear"},
                  {"f0": 0.3, "f1": 1, "to": {"anchor": "ball", "zoom": 1.45}, "ease": "inout"}],
    "deck_zoom": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": -6, "zoom": 1.05}, "to": {"x": 0, "y": 0, "zoom": 1.1}, "ease": "linear"},
                  {"f0": 0.3, "f1": 1, "to": {"anchor": "damper_deck", "zoom": 1.32}, "ease": "inout"}],
    "damper_zoom": [{"f0": 0, "f1": 0.3, "from": {"x": 0, "y": -10, "zoom": 1.05}, "to": {"x": 0, "y": -4, "zoom": 1.1}, "ease": "linear"},
                    {"f0": 0.3, "f1": 1, "to": {"anchor": "dampers", "zoom": 1.55}, "ease": "inout"}],
    "tilt_down": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": -34, "zoom": 1.15}, "to": {"x": 0, "y": 34, "zoom": 1.15}, "ease": "inout"}],
}
ANCHORS = ["subject", "ball", "cables", "dampers", "floor92", "floor87", "tower_top", "window", "damper_deck"]
VALUES = ["period_s", "mass_ratio_pct", "damper_zeta_pct", "building_zeta_pct", "tuning", "phase_deg", "elapsed_s", "sways"]

GROUND = 468
TOP = 112              # spire tip in the tower view
SWAY_PX = 12           # tower view: drawn top sway at sway = 1
# damper view
F92, F87 = 128, 440    # floor lines of the 92nd and 87th floors
FLOOR_STEP = (F87 - F92) / 5
BALL_C, BALL_R = (135, 318), 38
VOID = (64, 206)       # the central opening through the floors
BX_PX, BZ_PX = 9, 20   # damper view: drawn building and sphere sway at sway = 1


def _sim(sc):
    P = sc.P
    ts = float(P("time_scale"))
    s = sims.coupled_tmd(float(P("period_s")), float(P("mass_ratio")), float(P("building_zeta")),
                         float(P("damper_zeta")), tuning=float(P("tuning")) or None,
                         dur=sc.dur * ts + float(P("phase_s")) + 2)
    return s, ts


def build(sc):
    P, pal = sc.P, sc.pal
    view, mode = P("view"), P("mode")
    sim, ts = _sim(sc)
    ph = float(P("phase_s"))
    T = float(P("period_s"))
    if abs(ts - 1) > 1e-6:
        sc.time_scale_note = f"SPEED X{ts:g}"
        if int(P("label_scale")) > 1:
            sc.time_scale_style = {"size": int(P("label_scale")), "plate": True, "lift": 8}
    sc.info["sim"] = "coupled 2-DOF building + tuned mass damper ODE (RK4), steady wind push at the building period"

    slow = [0.0]
    sd, sr = float(P("slowmo_s")), float(P("slowmo_rate"))

    def warp(t):                                     # film time -> scene time with an optional slow-motion beat
        tc = slow[0]
        if not tc:
            return t
        if t < tc - sd / 2:
            return t + sd / 2 * (1 - sr)
        if t > tc + sd / 2:
            return t - sd / 2 * (1 - sr)
        return tc + (t - tc) * sr

    def ts_(t):
        return warp(t) * ts + ph

    if mode == "still" or view == "twin":
        def bx(t):                                   # building sway, -1..1
            return P("sway", t) * math.sin(2 * math.pi * ts_(t) / T)

        def bz(t):                                   # sphere relative to its floor: it stays where it is in space
            return -bx(t) * BX_PX / BZ_PX

        def zvel(t):
            return 0.0
    else:
        def bx(t):
            return P("sway", t) * sim.at(ts_(t), "x")

        def bz(t):
            return P("sway", t) * sim.at(ts_(t), "z")

        def zvel(t):
            return P("sway", t) * sim.at(ts_(t), "w")

    sc.value("period_s", lambda t: sim.period if mode == "sim" else T)
    sc.value("mass_ratio_pct", lambda t: 100.0 * float(P("mass_ratio")))
    sc.value("damper_zeta_pct", lambda t: 100.0 * float(P("damper_zeta")))
    sc.value("building_zeta_pct", lambda t: 100.0 * float(P("building_zeta")))
    sc.value("tuning", lambda t: sim.tuning)
    sc.value("phase_deg", lambda t: sim.phase_deg)
    sc.value("elapsed_s", lambda t: ts_(t))
    sc.value("sways", lambda t: math.floor(ts_(t) / T))
    for k in range(1, 20):
        tk = (k * T / 2 - ph) / ts
        if 0 < tk < sc.dur:
            sc.event(tk, "sway turns")

    sm = float(P("slowmo"))
    if sm < 0:                                       # first sphere peak (relative to its floor) with the floor opposite
        n = int(sc.dur * sc.fps)
        zs = [bz(i / sc.fps) for i in range(n + 1)]
        for i in range(max(1, int(1.5 * sc.fps)), n - int(0.6 * sc.fps)):
            if abs(zs[i]) >= abs(zs[i - 1]) and abs(zs[i]) >= abs(zs[i + 1]) and zs[i] * bx(i / sc.fps) < 0:
                sm = i / sc.fps
                break
        else:
            sm = 0.0
    if sm > 0:
        slow[0] = sm
        sc.event(sm - sd / 2, "slow motion in")
        sc.event(sm + sd / 2, "slow motion out")
        sc.info["slowmo"] = (sm - sd / 2, sm + sd / 2, sr)

    _sky(sc, view)
    if view == "tower":
        _tower(sc, bx, bz)
    elif view == "twin":
        _twin(sc, bx)
    else:
        _damper(sc, bx, bz, zvel, slow=(slow[0], sd, sr))
    amt = float(P("glass_rain"))
    if amt > 0 and view in ("tower", "twin"):        # foreground plane: rain on the glass between camera and tower
        props.glass_rain_layer(sc, amt)
    if view == "damper" and float(P("intro_s")) > 0:
        _intro(sc, float(P("intro_s")))
    if P("end_at_start"):
        _shift_clock(sc, -(sc.frames - 1) / sc.fps)   # the last frame lands on t = 0


def _shift_clock(sc, shift):
    """Every layer, effect, particle and parameter track sees t + shift (motion keys keep film time)."""
    from psl.scene import Scene
    for it in sc.items:
        if it["kind"] == "fx":
            it["fn"] = (lambda fn: lambda frame, t, s: fn(frame, t + shift, s))(it["fn"])
        elif not it["static"]:
            it["draw"] = (lambda dr: lambda cv, t: dr(cv, t + shift))(it["draw"])
    p0 = sc.P
    sc.P = lambda name, t=None, default=None: p0(name, None if t is None else t - shift, default)
    sc._maps = lambda depth, drift=(0.0, 0.0), t=0.0: Scene._maps(sc, depth, drift, t + shift)


B4 = [[0, 8, 2, 10], [12, 4, 14, 6], [3, 11, 1, 9], [15, 7, 13, 5]]


def _bayer(h, w):
    import numpy as np
    b = (np.array(B4, dtype=np.float32) + 0.5) / 16
    return np.tile(b, (h // 4 + 1, w // 4 + 1))[:h, :w]


def _intro(sc, dur):
    """Open on the tower exterior, dissolve to its window at exactly 2x, then dissolve into the chamber."""
    import numpy as np
    from archetypes import build_scene
    base = {"view": "tower", "mode": "still", "sway": 1.0, "wind": 0.3, "sway_px": 20, "glass_rain": 0.0,
            "sky_style": sc.P("sky_style")}

    def child(st):
        spec = {"id": sc.id + "_ext", "seed": str(sc.spec.get("seed", sc.id)), "archetype": NAME, "dur": sc.dur,
                "params": base, "subject_may_enter_caption": True,
                "camera": {"moves": [{"t0": 0, "t1": sc.dur, "from": st, "to": st, "ease": "linear"}]}}
        return build_scene(spec, sc.pal, film_seed=sc.seed, fps=sc.fps, size=(sc.W, sc.H))
    wide, near = child({"x": 0, "y": 0, "zoom": 1.0}), child({"anchor": "window", "zoom": 2.0})
    f1, f2, f3 = dur * 0.38, dur * 0.58, dur * 0.77
    mask = _bayer(sc.H, sc.W)
    mask[:98] = 0.5                                  # the caption rows switch in one step, no dither under the text

    def fx(frame, t, s):
        if t >= dur:
            return
        f = int(round(t * s.fps))
        if t < f1:
            frame[:] = wide.render(f)
        elif t < f2:
            k = (t - f1) / (f2 - f1)
            frame[:] = np.where((mask < k)[..., None], near.render(f), wide.render(f))
        elif t < f3:
            frame[:] = near.render(f)
        else:
            k = (t - f3) / (dur - f3)
            frame[:] = np.where((mask < k)[..., None], frame, near.render(f))
    sc.fx("intro", fx, covers=True)
    sc.event(f1, "dissolve to the window")
    sc.event(f3, "dissolve into the chamber")
    sc.kind("exterior intro")


def _clamp_x(sc, x, w, m=6, depth=1.0):
    """Home-view x for something w px wide so it lands >= m px inside the screen under the current camera."""
    cx, _, z = sc.cam
    zl, _ = sc._zy(z, depth)
    lo = (m - sc.W / 2) / zl + sc.W / 2 + cx * depth
    hi = (sc.W - m - sc.W / 2) / zl + sc.W / 2 + cx * depth - w
    return max(lo, min(hi, x))


def _clamp_y(sc, y, h, m=6, depth=1.0):
    """Home-view y for something h px tall so it lands >= m px inside the screen under the current camera."""
    _, cy, z = sc.cam
    zl, dy = sc._zy(z, depth)
    lo = (m - sc.H / 2) / zl + sc.H / 2 + cy * dy
    hi = (sc.H - m - sc.H / 2) / zl + sc.H / 2 + cy * dy - h
    return max(lo, min(hi, y))


def _text_w(s, scale=1):
    from psl.font import font
    return font("label8").width(s) * scale


def _band_sky(sc, cv, y0, y1, cols):
    """Hard colour bands with ordered-dither seams between them."""
    import numpy as np
    a = cv.get()
    H, W = a.shape[:2]
    rows = np.arange(H, dtype=np.float32) - cv.oy
    u = np.clip((rows - y0) / ((y1 - y0) / len(cols)) - 0.5, 0, len(cols) - 1.0001)
    i = np.floor(u).astype(int)
    r = np.clip(((u - i) - 0.36) / 0.28, 0, 1)
    pick = np.where(_bayer(H, W) < r[:, None], np.minimum(i + 1, len(cols) - 1)[:, None], i[:, None])
    lut = np.array([sc.pal.c(c)[:3] for c in cols], dtype=np.uint8)
    a[..., :3] = lut[pick]
    a[..., 3] = 255
    cv.set(a)


def _sky(sc, view="tower"):
    P, pal = sc.P, sc.pal
    rng = sc.rng("storm")
    bands = P("sky_style") == "bands"
    if bands:
        sc.layer("sky", lambda cv, t: _band_sky(sc, cv, 100, GROUND + 4,   # seams below the caption rows
                                                ("indigo", "violet1", "mauve", "rose", "salmon")),
                 depth=0.0)

        def distant(cv, t):                          # thin far stratus, wide and flat, high in the sky
            r = sc.rng("distant")
            for _ in range(7):
                w = int(r.integers(80, 150))
                props.cloud(cv, int(r.integers(-48, 300)), int(r.integers(150, 250)), w, max(4, w * 0.09),
                            "rose", "mauve", "violet1")
        sc.layer("distant_clouds", distant, depth=0.06, drift=(-2.0, 0))
        sc.kind("distant cloud")
    else:
        sc.layer("sky", lambda cv, t: props.sky(cv, "dusk", -48, GROUND + 4), depth=0.0)
    sc.layer("sun", lambda cv, t: (cv.ellipse(206, 300, 20, 20, pal.mix("orange", "gold", 0.5)),
                                   cv.ellipse(206, 300, 14, 14, "gold"), cv.ellipse(206, 300, 9, 9, "cream1")), depth=0.04)
    sc.light((206, 300), 120, "orange", 1.0, depth=0.04, gate=lambda t: P("glow", t))
    halo = float(P("sun_halo"))
    if halo > 0 and bands:
        def sun_halo(cv, t):                         # dithered glow rings round the disc (the band sky has no soft glow)
            import numpy as np
            a = cv.get()
            H_, W_ = a.shape[:2]
            yy, xx = np.mgrid[0:H_, 0:W_]
            d = np.hypot(xx - cv.ox - 206, yy - cv.oy - 300)
            b = _bayer(H_, W_)
            for r0, r1, col, k in ((22, 44, "gold", 0.75), (44, 66, "salmon", 0.5)):
                u = np.clip((r1 - d) / (r1 - r0), 0, 1) * k * halo
                m = (d >= r0 - 1) & (d < r1) & (b < u)
                a[m, :3] = sc.pal.c(col)[:3]
                a[m, 3] = 255
            cv.set(a)
        sc.layer("sun_halo", sun_halo, depth=0.04)
        sc.light((206, 300), 70, "gold", 0.6 * halo, depth=0.04)
        sc.kind("sun halo")

    def typhoon(cv, t):                              # a heavy spiral band of storm cloud over the upper sky
        r = sc.rng("bands")
        top = 112 if bands else 70                   # bands: the caption rows stay plain sky
        for i in range(7):
            y = top + i * 26 + int(r.integers(-6, 6))
            props.cloud_bank(cv, r, y - 8, y + 8, 5, ("rose", "mauve", "violet1"), wmin=40, wmax=90)
        if bands:
            props.cloud_bank(cv, r, 104, 130, 6, ("rose", "mauve", "violet1"), wmin=50, wmax=100)
        else:
            props.cloud_bank(cv, r, 20, 90, 6, ("salmon", "rose", "mauve"), wmin=50, wmax=100)
    sc.layer("typhoon", typhoon, depth=0.1, drift=(-4.0, 0))

    def low(cv, t):
        if bands:                                    # wide low cloud below the sun's disc, never a small dark puck
            props.cloud_bank(cv, sc.rng("low"), 372, 410, 4, ("gold", "salmon", "rose"), wmin=80, wmax=140)
        else:
            props.cloud_bank(cv, sc.rng("low"), 250, 330, 6, ("gold", "salmon", "rose"), wmin=30, wmax=70)
    sc.layer("low_clouds", low, depth=0.2, drift=(-9.0, 0))

    def city(cv, t):
        r = sc.rng("city")
        props.mountains(cv, GROUND - 6, 70, sc.seed % 977 + 3, "mauve", shade="violet1")
        x = -48
        while x < 320:
            w, h = int(r.integers(8, 18)), int(r.integers(14, 46))
            props.tower(cv, x, GROUND, w, h, body="violet1", edge="rose", rng=r, lit_share=0.45, spire=False)
            x += w + int(r.integers(1, 6))
    sc.layer("city", city, depth=0.35)
    sc.particles("rain", (-60, -40, 400, 520), 90, vel=(-70, 160), life=3.0, colors=("grey4", "blue1"), sway=(0, 0),
                 depth=1.2 if view == "tower" else 0.5, streak=4, gate=lambda t: max(0.0, min(1.0, P("wind", t))))
    sc.kind("sky gradient", "typhoon cloud band", "low cloud", "far mountains", "city tower", "lit window", "rain")


def _tower_shape():
    """Segments of the stylised tower, bottom to top: (y_bottom, y_top, half width bottom, half width top, colour)."""
    segs = [(GROUND, 438, 40, 36, "slate3"), (438, 336, 22, 19, "teal")]
    y = 336
    for _ in range(8):                               # eight flared stacked sections
        segs.append((y, y - 17, 17, 23, "teal"))
        y -= 17
    segs.append((y, y - 14, 15, 12, "teal"))         # the top floors, where the damper hangs
    segs.append((y - 14, y - 26, 9, 7, "slate3"))
    return segs, y - 26


def _tower(sc, bx, bz):
    P, pal = sc.P, sc.pal
    segs, roof = _tower_shape()
    cx = 135
    H = GROUND - TOP
    spx = float(P("sway_px"))
    kk = float(P("inset_scale"))

    def dx(y, t):
        return spx * bx(t) * (max(GROUND - y, 0) / H) ** 1.6

    win_y = 232                                      # cutaway window (a symbol, drawn larger than life)
    win = (round(22 * kk), round(18 * kk))
    br = 7 * kk                                      # sphere radius in the window
    ball_dy = 3 * kk                                 # sphere centre below the window centre
    zs = BZ_PX * 0.5 * kk                            # sphere swing in the window
    zmax = win[0] - br - 2

    def ball_off(t):                                 # sphere offset from the window centre, kept inside its walls
        return max(-zmax, min(zmax, bz(t) * zs))

    callout = bool(P("inset_callout"))
    if callout:                                      # tower-sized window on the tower, magnified callout beside it
        z1 = 22 - 7 - 2

        def ball_off1(t):
            return max(-z1, min(z1, bz(t) * BZ_PX * 0.5))
        sc.layer("tower", _tower_painter(sc, cx, dx, 1.0, ball_off1), depth=1.0, static=False)
        hw, hh = win
        ccx0, ccy = cx - 22 - 12 - hw, win_y - 6     # callout centre at rest (it rides the window's sway)

        def ccx(t):
            return ccx0 + dx(win_y, t)

        def call(cv, t):
            wx = cx + dx(win_y, t)
            c0 = ccx(t)
            for (ax, ay), (bx_, by_) in (((wx - 22, win_y - 18), (c0 + hw + 2, ccy - hh - 2)),
                                         ((wx - 22, win_y + 18), (c0 + hw + 2, ccy + hh + 2))):
                cv.line([(ax, ay + 1), (bx_, by_ + 1)], "slate0")
                cv.line([(ax, ay), (bx_, by_)], "cream1")
            cv.frame(wx - 23, win_y - 19, 46, 38, "cream1")
            _draw_window(sc, cv, c0, ccy, kk, ball_off(t), True)
            cv.frame(c0 - hw - 3, ccy - hh - 3, 2 * hw + 6, 2 * hh + 6, "cream1")
        sc.layer("callout", call, depth=1.0, static=False)
        sc.kind("callout frame", "leader line")
        bxw = lambda t: ccx(t)                       # noqa: E731  (ball and window box live in the callout)
        byw = ccy
    else:
        sc.layer("tower", _tower_painter(sc, cx, dx, kk, ball_off), depth=1.0, static=False)
        bxw = lambda t: cx + dx(win_y, t)            # noqa: E731
        byw = win_y
    if P("plumb"):
        def plumb(cv, t):                            # fixed dashed upright: where the top would be with no sway
            for yy in range(TOP + 2, 300, 6):
                cv.rect(cx, yy, 1, 3, "cream1")
        sc.layer("plumb", plumb, depth=1.0, static=True)
        sc.kind("upright line")
    sc.size("tower height to the spire tip", float(P("tower_m")), GROUND - TOP, "main")
    sc.size("sphere in the cutaway window", 5.5, 2 * br, "inset", symbol=True)
    sc.kind("tower section", "spire", "window grid", "flared section lip", "cutaway window", "gold sphere",
            "cable bundle", "damper deck")
    sc.secondary("tower sway", "sphere holding back in the window")
    sc.light(lambda t: (bxw(t), byw - win[1] * 0.3), 34 * (kk if callout else 1), "gold",
             0.22 if callout else 0.9 / kk, flicker=0.03)
    if callout:                                      # the tower's own window stays lit: the subject keeps the key
        sc.light(lambda t: (cx + dx(win_y, t), win_y - 6), 30, "gold", 0.35, flicker=0.03)
    if float(P("sun_halo")) > 0:                     # warm light on the tower's sunward face: the subject stays brightest
        sc.light(lambda t: (cx + 14 + dx(300, t), 300), 70, "gold", 0.45 * float(P("sun_halo")), squash=1.8)
    sc.light(lambda t: (cx + dx(TOP, t), TOP), 10, "red", 0.8, flicker=0.3, seed=3)

    def wind(cv, t):
        w = P("wind", t)
        if w <= 0.02:
            return
        r = sc.rng("gusts")
        for i in range(int(10 * w)):
            y = 110 + int(r.integers(0, 330))
            sp = 60 + 30 * r.random()
            x = (r.random() * 400 + t * sp) % 420 - 70
            cv.line([(x, y), (x + 18, y)], "cream0")
            cv.line([(x + 18, y), (x + 24, y - 1)], "grey4")
    sc.layer("wind", wind, depth=1.1, static=False)
    sc.kind("wind streak")

    def ground(cv, t):
        cv.rect(-48, GROUND, cv.w, 70, "slate1")
        cv.rect(-48, GROUND, cv.w, 2, "grey1")
        props.noise_tex(cv, -48, GROUND + 2, cv.w, 68, ("slate2",), sc.seed % 40, scale=10, thresholds=(0.6,))
    sc.layer("ground", ground, depth=1.0)
    sc.kind("street")
    sc.vignette(0.1, "indigo")

    sc.anchor("tower_top", lambda t: (cx + dx(TOP, t), TOP))
    sc.anchor("window", lambda t: (cx + dx(win_y, t), win_y))
    sc.anchor("ball", lambda t: (bxw(t) + ball_off(t), byw + ball_dy))
    if callout:
        sc.anchor("callout", lambda t: (bxw(t), byw))
    sc.anchor("cables", lambda t: (cx + dx(win_y, t), win_y - 4))
    sc.anchor("dampers", lambda t: (cx + dx(win_y, t), win_y + 16))
    sc.anchor("floor92", lambda t: (cx + dx(win_y - 18, t), win_y - 18))
    sc.anchor("floor87", lambda t: (cx + dx(win_y + 18, t), win_y + 18))
    sc.anchor("subject", lambda t: (cx + dx(300, t), 300))
    sc.anchor("damper_deck", lambda t: (cx + dx(win_y, t), win_y + win[1] - 3))
    sc.subject(lambda t: (cx - 40, TOP, cx + 40, GROUND))
    sc.inside("sphere in window", lambda t: (bxw(t) + ball_off(t) - br, byw + ball_dy - br,
                                             bxw(t) + ball_off(t) + br, byw + ball_dy + br),
              lambda t: (bxw(t) - win[0], byw - win[1], bxw(t) + win[0], byw + win[1]))

    sc.lights(key="dusk sun low behind the typhoon, warm from the right", rim="lit right edge of the tower",
              practicals=["lit cutaway window around the sphere", "red beacon on the spire"])



def _twin(sc, bx):
    """Two copies of the tower side by side: NO BALL (empty window) and BALL, the BALL one swaying twin_ratio as far."""
    P = sc.P
    H = GROUND - TOP
    spx = float(P("sway_px"))
    ratio = float(P("twin_ratio"))
    towers = ((72, 1.0, False, "NO BALL", "cream1"), (198, ratio, True, "BALL", "gold"))
    for cx, amp, ball, word, col in towers:
        def dx(y, t, amp=amp):
            return spx * amp * bx(t) * (max(GROUND - y, 0) / H) ** 1.6
        sc.layer(f"tower_{word}", _tower_painter(sc, cx, dx, 1.0, lambda t: 0.0, ball=ball), depth=1.0, static=False)
        sc.anchor("tower_top" if not ball else "ball_top", lambda t, dx=dx, cx=cx: (cx + dx(TOP, t), TOP))
        if ball:
            sc.anchor("ball", lambda t, dx=dx, cx=cx: (cx + dx(232, t), 235))
            sc.anchor("window", lambda t, dx=dx, cx=cx: (cx + dx(232, t), 232))

    def ground(cv, t):
        cv.rect(-48, GROUND, cv.w, 70, "slate1")
        cv.rect(-48, GROUND, cv.w, 2, "grey1")

    def labels(cv, t):                               # big labels on a dark plate over each tower's lower shaft
        for cx, amp, ball, word, col in towers:
            w = _text_w(word, 2)
            cv.rect(cx - w // 2 - 4, 384, w + 8, 22, "slate0")
            cv.rect(cx - w // 2 - 4, 384, w + 8, 1, col)
            cv.text(word, cx, 388, color=col, outline="slate0", align="center", scale=2)
    sc.layer("ground", ground, depth=1.0)
    sc.layer("labels", labels, depth=1.0)
    sc.size("tower height to the spire tip", float(P("tower_m")), GROUND - TOP, "main")
    sc.kind("tower section", "spire", "window grid", "flared section lip", "cutaway window", "gold sphere",
            "cable bundle", "damper deck", "street", "label plate")
    sc.secondary("both towers swaying", "the BALL tower swaying less")
    sc.vignette(0.1, "indigo")
    sc.light((198, 228), 30, "gold", 0.8, flicker=0.03)
    sc.light((72, 228), 24, "cream1", 0.5)
    sc.anchor("subject", lambda t: (135, 300))
    sc.subject(lambda t: (30, TOP, 240, GROUND))
    sc.lights(key="dusk sun low behind the typhoon", rim="lit right edges of both towers",
              practicals=["lit cutaway windows"])


def _tower_painter(sc, cx, dx, kk, ball_off, ball=True):
    """Draw fn for one tower at centre x: the tower is drawn upright once, the cutaway window per frame, then every
    pixel row is offset by round(dx(row)), so the sway reads as a smooth bend with no stair blocks."""
    import numpy as np
    segs, roof = _tower_shape()
    win_y = 232
    win = (round(22 * kk), round(18 * kk))
    br, ball_dy = 7 * kk, 3 * kk

    def section(cv, y0, y1, w0, w1, col, i):
        pts = [(cx - w0, y0), (cx + w0, y0), (cx + w1, y1), (cx - w1, y1)]
        cv.poly(pts, col, outline="slate1")
        h = y0 - y1
        if col == "teal":                            # window grid: floor bands and mullions, some panes lit
            r = sc.rng(f"panes{i}")
            for yy in range(int(y1) + 3, int(y0) - 1, 3):
                f = (y0 - yy) / max(h, 1)
                ww = w0 + (w1 - w0) * f
                cv.line([(cx - ww + 2, yy), (cx + ww - 2, yy)], "blue1")
                for mx in range(-int(ww) + 4, int(ww) - 2, 4):
                    cv.px(cx + mx, yy + 1, "slate2")
                    if r.random() < 0.12:
                        cv.px(cx + mx + 2, yy + 1, "gold" if r.random() < 0.6 else "cream0")
        cv.line([(cx + w0 - 1, y0 - 1), (cx + w1 - 1, y1 + 1)], "sky")                     # lit right edge
        cv.line([(cx - w0 + 1, y0 - 1), (cx - w1 + 1, y1 + 1)], "slate2")                 # shaded left edge
        if col == "teal" and h < 30:                 # flared top lip of each stacked section
            cv.line([(cx - w1 - 1, y1), (cx + w1 + 1, y1)], "cream0")
            cv.line([(cx - w1 + 1, y1 + 1), (cx + w1 - 1, y1 + 1)], "slate1")

    body = sc.canvas()
    for i, (y0, y1, w0, w1, col) in enumerate(segs):
        section(body, y0, y1, w0, w1, col, i)
    body.line([(cx, roof), (cx, TOP)], "grey4", 2)                                         # spire
    body.px(cx, TOP, "cream1")
    upright = body.get()
    rows = np.arange(upright.shape[0]) - body.oy
    live = np.nonzero(upright[..., 3].any(axis=1))[0]

    def window(cv, t):                               # the top-floor chamber with the sphere hanging inside it
        _draw_window(sc, cv, cx, win_y, kk, ball_off(t), ball)

    def draw(cv, t):
        c = sc.canvas()
        c.set(upright.copy())
        window(c, t)
        src = c.get()
        out = cv.get()
        for r in live:
            s = int(round(dx(rows[r], t)))
            row = src[r]
            if s > 0:
                row = np.concatenate([np.zeros((s, 4), np.uint8), row[:-s]])
            elif s < 0:
                row = np.concatenate([row[-s:], np.zeros((-s, 4), np.uint8)])
            m = row[:, 3] > 0
            out[r][m] = row[m]
        cv.set(out)
    return draw


def _damper(sc, bx, bz, zvel, slow=(0.0, 1.0, 1.0)):
    P, pal = sc.P, sc.pal
    hl = P("highlight")
    sc.calm_y = 104

    fpx, zpx = float(P("frame_px")), float(P("ball_px"))
    rest = bool(P("rest_marks"))

    def ox(t):
        return fpx * bx(t)

    def ball(t):
        z = bz(t) * zpx
        L = BALL_C[1] - F92
        return BALL_C[0] + ox(t) + z, BALL_C[1] - L + math.sqrt(max(L * L - z * z, 1.0))

    def glass(cv, t):                                # curtain wall: storm sky through the glass at both sides
        g = round(ox(t)) if rest else 0                    # with rest marks the curtain wall sways with the floors
        for x0, x1 in ((-48 + g, VOID[0] - 18 + g), (VOID[1] + 18 + g, 318 + g)):
            for k in range(5):
                y = F92 + k * FLOOR_STEP
                cv.rect(x0, y + 6, x1 - x0, FLOOR_STEP - 12, "salmon", alpha=60)
                for mx in range(x0, x1, 22):
                    cv.rect(mx, y, 2, FLOOR_STEP, "slate2")
    sc.layer("glass", glass, depth=0.6, static=not rest)

    def core(cv, t):                                 # the inner wall behind the void, lit warm
        d = ox(t)
        x0, x1 = VOID[0] + d - 4, VOID[1] + d + 4
        cv.vgrad(x0, F92 - 30, x1 - x0, F87 - F92 + 60, [(0.0, "grey1"), (0.5, "taupe"), (1.0, "grey1")])
        for k in range(6):
            y = F92 + k * FLOOR_STEP
            cv.rect(x0, y - 1, x1 - x0, 1, "ochre")
        for rx in range(int(x0) + 10, int(x1) - 6, 18):     # steel ribs up the core wall, riveted
            cv.rect(rx, F92, 3, F87 - F92, "grey1")
            cv.rect(rx, F92, 1, F87 - F92, "grey3")
            for yy in range(int(F92) + 6, F87, 10):
                cv.px(rx + 1, yy, "slate2")
        for k in range(1, 5):                            # ring beams, painted floor numbers and work lamps per floor
            y = F92 + k * FLOOR_STEP
            cv.rect(x0, y - 4, x1 - x0, 3, "grey2")
            cv.rect(x0, y - 4, x1 - x0, 1, "grey4")
            ls_f = int(P("label_scale"))                    # floor numbers on painted plaques, at label scale
            wf, yf = _text_w(f"{92 - k}", ls_f), y - 8 - 5 * ls_f
            cv.rect(x1 - 12 - wf, yf - 4, wf + 8, 5 * ls_f + 8, "slate0")
            cv.text(f"{92 - k}", x1 - 8 - wf, yf, color="gold", outline="slate0", scale=ls_f)
            for lx in (x0 + 20, x1 - 30):
                cv.rect(lx, y - 7, 4, 2, "cream1")
                cv.px(lx + 1, y - 5, "gold")
        # floors: slabs at both sides of the void, the 92nd a full beam
        for k in range(6):
            y = F92 + k * FLOOR_STEP
            if k == 0:
                cv.rect(-48 + d, y - 10, 366, 12, "grey2")
                cv.rect(-48 + d, y - 10, 366, 2, "grey4")
                cv.rect(VOID[0] + d, y + 2, VOID[1] - VOID[0], 4, "slate2")
            else:
                for a, b in ((-48, VOID[0]), (VOID[1], 318)):
                    cv.rect(a + d, y - 6, b - a, 8, "grey2")
                    cv.rect(a + d, y - 6, b - a, 2, "grey4")
                    cv.rect(a + d, y + 2, b - a, 1, "slate1")
            num = 92 - k
        for x in (VOID[0] - 10, VOID[1] + 6):            # columns at the edge of the void
            cv.rect(x + d, F92, 6, F87 - F92, "slate3")
            cv.rect(x + d, F92, 1, F87 - F92, "grey4")
    sc.layer("core", core, depth=1.0, static=False)

    def rig(cv, t):
        d = ox(t)
        bxp, byp = ball(t)
        hot = hl == "cables"
        for i, o in enumerate((-26, -12, 12, 26)):        # four bundles of 23 cables (92) from the 92nd floor beam
            top = (BALL_C[0] + d + o * 1.5, F92 + 4)
            bot = (bxp + o, byp - BALL_R + 6)
            for j in range(-3, 3):                       # each bundle drawn as six strands side by side
                col = ("cream1" if j % 2 else "gold") if hot else ("grey4" if j % 2 else "slate1")
                cv.line([(top[0] + j * 2 + 1, top[1]), (bot[0] + j * 1.5 + 1, bot[1])], col)
            for f in (0.35, 0.7):                        # clamp bands holding each bundle together
                qx, qy = top[0] + (bot[0] - top[0]) * f, top[1] + (bot[1] - top[1]) * f
                cv.rect(qx - 6, qy, 13, 2, "slate0")
            cv.rect(top[0] - 7, top[1], 15, 4, "slate0")
        hot = hl == "dampers"
        for ax, rx in ((VOID[0] + 20, -13), (VOID[0] + 48, -4), (VOID[1] - 48, 4), (VOID[1] - 20, 13)):
            p0 = (bxp + rx, byp + BALL_R - 8)              # four more dampers on the far side, behind the sphere
            p1 = (ax + d, F87 - 16)
            mx, my = p0[0] + (p1[0] - p0[0]) * 0.45, p0[1] + (p1[1] - p0[1]) * 0.45
            cv.line([p0, (mx, my)], "grey2", 1)
            cv.line([(mx, my), p1], "rust" if hot else "slate1", 3)
            cv.rect(p1[0] - 3, p1[1] - 1, 7, 3, "slate0")
        cv.rect(bxp - 30, byp - BALL_R + 2, 60, 6, "slate2")                                # cradle ring
        cv.rect(bxp - 30, byp - BALL_R + 2, 60, 1, "grey4")
        props.sphere(cv, bxp, byp, BALL_R, spin=0.0, seed=7, land=("gold", "ochre", "brown"),
                     sea=("cream1" if hl == "ball" else "gold", "ochre", "brown"), land_share=0.2, scale=5)
        for k in range(1, 8):                                                                 # welded plate layers
            yy = byp - BALL_R + k * BALL_R * 2 / 8
            hw = math.sqrt(max(BALL_R ** 2 - (yy - byp) ** 2, 0))
            cv.line([(bxp - hw + 2, yy), (bxp + hw - 2, yy)], "ochre")
        cv.rect(bxp - 22, byp + BALL_R - 4, 44, 6, "slate2")                                 # bottom ring
        # hydraulic dampers, near side: from the bottom ring to anchors on the 87th floor
        for ax, rx in ((VOID[0] + 6, -18), (VOID[0] + 34, -8), (VOID[1] - 34, 8), (VOID[1] - 6, 18)):
            p0 = (bxp + rx, byp + BALL_R)
            p1 = (ax + d, F87 - 6)
            mx, my = p0[0] + (p1[0] - p0[0]) * 0.45, p0[1] + (p1[1] - p0[1]) * 0.45
            cv.line([p0, (mx, my)], "grey4", 2)                                               # piston rod
            cv.line([(mx, my), p1], "orange" if hot else "slate2", 5)                       # cylinder
            cv.line([(mx, my), p1], "rust" if hot else "slate3", 1)
            cv.rect(p1[0] - 4, p1[1] - 2, 9, 4, "slate0")
        cv.rect(VOID[0] + d + 10, F87 - 4, VOID[1] - VOID[0] - 20, 4, "slate1")             # bumper ring deck
    sc.layer("rig", rig, depth=1.0, static=False)

    if P("person"):                                  # 1.7 m visitor on the 88F viewing deck, at the sphere's scale
        hp = round(1.7 * 2 * BALL_R / 5.5)
        deck = F92 + 4 * FLOOR_STEP - 6
        w0, w1 = (float(v) for v in P("person_walk"))
        x_end, x_start = 252, 300

        def px_at(t):
            u = min(1.0, max(0.0, (t - w0) / max(w1 - w0, 1e-6)))
            return x_start + (x_end - x_start) * u

        def person(cv, t):
            d = ox(t)
            walking = w0 <= t < w1
            props.human(cv, px_at(t) + d, deck, hp, t, mode="walk" if walking else "idle", facing=-1)
            for x in range(VOID[1] + 2, 318, 10):                                         # deck railing in front
                cv.rect(x + d, deck - 14, 1, 14, "grey4")
            cv.rect(VOID[1] + 2 + d, deck - 15, 110, 2, "grey3")
        sc.layer("person", person, depth=1.0, static=False)
        sc.size("person on the viewing deck", 1.7, hp, "main")
        sc.kind("visitor", "deck railing")
        sc.secondary("visitor walking in")
        sc.event(w0, "person walks in")
        sc.event(w1, "person stops")
        sc.anchor("person", lambda t: (px_at(t) + ox(t), deck - hp))

    if rest:
        n = int(sc.dur * sc.fps)
        peak = max(abs(ball(i / sc.fps)[0] - BALL_C[0] - ox(i / sc.fps)) for i in range(n + 1)) or 1.0

        def marks(cv, t):                            # floor: offset from a screen-fixed rest line; ball: offset from
            bxp, byp = ball(t)                       # straight below its hanging point (a rest line that rides the floor)
            hang = BALL_C[0] + ox(t)
            for yy in range(F92 - 10, F87 - 8, 6):   # floor reference: where the floor centre is with no sway
                cv.rect(135, yy, 1, 3, "sky")
            for k in range(0, 360, 20):              # dashed ghost of the sphere hanging at rest under its floor
                a0, a1 = math.radians(k), math.radians(k + 11)
                cv.line([(hang + BALL_R * math.cos(a0), BALL_C[1] + BALL_R * math.sin(a0)),
                         (hang + BALL_R * math.cos(a1), BALL_C[1] + BALL_R * math.sin(a1))], "cream1", 2)
            fo, bo = ox(t), bxp - hang
            show = fo * bo < 0 and abs(fo) >= 3 and abs(bo) >= 0.75 * peak     # at the swing peak, only when opposite
            rows = ((135, 135 + fo, F92 + 16, "sky", "FLOOR", F92 + 21),
                    (hang, bxp, byp + BALL_R + 14, "gold", "BALL", byp + BALL_R + 20))
            for x0, x1, y, col, word, ty in rows:
                for yy in range(int(y - 9), int(y + 10), 4):
                    cv.rect(x0, yy, 1, 2, "cream1")
                if show:
                    s = 1 if x1 > x0 else -1
                    cv.line([(x0, y), (x1, y)], "slate0", 3)
                    cv.line([(x0, y), (x1, y)], col, 1)
                    cv.poly([(x1 + 3 * s, y), (x1 - 3 * s, y - 4), (x1 - 3 * s, y + 4)], col, outline="slate0")
                    ls_ = int(P("label_scale"))
                    w = _text_w(word, ls_)
                    tx = _clamp_x(sc, x1 + 6 if s > 0 else x1 - 6 - w, w)
                    cv.rect(tx - 4, ty - 4, w + 8, 5 * ls_ + 8, "slate0")     # plate: legible on any wall
                    cv.text(word, tx, ty, color=col, outline="slate0", scale=ls_)
        sc.layer("rest_marks", marks, depth=1.0, static=False)
        sc.kind("rest line", "offset arrow", "rest ghost")
    sc.size("steel sphere diameter", 5.5, 2 * BALL_R, "main")
    sc.kind("curtain wall", "core wall", "floor slab", "column", "cable bundle", "cradle ring", "steel sphere",
            "hydraulic damper", "floor number")
    sc.secondary("cables leaning with the sphere", "damper pistons sliding", "dampers glowing as they work")

    def heat(t):
        return P("heat", t) * min(1.0, abs(zvel(t)) * 1.2)
    for ax in (VOID[0] + 20, VOID[1] - 20):
        sc.light(lambda t, ax=ax: (ax + ox(t), F87 - 24), 30, "orange", 1.0, gate=heat, seed=ax)
    key = float(P("ball_key"))
    if key > 0:                                      # one key on the sphere from the upper right; ceiling pool dimmed
        sc.light(lambda t: (ball(t)[0] + 8, ball(t)[1] - 10), 62, "cream1", 0.55 * key)
        sc.light(lambda t: (135 + ox(t), F92 + 18), 90, "gold", 0.2, flicker=0.02, squash=0.6)

        def rim(cv, t):                              # lit rim on the sphere's upper right edge
            bxp, byp = ball(t)
            for k in range(-80, 10, 6):
                a0, a1 = math.radians(k), math.radians(k + 6)
                cv.line([(bxp + (BALL_R - 1) * math.cos(a0), byp + (BALL_R - 1) * math.sin(a0)),
                         (bxp + (BALL_R - 1) * math.cos(a1), byp + (BALL_R - 1) * math.sin(a1))], "cream1", 2)
        sc.layer("ball_rim", rim, depth=1.0, static=False)
        sc.kind("rim light")
    else:
        sc.light(lambda t: (ball(t)[0] - 14, ball(t)[1] - 16), 40, "cream1", 0.3)
        sc.light(lambda t: (135 + ox(t), F92 + 18), 90, "gold", 0.4, flicker=0.02, squash=0.6)
    sc.particles("dust", (VOID[0], F92 + 20, VOID[1] - VOID[0], 280), 40, vel=(2, 3), life=7, colors=("gold", "cream1"),
                 sway=(3, 0.3), depth=1.0, twinkle=0.3)

    def outside(cv, t):                              # foreground frame of the cutaway: a dark cut edge with a lit rim
        cv.rect(-48, F87 + 4, 366, 90, "slate0")
        cv.rect(-48, F87 + 4, 366, 2, "ochre")
        cv.rect(-48, F87 + 8, 366, 1, "slate2")
    sc.layer("cut_edge", outside, depth=1.25)

    def columns(cv, t):                              # foreground: dark steel columns of the outer frame, near the lens
        for x in (36, 222):
            cv.rect(x, F92 - 60, 12, F87 - F92 + 160, "slate0")
            cv.rect(x + 10, F92 - 60, 1, F87 - F92 + 160, "ochre")              # lit edge facing the work lamps
            cv.rect(x + 1, F92 - 60, 1, F87 - F92 + 160, "slate1")
            for yy in range(F92 - 54, F87 + 90, 14):
                cv.px(x + 3, yy, "slate2")
                cv.px(x + 8, yy, "slate2")
    sc.layer("fore_columns", columns, depth=1.08)

    ls = int(P("label_scale"))

    def tag(cv, word, x, y, col="cream1"):           # label at label_scale; above 1 on a dark plate
        w = _text_w(word, ls)
        x = _clamp_x(sc, x, w, m=8)
        y = _clamp_y(sc, y, 5 * ls + 3, m=6)             # the whole tag (and its plate) stays inside the frame
        if ls > 1:
            cv.rect(x - 3, y - 3, w + 6, 5 * ls + 6, "slate0")
            cv.rect(x - 3, y - 3, w + 6, 1, col)
        cv.text(word, x, y, color=col, outline="slate0", scale=ls)

    def overlay(cv, t):                              # floor numbers and the slow-motion tag, in front, inside the frame
        d = ox(t)
        for k in range(6):
            y = F92 + k * FLOOR_STEP
            tag(cv, f"{92 - k}F", 16 + d, (y - 8 - 8 * ls) if k else y + 6, "amber" if ls > 1 else "cream1")
        if slow[0] and abs(t - slow[0]) <= slow[1] / 2:
            word = f"SLOW MOTION {slow[2]:g}X"
            tag(cv, word, 135 - _text_w(word, ls) / 2, F87 + 14)
    sc.layer("labels", overlay, depth=1.0, static=False)
    sc.kind("foreground column")
    sc.vignette(0.1, "indigo")

    sc.anchor("ball", lambda t: ball(t))
    sc.anchor("cables", lambda t: ((BALL_C[0] + ox(t) + ball(t)[0]) / 2 + 26, (F92 + ball(t)[1] - BALL_R) / 2))
    sc.anchor("dampers", lambda t: (VOID[1] - 20 + ox(t), F87 - 22))
    sc.anchor("damper_deck", lambda t: (135 + ox(t), F87 - 40))
    sc.anchor("floor92", lambda t: (VOID[1] + 20 + ox(t), F92 - 4))
    sc.anchor("floor87", lambda t: (VOID[1] + 20 + ox(t), F87 - 4))
    sc.anchor("tower_top", lambda t: (135 + ox(t), F92 - 10))
    sc.anchor("window", lambda t: (240 + ox(t), F92 + 2 * FLOOR_STEP))
    sc.anchor("subject", lambda t: (ball(t)[0], ball(t)[1] + 20))
    sc.subject(lambda t: (VOID[0] - 4, F92, VOID[1] + 4, F87),
               parts=lambda t: [(ball(t)[0] - BALL_R, ball(t)[1] - BALL_R, ball(t)[0] + BALL_R, ball(t)[1] + BALL_R)])
    sc.inside("sphere in the void", lambda t: (ball(t)[0] - BALL_R, ball(t)[1] - BALL_R, ball(t)[0] + BALL_R, ball(t)[1] + BALL_R),
              lambda t: (VOID[0] + ox(t) - 2, F92, VOID[1] + ox(t) + 2, F87))
    sc.lights(key="warm work lights under the 92nd floor beam, top centre", rim="dusk storm light through the curtain wall",
              practicals=["glow on the working dampers", "lit core wall behind the sphere"])


def _draw_window(sc, cv, cx, win_y, kk, boff, ball=True):
    """The cutaway chamber centred at (cx, win_y) at size kk, the sphere boff px off centre."""
    win = (round(22 * kk), round(18 * kk))
    br, ball_dy = 7 * kk, 3 * kk
    wx, wy = cx - win[0], win_y - win[1]
    ww, wh = 2 * win[0], 2 * win[1]
    cv.rect(wx - 2, wy - 2, ww + 4, wh + 4, "slate0")
    cv.vgrad(wx, wy, ww, wh, [(0.0, "ochre"), (0.45, "tan"), (1.0, "brown")])          # lit back wall
    for fx in range(round(4 * kk), ww - 1, max(4, round(7 * kk))):                       # steel ribs
        cv.rect(wx + fx, wy + 3, 1, wh - 5, "taupe")
    cv.rect(wx, wy + wh // 2, ww, 1, "taupe")
    cv.rect(wx, wy, ww, max(2, round(3 * kk)), "slate2")
    cv.rect(wx, wy, ww, 1, "grey4")
    for lx in (wx + 3, wx + ww - 4):
        cv.rect(lx, wy + max(2, round(3 * kk)), 2, 1, "cream1")
    top_y = wy + max(2, round(3 * kk))
    deck_y = wy + wh - max(2, round(3 * kk))
    if ball:
        bxp, byp = cx + boff, win_y + ball_dy
        for o in (-6, -2, 2, 6):                                                         # cable bundles
            cv.line([(cx + o * 1.3 * kk, top_y), (bxp + o * 0.7 * kk, byp - br * 0.8)], "slate1")
        for o in (-1, 1):                                                                # dampers to the deck
            cv.line([(bxp + o * br * 0.6, byp + br * 0.7), (cx + o * (win[0] - 4), deck_y)], "slate1",
                    max(1, round(kk)))
        props.sphere(cv, bxp, byp, br, seed=11, land=("gold", "ochre", "brown"), sea=("gold", "ochre", "brown"),
                     land_share=0.3, scale=4)
    cv.rect(wx + 2, deck_y, ww - 4, max(2, round(2 * kk)), "slate1")                    # damper deck
    cv.rect(wx + 2, deck_y, ww - 4, 1, "grey3")
