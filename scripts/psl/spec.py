"""film.json: validation and the timeline resolve.

film.json is written by agents. Times inside a scene are seconds from the scene start, or expressions that follow
the narration so nothing has to be retimed by hand after the voice is generated:

  1.5            seconds from the scene start
  "end"          scene end            "end-0.4"
  "v3"           start of voice line v3          "v3+0.2"
  "v3.end"       end of that line
  "v3@2 seconds" the moment the phrase "2 seconds" is spoken in v3 (estimated from its position in the line)

resolve() turns everything into numbers once voice durations are known and returns the resolved film plus the
timeline (scene starts, voice starts, captions, cues)."""
import copy
import re

from . import preset
from .captions import layout, parse
from .ease import EASES

FORMAT = "pixel-science-short/1"
TRANSITIONS = ("cut", "dither", "iris", "whip")
ANNOTATION_TYPES = ("label", "counter", "dim", "ring", "arrow", "tag", "scale_bar")
TAIL_S = 0.375                        # every scene renders this much extra so a transition has live frames
_EXPR = re.compile(r"^(?P<base>end|[A-Za-z_]\w*)(?P<edge>\.end)?(?:@(?P<phrase>[^+\-]+?))?\s*(?P<off>[+-]\s*\d+(?:\.\d+)?)?$")


class SpecError(ValueError):
    pass



LEAD_S = 0.1          # R20: a caption's number or keyword lands within -0.15/+0.25 s of its spoken word

def words(text):
    return re.findall(r"[A-Za-z0-9][A-Za-z0-9'’.,%°-]*", text)


def spoken_text(line):
    return line.get("say") or line["text"]


def validate(film, archetypes=None):
    """Structural check. Returns a list of problems (empty when the film is valid)."""
    errs = []
    p = preset()

    def need(cond, msg):
        if not cond:
            errs.append(msg)
    need(film.get("format") == FORMAT, f'format must be "{FORMAT}"')
    need(isinstance(film.get("title"), str) and film.get("title"), "title is required")
    need(isinstance(film.get("slug"), str) and re.fullmatch(r"[a-z0-9-]+", film.get("slug", "")), "slug: lowercase letters, digits, dashes")
    scenes = film.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return errs + ["scenes must be a non-empty list"]
    mood = film.get("audio", {}).get("mood", "wonder")
    need(mood in p["audio"]["moods"], f"audio.mood must be one of {p['audio']['moods']}")
    ids, vids = set(), set()
    for i, s in enumerate(scenes):
        sid = s.get("id", f"#{i}")
        need(isinstance(s.get("id"), str) and s["id"] not in ids, f"scene {sid}: id missing or repeated")
        ids.add(sid)
        if archetypes is not None:
            need(s.get("archetype") in archetypes, f"scene {sid}: unknown archetype '{s.get('archetype')}'; have {sorted(archetypes)}")
            mod = archetypes.get(s.get("archetype"))
            if mod is not None:
                bad = sorted(set(s.get("params", {})) - set(mod.PARAMS))
                need(not bad, f"scene {sid}: unknown params {bad}; {s['archetype']} takes {sorted(mod.PARAMS)}")
                cam = s.get("camera", {})
                need("setup" not in cam or cam["setup"] in mod.CAMERAS, f"scene {sid}: camera setup '{cam.get('setup')}' not in {sorted(mod.CAMERAS)}")
                for m in s.get("motion", []):
                    need(m.get("param") in mod.PARAMS and "(animatable)" in mod.PARAMS[m["param"]][1],
                         f"scene {sid}: motion param '{m.get('param')}' is not animatable in {s['archetype']}")
        need(s.get("transition", "cut") in TRANSITIONS, f"scene {sid}: transition must be one of {TRANSITIONS}")
        for m in s.get("motion", []):
            need(isinstance(m.get("keys"), list) and len(m["keys"]) >= 2, f"scene {sid}: motion '{m.get('param')}' needs 2 or more keys")
            for k in m.get("keys", []):
                need(len(k) < 3 or k[2] in EASES, f"scene {sid}: unknown ease '{k[2] if len(k) > 2 else ''}'")
        for mv in s.get("camera", {}).get("moves", []):
            need(mv.get("ease", "inout") in EASES, f"scene {sid}: unknown camera ease '{mv.get('ease')}'")
        for n in s.get("annotations", []):
            need(n.get("type", "label") in ANNOTATION_TYPES, f"scene {sid}: annotation type '{n.get('type')}'")
            need("t" in n and len(n["t"]) == 2, f"scene {sid}: annotation needs t: [start, end]")
            if n.get("type", "label") in ("label", "counter"):
                need("anchor" in n or ("x" in n and "ax" in n), f"scene {sid}: label needs an anchor")
        voice = s.get("voice", [])
        need(voice or s.get("dur") or s.get("min_dur"), f"scene {sid}: needs voice lines or dur")
        for v in voice:
            vid = v.get("id")
            need(isinstance(vid, str) and re.fullmatch(r"v\d+[a-z]?", vid or "") and vid not in vids, f"scene {sid}: voice id '{vid}' must be v<number> and unique")
            vids.add(vid)
            need(isinstance(v.get("text"), str) and v["text"].strip(), f"voice {vid}: text is required")
            caps = v.get("captions") or ([{"text": v["caption"]}] if v.get("caption") else [])
            need(caps, f"voice {vid}: caption (or captions) is required so the film works on mute")
            for c in caps:
                try:
                    layout(c["text"], p["caption"])
                except (ValueError, KeyError) as e:
                    errs.append(f"voice {vid}: {e}")
                if "at" in c and isinstance(c["at"], str) and c["at"].lower() not in spoken_text(v).lower() and c["at"].lower() not in v["text"].lower():
                    errs.append(f"voice {vid}: caption anchor '{c['at']}' is not a phrase of the line")
    return errs


def phrase_fraction(line, phrase):
    """Where in the line (0..1 of its spoken length) a phrase starts; None if it is not there."""
    for text in (spoken_text(line), line["text"]):
        i = text.lower().find(phrase.strip().lower())
        if i >= 0:
            return i / max(1, len(text))
    return None


def number_tokens(text):
    """Numbers as written: '27.3', '1,000', '4.9'. Commas are dropped."""
    return [t.replace(",", "") for t in re.findall(r"\d[\d,]*(?:\.\d+)?", text)]


def signed_number_tokens(text):
    """Like number_tokens, but a minus sign written straight before a number stays on it ('-5 C' -> '-5'); a dash
    between two numbers ('2-4 MM') is a range, not a sign. Used where a number is looked up in the facts, so '-5'
    needs a fact that displays '-5' and cannot pass on a fact that displays '5'."""
    return [t.replace(",", "").replace("−", "-")
            for t in re.findall(r"(?<![\w.])[-−]?\d[\d,]*(?:\.\d+)?|(?<=[\w.])\d[\d,]*(?:\.\d+)?", text)]


def resolve(film, voice=None, fps=24, wpm=165.0):
    """-> (resolved film, timeline). voice: {id: {"dur": s, "lead": s, "trail": s}} from the TTS step; lines without
    an entry get an estimate from their word count (drafts)."""
    p = preset()
    voice = voice or {}
    out = copy.deepcopy(film)
    tl = {"fps": fps, "scenes": [], "voice": [], "captions": [], "cues": [], "estimated_voice": []}
    t_film = 0.0
    prev_caption = None
    for s in out["scenes"]:
        lines = s.get("voice", [])
        t = float(s.get("lead", 0.2))
        marks = {}
        for v in lines:
            info = voice.get(v["id"])
            if info is None:
                info = {"dur": max(0.6, len(words(spoken_text(v))) * 60.0 / wpm), "lead": 0.0, "trail": 0.0}
                tl["estimated_voice"].append(v["id"])
            t += float(v.get("gap", 0.14 if marks else 0.0))
            t += float((v.get("delivery") or {}).get("pause_before", 0.0))     # kit_version 3: a pause before a reveal
            a, b = t + info.get("lead", 0.0), t + info["dur"] - info.get("trail", 0.0)
            marks[v["id"]] = (t, t + info["dur"], a, b, v)
            tl["voice"].append({"id": v["id"], "scene": s["id"], "t": round(t_film + t, 4), "dur": round(info["dur"], 4),
                                "speech": [round(t_film + a, 4), round(t_film + b, 4)], "text": v["text"]})
            t += info["dur"]
        dur = max(float(s.get("min_dur", 0)), t + float(s.get("pad", 0.3))) if lines else float(s.get("dur") or s.get("min_dur"))
        if s.get("dur") and lines:
            dur = max(dur, float(s["dur"]))
        dur = round(dur * fps) / fps
        s["dur"] = dur

        def when(expr):
            if isinstance(expr, (int, float)):
                return float(expr)
            if isinstance(expr, str) and expr.endswith("%"):
                return dur * float(expr[:-1]) / 100
            m = _EXPR.match(str(expr).strip())
            if not m:
                raise SpecError(f"scene {s['id']}: cannot read time '{expr}'")
            off = float(m.group("off").replace(" ", "")) if m.group("off") else 0.0
            base = m.group("base")
            if base == "end":
                return dur + off
            if base not in marks:
                raise SpecError(f"scene {s['id']}: time '{expr}' names voice line '{base}', which is not in this scene")
            t0, t1, a, b, v = marks[base]
            if m.group("phrase"):
                f = phrase_fraction(v, m.group("phrase"))
                if f is None:
                    raise SpecError(f"scene {s['id']}: phrase '{m.group('phrase')}' is not in line {base}")
                return a + (b - a) * f + off
            return (t1 if m.group("edge") else t0) + off

        for n in s.get("annotations", []):
            n["t"] = [round(max(0.0, when(n["t"][0])), 3), round(min(dur, when(n["t"][1])), 3)]
            if n["t"][1] <= n["t"][0]:
                raise SpecError(f"scene {s['id']}: annotation '{n.get('text', n.get('value'))}' ends before it starts")
        for m in s.get("motion", []):
            m["keys"] = [[round(when(k[0]), 3)] + list(k[1:]) for k in m["keys"]]
        for mv in s.get("camera", {}).get("moves", []):
            mv["t0"], mv["t1"] = round(when(mv["t0"]), 3), round(when(mv["t1"]), 3)
        for sh in s.get("camera", {}).get("shake", []):
            sh["t"] = round(when(sh["t"]), 3)
        for fx in s.get("sfx", []):
            fx["t"] = round(when(fx["t"]), 3)
        if isinstance(s.get("exaggeration"), dict) and "t" in s["exaggeration"]:   # kit 3.1: when the exaggerated object shows
            s["exaggeration"]["t"] = [round(max(0.0, when(s["exaggeration"]["t"][0])), 3), round(min(dur, when(s["exaggeration"]["t"][1])), 3)]
        if isinstance(s.get("zoom_macro"), dict) and "t" in s["zoom_macro"]:
            s["zoom_macro"]["t"] = [round(when(v), 3) for v in s["zoom_macro"]["t"]]

        # captions: one block at a time; a caption that carries a number appears when the number is spoken
        caps = []
        for v in lines:
            t0, t1, a, b, _ = marks[v["id"]]
            items = v.get("captions") or [{"text": v["caption"]}]
            for c in items:
                start = t0
                if "at" in c:
                    start = when(c["at"]) if not isinstance(c["at"], str) or _is_expr(c["at"], marks) else \
                        a + (b - a) * (phrase_fraction(v, c["at"]) or 0.0) - LEAD_S
                hi_nums = [n for w, hi in parse(c["text"]) if hi for n in number_tokens(w)]
                spoken = []
                for num in hi_nums:
                    ts = _measured_number(voice.get(v["id"]), num, t0)
                    f = _number_fraction(v, num)
                    if ts is not None:
                        spoken.append((num, ts))
                    elif f is not None:
                        spoken.append((num, a + (b - a) * f))
                j = items.index(c)
                if j > 0 and "at" not in c:                  # a later part arrives with its number, or evenly spaced
                    start = spoken[0][1] - LEAD_S if spoken else t0 + (t1 - t0) * j / len(items)
                if spoken and spoken[0][1] - start > LEAD_S:
                    start = spoken[0][1] - LEAD_S            # R20: the number lands 0.1 s before it is said
                start = max(start, 0.0 if not caps else caps[-1]["t"] + 0.8)
                reveal = start                               # no blank placeholders: a caption is never shown partly
                caps.append({"t": start, "reveal": reveal, "text": c["text"], "voice": v["id"], "line_end": t1})
                for num, ts in spoken:
                    tl["cues"].append({"number": num, "voice": v["id"], "scene": s["id"], "kind": "caption",
                                       "spoken_t": round(t_film + ts, 3), "shown_t": round(t_film + reveal, 3)})
        for i, c in enumerate(caps):
            end = caps[i + 1]["t"] if i + 1 < len(caps) else min(dur, c["line_end"] + 0.6)
            tl["captions"].append({"scene": s["id"], "t": round(t_film + c["t"], 3), "end": round(t_film + end, 3),
                                   "reveal_t": round(t_film + min(c["reveal"], end - 0.3), 3), "text": c["text"], "voice": c["voice"]})
        # cues for numbers shown by annotations that name the line they belong to: "cue": "v4@4.9"
        for n in s.get("annotations", []):
            if "cue" in n:
                ts = when(n["cue"])
                tl["cues"].append({"number": n.get("text") or n.get("value"), "voice": str(n["cue"]).split("@")[0], "scene": s["id"],
                                   "kind": "annotation", "spoken_t": round(t_film + ts, 3), "shown_t": round(t_film + n["t"][0], 3)})
        tl["scenes"].append({"id": s["id"], "t": round(t_film, 4), "dur": dur, "frames": int(round(dur * fps)),
                             "transition": s.get("transition", "cut"), "archetype": s["archetype"]})
        t_film += dur
    fill_caption_gaps(out, tl, t_film)
    tl["duration"] = round(t_film, 4)
    tl["frames"] = int(round(t_film * fps))
    out["duration"] = tl["duration"]
    return out, tl


def fill_caption_gaps(film, tl, duration):
    """Captions run on until the next one starts, and the last one to the end, so the caption band is never empty.
    On when the film shows captions from frame 0 (caption.from_zero) unless caption.fill_gaps is false. Start times,
    and so every number cue, are unchanged."""
    cf = film.get("caption") or {}
    if not cf.get("fill_gaps", cf.get("from_zero", False)):
        return
    caps = tl["captions"]
    for a, b in zip(caps, caps[1:]):
        if b["t"] > a["end"]:
            a["end"] = b["t"]
    if caps and caps[-1]["end"] < duration:
        caps[-1]["end"] = round(duration, 3)


def _is_expr(text, marks):
    m = _EXPR.match(text.strip())
    return bool(m) and (m.group("base") == "end" or m.group("base") in marks)


def _measured_number(info, num, t0):
    """Scene time at which `num` starts in the measured words of a line (forced alignment), or None."""
    for w, rel in (info or {}).get("aligned") or []:
        if re.sub(r"[^\d.]", "", str(w)).strip(".") == num.replace(",", ""):
            return t0 + float(rel)
    return None


def _number_fraction(line, num):
    text = line["text"]
    for m in re.finditer(r"\d[\d,]*(?:\.\d+)?", text):
        if m.group(0).replace(",", "") == num:
            return m.start() / max(1, len(text))
    return None


def scene_render_spec(scene):
    """The part of a resolved scene that decides its pixels (the cache key hashes this). Voice text, captions and
    sound effects are left out: they are composited or mixed later and never force a re-render."""
    keep = ("id", "archetype", "params", "camera", "motion", "annotations", "grade", "dur", "seed")
    return {k: scene[k] for k in keep if k in scene}
