#!/usr/bin/env python3
"""One-time setup: a virtual environment inside the kit with numpy and Pillow, and a check for ffmpeg.

  python scripts/bootstrap.py            # .venv + requirements.txt
  python scripts/bootstrap.py --dev      # also pytest

Standard library only. Works on Windows 11 and Ubuntu; no symlinks are created (the venv copies on Windows).
"""
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    if sys.version_info < (3, 10):
        sys.exit("Python 3.10 or newer is needed")
    vdir = ROOT / ".venv"
    py = vdir / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not py.exists():
        print("creating .venv ...")
        venv.EnvBuilder(with_pip=True, symlinks=False).create(vdir)
    req = ["-r", str(ROOT / "requirements.txt")] + (["pytest"] if "--dev" in sys.argv else [])
    subprocess.run([str(py), "-m", "pip", "install", "-q", "--disable-pip-version-check"] + req, check=True)
    missing = [b for b in ("ffmpeg", "ffprobe") if not shutil.which(b)]
    if missing:
        print(f"MISSING: {', '.join(missing)}. Install ffmpeg (Windows: winget install Gyan.FFmpeg; Ubuntu: sudo apt install ffmpeg).")
        sys.exit(1)
    out = subprocess.run([str(py), "-c", "import numpy, PIL; print('numpy', numpy.__version__, 'Pillow', PIL.__version__)"],
                         capture_output=True, text=True)
    print(out.stdout.strip() or out.stderr.strip())
    print("ready. Next: python scripts/keys.py set OPENROUTER_API_KEY   (or: python scripts/psci.py tts-install)")


if __name__ == "__main__":
    main()
