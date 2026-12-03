"""Independent reviewer run by deliver (GRAPHICS_QA_RULES R25, kit fix 9).

deliver calls run() when review/checklist.json or review/viewer.json is missing or written for an older pack. It
starts a fresh headless Claude Code session (`claude -p`) in the film folder with only Read, Glob and Write, gives it
references/roles/reviewer.md, and lets it write the two review files. It never sees the session that built the film.
When the CLI is missing, fails or times out, the reviewer is "unavailable": deliver says so in the delivery log and
only a --manual-review (a person reviewed the pack) or --best-effort delivery can go on.

viewer.claim_match stays the orchestrator's call (it compares understood_claim with facts.claim), as before."""
import json
import shutil
import subprocess
from pathlib import Path

KIT = Path(__file__).resolve().parents[2]
TIMEOUT_S = 1200

PROMPT = """You are the independent reviewer of a pixel-art science short. Follow {role} exactly.
Read only: review/pack.json, review/sheets/, review/keyframes/, review/crops/, review/motion/ (when present) and
{bible}. Do not open facts.json, script.json, film.json, run_notes.md or anything under build/.
Write review/checklist.json (pack id {pack}, all 11 items) and review/viewer.json (pack id {pack}) as the role file
describes, then stop. Fix nothing."""


def available():
    return shutil.which("claude") is not None


def stale(film_dir):
    d = Path(film_dir) / "review"
    pack = json.loads((d / "pack.json").read_text(encoding="utf-8")).get("pack") if (d / "pack.json").exists() else None
    for name in ("checklist.json", "viewer.json"):
        p = d / name
        if not p.exists() or json.loads(p.read_text(encoding="utf-8")).get("pack") != pack:
            return True
    return False


def run(film_dir, log=print, timeout=TIMEOUT_S):
    """-> (ran, note). ran is True when the reviewer wrote both files for the current pack."""
    d = Path(film_dir).resolve()
    if not (d / "review" / "pack.json").exists():
        return False, "no review pack (run build first)"
    exe = shutil.which("claude")
    if exe is None:
        return False, "reviewer unavailable: the claude CLI is not on PATH"
    pack = json.loads((d / "review" / "pack.json").read_text(encoding="utf-8")).get("pack")
    prompt = PROMPT.format(role=KIT / "references" / "roles" / "reviewer.md",
                           bible=KIT / "references" / "style_bible.md", pack=pack)
    log(f"reviewer: starting a fresh headless session on pack {pack} (timeout {timeout} s)")
    try:
        r = subprocess.run([exe, "-p", prompt, "--allowedTools", "Read,Glob,Write", "--add-dir", str(KIT / "references")],
                           cwd=str(d), capture_output=True, text=True, timeout=timeout, encoding="utf-8", errors="replace")
    except subprocess.TimeoutExpired:
        return False, f"reviewer unavailable: no answer within {timeout} s"
    except OSError as e:
        return False, f"reviewer unavailable: {e}"
    if r.returncode != 0:
        lines = [ln.strip() for ln in ((r.stdout or "") + "\n" + (r.stderr or "")).splitlines() if ln.strip()]
        key = [ln for ln in lines if any(w in ln.lower() for w in ("usage", "credit", "limit", "error", "denied", "auth"))
               and "sign-in ends" not in ln.lower()]
        why = (key or lines or ["no output"])[-1][:200]
        return False, f"reviewer unavailable: claude exited {r.returncode}: {why}"
    if stale(d):
        return False, "reviewer ran but did not write both review files for the current pack"
    return True, f"independent reviewer ran (headless claude) on pack {pack}"
