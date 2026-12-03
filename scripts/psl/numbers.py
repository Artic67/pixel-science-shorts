"""Numbers gate (GRAPHICS_QA_RULES R19): every number on screen is declared with its fact ID and matches facts.json.

A scene declares its numbers in film.json:

    "numbers": [{"text": "VINEGAR: 20X STRONGER", "fact": "d2"}, {"text": "PH 3", "fact": "f5", "unit": "pH"}]

check(film, facts) compares each declared number with its fact: the number as written must equal the fact's value
or one of its listed display forms ("display": ["20X", "20"]); rounding is allowed only through a listed display
form. With "unit", it must equal the fact's unit. Every number found in the scene's annotations and captions must be
covered by a declaration of that scene (strict mode, on for films that set "numbers_gate": true or declare numbers).

audit(film, facts) is for films made before the gate: it finds every number in annotations and captions and reports
the ones that match no fact's value or display form."""
import re

NUM = re.compile(r"(?<![A-Z0-9])(\d[\d,]*(?:\.\d+)?)\s*([A-Z%°]{0,4})")


def tokens(text):
    """Number tokens in a caption or label: [(number string without commas, suffix)]."""
    t = (text or "").upper().replace("*", "")
    return [(m.group(1).replace(",", ""), m.group(2)) for m in NUM.finditer(t)]


def _forms(f):
    out = set()
    for d in f.get("display", []) or []:
        d = str(d).upper().replace(",", "").replace(" ", "")
        out.add(d)
        m = NUM.match(d)
        if m:
            out.add(m.group(1).replace(",", ""))
    if "value" in f and isinstance(f["value"], (int, float)):
        v = float(f["value"])
        out.add(f"{v:g}")
        if v == int(v):
            out.add(str(int(v)))
    return out


def _matches(num, suf, f):
    forms = _forms(f)
    return num in forms or (num + suf) in forms


def scene_texts(scene):
    """Every on-screen text the film spec gives a scene: annotation texts and caption texts of its voice lines."""
    out = [a.get("text", "") for a in scene.get("annotations", []) if a.get("text")]
    for v in scene.get("voice", []):
        if isinstance(v, dict):
            out += [c.get("text", "") for c in v.get("captions", []) if isinstance(c, dict)]
    return out


def check(film, facts):
    """-> list of problems (strict R19)."""
    by = {f["id"]: f for f in (facts or {}).get("facts", [])}
    probs = []
    for s in film.get("scenes", []):
        sid = s.get("id")
        declared = []
        for d in s.get("numbers", []):
            f = by.get(d.get("fact"))
            if f is None:
                probs.append(f"{sid}: '{d.get('text')}' names fact {d.get('fact')!r}, not in facts.json")
                continue
            for num, suf in tokens(d.get("text", "")):
                if not _matches(num, suf, f):
                    probs.append(f"{sid}: '{d.get('text')}' shows {num}{suf}, fact {f['id']} is {f.get('value')} "
                                 f"{f.get('unit', '')} (display {f.get('display', [])})")
                declared.append((num, suf))
            if d.get("unit") and str(d["unit"]).lower() != str(f.get("unit", "")).lower():
                probs.append(f"{sid}: '{d.get('text')}' unit {d['unit']} but fact {f['id']} unit is {f.get('unit')}")
        dn = {n for n, _ in declared}
        for txt in scene_texts(s):
            for num, suf in tokens(txt):
                if num not in dn:
                    probs.append(f"{sid}: number {num}{suf} in '{txt}' is not declared with a fact ID (scene numbers)")
    return probs


def audit(film, facts):
    """-> rows (scene, text, number, matching fact ids) for every number in annotations and captions."""
    fs = (facts or {}).get("facts", [])
    rows = []
    for s in film.get("scenes", []):
        for txt in scene_texts(s):
            for num, suf in tokens(txt):
                hits = [f["id"] for f in fs if _matches(num, suf, f)]
                rows.append((s.get("id"), txt, num + suf, hits))
    return rows


def strict(film):
    return bool(film.get("numbers_gate")) or any(s.get("numbers") for s in film.get("scenes", []))
