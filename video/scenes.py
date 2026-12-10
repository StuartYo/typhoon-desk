"""Write one HTML file per video scene, using only results.json, runs/*.json and the data files.

    python video/scenes.py            -> video/build/scenes/*.html and video/build/scenes.json
Then video/render.js screenshots each scene to PNG. Every number on screen comes from here.
"""
import html
import json
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from typhoon_desk.tools import CLOSURES  # noqa: E402

OUT = ROOT / "video" / "build" / "scenes"
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
QS = {q["id"]: q for q in json.loads((ROOT / "eval" / "questions.json").read_text(encoding="utf-8"))}
STORY_Q = "q02"
LABEL = {"NO_WORK": "NO WORK", "MAY_STAY_HOME": "MAY STAY HOME", "WORK": "WORK", None: "NO ANSWER", "None": "NO ANSWER"}
CHAPTERS = ["Problem", "Trace replay", "The fix", "Before / after"]


def esc(s):
    return html.escape(str(s))


def ts(x):
    return datetime.fromisoformat(x.replace("Z", "+00:00")).timestamp()


CSS = """
html,body{margin:0;width:1280px;height:720px;overflow:hidden;background:#14121f;color:#f2eee6;font-family:"Segoe UI",sans-serif}
.pad{position:absolute;inset:0;padding:70px 80px 60px}
.prog{position:absolute;left:0;right:0;top:0;height:34px;display:flex;background:#1d1a2c;font:600 14px Consolas,monospace}
.prog div{flex:1;display:flex;align-items:center;justify-content:center;color:#6f6790;border-right:1px solid #14121f}
.prog div.on{background:#6c5fc7;color:#fff}.prog div.done{color:#b9b0d6}
h1{font:700 64px/1.08 "Segoe UI";margin:0 0 18px;letter-spacing:-1px}
h2{font:700 40px/1.15 "Segoe UI";margin:0 0 22px}
p,li{font:400 27px/1.45 "Segoe UI";color:#d9d2c4;margin:0 0 12px}
.mono{font-family:Consolas,monospace}
.dim{color:#9d93b8}.ok{color:#3fb8a0}.bad{color:#e1567c}.amber{color:#f1b71c}
.src{position:absolute;left:80px;bottom:30px;font:400 16px Consolas,monospace;color:#8a82a6}
.replay{position:absolute;right:30px;top:46px;font:700 15px Consolas;color:#14121f;background:#f1b71c;padding:4px 10px;border-radius:3px}
.tree{font:400 22px/1.0 Consolas,monospace;margin-top:6px}
.sp{display:flex;align-items:center;height:44px}
.sp .nm{width:520px;white-space:nowrap;overflow:hidden}
.sp .bar{height:20px;border-radius:2px}
.sp .d{margin-left:10px;font-size:17px;color:#9d93b8;white-space:nowrap}
.k-agent{background:#9d93b8}.k-chat{background:#6c5fc7}.k-tool{background:#f1b71c}.k-guard{background:#3fb8a0}
.note{margin-top:18px;font:400 24px/1.4 "Segoe UI";color:#f2eee6;border-left:4px solid #e1567c;padding:6px 16px;background:#211c30}
.note.good{border-color:#3fb8a0}
table{border-collapse:collapse;font:400 24px "Segoe UI"}
td,th{padding:10px 18px;border-bottom:1px solid #2c2741;text-align:left}
th{color:#9d93b8;font-weight:600}
td.n{text-align:right;font-family:Consolas,monospace}
.grid .row{display:flex;align-items:center;height:56px;font:400 20px Consolas}
.grid .lab{width:80px;color:#9d93b8}
.chip{display:inline-block;padding:5px 9px;margin-right:6px;border-radius:3px;background:#2a2540;color:#f2eee6;font:400 17px Consolas}
.chip.t{border-left:5px solid #f1b71c}.chip.err{border-left-color:#e1567c;color:#e1567c}.chip.c{border-left:5px solid #6c5fc7}
.verd{margin-left:auto;font:700 22px Consolas;width:230px;text-align:right}
.toc{font:600 40px/1.7 "Segoe UI"}
.credit{font:400 22px/1.6 "Segoe UI";color:#b9b0d6}
"""


def page(name, body, chapter=None, replay=None, source=None):
    prog = ""
    if chapter is not None:
        cells = []
        for i, c in enumerate(CHAPTERS):
            cls = "on" if i == chapter else ("done" if i < chapter else "")
            cells.append(f'<div class="{cls}">{esc(c)}</div>')
        prog = f'<div class="prog">{"".join(cells)}</div>'
    tag = f'<div class="replay">{esc(replay)}</div>' if replay else ""
    src = f'<div class="src">{esc(source)}</div>' if source else ""
    doc = f'<!DOCTYPE html><html><head><meta charset="utf-8"><style>{CSS}</style></head><body>{prog}{tag}<div class="pad">{body}</div>{src}</body></html>'
    (OUT / f"{name}.html").write_text(doc, encoding="utf-8")
    return name


def runs_of(v, qid):
    return sorted([r for r in R["per_run"].get(v, []) if r["question"] == qid], key=lambda r: r["run"])


def closed_areas(date="2024-11-01"):
    day = CLOSURES["dates"][date]
    counties = sum(1 for e in day["counties"].values() if e["status"] == "work_and_class")
    areas = sum(1 for e in day["counties"].values() for x in e["exceptions"]
                if x["kind"] != "school" and x["level"] == "work_and_class")
    with_areas = sum(1 for e in day["counties"].values() if e["status"] == "open" and any(
        x["kind"] != "school" and x["level"] == "work_and_class" for x in e["exceptions"]))
    return counties, areas, with_areas


def span_rows(v, qid, run, upto=None, guard_note=None):
    tx = json.loads((ROOT / "runs" / v / f"{qid}_r{run}.json").read_text(encoding="utf-8"))
    spans = [s for s in tx["spans"] if s["op"].startswith("gen_ai.")]
    t0 = ts(tx["start_timestamp"])
    total = ts(tx["timestamp"]) - t0
    scale = 560 / total
    rows = []
    for s in spans:
        a, b = ts(s["start_timestamp"]) - t0, ts(s["timestamp"]) - t0
        d = s.get("data") or {}
        if s["op"] == "gen_ai.invoke_agent":
            k, nm, depth = "k-agent", "invoke_agent Typhoon Desk", 0
        elif s["op"].startswith("gen_ai.chat"):
            k, depth = "k-chat", 1
            nm = f'chat  {d.get("gen_ai.usage.input_tokens", "?")} in / {d.get("gen_ai.usage.output_tokens", "?")} out'
        else:
            k, depth = "k-tool", 1
            args = json.loads(d.get("gen_ai.tool.call.arguments") or "{}")
            arg = args.get("county") or args.get("query") or ("" if not args else "...")
            nm = f'execute_tool {d.get("gen_ai.tool.name")}' + (f"({arg})" if arg else "")
        dur = b - a
        dtxt = f"{dur:.1f} s" if dur >= 0.1 else f"{dur * 1000:.2f} ms"
        rows.append((a, depth, k, nm, max(3, (b - a) * scale), a * scale, dtxt))
    rows.sort(key=lambda r: (r[0], r[1]))
    if upto is not None:
        rows = rows[:upto]
    out = []
    for a, depth, k, nm, w, x, dtxt in rows:
        out.append(f'<div class="sp"><span class="nm" style="padding-left:{depth * 26}px">{esc(nm)}</span>'
                   f'<span style="width:{x:.0f}px"></span><i class="bar {k}" style="width:{w:.0f}px"></i><span class="d">{dtxt}</span></div>')
    return "".join(out), len(rows), total, tx


def five_grid(v, qid, note, good=False):
    rows = []
    for r in runs_of(v, qid):
        chips = "".join(f'<span class="chip t{" err" if chr(34) + "error" + chr(34) in (t[2] or "") else ""}">'
                        f'{esc(t[0].replace("get_", "").replace("lookup_", ""))}</span>' for t in r["tool_io"])
        cls = "ok" if r["correct"] else "bad"
        rows.append(f'<div class="row"><span class="lab">run {r["run"]}</span>{chips}<span class="chip c">final chat</span>'
                    f'<span class="verd {cls}">{esc(LABEL.get(r["verdict"], r["verdict"]))}</span></div>')
    q = QS[qid]
    exp = R["by_question"][v][qid]["expected"]
    return (f'<h2>{esc(v)}: the same question, {len(rows)} runs</h2>'
            f'<p class="dim" style="font-size:21px">{esc(q["text"])} &nbsp; Right answer: <b class="ok">{esc(LABEL[exp])}</b></p>'
            f'<div class="grid">{"".join(rows)}</div><div class="note{" good" if good else ""}">{note}</div>')


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    S = R["versions"]
    v1, v2, base = S["v1"], S.get("v2"), S.get("no_tools")
    bq1 = R["by_question"]["v1"][STORY_Q]
    vc = bq1["verdicts"]
    scenes = []

    # 1 hook
    verdict_txt = " &nbsp;/&nbsp; ".join(f'<span class="{"ok" if k == bq1["expected"] else "bad"}">{esc(LABEL[k])} x{n}</span>' for k, n in vc.items())
    scenes.append(page("01_hook", f'<div style="margin-top:120px"><h1>Same question. Same model.<br>{bq1["runs"]} runs.</h1>'
                                  f'<p style="font-size:38px;margin-top:30px">{verdict_txt}</p></div>'))
    # 2 what + team
    scenes.append(page("02_what", '<div style="margin-top:90px"><h1>Typhoon Desk</h1>'
                                  '<p style="font-size:32px">A small tool-calling agent that tells a worker in Taiwan<br>'
                                  'whether they must go to work on a typhoon day.</p>'
                                  '<p class="dim">Traced with Sentry: invoke_agent, chat and execute_tool spans.</p>'
                                  '<p style="margin-top:40px">For commuters reading closure notices,<br>and for developers who debug tool-calling agents.</p></div>'))
    # 3 toc
    scenes.append(page("03_toc", '<div style="margin-top:110px"><h2 class="dim">Next</h2>'
                                 '<div class="toc">1&nbsp; A replay of the trace<br>2&nbsp; The fix<br>3&nbsp; Before and after numbers</div></div>'))
    # 4 problem
    nc, na, no = closed_areas()
    paras = [f'<p>Most of Taiwan went back to work. Our copy of the notice still lists <b class="amber">{na} towns and villages</b> closed across {no} counties, plus <b class="amber">{nc}</b> county closed whole.</p>',
             '<p>Labor Ministry rule, point 6: if offices are closed where you <b>live</b> or must pass through, you may stay home even if your office is open.</p>',
             '<p>Agents are also inconsistent on repeats. In tau-bench (2024), a GPT-4o agent got a retail task right in all 8 tries less than 25% of the time.</p>']
    for k in range(1, 4):
        body = "".join(x if i < k else x.replace("<p>", '<p style="visibility:hidden">', 1) for i, x in enumerate(paras))
        scenes.append(page(f"04_problem_{k}", '<h2>1 November 2024, the day after Typhoon Kong-rey</h2>' + body, chapter=0,
                           source="Sources: DGPA closure notice 2024-11-01 (simplified copy in data/) · MOL FL049533 point 6 · Yao et al. 2024, arXiv 2406.12045"))
    # 5 replay frames of one wrong v1 run
    wrong = [r for r in runs_of("v1", STORY_Q) if not r["correct"]]
    pick = (wrong or runs_of("v1", STORY_Q))[0]
    _, n, total, tx = span_rows("v1", STORY_Q, pick["run"])
    rec = datetime.fromisoformat(tx["start_timestamp"].replace("Z", "+00:00")).astimezone().strftime("%Y-%m-%d")
    tag = f"REPLAY of a recorded run · {rec} · real time {total:.0f} s"
    for i in range(1, n + 1):
        rows, _, _, _ = span_rows("v1", STORY_Q, pick["run"], upto=i)
        note = ""
        if i == n:
            note = (f'<div class="note">Tool results said Wulai offices were closed. The last chat span answered '
                    f'<b class="bad">{esc(LABEL[pick["verdict"]])}</b>. Right answer: <b class="ok">{esc(LABEL[pick["expected"]])}</b>.</div>')
        scenes.append(page(f"05_replay_{i:02d}", f'<h2>v1 · {STORY_Q} · run {pick["run"]}</h2><div class="tree">{rows}</div>{note}',
                           chapter=1, replay=tag))
    # 6 five runs v1
    g = bq1["largest_group_identical_tool_results"]
    runs_txt = ", ".join(str(x) for x in g["runs"][:-1]) + " and " + str(g["runs"][-1])
    note = (f'Runs {runs_txt} got identical tool results, byte for byte, and still gave {g["distinct_verdicts"]} different answers. '
            'The split is in the final chat span, where the model applies the rule in words.')
    scenes.append(page("06_five_v1", five_grid("v1", STORY_Q, note), chapter=1, replay="REPLAY of recorded runs"))
    # 7 spotlight screenshot slot (filled by render step)
    scenes.append(page("07_spotlight", '<img src="../../spotlight_trace.png" style="position:absolute;left:0;top:34px;width:1280px;height:686px;object-fit:cover;object-position:left top">',
                       chapter=1, replay="Sentry Spotlight, local, recorded run"))
    # 8 fix
    scenes.append(page("08_fix", '<h2>The fix: move the rule out of the model</h2>'
                       '<p>v2 adds one tool, <span class="mono amber">check_work_day</span>. It applies point 6 in code.</p>'
                       '<p>The model finds the places, calls the tool, and copies its verdict.</p>'
                       '<p>If the model writes a different verdict, the code verdict wins, and the trace gets '
                       '<span class="mono amber">typhoon_desk.verdict_override</span>.</p>', chapter=2))
    if v2:
        bq2 = R["by_question"]["v2"][STORY_Q]
        ok2 = bq2["correct_runs"]
        scenes.append(page("09_five_v2", five_grid("v2", STORY_Q, f'{ok2} of {bq2["runs"]} runs right, {len(bq2["verdicts"])} answer{"s" if len(bq2["verdicts"]) > 1 else ""}. The verdict now comes from check_work_day.', good=ok2 == bq2["runs"]),
                           chapter=2, replay="REPLAY of recorded runs"))
        # 10 results table
        cols = [("v1", v1), ("v2", v2)] + ([("no tools", base)] if base else [])
        def row(label, f):
            return f"<tr><td>{label}</td>" + "".join(f'<td class="n">{f(s)}</td>' for _, s in cols) + "</tr>"
        tbl = ("<table><tr><th></th>" + "".join(f"<th>{c}</th>" for c, _ in cols) + "</tr>"
               + row("Right answers", lambda s: f'{s["correct_runs"]} / {s["runs"]}')
               + row("Questions with one answer in all runs", lambda s: f'{s["questions_same_verdict_every_run"]} / {s["questions"]}')
               + row("Model calls per run", lambda s: f'{s["chat_calls_mean"]}')
               + row("Input tokens per run", lambda s: f'{s["input_tokens_mean"]:,}')
               + row("Output tokens per run", lambda s: f'{s["output_tokens_mean"]:,}')
               + "</table>")
        qn = len(R["sample"]["v1"]["questions"])
        rpq = max(R["sample"]["v1"]["runs_per_question"].values())
        scenes.append(page("10_results", f'<h2>Same {qn} questions, {rpq} runs each</h2>{tbl}'
                           f'<p class="dim" style="margin-top:22px;font-size:21px">Computed by scripts/report.py from the exported traces (results.json). Seconds are left out: v1 and v2 ran under different load on a shared machine.</p>',
                           chapter=3))
        # 11 limits
        scenes.append(page("11_limits", '<h2>Limits</h2>'
                           f'<p>Small sample: {qn} questions x {rpq} runs per version.</p>'
                           '<p>One local model (Qwen2.5-7B-Instruct, 4-bit) on a shared GPU, so the seconds are slow.</p>'
                           '<p>The closure file is a simplified copy of the official notice.</p>', chapter=3))
    # 12 close
    scenes.append(page("12_close", '<div style="margin-top:70px"><h1>Typhoon Desk</h1>'
                       '<p style="font-size:30px">Next: run all 16 questions, ten times each, into Sentry cloud.</p>'
                       '<p style="font-size:30px">Code and write-up: links in the post.</p>'
                       '<p class="credit" style="margin-top:60px">Narration: synthetic voice (Kokoro TTS, voice af_heart).<br>'
                       'Model: Qwen2.5-7B-Instruct via llama.cpp. Tracing: sentry-sdk, Sentry Spotlight.<br>'
                       'Screens are replays of recorded runs.</p></div>'))
    (ROOT / "video" / "build" / "scenes.json").write_text(json.dumps(scenes, indent=1), encoding="utf-8")
    print(len(scenes), "scenes")


if __name__ == "__main__":
    main()
