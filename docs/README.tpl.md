# Typhoon Desk

I asked a tool-calling agent the same question five times and got three different answers. Sentry spans showed where they split: the tool results were identical, and the answers diverged in the last `gen_ai.chat` span. This repo is that agent, its traces, and the fix.

Typhoon Desk answers one question for people in Taiwan: "A typhoon just passed. Do I have to go to work today?" It checks the closure notice for Typhoon Kong-rey (31 October and 1 November 2024) and applies the Ministry of Labor rule. Every run is traced with Sentry: one `gen_ai.invoke_agent` span per run, a `gen_ai.chat` span per model call and a `gen_ai.execute_tool` span per tool call.

## Add the same spans to your own agent in 3 steps

You don't need a local model or a Sentry account for this. Any OpenAI-compatible endpoint works (OpenAI, Ollama, LM Studio, vLLM, llama.cpp).

1. **Install and init.** `pip install "sentry-sdk==2.78.0" "openai>=1.40"`, then call `sentry_sdk.init(...)` once at startup, as in [`typhoon_desk/tracing.py`](typhoon_desk/tracing.py): `spotlight=True`, `traces_sample_rate=1.0` and `integrations=[OpenAIIntegration(include_prompts=True)]`. Every `client.chat.completions.create` call now becomes a `gen_ai.chat` span with prompt, response and token counts.
2. **Wrap the run and the tools.** Put your agent loop inside `sentry_sdk.start_span(op="gen_ai.invoke_agent", ...)` and each tool call inside `sentry_sdk.start_span(op="gen_ai.execute_tool", ...)` with `gen_ai.tool.name`, `gen_ai.tool.call.arguments` and `gen_ai.tool.call.result`. Copy `ask()` and `run_tool()` from [`typhoon_desk/agent.py`](typhoon_desk/agent.py). If you ask the same thing several times, give each repeat its own `sentry_sdk.ai.set_conversation_id(...)`.
3. **Look at the traces.** Run `npx @spotlightjs/spotlight@5.0.0 serve --port 8969` and open http://localhost:8969 (needs Node 18+). Spotlight shows the spans on your machine and nothing leaves it. With a Sentry account, set `SENTRY_DSN` and the same spans go to your project's AI Agents pages.

To run Typhoon Desk itself against a hosted model instead of a local one, set three environment variables:

| Variable | What it is | Default |
|---|---|---|
| `TD_BASE_URL` | Base URL of any OpenAI-compatible chat completions API | `http://127.0.0.1:18080/v1` (llama.cpp on this machine) |
| `TD_MODEL` | Model name that endpoint expects, e.g. `gpt-4o-mini` or `qwen2.5:7b` | `qwen2.5-7b-instruct-q4_k_m` |
| `TD_API_KEY` | API key for that endpoint, read only from the environment | a dummy key (llama.cpp needs none) |
| `SENTRY_DSN` | Optional. Your Sentry project's DSN | unset: traces go to Spotlight only |

## Results

| | v1 | v2 | no tools |
|---|---|---|---|
| Right answers | {{v1.correct_runs}} / {{v1.runs}} | {{v2.correct_runs}} / {{v2.runs}} | {{no_tools.correct_runs}} / {{no_tools.runs}} |
| Questions with the same answer in all runs | {{v1.questions_same_verdict_every_run}} / {{v1.questions}} | {{v2.questions_same_verdict_every_run}} / {{v2.questions}} | {{no_tools.questions_same_verdict_every_run}} / {{no_tools.questions}} |
| Model calls per run (mean) | {{v1.chat_calls_mean}} | {{v2.chat_calls_mean}} | {{no_tools.chat_calls_mean}} |
| Input tokens per run (mean) | {{v1.input_tokens_mean}} | {{v2.input_tokens_mean}} | {{no_tools.input_tokens_mean}} |
| Output tokens per run (mean) | {{v1.output_tokens_mean}} | {{v2.output_tokens_mean}} | {{no_tools.output_tokens_mean}} |
| Seconds per run (median) | {{v1.latency_s_median|int}} | {{v2.latency_s_median|int}} | {{no_tools.latency_s_median|int}} |

Small sample: {{sample_note}}. Local model (Qwen2.5-7B-Instruct, Q4_K_M) on a shared 6 GB GPU, temperature 0.7. The seconds are not a fair comparison: v1 ran while the machine was busy with other jobs, v2 ran later when it was quieter. All numbers come from `results.json`, which `scripts/report.py` computes from the exported traces in `runs/`.

About v2's {{v2.correct_runs}} / {{v2.runs}}: `check_work_day` and the grader both call `truth()` in `typhoon_desk/tools.py`, so once the model passes the right places to the tool, v2 is right by design. What the v2 runs measure is that the model no longer causes a split: it looked up the places, called the tool and copied its verdict in every run, and the guard never had to replace an answer.

## What the traces showed

On q02 ("I live in Wulai and commute to Da'an, Taipei"), v1 answered {{q02_v1_verdicts}}. Runs {{q02_v1_group_runs}} got identical tool results and still gave {{by_question.v1.q02.largest_group_identical_tool_results.distinct_verdicts}} different answers, so the lookups were fine. The split was in the last `gen_ai.chat` span, where the model applies the labor rule in prose. v2 moves that rule into a tool (`check_work_day`) and lets code decide. On the same question v2 answered {{q02_v2_verdicts}}.

The fix is in [docs/FIX.md](docs/FIX.md). How the spans are named and what each one carries is in [docs/TRACING.md](docs/TRACING.md).

## Run it without a Sentry account

You need Python 3.10+ and Node 18+ (for Spotlight). For a local model you also need a llama.cpp build; otherwise set `TD_BASE_URL`, `TD_MODEL` and `TD_API_KEY` as in the table above and skip step 2.

**macOS / Linux (bash):**

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt

# 2. local model (optional): llama-server on your PATH, model file under models/
export MODEL=models/Qwen2.5-7B-Instruct-Q4_K_M.gguf
scripts/start_llama_server.sh &

# 3. Spotlight, then open http://localhost:8969
scripts/start_spotlight.sh &

# 4. ask a question
.venv/bin/python scripts/ask.py "I live in Wulai and work in Da'an, Taipei. Do I have to go in on 2024-11-01?"
```

**Windows (cmd):**

```bat
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt

rem 2. local model (optional): llama-server.exe on your PATH or LLAMA_DIR set, model file under models\
set MODEL=models\Qwen2.5-7B-Instruct-Q4_K_M.gguf
start scripts\start_llama_server.cmd

rem 3. Spotlight, then open http://localhost:8969
start scripts\start_spotlight.cmd

rem 4. ask a question
.venv\Scripts\python scripts\ask.py "I live in Wulai and work in Da'an, Taipei. Do I have to go in on 2024-11-01?"
```

The model file is `Qwen2.5-7B-Instruct-Q4_K_M.gguf` from bartowski/Qwen2.5-7B-Instruct-GGUF on Hugging Face. Put it in `models/` (ignored by git) or point `MODEL` at wherever it is. `LLAMA_DIR` is the folder with `llama-server`; leave it unset if `llama-server` is on your PATH. `NGL` is the number of layers on the GPU (default 99, all of them; the recorded runs used 12 on a shared 6 GB card). Paths are relative to the repo root.

The trace shows up in Spotlight. A copy of the transaction is saved to `runs/_ask/last.json`.

## Reproduce the numbers

The recorded runs from the write-up are already in `runs/`, so the last two commands work without a model.

```bash
# macOS / Linux; on Windows use .venv\Scripts\python and backslashes
.venv/bin/python scripts/run_eval.py --version v1 --runs 5 --only {{sample_ids}}
.venv/bin/python scripts/run_eval.py --version v2 --runs 5 --only {{sample_ids}}
.venv/bin/python scripts/run_eval.py --version no_tools --runs 5 --only {{sample_ids}}
.venv/bin/python scripts/report.py v1 v2 no_tools
.venv/bin/python scripts/render_report.py v1 v2 no_tools
```

`report/index.html` draws every run as a row of tool calls, so you can see which runs took a different path.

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
