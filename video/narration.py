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
    scenes = json.loads((ROOT / "video" / "build" / "scenes.json").read_text(encoding="utf-8"))
    live = json.loads((ROOT / "video" / "build" / "live.json").read_text(encoding="utf-8"))
    lv = live.get("verdict")
    live_end = ("which is right this time." if lv == live.get("expected") else f"which is wrong. The right answer is {SAY[live['expected']]}.")
    # terminal frames share the first two thirds of the live segment, Spotlight screens the last third
    nf, ns = len(live["frames"]), len(live["spot"])
    live_scenes = [[n, 2.0 / nf] for n in live["frames"]] + [[n, 1.0 / ns] for n in live["spot"]]

    segs = [
        {"id": "hook", "scenes": ["01_hook"], "gap_after": 0.5,
         "text": f"I asked my agent the same question {w(b1['runs'])} times, and got {w(n1)} different answers."},
        {"id": "what", "scenes": ["02_what"], "gap_after": 0.3,
         "text": "I'm a one person team, and I built Typhoon Desk, an agent that tells workers in Taiwan "
                 "if they must go in after a typhoon."},
        {"id": "who", "scenes": ["02_who"], "gap_after": 0.4,
         "text": "It's for commuters, and for developers who trace agents with Sentry."},
        {"id": "toc", "scenes": ["03_toc"], "gap_after": 0.6,
         "text": "Coming up: the agent running with its trace, the span where the answers split, and the fix."},
        {"id": "problem", "scenes": ["04_problem_1", "04_problem_2", "04_problem_3"], "gap_after": 0.6,
         "text": f"On November first, 2024, after Typhoon Kong-rey, our copy of the notice still lists {w(na)} towns and villages closed. "
                 "The labor rule says that if offices are closed where you live, you may stay home, even if your office is open. "
                 "An agent has to get that right every time, not three times out of five."},
        {"id": "live", "scenes": live_scenes, "gap_after": 0.5,
         "text": "Here is a real run of version one on my machine, with the model's thinking time cut out. "
                 "It looks up Wulai and Da'an, fetches the closure notice for both cities, and reads the labor rule. "
                 "Each of those is an execute tool span. When the run ends, the trace lands in Sentry Spotlight. "
                 f"The last chat span answers {SAY[lv]}, {live_end}"},
        {"id": "rec", "scenes": ["06_rec_waterfall", "06_rec_answer"], "gap_after": 0.5,
         "text": f"Now the recorded test runs. In run {w(pick['run'])}, the last chat span read the same tool results "
                 f"and answered {SAY[pick['verdict']]}. That is wrong."},
        {"id": "five_v1", "scenes": ["07_five_v1"], "gap_after": 0.5,
         "text": f"Here are all {w(b1['runs'])} runs. Runs {runs_said} got identical tool results, "
                 f"and still gave {answers(g['distinct_verdicts'])}. So the data was fine. "
                 "The split is in the final chat span, where the model applies the rule in words."},
        {"id": "fix", "scenes": ["08_fix"], "gap_after": 0.5,
         "text": "The fix moves the rule out of the model. A new tool, check work day, applies it in code, "
                 "and the model only finds the places and copies the verdict."},
        {"id": "five_v2", "scenes": ["09_five_v2"], "gap_after": 0.5,
         "text": f"Same question, {w(b2['runs'])} runs on version two: {w(b2['correct_runs'])} of {w(b2['runs'])} right. "
                 "That part is by design, because the tool and the scoring code use the same rule. "
                 "What it shows is that the model no longer splits the answer."},
        {"id": "results", "scenes": ["10_results"], "gap_after": 0.6,
         "text": f"Across {w(qn)} questions, {w(rpq)} runs each, version one got {w(v1['correct_runs'])} of {w(v1['runs'])} right, "
                 f"version two {w(v2['correct_runs'])}, and the same model with no tools {w(base['correct_runs'])}. "
                 "Version two reads more input tokens, because it makes one more model call."},
        {"id": "limits", "scenes": ["11_limits"], "gap_after": 0.6,
         "text": "The limit: this is a small sample on one local seven B model, "
                 "and the closure file is a simplified copy of the notice."},
        {"id": "close", "scenes": ["12_close"], "gap_after": 3.0,
         "text": f"One question gave {answers(n1)} before the fix, and {answers(n2)} after. "
                 "Next, I'll run all sixteen questions, ten times each, into Sentry cloud. "
                 "The code and the write up are linked in the post."},
    ]
    names = {x if isinstance(x, str) else x[0] for sg in segs for x in sg["scenes"]}
    missing = names - set(scenes)
    if missing:
        sys.exit(f"scenes not rendered: {sorted(missing)}")
    out = ROOT / "video" / "build" / "narration.json"
    out.write_text(json.dumps(segs, indent=1, ensure_ascii=False), encoding="utf-8")
    print(sum(len(s["text"].split()) for s in segs), "words")


if __name__ == "__main__":
    main()
