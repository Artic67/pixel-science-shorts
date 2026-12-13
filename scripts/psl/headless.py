"""Headless Claude Code sessions (`claude -p`) for the independent reviewer and the cold viewer (kit 3.1).

Why this module exists (wheel-speed, 2026-12-08): on Windows `shutil.which("claude")` finds npm's `claude.cmd`. A .cmd
runs through cmd.exe, which cuts the command line at the first newline, so a multi-line prompt passed as an argument
arrived as its first line and the flags after it were lost. The session then could not read its role file, wrote
nothing and exited 0. Here the prompt always goes on stdin, the native `claude.exe` beside the npm shim is preferred,
the output is JSON (so the usage is recorded), and a session that ends without its files gets a one-line diagnosis.

The model comes from the environment (`PSCI_REVIEWER_MODEL`) or `formats/preset.json` ("review": {"model"}): the CLI
default model may need usage credits that other models do not (wheel-speed: the default was refused, opus worked)."""
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

DIAGNOSES = {
    "auth": ("not logged in", "invalid api key", "authentication", "please run /login", "unauthorized", "401", "oauth"),
    "credits": ("credit", "usage limit", "out of usage", "weekly limit", "hit your", "limit · resets", "billing", "quota", "insufficient", "limit reached", "rate limit"),
    "permissions": ("permission denied", "not allowed", "was denied", "requires approval", "outside the allowed"),
}
NATIVE = Path("node_modules") / "@anthropic-ai" / "claude-code" / "bin" / "claude.exe"


def find_claude(which=shutil.which):
    """Path of the claude CLI to start, or None. A Windows npm shim (claude.cmd, .bat, .ps1) is swapped for the native
    claude.exe it wraps when that file exists, because cmd.exe mangles arguments with newlines and quotes."""
    exe = which("claude")
    if exe is None:
        return None
    p = Path(exe)
    if p.suffix.lower() in (".cmd", ".bat", ".ps1") or (os.name == "nt" and p.suffix == ""):
        native = p.parent / NATIVE
        if native.exists():
            return str(native)
    return exe


def model_name():
    """Reviewer and viewer model: env PSCI_REVIEWER_MODEL, else the preset's review.model, else None (CLI default)."""
    if os.environ.get("PSCI_REVIEWER_MODEL"):
        return os.environ["PSCI_REVIEWER_MODEL"]
    try:
        from . import preset
        return (preset().get("review") or {}).get("model")
    except Exception:
        return None


def usage_tokens(u):
    """Total tokens of a `usage` block from `claude -p --output-format json` (input, cache and output)."""
    u = u or {}
    return sum(int(u.get(k) or 0) for k in ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens", "output_tokens"))


def diagnose(rc, text, timed_out=False, wrote=True, parsed=True):
    """One word for why a session failed: timeout, auth, credits, permissions, crash, malformed or ok."""
    if timed_out:
        return "timeout"
    low = (text or "").lower()
    for k in ("auth", "credits", "permissions"):
        if any(w in low for w in DIAGNOSES[k]):
            if k != "credits" or "sign-in ends" not in low:
                return k
    if rc not in (0, None):
        return "crash"
    if not parsed or not wrote:
        return "malformed"
    return "ok"


HINTS = {"timeout": "the session gave no answer in time; try again or raise the timeout",
         "auth": "the claude CLI is not signed in: run `claude` once in a terminal and sign in (or set the API key)",
         "credits": "the account is out of usage for this model (credits or a weekly limit): wait for the reset, or set PSCI_REVIEWER_MODEL to a model the account can use",
         "permissions": "a tool call was denied: the prompt or the --allowedTools/--add-dir flags did not arrive intact",
         "crash": "the CLI exited with an error",
         "malformed": "the session ended without writing its files (or its output was not JSON)",
         "missing": "the claude CLI is not on PATH: install Claude Code or put claude.exe on PATH"}


def tail(text, n=5):
    lines = [ln.strip() for ln in (text or "").splitlines() if ln.strip()]
    return " | ".join(lines[-n:])[-600:]


def run(prompt, cwd, tools="Read,Glob,Write", add_dirs=(), timeout=1200, model=None, extra=(), runner=subprocess.run, which=shutil.which):
    """Start one fresh headless session with the prompt on stdin. -> dict: ok (the CLI answered without error), rc,
    result (the session's last message), tokens, usage, diagnosis, hint, tail (last output lines), exe."""
    exe = find_claude(which)
    if exe is None:
        return {"ok": False, "rc": None, "result": "", "tokens": 0, "usage": {}, "diagnosis": "missing",
                "hint": HINTS["missing"], "tail": "", "exe": None}
    model = model or model_name()
    cmd = [exe, "-p", "--output-format", "json"]
    if model:
        cmd += ["--model", model]
    # only the named built-in tools, no MCP servers, no skills: a session's schemas cost tokens on every turn
    # (the first reviewer-check without these flags used 80K tokens for one Write)
    cmd += ["--tools", tools or "", "--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"]
    if tools:
        cmd += ["--allowedTools", tools]
    for d in add_dirs:
        cmd += ["--add-dir", str(d)]
    cmd += list(extra)
    try:
        r = runner(cmd, input=prompt, cwd=str(cwd), capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return {"ok": False, "rc": None, "result": "", "tokens": 0, "usage": {}, "diagnosis": "timeout",
                "hint": HINTS["timeout"], "tail": "", "exe": exe, "cmd": cmd}
    except OSError as e:
        return {"ok": False, "rc": None, "result": "", "tokens": 0, "usage": {}, "diagnosis": "crash",
                "hint": f"{HINTS['crash']}: {e}", "tail": str(e), "exe": exe, "cmd": cmd}
    out = (r.stdout or "") + "\n" + (r.stderr or "")
    try:
        d = json.loads(r.stdout)
        parsed = isinstance(d, dict)
    except (json.JSONDecodeError, TypeError):
        d, parsed = {}, False
    result = str(d.get("result") or "") if parsed else ""
    err = bool(d.get("is_error")) if parsed else r.returncode != 0
    diag = diagnose(r.returncode, out if not parsed else result + "\n" + (r.stderr or ""), parsed=parsed) if (err or r.returncode or not parsed) else "ok"
    return {"ok": diag == "ok", "rc": r.returncode, "result": result, "tokens": usage_tokens(d.get("usage") if parsed else None),
            "usage": d.get("usage") or {} if parsed else {}, "cost_usd": d.get("total_cost_usd") if parsed else None,
            "diagnosis": diag, "hint": HINTS.get(diag, ""), "tail": tail(result or out), "exe": exe, "cmd": cmd, "model": model}


def explain(res, wrote=False, what="session"):
    """One message for a session that did not deliver: exit code, diagnosis with its hint, last lines of output."""
    diag = res["diagnosis"]
    if diag == "ok" and not wrote:                 # the CLI answered but the files are missing: read its last words
        diag = diagnose(res["rc"], res.get("result", ""), wrote=False)
    return (f"{what} failed: diagnosis {diag} ({HINTS.get(diag, '')}); exit code {res['rc']}; "
            f"last output: {res['tail'] or 'none'}")


CHECK_PROMPT = """This is a health check. Use the Write tool to create the file psci_check.json in the current folder
with exactly this content: {"ok": true, "n": 7}
Then reply with the single word DONE."""


def check(timeout=180, runner=subprocess.run, which=shutil.which, model=None):
    """reviewer-check: a tiny headless call that proves claude is on PATH, signed in, has credits for the model, keeps
    a multi-line prompt intact and writes a file. -> (ok, message, result dict)."""
    with tempfile.TemporaryDirectory(prefix="psci_check_") as td:
        res = run(CHECK_PROMPT, td, tools="Write", add_dirs=(td,), timeout=timeout, model=model, runner=runner, which=which)
        f = Path(td) / "psci_check.json"
        wrote = False
        if f.exists():
            try:
                wrote = json.loads(f.read_text(encoding="utf-8")) == {"ok": True, "n": 7}
            except json.JSONDecodeError:
                wrote = False
    if res["ok"] and wrote:
        return True, (f"reviewer-check: ok ({res['exe']}, model {res.get('model') or 'CLI default'}, "
                      f"{res['tokens']} tokens, the file came back)"), res
    return False, "reviewer-check: " + explain(res, wrote, "the headless call"), res
