"""Plan check (GRAPHICS_QA_RULES R21): neighbouring scenes must contrast before anything is rendered.

Each scene is described on four axes: location (backdrop), shot scale (wide, medium, close, macro), dominant hue and
camera move. A scene may state them in film.json as "plan": {"location": ..., "scale": ..., "hue": ..., "move": ...};
missing ones are derived: location = archetype plus its mode or body param, move = camera setup, hue = the scene's or
film's palette name, scale = "?" (unknown never counts as a match). Two neighbours that match on more than two axes fail."""
AXES = ("location", "scale", "hue", "move")


def describe(scene, film):
    p = dict(scene.get("plan") or {})
    prm = scene.get("params", {})
    loc = scene["archetype"] + ("/" + str(prm.get("mode") or prm.get("body") or prm.get("view")) if
                                (prm.get("mode") or prm.get("body") or prm.get("view")) else "")
    p.setdefault("location", loc)
    p.setdefault("move", (scene.get("camera") or {}).get("setup", "default"))
    p.setdefault("hue", prm.get("palette") or film.get("palette") or "?")
    p.setdefault("scale", "?")
    return {k: str(p[k]) for k in AXES}


def check(film):
    """-> (problems, rows). rows: (scene a, scene b, matching axes)."""
    sc = film.get("scenes", [])
    probs, rows = [], []
    for a, b in zip(sc, sc[1:]):
        da, db = describe(a, film), describe(b, film)
        same = [k for k in AXES if da[k] == db[k] and da[k] != "?"]
        rows.append((a.get("id"), b.get("id"), same))
        if len(same) > 2:
            probs.append(f"{a.get('id')} -> {b.get('id')}: same {', '.join(same)} (R21: neighbours differ in at least two)")
    return probs, rows
