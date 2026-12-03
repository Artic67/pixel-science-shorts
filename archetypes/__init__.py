"""Scene archetype library. Each module in this folder defines NAME, DOC, PARAMS, CAMERAS and build(sc).

  PARAMS   {name: (default, "what it does; (animatable) when a motion track may drive it")}
  CAMERAS  {setup: [ {f0, f1, from, to, ease}, ... ]} with f0/f1 as fractions of the scene length (3 or more setups)
  build    adds layers, lights, particles, anchors, values and load assertions to the Scene

A film.json scene names an archetype and passes params. New archetypes written by an agent use the bk_ prefix
(file bk_<name>.py) and ship with a test in tests/."""
import importlib
import pkgutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))

from psl import refkit  # noqa: E402
from psl.scene import Scene  # noqa: E402

REGISTRY = {}


def load():
    if REGISTRY:
        return REGISTRY
    for m in pkgutil.iter_modules([str(HERE)]):
        mod = importlib.import_module(f"archetypes.{m.name}")
        if hasattr(mod, "NAME") and hasattr(mod, "build"):
            REGISTRY[mod.NAME] = mod
    return REGISTRY


def build_scene(spec, pal, film_seed=0, fps=24, size=(270, 480)):
    reg = load()
    name = spec["archetype"]
    if name not in reg:
        raise KeyError(f"scene {spec.get('id')}: unknown archetype '{name}'; available: {sorted(reg)}")
    mod = reg[name]
    unknown = sorted(set(spec.get("params", {})) - set(mod.PARAMS))
    if unknown:
        raise KeyError(f"scene {spec.get('id')}: unknown params {unknown} for {name}; known: {sorted(mod.PARAMS)}")
    sc = Scene(spec, pal, film_seed, fps, size)
    sc.defaults = {k: v[0] for k, v in mod.PARAMS.items()}
    sc.cameras = mod.CAMERAS
    bad = sorted(k for k in sc.tracks if k not in mod.PARAMS or "(animatable)" not in mod.PARAMS[k][1])
    if bad:
        raise KeyError(f"scene {spec.get('id')}: motion on non-animatable params {bad}")
    mod.build(sc)
    refkit.apply_scene(sc)                         # kit options: ambient layers, stepped glow, zoom macro
    sc.set_camera(sc.spec.get("camera"))
    if sc.info.get("occluders"):                   # library v1: size occluders under the scene's own camera (R24)
        from psl import depth as _depth
        _depth.finalize(sc)
    for trk in sc.tracks.values():
        for kt in trk.times()[1:]:
            sc.event(kt, "motion key")
    for n in spec.get("annotations", []):
        t0, t1 = n.get("t", [0, sc.dur])
        sc.event(t0, "annotation in")
        if t1 < sc.dur:
            sc.event(t1, "annotation out")
    return sc


def catalog():
    """Compact description of every archetype for the art director (names, params, cameras, anchors)."""
    out = {}
    for name, mod in sorted(load().items()):
        out[name] = {"doc": mod.DOC, "params": {k: {"default": v[0], "doc": v[1]} for k, v in mod.PARAMS.items()},
                     "cameras": sorted(mod.CAMERAS), "anchors": getattr(mod, "ANCHORS", []),
                     "values": getattr(mod, "VALUES", [])}
    return out
