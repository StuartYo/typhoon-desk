"""Turn runs/<version>/*.json (the exported Sentry transactions) into results.json and report/index.html.

Every number in the write-up comes from here:
    python scripts/report.py v1 v2 no_tools
"""
import json
import math
import statistics as st
from datetime import datetime
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from typhoon_desk.tools import CLOSURES, truth  # noqa: E402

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
        cached = sum(int(span_data(s, "gen_ai.usage.input_tokens.cached", 0) or 0) for s in chats)
        q = QS[res["question"]]
        expected = truth(q["home"], q["work"], q["route"], q["date"])
        traj, tool_io = [], []
        for s in tools:
            tool_io.append([span_data(s, "gen_ai.tool.name", "?"), span_data(s, "gen_ai.tool.call.arguments", ""),
                            span_data(s, "gen_ai.tool.call.result", "")])
            name = span_data(s, "gen_ai.tool.name", "?")
            args = json.loads(span_data(s, "gen_ai.tool.call.arguments", "{}") or "{}")
            traj.append(name if name != "get_closures" else f"get_closures({args.get('county', '?')})")
        runs.append({
            "question": res["question"], "run": res["run"], "verdict": res["verdict"], "expected": expected,
            "correct": res["verdict"] == expected, "trajectory": traj, "tool_io": tool_io,
            "override": res.get("override"),
            "chat_calls": len(chats), "tool_calls": len(tools),
            "tool_errors": sum(1 for s in tools if s.get("status") not in (None, "ok")),
            "input_tokens": in_tok, "output_tokens": out_tok, "cached_input_tokens": cached,
            "agent_s": round(dur(agent[0]), 2) if agent else res.get("wall_s"),
            "model_s": round(sum(dur(s) for s in chats), 2),
        })
    return runs


def first_divergence(rs):
    """Where do the runs of one question stop agreeing? Index into the tool calls, or 'final answer'."""
    seqs = [[(t[0], t[1]) for t in r["tool_io"]] for r in rs]
    for i in range(max(len(x) for x in seqs)):
        if len({tuple(x[i]) if i < len(x) else None for x in seqs}) > 1:
            return f"tool call {i + 1}"
    return "final answer" if len({r["verdict"] for r in rs}) > 1 else "none"


def by_question(runs):
    by_q = defaultdict(list)
    for r in runs:
        by_q[r["question"]].append(r)
    out = {}
    for qid, rs in sorted(by_q.items()):
        same_io = defaultdict(set)
        groups = defaultdict(list)
        for r in rs:
            key = json.dumps([t[2] for t in r["tool_io"]], ensure_ascii=False)  # tool results only
            same_io[key].add(r["verdict"])
            groups[key].append(r)
        big = max(groups.values(), key=len)
        out[qid] = {
            "expected": rs[0]["expected"],
            "runs": len(rs),
            "correct_runs": sum(r["correct"] for r in rs),
            "verdicts": dict(Counter(str(r["verdict"]) for r in rs)),
            "distinct_tool_paths": len({json.dumps([(t[0], t[1]) for t in r["tool_io"]], ensure_ascii=False) for r in rs}),
            "same_tool_results_different_verdict": any(len(v) > 1 for v in same_io.values()),
            "first_divergence": first_divergence(rs),
            "largest_group_identical_tool_results": {
                "runs": sorted(r["run"] for r in big),
                "verdicts": dict(Counter(str(r["verdict"]) for r in big)),
                "distinct_verdicts": len({r["verdict"] for r in big})},
        }
    return out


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
        "latency_s_p90": round(sorted(lat)[max(0, math.ceil(0.9 * len(lat)) - 1)], 2) if lat else None,
        "questions_split_after_identical_tool_results": sum(
            1 for x in by_question(runs).values() if x["same_tool_results_different_verdict"]),
        "model_time_share": round(sum(r["model_s"] for r in runs) / max(1e-9, sum(r["agent_s"] for r in runs)), 4),
        "cached_input_share": round(sum(r["cached_input_tokens"] for r in runs) / max(1, sum(r["input_tokens"] for r in runs)), 3),
        "tool_errors": sum(r["tool_errors"] for r in runs),
        "county_args_not_official": sum(1 for r in runs for t in r["tool_io"] if t[0] == "get_closures"
                                        and json.loads(t[1] or "{}").get("county") != json.loads(t[2] or "{}").get("county")),
        "get_closures_calls": sum(1 for r in runs for t in r["tool_io"] if t[0] == "get_closures"),
        "guard_overrides": sum(1 for r in runs if r.get("override")),
        "model_verdict_correct_before_guard": sum(
            1 for r in runs if ((r["override"] or {}).get("model_said") if r.get("override") else r["verdict"]) == r["expected"]),
        "wrong_by_expected": dict(Counter(f"{r['expected']}->{r['verdict']}" for r in runs if not r["correct"])),
    }


def _times(n):
    return {1: "once", 2: "twice"}.get(n, f"{n} times")


def _and(xs):
    xs = [str(x) for x in xs]
    return xs[0] if len(xs) == 1 else ", ".join(xs[:-1]) + " and " + xs[-1]


def text_bits(out):
    """Short phrases for the write-up, built from the same numbers."""
    t = {}
    day = CLOSURES["dates"]["2024-11-01"]
    t["closed_areas"] = str(sum(1 for e in day["counties"].values() for x in e["exceptions"]
                                if x["kind"] != "school" and x["level"] == "work_and_class"))
    s1 = out["sample"].get("v1")
    if s1:
        ids = s1["questions"]
        rpq = max(s1["runs_per_question"].values())
        t["sample_ids"] = ",".join(ids)
        t["sample_size"] = str(len(ids))
        t["runs_per_question"] = str(rpq)
        t["sample_note"] = f"{len(ids)} questions x {rpq} runs per version ({len(ids) * rpq} runs each)"
    for v, qs in out["by_question"].items():
        for qid, b in qs.items():
            vs = sorted(b["verdicts"].items(), key=lambda kv: -kv[1])
            t[f"{qid}_{v}_verdicts"] = _and([f"{k} {_times(n)}" for k, n in vs])
            t[f"{qid}_{v}_group_runs"] = _and(b["largest_group_identical_tool_results"]["runs"])
    return t


def main(versions):
    out = {"note": "Small sample. Each version ran the same questions the number of times shown in 'sample'. "
                   "Local Qwen2.5-7B-Instruct Q4_K_M via llama.cpp, temperature 0.7.",
           "sample": {}, "versions": {}, "by_question": {}, "per_run": {}}
    for v in versions:
        runs = load_version(v)
        qs = sorted({r["question"] for r in runs})
        out["sample"][v] = {"questions": qs, "runs_per_question": dict(Counter(r["question"] for r in runs))}
        out["versions"][v] = summarize(runs)
        out["by_question"][v] = by_question(runs)
        out["per_run"][v] = runs
    out["text"] = text_bits(out)
    if "sample_note" in out["text"]:
        out["note"] = (f"Small sample: {out['text']['sample_note']}. "
                       "Local Qwen2.5-7B-Instruct Q4_K_M via llama.cpp, temperature 0.7.")
    (ROOT / "results.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    for v, s in out["versions"].items():
        print(v, json.dumps(s, ensure_ascii=False))


if __name__ == "__main__":
    main(sys.argv[1:] or ["v1"])
