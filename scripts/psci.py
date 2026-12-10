#!/usr/bin/env python3
"""pixel-science-shorts command line. One call per pipeline step; a short summary on stdout, details in files.

  psci.py new <slug> --topic "<one line>" [--format standard|tight] [--mood wonder] [--length 55] [--into films]
  psci.py catalog [--archetype NAME]        scene archetypes, params, cameras, anchors (for the art director)
  psci.py check <film_dir>                  facts.json, film.json structure, script rules (nothing is rendered)
  psci.py story-check <film_dir>            kit_version 3: angle in facts.json and story.json (before the script exists)
  psci.py script-report <film_dir>          kit_version 3: review/script_report.md, one row per line plus the hard flags
  psci.py cold-read <film_dir>              kit_version 3: coldread/ inputs for the cold viewer (viewer-visible text only)
  psci.py tts <film_dir> [--engine openrouter|kokoro|auto]
  psci.py build <film_dir> [--draft]        check, voice, timeline, render changed scenes, audio, encode, gates, review pack
  psci.py diff <film_dir>                   scene-level changes since the last build (run before a revise build)
  psci.py review <film_dir> [--full|--dry-run]  stage 7 headless: changed scenes plus neighbours, meaning audit, flip votes
  psci.py scores <film_dir>                 merge review/checklist.json into the log; state, flips per item, fix-loop status
  psci.py reviewer-check                    can a headless reviewer start (PATH, sign-in, credits, file round trip)
  psci.py budget <film_dir>                 tokens per stage against the budget; usage <film_dir> --stage S --tokens N records one
  psci.py deliver <film_dir> [--accept-open "item, item" --accepted-by NAME]
                                            all gates and both reviews green: write out/film.mp4, sources.md, description.txt
  psci.py deliver <film_dir> --best-effort  same files plus out/DEFECTS.md when gates or reviews are not green (exit 0)
  psci.py status <film_dir>
  psci.py tts-install                       install the free local voice (Kokoro, about 340 MB)

--draft skips the voice (estimated timing, silent film) for a fast look at picture and pacing.
Exit code 1 when a check or gate fails. Runs under the kit's .venv when it exists (scripts/bootstrap.py makes it).
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def _reexec_in_venv():
    venv = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if venv.exists() and Path(sys.executable).resolve() != venv.resolve() and not os.environ.get("PSCI_NO_VENV"):
        env = dict(os.environ, PYTHONUTF8="1", PSCI_NO_VENV="1")
        sys.exit(subprocess.call([str(venv), str(Path(__file__).resolve())] + sys.argv[1:], env=env))
    if os.name == "nt" and not sys.flags.utf8_mode:
        sys.exit(subprocess.call([sys.executable, str(Path(__file__).resolve())] + sys.argv[1:], env=dict(os.environ, PYTHONUTF8="1")))


sys.path.insert(0, str(HERE))
sys.path.insert(0, str(ROOT))


def say(*a):
    print(*a, flush=True)


def load_film(d):
    from psl import read_json
    d = Path(d)
    if not (d / "film.json").exists():
        sys.exit(f"{d}/film.json not found")
    film = read_json(d / "film.json")
    sp = d / "script.json"
    if sp.exists():                       # scenes may name voice lines by id; the words live in script.json
        script = read_json(sp)
        lines = {v["id"]: v for v in script.get("lines", [])}
        for s in film.get("scenes", []):
            missing = [v for v in s.get("voice", []) if isinstance(v, str) and v not in lines]
            if missing:
                sys.exit(f"scene {s.get('id')}: voice ids {missing} are not in script.json")
            s["voice"] = [dict(lines[v]) if isinstance(v, str) else v for v in s.get("voice", [])]
        for k in ("title", "beats", "description", "structure", "format", "hook_type", "experiment", "kit_version"):
            if k in script and k not in film:
                film[k] = script[k]
        used = [v["id"] for s in film.get("scenes", []) for v in s.get("voice", [])]
        unused = [i for i in lines if i not in used]
        if unused and film.get("scenes"):
            sys.exit(f"script lines {unused} are not placed in any scene of film.json")
    from psl import story as S
    if S.is_v3(film) and (d / "story.json").exists():
        st = read_json(d / "story.json")
        for k in ("payoff_beat", "wow_beat", "structure"):           # the payoff_peak gate finds the payoff scene by beat
            film.setdefault(k, st.get(k))
        if "beats" not in film:
            film["beats"] = S.derive_beats(st, S.voice_lines(film))   # for v2 consumers
            film["_beats_derived"] = True
    return film, (read_json(d / "facts.json") if (d / "facts.json").exists() else None)


def load_story(d):
    """story.json of a kit_version 3 film, or None."""
    from psl import read_json
    p = Path(d) / "story.json"
    return read_json(p) if p.exists() else None


# ---------------- new ----------------
SCENE_STUB = '''"""Topic archetype stub for this film, built on the kit library v{v} (ASSETS.md, docs/ASSET_GALLERY.png).
Copy it to local_archetypes/bk_{slug}_<scene>.py, rename NAME, and draw only the topic asset; everything else comes
from the library (R18). Every number this scene shows is declared in film.json "numbers" with its fact ID (R19)."""
from psl import dataviz, depth, sprites, style

NAME = "bk_{slug}_scene"
DOC = "Topic scene stub: library backdrop, haze, occluder and ambient motion around one topic asset."
PARAMS = {{"palette": ("{palette}", "style palette")}}
CAMERAS = {{"push": [{{"f0": 0, "f1": 1, "from": {{"x": 0, "y": 6, "zoom": 1.0}}, "to": {{"x": 0, "y": -4, "zoom": 1.12}}, "ease": "inout"}}]}}
ANCHORS = ["subject"]
VALUES = []


def topic_asset(cv, t):
    """Draw the hero here (R9 spec first: silhouette, proportions, 3 colours, 2 landmarks, light direction)."""
    cv.ellipse(135, 300, 60, 60, "grey3")


def build(sc):
    pal = style.palette(sc.P("palette"))
    depth.setup(sc, haze=pal["haze"], subject_z=0.75)
    depth.plane(sc, "sky", 0.0, lambda cv, t: style.dither_gradient(cv, -48, 528, pal["sky"]), role="backdrop", haze=0)
    depth.plane(sc, "hero", 0.75, topic_asset, static=False, role="subject")
    depth.occluder(sc, kind="rock", corner="bl", avoid=[(75, 240, 195, 360)])
    depth.ambient(sc, "motes")
    sc.subject(lambda t: (75, 240, 195, 360), depth=0.75)
'''


def cmd_new(a):
    from psl import write_json
    d = Path(a.into) / a.slug
    if d.exists() and any(d.iterdir()):
        sys.exit(f"{d} already exists")
    d.mkdir(parents=True, exist_ok=True)
    from psl import preset as _preset
    fmts = _preset()["formats"]
    if a.format not in fmts:
        sys.exit(f"--format must be one of {sorted(fmts)}")
    length = a.length if a.length is not None else round(sum(fmts[a.format]["duration_s"].values()) / 2)
    from psl import budget as _budget
    b_total, b_shares = _budget.defaults(a.format)
    write_json(d / "brief.json", {"topic": a.topic, "mood": a.mood, "length_s": length, "slug": a.slug, "format": a.format,
                                  "experiment": a.experiment, "created": time.strftime("%Y-%m-%d %H:%M:%S"),
                                  "started_epoch": time.time(), "budget_tokens": b_total, "budget_shares": b_shares})
    for name in ("facts.json", "script.json", "film.json", "story.json"):
        shutil.copy(ROOT / "templates" / name, d / name)
    from psl import read_json, style
    fj = read_json(d / "film.json")
    fj.update({"slug": a.slug, "ending": a.ending, "palette": a.palette, "numbers_gate": True})
    write_json(d / "film.json", fj)
    for name, extra in (("script.json", {"format": a.format}), ("story.json", {"format": a.format})):
        doc = read_json(d / name)
        doc.update(extra)
        if a.experiment and name == "script.json":
            doc["experiment"] = a.experiment
        write_json(d / name, doc)
    (d / "proposals").mkdir(exist_ok=True)
    (d / "proposals" / "README.md").write_text(
        "# Library proposals (R18)\n\nFilm sessions never edit the kit library. Put each fix or improvement here as\n"
        "<name>.md with the patch and a frame that shows why; a consolidation session merges it.\n", encoding="utf-8")
    (d / "scene_stub.py").write_text(SCENE_STUB.format(slug=a.slug.replace("-", "_"), palette=a.palette, v=style.LIB_VERSION), encoding="utf-8")
    (d / "run_notes.md").write_text(f"# Run notes: {a.slug}\n\nTopic: {a.topic}\nFormat: {a.format}\n\n## Assumptions\n\n"
                                    "## Package candidates and cold-viewer ranking\n\n## Stage log\n\n", encoding="utf-8")
    say(f"film folder: {d} (kit_version {fj.get('kit_version')}, format {a.format})\n"
        "next: researcher writes facts.json with the angle block (references/roles/researcher.md)")


def cmd_catalog(a):
    import archetypes
    cat = archetypes.catalog()
    if a.archetype:
        say(json.dumps({a.archetype: cat[a.archetype]}, indent=1))
        return
    for name, c in cat.items():
        say(f"{name}: {c['doc']}")
        say(f"  cameras: {', '.join(c['cameras'])}")
        say(f"  anchors: {', '.join(c['anchors'])}   values: {', '.join(c['values']) or '-'}")
        say("  params: " + "; ".join(f"{k}={json.dumps(v['default'])}" for k, v in c["params"].items()))


# ---------------- check ----------------
def run_checks(film, facts, quiet=False, story=None):
    import archetypes
    from psl import checks, spec
    from psl import story as S
    problems, warnings = {}, []
    problems["film.json"] = spec.validate(film, archetypes.load())
    rows = []
    if facts is None:
        problems["facts.json"] = ["facts.json is missing: no film builds without sourced facts"]
    else:
        problems["facts.json"], rows = checks.check_facts(facts)
    stats = {}
    if not problems["film.json"]:
        problems["script"], stats = checks.check_script(film, facts)
        from psl import numbers, plan
        problems["plan (R21)"], _ = plan.check(film)
        if numbers.strict(film):
            problems["numbers (R19)"] = numbers.check(film, facts)
        from psl import honesty                 # kit 3.1: compared sizes and their exaggeration declaration
        fb = {f["id"]: f for f in (facts or {}).get("facts", [])}
        problems["exaggeration"] = [p for sc_ in film["scenes"] for p in honesty.scale_problems(sc_, fb)[0]
                                    if "needs drawn_px" not in p]
    if S.is_v3(film):                         # kit_version 3: angle, story.json and the v3 script fields
        problems["angle"], w = S.check_angle(facts)
        warnings += w
        problems["story"], w = S.check_story(story, facts, ending=film.get("ending"))
        warnings += w
        if not problems["film.json"] and film.get("scenes"):
            problems["script v3"], w = S.check_script_v3(film, story, facts)
            warnings += w
    n = sum(len(v) for v in problems.values())
    if not quiet or n:
        for k, v in problems.items():
            say(f"{k}: {'ok' if not v else str(len(v)) + ' problem(s)'}")
            for e in v[:25]:
                say(f"  - {e}")
        if stats:
            say(f"script: {stats['words']} spoken words in {stats['lines']} lines")
    for w in warnings:
        say(f"  warning: {w}")
    return n == 0, problems, rows, stats


def cmd_check(a):
    film, facts = load_film(a.film_dir)
    story = load_story(a.film_dir)
    ok, problems, *_ = run_checks(film, facts, story=story)
    if ok:                                    # pre-render caption/scale-bar lint, on the voice timing when it exists
        from psl import checks, read_json, spec
        vp = Path(a.film_dir) / "audio" / "voice" / "voice.json"
        reg = read_json(vp) if vp.exists() else None
        tl = None
        try:
            res, tl = spec.resolve(film, reg)
            lint = checks.caption_scale_prerender(res, tl)
        except Exception as e:                # a spec the build would refuse is reported by the build
            lint = []
            say(f"caption/scale lint skipped: {e}")
        say(f"caption/scale lint: {'ok' if not lint else str(len(lint)) + ' problem(s)'}" + ("" if reg else " (estimated timing)"))
        for e in lint[:10]:
            say(f"  - {e}")
        ok = not lint
        from psl import story as S
        if S.is_v3(film) and tl is not None:
            probs, warns = S.check_timing(film, story, tl)
            from psl import lookgates as LG
            durs = [x["frames"] / tl["fps"] for x in tl["scenes"]]
            by_id = {x["id"]: x for x in film["scenes"]}
            probs += LG.composition_runs([by_id[x["id"]] for x in tl["scenes"]], durs, hold_s=1.0 if film.get("ending") == "hold" else 0.0)
            say(f"story timing: {'ok' if not probs else str(len(probs)) + ' problem(s)'}" + ("" if reg else " (estimated timing)"))
            for e in probs:
                say(f"  - {e}")
            for w in warns:
                say(f"  warning: {w}")
            ok = ok and not probs
    sys.exit(0 if ok else 1)


def cmd_story_check(a):
    """Stage 1.5: the angle and story.json, before any script line exists."""
    from psl import story as S
    film, facts = load_film(a.film_dir)
    story = load_story(a.film_dir)
    probs, warns = S.check_angle(facts)
    say(f"angle: {'ok' if not probs else str(len(probs)) + ' problem(s)'}")
    for e in probs:
        say(f"  - {e}")
    p2, w2 = S.check_story(story, facts, ending=film.get("ending"))
    say(f"story: {'ok' if not p2 else str(len(p2)) + ' problem(s)'}")
    for e in p2:
        say(f"  - {e}")
    for w in warns + w2:
        say(f"  warning: {w}")
    sys.exit(0 if not (probs or p2) else 1)


def cmd_cold_read(a):
    """Write the cold viewer's inputs to <film>/coldread/: only what a viewer would see (title, frame 0 text, hooks,
    lines with captions and picture jobs). Pass 2 gets one file per beat, read in order; pass 3 the whole timed script."""
    from psl import read_json, spec
    d = Path(a.film_dir)
    story = load_story(d) or {}
    pk = story.get("package") or {}
    out = d / "coldread"
    (out / "pass2").mkdir(parents=True, exist_ok=True)

    def cap(v):
        caps = v.get("captions") or [{"text": v.get("caption", "")}]
        return " / ".join(c["text"].replace("*", "") for c in caps)

    def row(v):
        return f"  \"{v['text']}\"\n    caption: {cap(v)}\n    on screen: {v.get('show', '')}"

    hooks = "\n".join(f"  {i}. \"{h.get('line')}\"   caption: {str(h.get('caption', '')).replace('*', '')}"
                      for i, h in enumerate(pk.get("hooks") or []))
    (out / "pass1_package.txt").write_text(
        "COLD READ, PASS 1 (package test)\n\n"
        f"Title shown under the Short in the feed:\n  {pk.get('title', '')}\n\n"
        f"Frame 0 (what is on screen at 0.0 s):\n  {pk.get('frame0', '')}\n\n"
        f"Hook candidates (spoken line, then the caption):\n{hooks}\n", encoding="utf-8")
    sp = d / "script.json"
    if not sp.exists() or not read_json(sp).get("lines"):
        say(f"cold read: wrote {out / 'pass1_package.txt'} (no script yet)")
        return
    lines = read_json(sp)["lines"]
    groups = []
    for v in lines:
        if not groups or groups[-1][0] != v.get("beat"):
            groups.append((v.get("beat"), []))
        groups[-1][1].append(v)
    for old in (out / "pass2").glob("*.txt"):
        old.unlink()
    head = f"Title: {pk.get('title', '')}\nFrame 0: {pk.get('frame0', '')}\n\n"
    for i, (b, vs) in enumerate(groups, 1):
        body = "\n".join(row(v) for v in vs)
        (out / "pass2" / f"{i:02d}.txt").write_text((head if i == 1 else "") + f"PART {i} of {len(groups)}\n{body}\n",
                                                   encoding="utf-8")
    film = {"scenes": [{"id": "s", "archetype": "x", "voice": [dict(v) for v in lines]}]}
    _, tl = spec.resolve(film)
    at = {x["id"]: x["speech"][0] for x in tl["voice"]}
    parts = [f"PART {i}\n" + "\n".join(f"[{at[v['id']]:.1f} s] " + row(v).lstrip() for v in vs)
             for i, (b, vs) in enumerate(groups, 1)]
    film_d = read_json(d / "film.json") if (d / "film.json").exists() else {}
    (out / "pass3_loop.txt").write_text(
        head + "\n\n".join(parts) + f"\n\nENDING: {film_d.get('ending', 'loop')} (about {tl['duration']:.0f} s). "
        "Then the Short starts again:\n" + row(lines[0]) + "\n", encoding="utf-8")
    wow = next((i for i, (b, _) in enumerate(groups, 1) if b == story.get("wow_beat")), "?")
    say(f"cold read: wrote pass1_package.txt, pass2/01..{len(groups):02d}.txt, pass3_loop.txt in {out}")
    say(f"the wow beat is part {wow} (for the orchestrator; never tell the cold viewer)")


def cmd_script_report(a):
    """Stage 2.7: review/script_report.md on the voiced timing when it exists, else on the estimated timing."""
    from psl import checks, read_json, spec, story as S
    d = Path(a.film_dir)
    film, facts = load_film(d)
    story = load_story(d)
    if not S.is_v3(film):
        sys.exit("script-report is for kit_version 3 films")
    if not film.get("scenes"):              # before the storyboard: one stand-in scene per beat, for timing only
        script = read_json(d / "script.json")
        film = dict(film, **{k: script[k] for k in ("title", "structure", "format") if k in script})
        groups = {}
        for v in script.get("lines", []):
            groups.setdefault(v.get("beat") or "none", []).append(dict(v))
        film["scenes"] = [{"id": f"s_{b}", "archetype": "script_only", "voice": vs} for b, vs in groups.items()]
        film["beats"] = S.derive_beats(story or {}, S.voice_lines(film))
        film["_beats_derived"] = True
    vp = d / "audio" / "voice" / "voice.json"
    reg = read_json(vp) if vp.exists() else None
    _, tl = spec.resolve(film, reg)
    rp = d / "story_review.json"
    review = read_json(rp) if rp.exists() else None
    base, _ = checks.check_script(dict(film, ending=film.get("ending") or "hold"), facts)
    qp = d / "review" / "qc_report.json"
    w0 = S.frame0_subject_warning(read_json(qp)) if qp.exists() else None
    md, flags, warns = S.report(film, story, facts, tl, estimated=reg is None, review=review,
                                extra=[f"script: {e}" for e in base], extra_warns=[w0] if w0 else [])
    (d / "review").mkdir(exist_ok=True)
    (d / "review" / "script_report.md").write_text(md, encoding="utf-8")
    say(f"script report: {len(flags)} hard flag(s), {len(warns)} warning(s) -> {d / 'review' / 'script_report.md'}")
    for f in flags:
        say(f"  - {f}")
    for w in warns:
        say(f"  warning: {w}")
    sys.exit(1 if flags else 0)


# ---------------- build ----------------
def voice_lines(film):
    return [v for s in film["scenes"] for v in s.get("voice", [])]


def with_alignment(reg, d):
    """Voice registry plus measured word times (build/aligned_words.json from scripts/bk_align.py) for every line whose
    audio is the one that was measured (same duration). Word times are stored relative to the line start, so captions
    that carry a number are placed on the measured word instead of a character-count estimate."""
    import json as _json
    path = Path(d) / "build" / "aligned_words.json"
    if not reg or not path.exists():
        return reg
    try:
        lines = _json.loads(path.read_text(encoding="utf-8")).get("lines", {})
    except ValueError:
        return reg
    out = {}
    for lid, info in reg.items():
        al = lines.get(lid)
        if al and "dur" in al and abs(float(al["dur"]) - float(info["dur"])) < 0.005:
            info = dict(info, aligned=[(w[0], round(float(w[1]) - float(al["t"]), 4)) for w in al["words"]])
        out[lid] = info
    return out


def fit_length(film, reg, d, engine, log):
    """Resolve the timeline and bring it into the length window: speed the voice up a little when the film runs
    long, open the gaps between lines when it runs short. -> (resolved film, timeline, notes)."""
    import copy
    from psl import preset, spec
    from psl.audio import tts
    lim = preset()["duration_s"]
    notes = []
    work = copy.deepcopy(film)
    reg = with_alignment(reg, d)
    res, tl = spec.resolve(work, reg)
    locked = bool((film.get("audio") or {}).get("tempo_lock", True))   # default: never speed the voice up; "tempo_lock": false allows it
    if locked and tl["duration"] > lim["max"]:
        raise SystemExit(f"tempo_lock: the film runs {tl['duration']:.2f} s, over the {lim['max']} s window; shorten gaps or pads")
    if tl["duration"] > lim["max"] - 0.3 and reg and not locked:
        voice_total = sum(v["dur"] for v in tl["voice"])
        over = tl["duration"] - (lim["max"] - 1.0)
        tempo = min(1.15, voice_total / max(1.0, voice_total - over))
        base = next(iter(reg.values())).get("tempo", 1.0)
        tempo = round(min(1.15, base * tempo), 3)
        reg, _, _ = tts.synth_lines(voice_lines(film), Path(d) / "audio" / "voice", engine=engine, log=lambda *_: None, tempo=tempo)
        res, tl = spec.resolve(work, reg)
        notes.append(f"voice tempo x{tempo} to fit the length window ({tl['duration']:.1f} s)")
    if tl["duration"] < lim["min"] + 0.3:
        n = max(1, len(tl["voice"]))
        add = min(0.6, (lim["min"] + 0.8 - tl["duration"]) / n)
        for s in work["scenes"]:
            for v in s.get("voice", []):
                v["gap"] = float(v.get("gap", 0.14)) + add
        res, tl = spec.resolve(work, reg)
        notes.append(f"gaps between lines widened by {add:.2f} s to reach the length window ({tl['duration']:.1f} s)")
    for nline in notes:
        log("  " + nline)
    return res, tl, reg, notes


def cmd_build(a):
    from psl import checks, gates as G, pack, read_json, render, write_json
    from psl.audio import mix, tts
    d = Path(a.film_dir)
    t_start = time.time()
    usage = {"steps": {}}

    def step(name, t0):
        usage["steps"][name] = round(time.time() - t0, 2)

    film, facts = load_film(d)
    story = load_story(d)
    t0 = time.time()
    ok, problems, fact_rows, stats = run_checks(film, facts, quiet=True, story=story)
    step("check", t0)
    if not ok:
        say("BUILD STOPPED: fix the problems above (nothing was rendered)")
        sys.exit(1)
    say(f"check: ok ({stats['words']} words, {len(fact_rows)} facts)")
    build = d / "build"
    build.mkdir(exist_ok=True)

    t0 = time.time()
    reg, engine = {}, "none"
    if not a.draft:
        try:
            reg, made, engine = tts.synth_lines(voice_lines(film), d / "audio" / "voice", engine=a.engine, log=lambda *_: None)
        except tts.TTSError as e:
            say(f"BUILD STOPPED: narration failed: {e}")
            sys.exit(1)
        say(f"voice: {len(reg)} lines, {made} synthesized now, engine {engine}")
    step("voice", t0)

    from psl.spec import SpecError
    try:
        res, tl, reg, fit_notes = fit_length(film, reg, d, a.engine, say)
    except SpecError as e:
        say(f"BUILD STOPPED: {e}")
        sys.exit(1)
    from psl import checks as _checks
    lint = _checks.caption_scale_prerender(res, tl)          # what the spec already says about scale bars
    if lint:
        for e in lint[:10]:
            say(f"  - {e}")
        say("BUILD STOPPED: pre-render caption/scale-bar lint (nothing was rendered)")
        sys.exit(1)
    write_json(build / "film.resolved.json", res)
    write_json(build / "timeline.json", tl)
    write_json(build / "cues.json", {"cues": tl["cues"], "captions": tl["captions"]})
    say(f"timeline: {tl['duration']:.2f} s, {len(tl['scenes'])} scenes, {len(tl['captions'])} captions, {len(tl['cues'])} number cues")

    t0 = time.time()
    paths, rendered = render.render_film(res, build, log=lambda *_: None)
    step("render", t0)
    reused = [s["id"] for s in tl["scenes"] if s["id"] not in rendered]
    say(f"render: re-rendered {rendered or 'nothing'}; reused from cache {reused or 'nothing'} ({usage['steps']['render']} s)")

    audio_report = None
    t0 = time.time()
    if not a.draft:
        audio_report = mix.build(res, tl, d, log=say)
    step("audio", t0)

    t0 = time.time()
    mp4 = build / ("draft.mp4" if a.draft else "film.mp4")
    render.encode(res, tl, paths, mp4, audio=(d / "audio" / "mix.wav") if audio_report else None, log=lambda *_: None)
    step("encode", t0)

    t0 = time.time()
    gates, ctx = G.run_all(res, tl, paths, d, mp4, audio_report)
    beats = checks.check_beats(film, tl, story)
    from psl import story as S
    passed = ("hook in the first second, beats inside their structure windows, payoff at 60 to 85%, wow at 35 to 65%, "
              "turn density" if S.is_v3(film) else "hook inside 3 s, open loops near 10/25/40 s, surprise mid-film")
    gates["script_beats"] = {"ok": not beats, "detail": passed if not beats else "; ".join(beats)}
    gates["facts"] = {"ok": True, "detail": f"{len(fact_rows)} facts: every number has a unit, a type and a source; arithmetic re-run"}
    gates["script"] = {"ok": True, "detail": f"{stats['words']} words, prose rules hold, every number is backed by a fact"}
    gates["counter_facts"] = counter_facts(res, facts, ctx)
    if a.draft:
        for k in ("file", "script_beats", "number_sync"):
            gates[k]["draft_only"] = True
    step("gates", t0)

    t0 = time.time()
    index = pack.build(res, tl, paths, d, gates, ctx, audio_report, fact_rows, log=say)
    step("pack", t0)

    failed = [k for k, g in gates.items() if not g["ok"]]
    usage["total_s"] = round(time.time() - t_start, 2)
    usage["rendered"], usage["reused"] = rendered, reused
    write_json(build / "gates.json", {"pack": index["pack"], "draft": bool(a.draft), "ok": not failed, "failed": failed, "gates": gates,
                                      "rendered": rendered, "reused": reused, "fit_notes": fit_notes, "engine": engine})
    hist = read_json(build / "usage.json") if (build / "usage.json").exists() else {"builds": []}
    hist["builds"].append(usage)
    write_json(build / "usage.json", hist)
    write_json(build / "film.last.json", film)
    say(f"gates: {len(gates) - len(failed)} of {len(gates)} pass" + (f"; FAILED: {', '.join(failed)}" if failed else ""))
    for k in failed:
        say(f"  - {k}: {gates[k]['detail'][:400]}")
    say(f"output: {mp4}  ({usage['total_s']} s wall)   review pack: {d / 'review'}  pack {index['pack']}")
    from psl import budget
    say(budget.line(budget.report(d)))
    if not a.draft and not failed and not getattr(a, "no_reviewer_check", False):
        ok_chk, msg, _ = reviewer_check_cached()           # before the review stage: can a headless reviewer start?
        say(msg)
    sys.exit(1 if failed else 0)


def counter_facts(res, facts, ctx):
    """A counter that names a fact must show that fact's value: the screen equals the simulation equals the source."""
    import archetypes
    from psl.palette import Palette
    by = {f["id"]: f for f in (facts or {}).get("facts", [])}
    bad, n = [], 0
    for s in res["scenes"]:
        notes = [x for x in s.get("annotations", []) if "value" in x and x.get("fact") not in (None, "live")]
        if not notes:
            continue
        sc = archetypes.build_scene(s, Palette(), res.get("seed", 0))
        for x in notes:
            f = by.get(x["fact"])
            if f is None or "value" not in f:
                bad.append(f"{s['id']}: counter names unknown fact {x['fact']}")
                continue
            got = sc.values[x["value"]]((x["t"][0] + x["t"][1]) / 2)
            n += 1
            if abs(got - f["value"]) > 0.02 * max(1e-9, abs(f["value"])) + 0.005:
                bad.append(f"{s['id']}: counter {x['value']} shows {got:.4g}, fact {x['fact']} says {f['value']:.4g}")
    return {"ok": not bad, "detail": f"{n} counters equal their facts within 2%" if not bad else "; ".join(bad)}


# ---------------- diff ----------------
def cmd_diff(a):
    from psl import read_json
    from psl.spec import scene_render_spec
    d = Path(a.film_dir)
    new, _ = load_film(d)
    last = d / "build" / "film.last.json"
    if not last.exists():
        sys.exit("no previous build to compare with")
    old = read_json(last)
    o = {s["id"]: s for s in old["scenes"]}
    n = {s["id"]: s for s in new["scenes"]}
    lines, pixels = [], []
    if old.get("caption") != new.get("caption"):
        lines.append(f"film.caption: {json.dumps(old.get('caption'))} -> {json.dumps(new.get('caption'))}  (caption overlay only, no scene re-renders)")
    for k in ("grade", "seed"):
        if old.get(k) != new.get(k):
            lines.append(f"film.{k}: {json.dumps(old.get(k))} -> {json.dumps(new.get(k))}  (every scene re-renders)")
            pixels = list(n)
    if old.get("audio") != new.get("audio"):
        lines.append(f"film.audio: {json.dumps(old.get('audio'))} -> {json.dumps(new.get('audio'))}  (audio mix only)")
    for sid in o.keys() - n.keys():
        lines.append(f"scene {sid}: removed")
    for sid, s in n.items():
        if sid not in o:
            lines.append(f"scene {sid}: new")
            pixels.append(sid)
            continue
        p = o[sid]
        a_, b_ = scene_render_spec(dict(p, dur=0)), scene_render_spec(dict(s, dur=0))
        for key in sorted(set(a_) | set(b_)):
            if a_.get(key) != b_.get(key):
                lines.append(f"scene {sid}.{key}:\n    - {json.dumps(a_.get(key))}\n    + {json.dumps(b_.get(key))}")
                if sid not in pixels:
                    pixels.append(sid)
        for key, what in (("voice", "voice and captions: new narration for changed lines, overlay recomposited"),
                          ("sfx", "audio mix only"), ("transition", "assembly only")):
            if p.get(key) != s.get(key):
                lines.append(f"scene {sid}.{key} changed  ({what})")
    say("\n".join(lines) if lines else "no changes since the last build")
    say(f"scenes whose pixels change: {pixels or 'none'}  (the build prints what was really re-rendered)")


# ---------------- reviews and delivery ----------------
def desc_footer(d):
    """Last line of out/description.txt, built from what the film contains: the audio buses in audio/mix_plan.json
    (voice, music, sfx). A layer the mix lacks is never named. The number sentence states what check_script covers:
    numbers in the narration and captions (and film.json annotations), not text an archetype draws itself (scale-bar
    readings, strip labels). Short sentences without commas, so it passes checks.prose_problems (no list of three)."""
    buses = set()
    plan = Path(d) / "audio" / "mix_plan.json"
    if plan.exists():
        try:
            buses = {L.get("bus") for L in json.loads(plan.read_text(encoding="utf-8")).get("layers", [])}
        except ValueError:
            buses = set()
    out = ["The picture is generated by code and the voice is a synthetic narration." if "voice" in buses
           else "The picture is generated by code."]
    made = [name for bus, name in (("music", "music"), ("sfx", "sound effects")) if bus in buses]
    if len(made) == 2:
        out.append("The music and the sound effects are generated by code too.")
    elif made:
        out.append(f"The {made[0]} {'is' if made[0] == 'music' else 'are'} generated by code too.")
    out.append("Every spoken or captioned number is checked against its source.")
    return " ".join(out)

CHECKLIST = ("depth_layers", "light_direction", "rim_or_shadow", "palette_consistency", "grid_consistency",
             "proportion_scale", "label_legibility", "ambient_motion", "camera_cuts", "no_cheap_look", "nearest_reference_scale")


def _pack_scenes(pack):
    """pack.json with per-scene hashes; a pack built before kit 3.1 counts as one scene keyed by the pack id."""
    if not pack.get("scenes"):
        pack = dict(pack, scenes=[{"id": "film", "t": 0.0, "dur": float(pack.get("duration") or 1e9), "hash": pack["pack"]}])
    return pack


def _load_log(d):
    from psl import read_json, reviewlog
    p = Path(d) / "review" / "checklist_log.json"
    return reviewlog.new_log(read_json(p) if p.exists() else None)


def _with_current(log, cl, pack, new_loop=False, tokens=0):
    """Add review/checklist.json to the log unless an entry for this pack and content is there already. -> added?"""
    from psl import reviewlog
    kind = "scoped" if cl.get("scope") else "full"
    for e in log["reviews"]:
        if e["kind"] == kind and e["pack"] == cl.get("pack") and e.get("source") == _digest(cl):
            return False
    e = reviewlog.add(log, cl, pack, kind, tokens=tokens, new_loop=new_loop)
    e["source"] = _digest(cl)
    return True


def _digest(doc):
    import hashlib
    return hashlib.sha1(json.dumps(doc, sort_keys=True).encode()).hexdigest()[:10]


def review_state(d, log=None):
    """-> (ok, lines, state). Merged review state (psl.reviewlog): the meaning audit of the latest review must be all
    yes, every craft item yes or n/a over every scene at its current hash (carried over or voted), and viewer.json
    must pass with claim_match true."""
    from psl import read_json, reviewlog
    d = Path(d)
    lines = []
    if not (d / "review" / "pack.json").exists():
        return False, ["no review pack: run build first"], None
    pack = _pack_scenes(read_json(d / "review" / "pack.json"))
    cp = d / "review" / "checklist.json"
    if not cp.exists():
        return False, ["review/checklist.json is missing (independent reviewer, references/roles/reviewer.md)"], None
    cl = read_json(cp)
    log = log if log is not None else _load_log(d)
    if cl.get("pack") == pack["pack"]:
        _with_current(log, cl, pack)
    else:
        lines.append(f"checklist is for pack {cl.get('pack')}, the current pack is {pack['pack']}: review again")
    st = reviewlog.state(log, pack)
    ok = reviewlog.green(st) and cl.get("pack") == pack["pack"]
    for it in reviewlog.MEANING:
        a = st["meaning"].get(it)
        lines.append(f"meaning {it}: {a or 'missing'}" + ("" if a == "yes" else "  (one no fails the review)"))
    for it in CHECKLIST:
        a = st["items"][it]
        bad = [s for s, x in st["scenes"][it].items() if x not in reviewlog.PASS]
        lines.append(f"{it}: {a}" + (f"  (scenes {', '.join(bad)})" if bad else "") + (f"  flips {st['flips'][it]}" if st["flips"].get(it) else ""))
    n_ok = sum(1 for it in CHECKLIST if st["items"][it] in reviewlog.PASS)
    lines.append(f"checklist: {n_ok} of {len(CHECKLIST)} craft items yes or n/a; meaning "
                 f"{sum(1 for v in st['meaning'].values() if v == 'yes')} of {len(reviewlog.MEANING)} yes")
    if st["votes_due"]:
        lines.append("votes due (answers flipped on unchanged scenes): " + "; ".join(f"{it} on {', '.join(sc)}" for it, sc in st["votes_due"])
                     + "  -> psci.py review <film> runs them")
    if st["pending"]:
        lines.append(f"scenes not reviewed at their current render: {', '.join(st['pending'])}  -> psci.py review <film>")
    vp = d / "review" / "viewer.json"
    if not vp.exists():
        return False, lines + ["review/viewer.json is missing (independent viewer pass)"], st
    v = read_json(vp)
    if v.get("pack") != pack["pack"]:
        ok = False
        lines.append("viewer report is for an older pack: review again")
    if v.get("verdict") != "pass":
        ok = False
        lines.append(f"viewer verdict: {v.get('verdict')}; confusions: {v.get('confusions')}")
    if v.get("claim_match") is not True:
        ok = False
        lines.append("viewer.claim_match is not true: the orchestrator compares understood_claim with facts.claim and sets it")
    else:
        lines.append("independent viewer: pass, the claim was understood on mute")
    return ok, lines, st


def _save_log(d, log):
    from psl import write_json
    write_json(Path(d) / "review" / "checklist_log.json", log)


def cmd_scores(a):
    """Merge review/checklist.json into review/checklist_log.json and print the merged state, flips and loop status."""
    from psl import read_json, reviewlog
    d = Path(a.film_dir)
    log = _load_log(d)
    cp, pp = d / "review" / "checklist.json", d / "review" / "pack.json"
    if cp.exists() and pp.exists():
        cl, pack = read_json(cp), _pack_scenes(read_json(pp))
        if cl.get("pack") == pack["pack"]:
            _with_current(log, cl, pack, new_loop=getattr(a, "new_loop", False))
            _save_log(d, log)
    ok, lines, st = review_state(d, log)
    for ln in lines:
        say(ln)
    if st:
        say("flips per item over the log: " + ", ".join(f"{k} {v}" for k, v in st["flips"].items() if v) if any(st["flips"].values())
            else "flips per item over the log: none")
        act, why = reviewlog.loop_status(log)
        say(f"fix loop: {act} ({why})")
    say(f"reviews logged: {len(log['reviews'])} (plus {len(log.get('legacy', []))} from before kit 3.1)")
    sys.exit(0 if ok else 1)


def cmd_review(a):
    """Stage 7 headless: scope against the log, build the scoped pack, run the reviewer, record, run flip votes."""
    from psl import budget, pack as P, read_json, reviewer, reviewlog
    d = Path(a.film_dir)
    if not (d / "review" / "pack.json").exists():
        sys.exit("no review pack: run build first")
    rep = budget.report(d)
    say(budget.line(rep))
    if rep["level"] == "stop" and not a.dry_run:
        sys.exit("REVIEW STOPPED: the token budget is spent; psci.py budget writes the open items to run_notes.md")
    pack = _pack_scenes(read_json(d / "review" / "pack.json"))
    log = _load_log(d)
    order = [s["id"] for s in pack["scenes"]]
    cur = {s["id"]: s["hash"] for s in pack["scenes"]}
    sc = reviewlog.scope({} if a.full else reviewlog.reviewed_hashes(log), cur, order)
    full = a.full or sc["review"] == order
    say(f"scope: changed {sc['changed'] or 'nothing'}; review {sc['review'] or 'nothing'}; carried over {sc['carry'] or 'nothing'}"
        + ("; full review" if full else "; scoped review plus the whole-film meaning audit"))
    if not full and sc["review"]:
        sub = P.scoped(d, sc["review"])
        n = len(sub["sheets"]) + sum(len(sub[k]) for k in ("keyframes", "crops", "motion"))
        say(f"scoped pack: review/scoped/ with {n} images ({len(sub['sheets'])} sheets, {len(sub['keyframes'])} keyframes, "
            f"{len(sub['crops'])} crops, {len(sub['motion'])} motion strips); the full pack has "
            f"{len(pack['sheets']) + sum(len(pack.get(k, [])) for k in ('keyframes', 'crops', 'motion'))}")
    if a.dry_run:
        say("dry run: prompt follows\n" + reviewer.prompt(d, None if full else sc["review"]))
        return
    if not sc["review"] and not reviewlog.state(log, pack)["votes_due"]:
        say("nothing changed since the last review; no reviewer started")
    elif sc["review"]:
        ok, msg, _ = reviewer_check_cached()
        if not ok:
            sys.exit(msg)
        ran, note, tok = reviewer.run(d, log=say, scope=None if full else sc["review"])
        say(f"reviewer: {note}")
        if not ran:
            sys.exit(1)
        cl = read_json(d / "review" / "checklist.json")
        e = reviewlog.add(log, cl, pack, "full" if full else "scoped", sc=None if full else sc, tokens=tok, new_loop=a.new_loop)
        e["source"] = _digest(cl)
    for k, (item, scenes) in enumerate(reviewlog.state(log, pack)["votes_due"]):
        doc, note, tok = reviewer.vote(d, [item], scenes, f"{pack['pack']}_{item}", log=say)
        say(f"  {note}")
        if doc:
            reviewlog.add(log, doc, pack, "vote", tokens=tok)
    _save_log(d, log)
    ok, lines, st = review_state(d, log)
    for ln in lines:
        say(ln)
    act, why = reviewlog.loop_status(log)
    say(f"fix loop: {act} ({why})")
    sys.exit(0 if ok else 1)


CHECK_CACHE = Path.home() / ".pixelsci" / "reviewer_check.json"


def reviewer_check_cached(max_age_s=6 * 3600, force=False):
    """reviewer-check result, reused for 6 hours after a success (each check is a small headless call)."""
    from psl import headless
    if not force and CHECK_CACHE.exists():
        try:
            c = json.loads(CHECK_CACHE.read_text(encoding="utf-8"))
            if c.get("ok") and time.time() - c["t"] < max_age_s and c.get("exe") == headless.find_claude() \
                    and c.get("model") == headless.model_name():
                return True, c["msg"] + " (cached)", c
        except (json.JSONDecodeError, KeyError):
            pass
    ok, msg, res = headless.check()
    if ok:
        CHECK_CACHE.parent.mkdir(exist_ok=True)
        CHECK_CACHE.write_text(json.dumps({"ok": True, "t": time.time(), "msg": msg, "exe": res["exe"], "model": headless.model_name()}),
                               encoding="utf-8")
    return ok, msg, res


def cmd_reviewer_check(a):
    ok, msg, res = reviewer_check_cached(force=True)
    say(msg)
    if ok:
        say("the cold viewer (scripts/bk_calibrate_cold.py) starts sessions through the same launcher")
    sys.exit(0 if ok else 1)


def cmd_budget(a):
    from psl import budget
    d = Path(a.film_dir)
    rep = budget.report(d)
    say(f"{'stage':<14}{'spent':>10}{'share':>10}  calls  (estimated)")
    for r in rep["rows"]:
        flag = "  OVER" if r["share"] and r["spent"] > r["share"] else ""
        say(f"{r['stage']:<14}{r['spent']:>10,}{r['share']:>10,}  {r['calls']:>5}  ({r['estimated']:,}){flag}")
    rr = rep["renders"]
    say(f"renders: {rr['builds']} builds, {rr['scene_renders']} scene renders, {rr['full_rerenders']} full re-renders of all {rr['scenes']} scenes")
    say(budget.line(rep))
    if rep["level"] == "stop":
        ok, lines, st = review_state(d) if (d / "review" / "pack.json").exists() else (False, [], None)
        open_items = [ln for ln in lines if ": no" in ln or ": flip" in ln or ": pending" in ln or ": missing" in ln]
        rn = d / "run_notes.md"
        mark = f"budget stop at {rep['spent']:,} tokens"
        if rn.exists() and mark not in rn.read_text(encoding="utf-8"):
            with open(rn, "a", encoding="utf-8") as fh:
                fh.write(f"\n## Budget stop\n- {time.strftime('%Y-%m-%d %H:%M')}: {mark} of {rep['total']:,}. Open items:\n"
                         + "".join(f"  - {x}\n" for x in (open_items or ["none recorded"])) + "- Report to the owner; no more fix rounds.\n")
            say(f"open items written to {rn.name}")
    sys.exit({"ok": 0, "meaning_only": 2, "stop": 3}[rep["level"]])


def cmd_usage(a):
    from psl import budget
    row = budget.record(Path(a.film_dir), a.stage, a.tokens, who=a.who, estimate=a.estimate, note=a.note or "")
    say(f"recorded {row['tokens']:,} tokens for {row['stage']}" + (" (estimate)" if row["estimate"] else ""))


def sources_md(film, facts):
    """sources.md text. A computed fact without its own source lists its expression and the facts it comes from,
    each with that fact's source."""
    by = {f["id"]: f for f in facts["facts"]}
    src = [f"# Sources: {film['title']}", "", f"Claim: {facts.get('claim', '')}", ""]
    for f in facts["facts"]:
        val = f"{f['value']} {f.get('unit', '')}".strip() if "value" in f else ""
        if f.get("source"):
            where = f["source"]
        elif f.get("from") or (f.get("check") or {}).get("expr"):
            expr = (f.get("check") or {}).get("expr")
            parts = []
            for fid in f.get("from", []):
                g = by.get(fid, {})
                gv = f"{g.get('value', '?')} {g.get('unit', '')}".strip()
                parts.append(f"{fid} = {gv} ({g.get('source') or g.get('note') or 'no source given'})")
            where = "computed" + (f": {expr}" if expr else "") + (f" from " + "; ".join(parts) if parts else "")
        else:
            where = f.get("note", "") or "no source given"
        src.append(f"- **{f['id']}** {f['statement']}" + (f" ({val}, {f['type']})" if val else f" ({f.get('type', '')})") + f"\n  {where}")
    return "\n".join(src) + "\n"


def defects_md(d, g, review_lines):
    """out/DEFECTS.md for a best-effort delivery: failed gates, low-scoring scenes, viewer defects."""
    from psl import preset, read_json
    d = Path(d)
    sm = preset()["style_match"]
    rows = ["# Known defects (best-effort delivery)", "", "| Source | Where | Defect |", "|---|---|---|"]
    esc = lambda x: str(x).replace("|", "/").replace("\n", " ")[:300]
    for name in g.get("failed", []):
        rows.append(f"| gate | {name} | {esc(g.get('gates', {}).get(name, {}).get('detail', ''))} |")
    pack_id = (read_json(d / "review" / "pack.json") or {}).get("pack") if (d / "review" / "pack.json").exists() else None
    stale = lambda j: pack_id is not None and j.get("pack") != pack_id      # scores from an older pack are not this cut's
    sp = d / "review" / "checklist.json"
    if sp.exists() and stale(read_json(sp)):
        rows.append(f"| review | checklist.json | written for pack {read_json(sp).get('pack')}, not the current pack {pack_id}: not used |")
    elif sp.exists():
        cl = read_json(sp)
        for it, row in (cl.get("items") or {}).items():
            if (row or {}).get("answer") == "no":
                rows.append(f"| checklist | {it} | {esc(row.get('evidence', ''))} |")
        for x in cl.get("defects") or []:
            rows.append(f"| checklist defect | {esc(x.get('t', ''))} | {esc(x.get('what', ''))} |")
    vp = d / "review" / "viewer.json"
    if vp.exists() and stale(read_json(vp)):
        rows.append(f"| review | viewer.json | written for an older pack: not used |")
    elif vp.exists():
        v = read_json(vp)
        for key in ("defects", "confusions"):
            for x in v.get(key) or []:
                where = x.get("t", x.get("scene", "")) if isinstance(x, dict) else ""
                what = x.get("text", x.get("defect", x)) if isinstance(x, dict) else x
                rows.append(f"| viewer {key[:-1]} | {esc(where)} | {esc(what)} |")
        if v.get("verdict") != "pass":
            rows.append(f"| viewer verdict | film | {esc(v.get('verdict'))} |")
    rows += ["", "## Review state", ""] + [f"- {ln}" for ln in review_lines]
    return "\n".join(rows) + "\n"


def cmd_deliver(a):
    from psl import read_json
    d = Path(a.film_dir)
    best = getattr(a, "best_effort", False)
    gp = d / "build" / "gates.json"
    if not gp.exists():
        sys.exit("no build yet")
    g = read_json(gp)
    if g.get("draft"):
        sys.exit("the last build was a draft; run a full build")
    if not (d / "build" / "film.mp4").exists():
        sys.exit("build/film.mp4 is missing; run a full build")
    if not g["ok"] and not best:
        sys.exit(f"gates failed: {g['failed']}")
    from psl import reviewer, style as _style
    manual = getattr(a, "manual_review", None)
    rev_note = "not needed: review files are current for this pack"
    if manual is None and reviewer.stale(d):
        if getattr(a, "no_reviewer", False):
            rev_note = "not run: --no-reviewer"
        else:
            chk, msg = (True, "") if not (d / "review" / "pack.json").exists() else reviewer_check_cached()[:2]
            if not chk and not best:
                sys.exit(f"DELIVERY STOPPED: {msg}")
            ran, rev_note, _ = reviewer.run(d, log=say) if chk else (False, msg, 0)
    elif manual is not None:
        rev_note = "not run: --manual-review (a person reviewed the pack)"
    say(f"reviewer: {rev_note}")
    ok, lines, st = review_state(d)
    for ln in lines:
        say(ln)
    accepted = None
    if getattr(a, "accept_open", None) and not ok and manual is None:
        from psl import reviewlog
        want = {x.strip() for x in a.accept_open.split(",") if x.strip()}
        open_items = sorted(it for it, v in (st or {"items": {}})["items"].items() if v not in reviewlog.PASS)
        if not st or not all(st["meaning"].get(it) == "yes" for it in reviewlog.MEANING):
            sys.exit("DELIVERY STOPPED: --accept-open needs every meaning item yes")
        if set(open_items) - want:
            sys.exit(f"DELIVERY STOPPED: open craft items not accepted: {sorted(set(open_items) - want)}")
        vp = d / "review" / "viewer.json"
        v = read_json(vp) if vp.exists() else {}
        if v.get("pack") != g.get("pack") or v.get("verdict") != "pass" or v.get("claim_match") is not True:
            sys.exit("DELIVERY STOPPED: --accept-open needs a passing viewer.json with claim_match true")
        import datetime
        who = getattr(a, "accepted_by", None) or "owner"
        accepted = f"{', '.join(open_items)} accepted by {who} on {datetime.datetime.now():%Y-%m-%d %H:%M}"
        with open(d / "run_notes.md", "a", encoding="utf-8") as fh:
            fh.write(f"\n## Open craft items accepted (deliver)\n- pack {g.get('pack')}: {accepted}\n")
        say(f"open craft items accepted: {accepted}")
        ok = True
    if manual is not None and not ok:
        note = " ".join(str(manual).split())
        if not note:
            sys.exit("--manual-review needs a note saying what was reviewed")
        import datetime
        stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M")
        who = getattr(a, "reviewer", None) or "user"
        rn = d / "run_notes.md"
        with open(rn, "a", encoding="utf-8") as fh:
            fh.write(f"\n## Manual review (deliver)\n- {stamp}, reviewer: {who}, pack {g.get('pack')}: {note}\n"
                     f"- Replaced the fresh reviewer pass; review state at the time: {'; '.join(lines)[:400]}\n")
        say(f"WARNING: delivering on a manual review by {who} ({stamp}); the reviewer pass was not run. Logged in {rn.name}.")
        ok = True
    if not ok and not best:
        sys.exit("DELIVERY STOPPED: reviews are not green")
    film, facts = load_film(d)
    out = d / "out"
    out.mkdir(exist_ok=True)
    shutil.copy(d / "build" / "film.mp4", out / "film.mp4")
    (out / "sources.md").write_text(sources_md(film, facts), encoding="utf-8")
    urls = sorted({f["source"] for f in facts["facts"] if f.get("source")})
    desc = [film["title"], "", film.get("description", facts.get("claim", "")), "", "Sources:"] + urls +            ["", desc_footer(d)]
    (out / "description.txt").write_text("\n".join(desc) + "\n", encoding="utf-8")
    write_meta(d, film, out)
    green = ok and g["ok"]
    if not green:
        (out / "DEFECTS.md").write_text(defects_md(d, g, lines), encoding="utf-8")
        say("=" * 60)
        say(f"BEST-EFFORT DELIVERY: gates {'pass' if g['ok'] else 'FAIL ' + str(g['failed'])}, reviews {'green' if ok else 'NOT green'}")
        say(f"known defects listed in {out / 'DEFECTS.md'}")
        say("=" * 60)
    elif (out / "DEFECTS.md").exists():
        (out / "DEFECTS.md").unlink()
    import datetime
    log = [f"# Delivery log", "", f"- date: {datetime.datetime.now():%Y-%m-%d %H:%M}", f"- library: v{_style.LIB_VERSION}",
           f"- pack: {g['pack']}", f"- gates: {'pass' if g['ok'] else 'FAIL ' + str(g['failed'])}",
           f"- independent reviewer: {rev_note}", f"- manual review: {manual if manual is not None else 'no'}",
           f"- open craft items accepted: {accepted or 'none'}",
           f"- reviews green: {ok}", f"- best-effort: {not green}"]
    (out / "delivery_log.md").write_text("\n".join(log) + "\n", encoding="utf-8")
    say(f"library v{_style.LIB_VERSION}; delivery log: {out / 'delivery_log.md'}")
    say(f"delivered{' (BEST-EFFORT)' if not green else ''}: {out / 'film.mp4'}, sources.md, description.txt  (pack {g['pack']})")


def write_meta(d, film, out):
    """out/meta.json: the fields the analytics sheet compares films by (structure, hook type, format, experiment)."""
    from psl import preset, read_json, write_json
    story = load_story(d) or {}
    pk = story.get("package") or {}
    hooks = pk.get("hooks") or []
    ch = pk.get("chosen_hook")
    tl = read_json(d / "build" / "timeline.json") if (d / "build" / "timeline.json").exists() else {}
    meta = {"slug": film.get("slug"), "title": film.get("title"), "kit_version": film.get("kit_version", 1),
            "structure": film.get("structure") or story.get("structure"),
            "hook_type": film.get("hook_type") or (hooks[ch].get("type") if isinstance(ch, int) and 0 <= ch < len(hooks) else None),
            "format": film.get("format") or story.get("format") or preset()["format_name"],
            "experiment": film.get("experiment"), "runtime_s": tl.get("duration"),
            "words": sum(len(v["text"].split()) for v in voice_lines(film))}
    write_json(out / "meta.json", meta)
    return meta


def cmd_status(a):
    from psl import read_json
    d = Path(a.film_dir)
    for name in ("brief.json", "facts.json", "film.json", "build/timeline.json", "build/gates.json", "review/pack.json",
                 "review/checklist.json", "review/viewer.json", "out/film.mp4"):
        say(f"{'x' if (d / name).exists() else ' '} {name}")
    gp = d / "build" / "gates.json"
    if gp.exists():
        g = read_json(gp)
        say(f"last build: {'draft, ' if g.get('draft') else ''}{'all gates pass' if g['ok'] else 'FAILED ' + str(g['failed'])}; "
            f"re-rendered {g['rendered']}; pack {g['pack']}")


def cmd_plan_check(a):
    from psl import plan
    film, _ = load_film(a.film_dir)
    probs, rows = plan.check(film)
    for x, y, same in rows:
        say(f"{x} -> {y}: same {', '.join(same) or 'nothing'}{'  FAIL' if len(same) > 2 else ''}")
    say(f"plan-check: {'ok' if not probs else str(len(probs)) + ' neighbour pair(s) too alike'}")
    sys.exit(1 if probs else 0)


def cmd_numbers(a):
    from psl import numbers
    film, facts = load_film(a.film_dir)
    if numbers.strict(film):
        probs = numbers.check(film, facts)
        for x in probs:
            say(f"  - {x}")
        say(f"numbers (strict): {len(probs)} problem(s)")
        sys.exit(1 if probs else 0)
    rows = numbers.audit(film, facts)
    miss = 0
    for sid, txt, num, hits in rows:
        miss += not hits
        say(f"{sid}: {num:>10} in '{txt[:44]}' -> {', '.join(hits) if hits else 'NO FACT'}")
    say(f"numbers (audit, no declarations): {len(rows)} numbers, {miss} match no fact")
    sys.exit(1 if miss else 0)


def cmd_tts(a):
    from psl.audio import tts
    film, _ = load_film(a.film_dir)
    reg, made, engine = tts.synth_lines(voice_lines(film), Path(a.film_dir) / "audio" / "voice", engine=a.engine, log=say)
    say(f"voice: {len(reg)} lines, {made} synthesized, engine {engine}, total {sum(v['dur'] for v in reg.values()):.1f} s")


def cmd_tts_install(a):
    from psl.audio import tts
    tts.install_kokoro(say)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("new")
    p.add_argument("slug")
    p.add_argument("--topic", default="")
    p.add_argument("--ending", choices=("loop", "hold"), default="loop", help="hold for an A/B or split-screen ending (R23)")
    p.add_argument("--palette", default="water", help="style palette: water, windows, sun, storm")
    p.add_argument("--mood", default="wonder")
    p.add_argument("--length", type=float, default=None, help="target seconds (default: the middle of the format's window)")
    p.add_argument("--format", default="standard", help="named format in formats/preset.json: standard (50 to 60 s) or tight (30 to 40 s)")
    p.add_argument("--experiment", default=None, help="optional label for a paired test, recorded in brief, script and out/meta.json")
    p.add_argument("--into", default="films")
    p.set_defaults(fn=cmd_new)
    p = sub.add_parser("catalog")
    p.add_argument("--archetype")
    p.set_defaults(fn=cmd_catalog)
    for name, fn in (("check", cmd_check), ("diff", cmd_diff), ("scores", cmd_scores), ("deliver", cmd_deliver), ("status", cmd_status),
                     ("story-check", cmd_story_check), ("script-report", cmd_script_report),
                     ("cold-read", cmd_cold_read)):
        p = sub.add_parser(name)
        p.add_argument("film_dir")
        p.set_defaults(fn=fn)
        if name == "deliver":
            p.add_argument("--best-effort", action="store_true",
                           help="deliver even when gates fail or reviews are not green; writes out/DEFECTS.md")
            p.add_argument("--manual-review", metavar="NOTE",
                           help="a PERSON reviewed this cut (an agent's own check is not a manual review): replaces the fresh reviewer pass (gates must still pass); "
                                "the note, date and reviewer go to run_notes.md")
            p.add_argument("--reviewer", default="user", help="who did the manual review (default: user)")
            p.add_argument("--no-reviewer", action="store_true",
                           help="do not start the headless independent reviewer (the delivery log says so)")
            p.add_argument("--accept-open", metavar="ITEMS",
                           help="the owner accepts these open craft items (comma list) after the fix loop; every meaning item must be yes")
            p.add_argument("--accepted-by", default="owner", help="who accepted the open items (logged in run_notes.md)")
        if name == "scores":
            p.add_argument("--new-loop", action="store_true", help="this review starts a new fix loop (an owner-approved revise)")
    p = sub.add_parser("review", help="stage 7 headless: scoped re-review of changed scenes, meaning audit, flip votes")
    p.add_argument("film_dir")
    p.add_argument("--full", action="store_true", help="review every scene (default: only changed scenes and neighbours)")
    p.add_argument("--dry-run", action="store_true", help="show the scope, build the scoped pack and print the prompt; start nothing")
    p.add_argument("--new-loop", action="store_true", help="this review starts a new fix loop (an owner-approved revise)")
    p.set_defaults(fn=cmd_review)
    p = sub.add_parser("reviewer-check", help="tiny headless call: claude on PATH, signed in, credits, a file written comes back")
    p.set_defaults(fn=cmd_reviewer_check)
    p = sub.add_parser("budget", help="tokens spent per stage against the film's budget (exit 2 at 80%%, 3 at 100%%)")
    p.add_argument("film_dir")
    p.set_defaults(fn=cmd_budget)
    p = sub.add_parser("usage", help="record a subagent's token use under its stage in build/usage.json")
    p.add_argument("film_dir")
    p.add_argument("--stage", required=True, choices=("research", "story", "script", "storyboard", "motion", "sound", "review_fixes"))
    p.add_argument("--tokens", type=int, required=True)
    p.add_argument("--who", default="subagent")
    p.add_argument("--estimate", action="store_true", help="the tool reported nothing; this is an estimate")
    p.add_argument("--note", default="")
    p.set_defaults(fn=cmd_usage)
    p = sub.add_parser("plan-check", help="R21: neighbouring scenes contrast on location, scale, hue, move")
    p.add_argument("film_dir")
    p.set_defaults(fn=cmd_plan_check)
    p = sub.add_parser("numbers", help="R19: numbers on screen against facts.json (audit for films without declarations)")
    p.add_argument("film_dir")
    p.set_defaults(fn=cmd_numbers)
    p = sub.add_parser("tts")
    p.add_argument("film_dir")
    p.add_argument("--engine", default="auto")
    p.set_defaults(fn=cmd_tts)
    p = sub.add_parser("build")
    p.add_argument("film_dir")
    p.add_argument("--draft", action="store_true")
    p.add_argument("--engine", default="auto")
    p.add_argument("--no-reviewer-check", action="store_true", help="skip the reviewer-check after a full build")
    p.set_defaults(fn=cmd_build)
    p = sub.add_parser("tts-install")
    p.set_defaults(fn=cmd_tts_install)
    a = ap.parse_args()
    if getattr(a, "film_dir", None):
        if (Path(a.film_dir) / "local_archetypes").is_dir():
            sys.path.insert(0, str(ROOT))
            import archetypes
            names = archetypes.load_local(a.film_dir)
            print(f"local archetypes: {', '.join(names)}")
        from psl import set_film_overrides
        bp = Path(a.film_dir) / "brief.json"
        if bp.exists():
            ov = set_film_overrides(json.loads(bp.read_text(encoding="utf-8")))
            if ov:
                print(f"format overrides from brief.json: {ov}")
    a.fn(a)


if __name__ == "__main__":
    _reexec_in_venv()
    main()
