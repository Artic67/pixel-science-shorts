"""The repository's own rules: doc sizes, prose rules, no keys or personal paths, generated docs current."""
import re
import subprocess
import sys

from conftest import ROOT
from psl import checks

DOCS = [ROOT / "SKILL.md", ROOT / "README.md", ROOT / "AGENTS.md"] + sorted((ROOT / "references").rglob("*.md")) + \
       sorted((ROOT / "docs").glob("*.md"))
TEXT_EXT = {".py", ".md", ".json", ".yml", ".txt", ".cjs", ""}


def test_skill_file():
    text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
    assert len(text.splitlines()) < 500
    head = text.split("---")[1]
    assert re.search(r"^name: pixel-science-shorts$", head, re.M) and "description:" in head


def test_style_bible_is_short():
    assert len((ROOT / "references" / "style_bible.md").read_text(encoding="utf-8").splitlines()) < 80


def test_docs_follow_the_prose_rules():
    bad = []
    for p in DOCS:
        text = p.read_text(encoding="utf-8")
        prose = re.sub(r"```.*?```", "", text, flags=re.S)
        prose = re.sub(r"`[^`]*`", "", prose)
        if "—" in prose or "–" in prose:
            bad.append(f"{p.name}: dash used as punctuation")
        for line in prose.splitlines():
            if line.lstrip().startswith("|") or "banned" in line.lower() or "filler vocabulary" in line.lower():
                continue                                    # tables and the lines that quote the rules themselves
            low = line.lower()
            if re.search(r"\bnot (just|only|merely|simply)\b", low):
                bad.append(f"{p.name}: 'not just' construction: {line.strip()[:60]}")
            for w in checks.SLOP:
                if re.search(r"\b" + re.escape(w) + r"\b", low):
                    bad.append(f"{p.name}: slop word '{w}': {line.strip()[:60]}")
    assert not bad, "\n".join(bad)


def test_no_keys_personal_paths_or_reference_images():
    tracked = subprocess.run(["git", "ls-files", "--cached", "--others", "--exclude-standard"], cwd=ROOT, capture_output=True, text=True).stdout.split()
    assert tracked, "run inside the git repository"
    bad = []
    for rel in tracked:
        p = ROOT / rel
        if p.suffix.lower() in (".webp", ".mp4", ".wav", ".npz", ".env"):
            bad.append(f"{rel}: binary or key file must not be committed")
        if p.suffix.lower() not in TEXT_EXT or not p.is_file():
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        if re.search(r"sk-or-v1-[0-9a-f]{20,}|sk-[A-Za-z0-9]{32,}", text):
            bad.append(f"{rel}: looks like an API key")
        if re.search(r"[A-Za-z]:\\\\?Users\\\\?\w+|/Users/\w+/|/home/\w+/", text) and "tests/test_docs.py" not in rel.replace("\\", "/"):
            bad.append(f"{rel}: personal path")
    assert not bad, "\n".join(bad)


def test_archetype_doc_is_current():
    before = (ROOT / "references" / "archetypes.md").read_text(encoding="utf-8")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "gen_docs.py")], check=True, capture_output=True)
    assert (ROOT / "references" / "archetypes.md").read_text(encoding="utf-8") == before


def test_required_layout():
    for rel in ("SKILL.md", "AGENTS.md", "README.md", "LICENSE", "NOTICE", ".gitignore", "requirements.txt", "formats/preset.json",
                "references/qc.md", "references/style_bible.json", "templates/film.json", "examples", "archetypes", "scripts/psci.py",
                ".github/workflows/ci.yml", "assets/fonts/OFL-PixelifySans.txt", "assets/fonts/OFL-Silkscreen.txt", "docs/audit.md"):
        assert (ROOT / rel).exists(), rel
    gi = (ROOT / ".gitignore").read_text(encoding="utf-8")
    for needle in ("refs/bsl", "keys.env", "films/", ".venv/"):
        assert needle in gi
