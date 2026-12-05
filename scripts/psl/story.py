"""Story checks for kit_version 3: the angle block in facts.json, story.json (structure, package, questions, beats)
and the v3 fields of script.json (beat, show, turn, numbers with meaning, delivery). Older films never reach this code.

check_angle      facts.json "angle": object, wow fact, topic gate (3 of 4, and a payoff picture or an A/B)
check_story      story.json against formats/structures.json: beat order and windows, questions opened before closed
check_script_v3  lines bound to beats, picture jobs, number meanings, number budget, recipe runs, the hook, the end
check_timing     after the voice (or on the estimated timing): beat starts, payoff and wow placement, turn density,
                 curiosity debt (warning)
report           review/script_report.md: one row per line plus the flags

Each check returns (problems, warnings). Problems fail `psci.py check`; warnings are printed and logged."""
import json
import math
import re

from . import ROOT
from .spec import signed_number_tokens, spoken_text, words

HOOK_TYPES = ("statement", "question", "payoff_first", "myth", "stake")
TURNS = ("but", "so")
ENERGY = ("low", "mid", "high")
WINDOW_TOL = 0.05        # a planned story beat may stick out of its structure window by 5% of runtime
TIMING_TOL = 0.10        # a voiced beat may start 10% of runtime outside its window (lines are whole breaths)
PAYOFF_START = (0.60, 0.85)
WOW_START = (0.35, 0.65)
TURN_EVERY_S = 12.0
DEBT_S = 8.0             # curiosity debt: longest stretch with no open question
END_FREE_S = 3.0         # the last 3 s may close everything
HOOK_WORDS = 12
OBJECT_WITHIN = 8
POST_PAYOFF_WORDS = 8
LOG_ARCHETYPES = ("bk_split_ab",)
LOG_RATIO = 50

# Imperative openers that make a line a procedure step ("Freeze ...", "Shave ..."), plus sequence words ("Then ...").
IMPERATIVES = set("""add aim apply attach blow boil break bring build carve check chill clamp clean close coat cool cover
cut dig dip drill drop dry fill fix fold freeze get glue grab grind hang heat hold insert keep lay let lift light load
make mark measure melt mix mount move open pack paint peel place plug point polish pour press pull pump push put
remove rest roll rotate rub sand saw scrape screw seal set shake shape shave shine slice slide soak spin spray
squeeze start stick stir stop strike swap take tape tie tilt trim try turn twist use wait warm wash weigh wet wipe
wrap""".split())
STOP = set("a an the of in on at to for with and or by from into is are this that it its your our".split())


def kit_version(film):
    try:
        return int(film.get("kit_version", 1) or 1)
    except (TypeError, ValueError):
        return 1


def is_v3(film):
    return kit_version(film) >= 3


def structures():
    return json.loads((ROOT / "formats" / "structures.json").read_text(encoding="utf-8"))["structures"]


def _fmt(fmt):
    if fmt is None:
        from . import film_format
        fmt = film_format()
    return fmt


# ---------------------------------------------------------------- angle (researcher)
def object_words(angle):
    """Words that count as naming the object: angle.object_words when given, else the content words of angle.object."""
    ws = angle.get("object_words") or [w for w in re.findall(r"[a-z0-9]+", str(angle.get("object", "")).lower())
                                       if len(w) > 2 and w not in STOP]
    return [w.lower() for w in ws]


def check_angle(facts):
    """facts.json "angle" for a v3 film -> (problems, warnings)."""
    errs, warns = [], []
    a = (facts or {}).get("angle")
    if not isinstance(a, dict):
        return ["facts.json needs an 'angle' block (object, belief, inversion, wow_fact, stake, payoff_picture, ab_pair, "
                "topic_gate): see references/roles/researcher.md"], warns
    for k in ("object", "wow_fact", "stake", "payoff_picture"):
        if not a.get(k):
            errs.append(f"angle.{k} is missing")
    for k in ("belief", "inversion", "ab_pair"):
        if k not in a:
            errs.append(f"angle.{k} is missing (write null when the topic has none)")
    ids = {f.get("id") for f in (facts or {}).get("facts", [])}
    if a.get("wow_fact") and a["wow_fact"] not in ids:
        errs.append(f"angle.wow_fact '{a['wow_fact']}' is not a fact id")
    if a.get("belief") and not a.get("inversion"):
        errs.append("angle.belief is set but angle.inversion is null: say the true statement that contradicts it")
    g = a.get("topic_gate")
    keys = ("object", "inversion_or_scale", "ab_payoff", "stake")
    if not isinstance(g, dict) or any(k not in g for k in keys):
        errs.append(f"angle.topic_gate needs the four answers {list(keys)} as true or false")
    else:
        n = sum(bool(g[k]) for k in keys)
        if n < 3:
            errs.append(f"topic gate: {n} of 4 true (need 3); reframe the angle before anyone writes")
        if not (g["ab_payoff"] or a.get("payoff_picture")):
            errs.append("topic gate: the ending needs an A/B or a payoff picture that answers the question without words")
        if g["ab_payoff"] and not a.get("ab_pair"):
            errs.append("topic gate says ab_payoff but angle.ab_pair is null")
    if not object_words(a):
        errs.append("angle.object has no content word to look for in line 1 (add angle.object_words)")
    return errs, warns


# ---------------------------------------------------------------- story.json (story editor)
def _beats(story):
    return story.get("beats") or []


def beat_index(story):
    return {b.get("id"): i for i, b in enumerate(_beats(story))}


def main_question(story):
    qs = story.get("questions") or []
    for q in qs:
        if q.get("main"):
            return q
    return qs[0] if qs else None


def _struct_beat(story, b):
    st = structures().get(story.get("structure"), {})
    return next((x for x in st.get("beats", []) if x["role"] == b.get("role")), None)


def check_story(story, facts=None, fmt=None, ending=None):
    """story.json -> (problems, warnings). ending: film.json 'ending' when known (a loop needs a loop bridge)."""
    fmt = _fmt(fmt)
    errs, warns = [], []
    if not isinstance(story, dict):
        return ["story.json is missing: the story editor writes it before the script (references/roles/story_editor.md)"], warns
    st_all = structures()
    st = st_all.get(story.get("structure"))
    if st is None:
        return [f"story.structure '{story.get('structure')}' is not one of {sorted(st_all)}"], warns
    if story.get("format") and story["format"] != fmt["name"]:
        errs.append(f"story.format is '{story['format']}' but the film's format (brief.json) is '{fmt['name']}'")
    angle = (facts or {}).get("angle") or {}

    # package
    pk = story.get("package") or {}
    title = str(pk.get("title", ""))
    if not title:
        errs.append("package.title is missing")
    elif len(title.replace("#shorts", "").strip()) > 40:
        errs.append(f"package.title is {len(title)} characters; the feed cuts at about 40")
    ow = object_words(angle) if angle else []
    if title and ow and not any(re.search(r"\b" + re.escape(w), title[:35].lower()) for w in ow):
        errs.append(f"package.title: the object ({angle.get('object')}) is not in the first 35 characters")
    for k in ("frame0", "tease", "last_line"):
        if not pk.get(k):
            errs.append(f"package.{k} is missing" + (" (the partial result shown in the first 5 s)" if k == "tease" else ""))
    hooks = pk.get("hooks") or []
    types = {h.get("type") for h in hooks}
    if len(hooks) < 5 or len(types) < 3:
        errs.append(f"package.hooks: {len(hooks)} hooks of {len(types)} types; write at least 5 of at least 3 types")
    bad = sorted(t for t in types if t not in HOOK_TYPES)
    if bad:
        errs.append(f"package.hooks: unknown hook types {bad}; use {list(HOOK_TYPES)}")
    for i, h in enumerate(hooks):
        if not h.get("line"):
            errs.append(f"package.hooks[{i}] has no line")
        elif len(words(h["line"])) > HOOK_WORDS:
            errs.append(f"package.hooks[{i}] has {len(words(h['line']))} words (limit {HOOK_WORDS})")
    ch = pk.get("chosen_hook")
    if not isinstance(ch, int) or not 0 <= ch < len(hooks):
        errs.append("package.chosen_hook must index package.hooks")
    if len(pk.get("last_lines") or []) < 3:
        errs.append("package.last_lines: write at least 3 candidate last lines together with the hooks")
    if "loop_bridge" not in pk:
        errs.append("package.loop_bridge is missing (null for a hold ending)")
    elif ending == "loop" and not pk.get("loop_bridge"):
        errs.append("film ending is loop but package.loop_bridge is null: say how the last line or frame leads into frame 0")

    # beats against the structure
    beats = _beats(story)
    idx = beat_index(story)
    if len(idx) != len(beats) or None in idx:
        errs.append("every beat needs a unique id")
    roles = [b.get("role") for b in beats]
    sroles = [x["role"] for x in st["beats"]]
    unknown = [r for r in roles if r not in sroles]
    if unknown:
        errs.append(f"beats use roles {unknown} that structure '{story['structure']}' does not have ({sroles})")
    order = [sroles.index(r) for r in roles if r in sroles]
    if order != sorted(order):
        errs.append(f"beat roles are out of the structure's order: {roles} (structure: {sroles})")
    missing = [x["role"] for x in st["beats"] if not x.get("optional") and x["role"] not in roles]
    if missing:
        errs.append(f"structure '{story['structure']}' needs the beats {missing}")
    for b in beats:
        sb = _struct_beat(story, b)
        if sb is None:
            continue
        w = b.get("window")
        if not (isinstance(w, list) and len(w) == 2 and 0 <= w[0] < w[1] <= 1):
            errs.append(f"{b.get('id')}: window must be [start, end] fractions of runtime")
        elif w[0] < sb["window"][0] - WINDOW_TOL or w[1] > sb["window"][1] + WINDOW_TOL:
            errs.append(f"{b.get('id')} ({b['role']}): window {w} is outside the structure window {sb['window']} "
                        f"(tolerance {WINDOW_TOL})")
        if not b.get("job"):
            errs.append(f"{b.get('id')}: job is missing")
        if not b.get("picture"):
            errs.append(f"{b.get('id')}: picture is missing (what the viewer sees during this beat)")
        n = len(b.get("numbers") or [])
        if n > sb.get("max_numbers", 2):
            errs.append(f"{b.get('id')} ({b['role']}): {n} numbers; this beat may carry {sb.get('max_numbers')}")

    # wow and payoff
    wb, pb = story.get("wow_beat"), story.get("payoff_beat")
    if wb not in idx:
        errs.append("story.wow_beat must name a beat")
    else:
        b = beats[idx[wb]]
        sb = _struct_beat(story, b)
        if not (sb and sb.get("wow")):
            errs.append(f"wow_beat {wb} has role '{b.get('role')}'; the wow fact owns the structure's turn beat")
        if angle.get("wow_fact") and b.get("fact") != angle["wow_fact"]:
            errs.append(f"wow_beat {wb} must carry angle.wow_fact ('fact': '{angle['wow_fact']}')")
        w = b.get("window") or [0, 0]
        if not WOW_START[0] - WINDOW_TOL <= w[0] <= WOW_START[1]:
            errs.append(f"wow_beat {wb} starts at {w[0]:.0%} of runtime; the turn belongs at 35 to 65%")
    if pb not in idx:
        errs.append("story.payoff_beat must name a beat")
    else:
        b = beats[idx[pb]]
        sb = _struct_beat(story, b)
        if not (sb and sb.get("payoff")):
            errs.append(f"payoff_beat {pb} has role '{b.get('role')}'; the payoff is the structure's payoff beat")
        w = b.get("window") or [0, 0]
        if w[0] < PAYOFF_START[0]:
            errs.append(f"payoff_beat {pb} starts at {w[0]:.0%}: the full proof comes no earlier than 60% of runtime")

    # questions
    qs = story.get("questions") or []
    lo, hi = fmt.get("questions", [1, 9])
    if not lo <= len(qs) <= hi:
        errs.append(f"{len(qs)} questions; the {fmt['name']} format plans {lo} to {hi}")
    mq = main_question(story)
    for q in qs:
        qid = q.get("id")
        if not q.get("text"):
            errs.append(f"question {qid}: text is missing (the question in the viewer's head)")
        ob, cb = q.get("opened_by"), q.get("closed_by")
        if ob not in idx:
            errs.append(f"question {qid}: opened_by '{ob}' is not a beat")
            continue
        if q is mq:
            if cb != pb:
                errs.append(f"main question {qid} must be closed by the payoff beat {pb} (it is closed by {cb})")
        elif cb is None:
            errs.append(f"question {qid} is never closed; every question except the main one is answered before the end")
        if cb is not None and cb not in idx:
            errs.append(f"question {qid}: closed_by '{cb}' is not a beat")
        elif cb is not None and idx[cb] <= idx[ob]:
            errs.append(f"question {qid} is closed by {cb} before or where it is opened ({ob})")
    for b in beats:
        for qid in b.get("opens") or []:
            if not any(q.get("id") == qid and q.get("opened_by") == b.get("id") for q in qs):
                errs.append(f"{b.get('id')} says it opens {qid}, but no question {qid} is opened_by {b.get('id')}")
        for qid in b.get("closes") or []:
            if not any(q.get("id") == qid and q.get("closed_by") == b.get("id") for q in qs):
                errs.append(f"{b.get('id')} says it closes {qid}, but no question {qid} is closed_by {b.get('id')}")
    return errs, warns


# ---------------------------------------------------------------- script v3 (writer)
def voice_lines(film):
    return [v for s in film.get("scenes", []) for v in s.get("voice", [])]


def is_procedural(text):
    """A procedure step: starts with a sequence word ('Then', 'Next') or an imperative verb ('Freeze boiled water').
    A noun use ('Light slows down') is told apart by a verb in -s right after it."""
    t = text.strip().lower()
    ws = re.findall(r"[a-z']+", t)
    if ws and (ws[0] in ("then", "next", "finally", "step") or " ".join(ws[:2]) in ("after that", "first you")
               or (ws[0] == "first" and t.startswith("first,"))):
        return True
    if not ws or ws[0] not in IMPERATIVES:
        return False
    if len(ws) > 1 and ws[1].endswith("s") and not ws[1].endswith("ss") and len(ws[1]) > 3:
        return False
    return True


def _line_numbers(v):
    """Number strings spoken or captioned by a line."""
    texts = [v["text"]] + [c["text"] for c in v.get("captions") or ([{"text": v["caption"]}] if v.get("caption") else [])]
    return [n for t in texts for n in signed_number_tokens(t)]


def headline_numbers(lines):
    """Distinct number strings spoken or captioned (chips and axes do not count)."""
    seen = []
    for v in lines:
        for n in _line_numbers(v):
            if n not in seen:
                seen.append(n)
    return seen


def derive_beats(story, lines):
    """The v2 'beats' block for old consumers, from story.json: open loops are the first lines of beats that open a
    question, the surprise is the first line of the wow beat, the loop-back is the last line."""
    first = {}
    for v in lines:
        first.setdefault(v.get("beat"), v["id"])
    opens = [first[b["id"]] for b in _beats(story) if b.get("opens") and b["id"] in first]
    return {"open_loops": opens, "surprise": first.get(story.get("wow_beat"), ""), "loop_back": lines[-1]["id"] if lines else ""}


def check_script_v3(film, story, facts=None, fmt=None):
    """The v3 fields of the script -> (problems, warnings). Runs inside `psci.py check` for kit_version >= 3."""
    fmt = _fmt(fmt)
    errs, warns = [], []
    lines = voice_lines(film)
    if not lines:
        return ["the film has no voice lines"], warns
    if not isinstance(story, dict):
        return ["story.json is missing; the script binds every line to a story beat"], warns
    idx = beat_index(story)
    beats = _beats(story)
    by_fact = {f.get("id"): f for f in (facts or {}).get("facts", [])}
    angle = (facts or {}).get("angle") or {}

    # per line
    prev_show, prev_beat = None, -1
    for v in lines:
        vid = v["id"]
        b = v.get("beat")
        if b not in idx:
            errs.append(f"{vid}: beat '{b}' is not a story beat")
        else:
            if idx[b] < prev_beat:
                errs.append(f"{vid}: beat {b} comes before the previous line's beat; lines follow the beat sheet")
            prev_beat = max(prev_beat, idx[b])
        show = str(v.get("show") or "").strip()
        if not show:
            errs.append(f"{vid}: show is missing (what the viewer sees that proves this line)")
        elif prev_show and show.lower() == prev_show.lower():
            warns.append(f"{vid}: show repeats the previous line's picture without change")
        prev_show = show or prev_show
        if v.get("turn") not in (None, "", *TURNS):
            errs.append(f"{vid}: turn must be 'but', 'so' or null")
        decl = []
        for n in v.get("numbers") or []:
            fid = n.get("fact")
            if not n.get("text"):
                errs.append(f"{vid}: a numbers entry has no text")
                continue
            if not fid:
                errs.append(f"{vid}: number {n['text']} has no fact")
            elif fid not in by_fact:
                errs.append(f"{vid}: number {n['text']} names unknown fact {fid}")
            else:
                disp = {str(d).replace(",", "") for d in by_fact[fid].get("display", [])}
                toks = signed_number_tokens(n["text"])
                if not any(n["text"] == d or t in {x for d2 in disp for x in signed_number_tokens(d2)} for d in disp for t in toks):
                    errs.append(f"{vid}: number {n['text']} is not one of fact {fid}'s display forms {sorted(disp)}")
            if not str(n.get("means") or "").strip():
                errs.append(f"{vid}: number {n['text']} has no 'means' (the comparison or consequence that gives it meaning)")
            decl += signed_number_tokens(n["text"])
        for num in dict.fromkeys(_line_numbers(v)):
            if num not in decl:
                errs.append(f"{vid}: number {num} is spoken or captioned without a numbers entry (fact and means)")
        d = v.get("delivery")
        if d is not None:
            if not isinstance(d, dict):
                errs.append(f"{vid}: delivery must be an object")
            else:
                if d.get("energy") not in (None, *ENERGY):
                    errs.append(f"{vid}: delivery.energy must be one of {ENERGY}")
                pb = d.get("pause_before", 0)
                if not isinstance(pb, (int, float)) or not 0 <= pb <= 1.0:
                    errs.append(f"{vid}: delivery.pause_before must be 0 to 1.0 s")
                if d.get("stress") and d["stress"].lower() not in v["text"].lower():
                    errs.append(f"{vid}: delivery.stress '{d['stress']}' is not a word of the line")

    # every beat is voiced (a beat marked silent is picture only)
    voiced = {v.get("beat") for v in lines}
    for b in beats:
        if b.get("id") not in voiced and not b.get("silent"):
            errs.append(f"{b.get('id')} ({b.get('role')}) has no line; give it one or mark it \"silent\": true")

    # recipe runs
    for a, b in zip(lines, lines[1:]):
        if a.get("beat") == b.get("beat") and is_procedural(a["text"]) and is_procedural(b["text"]):
            errs.append(f"{a['id']} and {b['id']} are both procedure steps in beat {a.get('beat')} (a recipe run): "
                        "turn one into a 'but' or a 'so', or cut it")

    # number budget
    heads = headline_numbers(lines)
    cap = fmt.get("headline_numbers", 6)
    if len(heads) > cap:
        errs.append(f"{len(heads)} headline numbers ({', '.join(heads)}); the {fmt['name']} format allows {cap}")

    # hook
    first = lines[0]
    hw = words(first["text"])
    if len(hw) > HOOK_WORDS:
        errs.append(f"the hook (line 1) has {len(hw)} words; it must fit in about 3 seconds: {HOOK_WORDS} or fewer")
    ow = object_words(angle)
    if ow and not any(any(w.lower().strip(".,?!'").startswith(o) for o in ow) for w in hw[:OBJECT_WITHIN]):
        errs.append(f"the hook does not name the object ({angle.get('object')}) in its first {OBJECT_WITHIN} words")
    pk = story.get("package") or {}
    hooks = pk.get("hooks") or []
    ch = pk.get("chosen_hook")
    if isinstance(ch, int) and 0 <= ch < len(hooks):
        if hooks[ch].get("type") not in HOOK_TYPES:
            errs.append(f"the chosen hook's type '{hooks[ch].get('type')}' is not one of {HOOK_TYPES}")
        if hooks[ch].get("line", "").strip() != first["text"].strip():
            warns.append("line 1 differs from the chosen hook in story.json; update the package or the line")
    if pk.get("last_line") and pk["last_line"].strip() != lines[-1]["text"].strip():
        warns.append("the last line differs from package.last_line in story.json")

    # after the payoff
    pb = story.get("payoff_beat")
    if pb in idx:
        after = [v for v in lines if v.get("beat") in idx and idx[v["beat"]] > idx[pb]]
        if len(after) > 1:
            errs.append(f"{len(after)} lines after the payoff beat ({', '.join(v['id'] for v in after)}); at most one, "
                        f"of {POST_PAYOFF_WORDS} words or fewer")
        for v in after[:1]:
            if len(words(spoken_text(v))) > POST_PAYOFF_WORDS:
                errs.append(f"{v['id']} after the payoff has {len(words(spoken_text(v)))} words (limit {POST_PAYOFF_WORDS})")
        if not any(v.get("beat") == pb for v in lines):
            errs.append(f"the payoff beat {pb} has no line")

    # legacy beats written by hand must still do their jobs
    hb = film.get("beats") if not film.get("_beats_derived") else None
    if hb:
        opening = {b["id"] for b in beats if b.get("opens")}
        beat_of = {v["id"]: v.get("beat") for v in lines}
        for vid in hb.get("open_loops", []):
            if beat_of.get(vid) not in opening:
                errs.append(f"open loop {vid} opens no question (its beat {beat_of.get(vid)} opens nothing in story.json)")
        s = hb.get("surprise")
        if s and beat_of.get(s) != story.get("wow_beat"):
            errs.append(f"surprise {s} is not in the wow beat {story.get('wow_beat')} (it does not carry angle.wow_fact)")

    # log axis on a big ratio (warning)
    for s in film.get("scenes", []):
        logged = s.get("archetype") in LOG_ARCHETYPES or "log" in json.dumps(s.get("params", {})).lower() or \
            any("LOG" in str(n.get("text", "")).upper() for n in s.get("annotations", []) + s.get("numbers", []))
        if not logged:
            continue
        for v in s.get("voice", []):
            for n in v.get("numbers") or []:
                f = by_fact.get(n.get("fact")) or {}
                if f.get("unit") == "ratio" and isinstance(f.get("value"), (int, float)) and f["value"] > LOG_RATIO:
                    warns.append(f"scene {s['id']}: {n['text']} (ratio {f['value']:g}) on a log axis shrinks the gap; "
                                 "a linear axis shows it")
    return errs, warns


# ---------------------------------------------------------------- timing (after the voice, or estimated)
def beat_spans(story, tl):
    """{beat id: (start, end)} from the timeline's voice lines and the beat each line carries."""
    beat_of = {v["id"]: v.get("beat") for v in tl.get("_lines", [])}
    spans = {}
    for x in tl["voice"]:
        b = x.get("beat") or beat_of.get(x["id"])
        if b is None:
            continue
        a, e = x["speech"]
        s0, s1, _ = spans.get(b, (a, e, a))
        spans[b] = (min(s0, a), max(s1, e), a)       # (start, end, start of the beat's last line)
    return spans


def open_intervals(story, spans, duration):
    """[(qid, t_open, t_close)]: a question is open from the start of its opening beat until the answer lands, at the
    start of the closing beat's last line; a question never closed stays open to the end."""
    out = []
    for q in story.get("questions") or []:
        ob, cb = q.get("opened_by"), q.get("closed_by")
        if ob not in spans:
            continue
        t0 = spans[ob][0]
        t1 = spans[cb][2] if cb in spans else duration
        out.append((q.get("id"), t0, t1))
    return out


def curiosity_gaps(intervals, duration, lead=1.0):
    """Stretches over DEBT_S with no open question, from `lead` s to END_FREE_S before the end."""
    end = duration - END_FREE_S
    cover = sorted((a, b) for _, a, b in intervals)
    gaps, t = [], lead
    for a, b in cover:
        if a > t and min(a, end) - t > DEBT_S:
            gaps.append((round(t, 1), round(min(a, end), 1)))
        t = max(t, b)
    if end - t > DEBT_S:
        gaps.append((round(t, 1), round(end, 1)))
    return gaps


def check_timing(film, story, tl, fmt=None):
    """Beat placement on real (or estimated) line times -> (problems, warnings)."""
    fmt = _fmt(fmt)
    errs, warns = [], []
    if not isinstance(story, dict):
        return errs, warns
    lines = voice_lines(film)
    tl = dict(tl, _lines=lines)
    dur = float(tl["duration"])
    spans = beat_spans(story, tl)
    idx = beat_index(story)
    first = tl["voice"][0]
    if first["speech"][0] > 1.0:
        errs.append(f"the hook starts at {first['speech'][0]:.1f} s; it must start in the first second")
    for b in _beats(story):
        sb = _struct_beat(story, b)
        if sb is None or b["id"] not in spans:
            continue
        f0 = spans[b["id"]][0] / dur
        if not sb["window"][0] - TIMING_TOL <= f0 <= sb["window"][1] + TIMING_TOL:
            errs.append(f"{b['id']} ({b['role']}) starts at {spans[b['id']][0]:.1f} s ({f0:.0%}); its window is "
                        f"{sb['window'][0]:.0%} to {sb['window'][1]:.0%}")
    pb, wb = story.get("payoff_beat"), story.get("wow_beat")
    if pb in spans:
        f0 = spans[pb][0] / dur
        if not PAYOFF_START[0] <= f0 <= PAYOFF_START[1]:
            when = "too early" if f0 < PAYOFF_START[0] else "too late"
            errs.append(f"the main question is answered {when}: the payoff beat {pb} starts at {spans[pb][0]:.1f} s "
                        f"({f0:.0%} of {dur:.0f} s); it belongs at 60 to 85%")
    if wb in spans:
        f0 = spans[wb][0] / dur
        if not WOW_START[0] <= f0 <= WOW_START[1]:
            errs.append(f"the wow beat {wb} starts at {spans[wb][0]:.1f} s ({f0:.0%}); the turn belongs at 35 to 65%")
    from . import preset
    win = preset()["duration_s"]
    if not win["min"] <= dur <= win["max"]:
        warns.append(f"runtime {dur:.1f} s is outside the {fmt['name']} window {win['min']} to {win['max']} s "
                     "(the build fits it only within a small reach; trim or add words)")
    turns = sum(1 for v in lines if v.get("turn") in TURNS)
    need = max(1, math.floor(dur / TURN_EVERY_S))
    if turns < need:
        errs.append(f"{turns} turn lines ('but' or 'so') in {dur:.0f} s; need {need} (one per {TURN_EVERY_S:.0f} s)")
    for a, b in curiosity_gaps(open_intervals(story, spans, dur), dur):
        warns.append(f"curiosity debt: no open question from {a} to {b} s ({b - a:.1f} s, limit {DEBT_S:.0f})")
    return errs, warns


# ---------------------------------------------------------------- report
# Weight of the cold viewer in script-report, set by the calibration against channel data
# (docs/coldviewer_calibration.md, 2026-12-05, n = 12). Job H (hook, stay rate): test Spearman 0.92 on 4 films, but a
# frame-0 subject size baseline did as well, so hook verdicts are warnings. Job B (drop location, swipe before half):
# under 0.3 and below a constant guess, so body verdicts are advisory notes only.
COLD_HOOK = "warning"
COLD_BODY = "advisory"
FEED_STAY_WARN = 40          # feed forecast stay_pct under this (cold viewer's own scale) is a warning
FRAME0_SUBJECT_PX = 80       # frame-0 subject height (subject_visibility, scene 1) under this is a warning


def _review_flags(review, story=None):
    """story_review.json (the cold viewer) -> (hard flags, warnings, advisory notes).

    Hard: missing passes, a stale package test, a predicted wow fact (process checks, not calibrated predictions).
    Warning (Job H): the title answers the hook's question, the feed forecast says the hook fails or the stay rate is low.
    Advisory (Job B): the second the viewer would swipe, the predicted biggest drop."""
    flags, warns, notes = [], [], []
    if not review:
        return ["cold read not run: story_review.json is missing (references/roles/cold_viewer.md)"], [], []
    pkg = review.get("package") or {}
    title = ((story or {}).get("package") or {}).get("title")
    stale = bool(pkg.get("title_tested")) and title is not None and pkg["title_tested"] != title
    if stale:
        flags.append(f"cold viewer tested the title '{pkg['title_tested']}', not '{title}': rerun the package test")
    elif pkg.get("title_answers_question") is True:
        warns.append("cold viewer: the title already answers the hook's question")
    pr = review.get("prediction") or {}
    if pr and pr.get("wow_predicted") is True:
        flags.append("cold viewer predicted the wow fact: the surprise fails")
    feed = review.get("feed") or {}
    if feed:
        if feed.get("hook_ok") is False:
            warns.append(f"cold viewer feed forecast: the hook would not stop the thumb ({feed.get('stay_reason', '')})")
        try:
            if float(feed.get("stay_pct")) < FEED_STAY_WARN:
                warns.append(f"cold viewer feed forecast: stay {float(feed['stay_pct']):.0f} (warning under "
                             f"{FEED_STAY_WARN}): {feed.get('stay_reason', '')}")
        except (TypeError, ValueError):
            pass
        drop = feed.get("biggest_drop") or {}
        if drop.get("second") is not None:
            notes.append(f"cold viewer expects the biggest drop at {drop['second']} s ({drop.get('line_id', '')}): "
                         f"{drop.get('reason', '')}")
    lp = review.get("loop") or {}
    if lp and lp.get("swipe_at") is not None and lp.get("swipe_at") != "none":
        try:
            if float(lp["swipe_at"]) < 0.5 * float(review.get("runtime_s", 1e9)):
                notes.append(f"cold viewer would swipe at {lp['swipe_at']} s: {lp.get('swipe_reason', '')}")
        except (TypeError, ValueError):
            pass
    if not pr:
        flags.append("cold read: prediction test missing")
    if not lp:
        flags.append("cold read: loop and mute test missing")
    if not feed:
        flags.append("cold read: feed forecast missing (pass 4)")
    return flags, warns, notes


def frame0_subject_warning(qc):
    """qc_report.json (after build --draft or build) -> a warning when the scene-1 subject is small, else None.
    Frame-0 subject size was the one simple feature that tracked the stay rate on both calibration sets."""
    import json
    import re
    det = (((qc or {}).get("gates") or {}).get("subject_visibility") or {}).get("detail", "")
    m = re.search(r"\('s1[a-z]?', [\d.]+, (\d+),", det if isinstance(det, str) else json.dumps(det))
    if m and int(m.group(1)) < FRAME0_SUBJECT_PX:
        return (f"frame-0 subject is {m.group(1)} px tall (warning under {FRAME0_SUBJECT_PX}): small frame-0 subjects "
                "went with low stay rates in the channel calibration; show the object larger in scene 1")
    return None


def report(film, story, facts, tl, fmt=None, estimated=False, review=None, extra=(), extra_warns=()):
    """-> (markdown, hard flags, warnings) for review/script_report.md."""
    fmt = _fmt(fmt)
    lines = voice_lines(film)
    e1, w1 = check_story(story, facts, fmt, film.get("ending"))
    e2, w2 = check_script_v3(film, story, facts, fmt)
    e3, w3 = check_timing(film, story, tl, fmt)
    e4, _ = check_angle(facts)
    rf, rw, notes = _review_flags(review, story)
    flags = list(extra) + e4 + e1 + e2 + e3 + rf
    warns = w1 + w2 + w3 + rw + list(extra_warns)
    dur = float(tl["duration"])
    spans = beat_spans(story, dict(tl, _lines=lines))
    ivals = open_intervals(story, spans, dur)
    at = {x["id"]: x for x in tl["voice"]}
    pb, wb = story.get("payoff_beat"), story.get("wow_beat")
    total = sum(len(words(spoken_text(v))) for v in lines)
    heads = headline_numbers(lines)
    out = [f"# Script report: {film.get('slug', '')}", "",
           f"Structure {story.get('structure')}, format {fmt['name']}, hook type "
           f"{((story.get('package') or {}).get('hooks') or [{}])[(story.get('package') or {}).get('chosen_hook') or 0].get('type')}, "
           f"{'estimated' if estimated else 'voiced'} timing.", "",
           "| measure | value |", "|---|---|",
           f"| runtime | {dur:.1f} s |", f"| spoken words | {total} (window {fmt['words'][0]} to {fmt['words'][1]}) |",
           f"| wow beat starts | {spans[wb][0]:.1f} s ({spans[wb][0] / dur:.0%})" + " |" if wb in spans else "| wow beat starts | not voiced |",
           f"| payoff beat starts | {spans[pb][0]:.1f} s ({spans[pb][0] / dur:.0%})" + " |" if pb in spans else "| payoff beat starts | not voiced |",
           f"| headline numbers | {len(heads)} of {fmt.get('headline_numbers')}: {', '.join(heads) or 'none'} |",
           f"| turn lines | {sum(1 for v in lines if v.get('turn') in TURNS)} |",
           f"| curiosity gaps over {DEBT_S:.0f} s | {curiosity_gaps(ivals, dur) or 'none'} |", "",
           "## Lines", "", "| line | t (s) | beat | words | turn | numbers | open questions | show |", "|---|---|---|---|---|---|---|---|"]
    for v in lines:
        x = at.get(v["id"], {"speech": [0, 0]})
        t = x["speech"][0]
        openq = [q for q, a, b in ivals if a <= t < b]
        nums = ", ".join(f"{n['text']} ({n.get('means', '')})" for n in v.get("numbers") or [])
        cell = lambda s: str(s).replace("|", "/")
        out.append(f"| {v['id']} | {t:.1f} | {v.get('beat', '')} | {len(words(spoken_text(v)))} | {v.get('turn') or ''} | "
                   f"{cell(nums)} | {', '.join(openq)} | {cell(v.get('show', ''))} |")
    out += ["", "## Hard flags", ""] + ([f"- {f}" for f in flags] or ["- none"])
    out += ["", "## Warnings", ""] + ([f"- {w}" for w in warns] or ["- none"])
    out += ["", "## Cold viewer, advisory (not calibrated to predict the body)", ""] + ([f"- {n}" for n in notes] or ["- none"])
    return "\n".join(out) + "\n", flags, warns
