"""Run one question for the demo video and log every step with its real time.

    python video/live_run.py v1 q02   -> video/build/live/v1_q02.events.json and v1_q02.json (the transaction)

The run is traced like the eval runs (Spotlight, or Sentry with SENTRY_DSN). It does not touch runs/,
so the recorded numbers in results.json stay as they are. The video draws its terminal from the events file.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import sentry_sdk  # noqa: E402
import sentry_sdk.ai  # noqa: E402

from typhoon_desk import agent, tracing  # noqa: E402
from typhoon_desk.tools import truth  # noqa: E402


def main(version, qid):
    q = next(x for x in json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8")) if x["id"] == qid)
    out = ROOT / "video" / "build" / "live"
    out.mkdir(parents=True, exist_ok=True)
    tracing.init(version)
    tracing.set_export_path(out / f"{version}_{qid}.json")
    events, t0 = [], time.time()

    def log(kind, **kw):
        e = {"t": round(time.time() - t0, 2), "kind": kind, **kw}
        events.append(e)
        print(json.dumps(e, ensure_ascii=False), flush=True)

    run_tool = agent.run_tool

    def logged_tool(name, args):
        log("tool_start", name=name, args=args)
        res = run_tool(name, args)
        log("tool_end", name=name, result=json.loads(res))
        return res

    agent.run_tool = logged_tool
    completions = agent.client().chat.completions
    create = completions.create

    def logged_create(**kw):
        log("chat_start", messages=len(kw["messages"]))
        r = create(**kw)
        m = r.choices[0].message
        log("chat_end", input_tokens=r.usage.prompt_tokens, output_tokens=r.usage.completion_tokens,
            tool_calls=[c.function.name for c in (m.tool_calls or [])], content=m.content)
        return r

    completions.create = logged_create
    log("ask", version=version, question=q["text"], expected=truth(q["home"], q["work"], q["route"], q["date"]))
    with sentry_sdk.start_transaction(op="function", name=f"live {qid}"):
        sentry_sdk.set_tag("question", qid)
        sentry_sdk.set_tag("version", version)
        sentry_sdk.ai.set_conversation_id(f"live-{version}-{qid}")
        res = agent.ask(q["text"], version=version)
    log("done", verdict=res["verdict"], override=res.get("override"))
    sentry_sdk.flush(10)
    log("flushed")
    (out / f"{version}_{qid}.events.json").write_text(json.dumps(events, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
