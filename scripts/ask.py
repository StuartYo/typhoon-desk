"""Ask Typhoon Desk one question and print the answer. The run is traced like the eval runs.

    python scripts/ask.py "I live in Wulai and work in Da'an, Taipei. Must I go in on 2024-11-01?"
    python scripts/ask.py --version v1 "..."
"""
import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sentry_sdk  # noqa: E402

from typhoon_desk import tracing  # noqa: E402
from typhoon_desk.agent import ask  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("question")
    ap.add_argument("--version", default="v2", choices=["v1", "v2", "no_tools"])
    a = ap.parse_args()
    tracing.init(a.version)
    out = ROOT / "runs" / "_ask"
    out.mkdir(parents=True, exist_ok=True)
    tracing.set_export_path(out / "last.json")
    with sentry_sdk.start_transaction(op="function", name="ask"):
        sentry_sdk.set_tag("version", a.version)
        res = ask(a.question, version=a.version)
    sentry_sdk.flush(10)
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    for s in res["steps"]:
        print(f"  tool {s['tool']} {s['args']}")
    print(res["answer"])
    if res.get("override"):
        print(f"(the model wrote {res['override']['model_said']}; check_work_day said {res['override']['code_said']}, which is the answer)")
    print(f"trace copy: {out / 'last.json'}")


if __name__ == "__main__":
    main()
