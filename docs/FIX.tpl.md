# The v2 fix

## What the v1 traces showed

Question q02: "I live in Wulai and commute to my office in Da'an, Taipei. Do I have to go in on 2024-11-01?" Wulai was closed that day and Da'an was open, so the rule says the person may stay home.

v1 answered it {{by_question.v1.q02.runs}} times: {{q02_v1_verdicts}}. Runs {{q02_v1_group_runs}} called the same tools and got the same tool results, byte for byte (compare `gen_ai.tool.call.result` on the `execute_tool` spans). They still gave {{by_question.v1.q02.largest_group_identical_tool_results.distinct_verdicts}} different answers. So lookups and data were fine. The answers split in the last `gen_ai.chat` span, where the model reads the rule and the closure levels and decides in prose.

The wrong answers in that span:

- WORK: the model wrote that Wulai offices were closed, then checked only the workplace.
- NO_WORK: the model treated "closed where you live" as "closed where you work". Those are different cases in point 6 and they mean different things for pay.

Question q07 ("I live in Banqiao and work in Xinyi District, Taipei") failed in a different way. Both places were open, so the answer is WORK. v1 answered {{q07_v1_verdicts}}. In run 1 the trace has only one `get_closures` span, for New Taipei. The model never looked up Taipei, where the person works, and then wrote that Banqiao was closed. The execute_tool spans make a missing call easy to see: count them.

One more thing from the tool spans: in q02 run 4 the model asked `get_closures` for `" Taipei市"` (English and Chinese mixed, with a leading space). The tool returned an error and the span is marked `internal_error`. The model did not retry and answered without the workplace status.

## What changed

1. New tool `check_work_day(date, home, work, route)` in `typhoon_desk/tools.py`. It takes the official place names from `lookup_place` and applies point 6 in code: workplace closed is NO_WORK, home or route closed is MAY_STAY_HOME, otherwise WORK. School-only closures do not count.
2. New prompt `SYSTEM_V2`: find the places, call `check_work_day`, copy its verdict, answer in under 80 words. `get_labor_rule` is gone from the v2 tool list because the model no longer applies the rule.
3. Guard in `ask()`: if the model's VERDICT line differs from what `check_work_day` returned, the code verdict wins. The `invoke_agent` span gets `typhoon_desk.verdict_override` with both values, so these cases are easy to find in Sentry.
4. County names like `" Taipei市"` are now matched, and the v2 prompt says to fix the argument and call again when a tool returns an error.

The grader in `tools.py` uses the same rule code. So in v2 a wrong answer can only come from wrong places passed to the tool, a missing tool call, or no verdict. The traces show which.

## Result on the same {{sample_size}} questions, 5 runs each

| | v1 | v2 |
|---|---|---|
| Right answers | {{v1.correct_runs}} / {{v1.runs}} | {{v2.correct_runs}} / {{v2.runs}} |
| q02 right answers | {{by_question.v1.q02.correct_runs}} / {{by_question.v1.q02.runs}} | {{by_question.v2.q02.correct_runs}} / {{by_question.v2.q02.runs}} |
| q07 right answers | {{by_question.v1.q07.correct_runs}} / {{by_question.v1.q07.runs}} | {{by_question.v2.q07.correct_runs}} / {{by_question.v2.q07.runs}} |
| Questions with the same answer in all runs | {{v1.questions_same_verdict_every_run}} / {{v1.questions}} | {{v2.questions_same_verdict_every_run}} / {{v2.questions}} |
| Verdicts replaced by the guard | n/a | {{v2.guard_overrides}} |
| Input tokens per run (mean) | {{v1.input_tokens_mean}} | {{v2.input_tokens_mean}} |
| Output tokens per run (mean) | {{v1.output_tokens_mean}} | {{v2.output_tokens_mean}} |
| Seconds per run (median) | {{v1.latency_s_median|int}} | {{v2.latency_s_median|int}} |

Small sample. v2 reads more input tokens because the model calls `lookup_place` and `check_work_day` in separate turns ({{v2.chat_calls_mean}} model calls per run against {{v1.chat_calls_mean}}). The seconds are not a fair comparison: v1 ran while the machine was busy with other jobs, v2 ran later when it was quieter.

The v2 right-answer count is guaranteed by the design, not earned by the model: `check_work_day` and the grader both call `truth()` in `typhoon_desk/tools.py`, so v2 is right whenever the model passes the right places. What these {{v2.runs}} runs measure is that the model no longer causes a split. It called `check_work_day` with the right places and copied the verdict every time, and the guard never fired.

## Found after the v2 runs

The `check_work_day` span of v2 q02 run 1 shows the model passing `"village": "無"` ("none") and listing home and work again under `route`. Neither changed a verdict here. `check_work_day` now treats "無", "none" and "null" as no village. This change came after the recorded runs, so it is not part of the numbers above.
