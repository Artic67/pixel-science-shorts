#!/usr/bin/env python3
"""Calibrate the cold viewer (references/roles/cold_viewer.md) against real channel data. Kit session tool.

Channel data and working files stay outside the repository: the analytics folder (default ../video-analytics) holds
channel_stats.csv and retention_curves.csv; everything this script writes goes to <films>/_calibration/.

  bk_calibrate_cold.py packets  [--forecast a,b]     blind packets per film, anonymous ids in key.json
  bk_calibrate_cold.py split    [--seed n]           lock the tune and test split (before any prediction)
  bk_calibrate_cold.py features                      baseline features (title, script, YDIF, shot changes, subject size)
  bk_calibrate_cold.py predict  --mode A|B --version v0 --run 1 [--set tune|test|forecast]
  bk_calibrate_cold.py rank     --mode A|B --version v0 --run 1 [--set tune|test]
  bk_calibrate_cold.py score    --version v0 [--set tune|test]
  bk_calibrate_cold.py forecast --version v1 --mode A                 forecasts.json for unscored films

Cold viewers and the frame-0 describer run as fresh headless sessions (`claude -p`) in an empty temp folder that holds
only their packet files. Mode A gets no tools (the text is in the prompt); mode B gets Read for its three images. Role
versions live in _calibration/versions/<name>.md; v0 is copied from the kit's cold_viewer.md on first use."""
import argparse
import csv
import json
import math
import random
import re
import shutil
import statistics
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

KIT = Path(__file__).resolve().parents[1]
ROOT = KIT.parent
if str(KIT / "scripts") not in sys.path:
    sys.path.insert(0, str(KIT / "scripts"))
GAMING = "gaming"
WPS = 2.7                      # words per second when a film has no timeline
DIFF_PAIR = 3.0                # pairwise accuracy: real stay rates must differ by this many points

FEED_TASK = """You are the cold viewer of the role file below. Use its persona and its rules; ignore its pass structure
and its output format. This is a feed forecast: the Short described here shows up in the Shorts feed of a viewer who
did not search for it. Predict how real feed viewers respond, from what they would see and hear.

Definitions:
- stay_pct: of 100 feed viewers who get this Short on screen, how many keep watching instead of swiping away in the
  first seconds (0 to 100).
- retention_pct: of the viewers who stayed, the share still watching at 3 s, at 10 s, at half the runtime and at the
  end. Replays can push early values a little above 100.
- biggest_drop: the second where the most of those viewers leave, the voice line playing then, and why.
- swipe_second: the second a typical viewer who stayed would swipe away, or the runtime if they would finish.
- hook_ok: true if the opening would stop your thumb.

Return only this JSON, no prose before or after it:
{"stay_pct": 0, "stay_reason": "one line",
 "retention_pct": {"3s": 0, "10s": 0, "50pct": 0, "end": 0},
 "biggest_drop": {"second": 0, "line_id": "v3", "reason": "one line"},
 "swipe_second": 0,
 "hook_ok": true}
"""

RANK_TASK = """You are the cold viewer of the role file below. Use its persona and its rules; ignore its pass structure
and its output format. Below are {n} Shorts as they first appear in the feed: the title under the video, what is on
screen at 0.0 s and the first spoken line with its caption. Rank all of them by how many scrolling viewers would stop
and keep watching, the strongest first. Judge each one alone; the order they are listed in means nothing.

Return only this JSON: {{"ranking": [{example}], "notes": "one line"}}
"""

DESCRIBE = """Read the image {path}. It is frame 0 of a vertical video. Write exactly two plain sentences that describe
what is on screen: the main object or figure, its size and place in the frame, any text, and the main colours. Do not
judge quality, appeal or style. Output the two sentences only."""


# ---------------------------------------------------------------- data
def fnum(x):
    try:
        return float(x)
    except (TypeError, ValueError):
        return None


def load_stats(path):
    with open(path, encoding="utf-8") as f:
        return {r["slug"]: r for r in csv.DictReader(f)}


def usable(row):
    """A row counts for the stay rate when it has one and is not marked too young."""
    return fnum(row.get("stayed_to_watch_pct")) is not None and not str(row.get("data_quality", "")).startswith("too_young")


def load_curves(path):
    """-> {slug: [(pct_of_runtime, second, retention_pct), ...]} in runtime order."""
    out = {}
    with open(path, encoding="utf-8") as f:
        for r in csv.DictReader(f):
            out.setdefault(r["slug"], []).append((float(r["pct_of_runtime"]), float(r["second"]), float(r["retention_pct"])))
    return {k: sorted(v) for k, v in out.items()}


def steepest_segment(curve):
    """Index (0..n-2) of the 10% segment with the largest fall."""
    drops = [curve[i][2] - curve[i + 1][2] for i in range(len(curve) - 1)]
    return max(range(len(drops)), key=lambda i: drops[i])


def drop_hit(second, duration, curve):
    """True when the predicted second falls in the steepest segment or a neighbouring one."""
    if second is None or not duration:
        return False
    seg = min(len(curve) - 2, max(0, int(10 * float(second) / float(duration))))
    return abs(seg - steepest_segment(curve)) <= 1


# ---------------------------------------------------------------- statistics
def ranks(xs):
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    r = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            r[order[k]] = (i + j) / 2 + 1
        i = j + 1
    return r


def pearson(a, b):
    if len(a) < 3:
        return None
    ma, mb = statistics.fmean(a), statistics.fmean(b)
    sa = math.sqrt(sum((x - ma) ** 2 for x in a))
    sb = math.sqrt(sum((y - mb) ** 2 for y in b))
    if sa == 0 or sb == 0:
        return 0.0
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / (sa * sb)


def spearman(a, b):
    return pearson(ranks(a), ranks(b)) if len(a) >= 3 else None


def pairwise(pred, real, gap=DIFF_PAIR):
    """Share of pairs with |real difference| >= gap that the prediction orders correctly (a predicted tie scores 0.5)."""
    ok = n = 0
    for i in range(len(real)):
        for j in range(i + 1, len(real)):
            if abs(real[i] - real[j]) < gap:
                continue
            n += 1
            d = (pred[i] - pred[j]) * (real[i] - real[j])
            ok += 1 if d > 0 else 0.5 if d == 0 else 0
    return ok / n if n else None


def top_bottom_hits(pred, real, k):
    """Films the prediction puts in the real top k plus those it puts in the real bottom k (0 to 2k)."""
    by_p = sorted(range(len(pred)), key=lambda i: -pred[i])
    by_r = sorted(range(len(real)), key=lambda i: -real[i])
    return len(set(by_p[:k]) & set(by_r[:k])) + len(set(by_p[-k:]) & set(by_r[-k:]))


def random_band(n, trials=1000, seed=0):
    rng = random.Random(seed)
    base = list(range(n))
    vals = []
    for _ in range(trials):
        p = base[:]
        rng.shuffle(p)
        vals.append(spearman(p, base))
    vals.sort()
    return {"p05": round(vals[int(0.05 * trials)], 2), "p95": round(vals[int(0.95 * trials) - 1], 2),
            "mean": round(statistics.fmean(vals), 2)}


def loo_feature(xs, ys):
    """Leave-one-out with one feature: the sign is fitted on the other films, the held-out film scores sign * x.
    Returns the Spearman of those scores against ys."""
    scores = []
    for i in range(len(xs)):
        rx = [x for j, x in enumerate(xs) if j != i]
        ry = [y for j, y in enumerate(ys) if j != i]
        s = spearman(rx, ry) or 0.0
        scores.append((1 if s >= 0 else -1) * xs[i])
    return spearman(scores, ys)


def split_films(stay, seed, test_n=4):
    """Stratified split: sort by stay rate, cut into test_n quartile groups, draw one test film from each."""
    order = sorted(stay, key=lambda s: -stay[s])
    rng = random.Random(seed)
    groups = [order[round(i * len(order) / test_n):round((i + 1) * len(order) / test_n)] for i in range(test_n)]
    test = [rng.choice(g) for g in groups]
    return [s for s in order if s not in test], test


# ---------------------------------------------------------------- film files
def read_json(p):
    return json.loads(Path(p).read_text(encoding="utf-8"))


def film_title(slug, row, fdir):
    if row and row.get("title"):
        return re.sub(r"\s*\(title not in the CSV\)\s*$", "", row["title"]).strip()
    for name, keys in (("story.json", ("package", "title")), ("script.json", ("title",)), ("film.json", ("title",))):
        p = fdir / name
        if p.exists():
            d = read_json(p)
            for k in keys:
                d = d.get(k) if isinstance(d, dict) else None
            if d:
                return str(d)
    return slug


def line_captions(v):
    caps = [c.get("text", "") for c in v.get("captions") or []] or ([v["caption"]] if v.get("caption") else [])
    return [c.replace("*", "").strip() for c in caps if c]


def script_lines(fdir):
    """-> (lines [(id, start_s, text, captions)], runtime_s, estimated)."""
    lines = read_json(fdir / "script.json").get("lines") or []
    tlp = fdir / "build" / "timeline.json"
    at, dur, est = {}, None, True
    if tlp.exists():
        tl = read_json(tlp)
        at = {x["id"]: x["speech"][0] for x in tl.get("voice") or [] if x.get("speech")}
        dur, est = tl.get("duration"), not at
    out, t = [], 0.3
    for v in lines:
        start = at.get(v["id"], t)
        out.append((v["id"], float(start), v.get("text", ""), line_captions(v)))
        t = start + len(v.get("text", "").split()) / WPS + 0.4
    return out, float(dur or t), est


def video_path(fdir):
    for p in (fdir / "out" / "film.mp4", fdir / "build" / "film.mp4"):
        if p.exists():
            return p
    return None


def ffmpeg(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def write_media(video, pdir, runtime):
    ffmpeg("-i", str(video), "-frames:v", "1", "-vf", "scale=540:-2", str(pdir / "frame0.png"))
    ffmpeg("-t", "3", "-i", str(video), "-frames:v", "1", "-vf", "fps=4,scale=180:-2,tile=6x2", str(pdir / "open_strip.png"))
    cols = 10
    rows = max(1, math.ceil(runtime / cols))
    ffmpeg("-i", str(video), "-frames:v", "1", "-vf", f"fps=1,scale=120:-2,tile={cols}x{rows}", str(pdir / "sheet.png"))


# ---------------------------------------------------------------- headless sessions
def claude(prompt, files=(), tools="", model="opus", timeout=600):
    """Run a fresh headless session in an empty temp folder holding copies of `files`. -> (text, usage dict)."""
    from psl import headless                          # native claude.exe over the npm .cmd shim (newline-safe)
    exe = headless.find_claude()
    if exe is None:
        raise RuntimeError("the claude CLI is not on PATH")
    with tempfile.TemporaryDirectory(prefix="cold_") as td:
        for f in files:
            shutil.copy(f, Path(td) / Path(f).name)
        prompt = prompt.replace("{TMP}", td.replace("\\", "/"))
        cmd = [exe, "-p", "--model", model, "--tools", tools, "--no-session-persistence", "--output-format", "json",
               "--strict-mcp-config", "--disable-slash-commands",
               "--system-prompt", "You are a test subject in a media study. Follow the task exactly."]
        if tools:
            cmd += ["--allowedTools", tools, "--add-dir", td]
        r = subprocess.run(cmd, input=prompt, cwd=td, capture_output=True, text=True, timeout=timeout,
                           encoding="utf-8", errors="replace")
    try:
        d = json.loads(r.stdout)
    except json.JSONDecodeError:
        raise RuntimeError(f"claude exited {r.returncode}: {(r.stdout + r.stderr)[-300:]}")
    if d.get("is_error"):
        raise RuntimeError(f"claude error: {str(d.get('result'))[:300]}")
    u = d.get("usage") or {}
    tok = sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens",
                                             "output_tokens"))
    ctx = [sum(int(it.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens"))
           + int(it.get("output_tokens") or 0) for it in u.get("iterations") or []]
    return d.get("result") or "", {"tokens": tok, "peak_context": max(ctx) if ctx else tok, "turns": d.get("num_turns")}


def parse_json(text):
    m = re.search(r"\{.*\}", text, re.S)
    if not m:
        raise ValueError("no JSON in the answer")
    return json.loads(m.group(0))


def valid_prediction(p):
    r = p.get("retention_pct") or {}
    return (fnum(p.get("stay_pct")) is not None and all(fnum(r.get(k)) is not None for k in ("3s", "10s", "50pct", "end"))
            and fnum((p.get("biggest_drop") or {}).get("second")) is not None)


# ---------------------------------------------------------------- work folder
class Work:
    def __init__(self, a):
        self.films = Path(a.films)
        self.data = Path(a.analytics)
        self.dir = self.films / "_calibration"
        self.key_path = self.dir / "key.json"
        self.model = getattr(a, "model", "opus")

    def key(self):
        return read_json(self.key_path) if self.key_path.exists() else {}

    def save_key(self, k):
        self.dir.mkdir(parents=True, exist_ok=True)
        self.key_path.write_text(json.dumps(k, indent=1), encoding="utf-8")

    def stats(self):
        return load_stats(self.data / "channel_stats.csv")

    def curves(self):
        return load_curves(self.data / "retention_curves.csv")

    def packet(self, pid):
        return self.dir / "packets" / pid

    def role(self, version):
        p = self.dir / "versions" / f"{version}.md"
        if not p.exists():
            if version != "v0":
                raise SystemExit(f"no role file {p}")
            p.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(KIT / "references" / "roles" / "cold_viewer.md", p)
        return p.read_text(encoding="utf-8")

    def ids(self, which):
        k = self.key()
        if which == "all":
            return sorted(k["ids"].values())
        if which == "forecast":
            return [k["ids"][s] for s in k.get("forecast", [])]
        if "split" not in k:
            raise SystemExit("run split first")
        return [k["ids"][s] for s in k["split"][which]]


# ---------------------------------------------------------------- commands
def cmd_packets(a):
    w = Work(a)
    stats = w.stats()
    key = w.key() or {"seed": a.seed, "ids": {}, "forecast": []}
    rng = random.Random(f"ids-{key['seed']}")
    forecast = [s for s in (a.forecast.split(",") if a.forecast else []) if s]
    slugs = [s for s in stats if (w.films / s).is_dir()] + [s for s in forecast if s not in stats]
    key["forecast"] = sorted(set(key.get("forecast", [])) | {s for s in forecast if s not in stats}
                             | {s for s, r in stats.items() if not usable(r) and (w.films / s).is_dir()})
    for slug in sorted(slugs):
        while slug not in key["ids"]:
            pid = "p" + "".join(rng.choice("0123456789abcdef") for _ in range(5))
            if pid not in key["ids"].values():
                key["ids"][slug] = pid
    w.save_key(key)
    for slug in sorted(slugs):
        fdir, pdir = w.films / slug, w.packet(key["ids"][slug])
        pdir.mkdir(parents=True, exist_ok=True)
        lines, runtime, est = script_lines(fdir)
        title = film_title(slug, stats.get(slug), fdir)
        lid, _, text, caps = lines[0]
        (pdir / "package.txt").write_text(
            f"Title shown under the Short in the feed:\n  {title}\n\nFirst spoken line ({lid}):\n  \"{text}\"\n"
            f"  caption: {' / '.join(caps)}\n", encoding="utf-8")
        body = [f"Runtime: {runtime:.0f} s" + (" (line times estimated from word counts)" if est else ""), ""]
        for lid, t, text, caps in lines:
            body.append(f"[{t:.1f} s] {lid}: \"{text}\"\n    captions: {' / '.join(caps)}")
        (pdir / "script.txt").write_text("\n".join(body) + "\n", encoding="utf-8")
        vid = video_path(fdir)
        if vid and not a.no_media and not (pdir / "sheet.png").exists():
            write_media(vid, pdir, runtime)
        if (pdir / "frame0.png").exists() and not (pdir / "frame0.txt").exists() and not a.no_describe:
            text, _ = claude(DESCRIBE.format(path="{TMP}/frame0.png"), [pdir / "frame0.png"], tools="Read", model=w.model)
            (pdir / "frame0.txt").write_text(text.strip() + "\n", encoding="utf-8")
        print(f"packet {key['ids'][slug]}: {'media' if vid else 'no video'}, {len(lines)} lines")


def cmd_split(a):
    w = Work(a)
    key = w.key()
    if "split" in key and not a.force:
        raise SystemExit(f"split already locked at {key['split']['locked']}")
    stats = w.stats()
    stay = {s: float(r["stayed_to_watch_pct"]) for s, r in stats.items() if usable(r) and s in key["ids"]}
    tune, test = split_films(stay, a.seed)
    key["split"] = {"seed": a.seed, "locked": datetime.now().isoformat(timespec="seconds"), "tune": tune, "test": test}
    w.save_key(key)
    print(f"split locked: tune {len(tune)}, test {len(test)}: {', '.join(test)}")


def _mean_ydif_and_cuts(video):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf",
                        "scale=270:480,signalstats,metadata=print:key=lavfi.signalstats.YDIF:file=-", "-f", "null", "-"],
                       capture_output=True, text=True)
    yd = [float(x) for x in re.findall(r"YDIF=([\d.]+)", r.stdout)]
    r2 = subprocess.run(["ffmpeg", "-v", "error", "-i", str(video), "-vf",
                         "scale=270:480,select='gt(scene,0.3)',metadata=print:file=-", "-f", "null", "-"],
                        capture_output=True, text=True)
    return (statistics.fmean(yd) if yd else None), len(re.findall(r"pts_time", r2.stdout))


CONCRETE = re.compile(r"\b(you|your|ball|tower|metal|metals|magnet|rain|raindrop|cloud|sun|moon|rope|battery|water|"
                      r"snowflake|clock|pendulum|ice|window|plane|bomb|car|building|skyscraper|light)s?\b", re.I)


def film_features(fdir, title, lines, runtime):
    head = title.split("#")[0].strip()
    words = " ".join(t for _, _, t, _ in lines)
    f = {"title_len": len(head),
         "concrete_or_you_35": 1 if CONCRETE.search(head[:35]) else 0,
         "hook_words": len(lines[0][2].split()),
         "numbers": len(re.findall(r"\d[\d,.]*", words)),
         "total_words": len(words.split())}
    qc = fdir / "review" / "qc_report.json"
    if qc.exists():
        m = re.search(r"\('s1[a-z]?', [\d.]+, (\d+),", json.dumps(read_json(qc)))
        f["subject_px_s1"] = int(m.group(1)) if m else None
    vid = video_path(fdir)
    if vid:
        yd, cuts = _mean_ydif_and_cuts(vid)
        f["ydif"] = round(yd, 3) if yd is not None else None
        f["cuts_per_min"] = round(60 * cuts / runtime, 2)
    return f


def cmd_features(a):
    w = Work(a)
    key, stats = w.key(), w.stats()
    out = {}
    for slug in key["ids"]:
        fdir = w.films / slug
        lines, runtime, _ = script_lines(fdir)
        out[slug] = film_features(fdir, film_title(slug, stats.get(slug), fdir), lines, runtime)
        print(slug, out[slug])
    (w.dir / "features.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


def feed_prompt(role, pdir, mode):
    parts = [FEED_TASK, "ROLE FILE\n" + role, "THE SHORT", (pdir / "package.txt").read_text(encoding="utf-8")]
    if (pdir / "frame0.txt").exists():
        parts.append("Frame 0 (what is on screen at 0.0 s):\n  " + (pdir / "frame0.txt").read_text(encoding="utf-8").strip())
    parts.append("Full timed script (voice lines with their captions):\n" + (pdir / "script.txt").read_text(encoding="utf-8"))
    files = []
    if mode == "B":
        files = [pdir / n for n in ("frame0.png", "open_strip.png", "sheet.png")]
        parts.append("Also look at three images before you answer, reading all three with the Read tool in one step "
                     "(three Read calls in the same message): {TMP}/frame0.png (frame 0), "
                     "{TMP}/open_strip.png (the first 3 s at 4 frames per second, left to right, then the next row) and "
                     "{TMP}/sheet.png (one frame per second of the whole film, left to right, then the next row).")
    return "\n\n".join(parts), files


def _one_prediction(w, role, pid, mode, out):
    if out.exists():
        return pid, "cached"
    prompt, files = feed_prompt(role, w.packet(pid), mode)
    last = None
    for _ in range(3):
        try:
            text, use = claude(prompt, files, tools="Read" if mode == "B" else "", model=w.model)
            p = parse_json(text)
            if valid_prediction(p):
                p["_usage"] = use
                out.write_text(json.dumps(p, indent=1), encoding="utf-8")
                return pid, use["tokens"]
            last = "invalid fields"
        except (ValueError, RuntimeError, subprocess.TimeoutExpired) as e:
            last = str(e)
    return pid, f"failed: {last}"


def cmd_predict(a):
    w = Work(a)
    role = w.role(a.version)
    od = w.dir / "runs" / a.version / a.mode / str(a.run)
    od.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(a.jobs) as ex:
        futs = [ex.submit(_one_prediction, w, role, pid, a.mode, od / f"{pid}.json") for pid in w.ids(a.set)]
        for f in futs:
            print("predict", a.version, a.mode, a.run, *f.result())


def cmd_rank(a):
    w = Work(a)
    role = w.role(a.version)
    pids = w.ids(a.set)
    rng = random.Random(f"rank-{a.set}-{a.run}")
    order = pids[:]
    rng.shuffle(order)
    labels = [chr(65 + i) for i in range(len(order))]
    items, files = [], []
    with tempfile.TemporaryDirectory(prefix="rankimg_") as td:
        for lab, pid in zip(labels, order):
            pdir = w.packet(pid)
            pkg = (pdir / "package.txt").read_text(encoding="utf-8").replace("Title shown under the Short in the feed:", "Title:")
            pkg = re.sub(r"First spoken line \(v?\w+\):", "First spoken line:", pkg)
            block = f"SHORT {lab}\n{pkg.strip()}"
            if a.mode == "A":
                block += "\n  Frame 0: " + (pdir / "frame0.txt").read_text(encoding="utf-8").strip()
            else:
                img = Path(td) / f"{lab}.png"
                shutil.copy(pdir / "frame0.png", img)
                files.append(img)
                block += f"\n  Frame 0: read the image {{TMP}}/{lab}.png"
            items.append(block)
        ex = ", ".join(f'"{x}"' for x in labels[:3]) + ", ..."
        prompt = RANK_TASK.format(n=len(order), example=ex) + "\nROLE FILE\n" + role + "\n\nTHE SHORTS\n\n" + "\n\n".join(items)
        if a.mode == "B":
            prompt += "\n\nRead all the frame images in one step (every Read call in the same message), then answer."
        text, use = claude(prompt, files, tools="Read" if a.mode == "B" else "", model=w.model)
    got = parse_json(text)
    ranking = [str(x).strip().upper()[:1] for x in got.get("ranking", [])]
    if sorted(ranking) != sorted(labels):
        raise SystemExit(f"bad ranking {ranking}")
    od = w.dir / "ranks" / a.version / a.mode / a.set
    od.mkdir(parents=True, exist_ok=True)
    res = {"order": order, "ranking": ranking, "position": {order[labels.index(l)]: i + 1 for i, l in enumerate(ranking)},
           "notes": got.get("notes", ""), "_usage": use}
    (od / f"{a.run}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print("rank", a.version, a.mode, a.set, a.run, use["tokens"], "tokens")


# ---------------------------------------------------------------- scoring
def run_metrics(preds, truth, curves, k):
    """preds: {slug: prediction}. truth: {slug: stats row}. -> metrics for one run."""
    S = sorted(preds)
    stay = [float(truth[s]["stayed_to_watch_pct"]) for s in S]
    ps = [float(preds[s]["stay_pct"]) for s in S]
    m = {"n": len(S), "H_spearman": spearman(ps, stay), "H_pairwise": pairwise(ps, stay),
         "H_topbottom": top_bottom_hits(ps, stay, k)}
    sci = [i for i, s in enumerate(S) if truth[s].get("topic_type") != GAMING]
    m["H_spearman_science"] = spearman([ps[i] for i in sci], [stay[i] for i in sci])
    B = [s for s in S if s in curves and fnum(truth[s].get("ret_10s")) is not None]
    m["nB"] = len(B)
    if len(B) >= 3:
        for key, col in (("10s", "ret_10s"), ("50pct", "ret_50pct")):
            p = [float(preds[s]["retention_pct"][key]) for s in B]
            r = [float(truth[s][col]) for s in B]
            m[f"B_spearman_{key}"] = spearman(p, r)
            m[f"B_mae_{key}"] = statistics.fmean(abs(x - y) for x, y in zip(p, r))
        m["B_drop_hit"] = statistics.fmean(1.0 if drop_hit(preds[s]["biggest_drop"]["second"],
                                                              truth[s]["duration_s"], curves[s]) else 0.0 for s in B)
        m["B_spearman_50pct_vs_avgpct"] = spearman([float(preds[s]["retention_pct"]["50pct"]) for s in B],
                                                   [float(truth[s]["avg_pct_viewed"]) for s in B])
    return m


def rank_metrics(pos, truth):
    S = sorted(pos)
    stay = [float(truth[s]["stayed_to_watch_pct"]) for s in S]
    score = [-pos[s] for s in S]
    sci = [i for i, s in enumerate(S) if truth[s].get("topic_type") != GAMING]
    return {"H_rank_spearman": spearman(score, stay), "H_rank_pairwise": pairwise(score, stay),
            "H_rank_spearman_science": spearman([score[i] for i in sci], [stay[i] for i in sci])}


def summarize(runs):
    keys = sorted({k for r in runs for k in r if not k.startswith("n")})
    out = {}
    for k in keys:
        v = [r[k] for r in runs if r.get(k) is not None]
        if v:
            out[k] = {"mean": round(statistics.fmean(v), 3), "min": round(min(v), 3), "max": round(max(v), 3), "runs": len(v)}
    return out


def baselines(feats, truth, curves, train, test):
    """Simple-feature baselines: on the tune set, leave-one-out with one feature; on the test set, the sign comes from
    the tune set. Also a constant drop guess at 15% of runtime."""
    out = {"random_band": {"tune": random_band(len(train)), "test": random_band(len(test))}, "features": {}}
    names = sorted({k for f in feats.values() for k, v in f.items() if v is not None})
    targets = {"stay": "stayed_to_watch_pct", "ret_10s": "ret_10s", "ret_50pct": "ret_50pct", "avg_pct": "avg_pct_viewed"}
    for name in names:
        row = {}
        for tname, col in targets.items():
            tr = [s for s in train if feats[s].get(name) is not None and fnum(truth[s].get(col)) is not None]
            te = [s for s in test if feats[s].get(name) is not None and fnum(truth[s].get(col)) is not None]
            if len(tr) >= 4:
                row[f"{tname}_tune_loo"] = loo_feature([feats[s][name] for s in tr], [float(truth[s][col]) for s in tr])
                sign = 1 if (spearman([feats[s][name] for s in tr], [float(truth[s][col]) for s in tr]) or 0) >= 0 else -1
                if len(te) >= 3:
                    row[f"{tname}_test"] = spearman([sign * feats[s][name] for s in te], [float(truth[s][col]) for s in te])
            if tname == "stay" and len(tr) >= 4:
                ys = [float(truth[s][col]) for s in tr]
                loo = []
                for i in range(len(tr)):
                    rx = [feats[s][name] for j, s in enumerate(tr) if j != i]
                    ry = [y for j, y in enumerate(ys) if j != i]
                    loo.append((1 if (spearman(rx, ry) or 0) >= 0 else -1) * feats[tr[i]][name])
                row["stay_tune_pairwise"] = pairwise(loo, ys)
        out["features"][name] = {k: (round(v, 3) if v is not None else None) for k, v in row.items()}
    for which, films in (("tune", train), ("test", test)):
        B = [s for s in films if s in curves]
        out.setdefault("drop_at_15pct", {})[which] = (statistics.fmean(
            1.0 if drop_hit(0.15 * float(truth[s]["duration_s"]), truth[s]["duration_s"], curves[s]) else 0.0 for s in B)
            if B else None)
    return out


def cmd_score(a):
    w = Work(a)
    key, truth, curves = w.key(), w.stats(), w.curves()
    inv = {v: s for s, v in key["ids"].items()}
    films = key["split"][a.set]
    k = 3 if len(films) >= 8 else 1
    res = {"version": a.version, "set": a.set, "n": len(films), "top_bottom_k": k, "modes": {}}
    for mode in ("A", "B"):
        base = w.dir / "runs" / a.version / mode
        runs = []
        for rd in sorted(base.glob("*")) if base.exists() else []:
            preds = {inv[p.stem]: read_json(p) for p in rd.glob("*.json") if inv.get(p.stem) in films}
            if len(preds) == len(films):
                runs.append(run_metrics(preds, truth, curves, k))
        rk = w.dir / "ranks" / a.version / mode / a.set
        rruns = [rank_metrics({inv[p]: v for p, v in read_json(f)["position"].items()}, truth)
                 for f in sorted(rk.glob("*.json"))] if rk.exists() else []
        res["modes"][mode] = {"runs": len(runs), "rank_runs": len(rruns), "metrics": summarize(runs + rruns)}
    fp = w.dir / "features.json"
    if fp.exists():
        res["baselines"] = baselines(read_json(fp), truth, curves, key["split"]["tune"], key["split"]["test"])
    sd = w.dir / "scores"
    sd.mkdir(parents=True, exist_ok=True)
    (sd / f"{a.version}_{a.set}.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    md = [f"# {a.version} on the {a.set} set (n = {len(films)})", "", "| metric | mode A | mode B |", "|---|---|---|"]
    names = sorted(set(res["modes"]["A"]["metrics"]) | set(res["modes"]["B"]["metrics"]))
    for n in names:
        cells = []
        for mode in ("A", "B"):
            v = res["modes"][mode]["metrics"].get(n)
            cells.append(f"{v['mean']:.2f} ({v['min']:.2f} to {v['max']:.2f})" if v else "")
        md.append(f"| {n} | {cells[0]} | {cells[1]} |")
    (sd / f"{a.version}_{a.set}.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


def cmd_forecast(a):
    w = Work(a)
    key, stats = w.key(), w.stats()
    out = {"made": datetime.now().isoformat(timespec="seconds"), "version": a.version, "mode": a.mode, "films": {}}
    for slug in key.get("forecast", []):
        pid = key["ids"][slug]
        vals = []
        for rd in sorted((w.dir / "runs" / a.version / a.mode).glob("*")):
            p = rd / f"{pid}.json"
            if p.exists():
                vals.append(read_json(p))
        if not vals:
            continue
        mean = lambda xs: round(statistics.fmean(xs), 1)
        out["films"][slug] = {
            "stay_pct": mean([float(v["stay_pct"]) for v in vals]),
            "stay_pct_range": [min(float(v["stay_pct"]) for v in vals), max(float(v["stay_pct"]) for v in vals)],
            "retention_pct": {k: mean([float(v["retention_pct"][k]) for v in vals]) for k in ("3s", "10s", "50pct", "end")},
            "biggest_drop_second": mean([float(v["biggest_drop"]["second"]) for v in vals]),
            "runs": len(vals), "uploaded": slug in stats}
    (w.dir / "forecasts.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps(out, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--films", default=str(ROOT / "films"))
    ap.add_argument("--analytics", default=str(ROOT / "video-analytics"))
    ap.add_argument("--model", default="opus")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("packets")
    p.add_argument("--seed", type=int, default=20261204)
    p.add_argument("--forecast", default="")
    p.add_argument("--no-media", action="store_true")
    p.add_argument("--no-describe", action="store_true")
    p = sub.add_parser("split")
    p.add_argument("--seed", type=int, default=20261204)
    p.add_argument("--force", action="store_true")
    sub.add_parser("features")
    for name in ("predict", "rank"):
        p = sub.add_parser(name)
        p.add_argument("--mode", choices=("A", "B"), required=True)
        p.add_argument("--version", required=True)
        p.add_argument("--run", type=int, required=True)
        p.add_argument("--set", default="tune", choices=("tune", "test", "forecast", "all"))
        p.add_argument("--jobs", type=int, default=4)
    p = sub.add_parser("score")
    p.add_argument("--version", required=True)
    p.add_argument("--set", default="tune", choices=("tune", "test"))
    p = sub.add_parser("forecast")
    p.add_argument("--version", required=True)
    p.add_argument("--mode", default="A", choices=("A", "B"))
    a = ap.parse_args(argv)
    {"packets": cmd_packets, "split": cmd_split, "features": cmd_features, "predict": cmd_predict, "rank": cmd_rank,
     "score": cmd_score, "forecast": cmd_forecast}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
