#!/usr/bin/env python3
"""API keys, entered once, kept outside every repository, never printed (Python standard library).

  python scripts/keys.py set OPENROUTER_API_KEY           asks for the key without showing it
  echo <key> | python scripts/keys.py set OPENROUTER_API_KEY   (no terminal: the value comes on stdin)
  python scripts/keys.py import <file> [NAME ...]          copy named keys from another KEY=value file (values not shown)
  python scripts/keys.py list                              names and where each one comes from, never the values
  python scripts/keys.py remove OPENROUTER_API_KEY
  python scripts/keys.py path

Lookup order: the environment, then the store ~/.pixelsci/keys.env (PIXELSCI_KEYS sets another path).
The store is a KEY=value file only its owner can read.
"""
import getpass
import os
import re
import sys

KNOWN = {"OPENROUTER_API_KEY": "narration through OpenRouter text to speech (openrouter.ai/keys)"}


def store_path():
    return os.environ.get("PIXELSCI_KEYS") or os.path.join(os.path.expanduser("~"), ".pixelsci", "keys.env")


def read_env(path):
    out = {}
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                m = re.match(r"\s*([A-Z][A-Z0-9_]*)\s*=\s*(.*?)\s*$", line)
                if m and not line.lstrip().startswith("#"):
                    out[m.group(1)] = m.group(2).strip("'\"")
    return out


def write_env(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write("# pixel-science-shorts keys. Never commit or share this file.\n")
        for k in sorted(data):
            f.write(f"{k}={data[k]}\n")
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def get(name):
    """The key value, or '' when it is not set anywhere. Callers never print it."""
    return os.environ.get(name) or read_env(store_path()).get(name, "")


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, args = argv[0], argv[1:]
    path = store_path()
    data = read_env(path)
    if cmd == "path":
        print(path)
    elif cmd == "list":
        for name in sorted(set(KNOWN) | set(data)):
            src = "environment" if os.environ.get(name) else ("store" if data.get(name) else "not set")
            print(f"{name}: {src}  ({KNOWN.get(name, 'custom')})")
    elif cmd == "set" and args:
        value = getpass.getpass(f"{args[0]} (input hidden): ") if sys.stdin.isatty() else sys.stdin.readline()
        value = value.strip()
        if not value:
            print("no value given; nothing changed")
            return 1
        data[args[0]] = value
        write_env(path, data)
        print(f"{args[0]} saved to {path} ({len(value)} characters)")
    elif cmd == "import" and args:
        src = read_env(os.path.expanduser(args[0]))
        names = args[1:] or [n for n in src if n in KNOWN]
        done = [n for n in names if src.get(n)]
        for n in done:
            data[n] = src[n]
        if done:
            write_env(path, data)
        print(f"imported {done or 'nothing'} into {path}")
        return 0 if done else 1
    elif cmd == "remove" and args:
        if data.pop(args[0], None) is not None:
            write_env(path, data)
        print(f"{args[0]} removed from the store")
    else:
        print(__doc__)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
