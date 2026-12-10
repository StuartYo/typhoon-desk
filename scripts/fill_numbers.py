"""Fill {{...}} placeholders in a template from results.json, so prose and numbers never drift.

    python scripts/fill_numbers.py docs/README.tpl.md README.md

{{v1.correct_runs}}                     -> results["versions"]["v1"]["correct_runs"]
{{by_question.v1.q02.correct_runs}}     -> results["by_question"]["v1"]["q02"]["correct_runs"]
{{v1.accuracy|pct}}                     -> 0.4 becomes 40% (pct2: two decimals)
{{v1.latency_s_median|int}}             -> rounded to a whole number
Fails if a placeholder has no value.
"""
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))


def value(path, fmt):
    parts = path.split(".")
    if len(parts) == 1:
        return R["text"][path]
    node = R if parts[0] in R else R["versions"]
    for p in parts:
        node = node[p]
    if fmt == "pct":
        return f"{round(node * 100)}%"
    if fmt == "pct2":
        return f"{node * 100:.2f}%"
    if fmt == "int":
        return f"{round(node):,}"
    if isinstance(node, float):
        return f"{node:g}"
    if isinstance(node, int) and not isinstance(node, bool) and node >= 1000:
        return f"{node:,}"
    return str(node)


def fill(text):
    missing = []

    def sub(m):
        try:
            return value(m.group(1), m.group(2))
        except (KeyError, TypeError):
            missing.append(m.group(1))
            return m.group(0)

    out = re.sub(r"\{\{([A-Za-z0-9_.]+)(?:\|(pct2|pct|int))?\}\}", sub, text)
    return out, missing


if __name__ == "__main__":
    src, dst = Path(sys.argv[1]), Path(sys.argv[2])
    out, missing = fill(src.read_text(encoding="utf-8"))
    if missing:
        sys.exit(f"no value for: {missing}")
    dst.write_text(out, encoding="utf-8")
    print(f"wrote {dst}")
