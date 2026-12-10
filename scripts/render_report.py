"""Draw report/index.html from results.json: one row per run, one cell per span, grouped by question.

    python scripts/render_report.py v1 v2
Open report/index.html in a browser. The same picture is used in the write-up.
"""
import html
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
QS = {q["id"]: q for q in json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))}

COLORS = {"lookup_place": "#7c6cf0", "get_closures": "#e8a33d", "get_labor_rule": "#3fb6a8"}
VERDICT_LABEL = {"NO_WORK": "No work", "MAY_STAY_HOME": "May stay home", "WORK": "Go to work", None: "No answer"}


def cell(step):
    name = step.split("(")[0]
    arg = step[len(name) + 1:-1] if "(" in step else ""
    short = {"lookup_place": "place", "get_closures": "closures", "get_labor_rule": "rule"}.get(name, name)
    label = short + (f" {arg}" if arg else "")
    return f'<span class="c" style="--k:{COLORS.get(name, "#888")}">{html.escape(label)}</span>'


def table(v):
    runs = R["per_run"][v]
    by_q = {}
    for r in runs:
        by_q.setdefault(r["question"], []).append(r)
    rows = []
    for qid in sorted(by_q):
        rs = sorted(by_q[qid], key=lambda r: r["run"])
        ok = sum(r["correct"] for r in rs)
        q = QS[qid]
        rows.append(f'<tr class="qh"><th colspan="4"><span class="qid">{qid}</span> {html.escape(q["text"])}'
                    f'<span class="exp">expected: {VERDICT_LABEL[rs[0]["expected"]]} · {ok}/{len(rs)} right</span></th></tr>')
        for r in rs:
            steps = "".join(cell(s) for s in r["trajectory"]) or '<span class="none">no tool call</span>'
            mark = "ok" if r["correct"] else "bad"
            rows.append(f'<tr class="{mark}"><td class="run">run {r["run"]}</td><td class="steps">{steps}</td>'
                        f'<td class="v">{VERDICT_LABEL.get(r["verdict"], r["verdict"])}</td>'
                        f'<td class="num">{r["agent_s"]:.1f} s · {r["input_tokens"]:,} in</td></tr>')
    return "\n".join(rows)


def summary_rows(versions):
    keys = [("accuracy", "Runs with the right answer", lambda s: f'{s["correct_runs"]}/{s["runs"]}'),
            ("questions_all_runs_correct", "Questions right in all 5 runs", lambda s: f'{s["questions_all_runs_correct"]}/{s["questions"]}'),
            ("questions_same_verdict_every_run", "Questions with the same answer in all 5 runs", lambda s: f'{s["questions_same_verdict_every_run"]}/{s["questions"]}'),
            ("tool_calls_mean", "Tool calls per run (mean)", lambda s: f'{s["tool_calls_mean"]}'),
            ("input_tokens_mean", "Input tokens per run (mean)", lambda s: f'{s["input_tokens_mean"]:,}'),
            ("latency_s_median", "Seconds per run (median)", lambda s: f'{s["latency_s_median"]}')]
    head = "".join(f"<th>{html.escape(v)}</th>" for v in versions)
    body = ""
    for _, label, fmt in keys:
        body += f"<tr><td>{label}</td>" + "".join(
            f'<td class="num">{fmt(R["versions"][v])}</td>' for v in versions) + "</tr>"
    return f"<table class='sum'><tr><th></th>{head}</tr>{body}</table>"


def main(versions):
    sections = "".join(
        f'<section><h2>{html.escape(v)}</h2><table class="runs">{table(v)}</table></section>' for v in versions)
    legend = "".join(f'<span class="c" style="--k:{c}">{n}</span>' for n, c in COLORS.items())
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Typhoon Desk: 5 runs per question</title>
<style>
:root{{--bg:#181225;--panel:#221a33;--line:#3a2f52;--text:#ece8f3;--dim:#a99fbd;--ok:#5cc08a;--bad:#ef6a6a}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 "Segoe UI",system-ui,sans-serif}}
main{{max-width:1180px;margin:0 auto;padding:28px 20px 60px}}
h1{{font-size:24px;margin:0 0 6px}} h2{{font-size:17px;margin:28px 0 8px;color:var(--dim);text-transform:uppercase;letter-spacing:.06em}}
p.lead{{color:var(--dim);margin:0 0 18px;max-width:780px}}
table{{border-collapse:collapse;width:100%}} td,th{{padding:5px 8px;text-align:left;vertical-align:middle}}
.sum{{max-width:620px;background:var(--panel);border:1px solid var(--line);border-radius:8px}}
.sum th{{color:var(--dim);font-weight:600;border-bottom:1px solid var(--line)}} .sum td{{border-bottom:1px solid var(--line)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;color:var(--dim)}}
.runs tr.qh th{{font-weight:600;padding-top:14px;border-bottom:1px solid var(--line)}}
.qid{{font-family:Consolas,monospace;color:var(--dim);margin-right:6px}} .exp{{float:right;color:var(--dim);font-weight:400}}
.run{{width:56px;color:var(--dim);font-family:Consolas,monospace;font-size:12px}}
.steps{{display:flex;flex-wrap:wrap;gap:4px}}
.c{{display:inline-block;padding:2px 7px;border-radius:4px;background:color-mix(in srgb,var(--k) 28%,transparent);border:1px solid var(--k);font-size:12px;white-space:nowrap}}
.none{{color:var(--bad);font-size:12px}}
tr.bad .v{{color:var(--bad);font-weight:600}} tr.ok .v{{color:var(--ok)}} .v{{width:130px;white-space:nowrap}}
.legend{{display:flex;gap:6px;margin:8px 0 0}}
@media (max-width:700px){{.exp{{float:none;display:block}} .num{{display:none}} .v{{width:auto}}}}
</style></head><body><main>
<h1>Typhoon Desk: the same question, five runs each</h1>
<p class="lead">Each row is one agent run, rebuilt from the spans Sentry received (gen_ai.execute_tool). A cell is one tool call; red rows gave the wrong answer.
Model: Qwen2.5-7B-Instruct Q4_K_M on llama.cpp, temperature 0.7.</p>
{summary_rows(versions)}
<div class="legend">{legend}</div>
{sections}
</main></body></html>"""
    (ROOT / "report" / "index.html").write_text(doc, encoding="utf-8")
    print("wrote report/index.html")


if __name__ == "__main__":
    main(sys.argv[1:] or list(R["versions"]))
