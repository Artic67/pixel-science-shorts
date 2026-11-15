#!/usr/bin/env python3
"""Optional Claude Code PreToolUse hook. Off by default; README shows how to switch it on.

It keeps a run cheap and honest inside a film folder (one that holds film.json and brief.json):
  - blocks reading large images into the chat (over 1.6 megapixels): contact sheets are for the reviewer
  - blocks reading files under build/cache
  - in a reviewer session (PIXELSCI_ROLE=reviewer) blocks reading script.json, facts.json and film.json

Standard library only. Any internal error exits 0: a guard never blocks work because of its own fault.
Exit 2 with a message on stderr blocks the tool call.
"""
import json
import os
import struct
import sys
from pathlib import Path

IMAGE_MAX_PIXELS = 1_600_000


def png_size(path):
    with open(path, "rb") as f:
        head = f.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    return struct.unpack(">II", head[16:24])


def film_of(path):
    for p in [Path(path)] + list(Path(path).parents)[:5]:
        if (p / "film.json").is_file() and (p / "brief.json").is_file():
            return p
    return None


def main():
    data = json.load(sys.stdin)
    tool = data.get("tool_name", "")
    inp = data.get("tool_input", {}) or {}
    path = inp.get("file_path") or inp.get("path") or ""
    if not path:
        return 0
    path = os.path.abspath(path)
    film = film_of(path)
    if film is None:
        return 0
    rel = Path(path).resolve().relative_to(film.resolve()).as_posix() if film.resolve() in Path(path).resolve().parents else ""
    if tool == "Read":
        if rel.startswith("build/cache"):
            print("guard: build/cache holds frame data; read build/gates.json or review/qc_report.md instead", file=sys.stderr)
            return 2
        if path.lower().endswith(".png") and os.path.isfile(path):
            size = png_size(path)
            if size and size[0] * size[1] > IMAGE_MAX_PIXELS and os.environ.get("PIXELSCI_ROLE") != "reviewer":
                print(f"guard: {rel} is {size[0]}x{size[1]}; large review images are for the reviewer subagent. "
                      "Read review/qc_report.md, or a keyframe under review/keyframes/.", file=sys.stderr)
                return 2
    if os.environ.get("PIXELSCI_ROLE") == "reviewer" and tool == "Read" and rel in ("script.json", "facts.json", "film.json"):
        print("guard: the reviewer does not read the script, the facts or the film spec", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)
