"""Small simulations that drive the explained mechanism. Each one integrates once at build time and is sampled
by time, so any frame can be rendered alone and a displayed number is the simulated value at that moment."""
import math

import numpy as np


class Sampled:
    """Uniformly sampled state; at(t, key) interpolates linearly."""

    def __init__(self, dt, cols):
        self.dt, self.cols = dt, {k: np.asarray(v, dtype=np.float64) for k, v in cols.items()}
        self.n = len(next(iter(self.cols.values())))

    def at(self, t, key):
        x = max(0.0, min(t / self.dt, self.n - 1.001))
        i = int(x)
        a = self.cols[key]
        return float(a[i] + (a[i + 1] - a[i]) * (x - i))

    def duration(self):
        return (self.n - 1) * self.dt


def pendulum(length_m, g=9.81, theta0_deg=20.0, damping=0.0, dur=60.0, dt=1 / 480):
    """Nonlinear pendulum: angular acceleration = -(g/L) sin(theta) - c omega, integrated with RK4.
    Columns: theta (rad), omega (rad/s), swings (completed full periods). .period is the measured period."""
    n = int(dur / dt) + 2
    th, om = np.zeros(n), np.zeros(n)
    th[0] = math.radians(theta0_deg)

    def acc(a, w):
        return -(g / length_m) * math.sin(a) - damping * w
    for i in range(n - 1):
        a, w = th[i], om[i]
        k1a, k1w = w, acc(a, w)
        k2a, k2w = w + 0.5 * dt * k1w, acc(a + 0.5 * dt * k1a, w + 0.5 * dt * k1w)
        k3a, k3w = w + 0.5 * dt * k2w, acc(a + 0.5 * dt * k2a, w + 0.5 * dt * k2w)
        k4a, k4w = w + dt * k3w, acc(a + dt * k3a, w + dt * k3w)
        th[i + 1] = a + dt / 6 * (k1a + 2 * k2a + 2 * k3a + k4a)
        om[i + 1] = w + dt / 6 * (k1w + 2 * k2w + 2 * k3w + k4w)
    back = (om[:-1] > 0) & (om[1:] <= 0) & (th[1:] > 0)      # back at the start side: one full period done
    idx = np.where(back)[0]
    swings = np.zeros(n)
    swings[1:] = np.cumsum(back)
    s = Sampled(dt, {"theta": th, "omega": om, "swings": swings})
    s.period = float(np.mean(np.diff(idx)) * dt) if len(idx) > 1 else 2 * math.pi * math.sqrt(length_m / g)
    s.small_angle_period = 2 * math.pi * math.sqrt(length_m / g)
    return s


def ballistic(v0, angle_deg=0.0, h0=0.0, g=9.81, drag_k=0.0, dur=60.0, dt=1 / 240, stop_at_ground=True):
    """Point mass with quadratic drag: a = -g - k |v| v (k is drag per unit mass, 1/m).
    Columns: x, y (m), vx, vy, speed (m/s). .terminal is sqrt(g/k) when k > 0; .t_ground is the landing time."""
    n = int(dur / dt) + 2
    x, y, vx, vy = np.zeros(n), np.zeros(n), np.zeros(n), np.zeros(n)
    y[0] = h0
    vx[0], vy[0] = v0 * math.cos(math.radians(angle_deg)), v0 * math.sin(math.radians(angle_deg))
    t_ground, impact = None, None
    for i in range(n - 1):
        if t_ground is not None and stop_at_ground:
            x[i + 1], y[i + 1] = x[i], 0.0
            continue
        sp = math.hypot(vx[i], vy[i])
        # Semi-implicit drag: v' = (v + g dt) / (1 + k |v| dt). Stable for any k and dt (explicit Euler blew up
        # when k |v| dt > ~1, e.g. cloud droplets with a terminal speed of about 1 cm/s) and keeps sqrt(g/k) exact.
        damp = 1.0 + drag_k * sp * dt
        vx[i + 1], vy[i + 1] = vx[i] / damp, (vy[i] - g * dt) / damp
        x[i + 1], y[i + 1] = x[i] + vx[i + 1] * dt, y[i] + vy[i + 1] * dt
        if y[i + 1] <= 0 and i > 0 and t_ground is None:
            t_ground, impact = (i + 1) * dt, math.hypot(vx[i + 1], vy[i + 1])
            if stop_at_ground:
                y[i + 1] = 0.0
    speed = np.hypot(vx, vy)
    if t_ground is not None and stop_at_ground:
        speed[int(t_ground / dt) + 1:] = impact
    s = Sampled(dt, {"x": x, "y": y, "vx": vx, "vy": vy, "speed": speed})
    s.terminal = math.sqrt(g / drag_k) if drag_k > 0 else float("inf")
    s.t_ground, s.impact_speed = t_ground, impact
    return s


def piston_crank(rpm, crank_r=1.0, rod_l=3.5, dur=60.0, dt=1 / 240, phase_deg=0.0):
    """Slider-crank kinematics. Columns: angle (rad), x (piston pin height above the crank centre), stroke 0..1
    (0 top dead centre, 1 bottom), cycle (four-stroke phase 0..4: intake, compression, power, exhaust), revs."""
    t = np.arange(int(dur / dt) + 2) * dt
    ang = 2 * math.pi * rpm / 60 * t + math.radians(phase_deg)
    x = crank_r * np.cos(ang) + np.sqrt(rod_l ** 2 - (crank_r * np.sin(ang)) ** 2)
    stroke = (crank_r + rod_l - x) / (2 * crank_r)
    return Sampled(dt, {"angle": ang, "x": x, "stroke": stroke, "cycle": (ang / math.pi) % 4, "revs": ang / (2 * math.pi)})


def kepler_orbit(a=1.0, e=0.0, period=1.0, dur=60.0, dt=1 / 120, phase=0.0, spin_period=None):
    """Two-body orbit from Kepler's equation (Newton iterations). Columns: x, y (focus at the origin, units of a),
    r, nu (true anomaly, rad), orbits (completed), spin (rad; equal to the orbit when spin_period is None, which is
    tidal locking), libration (rad; how far the facing side swings off the line to the focus)."""
    t = np.arange(int(dur / dt) + 2) * dt
    M = 2 * math.pi * t / period + phase
    E = M.copy()
    for _ in range(8):
        E = E - (E - e * np.sin(E) - M) / (1 - e * np.cos(E))
    x, y = a * (np.cos(E) - e), a * math.sqrt(1 - e * e) * np.sin(E)
    nu = np.unwrap(np.arctan2(y, x))
    spin = 2 * math.pi * t / (spin_period or period)
    return Sampled(dt, {"x": x, "y": y, "r": np.hypot(x, y), "nu": nu, "orbits": (M - phase) / (2 * math.pi),
                        "spin": spin, "libration": nu - nu[0] - spin})


def growth(rate_per_s, start=0.0, cap=None, dur=60.0, dt=1 / 60):
    """Counter that fills at a constant rate, optionally up to a cap. Column: value."""
    t = np.arange(int(dur / dt) + 2) * dt
    v = start + rate_per_s * t
    if cap is not None:
        v = np.minimum(v, cap)
    return Sampled(dt, {"value": v})


class Flow:
    """Particle flow in a unit box with a steady drift plus seeded jitter (diffusion, convection, droplets).
    A pure function of time: positions(t) -> (x, y) arrays in 0..1."""

    def __init__(self, count, seed, drift=(0.0, 0.0), jitter=0.08, swirl=0.0):
        rng = np.random.default_rng(seed)
        self.p0 = rng.random((count, 2))
        self.ph = rng.random((count, 4)) * 6.283
        self.fr = 0.3 + rng.random((count, 2)) * 0.9
        self.drift, self.jitter, self.swirl = drift, jitter, swirl

    def positions(self, t):
        x = self.p0[:, 0] + self.drift[0] * t + self.jitter * (np.sin(self.fr[:, 0] * t + self.ph[:, 0]) +
                                                               0.5 * np.sin(2.3 * self.fr[:, 1] * t + self.ph[:, 1]))
        y = self.p0[:, 1] + self.drift[1] * t + self.jitter * (np.cos(self.fr[:, 1] * t + self.ph[:, 2]) +
                                                               0.5 * np.sin(1.7 * self.fr[:, 0] * t + self.ph[:, 3]))
        if self.swirl:
            a = self.swirl * t
            cx, cy = x - 0.5, y - 0.5
            x, y = 0.5 + cx * math.cos(a) - cy * math.sin(a), 0.5 + cx * math.sin(a) + cy * math.cos(a)
        return x % 1.0, y % 1.0


def coupled_tmd(period_s, mu, zeta_b, zeta_d, tuning=None, forcing_period=None, warm=240.0, dur=60.0, dt=1 / 120):
    """Building + tuned mass damper as a coupled 2-DOF oscillator (masses normalised, building mass 1).
    x'' = -wb^2 x - 2 zb wb x' + mu (wd^2 z + 2 zd wd z') + F(t)
    z'' = -wd^2 z - 2 zd wd z' - x''          (z: damper motion relative to its floor)
    tuning: wd / wb; None uses Den Hartog's 1/(1+mu) (a textbook choice, not a measured value).
    F(t) = sin(wf t), a steady wind push at forcing_period (default: the building period). The first `warm`
    seconds are integrated and dropped so the sampled window starts in steady state.
    Columns: x, v (building), z, w (damper relative), ball (x + z), each normalised by the window's peak of x
    (x, ball) or z (z). .period is the measured period of x; .phase_deg is how far z lags x."""
    wb = 2 * math.pi / period_s
    f = 1 / (1 + mu) if tuning in (None, 0, 0.0) else tuning
    wd = f * wb
    wf = 2 * math.pi / (forcing_period or period_s)
    n_w, n = int(warm / dt), int(dur / dt) + 2
    N = n_w + n
    s = np.zeros(4)

    def der(t, y):
        x, v, z, w = y
        dz = -wd * wd * z - 2 * zeta_d * wd * w
        a = -wb * wb * x - 2 * zeta_b * wb * v - mu * dz + math.sin(wf * t)
        return np.array([v, a, w, dz - a])
    out = np.zeros((N, 4))
    for i in range(N):
        out[i] = s
        t = i * dt
        k1 = der(t, s)
        k2 = der(t + dt / 2, s + dt / 2 * k1)
        k3 = der(t + dt / 2, s + dt / 2 * k2)
        k4 = der(t + dt, s + dt * k3)
        s = s + dt / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    w_ = out[n_w:]
    xm = float(np.max(np.abs(w_[:, 0]))) or 1.0
    zm = float(np.max(np.abs(w_[:, 2]))) or 1.0
    x, v, z, w = w_[:, 0], w_[:, 1], w_[:, 2], w_[:, 3]
    res = Sampled(dt, {"x": x / xm, "v": v / (xm * wb), "z": z / zm, "w": w / (zm * wb), "ball": (x + z) / zm,
                       "raw_x": x, "raw_z": z})
    up = np.where((x[:-1] < 0) & (x[1:] >= 0))[0]
    res.period = float(np.mean(np.diff(up)) * dt) if len(up) > 1 else period_s
    res.mu, res.tuning, res.zeta_b, res.zeta_d = mu, f, zeta_b, zeta_d
    res.amp_ratio = zm / xm
    zu = np.where((z[:-1] < 0) & (z[1:] >= 0))[0]
    if len(up) and len(zu):
        lag = [(zz - up[0]) * dt for zz in zu if zz > up[0]][:1]
        res.phase_deg = float((lag[0] / res.period * 360.0) % 360.0) if lag else 0.0
    else:
        res.phase_deg = 0.0
    return res
