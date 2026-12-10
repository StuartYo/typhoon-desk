"""Fill {{version.key}} placeholders in a template from results.json, so prose and numbers never drift.

    python scripts/fill_numbers.py docs/README.tpl.md README.md
Fails if a placeholder has no value.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))["versions"]


def value(path):
    v, key = path.split(".", 1)
    x = R[v][key]
    if isinstance(x, float):
        return f"{x:g}"
    if isinstance(x, int) and x >= 1000:
        return f"{x:,}"
    return str(x)


src, dst = Path(sys.argv[1]), Path(sys.argv[2])
text = src.read_text(encoding="utf-8")
missing = []


def sub(m):
    try:
        return value(m.group(1))
    except KeyError:
        missing.append(m.group(1))
        return m.group(0)


out = re.sub(r"\{\{([a-z0-9_]+\.[a-z0-9_]+)\}\}", sub, text)
if missing:
    sys.exit(f"no value for: {missing}")
dst.write_text(out, encoding="utf-8")
print(f"wrote {dst}")
