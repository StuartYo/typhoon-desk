"""Write the narration text for the demo video from results.json, so spoken numbers match the data.

    python video/narration.py  -> video/build/narration.json  ([{id, text, gap_after, scenes}])
Each segment lists the scenes shown while it plays.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
R = json.loads((ROOT / "results.json").read_text(encoding="utf-8"))
sys.path.insert(0, str(ROOT / "video"))
from scenes import closed_areas  # noqa: E402

WORDS = {0: "zero", 1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight",
         9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen",
         16: "sixteen", 17: "seventeen", 18: "eighteen", 19: "nineteen", 20: "twenty"}
SAY = {"NO_WORK": "no work", "MAY_STAY_HOME": "may stay home", "WORK": "go to work", "None": "no answer"}


def w(n):
    return WORDS.get(n, str(n))


def answers(n):
    return "one answer" if n == 1 else f"{w(n)} different answers"


def main():
    S = R["versions"]
    v1, v2, base = S["v1"], S["v2"], S["no_tools"]
    b1, b2 = R["by_question"]["v1"]["q02"], R["by_question"]["v2"]["q02"]
    g = b1["largest_group_identical_tool_results"]
    n1, n2 = len(b1["verdicts"]), len(b2["verdicts"])
    qn = len(R["sample"]["v1"]["questions"])
    rpq = max(R["sample"]["v1"]["runs_per_question"].values())
    nc, na, nco = closed_areas()
    pick = next(r for r in sorted(R["per_run"]["v1"], key=lambda r: r["run"]) if r["question"] == "q02" and not r["correct"])
    runs_said = ", ".join(w(x) for x in g["runs"][:-1]) + " and " + w(g["runs"][-1])
    replay_frames = sorted(p.stem for p in (ROOT / "video" / "build" / "scenes").glob("05_replay_*.html"))

    segs = [
        {"id": "hook", "scenes": ["01_hook"], "gap_after": 0.5,
         "text": f"Same typhoon question, {w(b1['runs'])} runs, {answers(n1)}."},
        {"id": "what", "scenes": ["02_what"], "gap_after": 0.3,
         "text": "We are Typhoon Desk, a one person team. We built Typhoon Desk, an agent that tells workers in Taiwan "
                 "if they still go to work on a typhoon day."},
        {"id": "who", "scenes": ["02_what"], "gap_after": 0.4,
         "text": "It is for commuters, and for developers who debug tool calling agents with Sentry."},
        {"id": "toc", "scenes": ["03_toc"], "gap_after": 0.6,
         "text": "Next: one, a replay of the trace. Two, the fix. Three, the before and after numbers."},
        {"id": "problem", "scenes": ["04_problem_1", "04_problem_2", "04_problem_3"], "gap_after": 0.6,
         "text": f"On November first, 2024, the day after Typhoon Kong-rey, most of Taiwan went back to work. "
                 f"Our copy of the notice still lists {w(na)} towns and villages closed. "
                 "Under the labor rule, if offices are closed where you live, you may stay home, even if your office is open. "
                 "And agents are not steady on repeats. In tau-bench, a GPT-4o agent got a retail task right "
                 "in all eight tries less than a quarter of the time."},
        {"id": "replay", "scenes": replay_frames, "gap_after": 0.5,
         "text": f"This is a replay of run {w(pick['run'])}, recorded on my machine. The invoke agent span holds the whole run. "
                 "The first chat span asks for tools. Then come the execute tool spans: two place lookups, two closure lookups, and the labor rule. "
                 "The closure result says Wulai offices are closed. "
                 f"Then the last chat span answers: {SAY[pick['verdict']]}. That is wrong."},
        {"id": "five_v1", "scenes": ["06_five_v1"], "gap_after": 0.5,
         "text": f"Here are all {w(b1['runs'])} runs. Runs {runs_said} got identical tool results, "
                 f"and still gave {answers(g['distinct_verdicts'])}. So the data was fine. "
                 "The split is in the final chat span, where the model applies the rule in words."},
        {"id": "spotlight", "scenes": ["07_spotlight"], "gap_after": 0.5,
         "text": "This is the same kind of trace in Sentry Spotlight on this machine, with token counts on every chat span."},
        {"id": "fix", "scenes": ["08_fix"], "gap_after": 0.5,
         "text": "The fix moves the rule out of the model. Version two adds a check work day tool that applies the rule in code. "
                 "The model finds the places and copies the verdict. If it writes something else, the code wins, "
                 "and the trace records an override."},
        {"id": "five_v2", "scenes": ["09_five_v2"], "gap_after": 0.5,
         "text": f"Same question, {w(b2['runs'])} runs on version two: {w(b2['correct_runs'])} of {w(b2['runs'])} right."},
        {"id": "results", "scenes": ["10_results"], "gap_after": 0.6,
         "text": f"Across the same {w(qn)} questions, {w(rpq)} runs each, version one got {w(v1['correct_runs'])} of {w(v1['runs'])} right. "
                 f"Version two got {w(v2['correct_runs'])}. With no tools at all, {w(base['correct_runs'])}, "
                 f"mostly by answering may stay home without looking anything up. "
                 f"Version two reads more input tokens, because it makes one more model call, and writes fewer output tokens."},
        {"id": "limits", "scenes": ["11_limits"], "gap_after": 0.6,
         "text": "The limit: this is a small sample on one local seven B model, "
                 "and the closure file is a simplified copy of the official notice."},
        {"id": "close", "scenes": ["12_close"], "gap_after": 3.5,
         "text": f"One question gave {answers(n1)} before the fix, and {answers(n2)} after. "
                 "Next, I will run all sixteen questions, ten times each, into Sentry cloud. "
                 "The code and the write up are linked in the post."},
    ]
    out = ROOT / "video" / "build" / "narration.json"
    out.write_text(json.dumps(segs, indent=1, ensure_ascii=False), encoding="utf-8")
    print(sum(len(s["text"].split()) for s in segs), "words")


if __name__ == "__main__":
    main()
