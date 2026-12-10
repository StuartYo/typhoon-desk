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
CHAPTERS = ["Problem", "Live run", "The split", "The fix", "Before / after"]
LIVE = ROOT / "video" / "build" / "live"
IMG = ROOT / "docs" / "img"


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
.replay{position:absolute;right:30px;bottom:8px;font:700 15px Consolas;color:#14121f;background:#f1b71c;padding:4px 10px;border-radius:3px}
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
.grid .row{display:flex;align-items:center;height:62px;font:400 24px Consolas}
.grid .lab{width:96px;color:#9d93b8}
.chip{display:inline-block;padding:6px 10px;margin-right:6px;border-radius:3px;background:#2a2540;color:#f2eee6;font:400 20px Consolas}
.chip.t{border-left:5px solid #f1b71c}.chip.err{border-left-color:#e1567c;color:#e1567c}.chip.c{border-left:5px solid #6c5fc7}
.verd{margin-left:auto;font:700 26px Consolas;width:260px;text-align:right}
.toc{font:600 40px/1.7 "Segoe UI"}
.credit{font:400 22px/1.6 "Segoe UI";color:#b9b0d6}
.center{position:absolute;inset:34px 0 0 0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;padding:0 60px}
.mid{position:absolute;inset:34px 0 0 0;display:flex;flex-direction:column;justify-content:center;padding:0 90px}
.cards{display:flex;gap:16px;margin-top:34px}
.card{width:206px;height:170px;border-radius:12px;background:#211c30;display:flex;flex-direction:column;align-items:center;justify-content:center;border:3px solid #3a3352}
.card .r{font:600 22px Consolas;color:#9d93b8;margin-bottom:12px}.card .a{font:800 30px/1.1 "Segoe UI"}
.card.ok{border-color:#3fb8a0}.card.ok .a{color:#3fb8a0}.card.bad{border-color:#e1567c}.card.bad .a{color:#e1567c}
.win{position:absolute;border-radius:10px;overflow:hidden;box-shadow:0 18px 50px rgba(0,0,0,.55);border:1px solid #3a3352;background:#fff}
.win .bar{height:26px;background:#2a2540;display:flex;align-items:center;padding:0 12px;gap:7px;font:13px Consolas;color:#b9b0d6}
.win .bar i{width:11px;height:11px;border-radius:50%;display:inline-block}
.win .shot{position:relative}.win .shot img{display:block;width:100%}
.hl{position:absolute;border:4px solid #f1b71c;border-radius:6px;box-shadow:0 0 0 2000px rgba(20,18,31,.35)}
.cap{position:absolute;left:0;right:0;text-align:center;font:700 30px "Segoe UI";color:#f2eee6}
.term{background:#0f0d18;color:#e8e3f3;font:400 17px/1.55 Consolas,monospace;padding:14px 18px;height:100%;box-sizing:border-box;white-space:pre-wrap}
.term .t{color:#8a82a6}.term .y{color:#f1b71c}.term .p{color:#a99cf5}.term .g{color:#3fb8a0}.term .r{color:#e1567c}
.badge{position:absolute;right:30px;top:46px;font:700 16px Consolas;color:#14121f;background:#f1b71c;padding:5px 12px;border-radius:4px}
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


def window(img, left, top, width, title, box=None):
    """A browser-like frame around a real screenshot. box = (x, y, w, h) in % of the image, drawn as a highlight."""
    hl = f'<div class="hl" style="left:{box[0]}%;top:{box[1]}%;width:{box[2]}%;height:{box[3]}%"></div>' if box else ""
    return (f'<div class="win" style="left:{left}px;top:{top}px;width:{width}px"><div class="bar"><i style="background:#e1567c"></i>'
            f'<i style="background:#f1b71c"></i><i style="background:#3fb8a0"></i>&nbsp;{esc(title)}</div>'
            f'<div class="shot"><img src="{Path(img).as_uri()}">{hl}</div></div>')


def term_lines(events):
    """Terminal text for a live run, one entry per event, from the real event log (times are real)."""
    out = []
    for e in events:
        t = f'<span class="t">[{int(e["t"]) // 60}:{int(e["t"]) % 60:02d}]</span> '
        k = e["kind"]
        if k == "ask":
            out.append(f'<span class="p">$</span> python video/live_run.py {esc(e["version"])} q02')
            out.append(t + f'ask {esc(e["version"])}: {esc(e["question"])}')
        elif k == "chat_start":
            out.append(t + '<span class="p">chat</span> model call, waiting for the model ...')
        elif k == "chat_end":
            if e["tool_calls"]:
                out.append(t + f'<span class="p">chat</span> {e["input_tokens"]:,} in / {e["output_tokens"]} out, asks for: {esc(", ".join(e["tool_calls"]))}')
            else:
                v = (e.get("content") or "").strip().splitlines()[-1] if e.get("content") else "(empty)"
                out.append(t + f'<span class="p">chat</span> {e["input_tokens"]:,} in / {e["output_tokens"]} out, answer ends: <span class="y">{esc(v)}</span>')
        elif k == "tool_start":
            a = e["args"].get("query") or e["args"].get("county") or ""
            out.append(t + f'<span class="y">execute_tool</span> {esc(e["name"])}({esc(a)})')
        elif k == "tool_end":
            r = e["result"]
            if isinstance(r, dict) and "error" in r:
                txt = f'<span class="r">error: {esc(str(r["error"])[:60])}</span>'
            elif e["name"] == "lookup_place":
                m = (r.get("matches") or [r])[0] if isinstance(r, dict) else {}
                txt = esc(" ".join(str(m.get(x) or "") for x in ("county", "town")).strip() or "ok")
            elif e["name"] == "get_closures":
                shut = [x["area"] for x in (r.get("exceptions") or []) if x["kind"] != "school" and x["level"] == "work_and_class"]
                txt = esc(f'{r.get("county")} open, offices closed in: {", ".join(shut)}' if shut else f'{r.get("county")} open, no office closures')
            elif e["name"] == "check_work_day":
                txt = esc(f'verdict {r.get("verdict")}')
            else:
                txt = "rule text returned"
            out[-1] += f'  <span class="g">-&gt; {txt}</span>'
        elif k == "done":
            out.append(t + f'run finished, verdict <span class="y">{esc(e["verdict"])}</span>')
        elif k == "flushed":
            out.append(t + 'trace sent to Sentry Spotlight (localhost:8969)')
    return out


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    for f in OUT.glob("*.html"):
        f.unlink()
    S = R["versions"]
    v1, v2, base = S["v1"], S.get("v2"), S.get("no_tools")
    bq1 = R["by_question"]["v1"][STORY_Q]
    scenes = []

    # 1 hook: the five v1 answers, big and centered
    cards = "".join(f'<div class="card {"ok" if r["correct"] else "bad"}"><div class="r">run {r["run"]}</div>'
                    f'<div class="a">{esc(LABEL.get(r["verdict"], r["verdict"]))}</div></div>' for r in runs_of("v1", STORY_Q))
    scenes.append(page("01_hook", f'<div class="center"><h1 style="font-size:58px">Same question. Same agent.<br>'
                                  f'{bq1["runs"]} runs, <span class="amber">{len(bq1["verdicts"])} different answers.</span></h1>'
                                  f'<div class="cards">{cards}</div>'
                                  f'<p class="dim" style="margin-top:26px;font-size:22px">{esc(QS[STORY_Q]["text"])}</p></div>'))
    # 2 what / who: the real Spotlight trace in a window
    wf = IMG / "spotlight_v1_q02_r1_waterfall.png"
    scenes.append(page("02_what", '<div class="cap" style="top:40px">Typhoon Desk <span class="dim" style="font-weight:400">· a tool-calling agent, traced with Sentry</span></div>'
                       + window(wf, 170, 96, 940, "Sentry Spotlight · localhost:8969 · recorded run")))
    scenes.append(page("02_who", '<div class="cap" style="top:40px">For commuters, and for developers who trace agents</div>'
                       + window(wf, 170, 96, 940, "Sentry Spotlight · localhost:8969 · recorded run", box=(48.7, 33, 51.3, 31))))
    # 3 toc
    scenes.append(page("03_toc", '<div class="center"><h2 class="dim" style="font-size:34px">Coming up</h2>'
                                 '<div class="toc" style="text-align:left;font-size:44px">1&nbsp; The agent running, with its trace<br>'
                                 '2&nbsp; The span where the answers split<br>3&nbsp; The fix, before and after</div></div>'))
    # 4 problem
    nc, na, no = closed_areas()
    paras = [f'<p style="font-size:32px">Most of Taiwan went back to work, but our copy of the notice still lists <b class="amber">{na} towns and villages</b> closed.</p>',
             '<p style="font-size:32px">Labor rule, point 6: offices closed where you <b>live</b>? You may stay home, even if your office is open.</p>',
             '<p style="font-size:32px">An agent has to get that right <b class="amber">every time</b>, not 3 times out of 5.</p>']
    for k in range(1, 4):
        body = "".join(x if i < k else x.replace("<p ", '<p class="hide" ', 1).replace('class="hide" style="', 'style="visibility:hidden;', 1) for i, x in enumerate(paras))
        scenes.append(page(f"04_problem_{k}", f'<div class="mid"><h2 style="font-size:44px">1 November 2024, the day after Typhoon Kong-rey</h2>{body}</div>', chapter=0,
                           source="Sources: DGPA closure notice 2024-11-01 (simplified copy in data/) · Ministry of Labor FL049533 point 6"))
    # 5 live run: terminal frames from the real event log, then the real Spotlight screens of that run
    ev_file = LIVE / "v1_q02.events.json"
    live = {"frames": [], "spot": []}
    if ev_file.exists():
        events = json.loads(ev_file.read_text(encoding="utf-8"))
        lines = term_lines(events)
        real = events[-1]["t"]
        day = datetime.fromtimestamp(ev_file.stat().st_mtime).strftime("%Y-%m-%d")
        badge = f"REAL RUN · {day} · model waits cut, real time {int(real) // 60}:{int(real) % 60:02d}"
        n0 = 2
        for i in range(n0, len(lines) + 1):
            term = "<br>".join(lines[:i])
            name = f"05_live_{i:02d}"
            scenes.append(page(name, f'<div class="win" style="left:70px;top:90px;width:1140px;height:590px"><div class="bar"><i style="background:#e1567c"></i>'
                                     f'<i style="background:#f1b71c"></i><i style="background:#3fb8a0"></i>&nbsp;terminal · typhoon-desk</div>'
                                     f'<div class="term">{term}</div></div>', chapter=1, replay=badge))
            live["frames"].append(name)
        shots = sorted((LIVE / "spot_v1b").glob("*.png"))
        # (caption, highlight box in % of the screenshot)
        want = {"list_arrived": ("the trace arrives", (17.5, 18, 30, 8)),
                "waterfall": ("chat, five execute_tool spans, then chat", (48.9, 74, 51, 26)),
                "span": ("the last chat span read 1,301 input tokens", (49.5, 40, 50, 19)),
                "span_detail": ("and answered VERDICT: MAY_STAY_HOME", (48.6, 44, 51.4, 12))}
        for k, (title, box) in want.items():
            sh = next((x for x in shots if x.stem.split("_", 1)[1] == k), None)
            if sh:
                name = f"05_spot_{k}"
                scenes.append(page(name, f'<div class="cap" style="top:44px;font-size:24px">Sentry Spotlight, the same live run: {esc(title)}</div>'
                                         + window(sh, 190, 92, 900, "Sentry Spotlight · localhost:8969", box=box), chapter=1, replay=badge))
                live["spot"].append(name)
        live["verdict"] = next(e["verdict"] for e in events if e["kind"] == "done")
        live["expected"] = events[0].get("expected")
        live["real_s"] = real
    (ROOT / "video" / "build" / "live.json").write_text(json.dumps(live, indent=1), encoding="utf-8")
    # 6 the recorded wrong run, real Spotlight screens
    resp = IMG / "spotlight_v1_q02_r1_final_chat_response.png"
    scenes.append(page("06_rec_waterfall", '<div class="cap" style="top:44px;font-size:24px">Recorded v1 run 1 in Spotlight: two chat spans, five tool spans</div>'
                       + window(wf, 190, 92, 900, "Sentry Spotlight · recorded run", box=(48.7, 40, 51.3, 60)), chapter=2, replay="RECORDED RUN"))
    scenes.append(page("06_rec_answer", '<div class="cap" style="top:44px;font-size:24px">Its last chat span answers <span class="bad">VERDICT: WORK</span>. Right answer: <span class="ok">MAY STAY HOME</span></div>'
                       + window(resp, 120, 100, 1040, "Sentry Spotlight · recorded run · last chat span", box=(48.6, 62, 51.4, 13)), chapter=2, replay="RECORDED RUN"))
    # 7 five runs v1
    g = bq1["largest_group_identical_tool_results"]
    runs_txt = ", ".join(str(x) for x in g["runs"][:-1]) + " and " + str(g["runs"][-1])
    note = (f'Runs {runs_txt}: identical tool results, {g["distinct_verdicts"]} different answers. '
            'The split is in the final chat span.')
    scenes.append(page("07_five_v1", f'<div class="mid">{five_grid("v1", STORY_Q, note)}</div>', chapter=2, replay="RECORDED RUNS"))
    # 8 fix
    scenes.append(page("08_fix", '<div class="mid"><h2 style="font-size:46px">The fix: move the rule out of the model</h2>'
                       '<p style="font-size:32px">New tool <span class="mono amber">check_work_day</span> applies point 6 in code.</p>'
                       '<p style="font-size:32px">The model finds the places and copies the verdict.</p></div>', chapter=3))
    if v2:
        bq2 = R["by_question"]["v2"][STORY_Q]
        ok2 = bq2["correct_runs"]
        scenes.append(page("09_five_v2", '<div class="mid">' + five_grid("v2", STORY_Q, f'{ok2} of {bq2["runs"]} right by design: the tool and the grader use the same rule. '
                                                             'What changed: the model no longer splits the answer.', good=True) + '</div>',
                           chapter=3, replay="RECORDED RUNS"))
        cols = [("v1", v1), ("v2", v2)] + ([("no tools", base)] if base else [])

        def row(label, f):
            return f"<tr><td>{label}</td>" + "".join(f'<td class="n">{f(s)}</td>' for _, s in cols) + "</tr>"
        tbl = ("<table style='font-size:30px'><tr><th></th>" + "".join(f"<th>{c}</th>" for c, _ in cols) + "</tr>"
               + row("Right answers", lambda s: f'{s["correct_runs"]} / {s["runs"]}')
               + row("Questions with one answer", lambda s: f'{s["questions_same_verdict_every_run"]} / {s["questions"]}')
               + row("Model calls per run", lambda s: f'{s["chat_calls_mean"]}')
               + row("Input tokens per run", lambda s: f'{s["input_tokens_mean"]:,}')
               + "</table>")
        qn = len(R["sample"]["v1"]["questions"])
        rpq = max(R["sample"]["v1"]["runs_per_question"].values())
        scenes.append(page("10_results", f'<div class="mid"><h2 style="font-size:44px">Same {qn} questions, {rpq} runs each</h2>{tbl}'
                           f'<p class="dim" style="margin-top:22px;font-size:20px">From scripts/report.py over the exported traces (results.json).</p></div>', chapter=4))
        scenes.append(page("11_limits", '<div class="mid"><h2 style="font-size:46px">Limits</h2>'
                           f'<p style="font-size:32px">{qn} questions x {rpq} runs per version. One local 7B model.</p>'
                           '<p style="font-size:32px">The closure file is a simplified copy of the notice.</p></div>', chapter=4))
    scenes.append(page("12_close", '<div class="center"><h1>Typhoon Desk</h1>'
                       f'<p style="font-size:34px">{len(bq1["verdicts"])} answers before the fix, 1 after.</p>'
                       '<p style="font-size:30px">Next: all 16 questions, ten runs each, into Sentry cloud.</p>'
                       '<p style="font-size:30px">Code and write-up: links in the post.</p>'
                       '<p class="credit" style="margin-top:40px">Narration: synthetic voice (Kokoro TTS, voice af_heart).<br>'
                       'Model: Qwen2.5-7B-Instruct via llama.cpp. Tracing: sentry-sdk, Sentry Spotlight.</p></div>'))
    (ROOT / "video" / "build" / "scenes.json").write_text(json.dumps(scenes, indent=1), encoding="utf-8")
    print(len(scenes), "scenes")


if __name__ == "__main__":
    main()
