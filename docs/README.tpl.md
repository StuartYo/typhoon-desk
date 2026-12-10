# Typhoon Desk

A small tool-calling agent that answers one question for people in Taiwan: "A typhoon just passed. Do I have to go to work today?" It checks the closure notice for Typhoon Kong-rey (31 October and 1 November 2024) and applies the Ministry of Labor rule.

Every run is traced with Sentry: one `gen_ai.invoke_agent` span per run, a `gen_ai.chat` span per model call and a `gen_ai.execute_tool` span per tool call. I asked the same questions five times each, read the traces to find where the answers split, fixed that step, and ran the same set again.

| | v1 | v2 | no tools |
|---|---|---|---|
| Right answers | {{v1.correct_runs}} / {{v1.runs}} | {{v2.correct_runs}} / {{v2.runs}} | {{no_tools.correct_runs}} / {{no_tools.runs}} |
| Questions with the same answer in all runs | {{v1.questions_same_verdict_every_run}} / {{v1.questions}} | {{v2.questions_same_verdict_every_run}} / {{v2.questions}} | {{no_tools.questions_same_verdict_every_run}} / {{no_tools.questions}} |
| Model calls per run (mean) | {{v1.chat_calls_mean}} | {{v2.chat_calls_mean}} | {{no_tools.chat_calls_mean}} |
| Input tokens per run (mean) | {{v1.input_tokens_mean}} | {{v2.input_tokens_mean}} | {{no_tools.input_tokens_mean}} |
| Output tokens per run (mean) | {{v1.output_tokens_mean}} | {{v2.output_tokens_mean}} | {{no_tools.output_tokens_mean}} |
| Seconds per run (median) | {{v1.latency_s_median|int}} | {{v2.latency_s_median|int}} | {{no_tools.latency_s_median|int}} |

Small sample: {{sample_note}}. Local model (Qwen2.5-7B-Instruct, Q4_K_M) on a shared 6 GB GPU, temperature 0.7. The seconds are not a fair comparison: v1 ran while the machine was busy with other jobs, v2 ran later when it was quieter. All numbers come from `results.json`, which `scripts/report.py` computes from the exported traces in `runs/`.

## What the traces showed

On q02 ("I live in Wulai and commute to Da'an, Taipei"), v1 answered {{q02_v1_verdicts}}. Runs {{q02_v1_group_runs}} got identical tool results and still gave {{by_question.v1.q02.largest_group_identical_tool_results.distinct_verdicts}} different answers, so the lookups were fine. The split was in the last `gen_ai.chat` span, where the model applies the labor rule in prose. v2 moves that rule into a tool (`check_work_day`) and lets code decide. On the same question v2 answered {{q02_v2_verdicts}}.

The fix is in [docs/FIX.md](docs/FIX.md). How the spans are named and what each one carries is in [docs/TRACING.md](docs/TRACING.md).

## Run it without a Sentry account

You need Python 3.10+, Node 18+ (for Spotlight) and a llama.cpp build.

1. Install:
   ```
   python -m venv .venv
   .venv\Scripts\pip install -r requirements.txt
   ```
2. Start the model. Download `Qwen2.5-7B-Instruct-Q4_K_M.gguf` (bartowski/Qwen2.5-7B-Instruct-GGUF on Hugging Face), then run `scripts\start_llama_server.cmd` (set `LLAMA_DIR` and `MODEL` first). Any OpenAI-compatible server works: set `TD_BASE_URL` and `TD_MODEL`.
3. Start Sentry Spotlight: `scripts\start_spotlight.cmd`, then open http://localhost:8969. Spotlight shows the traces on your machine. Nothing leaves it.
4. Ask a question:
   ```
   .venv\Scripts\python scripts\ask.py "I live in Wulai and work in Da'an, Taipei. Do I have to go in on 2024-11-01?"
   ```
   The trace shows up in Spotlight. A copy of the transaction is saved to `runs/_ask/last.json`.

With a Sentry account, set `SENTRY_DSN` as an environment variable. The same spans go to your project, where the AI Agents pages group them by agent, model and tool.

## Reproduce the numbers

```
.venv\Scripts\python scripts\run_eval.py --version v1 --runs 5 --only {{sample_ids}}
.venv\Scripts\python scripts\run_eval.py --version v2 --runs 5 --only {{sample_ids}}
.venv\Scripts\python scripts\run_eval.py --version no_tools --runs 5 --only {{sample_ids}}
.venv\Scripts\python scripts\report.py v1 v2 no_tools
.venv\Scripts\python scripts\render_report.py v1 v2 no_tools
```

`report/index.html` draws every run as a row of tool calls, so you can see which runs took a different path. The recorded runs from the write-up are already in `runs/`, so `report.py` and `render_report.py` work without the model.

## Files

- `typhoon_desk/agent.py`: the agent loop, the `invoke_agent` and `execute_tool` spans, the v1 and v2 prompts, and the v2 verdict guard.
- `typhoon_desk/tools.py`: the tools (`lookup_place`, `get_closures`, `get_labor_rule`, and `check_work_day` in v2) and the grading rule.
- `typhoon_desk/data/`: a simplified copy of the closure notice and a list of 25 places with English names.
- `typhoon_desk/tracing.py`: `sentry_sdk.init` with the OpenAI integration, Spotlight, and the export of each transaction to `runs/`.
- `eval/questions.json`: 16 questions with the right answer worked out from the data. The recorded set uses {{sample_ids}}.
- `video/`: the scripts that drew the demo video from the recorded traces.

## Limits

- {{sample_note}}. That is enough to show where runs split, not to rank models.
- The closure file is a simplified copy of the government notice, and it leaves out the partial closures in Hualien and Taitung. Do not use this to decide whether to go to work.
- The seconds are slow because the model ran mostly on the CPU next to other jobs. Compare versions with each other, not with hosted models.

## Credits

Qwen2.5-7B-Instruct (Apache 2.0), llama.cpp (MIT), sentry-sdk (MIT), Sentry Spotlight, Kokoro TTS for the video narration. Closure data from the Directorate-General of Personnel Administration notices for Typhoon Kong-rey. Labor rule: Ministry of Labor, FL049533, point 6.

MIT License.
