"""Game water: how most real-time water is faked. Every mode is built from depth planes (psl.depth), so each
scene has 5 or more planes with parallax, haze, a foreground occluder and contact shadows (R10 to R17).
Original pixel art only: a generic sloop, no game imagery."""
import math

import numpy as np
from PIL import Image

from psl import depth
from archetypes import bk_water_art as A

NAME = "bk_water"
DOC = ("Game water explainer. Modes: ocean (bright perspective sea, a sloop, island, clouds and a foreground rock; "
       "wipe turns the sea into a wireframe sheet), slab (cutaway tank: a flat sheet between two normal-map strips "
       "that scroll in opposite directions), ribbons (four sine ribbons stacked in depth sum into the surface), fft "
       "(a tiled height-field patch; tilt lowers the camera from above to the side to show the empty hollow under "
       "it), reflect (two lanes: a cube net folds around a mirror sphere; a scene drawn again upside down below a "
       "waterline), shore (beach section: a camera ray meets the surface then the ground, the gap shrinks to the "
       "shore and foam appears where it is small), probes (the sloop with four height probes tilting the hull), "
       "split (lush sea on the left, the same camera on the wireframe sheet on the right).")
PARAMS = {
    "mode": ("ocean", "ocean, slab, ribbons, fft, reflect, shore, probes or split"),
    "wipe": (0.0, "ocean: 0 colored sea, 1 the sea is a wireframe sheet (animatable)"),
    "wire_amp": (0.0, "ocean/split: wave height on the wireframe 0 flat .. 1 four sines (animatable)"),
    "orbit": (0.0, "probes/ribbons: camera orbit in degrees around the subject (animatable)"),
    "slide": (1.0, "slab: normal-map scroll speed factor (animatable)"),
    "sum": (0.0, "ribbons: 0 ribbons apart, 1 the summed surface drawn in full (animatable)"),
    "tilt": (0.0, "fft: 0 camera high above the patch, 1 low at the side (animatable)"),
    "fold": (0.0, "reflect: cube net fold 0 flat .. 1 folded around the sphere (animatable)"),
    "mirror": (0.0, "reflect: share of the mirrored copy drawn 0..1 (animatable)"),
    "sweep": (0.0, "shore: ray position from deep water 0 to the shore 1 (animatable)"),
    "probe": (1.0, "probes: probe and arrow visibility 0..1 (animatable)"),
    "recipe": (0.0, "split: 0..1 how much of the right half is revealed as wireframe (animatable)"),
    "stage": (0.0, "split: 0 no chips, 1 recipe panel, 2 volume-cost chips, 3 none (animatable)"),
    "threshold_m": (0.5, "shore: foam drawn where the depth gap is under this many metres (assumption)"),
}
CAMERAS = {
    "dolly": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 0, "y": 0, "zoom": 1.08}, "ease": "linear"}],
    "truck": [{"f0": 0, "f1": 1, "from": {"x": -14, "y": 0, "zoom": 1.06}, "to": {"x": 14, "y": 0, "zoom": 1.06}, "ease": "inout"}],
    "push": [{"f0": 0, "f1": 1, "from": {"x": 0, "y": 0, "zoom": 1.0}, "to": {"x": 6, "y": 0, "zoom": 1.1}, "ease": "inout"}],
}
ANCHORS = ["subject", "boat", "sheet", "strip_a", "strip_b", "sum", "patch", "hollow", "sphere", "mirror", "hit",
           "gap", "shore", "probe_f", "probe_b", "probe_l", "probe_r", "lane_l", "lane_r"]
VALUES = ["gap_m", "c1", "c2", "c3", "c4", "pitch_deg", "roll_deg"]

HY = 196                     # horizon row (41% of 480)
BOAT_Z = 9.0                 # boat distance in the ocean projection, m
F = 310.0
HC = 2.0


def _c(v, a=0.0, b=1.0):
    return max(a, min(b, v))


# ---------------------------------------------------------------- shared ocean world
def _sky_planes(sc, dark=False, split=None):
    """sky 0.0, far clouds 0.08, near clouds 0.18, far island 0.27, near island 0.34. split: draw only x < split."""
    def skyd(cv, t):
        A.sky(cv, sc.pal, HY + 2, sun=(206, 150))
    depth.plane(sc, "sky", 0.0, skyd, role="backdrop", haze=0.0)
    r1 = sc.rng("cl1")
    seeds = [(r1.uniform(-30, 300), r1.uniform(118, 150), r1.uniform(30, 52)) for _ in range(5)]

    def far_clouds(cv, t):
        rr = np.random.default_rng(5)
        for x, y, w in seeds:
            A.cloud(cv, x, y, w, w * 0.3, rr, tones=("grey4", "grey4", "grey3"))
    depth.plane(sc, "far_clouds", 0.08, far_clouds, drift=(-1.5, 0), role="backdrop")
    r2 = sc.rng("cl2")
    big = [(r2.uniform(-40, 120), r2.uniform(96, 112), r2.uniform(80, 110)), (r2.uniform(170, 300), r2.uniform(100, 118), r2.uniform(70, 100))]

    def near_clouds(cv, t):
        rr = np.random.default_rng(9)
        for x, y, w in big:
            A.cloud(cv, x, y, w, w * 0.34, rr)
    depth.plane(sc, "near_clouds", 0.18, near_clouds, drift=(-3.0, 0), role="far")

    def isl_far(cv, t):
        A.island(cv, HY + 1, 140, 330, 20, np.random.default_rng(3), body="grey1", rim="cream1", shade="slate3")
    depth.plane(sc, "island_far", 0.27, isl_far, role="far")

    def isl_near(cv, t):
        A.island(cv, HY + 2, -60, 96, 34, np.random.default_rng(4), body="green1", rim="gold", shade="green0")
    depth.plane(sc, "island_near", 0.34, isl_near, role="far")
    sc.kind("sky", "cloud", "island")
    sc.secondary("clouds drifting")


def _boat_screen(t, amp=1.0, orbit=0.0, bx=0.0):
    pose = A.skiff_pose(t, bx, BOAT_Z, amp, yaw=math.radians(orbit))
    sx, sy = A.project_pt(bx, BOAT_Z, pose["heave"], 366, 48, 48, HY, HC, F, 0.0)
    return pose, sx - 48, sy - 48


def _ocean_plane(sc, name="ocean", z=0.7, x_range=None, wire=False, orbit_key=None):
    """Perspective sea (or its wireframe) as one plane that hazes itself per pixel."""
    P = sc.P

    def draw(cv, t):
        x0, x1 = (0, 366) if x_range is None else x_range
        wp = _c(P("wipe", t)) if not wire else 1.0
        amp_w = P("wire_amp", t)
        if wp >= 0.999 or wire:
            arr = A.wire_rgba(sc.pal, t, hy=HY, hc=HC, f=F, amp=amp_w, x0=x0, x1=x1)
        else:
            wipe = None
            if wp > 0:
                row = int(576 - wp * (576 - (HY + 48)))
                wipe = (row, A.wire_rgba(sc.pal, t, hy=HY, hc=HC, f=F, amp=amp_w, x0=x0, x1=x1))
            arr = A.ocean_rgba(sc.pal, t, hy=HY, hc=HC, f=F, sun_x=206, wipe=wipe, x0=x0, x1=x1,
                               yaw=math.radians(P("orbit", t)))
        cv.blit(Image.fromarray(arr, "RGBA"), -48, -48)
    it = depth.plane(sc, name, z, draw, static=False, haze=0.0, role="mid")
    it["span"] = True
    sc.kind("sea heightfield", "crest foam", "sun glitter")
    sc.info["perspective_floor"] = True


def _boat_plane(sc, name="boat", probes=False, x_clip=None):
    P = sc.P

    def draw(cv, t):
        orb = P("orbit", t)
        pose, sx, sy = _boat_screen(t, orbit=orb)
        A.draw_skiff(cv, sc.pal, pose, sx, sy, t=t, yaw_deg=-38.0 + orb)
        if probes and P("probe", t) > 0.05:
            _draw_probes(cv, sc, t, pose, sx, sy, orb)
        if x_clip is not None:
            a = cv.get()
            a[:, x_clip + cv.ox:, 3] = 0
            cv.set(a)
    depth.plane(sc, name, 0.75, draw, static=False, role="subject", ground_y=None)
    depth.contact_shadow(sc, "skiff on the water")
    sc.kind("sloop hull", "sail", "waterline foam")
    sc.secondary("hull pitching and rolling on the waves")

    def bbox(t):
        pose, sx, sy = _boat_screen(t)
        return (sx - 58, sy - 128, sx + 60, sy + 12)
    sc.subject(bbox, depth=1.0)
    sc.anchor("boat", lambda t: (_boat_screen(t)[1], _boat_screen(t)[2] - 60))
    sc.anchor("subject", lambda t: (_boat_screen(t)[1], _boat_screen(t)[2] - 50))
    sc.value("pitch_deg", lambda t: math.degrees(_boat_screen(t)[0]["pitch"]))
    sc.value("roll_deg", lambda t: math.degrees(_boat_screen(t)[0]["roll"]))
    sc.inside("boat", lambda t: bbox(t), (-10, 100, 280, 480))


PROBE_PTS = {"f": (2.0, 0.0), "b": (-2.0, 0.0), "l": (0.0, 0.8), "r": (0.0, -0.8)}


def _probe_world(t, key, orbit=0.0):
    """Probe point in the camera frame (x right, z forward) and the sea height there."""
    x, y = PROBE_PTS[key]
    yaw = math.radians(-38.0 + orbit)          # the bow points right and slightly toward the camera
    wx = x * math.cos(yaw) - y * math.sin(yaw)
    wz = BOAT_Z + x * math.sin(yaw) + y * math.cos(yaw)
    h = float(A.height_cam(np.array(wx), np.array(wz), t, 1.0, math.radians(orbit), BOAT_Z)[0])
    return wx, wz, h


def _draw_probes(cv, sc, t, pose, sx, sy, orb=0.0):
    vis = _c(sc.P("probe", t))
    for key in ("b", "l", "r", "f"):
        wx, wz, h = _probe_world(t, key, orb)
        px, py = A.project_pt(wx, wz, h, 366, 48, 48, HY, HC, F)
        px, py = px - 48, py - 48
        hull_y = py - 16 - (h - pose["heave"]) * 30
        up = h > pose["heave"]
        cv.line([(px, py), (px, hull_y)], "white", 1)
        cv.rect(px - 2, py - 1, 5, 3, "amber")
        cv.rect(px - 2, hull_y - 2, 5, 5, "ink")
        cv.rect(px - 1, hull_y - 1, 3, 3, "amber")
        L = int(6 + 30 * abs(h - pose["heave"]))
        col = "green2" if up else "salmon"
        tip = hull_y - 6 - L if up else hull_y + 6 + L
        base = hull_y - 6 if up else hull_y + 6
        if vis > 0.5:
            cv.line([(px + 5, base), (px + 5, tip)], col, 2)
            d = -1 if up else 1
            cv.poly([(px + 1, tip - d * 4), (px + 9, tip - d * 4), (px + 5, tip + d * 1)], col)


def _rock_plane(sc, corner="left", w=150, h=210, spray=True, name="rock"):
    def draw(cv, t):
        A.rock_spray(cv, t, corner, w=w, h=h, spray=spray)
    depth.plane(sc, name, 1.0, draw, static=not spray, twos=spray, role="foreground")
    sc.kind("foreground rock", "spray")
    sc.secondary("spray off the rock")


def chip(cv, x, y, text, accent=False):
    """Solid label box at size 2 (G39: 32 px glyphs at 1080 x 1920), drawn in a layer."""
    tmp = cv.copy()
    box = tmp.text(text, x + 3, y + 2, "cream1", None, scale=2)
    w = box[2] - box[0] + 6
    h = box[3] - box[1] + 4
    cv.rect(x, y, w, h, "amber" if accent else "ink")
    cv.frame(x, y, w, h, "ink" if accent else "slate3")
    cv.text(text, x + 3, y + 2, "ink" if accent else "cream1", None, scale=2)


def _chips(sc, fn, name="chips"):
    """Screen-fixed chip plane (k = 0, no parallax): fn(t) -> [(x, y, text, accent)]."""
    def draw(cv, t):
        for x, y, text, acc in fn(t):
            chip(cv, x, y, text, acc)
    depth.plane(sc, name, 1.0, draw, static=False, role="ui", k=0.0, haze=0.0)


def _events_on(sc, prm, label, thresholds=(0.25, 0.5, 0.75)):
    """Archetype beats where an animated parameter crosses thresholds (what appears on screen at that time)."""
    n = max(2, int(sc.dur * 24))
    prev = sc.P(prm, 0.0)
    lo, hi = min(prev, 1e9), prev
    for i in range(1, n + 1):
        t = sc.dur * i / n
        v = sc.P(prm, t)
        for th in thresholds:
            if (prev < th <= v) or (prev > th >= v):
                sc.event(t, f"{label} {th:g}")
        prev = v


def _finish(sc, motes=True, light_at=(206, 150), practicals=("sun glitter on the water",)):
    sc.light(light_at, 26, "cream1", 0.12, depth=0.1)
    if motes:
        sc.particles("mist", (-20, 150, 300, 460), 50, vel=(-6, -2), life=4.0, colors=("cream1", "white"),
                     sway=(2, 1), depth=1.1, twinkle=0.3)
    sc.lights(key="sun from the upper left", rim="warm rim on the hull and island edges", practicals=list(practicals))


# ---------------------------------------------------------------- modes
def build_ocean(sc):
    _sky_planes(sc)
    _ocean_plane(sc)
    _boat_plane(sc)
    _rock_plane(sc)
    _finish(sc)
    sc.anchor("sheet", (135, 380))


def build_probes(sc):
    _sky_planes(sc)
    _ocean_plane(sc)
    _boat_plane(sc, probes=True)
    _rock_plane(sc, corner="right", w=150, h=200)
    _finish(sc)
    for k in PROBE_PTS:
        sc.anchor(f"probe_{k}", _probe_anchor(k))


def _probe_anchor(key):
    def fn(t):
        wx, wz, h = _probe_world(t, key)
        x, y = A.project_pt(wx, wz, h, 366, 48, 48, HY, HC, F)
        return (x - 48, y - 48)
    return fn


def build_split(sc):
    sc.depth_cfg["measure_box"] = (0, 133)      # R12 is measured on the lush half; the right half is a diagram
    """Left: the lush sea. Right: the same camera on the wireframe sheet. Seam at the frame centre, where a
    pure push keeps every plane's seam in place; a screen-space divider covers it."""
    P = sc.P
    mid = 135

    def skyd(cv, t):
        A.sky(cv, sc.pal, HY + 2, sun=(206, 150))
        a = cv.get()
        r = _c(P("recipe", t))
        if r > 0:
            g = np.linspace(0, 1, a.shape[0])[:, None]
            navy = np.array(sc.pal.c("navy")[:3], np.float32)
            ind = np.array(sc.pal.c("indigo")[:3], np.float32)
            col = (navy * (1 - g) + ind * g)[:, None, :]
            ramp = np.clip((np.arange(a.shape[0]) - (110 + 48)) / 30.0, 0, 1)[:, None, None] * r
            a[:, mid + 48:, :3] = (a[:, mid + 48:, :3] * (1 - ramp) + col * ramp).astype(np.uint8)
            if r > 0.6:
                rr = np.random.default_rng(2)
                for _ in range(30):
                    x, y = int(rr.integers(mid + 52, 366)), int(rr.integers(170, HY + 40))
                    a[y, x, :3] = sc.pal.c("blue1")[:3]
        cv.set(a)
    depth.plane(sc, "sky", 0.0, skyd, static=False, role="backdrop", haze=0.0)
    r1 = sc.rng("cl1")
    seeds = [(r1.uniform(-30, 130), r1.uniform(118, 150), r1.uniform(30, 52)) for _ in range(3)]

    def far_clouds(cv, t):
        rr = np.random.default_rng(5)
        for x, y, w in seeds:
            A.cloud(cv, x, y, w, w * 0.3, rr, tones=("grey4", "grey4", "grey3"))
        _clip_right(cv, mid)
    depth.plane(sc, "far_clouds", 0.08, far_clouds, role="backdrop")

    def near_clouds(cv, t):
        A.cloud(cv, -30, 102, 110, 36, np.random.default_rng(9), tones=("white", "grey4", "grey3"))
        _clip_right(cv, mid)
    depth.plane(sc, "near_clouds", 0.18, near_clouds, role="far")

    def isl(cv, t):
        A.island(cv, HY + 1, 140, 330, 20, np.random.default_rng(3), body="grey1", rim="cream1", shade="slate3")
        A.island(cv, HY + 2, -60, 96, 34, np.random.default_rng(4), body="green1", rim="gold", shade="green0")
        r = _c(P("recipe", t))
        if r > 0.5:   # right half: island as an outline only
            a = cv.get()
            al = a[:, mid + 48:, 3] > 0
            edge = al & ~np.roll(al, 1, 0)
            a[:, mid + 48:, 3] = 0
            sub = a[:, mid + 48:]
            sub[edge, :3] = sc.pal.c("sky")[:3]
            sub[edge, 3] = 255
            cv.set(a)
    depth.plane(sc, "islands", 0.3, isl, static=False, role="far")

    def sea(cv, t):
        r = _c(P("recipe", t))
        left = A.ocean_rgba(sc.pal, t, hy=HY, hc=HC, f=F, sun_x=206, x0=0, x1=mid + 48 if r > 0.02 else 366)
        cv.blit(Image.fromarray(left, "RGBA"), -48, -48)
        if r > 0.02:
            wire = A.wire_rgba(sc.pal, t, hy=HY, hc=HC, f=F, amp=P("wire_amp", t), x0=mid + 48, x1=366)
            cv.blit(Image.fromarray(wire, "RGBA"), -48, -48)
    depth.plane(sc, "sea", 0.7, sea, static=False, role="mid", haze=0.0)["span"] = True
    sc.info["perspective_floor"] = True
    _boat_plane(sc)

    def rock(cv, t):
        A.rock_spray(cv, t, "left", w=150, h=210)
    depth.plane(sc, "rock", 1.0, rock, static=False, twos=True, role="foreground")

    def divider(frame, t, s):
        r = _c(P("recipe", t))
        if r <= 0.02:
            return
        x = s.W // 2
        frame[:, x - 1:x + 2] = np.array(s.pal.c("cream1")[:3], np.float32)
        frame[:, x - 2] = np.array(s.pal.c("ink")[:3], np.float32)
        frame[:, x + 2] = np.array(s.pal.c("ink")[:3], np.float32)
    sc.fx("divider", divider)
    sc.kind("sky", "cloud", "island", "sea heightfield", "wireframe sheet", "divider", "foreground rock", "sloop hull")
    sc.secondary("clouds", "hull rolling")
    sc.anchor("lane_l", (66, 330))
    sc.anchor("lane_r", (204, 330))

    def chips_at(t):
        st = P("stage", t)
        if 0.5 <= st < 1.5:
            rows = ["1 SHEET", "4 SINES", "2 MAPS", "1 CUBEMAP", "4 PROBES", "1 DEPTH"]
            return [(141, 290 + 16 * i, r_, False) for i, r_ in enumerate(rows)]
        if 1.5 <= st < 2.8:
            out = [(6, 300, "1 KM x 10 M DEEP", False), (6, 318, "AT 1 M: 10 MILLION", True), (6, 336, "ASSUMES", False)]
            if st >= 2.2:
                out.append((6, 372, "REAL SIM: RARE, 2D", False))
            return out
        return []
    _chips(sc, chips_at)
    _finish(sc)


def _clip_right(cv, mid):
    a = cv.get()
    a[:, mid + cv.ox:, 3] = 0
    cv.set(a)


def _backdrop_grad(sc, name, top, bot, z=0.0, stars=False):
    def draw(cv, t):
        a = cv.get()
        H = a.shape[0]
        g = np.linspace(0, 1, H)[:, None]
        c0 = np.array(sc.pal.c(top)[:3], np.float32)
        c1 = np.array(sc.pal.c(bot)[:3], np.float32)
        g2 = g[..., None]
        a[..., :3] = (c0 * (1 - g2) + c1 * g2).astype(np.uint8)
        a[..., 3] = 255
        cv.set(a)
    depth.plane(sc, name, z, draw, role="backdrop", haze=0.0)


def _far_grid(sc, z=0.2, color="slate2", step=22):
    def draw(cv, t):
        for x in range(-48, 330, step):
            cv.line([(x, 118), (x, 528)], color)
        for y in range(118, 530, step):
            cv.line([(-48, y), (318, y)], color)
    depth.plane(sc, "far_grid", z, draw, role="far")


def build_slab(sc):
    P = sc.P
    _backdrop_grad(sc, "backdrop", "slate2", "slate3")
    _far_grid(sc, 0.2, "grey0")

    def wall(cv, t):           # tank back wall: panels with a 2 px frame
        cv.rect(-20, 128, 310, 290, "slate1")
        for i in range(5):
            x = -14 + i * 62
            cv.rect(x, 136, 56, 274, "slate2")
            cv.rect(x, 136, 56, 3, "slate3")
            cv.rect(x + 53, 136, 3, 274, "slate0")
        cv.rect(-20, 410, 310, 8, "slate0")
    depth.plane(sc, "tank_wall", 0.4, wall, role="mid")
    tile = A.swirl_tile()

    def sheet(cv, t):
        sp = P("slide", t)
        off = 22 * t * sp
        # strip A (top), scrolling right; strip B (bottom), scrolling left
        A.strip(cv, 24, 162, 222, 32, -off, tile)
        cv.frame(23, 161, 224, 34, "ink")
        A.strip(cv, 24, 318, 222, 32, off, tile)
        cv.frame(23, 317, 224, 34, "ink")
        for y0, dirn in ((150, 1), (362, -1)):
            ax0, ax1 = (96, 176) if dirn > 0 else (176, 96)
            cv.line([(ax0, y0), (ax1, y0)], "amber", 3)
            cv.poly([(ax1, y0 - 6), (ax1 + dirn * 9, y0), (ax1, y0 + 6)], "amber")
        # the flat sheet: an extruded slab seen nearly edge-on
        A.box3(cv, 18, 252, 230, 8, 30, ("sky", "teal", "deep"), dx=0.55, dy=-0.5)
        # light reacts as if there were ripples: highlights follow the two maps, the top edge stays straight
        for i in range(40):
            u = (i * 0.618) % 1.0
            x = 22 + u * 228 + 7 * math.sin(t * 2.3 * sp + i)
            y = 244 + (i % 5) * 2.2
            if math.sin(t * 3.1 * sp + i * 1.7) > 0.2:
                cv.rect(x, y, 3, 1, "white")
        cv.line([(18, 252), (248, 252)], "cream1")
    depth.plane(sc, "sheet", 0.75, sheet, static=False, role="subject")
    _chips(sc, lambda t: [(186, 134, "MAP A", False), (186, 364, "MAP B", False)])
    sc.kind("normal-map strip", "flat slab", "highlight", "arrow")
    sc.secondary("strips scrolling", "highlights flickering")

    def lamp(cv, t):   # key light hanging in front of the wall: a lamp casting rays that bend off the strips
        cv.rect(206, 118, 30, 10, "slate3")
        cv.rect(212, 128, 18, 6, "gold")
        for i in range(3):
            x = 150 + i * 30
            bend = 10 * math.sin(t * 2.0 + i)
            cv.line([(221, 134), (x, 246)], "gold")
            cv.line([(x, 246), (x - 40 + bend, 214)], "amber")
    depth.plane(sc, "lamp", 0.6, lamp, static=False, role="mid")
    sc.kind("lamp", "light ray", "tank wall panel", "tank frame", "grid")
    sc.light((221, 136), 30, "gold", 0.45, depth=0.6)

    def frame_edge(cv, t):    # soft tank frame edge on the left, dithered
        cv.rect(-48, -48, 72, 576, "slate0")
        cv.rect(18, -48, 6, 576, "slate1")
        a = cv.get()
        ox = cv.ox
        for y in range(a.shape[0]):
            for x in range(24 + ox, 30 + ox):
                if (x + y) % (2 + (x - 24 - ox) // 2) == 0:
                    a[y, x, :3] = sc.pal.c("slate0")[:3]
                    a[y, x, 3] = 255
        cv.set(a)
        cv.rect(-48, 440, 140, 88, "slate0")
        cv.rect(-48, 440, 140, 3, "slate1")
    depth.plane(sc, "tank_frame", 1.0, frame_edge, role="foreground")
    depth.contact_shadow(sc, "slab on the tank floor line")
    sc.anchor("sheet", (135, 254))
    sc.anchor("strip_a", (135, 178))
    sc.anchor("strip_b", (135, 334))
    sc.anchor("subject", (135, 256))
    sc.subject(lambda t: (18, 150, 250, 366), depth=1.0)
    sc.particles("dust", (0, 120, 270, 420), 30, vel=(3, -2), life=5.0, colors=("grey3", "cream0"), depth=0.9)
    sc.lights(key="lamp above the sheet", rim="cream edge on the slab top", practicals=["lamp"])


RIB = [("orange", "rust"), ("gold", "ochre"), ("green2", "green1"), ("rose", "maroon")]


def build_ribbons(sc):
    P = sc.P
    _backdrop_grad(sc, "backdrop", "slate3", "grey0")
    _far_grid(sc, 0.15, "grey1", 26)
    pxm = 18.0
    ys = [150, 196, 242, 288]
    zs = [0.3, 0.43, 0.56, 0.68]
    for i, (k, Aa, dx, dz, w, ph, c) in enumerate(A.WT):
        def draw(cv, t, i=i, k=k, Aa=Aa, w=w, ph=ph):
            sc_ = 0.75 + 0.25 * i / 3                         # farther ribbons are smaller (1/depth ramp)
            ap = Aa * 60 * sc_
            orb = P("orbit", t)
            pts = []
            for x in range(-40, 168, 3):
                xm = (x - 135) / (pxm * sc_)
                y = ys[i] - ap * math.sin(k * xm - w * t + ph + math.radians(orb) * 2)
                pts.append((x, y))
            A.ribbon(cv, pts, 5 + i, RIB[i][0], RIB[i][1])
        depth.plane(sc, f"ribbon{i + 1}", zs[i], draw, static=False, role="mid" if zs[i] >= 0.45 else "far")
        sc.value(f"c{i + 1}", lambda t, c=c: c)

    def summed(cv, t):
        s = _c(P("sum", t))
        y0 = 372
        pts = []
        for x in range(-40, 312, 2):
            xm = (x - 135) / pxm
            h = 0.0
            for k, Aa, dx, dz, w, ph, c in A.WT:
                h += Aa * math.sin(k * xm - w * t + ph)
            pts.append((x, y0 - h * 60 * (0.25 + 0.75 * s)))
        poly = pts + [(312, 528), (-40, 528)]
        cv.poly(poly, "teal")
        for j in range(1, 5):
            cv.poly([(x, y + 16 * j) for x, y in pts] + [(312, 528), (-40, 528)], ("teal", "deep", "navy", "navy", "navy")[j])
        cv.line(pts, "white")
        for x, y in pts[::5]:
            cv.px(x, y + 2, "blue1")
    depth.plane(sc, "sum_surface", 0.8, summed, static=False, role="subject")
    depth.contact_shadow(sc, "ribbons shade the sum surface")

    def edge(cv, t):     # foreground: a dark console edge on the right with a dither fade
        cv.poly([(318, 280), (250, 330), (238, 528), (318, 528)], "slate0")
        cv.line([(250, 330), (238, 528)], "slate2")
        for k in range(6):
            cv.rect(262, 360 + k * 18, 40, 6, "slate1")
    depth.plane(sc, "console", 1.0, edge, role="foreground")
    labels = [("12 M", "4.3 M/S"), ("7 M", "3.3 M/S"), ("4.5 M", "2.7 M/S"), ("2.5 M", "2.0 M/S")]

    def chips_at(t):
        out = []
        for i, (a_, b_) in enumerate(labels):
            out.append((172, ys[i] - 24, a_, False))
            out.append((172, ys[i] - 8, b_, True))
        return out
    _chips(sc, chips_at)
    for i, (L, *_r) in enumerate(A.WAVES):
        sc.size(f"wavelength {i + 1}", L, L * pxm * (0.75 + 0.25 * i / 3), plane=f"ribbon{i + 1}")
    sc.kind("sine ribbon", "summed surface", "console", "grid", "value chip", "water body band", "console slot", "mote")
    sc.secondary("waves travelling at their own speeds")
    sc.anchor("sum", (135, 372))
    sc.anchor("subject", (135, 300))
    sc.subject(lambda t: (10, 130, 260, 400), depth=1.0)
    sc.particles("motes", (0, 120, 270, 460), 30, vel=(-4, -1), life=5.0, colors=("cream0", "gold"), depth=0.9)
    sc.light((60, 120), 50, "gold", 0.3, depth=0.3)
    sc.lights(key="soft key from the upper left", rim="white edge on the summed surface", practicals=["console lamps"])


def _patch_h(x, z, t, n=10):
    """Periodic (tileable) height field on a unit patch: many sinusoids with integer wave numbers, a stand-in
    for an FFT patch (Tessendorf: the patch tiles seamlessly)."""
    rng = np.random.default_rng(12)
    h = np.zeros(np.broadcast(x, z).shape, np.float32)
    for _ in range(n):
        kx, kz = int(rng.integers(-3, 4)), int(rng.integers(1, 4))
        amp = 0.05 / math.hypot(kx, kz) ** 1.3
        w = 2.2 * math.sqrt(9.81 * 2 * math.pi * math.hypot(kx, kz) / 40.0)
        h += amp * np.sin(2 * math.pi * (kx * x + kz * z) - w * t + rng.uniform(0, 6.28))
    return h


def _patch_draw(cv, sc, t, tilt, cx, cy, s, tiles=((0, 0),), shell=True, haze=0.0, label_cb=None, top=True, seams=True):
    e = math.radians(60 - 52 * _c(tilt))
    yaw = math.radians(32)
    N = 18
    u = np.linspace(0, 1, N + 1)
    faces = []
    tones = ["sky", "blue1", "grey4", "white"]
    sun = np.array([-0.5, 0.7, -0.5])
    sun /= np.linalg.norm(sun)
    def proj(x, z, h):
        xr = x * math.cos(yaw) - z * math.sin(yaw)
        zr = x * math.sin(yaw) + z * math.cos(yaw)
        return cx + xr * s, cy - (h * 1.1 * math.cos(e) + zr * math.sin(e)) * s, zr
    for (tx, tz) in tiles:
        X, Z = np.meshgrid(u + tx, u + tz)
        Hh = _patch_h(X, Z, t)
        for i in range(N):
            for j in range(N):
                quad = [(X[j, i], Z[j, i], Hh[j, i]), (X[j, i + 1], Z[j, i + 1], Hh[j, i + 1]),
                        (X[j + 1, i + 1], Z[j + 1, i + 1], Hh[j + 1, i + 1]), (X[j + 1, i], Z[j + 1, i], Hh[j + 1, i])]
                p = [proj(*q) for q in quad]
                dzr = sum(q[2] for q in p) / 4
                hx = (Hh[j, i + 1] - Hh[j, i]) * N * 1.6
                hz = (Hh[j + 1, i] - Hh[j, i]) * N * 1.6
                nn = np.array([-hx, 1.0, -hz])
                nn /= np.linalg.norm(nn)
                lam = float(nn @ sun)
                k = int(_c((lam - 0.3) * 4.5, 0, 3.99))
                faces.append((dzr, [(a, b) for a, b, _ in p], tones[k]))
    faces.sort(key=lambda f: -f[0])
    if top:
        for _, pts, col in faces:
            cv.poly(pts, col)
    # tile seams: dashed amber marker lines
    for (tx, tz) in (tiles if seams else ()):
        for (x0, z0, x1, z1) in ((tx, tz, tx + 1, tz), (tx, tz, tx, tz + 1)):
            for k in range(0, 20, 2):
                a0, a1 = k / 20, (k + 1) / 20
                xa, za = x0 + (x1 - x0) * a0, z0 + (z1 - z0) * a0
                xb, zb = x0 + (x1 - x0) * a1, z0 + (z1 - z0) * a1
                pa = proj(xa, za, float(_patch_h(np.array(xa), np.array(za), t)) + 0.01)
                pb = proj(xb, zb, float(_patch_h(np.array(xb), np.array(zb), t)) + 0.01)
                cv.line([pa[:2], pb[:2]], "amber")
    if not shell:
        return None
    # side faces of the front patch: a thin skin following the profile, with an empty hollow below
    tx, tz = tiles[0]
    front = []
    for xv in np.linspace(0, 1, 30):
        hv = float(_patch_h(np.array(tx + xv), np.array(tz + 0.0), t))
        front.append(proj(tx + xv, tz + 0.0, hv)[:2])
    side = []
    for zv in np.linspace(0, 1, 30):
        hv = float(_patch_h(np.array(tx + 1.0), np.array(tz + zv), t))
        side.append(proj(tx + 1.0, tz + zv, hv)[:2])
    depth_px = 120 * math.cos(e) * 1.0
    def low(p):
        return (p[0], p[1] + depth_px)
    hollow_front = front + [low(p) for p in reversed(front)]
    hollow_side = side + [low(p) for p in reversed(side)]
    cv.poly(hollow_front, "slate0")
    cv.poly(hollow_side, "ink")
    # hatched void: diagonal lines clipped to the two hollow faces
    sub = cv.copy()
    sub.set(np.zeros_like(cv.get()))
    for k in range(-400, 400, 5):
        sub.line([(k, -48), (k + 576, 528)], "slate2")
    mask = cv.copy()
    mask.set(np.zeros_like(cv.get()))
    mask.poly(hollow_front, "white")
    mask.poly(hollow_side, "white")
    a, h_, m_ = cv.get(), sub.get(), mask.get()
    sel = (m_[..., 3] > 0) & (h_[..., 3] > 0)
    a[sel] = h_[sel]
    cv.set(a)
    # dashed outline of the empty volume (bottom edges and the near vertical corner)
    for edge in ([low(p) for p in front], [low(p) for p in side], [front[0], low(front[0])],
                 [front[-1], low(front[-1])], [side[-1], low(side[-1])]):
        for a, b in zip(edge[:-1], edge[1:]):
            n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) / 4))
            for k in range(0, n, 2):
                u0, u1 = k / n, min(1, (k + 1) / n)
                cv.line([(a[0] + (b[0] - a[0]) * u0, a[1] + (b[1] - a[1]) * u0),
                         (a[0] + (b[0] - a[0]) * u1, a[1] + (b[1] - a[1]) * u1)], "grey2")
    skin = front + [(x, y + 4) for x, y in reversed(front)]
    cv.poly(skin, "teal")
    cv.line(front, "white")
    skin2 = side + [(x, y + 4) for x, y in reversed(side)]
    cv.poly(skin2, "deep")
    cv.line(side, "blue1")
    mx = sum(p[0] for p in front) / len(front)
    my = sum(p[1] for p in front) / len(front)
    return (mx, my + depth_px * 0.55)


def build_fft(sc):
    P = sc.P

    def skyd(cv, t):
        A.sky(cv, sc.pal, 520, bands=("grey0", "grey0", "grey1", "grey1"), sun=(60, 140))
    depth.plane(sc, "sky", 0.0, skyd, role="backdrop", haze=0.0)

    def clouds(cv, t):
        rr = np.random.default_rng(6)
        for x, y, w in ((20, 120, 70), (150, 132, 90), (230, 116, 50), (-30, 160, 60), (90, 170, 44), (200, 176, 66)):
            A.cloud(cv, x, y, w, w * 0.3, rr, tones=("grey3", "grey2", "grey1"))
    depth.plane(sc, "clouds", 0.15, clouds, drift=(-2.0, 0), role="far")

    def far_patches(cv, t):
        tl = P("tilt", t)
        _patch_draw(cv, sc, t, tl, 135, 178 + 30 * tl, 56, tiles=((-1, 1), (0, 1), (1, 1), (-2, 1), (2, 1)), shell=False, seams=False)
    depth.plane(sc, "far_patches", 0.3, far_patches, static=False, role="far")

    def mid_patches(cv, t):
        tl = P("tilt", t)
        _patch_draw(cv, sc, t, tl, 135, 230 + 30 * tl, 100, tiles=((-1, 0), (1, 0)), shell=False)
    depth.plane(sc, "side_patches", 0.5, mid_patches, static=False, role="mid")

    def shell(cv, t):            # patch top, skin and hollow share one plane so they stay joined (R8)
        tl = P("tilt", t)
        _patch_draw(cv, sc, t, tl, 135, 300 + 10 * tl, 120, tiles=((0, 0),), shell=True, top=True)
    depth.plane(sc, "patch_and_hollow", 0.75, shell, static=False, role="subject")
    depth.contact_shadow(sc, "patch skin over its hollow")

    def rock(cv, t):
        A.rock_spray(cv, t, "left", w=170, h=240, spray=False, body="slate0")
    depth.plane(sc, "rock", 1.0, rock, role="foreground")
    sc.kind("height-field patch", "tile seam", "skin", "hollow", "far patch", "sky", "rock", "marker")
    sc.secondary("waves moving across the patch")
    sc.anchor("patch", lambda t: (135, 300))
    sc.anchor("hollow", lambda t: (150, 300 + 80 * P("tilt", t) + 30))
    sc.anchor("subject", (135, 320))
    sc.subject(lambda t: (50, 200 + 20 * P("tilt", t), 230, 330 + 20 * P("tilt", t)), depth=1.0)
    sc.particles("spray", (0, 160, 270, 420), 40, vel=(-5, -3), life=4.0, colors=("white", "cream1"), depth=0.9)
    sc.light((60, 140), 18, "cream1", 0.1, depth=0.1)
    sc.lights(key="sun from the upper left", rim="white crest on the skin edge", practicals=["sun glint on the crests"])


def _scene_object(cv, x, y, s=1.0):
    """Small lighthouse on a rock: the object the right lane draws twice."""
    cv.poly([(x - 30 * s, y), (x - 18 * s, y - 10 * s), (x + 20 * s, y - 12 * s), (x + 34 * s, y)], "slate2")
    cv.poly([(x - 8 * s, y - 10 * s), (x + 8 * s, y - 10 * s), (x + 5 * s, y - 62 * s), (x - 5 * s, y - 62 * s)], "cream1")
    cv.poly([(x + 1 * s, y - 10 * s), (x + 8 * s, y - 10 * s), (x + 5 * s, y - 62 * s), (x + 1 * s, y - 62 * s)], "grey3")
    for k in (22, 42):
        cv.rect(x - 7 * s, y - k * s, 14 * s, 5 * s, "red")
    cv.rect(x - 7 * s, y - 72 * s, 14 * s, 10 * s, "gold")
    cv.poly([(x - 9 * s, y - 72 * s), (x, y - 80 * s), (x + 9 * s, y - 72 * s)], "maroon")


def build_reflect(sc):
    P = sc.P
    _backdrop_grad(sc, "backdrop", "grey1", "grey2")

    def clouds5(cv, t):
        rr = np.random.default_rng(8)
        for x, y, w in ((-20, 128, 80), (110, 140, 60), (200, 124, 90), (40, 196, 50), (170, 200, 70)):
            A.cloud(cv, x, y, w, w * 0.3, rr, tones=("grey4", "grey3", "grey2"))
    depth.plane(sc, "clouds", 0.15, clouds5, drift=(-2.0, 0), role="far")

    def far(cv, t):
        for i, x in enumerate((-20, 60, 160, 250)):
            cv.rect(x, 170 - i % 2 * 12, 26, 90, "blue0")
            cv.rect(x, 170 - i % 2 * 12, 26, 4, "blue1")
    depth.plane(sc, "far_props", 0.3, far, role="far")

    def floor(cv, t):
        A.box3  # noqa: B018
        for j in range(12):
            y0 = 250 + j * j * 2.0
            y1 = 250 + (j + 1) * (j + 1) * 2.0
            for i in range(-6, 7):
                x0a = 135 + (i * 26) * (1 + j * 0.25)
                x1a = 135 + ((i + 1) * 26) * (1 + j * 0.25)
                x0b = 135 + (i * 26) * (1 + (j + 1) * 0.25)
                x1b = 135 + ((i + 1) * 26) * (1 + (j + 1) * 0.25)
                col = "grey4" if (i + j) % 2 else "grey3"
                cv.poly([(x0a, y0), (x1a, y0), (x1b, y1), (x0b, y1)], col, outline="grey2")
    depth.plane(sc, "floor", 0.5, floor, role="mid")

    def props(cv, t):
        f = _c(P("fold", t))
        # left lane: stand, sphere, net
        cv.ellipse(70, 372, 34, 7, "slate2", alpha=200)              # contact shadow
        cv.rect(64, 330, 12, 40, "slate1")
        cv.rect(54, 366, 32, 6, "slate2")
        A.cube_net(cv, sc.pal, 70, 210 + 40 * f, 24, f)
        A.sphere(cv, sc.pal, 70, 300, 30, "mirror" if f > 0.6 else "plain")
        # right lane: water line, object, mirrored copy
        m = _c(P("mirror", t))
        wl = 300
        cv.rect(140, wl, 130, 90, "teal")
        cv.rect(140, wl, 130, 2, "cream0")
        sub = sc.canvas()
        _scene_object(sub, 205, wl, 1.15)
        a = sub.get()
        top = a[:wl + cv.oy]
        if m > 0:
            flip = top[::-1][: int(90 * m)]
            n = flip.shape[0]
            band = a[wl + cv.oy: wl + cv.oy + n]
            rows = np.arange(n)
            for r_ in rows:
                shift = int(2 * math.sin(r_ * 0.5 + t * 5))
                row = np.roll(flip[r_], shift, axis=0)
                al = row[..., 3] > 0
                col = row[..., :3].astype(np.float32) * 0.55 + np.array(sc.pal.c("teal")[:3], np.float32) * 0.45
                band[r_, al, :3] = col[al].astype(np.uint8)
                band[r_, al, 3] = 255
            a[wl + cv.oy: wl + cv.oy + n] = band
        sub.set(a)
        cv.blit(sub, -cv.ox, -cv.oy)
        cv.ellipse(205, wl + 2, 40, 4, "deep", alpha=160)            # contact shadow at the waterline
    depth.plane(sc, "props", 0.8, props, static=False, role="subject")
    depth.contact_shadow(sc, "sphere stand on the floor")
    depth.contact_shadow(sc, "lighthouse rock at the waterline")

    def edge(cv, t):
        cv.poly([(-48, 470), (90, 452), (140, 528), (-48, 528)], "slate0")
        cv.line([(-48, 470), (90, 452)], "slate2")
        cv.rect(132, -48, 6, 576, "slate0")                           # lane divider post
        cv.rect(134, -48, 2, 576, "slate2")
    depth.plane(sc, "lane_post", 1.0, edge, role="foreground")
    _chips(sc, lambda t: [(24, 116, "CUBEMAP", False), (160, 116, "REDRAWN", False)])
    sc.kind("cube net", "mirror sphere", "floor tile", "lighthouse", "mirror copy", "far prop", "stand", "post")
    sc.secondary("net folding", "reflection rippling")
    sc.anchor("sphere", (70, 300))
    sc.anchor("mirror", (205, 340))
    sc.anchor("lane_l", (70, 140))
    sc.anchor("lane_r", (205, 140))
    sc.anchor("subject", (135, 290))
    sc.subject(lambda t: (30, 170, 262, 392), depth=1.0)
    sc.particles("sparkle", (140, 300, 270, 390), 25, vel=(0, 0), life=1.2, colors=("white", "cream1"), depth=1.0)
    sc.light((70, 290), 40, "cream1", 0.25, depth=1.0)
    sc.lights(key="daylight from the upper left", rim="highlight on the sphere", practicals=["lighthouse lamp"])


SHORE_EYE = (36, 150)
SURF_Y = 262
PXM = 18.0                  # px per metre in the shore section


def _ground_y(x):
    """Sloping beach line: deep on the left, meeting the surface at x = 214, then dry sand."""
    return SURF_Y + (214 - x) * 0.55 if x < 214 else SURF_Y - (x - 214) * 0.18


def _ray(u):
    """Ray from the eye to the surface at x(u); -> (surface hit, ground hit, gap in metres along the ray)."""
    xs = 70 + 140 * _c(u)
    ex, ey = SHORE_EYE
    dx, dy = xs - ex, SURF_Y - ey
    L = math.hypot(dx, dy)
    ux, uy = dx / L, dy / L
    s = L
    while s < 900:
        px, py = ex + ux * s, ey + uy * s
        if py >= _ground_y(px):
            break
        s += 0.5
    gx, gy = ex + ux * s, ey + uy * s
    return (xs, SURF_Y), (gx, gy), (s - L) / PXM


def build_shore(sc):
    P = sc.P

    def skyd(cv, t):
        A.sky(cv, sc.pal, SURF_Y, sun=(220, 130))
        rr = np.random.default_rng(11)
        for x, y, w in ((-30, 124, 90), (90, 150, 60), (150, 120, 80), (20, 196, 50), (230, 180, 60)):
            A.cloud(cv, x, y, w, w * 0.3, rr, tones=("white", "grey4", "grey3"))
    depth.plane(sc, "sky", 0.0, skyd, role="backdrop", haze=0.0)

    def cliff(cv, t):
        cv.poly([(170, SURF_Y + 4), (200, 170), (240, 150), (300, 160), (330, SURF_Y + 4)], "slate2")
        cv.line([(200, 170), (240, 150)], "tan")
        cv.poly([(250, 170), (300, 160), (330, SURF_Y + 4), (262, SURF_Y + 4)], "slate1")
    depth.plane(sc, "far_cliff", 0.3, cliff, role="far")

    def sea(cv, t):
        cv.rect(-48, SURF_Y, 300, 270, "teal")
        for j, col in enumerate(("teal", "deep", "navy")):
            cv.rect(-48, SURF_Y + 30 + j * 50, 300, 270, col)
        pts = [(x, SURF_Y + 1.5 * math.sin(x * 0.12 - t * 2.5)) for x in range(-48, 260, 3)]
        cv.poly(pts + [(260, SURF_Y + 6), (-48, SURF_Y + 6)], "sky")
        cv.line(pts, "white")
        rr = np.random.default_rng(12)
        for _ in range(90):
            x = rr.uniform(-48, 250)
            y = rr.uniform(SURF_Y + 10, 520)
            dx = 3 * math.sin(t * 1.5 + x)
            cv.line([(x + dx, y), (x + dx + rr.uniform(4, 10), y)], "blue0" if y < SURF_Y + 60 else "teal")
    depth.plane(sc, "sea", 0.5, sea, static=False, role="mid")

    def beach(cv, t):
        xs = list(range(-48, 330, 4))
        top = [(x, _ground_y(x)) for x in xs]
        cv.poly(top + [(330, 528), (-48, 528)], "tan")
        for k, col in enumerate(("ochre", "brown", "umber")):
            cv.poly([(x, y + 14 + k * 16) for x, y in top] + [(330, 528), (-48, 528)], col)
        cv.line(top, "cream0")
        r = np.random.default_rng(4)
        for _ in range(420):
            x = r.uniform(-40, 320)
            y = _ground_y(x) + r.uniform(3, 60)
            cv.px(x, y, "gold" if r.uniform() < 0.5 else "brown")
        # contact band where water meets sand
        cv.line([(x, _ground_y(x) + 1) for x in range(-48, 214, 4)], "umber")
    depth.plane(sc, "beach_section", 0.8, beach, role="subject")
    depth.contact_shadow(sc, "water on the sand (dark contact band)")
    thr = float(P("threshold_m"))

    def rays(cv, t):
        u = _c(P("sweep", t))
        ex, ey = SHORE_EYE
        # camera icon
        cv.rect(ex - 14, ey - 9, 22, 16, "slate1")
        cv.rect(ex - 14, ey - 9, 22, 3, "slate3")
        cv.rect(ex + 8, ey - 5, 7, 9, "ink")
        cv.ellipse(ex - 3, ey - 1, 4, 4, "sky", outline="ink")
        # foam left by earlier rays where the gap was small
        for k in range(0, 41):
            uk = k / 40
            if uk > u:
                break
            s_hit, g_hit, gap = _ray(uk)
            if gap < thr:
                for j in range(3):
                    cv.rect(s_hit[0] - 2 + j * 2, SURF_Y - 2 - (j % 2), 2, 2, "white")
        s_hit, g_hit, gap = _ray(u)
        cv.line([(ex + 12, ey), s_hit], "cream1")
        cv.line([s_hit, g_hit], "amber", 3 if gap >= thr else 2)
        cv.rect(s_hit[0] - 3, s_hit[1] - 3, 7, 7, "ink")
        cv.rect(s_hit[0] - 2, s_hit[1] - 2, 5, 5, "white")
        cv.rect(g_hit[0] - 3, g_hit[1] - 3, 7, 7, "ink")
        cv.rect(g_hit[0] - 2, g_hit[1] - 2, 5, 5, "gold")
    depth.plane(sc, "rays", 0.85, rays, static=False, role="subject")
    sc.value("gap_m", lambda t: _ray(P("sweep", t))[2])
    sc.anchor("hit", lambda t: _ray(P("sweep", t))[0])
    sc.anchor("gap", lambda t: tuple((a + b) / 2 for a, b in zip(_ray(P("sweep", t))[0], _ray(P("sweep", t))[1])))
    sc.anchor("shore", (214, SURF_Y))

    def rocks(cv, t):
        A.rock_spray(cv, t, "right", w=130, h=160, spray=False, body="slate0")
    depth.plane(sc, "rocks", 1.0, rocks, role="foreground")
    _chips(sc, lambda t: [(6, 112, "FOAM: GAP < 0.5 M", True), (6, 130, "ASSUMES 0.5 M", False)] if P("sweep", t) > 0.08 else [])
    sc.size("foam gap threshold", float(P("threshold_m")), float(P("threshold_m")) * PXM, plane="section")
    sc.kind("beach section", "sand strata", "sea", "camera", "ray", "foam", "cliff", "rock")
    sc.secondary("surface ripples", "foam appearing")
    sc.anchor("subject", (130, 290))
    sc.subject(lambda t: (20, 140, 240, 360), depth=1.0)
    sc.particles("gulls", (0, 120, 270, 220), 6, vel=(8, 0), life=6.0, colors=("white",), depth=0.4)
    sc.light((220, 130), 50, "gold", 0.3, depth=0.1)
    sc.lights(key="sun from the upper right of the section", rim="cream edge on the sand line", practicals=["sun on the surface"])


MODES = {"ocean": build_ocean, "slab": build_slab, "ribbons": build_ribbons, "fft": build_fft,
         "reflect": build_reflect, "shore": build_shore, "probes": build_probes, "split": build_split}


def build(sc):
    sc.calm_y = 104
    mode = sc.P("mode")
    if mode not in MODES:
        raise KeyError(f"bk_water: unknown mode {mode}; use one of {sorted(MODES)}")
    depth.setup(sc, haze="grey4" if mode in ("ocean", "probes", "split", "fft", "shore", "reflect") else "slate2",
                subject_z=0.75)
    MODES[mode](sc)
    depth.sort_by_ground(sc)
    for prm, label in (("wipe", "sea wipes to the wireframe"), ("tilt", "camera lowers to the side"),
                       ("recipe", "right half turns to wireframe"), ("fold", "net folds"), ("mirror", "mirror copy"),
                       ("sweep", "ray sweeps"), ("probe", "probes appear"), ("sum", "sum surface grows")):
        if prm in sc.tracks:
            _events_on(sc, prm, label)
    if "stage" in sc.tracks:
        _events_on(sc, "stage", "chips change", (0.5, 1.5, 2.25, 2.75))
    sc.info["sim"] = {"ocean": "four-sine height field, deep-water dispersion", "probes": "4-point buoyancy probes",
                      "ribbons": "deep-water speeds c = sqrt(g L / 2 pi)", "shore": "depth difference along a ray",
                      "fft": "periodic sum of sinusoids (FFT stand-in)"}.get(mode, "geometry")
