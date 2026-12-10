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


LOCAL = {}            # archetype NAME -> (archetype file, {helper file: names used}) for film-local archetypes


def _helper_parts(path):
    """Top-level parts of a helper module: ({name: (source, names it uses)}, module-level source that is not a def)."""
    import ast
    src = Path(path).read_text(encoding="utf-8").replace("\r\n", "\n")
    tree = ast.parse(src)
    defs, rest = {}, []
    for node in tree.body:
        seg = ast.get_source_segment(src, node) or ""
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            used = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
            defs[node.name] = (seg, used)
        elif not (isinstance(node, ast.Expr) and isinstance(getattr(node, "value", None), ast.Constant)):
            rest.append(seg)                       # constants and imports (the module docstring is left out)
    return defs, "\n".join(rest)


def local_deps(path, film_dir):
    """Film-local helper modules (film_dir/local_*.py) an archetype file uses, with the names it takes from each:
    -> {helper path: set of top-level names, or None for every name}. `import local_x as A` with `A.f` gives {f};
    `from local_x import f` gives {f}; `from local_x import *` gives None."""
    import ast
    film_dir = Path(film_dir)
    tree = ast.parse(Path(path).read_text(encoding="utf-8"))
    alias, out = {}, {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for n in node.names:
                f = film_dir / f"{n.name}.py"
                if n.name.startswith("local_") and f.exists():
                    alias[n.asname or n.name] = f
                    out.setdefault(f, set())
        elif isinstance(node, ast.ImportFrom) and (node.module or "").startswith("local_"):
            f = film_dir / f"{node.module}.py"
            if f.exists():
                if any(n.name == "*" for n in node.names):
                    out[f] = None
                elif out.setdefault(f, set()) is not None:
                    out[f] |= {n.name for n in node.names}
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id in alias:
            f = alias[node.value.id]
            if out.get(f) is not None:
                out[f].add(node.attr)
    return out


def local_key(name):
    """Hash material of a film-local archetype: its own file plus only the helper functions and classes it uses
    (followed through the helper's own calls) and the helper's module-level constants. Editing one helper function
    re-renders only the scenes whose archetype reaches it (wheel-speed re-rendered all ten scenes on every topic-art
    edit: 11 of 51 builds were full re-renders)."""
    import hashlib
    arch, deps = LOCAL[name]
    h = hashlib.sha1(Path(arch).read_bytes().replace(b"\r\n", b"\n"))
    for f, names in sorted(deps.items(), key=lambda kv: str(kv[0])):
        defs, rest = _helper_parts(f)
        want = set(defs) if names is None else {n for n in names if n in defs}
        todo = list(want)
        while todo:
            for u in defs[todo.pop()][1]:
                if u in defs and u not in want:
                    want.add(u)
                    todo.append(u)
        h.update(Path(f).name.encode() + rest.encode())
        for n in sorted(want):
            h.update(n.encode() + defs[n][0].encode())
    return h.hexdigest()


def load_local(film_dir):
    """Register a film's own archetypes from <film_dir>/local_archetypes/*.py (modules with NAME and build) and put the
    film folder on sys.path for their local_*.py helpers. Idempotent. -> names registered. Replaces the per-film
    local_psci.py wrapper (proposal psci_local_archetypes, wheel-speed and icefire-v2)."""
    import importlib.util
    film_dir = Path(film_dir).resolve()
    folder = film_dir / "local_archetypes"
    if not folder.is_dir():
        return []
    if str(film_dir) not in sys.path:
        sys.path.insert(0, str(film_dir))
    reg = load()
    names = []
    for f in sorted(folder.glob("*.py")):
        if f.name.startswith("_"):
            continue
        key = f"archetypes.{f.stem}"
        mod = sys.modules.get(key)
        if mod is None or Path(getattr(mod, "__file__", "")).resolve() != f.resolve():
            spec = importlib.util.spec_from_file_location(key, f)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[key] = mod
            spec.loader.exec_module(mod)
        if hasattr(mod, "NAME") and hasattr(mod, "build"):
            reg[mod.NAME] = mod
            LOCAL[mod.NAME] = (f, local_deps(f, film_dir))
            names.append(mod.NAME)
    return names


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
