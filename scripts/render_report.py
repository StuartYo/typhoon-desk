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

COLORS = {"lookup_place": "#7c6cf0", "get_closures": "#e8a33d", "get_labor_rule": "#3fb6a8", "check_work_day": "#5cc08a"}
VERDICT_LABEL = {"NO_WORK": "No work", "MAY_STAY_HOME": "May stay home", "WORK": "Go to work", None: "No answer"}


def cell(step):
    name = step.split("(")[0]
    arg = step[len(name) + 1:-1] if "(" in step else ""
    short = {"lookup_place": "place", "get_closures": "closures", "get_labor_rule": "rule", "check_work_day": "check_work_day"}.get(name, name)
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
            if r.get("override"):
                steps += f'<span class="c" style="--k:#ef6a6a">guard: model said {html.escape(str(r["override"]["model_said"]))}</span>'
            err = sum(1 for t in r.get("tool_io", []) if '"error"' in (t[2] or ""))
            if err:
                steps += f'<span class="none">{err} tool error{"s" if err > 1 else ""}</span>'
            rows.append(f'<tr class="{mark}"><td class="run">run {r["run"]}</td><td class="steps">{steps}</td>'
                        f'<td class="v">{VERDICT_LABEL.get(r["verdict"], r["verdict"])}</td>'
                        f'<td class="num">{r["agent_s"]:.1f} s · {r["input_tokens"]:,} in</td></tr>')
    return "\n".join(rows)


def summary_rows(versions):
    keys = [("accuracy", "Runs with the right answer", lambda s: f'{s["correct_runs"]}/{s["runs"]}'),
            ("questions_all_runs_correct", "Questions right in every run", lambda s: f'{s["questions_all_runs_correct"]}/{s["questions"]}'),
            ("questions_same_verdict_every_run", "Questions with the same answer in every run", lambda s: f'{s["questions_same_verdict_every_run"]}/{s["questions"]}'),
            ("tool_calls_mean", "Tool calls per run (mean)", lambda s: f'{s["tool_calls_mean"]}'),
            ("chat_calls_mean", "Model calls per run (mean)", lambda s: f'{s["chat_calls_mean"]}'),
            ("guard_overrides", "Verdicts replaced by the v2 guard", lambda s: f'{s["guard_overrides"]}'),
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
        f'<section><h2>{html.escape(v)}</h2><div class="scroll"><table class="runs">{table(v)}</table></div></section>' for v in versions)
    legend = "".join(f'<span class="c" style="--k:{c}">{n}</span>' for n, c in COLORS.items())
    doc = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Typhoon Desk: 5 runs per question</title>
<style>
:root{{--bg:#181225;--panel:#221a33;--line:#3a2f52;--text:#ece8f3;--dim:#a99fbd;--ok:#5cc08a;--bad:#ef6a6a;--cta:#f1b71c}}
*{{box-sizing:border-box}} body{{margin:0;background:var(--bg);color:var(--text);font:14px/1.45 "Segoe UI",system-ui,sans-serif}}
main{{max-width:1500px;margin:0 auto;padding:28px 24px 60px}}
.top{{display:grid;grid-template-columns:minmax(0,1fr);gap:24px 40px;align-items:start}}
@media (min-width:1100px){{.top{{grid-template-columns:minmax(0,1fr) minmax(0,1.1fr)}}}}
h1{{font-size:26px;line-height:1.2;margin:0 0 10px}} h2{{font-size:17px;margin:28px 0 8px;color:var(--dim);text-transform:uppercase;letter-spacing:.06em}}
p.lead{{color:var(--dim);margin:0 0 8px;max-width:640px;font-size:15px}}
.actions{{display:flex;flex-wrap:wrap;align-items:center;gap:10px 18px;margin:16px 0 0}}
a.cta{{display:inline-block;background:var(--cta);color:#181225;font-weight:700;font-size:17px;padding:12px 22px;border-radius:8px;text-decoration:none}}
a.cta:hover,a.cta:focus-visible{{background:#ffd04d;outline:2px solid #fff;outline-offset:2px}}
a.more{{color:var(--dim);font-size:14px}}
table{{border-collapse:collapse;width:100%}} td,th{{padding:5px 8px;text-align:left;vertical-align:middle}}
.scroll{{overflow-x:auto;-webkit-overflow-scrolling:touch;max-width:100%}}
.sum{{background:var(--panel);border:1px solid var(--line);border-radius:8px;min-width:460px}}
.sum th{{color:var(--dim);font-weight:600;border-bottom:1px solid var(--line)}} .sum td{{border-bottom:1px solid var(--line)}}
.num{{font-variant-numeric:tabular-nums;text-align:right;white-space:nowrap;color:var(--dim)}}
.runs{{min-width:640px}}
.runs tr.qh th{{font-weight:600;padding-top:14px;border-bottom:1px solid var(--line)}}
.qid{{font-family:Consolas,monospace;color:var(--dim);margin-right:6px}} .exp{{float:right;color:var(--dim);font-weight:400}}
.run{{width:56px;color:var(--dim);font-family:Consolas,monospace;font-size:12px}}
.steps{{display:flex;flex-wrap:wrap;gap:4px}}
.c{{display:inline-block;padding:2px 7px;border-radius:4px;background:color-mix(in srgb,var(--k) 28%,transparent);border:1px solid var(--k);font-size:12px;white-space:nowrap}}
.none{{color:var(--bad);font-size:12px}}
tr.bad .v{{color:var(--bad);font-weight:600}} tr.ok .v{{color:var(--ok)}} .v{{width:130px;white-space:nowrap}}
.legend{{display:flex;flex-wrap:wrap;gap:6px;margin:8px 0 0}} .foot{{color:var(--dim);font-size:12px;margin:6px 0 0;max-width:620px}}
@media (max-width:700px){{main{{padding:20px 14px 48px}} h1{{font-size:22px}}}}
</style></head><body><main>
<div class="top"><div>
<h1>Typhoon Desk: the same question, five runs each</h1>
<p class="lead">Each row is one agent run, rebuilt from its Sentry spans.</p>
<p class="lead">A cell is one tool call. Red rows gave the wrong answer.</p>
<p class="lead">{html.escape(R.get("note", ""))}</p>
<div class="actions"><a class="cta" href="#runs">See the 5 runs side by side</a>
<a class="more" href="../docs/TRACING.md">How the spans were recorded</a></div>
</div><div>
<div class="scroll">{summary_rows(versions)}</div>
<p class="foot">Seconds are not a fair comparison between versions: v1 ran while the machine was busy with other jobs, v2 ran later when it was quieter.</p>
<div class="legend">{legend}</div>
</div></div>
<div id="runs">{sections}</div>
</main></body></html>"""
    (ROOT / "report" / "index.html").write_text(doc, encoding="utf-8")
    print("wrote report/index.html")


if __name__ == "__main__":
    main(sys.argv[1:] or list(R["versions"]))
