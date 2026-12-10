"""Ask every question N times and keep one trace per run.

    python scripts/run_eval.py --version v1 --runs 5
    python scripts/run_eval.py --version no_tools --runs 5      # same model, no tools (baseline)
    python scripts/run_eval.py --version v1 --only q07 --runs 1  # one question, e.g. for a demo

Each run is one Sentry transaction (tags: question, run, version) and one file in runs/<version>/.
"""
import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sentry_sdk  # noqa: E402

from typhoon_desk import tracing  # noqa: E402
from typhoon_desk.agent import ask  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", default="v1")
    ap.add_argument("--runs", type=int, default=5)
    ap.add_argument("--only", default=None, help="comma separated question ids")
    ap.add_argument("--out", default=None, help="folder under runs/ (default: version)")
    a = ap.parse_args()

    info = tracing.init(a.version)
    print(f"tracing: dsn={'yes' if info['dsn'] else 'no'} spotlight={'on' if info['spotlight'] else 'off'}")
    qs = json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))
    if a.only:
        keep = set(a.only.split(","))
        qs = [q for q in qs if q["id"] in keep]
    outdir = ROOT / "runs" / (a.out or a.version)
    outdir.mkdir(parents=True, exist_ok=True)

    for q in qs:
        for r in range(1, a.runs + 1):
            tracing.set_export_path(outdir / f"{q['id']}_r{r}.json")
            conv = f"{a.version}-{q['id']}-r{r}"
            t0 = time.time()
            with sentry_sdk.start_transaction(op="function", name=f"ask {q['id']}") as tx:
                sentry_sdk.set_tag("question", q["id"])
                sentry_sdk.set_tag("run", r)
                sentry_sdk.set_tag("version", a.version)
                try:
                    import sentry_sdk.ai as sai
                    sai.set_conversation_id(conv)
                except Exception:
                    tx.set_data("gen_ai.conversation.id", conv)
                res = ask(q["text"], version=a.version)
                tx.set_data("typhoon_desk.verdict", res["verdict"] or "NONE")
            dt = time.time() - t0
            meta = {"question": q["id"], "run": r, "version": a.version, "verdict": res["verdict"],
                    "steps": res["steps"], "answer": res["answer"], "override": res.get("override"), "wall_s": round(dt, 2)}
            (outdir / f"{q['id']}_r{r}.result.json").write_text(
                json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
            print(f"{q['id']} r{r} {res['verdict']} tools={[s['tool'] for s in res['steps']]} {dt:.1f}s", flush=True)
    sentry_sdk.flush(10)


if __name__ == "__main__":
    main()
