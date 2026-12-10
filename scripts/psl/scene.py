"""Scene runtime: depth layers, camera, lights, particles, reflections, annotations. One Scene renders one
film.json scene to float RGB frames at the internal resolution; render.py quantizes and caches them.

Coordinates: archetypes draw in home-view pixels, (0, 0) top-left of the 270x480 frame at camera rest. Every layer
canvas carries a 48 px margin on each side so the camera can travel. depth is the parallax factor: 0 is pinned to
the screen (sky), 1 moves fully with the camera, values above 1 are foreground. Parallax is horizontal: all
layers share the vertical travel and the zoom, so ground lines stay joined. A scene with free_parallax (space)
applies depth to both axes and to the zoom."""
import math
import zlib

import numpy as np
from PIL import Image, ImageDraw

from .canvas import Canvas
from .ease import EASES, Track, lerp, on_twos, smooth_noise, snap
from .font import caps, draw_text, font

MARGIN = 48
LABEL_SIZE = 2         # default annotation scale: 8 px face x 2 = 40 px caps at 1080x1920 (G39 needs 32)
SAFE_Y = 98            # the subject stays below this row; rows above belong to the caption
BAND_BOTTOM = 84       # last row a two-line caption band can cover


def _seed(*parts):
    return zlib.crc32("|".join(str(p) for p in parts).encode())



def reveal_text(text, age, step=0.12):
    """Reveal of a label `age` seconds after it starts, one whole word every `step` seconds: the first word (often the
    number) is up from the first frame, and no frame shows a cut word such as '0.09 C' (a reviewer reads that as a
    clipped label)."""
    words = text.split(" ")
    n = 1 + int(max(0.0, age) / step)
    return text if n >= len(words) else " ".join(words[:n])

class Scene:
    def __init__(self, spec, pal, film_seed=0, fps=24, size=(270, 480)):
        self.spec, self.pal, self.fps = spec, pal, fps
        self.id = spec["id"]
        self.params = dict(spec.get("params", {}))
        self.dur = float(spec["dur"])
        self.frames = int(round(self.dur * fps))
        self.W, self.H = size
        self.M = MARGIN
        self.seed = _seed(film_seed, spec.get("seed", self.id))
        self.tracks = {m["param"]: Track(m["keys"], m.get("ease", "inout")) for m in spec.get("motion", [])}
        self.defaults = {}
        self.items = []
        self.anchors, self.values = {}, {}
        self.events = []                     # (t, label): beats the archetype or the spec declares
        self.asserts = []                    # (name, bbox_fn, region): objects that must stay inside a region
        self.subject_fn, self.subject_depth = None, 1.0
        self.info = {"depths": set(), "lights": 0, "particles": 0, "kinds": set(), "perspective_floor": False,
                     "secondary": set(), "sim": None}
        self.cameras = {}
        self.moves = []
        self.cam = (0.0, 0.0, 1.0)
        self.text_log = {}                   # frame -> [(annotation id, bbox, text)]
        self.layer_text_log = {}             # frame -> [(layer or fx name, screen bbox, text)]: text drawn by the archetype
        self.scale_bar_log = {}              # frame -> metres of the screen scale bar shown on that frame
        self._frame_texts = []
        self._yy, self._xx = np.mgrid[0:self.H, 0:self.W].astype(np.float32)
        self._twos_cache = {}
        self.time_scale_note = None
        self.time_scale_style = {"size": 2, "plate": True}   # the speed tag meets G39 (32 px glyphs, plate); "lift" raises it
        self.sizes = []                      # real-world sizes: {"name", "meters", "px", "plane", "symbol"}
        self.light_plan = {}                 # {"key": ..., "rim": ..., "practicals": [...]} written by the archetype
        self._placed = {}
        self.calm_y = 96                     # rows above this are calm in this scene (sky, vault, upper wall)
        self.parts_fn = None                 # finer subject mask: fn(t) -> [(x0, y0, x1, y1), ...]
        self.free_parallax = False

    # ---------- parameters ----------
    def P(self, name, t=None, default=None):
        """Parameter value: a motion track if the spec animates it, else the spec value, else the archetype default."""
        if name in self.tracks:
            return self.tracks[name].at(0.0 if t is None else t)
        if name in self.params:
            return self.params[name]
        if name in self.defaults:
            return self.defaults[name]
        return default

    def rng(self, tag):
        return np.random.default_rng(_seed(self.seed, tag))

    # ---------- construction API for archetypes ----------
    def canvas(self):
        return Canvas(self.W + 2 * self.M, self.H + 2 * self.M, self.pal, ox=self.M, oy=self.M)

    def layer(self, name, draw, depth=1.0, static=True, twos=False, drift=(0.0, 0.0)):
        """draw(cv, t). static: drawn once. twos: redrawn every second frame (sprite animation at 12 fps).
        Neither: redrawn every frame (camera-rate motion). drift: px/s the whole layer slides (clouds)."""
        it = {"kind": "layer", "name": name, "draw": draw, "depth": float(depth), "static": static, "twos": twos,
              "drift": drift}
        if static:
            cv = self.canvas()
            draw(cv, 0.0)
            it["arr"] = np.array(cv.im)
            it["texts"] = list(cv.texts)
        self.items.append(it)
        self.info["depths"].add(round(float(depth), 2))
        return it

    def fx(self, name, fn, covers=False):
        """fn(frame, t, scene) after the items before it. covers: the effect can repaint the picture (an intro shot
        drawn over the scene), so layer text under what it repaints is not logged as visible."""
        self.items.append({"kind": "fx", "name": name, "fn": fn, "covers": covers})

    def log_text(self, name, box, text):
        """Screen-space text drawn by an effect (a screen-fixed scale bar label): G39 measures it like a label."""
        self._frame_texts.append((name, tuple(int(round(v)) for v in box), text))

    def log_bar(self, metres):
        self._bar_now = float(metres)

    def _drop_covered(self, alpha):
        """Forget layer texts that a later layer covers (alpha over half on more than half of the text box): an
        interior label behind an exterior shot, say. G39 judges only text a viewer can see."""
        if not self._frame_texts:
            return
        keep = []
        for item in self._frame_texts:
            name, (x0, y0, x1, y1), text = item
            if name.startswith("layer:"):
                xa, ya, xb, yb = max(0, x0), max(0, y0), min(self.W, x1), min(self.H, y1)
                if xb > xa and yb > ya and (alpha[ya:yb, xa:xb] > 127).mean() > 0.5:
                    continue
            keep.append(item)
        self._frame_texts = keep

    def _log_layer_texts(self, it, texts, t):
        cx, cy, z = self.cam
        dx, dy = round(it["drift"][0] * t), round(it["drift"][1] * t)
        for text, (x0, y0, x1, y1) in texts:
            ax, ay = self.project(x0 + dx, y0 + dy, it["depth"])
            bx, by = self.project(x1 + dx, y1 + dy, it["depth"])
            box = (math.floor(ax), math.floor(ay), math.ceil(bx), math.ceil(by))
            if box[2] <= 0 or box[3] <= 0 or box[0] >= self.W or box[1] >= self.H:
                continue                                 # off screen under this camera
            self._frame_texts.append(("layer:" + it["name"], box, text))

    def kind(self, *names):
        """Register distinct sprite or tile types drawn by the archetype (for the detail floor)."""
        self.info["kinds"].update(names)

    def secondary(self, *names):
        self.info["secondary"].update(names)

    def anchor(self, name, fn, depth=1.0):
        """Named world point; fn(t) -> (x, y) or a fixed (x, y). Annotations and camera targets use anchors."""
        self.anchors[name] = ((lambda t, p=fn: p) if not callable(fn) else fn, float(depth))

    def value(self, name, fn):
        """Named number from the simulation; fn(t). Counters display it, so the screen equals the simulation."""
        self.values[name] = fn

    def event(self, t, label):
        if 0 <= t <= self.dur:
            self.events.append((float(t), label))

    def inside(self, name, bbox_fn, region):
        """Load assertion: bbox_fn(t) -> (x0, y0, x1, y1) must stay inside region (x0, y0, x1, y1)."""
        self.asserts.append((name, bbox_fn, region))

    def size(self, name, meters, px, plane="main", symbol=False, drawn=None):
        """Declare the real-world size of something drawn: `meters` long and `px` pixels long on screen at rest.
        Everything in one plane must share one scale; symbol=True marks a thing drawn larger than life on purpose.
        drawn: the size in px measured from the pixels the archetype actually painted (props.drawn_extent); the
        scale-consistency gate checks it against `px` (the labelled size times the plane's scale)."""
        rec = {"name": name, "meters": float(meters), "px": float(px), "plane": plane, "symbol": bool(symbol)}
        if drawn is not None:
            rec["drawn"] = float(drawn)
        self.sizes.append(rec)

    def px_per_m(self, plane="main"):
        for s in self.sizes:
            if s["plane"] == plane and not s["symbol"]:
                return s["px"] / s["meters"]
        return None

    def lights(self, key, rim=None, practicals=()):
        """The scene's light plan: key light direction in words, one rim or backlight, practical lights with pools."""
        self.light_plan = {"key": key, "rim": rim, "practicals": list(practicals)}

    def subject(self, bbox_fn, depth=1.0, parts=None):
        """The subject's box. parts: optional fn(t) -> list of boxes for the pieces that must stay uncovered when
        the box itself has free room inside (a cutaway case, a wide chart)."""
        self.subject_fn, self.subject_depth = (bbox_fn if callable(bbox_fn) else (lambda t, b=bbox_fn: b)), depth
        self.parts_fn = parts

    def subject_boxes(self, t, cam=None):
        """Projected boxes that labels must not cover at time t."""
        if self.subject_fn is None:
            return []
        boxes = self.parts_fn(t) if self.parts_fn else [self.subject_fn(t)]
        out = []
        for b in boxes:
            a_, b_ = self.project(b[0], b[1], self.subject_depth, cam), self.project(b[2], b[3], self.subject_depth, cam)
            out.append((a_[0], a_[1], b_[0], b_[1]))
        return out

    def _pos(self, at, t):
        if isinstance(at, str):
            fn, depth = self.anchors[at]
            x, y = fn(t)
            return x, y, depth
        if callable(at):
            x, y = at(t)
            return x, y, None
        return at[0], at[1], None

    # ---------- camera ----------
    def set_camera(self, cam_spec):
        cam_spec = cam_spec or {}
        moves = cam_spec.get("moves")
        if moves is None:
            name = cam_spec.get("setup") or next(iter(self.cameras), None)
            if name and name not in self.cameras:
                raise ValueError(f"scene {self.id}: camera setup '{name}' is not one of {sorted(self.cameras)}")
            moves = [dict(m) for m in self.cameras.get(name, [])]
            for m in moves:
                m["t0"], m["t1"] = m.pop("f0", 0.0) * self.dur, m.pop("f1", 1.0) * self.dur
        self.moves = sorted(moves, key=lambda m: m["t0"])
        self.shakes = cam_spec.get("shake", [])
        for m in self.moves:
            if m.get("ease", "inout") not in EASES:
                raise ValueError(f"scene {self.id}: unknown camera ease '{m['ease']}'")
            self.event(m["t0"], "camera")

    def _cam_state(self, st, t):
        z = float(st.get("zoom", 1.0))
        if "anchor" in st:
            ax, ay, _ = self._pos(st["anchor"], t)
            x, y = ax - self.W / 2 + st.get("x", 0), ay - self.H / 2 + st.get("y", 0)
        else:
            x, y = float(st.get("x", 0)), float(st.get("y", 0))
        return x, y, z

    def camera_at(self, t):
        x, y, z = 0.0, 0.0, 1.0
        prev = None
        for m in self.moves:
            a = self._cam_state(m["from"], t) if "from" in m else (prev or (0.0, 0.0, 1.0))
            b = self._cam_state(m["to"], t) if "to" in m else a
            if t < m["t0"]:
                if prev is None:
                    x, y, z = a
                break
            k = EASES[m.get("ease", "inout")](min(1.0, (t - m["t0"]) / max(m["t1"] - m["t0"], 1e-6)))
            x, y, z = lerp(a[0], b[0], k), lerp(a[1], b[1], k), lerp(a[2], b[2], k)
            prev = b
        z = max(1.0, min(z, 2.5))
        lim_x = self.M + self.W / 2 - self.W / (2 * z)
        lim_y = self.M + self.H / 2 - self.H / (2 * z)
        x, y = max(-lim_x, min(lim_x, x)), max(-lim_y, min(lim_y, y))
        for s in getattr(self, "shakes", []):
            u = (t - s["t"]) / s.get("dur", 0.3)
            if 0 <= u < 1:
                amp = s.get("amp", 2) * (1 - u)
                x += round(amp * math.sin(u * 40))
                y += round(amp * math.cos(u * 33))
        # caption-safe zone, part 1: whatever the zoom, the rows under the caption band show the scene's calm top
        y = min(y, self.calm_y - self.H / 2 + (self.H / 2 - BAND_BOTTOM) / z)
        # part 2: the subject never rises into the rows reserved for the caption
        if self.subject_fn is not None and not self.spec.get("subject_may_enter_caption"):
            b = self.subject_fn(t)
            for _ in range(8):
                top = (b[1] - self.H / 2 - y) * z + self.H / 2
                bottom = (b[3] - self.H / 2 - y) * z + self.H / 2
                if top >= SAFE_Y or bottom - top > self.H - SAFE_Y:
                    if top >= SAFE_Y or z <= 1.0:
                        break
                    z = max(1.0, z - 0.08)                      # too tall for the room under the caption: ease the zoom
                    continue
                y = max(-(self.M + self.H / 2 - self.H / (2 * z)), y - (SAFE_Y - top) / z)
                if (b[1] - self.H / 2 - y) * z + self.H / 2 >= SAFE_Y - 0.5:
                    break
                z = max(1.0, z - 0.08)
        # whole-pixel camera: the zoom steps so the view width changes by 2 px at a time, the offset is integer
        z = round(z * (self.W / 2)) / (self.W / 2)
        return snap(x), snap(y), z

    def project(self, x, y, depth=1.0, cam=None):
        """Home-view point -> screen pixel (floats) under the current camera."""
        cx, cy, z = cam or self.cam
        zl, dy = self._zy(z, depth)
        return (x - self.W / 2 - cx * depth) * zl + self.W / 2, (y - self.H / 2 - cy * dy) * zl + self.H / 2

    def _zy(self, z, depth):
        """(zoom, vertical parallax) of a layer at this depth."""
        if self.free_parallax:
            return 1 + (z - 1) * depth, depth
        return z, 1.0

    def _maps(self, depth, drift=(0.0, 0.0), t=0.0):
        cx, cy, z = self.cam
        zl, dy = self._zy(z, depth)
        wx = self.W / 2 + cx * depth + (np.arange(self.W) + 0.5 - self.W / 2) / zl + self.M - round(drift[0] * t)
        wy = self.H / 2 + cy * dy + (np.arange(self.H) + 0.5 - self.H / 2) / zl + self.M - round(drift[1] * t)
        ix = np.clip(np.floor(wx).astype(np.intp), 0, self.W + 2 * self.M - 1)
        iy = np.clip(np.floor(wy).astype(np.intp), 0, self.H + 2 * self.M - 1)
        return iy, ix

    # ---------- render ----------
    def render(self, f, freeze=None):
        """Frame f as float32 RGB (H, W, 3) before grade and quantize. freeze: hold animation time at this value
        while the frame counter runs (the static-layer test uses it)."""
        t = f / self.fps if freeze is None else freeze
        frame = self._compose(t, f)
        self.layer_text_log[f] = list(self._frame_texts)
        if self._bar_now is not None:
            self.scale_bar_log[f] = self._bar_now
        else:
            self.scale_bar_log.pop(f, None)
        self._annotate(frame, t, f)
        return frame

    def _compose(self, t, f):
        """All layers and effects under the current camera, without annotations."""
        self.t, self.f = t, f
        self.cam = self.camera_at(t)
        self._frame_texts, self._bar_now = [], None
        frame = np.zeros((self.H, self.W, 3), dtype=np.float32)
        for it in self.items:
            if it["kind"] == "fx":
                if it.get("covers") and self._frame_texts:
                    before = frame.copy()
                    it["fn"](frame, t, self)
                    self._drop_covered((np.abs(frame - before).max(-1) > 1.0) * 255)
                else:
                    it["fn"](frame, t, self)
                continue
            if it["static"]:
                arr = it["arr"]
                texts = it.get("texts", [])
            elif it["twos"]:
                tt = on_twos(t, self.fps)
                hit = self._twos_cache.get(it["name"])
                if hit is None or hit[0] != tt:
                    cv = self.canvas()
                    it["draw"](cv, tt)
                    hit = (tt, np.array(cv.im), list(cv.texts))
                    self._twos_cache[it["name"]] = hit
                arr, texts = hit[1], hit[2]
            else:
                cv = self.canvas()
                it["draw"](cv, t)
                arr = np.array(cv.im)
                texts = cv.texts
            iy, ix = self._maps(it["depth"], it["drift"], t)
            src = arr[iy][:, ix]
            a = src[..., 3]
            self._drop_covered(a)                        # text from earlier layers that this layer hides is not shown
            if texts:
                self._log_layer_texts(it, texts, t)
            if a.min() == 255:
                frame[:] = src[..., :3]
            else:
                soft = (a > 0) & (a < 255)
                solid = a == 255
                frame[solid] = src[..., :3][solid]
                if soft.any():
                    al = (a[soft].astype(np.float32) / 255)[:, None]
                    frame[soft] = frame[soft] * (1 - al) + src[..., :3][soft] * al
        return frame

    def _place(self, n, nid, w, h, t0, t1):
        """Label placer: pick the spot near the anchor that is clear of the subject, of other labels, of the caption
        zone and of busy picture. The spec's dx, dy is tried first. The choice is made once, from the picture at
        the label's start, so it is the same whichever frame is rendered first."""
        if nid in self._placed:
            return self._placed[nid][:2]
        keep = (self.t, self.f, self.cam) if hasattr(self, "t") else None
        tm = min(self.dur - 1e-3, t0 + 0.3)
        clean = self._compose(tm, int(tm * self.fps))
        lum = clean @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
        cam0 = self.cam
        ax0, ay0, d0 = self._pos(n["anchor"], t0)
        px0, py0 = self.project(ax0, ay0, 1.0 if d0 is None else d0, cam0)
        times = [t0 + (t1 - t0) * k / 6 for k in range(7)]
        subj = []
        for tt in times:
            subj += self.subject_boxes(tt, self.camera_at(tt))
        anchors = []
        for tt in times:
            x_, y_, d_ = self._pos(n["anchor"], tt)
            anchors.append(self.project(x_, y_, 1.0 if d_ is None else d_, self.camera_at(tt)))
        cands = [(n.get("dx", 18), n.get("dy", -18))]
        for dist in (20, 30, 42, 56, 72):
            for ang in range(0, 360, 30):
                cands.append((dist * math.cos(math.radians(ang)) * 1.3, -dist * math.sin(math.radians(ang))))
        best = None
        for k, (dx, dy) in enumerate(cands):
            tx = snap(px0 + dx - (w if dx < 0 else 0))
            ty = snap(py0 + dy)
            box = (tx - 2, ty - 2, tx + w + 2, ty + h + 2)
            cost = 0.04 * math.hypot(dx, dy) + (0.0 if k == 0 else 2.0)
            if box[0] < 10 or box[2] > self.W - 10 or box[1] < SAFE_Y + 4 or box[3] > self.H - 14:
                cost += 500
            for sb in subj:                                   # keep 8 px of air between a label and the subject
                if box[0] < sb[2] + 8 and sb[0] - 8 < box[2] and box[1] < sb[3] + 8 and sb[1] - 8 < box[3]:
                    cost += 90
            for (qx, qy) in anchors:
                if box[0] - 3 < qx < box[2] + 3 and box[1] - 3 < qy < box[3] + 3:
                    cost += 60
            for other, (ox, oy, ow, oh, o0, o1) in self._placed.items():
                if o0 < t1 and t0 < o1 and box[0] < ox + ow + 4 and ox - 4 < box[2] and box[1] < oy + oh + 4 and oy - 4 < box[3]:
                    cost += 400
            if cost < 400:
                x0, y0, x1, y1 = (int(max(0, v)) for v in box)
                patch_ = lum[y0:y1, x0:x1]
                if patch_.size:
                    busy = (np.abs(np.diff(patch_, axis=1)) > 14).mean() if patch_.shape[1] > 1 else 0.0
                    cost += 160 * float(busy)
            if best is None or cost < best[0]:
                best = (cost, tx, ty)
        self._placed[nid] = (best[1], best[2], w, h, t0, t1)
        if keep:
            self.t, self.f, self.cam = keep
        return best[1], best[2]

    # ---------- light ----------
    def light(self, at, radius, color="gold", intensity=0.5, flicker=0.0, depth=1.0, seed=0.0, gate=None, squash=1.0):
        """Additive radial glow. at: anchor name, (x, y) or fn(t). gate: fn(t) -> 0..1 brightness.
        squash under 1 flattens it into an ellipse: a pool of light lying on a floor."""
        col = np.array(self.pal.c(color)[:3], dtype=np.float32)
        self.info["lights"] += 1

        def fn(frame, t, sc):
            x, y, d = sc._pos(at, t)
            sx, sy = sc.project(x, y, depth if d is None else d)
            r = radius * sc._zy(sc.cam[2], depth if d is None else d)[0]
            k = intensity * (1 + flicker * smooth_noise(on_twos(t), seed)) * (gate(t) if gate else 1.0)
            if k <= 0:
                return
            x0, x1 = int(max(0, sx - r)), int(min(sc.W, sx + r + 1))
            y0, y1 = int(max(0, sy - r * squash)), int(min(sc.H, sy + r * squash + 1))
            if x1 <= x0 or y1 <= y0:
                return
            dd = np.sqrt((sc._xx[y0:y1, x0:x1] - sx) ** 2 + ((sc._yy[y0:y1, x0:x1] - sy) / squash) ** 2)
            v = np.clip(1 - dd / r, 0, 1) ** 2 * k
            frame[y0:y1, x0:x1] += v[..., None] * col
        self.fx("light", fn)

    def shaft(self, top, bottom, w_top, w_bottom, color="gold", intensity=0.3, depth=1.0, seed=0.0):
        """Light shaft: a cone from top (x, y) to bottom (x, y), additive, brightest near the top."""
        col = np.array(self.pal.c(color)[:3], dtype=np.float32)
        self.info["lights"] += 1

        def fn(frame, t, sc):
            tp = top(t) if callable(top) else top
            bt = bottom(t) if callable(bottom) else bottom
            (ax, ay), (bx, by) = sc.project(*tp, depth), sc.project(*bt, depth)
            zl = sc._zy(sc.cam[2], depth)[0]
            dx, dy = bx - ax, by - ay
            ln = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / ln, dx / ln
            wa, wb = w_top * zl / 2, w_bottom * zl / 2
            im = Image.new("L", (sc.W, sc.H), 0)
            ImageDraw.Draw(im).polygon([(ax - nx * wa, ay - ny * wa), (ax + nx * wa, ay + ny * wa),
                                        (bx + nx * wb, by + ny * wb), (bx - nx * wb, by - ny * wb)], fill=255)
            m = np.asarray(im) > 0
            along = np.clip(((sc._xx - ax) * dx + (sc._yy - ay) * dy) / (ln * ln), 0, 1)
            across = np.abs((sc._xx - ax) * nx + (sc._yy - ay) * ny) / np.maximum(1.0, wa + (wb - wa) * along)
            soft = np.clip((1 - across) * 5, 0, 1)            # a crisp wedge: only a narrow edge band is dithered
            k = intensity * (1 + 0.12 * smooth_noise(on_twos(t), seed))
            frame[m] += ((1 - 0.85 * along[m]) * soft[m] * k)[:, None] * col
        self.fx("shaft", fn)

    def shadow(self, points, strength=0.35, color="indigo", depth=1.0):
        """Cast shadow: darken a polygon (home-view points, or fn(t) -> points) toward a cool dark colour."""
        col = np.array(self.pal.c(color)[:3], dtype=np.float32)

        def fn(frame, t, sc):
            pts = points(t) if callable(points) else points
            im = Image.new("L", (sc.W, sc.H), 0)
            ImageDraw.Draw(im).polygon([sc.project(x, y, depth) for x, y in pts], fill=255)
            m = np.asarray(im) > 0
            frame[m] = frame[m] * (1 - strength) + col * strength
        self.fx("shadow", fn)

    def vignette(self, strength=0.18, color="indigo"):
        col = np.array(self.pal.c(color)[:3], dtype=np.float32)
        r = np.sqrt(((self._xx - self.W / 2) / (self.W / 2)) ** 2 + ((self._yy - self.H / 2) / (self.H / 2)) ** 2)
        v = (np.clip(r - 0.75, 0, 1) * strength * 1.6)[..., None]

        def fn(frame, t, sc):
            frame[:] = frame * (1 - v) + col * v
        self.fx("vignette", fn)

    def reflect(self, horizon, depth=1.0, strength=0.55, tint="navy", wave=1.6, glint="cream0", glints=40):
        """Water reflection: mirror the picture above the horizon into the water below it, with row displacement
        that moves in time, a tint, and glints. Call after the layers that should be reflected."""
        tcol = np.array(self.pal.c(tint)[:3], dtype=np.float32)
        gcol = np.array(self.pal.c(glint)[:3], dtype=np.float32)
        rng = self.rng("glints")
        gx, gy, gp = rng.random(glints), rng.random(glints) ** 1.5, rng.random(glints) * 6.28
        self.secondary("water shimmer", "reflection displacement")

        def fn(frame, t, sc):
            _, hy = sc.project(0, horizon, depth)
            hy = int(round(hy))
            if hy >= sc.H - 2:
                return
            rows = np.arange(max(hy, 0), sc.H)
            dist = rows - hy
            src = np.clip(hy - 1 - dist, 0, sc.H - 1)
            amp = np.minimum(wave * (0.4 + dist / 40.0), 4.0)
            shift = np.round(amp * np.sin(dist * 0.55 + t * 2.2) + 0.6 * np.sin(dist * 1.9 - t * 3.1)).astype(int)
            cols = np.clip(np.arange(sc.W)[None, :] + shift[:, None], 0, sc.W - 1)
            mirrored = frame[src[:, None], cols]
            k = (strength * np.clip(1 - dist / (sc.H * 0.9), 0.35, 1))[:, None, None]
            frame[rows] = frame[rows] * (1 - k) + (mirrored * 0.8 + tcol * 0.2) * k
            px = (gx * sc.W).astype(int)
            py = (hy + 2 + gy * (sc.H - hy - 4)).astype(int)
            on = np.sin(t * 3.0 + gp) > 0.55
            for x, y in zip(px[on], py[on]):
                if 0 <= y < sc.H:
                    frame[y, max(0, x - 1):x + 2] = gcol
        self.fx("reflect", fn)

    # ---------- particles ----------
    def particles(self, name, region, count, vel=(0.0, -6.0), life=4.0, colors=("gold",), sway=(2.0, 0.5), depth=1.0,
                  size=1, streak=0, twinkle=0.0, gate=None, spread_life=0.4, additive=False):
        """Ambient particle system, a pure function of time (any frame can be rendered alone).
        region (x, y, w, h) is where particles are born; vel in px/s; sway (amplitude px, frequency Hz);
        streak: extra pixels drawn along the velocity (rain); twinkle 0..1: share of time a particle is dark;
        gate: fn(t) -> 0..1 share of particles alive."""
        cols = [np.array(self.pal.c(c)[:3], dtype=np.float32) for c in colors]
        rng = self.rng("p_" + name)
        off = rng.random(count)
        lifes = life * (1 + spread_life * (rng.random(count) - 0.5))
        ids = np.arange(count, dtype=np.float64)
        ph2 = rng.random(count) * 6.28
        self.info["particles"] += 1
        self.secondary(name)
        vx, vy = vel
        vl = math.hypot(vx, vy) or 1.0

        def h(a, b, c):
            return np.modf(np.abs(np.sin(a * 12.9898 + b * 78.233 + c) * 43758.5453))[0]

        def fn(frame, t, sc):
            u = t / lifes + off
            cyc = np.floor(u)
            ph = u - cyc
            x = region[0] + h(ids, cyc, 1.0) * region[2] + vx * ph * lifes + sway[0] * np.sin(6.283 * sway[1] * t + ph2)
            y = region[1] + h(ids, cyc, 2.0) * region[3] + vy * ph * lifes
            vis = (ph > 0.06) & (ph < 0.94)
            if twinkle:
                vis &= np.sin(t * (2.0 + 3.0 * off) + ph2) > (twinkle * 2 - 1)
            if gate:
                vis &= h(ids, 0.0, 3.0) < gate(t)
            sx, sy = sc.project(x, y, depth)
            sx, sy = np.floor(sx).astype(int), np.floor(sy).astype(int)
            ci = np.minimum((ph * len(cols)).astype(int), len(cols) - 1)
            for k in range(streak + 1):
                px = sx - np.round(k * vx / vl).astype(int)
                py = sy - np.round(k * vy / vl).astype(int)
                for dy in range(size):
                    for dx in range(size):
                        qx, qy = px + dx, py + dy
                        ok = vis & (qx >= 0) & (qx < sc.W) & (qy >= 0) & (qy < sc.H)
                        for j, col in enumerate(cols):
                            m = ok & (ci == j)
                            if additive:
                                frame[qy[m], qx[m]] += col * 0.5
                            else:
                                frame[qy[m], qx[m]] = col
        self.fx("particles:" + name, fn)

    # ---------- annotations ----------
    def _annotate(self, frame, t, f):
        notes = self.spec.get("annotations", [])
        log = []
        fnt = font("label8")
        ink = self.pal.c("cream1")
        amber = self.pal.c("amber")
        dark = self.pal.c("ink")
        tt = on_twos(t, self.fps)
        extra = []
        if self.time_scale_note:
            st = self.time_scale_style
            sz = int(st.get("size", 1))
            y_ = self.H - 16 if sz == 1 else self.H - 10 - fnt.cap_height * sz - int(st.get("lift", 0))
            extra.append(dict({"id": "_speed", "type": "tag", "text": self.time_scale_note, "x": 8, "y": y_,
                               "t": [0, self.dur]}, **{k: v for k, v in st.items() if k in ("size", "plate")}))
        for i, n in enumerate(list(notes) + extra):
            t0, t1 = n.get("t", [0, self.dur])
            if not (t0 <= t < t1):
                continue
            age = t - t0
            grow = min(1.0, age / 0.25)
            col = amber if n.get("accent", True) else ink
            kind = n.get("type", "label")
            nid = n.get("id", f"a{i}")
            text = n.get("text", "")
            if "value" in n:
                v = self.values[n["value"]](tt)
                text = n.get("fmt", "{v:.1f}").format(v=v)
            text = caps(text)
            shown = reveal_text(text, age)
            if kind == "scale_bar":                     # length and label computed from the scene's declared scale
                ppm = self.px_per_m(n.get("plane", "main"))
                if ppm:
                    zl = self.cam[2]
                    target = 46 / (ppm * zl)
                    e = 10 ** math.floor(math.log10(target))
                    val = max(m_ * e for m_ in (1, 2, 5) if m_ * e <= target * 1.3)
                    bw = snap(val * ppm * zl)
                    bx, by = int(n.get("x", 16)), int(n.get("y", self.H - 30))
                    _line(frame, bx, by + 1, bx + bw, by + 1, dark, 1)
                    _line(frame, bx, by, bx + bw, by, col, 1)
                    for ex_ in (bx, bx + bw):
                        _line(frame, ex_, by - 3, ex_, by + 3, col, 1)
                    from .refkit import fmt_m           # thousands separators; no micro sign in the caps font
                    text = fmt_m(val)
                    tw = fnt.width(text) * 2
                    frame[max(0, by - 19):by - 2, max(0, bx - 5):bx + tw + 5] = dark
                    draw_text(frame, text, bx, by - 14, col, fnt, dark, scale=2)
                    log.append((nid, (bx, by - 14, bx + tw, by - 14 + fnt.cap_height * 2), text))
                continue
            if kind == "tag":
                scl = int(n.get("size", LABEL_SIZE))
                if n.get("plate"):                      # opt-in dark backing behind the text
                    w_ = fnt.width(text) * scl
                    frame[max(0, int(n["y"]) - 2):int(n["y"]) + fnt.cap_height * scl + 3,
                          max(0, int(n["x"]) - 4):int(n["x"]) + w_ + 4] = dark
                box = draw_text(frame, text, int(n["x"]), int(n["y"]), col, fnt, dark, scale=scl)
                log.append((nid, box, text))
                continue
            ax, ay, d = self._pos(n["anchor"], t) if "anchor" in n else (n.get("ax", 0), n.get("ay", 0), None)
            sx, sy = self.project(ax, ay, 1.0 if d is None else d)
            sx, sy = snap(sx), snap(sy)
            if kind in ("label", "counter"):
                scl = int(n.get("size", LABEL_SIZE))
                w = fnt.width(text) * scl
                if "x" in n:
                    tx, ty = int(n["x"]), int(n["y"])
                else:                                   # placed once, clear of subject, labels and caption
                    tx, ty = self._place(n, nid, w, fnt.cap_height * scl, t0, t1)
                tx = max(10, min(self.W - w - 10, tx))
                ty = max(SAFE_Y + 4, min(self.H - 14, ty))
                ex, ey = leader_end(sx, sy, tx, ty, w, fnt.cap_height * scl)
                mx, my = snap(lerp(sx, ex, grow)), snap(lerp(sy, ey, grow))
                if n.get("leader", True):               # "leader": false for a label that sits on its own mark
                    _line(frame, sx, sy + 1, mx, my + 1, dark, 1)
                    _line(frame, sx, sy, mx, my, col, 1)
                    frame[max(0, sy - 1):sy + 2, max(0, sx - 1):sx + 2] = col
                if shown:
                    if n.get("plate"):                  # opt-in dark backing behind the text
                        frame[max(0, ty - 3):ty + fnt.cap_height * scl + 3, max(0, tx - 4):tx + w + 4] = dark
                    box = draw_text(frame, shown, tx, ty, col, fnt, dark, scale=scl)
                    if shown == text:                       # gates judge a label once it is fully drawn
                        log.append((nid, (tx, ty, tx + w, ty + fnt.cap_height * scl), text))
            elif kind == "dim":
                bx, by, d2 = self._pos(n["b"], t)
                ex, ey = self.project(bx, by, 1.0 if d2 is None else d2)
                ex, ey = snap(lerp(sx, ex, grow)), snap(lerp(sy, ey, grow))
                _line(frame, sx, sy + 1, ex, ey + 1, dark, 1)
                _line(frame, sx, sy, ex, ey, col, 1)
                ln = math.hypot(ex - sx, ey - sy) or 1
                nx, ny = -(ey - sy) / ln * 3, (ex - sx) / ln * 3
                for px, py in ((sx, sy), (ex, ey)):
                    _line(frame, snap(px - nx), snap(py - ny), snap(px + nx), snap(py + ny), col, 1)
                if shown and grow >= 1:
                    tx = snap((sx + ex) / 2 + n.get("dx", 5))
                    ty = snap((sy + ey) / 2 + n.get("dy", -3))
                    sz = int(n.get("size", LABEL_SIZE))
                    w = fnt.width(text) * sz
                    tx = max(4, min(self.W - w - 4, tx))
                    if n.get("plate"):                  # opt-in dark backing behind the text, as for labels and tags
                        frame[max(0, ty - 3):ty + fnt.cap_height * sz + 3, max(0, tx - 4):tx + w + 4] = dark
                    draw_text(frame, shown, tx, ty, col, fnt, dark, scale=sz)
                    if shown == text:
                        log.append((nid, (tx, ty, tx + w, ty + fnt.cap_height * sz), text))
            elif kind == "ring":
                r = n.get("r", 10) + (1.5 * math.sin(tt * 5) if n.get("pulse", True) else 0)
                r *= 0.4 + 0.6 * EASES["overshoot"](grow)
                _ring(frame, sx, sy, r, col)
            elif kind == "arrow":
                ex, ey = sx + n.get("dx", 0), sy + n.get("dy", -20)
                mx, my = snap(lerp(ex, sx, grow * 0.8)), snap(lerp(ey, sy, grow * 0.8))
                _line(frame, ex, ey + 1, mx, my + 1, dark, 1)
                _line(frame, ex, ey, mx, my, col, 1)
                ang = math.atan2(my - ey, mx - ex)
                for da in (2.6, -2.6):
                    _line(frame, mx, my, snap(mx + 4 * math.cos(ang + da)), snap(my + 4 * math.sin(ang + da)), col, 1)
        self.text_log[f] = log

    # ---------- summary for gates ----------
    def describe(self):
        inf = self.info
        return {"id": self.id, "archetype": self.spec["archetype"], "frames": self.frames,
                "depth_layers": len(inf["depths"]), "perspective_floor": inf["perspective_floor"],
                "lights": inf["lights"], "particles": inf["particles"], "kinds": sorted(inf["kinds"]),
                "secondary": sorted(inf["secondary"]), "sim": inf["sim"],
                "events": sorted(self.events), "values": sorted(self.values), "anchors": sorted(self.anchors),
                "sizes": self.sizes, "light_plan": self.light_plan, "ruler_ppm": inf.get("ruler_ppm"),
                "parallax_depths": sorted(inf["depths"])}


def leader_end(sx, sy, tx, ty, w, h):
    """End point of a label's leader line from its anchor (sx, sy) to the text box at (tx, ty), w x h: the near side
    edge, or, when the anchor sits inside the text's x range (a camera zoom moved it after the label was placed), the
    nearest top or bottom edge, so the leader never crosses its own text."""
    if tx <= sx <= tx + w:
        return sx, (ty + h + 1 if sy > ty + h // 2 else ty - 2)
    return (tx - 3 if tx > sx else tx + w + 2), ty + h // 2


def _line(frame, x0, y0, x1, y1, col, width=1):
    H, W = frame.shape[:2]
    n = int(max(abs(x1 - x0), abs(y1 - y0))) + 1
    xs = np.round(np.linspace(x0, x1, n)).astype(int)
    ys = np.round(np.linspace(y0, y1, n)).astype(int)
    r = width // 2
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            qx, qy = xs + dx, ys + dy
            ok = (qx >= 0) & (qx < W) & (qy >= 0) & (qy < H)
            frame[qy[ok], qx[ok]] = col


def _ring(frame, cx, cy, r, col):
    H, W = frame.shape[:2]
    n = max(12, int(r * 7))
    a = np.linspace(0, 2 * math.pi, n, endpoint=False)
    xs, ys = np.round(cx + r * np.cos(a)).astype(int), np.round(cy + r * np.sin(a)).astype(int)
    ok = (xs >= 0) & (xs < W) & (ys >= 0) & (ys < H)
    frame[ys[ok], xs[ok]] = col
