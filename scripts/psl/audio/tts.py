"""Narration. Default engine: OpenRouter speech endpoint (PCM 24 kHz mono 16-bit). Fallback: Kokoro-82M, local.

One file per voice line: <film>/audio/voice/<id>.wav (48 kHz mono 16-bit, silence trimmed to a short pad).
A line is synthesized again only when its text, voice, model or instructions change (hash in voice.json), so a
revision that leaves the script alone costs no TTS calls.

Licences of the local fallback (installed by the user on request, never bundled here):
  kokoro-onnx (wrapper)       MIT          https://github.com/thewh1teagle/kokoro-onnx
  Kokoro-82M (model weights)  Apache-2.0   https://huggingface.co/hexgrad/Kokoro-82M
  espeak-ng (phonemizer the wrapper loads as a separate library)  GPL-3.0
"""
import hashlib
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import numpy as np

from .. import preset, read_json, write_json
from . import SR, db, read_wav, resample, write_wav

MODELS_DIR = Path(os.environ.get("PIXELSCI_HOME") or Path.home() / ".pixelsci") / "models"
KOKORO_FILES = {
    "kokoro-v1.0.onnx": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx",
    "voices-v1.0.bin": "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin",
}


class TTSError(RuntimeError):
    pass


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A request that carries a key is never followed to another address."""

    def redirect_request(self, *a, **k):
        return None


def _key():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    import keys
    return keys.get("OPENROUTER_API_KEY")


def openrouter(text, cfg, retries=4):
    """-> (float32 mono, sample rate). Raises TTSError with the server's message, never with the key."""
    key = _key()
    if not key:
        raise TTSError("OPENROUTER_API_KEY is not set (python scripts/keys.py set OPENROUTER_API_KEY)")
    body = {"model": cfg["model"], "input": text, "voice": cfg["voice"], "response_format": cfg.get("response_format", "pcm")}
    if cfg.get("instructions"):
        body["instructions"] = cfg["instructions"]
    req = urllib.request.Request(cfg["url"], data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json",
                                          "X-Title": "pixel-science-shorts"})
    opener = urllib.request.build_opener(_NoRedirect)
    last = ""
    for attempt in range(retries):
        try:
            with opener.open(req, timeout=180) as r:
                ctype = r.headers.get("Content-Type", "")
                data = r.read()
            if "json" in ctype:
                raise TTSError("speech endpoint answered with JSON, not audio: " + data[:300].decode("utf-8", "replace"))
            rate = cfg.get("sample_rate", 24000)
            for part in ctype.split(";"):
                if part.strip().startswith("rate="):
                    rate = int(part.split("=")[1])
            if len(data) < 2000:
                raise TTSError(f"speech endpoint returned only {len(data)} bytes")
            return np.frombuffer(data[:len(data) // 2 * 2], dtype="<i2").astype(np.float32) / 32768.0, rate
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: " + e.read()[:300].decode("utf-8", "replace")
            if e.code not in (408, 429, 500, 502, 503, 504):
                break
        except (urllib.error.URLError, TimeoutError) as e:
            last = f"network: {e}"
        time.sleep(2.0 * (attempt + 1))
    raise TTSError("OpenRouter speech failed: " + last)


_KOKORO = None


def kokoro_ready():
    try:
        import kokoro_onnx  # noqa: F401
    except ImportError:
        return False
    return all((MODELS_DIR / n).exists() for n in KOKORO_FILES)


def install_kokoro(log=print):
    """pip install kokoro-onnx into this Python and download the model files (about 340 MB) to ~/.pixelsci/models."""
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "kokoro-onnx"], check=True)
    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    for name, url in KOKORO_FILES.items():
        dst = MODELS_DIR / name
        if not dst.exists():
            log(f"downloading {name} ...")
            tmp = str(dst) + ".part"
            urllib.request.urlretrieve(url, tmp)
            os.replace(tmp, dst)
    log(f"Kokoro ready in {MODELS_DIR}")


def kokoro(text, cfg):
    global _KOKORO
    if not kokoro_ready():
        raise TTSError("local fallback is not installed: python scripts/psci.py tts-install")
    if _KOKORO is None:
        from kokoro_onnx import Kokoro
        _KOKORO = Kokoro(str(MODELS_DIR / "kokoro-v1.0.onnx"), str(MODELS_DIR / "voices-v1.0.bin"))
    samples, rate = _KOKORO.create(text, voice=cfg.get("voice", "am_michael"), speed=float(cfg.get("speed", 1.05)), lang="en-us")
    return np.asarray(samples, dtype=np.float32), rate


def trim(a, sr, pad=0.04, floor_db=-42.0):
    """Cut leading and trailing silence down to a short pad. -> (clip, lead s, trail s) of what remains."""
    win = int(sr * 0.01)
    n = len(a) // win
    if n < 3:
        return a, 0.0, 0.0
    rms = np.sqrt((a[:n * win].reshape(n, win) ** 2).mean(1))
    loud = np.where(db(rms) > max(floor_db, db(rms.max()) - 38))[0]
    if len(loud) == 0:
        return a, 0.0, 0.0
    s = max(0, loud[0] * win - int(pad * sr))
    e = min(len(a), (loud[-1] + 1) * win + int(pad * sr))
    clip = a[s:e].copy()
    k = min(len(clip) // 2, int(0.004 * sr))                 # 4 ms fades so the cut never clicks
    if k > 1:
        ramp = np.linspace(0, 1, k, dtype=np.float32)
        clip[:k] *= ramp
        clip[-k:] *= ramp[::-1]
    return clip, (loud[0] * win - s) / sr, (e - (loud[-1] + 1) * win) / sr


def line_hash(line, cfg):
    payload = [line.get("say") or line["text"], cfg.get("engine"), cfg.get("model"), cfg.get("voice"),
               cfg.get("instructions"), cfg.get("speed")]
    return hashlib.sha1(json.dumps(payload).encode()).hexdigest()[:12]


def delivery_note(delivery):
    """A line's delivery hint (kit_version 3) as one sentence for the speech model's instructions, or ''."""
    d = delivery or {}
    parts = []
    if d.get("stress"):
        parts.append(f"stress the word '{d['stress']}'")
    if d.get("energy") in ("low", "mid", "high"):
        parts.append({"low": "lower, quieter energy", "mid": "steady energy", "high": "lift the energy"}[d["energy"]])
    return ("For this line: " + "; ".join(parts) + ".") if parts else ""


def line_config(cfg, line, engine, log=print):
    """Engine config for one line: OpenRouter gets the line's delivery appended to its instructions; Kokoro has no
    instructions, so the hint is logged and ignored. The hash follows the instructions, so a new hint re-synthesizes."""
    note = delivery_note(line.get("delivery"))
    if not note:
        return cfg
    if engine != "openrouter":
        log(f"  voice {line['id']}: delivery hint ignored by {engine} ({note})")
        return cfg
    return dict(cfg, instructions=((cfg.get("instructions") or "") + " " + note).strip())


def choose_engine(cfg_all, want=None):
    """-> (engine name, its config). 'auto' uses OpenRouter when a key exists, else the local fallback."""
    want = want or cfg_all.get("engine", "openrouter")
    main = dict(cfg_all, engine="openrouter")
    if want in ("openrouter", "auto") and _key():
        return "openrouter", main
    if want == "openrouter" and not _key() and not kokoro_ready():
        raise TTSError("no OPENROUTER_API_KEY and the local fallback is not installed. Either "
                       "python scripts/keys.py set OPENROUTER_API_KEY, or python scripts/psci.py tts-install")
    fb = dict(cfg_all.get("fallback_config", {}), engine="kokoro")
    fb.setdefault("voice", "am_michael")
    return "kokoro", fb


def synth_lines(lines, out_dir, engine=None, cfg=None, log=print, tempo=1.0):
    """lines: [{"id", "text", "say"?}]. Writes <out_dir>/<id>.wav and voice.json. -> voice dict for spec.resolve."""
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    cfg_all = dict(preset()["audio"]["tts"])
    cfg_all.update(cfg or {})
    name, ecfg = choose_engine(cfg_all, engine)
    fn = openrouter if name == "openrouter" else kokoro
    reg_path = out_dir / "voice.json"
    reg = read_json(reg_path) if reg_path.exists() else {}
    made = 0
    base_cfg = ecfg
    for ln in lines:
        ecfg = line_config(base_cfg, ln, name, log)
        h = line_hash(ln, ecfg)
        wav, raw = out_dir / f"{ln['id']}.wav", out_dir / "raw" / f"{ln['id']}.wav"
        old = reg.get(ln["id"])
        if old and old.get("hash") == h and abs(old.get("tempo", 1.0) - tempo) < 1e-3 and wav.exists():
            continue
        if old and old.get("hash") == h and raw.exists():      # same words, new tempo: no new TTS call
            a, _ = read_wav(raw)
        else:
            a, rate = fn(ln.get("say") or ln["text"], ecfg)
            a = resample(a, rate, SR)
            raw.parent.mkdir(exist_ok=True)
            peak0 = float(np.abs(a).max()) or 1.0
            write_wav(raw, a * min(4.0, 0.9 / peak0), SR)
            made += 1
        a, lead, trail = trim(a, SR)
        if abs(tempo - 1) > 1e-3:
            a = _atempo(a, tempo)
            lead, trail = lead / tempo, trail / tempo
        peak = float(np.abs(a).max()) or 1.0
        a = a * min(4.0, 0.7 / peak)                           # even level per line before the mix
        write_wav(wav, a, SR)
        reg[ln["id"]] = {"hash": h, "tempo": round(tempo, 4), "dur": round(len(a) / SR, 4), "lead": round(lead, 3), "trail": round(trail, 3),
                         "engine": name, "model": ecfg.get("model", "kokoro-82m"), "voice": ecfg.get("voice"),
                         "file": wav.name, "words": len((ln.get("say") or ln["text"]).split())}
        log(f"  voice {ln['id']}: {reg[ln['id']]['dur']:.2f} s ({name})")
    for stale in set(reg) - {ln["id"] for ln in lines}:        # a removed line leaves no file behind to be mixed
        (out_dir / reg[stale]["file"]).unlink(missing_ok=True)
        (out_dir / "raw" / reg[stale]["file"]).unlink(missing_ok=True)
        del reg[stale]
    write_json(reg_path, reg)
    return reg, made, name


def _atempo(a, tempo):
    """Change speed without changing pitch (ffmpeg atempo); used only to fit the film into its length window."""
    p = subprocess.run(["ffmpeg", "-hide_banner", "-nostdin", "-v", "error", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-i", "-",
                        "-af", f"atempo={tempo:.4f}", "-f", "f32le", "-ar", str(SR), "-ac", "1", "-"],
                       input=a.astype("<f4").tobytes(), capture_output=True)
    if p.returncode != 0:
        raise TTSError("ffmpeg atempo failed: " + p.stderr.decode("utf-8", "replace")[-300:])
    return np.frombuffer(p.stdout, dtype="<f4").copy()
