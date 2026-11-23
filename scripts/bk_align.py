"""bk_align: measured caption sync. Forced-style alignment of the narration stem with faster-whisper word timestamps,
matched to the script words, then a table of every number and the first word of every caption.
Usage: python scripts/bk_align.py FILM_DIR [--model tiny] [--out sync_table.md]
Runs on any Python that has faster-whisper (the kit venv does not need it)."""
import argparse, difflib, json, re
from pathlib import Path

NUM = re.compile(r"\d[\d,]*(?:\.\d+)?")


def norm(w):
    w = w.lower().replace("’", "'")
    w = re.sub(r"[^\w.,']", "", w).strip(".,'")
    return w.replace(",", "") if NUM.fullmatch(w) else w.replace(",", "")


def reveal_done(text, token, step=0.12):
    """Seconds after a label starts until `token` is drawn by the kit's word-by-word reveal (scene.reveal_text)."""
    words = text.upper().split(" ")
    k = next((i for i, w in enumerate(words) if w.startswith(token.upper())), 0)
    return k * step


def load16k(path):
    """Mono float32 at 16 kHz from a PCM wav, without PyAV (ffmpeg does the resampling)."""
    import subprocess
    import numpy as np
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(path), "-ac", "1", "-ar", "16000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--model", default="tiny")
    ap.add_argument("--out", default="sync_table.md")
    a = ap.parse_args()
    d = Path(a.film)
    tl = json.loads((d / "build" / "timeline.json").read_text(encoding="utf-8"))
    cues = json.loads((d / "build" / "cues.json").read_text(encoding="utf-8"))
    film = json.loads((d / "build" / "film.resolved.json").read_text(encoding="utf-8"))
    from faster_whisper import WhisperModel
    model = WhisperModel(a.model, device="cpu", compute_type="int8")
    prompt = " ".join(v["text"] for v in tl["voice"])
    segs, _ = model.transcribe(load16k(d / "audio" / "stems" / "voice.wav"), language="en", word_timestamps=True,
                               initial_prompt=prompt, vad_filter=False, beam_size=5)
    heard = [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]
    # match the whole script to the whole transcript, word by word
    exp = [(v["id"], k, w) for v in tl["voice"] for k, w in enumerate(v["text"].split())]
    A = [norm(w) for _, _, w in exp]
    B = [norm(w) for w, _, _ in heard]
    sm = difflib.SequenceMatcher(a=A, b=B, autojunk=False)
    t = [None] * len(exp)
    for i, j, n in sm.get_matching_blocks():
        for k in range(n):
            t[i + k] = (heard[j + k][1], heard[j + k][2], "matched")
    matched = sum(x is not None for x in t)
    # unmatched script words: interpolate inside their line between matched neighbours (marked "interp")
    lines = {v["id"]: v for v in tl["voice"]}
    for i, x in enumerate(t):
        if x is None:
            lid = exp[i][0]
            lo = next((t[j][1] for j in range(i - 1, -1, -1) if t[j] and exp[j][0] == lid), lines[lid]["speech"][0])
            hi_j = next((j for j in range(i + 1, len(t)) if t[j] and exp[j][0] == lid), None)
            hi = t[hi_j][0] if hi_j is not None else lines[lid]["speech"][1]
            t[i] = (lo, lo + max(0.05, (hi - lo) * 0.5), "interp")
    words = {}
    for (lid, k, w), x in zip(exp, t):
        words.setdefault(lid, []).append((w, x[0], x[1], x[2]))

    def spoken(lid, token, est=None):
        tok = norm(token)
        for w, s0, _, how in (words.get(lid, []) if NUM.fullmatch(tok) else []):   # a counter id is no spoken word
            if norm(w) == tok or (tok and norm(w).startswith(tok)):
                return s0, how
        nums = [(s0, how) for w, s0, _, how in words.get(lid, []) if NUM.fullmatch(norm(w))]   # a counter: its line's number
        if nums and est is not None:
            return min(nums, key=lambda p: abs(p[0] - est))
        return None, None

    rows, worst = [], 0.0
    capt = {(c["voice"], i): c for i, c in enumerate(cues["captions"])}
    for q in cues["cues"]:
        num = str(q["number"])
        tok = num if NUM.fullmatch(num.replace(",", "")) else None
        s0, how = spoken(q["voice"], num.split()[0], q.get("spoken_t"))
        if q.get("kind") == "caption":
            cap = next((c for c in cues["captions"] if c["voice"] == q["voice"] and num.replace(",", "") in
                        re.sub(r"[^\d.]", " ", c["text"].replace(",", "")).split()), None)
            shown = max(cap["t"], cap.get("reveal_t", cap["t"])) if cap else q["shown_t"]
            kind = "caption"
        else:
            sc = next(s for s in film["scenes"] if s["id"] == q["scene"])
            note = next((n for n in sc.get("annotations", []) if n.get("text") and n["text"].upper().startswith(num.upper()[:4])), None)
            shown = q["shown_t"] + (reveal_done(note["text"], note["text"].split()[0]) if note else 0.0)
            kind = "annotation"
        if s0 is None:
            rows.append((num, q["voice"], kind, "", f"{shown:.2f}", "", "word not found"))
            continue
        off = shown - s0
        worst = max(worst, abs(off))
        rows.append((num, q["voice"], kind, f"{s0:.2f}", f"{shown:.2f}", f"{off:+.2f}", ("yes" if abs(off) <= 0.5 else "NO") + ("" if how == "matched" else " (interp)")))
    first = []
    used = {}
    for c in cues["captions"]:
        fw = re.sub(r"[^\w.,]", "", c["text"].split()[0]).strip(",")
        lid = c["voice"]
        start_k = used.get(lid, 0)
        hit = None
        for k, (w, s0, _, how) in enumerate(words.get(lid, [])):
            if k >= start_k and (norm(w) == norm(fw) or norm(w).startswith(norm(fw))):
                hit = (k, w, s0, how)
                break
        if hit:
            used[lid] = hit[0] + 1
            off = c["t"] - hit[2]
            first.append((c["text"].replace("*", ""), lid, fw, f"{hit[2]:.2f}", f"{c['t']:.2f}", f"{off:+.2f}",
                          ("yes" if abs(off) <= 0.5 else "NO") + ("" if hit[3] == "matched" else " (interp)")))
        else:
            first.append((c["text"].replace("*", ""), lid, fw + " (not spoken)", "", f"{c['t']:.2f}", "", "n/a: caption word not in the line"))
    out = [f"## Caption-to-voice sync, measured (faster-whisper {a.model}, word timestamps on audio/stems/voice.wav)", "",
           f"Script words matched to heard words: {matched} of {len(exp)}; the rest are interpolated inside their line and marked (interp).",
           "Shown time: a caption number counts when its caption is fully drawn; a label number when the whole-word reveal has drawn it. Limit 0.5 s.", "",
           "| Number | Line | Kind | Spoken (s) | Shown (s) | Offset (s) | OK |", "|---|---|---|---|---|---|---|"]
    out += ["| " + " | ".join(r) + " |" for r in rows]
    out += ["", f"Maximum number offset: {worst:.2f} s", "", "First word of each caption against the moment that word is spoken:", "",
            "| Caption | Line | First word | Word spoken (s) | Caption on (s) | Offset (s) | OK |", "|---|---|---|---|---|---|---|"]
    out += ["| " + " | ".join(r) + " |" for r in first]
    (d / a.out).write_text("\n".join(out) + "\n", encoding="utf-8")
    (d / "build" / "aligned_words.json").write_text(json.dumps(
        {"engine": f"faster-whisper {a.model}", "lines": {lid: {"t": lines[lid]["t"], "dur": lines[lid]["dur"], "words": ws} for lid, ws in words.items()}},
        indent=1), encoding="utf-8")
    print(f"matched {matched}/{len(exp)} words; max number offset {worst:.2f} s; wrote {d / a.out}")


if __name__ == "__main__":
    main()
