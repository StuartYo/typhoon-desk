"""Turn runs/<version>/*.json (the exported Sentry transactions) into results.json and report/index.html.

Every number in the write-up comes from here:
    python scripts/report.py v1 v2 no_tools
"""
import json
import statistics as st
from datetime import datetime
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from typhoon_desk.tools import truth  # noqa: E402

QS = {q["id"]: q for q in json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))}


def span_data(sp, key, default=None):
    return (sp.get("data") or {}).get(key, default)


def load_version(v):
    d = ROOT / "runs" / v
    runs = []
    for res_file in sorted(d.glob("q*_r*.result.json")):
        res = json.loads(res_file.read_text(encoding="utf-8"))
        tx_file = d / res_file.name.replace(".result.json", ".json")
        tx = json.loads(tx_file.read_text(encoding="utf-8")) if tx_file.exists() else {}
        spans = tx.get("spans") or []
        chats = [s for s in spans if (s.get("op") or "").startswith("gen_ai.chat")]
        tools = [s for s in spans if s.get("op") == "gen_ai.execute_tool"]
        agent = [s for s in spans if s.get("op") == "gen_ai.invoke_agent"]
        ts = lambda x: datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp() if isinstance(x, str) else x  # noqa: E731
        dur = lambda s: (ts(s["timestamp"]) - ts(s["start_timestamp"])) if s.get("timestamp") else 0.0  # noqa: E731
        in_tok = sum(int(span_data(s, "gen_ai.usage.input_tokens", 0) or 0) for s in chats)
        out_tok = sum(int(span_data(s, "gen_ai.usage.output_tokens", 0) or 0) for s in chats)
        q = QS[res["question"]]
        expected = truth(q["home"], q["work"], q["route"], q["date"])
        traj = []
        for s in tools:
            name = span_data(s, "gen_ai.tool.name", "?")
            args = json.loads(span_data(s, "gen_ai.tool.call.arguments", "{}") or "{}")
            traj.append(name if name != "get_closures" else f"get_closures({args.get('county', '?')})")
        runs.append({
            "question": res["question"], "run": res["run"], "verdict": res["verdict"], "expected": expected,
            "correct": res["verdict"] == expected, "trajectory": traj,
            "chat_calls": len(chats), "tool_calls": len(tools),
            "tool_errors": sum(1 for s in tools if s.get("status") not in (None, "ok")),
            "input_tokens": in_tok, "output_tokens": out_tok,
            "agent_s": round(dur(agent[0]), 2) if agent else res.get("wall_s"),
            "model_s": round(sum(dur(s) for s in chats), 2),
        })
    return runs


def summarize(runs):
    by_q = defaultdict(list)
    for r in runs:
        by_q[r["question"]].append(r)
    n = len(runs)
    pass_all = sum(1 for rs in by_q.values() if all(x["correct"] for x in rs))
    consistent = sum(1 for rs in by_q.values() if len({x["verdict"] for x in rs}) == 1)
    lat = [r["agent_s"] for r in runs]
    return {
        "runs": n,
        "questions": len(by_q),
        "correct_runs": sum(r["correct"] for r in runs),
        "accuracy": round(sum(r["correct"] for r in runs) / n, 3) if n else None,
        "questions_all_runs_correct": pass_all,
        "questions_same_verdict_every_run": consistent,
        "distinct_trajectories_per_question_mean": round(st.mean(len({tuple(x["trajectory"]) for x in rs}) for rs in by_q.values()), 2) if by_q else None,
        "no_verdict_runs": sum(1 for r in runs if r["verdict"] is None),
        "tool_calls_mean": round(st.mean(r["tool_calls"] for r in runs), 2) if n else None,
        "chat_calls_mean": round(st.mean(r["chat_calls"] for r in runs), 2) if n else None,
        "input_tokens_mean": round(st.mean(r["input_tokens"] for r in runs)) if n else None,
        "output_tokens_mean": round(st.mean(r["output_tokens"] for r in runs)) if n else None,
        "latency_s_median": round(st.median(lat), 2) if lat else None,
        "latency_s_p90": round(sorted(lat)[max(0, int(0.9 * len(lat)) - 1)], 2) if lat else None,
        "wrong_by_expected": dict(Counter(f"{r['expected']}->{r['verdict']}" for r in runs if not r["correct"])),
    }


def main(versions):
    out = {"versions": {}, "per_run": {}}
    for v in versions:
        runs = load_version(v)
        out["versions"][v] = summarize(runs)
        out["per_run"][v] = runs
    (ROOT / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for v, s in out["versions"].items():
        print(v, json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["v1"])
