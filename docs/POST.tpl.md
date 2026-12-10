---
title: "Five runs, three answers: Sentry spans showed where my typhoon agent split"
published: false
tags: devchallenge, sentrychallenge, ai, python
cover_image: [COVER_IMAGE_URL]
---

*This is a submission for the [Sentry Agent Tracing Challenge](https://dev.to/challenges/sentry-2026-12-02)*

I asked my agent the same typhoon question five times and got three different answers. The Sentry trace showed where they split: the tool spans returned identical results in four of those runs, and the answers only diverged in the last `gen_ai.chat` span, where the model applies a labor rule in its own words.

The agent is **Typhoon Desk**, a small tool-calling agent for one question people in Taiwan ask every typhoon season: "I live in A and work in B. Do I have to go in on day D?" Every model call and tool call is a Sentry span, so I could line up the five runs span by span.

Sentry did not fix the agent. It told me which step to fix. I moved the rule out of the model into a tool, and on the same questions the answers stopped splitting.

## What I Built

When a typhoon passes Taiwan, local governments announce which towns close offices and schools. The day after Typhoon Kong-rey (1 November 2024), most of the country went back to work, but our copy of the [government notice](https://cbs.pec.com.tw/CBMS/System/Bulletin/DownloadAttachment/13) still lists {{closed_areas}} towns and villages closed. The Ministry of Labor rule ([point 6](https://laws.mol.gov.tw/FLAW/FLAWDAT0202.aspx?id=FL049533)) says that if offices are closed where you **live**, or somewhere you must pass through, you may stay home without penalty, even when your office is open.

Agents are known to wobble on repeats: in [tau-bench](https://arxiv.org/abs/2406.12045) (2024), a GPT-4o agent got a retail task right in all 8 tries less than 25% of the time. So I asked each question five times.

Typhoon Desk answers with one of three verdicts: NO_WORK, MAY_STAY_HOME or WORK.

- **Model:** Qwen2.5-7B-Instruct (Q4_K_M GGUF), running locally with llama.cpp's OpenAI-compatible server
- **Harness:** a plain Python loop over the OpenAI chat completions API with tool calling, about 150 lines
- **Tools:** `lookup_place` (place name to official county and town), `get_closures` (the notice for one county and date), `get_labor_rule`; v2 adds `check_work_day`
- **Who it's for:** commuters reading closure notices, and developers who want to see how a tool-calling agent behaves when you ask it the same thing twice

## Demo

[VIDEO_URL]

The video shows one real run on my machine (the waiting for the model is cut, and the clip is marked as sped up), then replays the recorded eval runs. Every number in it comes from the exported traces.

## Code

[REPO_URL]

MIT. The recorded traces are in `runs/`, so `scripts/report.py` recomputes every number in this post without the model. The README has a 3-step section for adding the same spans to your own agent with any OpenAI-compatible endpoint.

## How I Traced My Agent with Sentry

Requirements: Python 3.10+, `sentry-sdk==2.78.0`, `openai>=1.40`, and Node 18+ for Sentry Spotlight (`npx @spotlightjs/spotlight@5.0.0 serve`). No Sentry account is needed to try it; with an account, set `SENTRY_DSN` and the same spans go to your project.

Setup, in `typhoon_desk/tracing.py`:

```python
sentry_sdk.init(
    dsn=os.environ.get("SENTRY_DSN"),   # optional
    spotlight=True,                     # local Sentry Spotlight, no account needed
    traces_sample_rate=1.0,
    send_default_pii=True,              # prompts and tool payloads; the demo data has no personal data
    integrations=[OpenAIIntegration(include_prompts=True)],
)
```

The OpenAI integration turns every `chat.completions.create` call into a `gen_ai.chat` span with the prompt, the response and token counts. The agent and tool spans are mine. This is the code from `typhoon_desk/agent.py` and `scripts/run_eval.py`, trimmed to the tracing lines:

```python
def run_tool(name: str, args: dict):
    fn = TOOLS.get(name)
    with sentry_sdk.start_span(op="gen_ai.execute_tool", name=f"execute_tool {name}") as span:
        span.set_data("gen_ai.operation.name", "execute_tool")
        span.set_data("gen_ai.agent.name", AGENT_NAME)
        span.set_data("gen_ai.tool.name", name)
        span.set_data("gen_ai.tool.type", "function")
        span.set_data("gen_ai.tool.call.arguments", json.dumps(args, ensure_ascii=False))
        result = fn(**args)
        if isinstance(result, dict) and "error" in result:
            span.set_status("internal_error")
            span.set_data("error.type", "ToolReturnedError")
        out = json.dumps(result, ensure_ascii=False)
        span.set_data("gen_ai.tool.call.result", out)
        return out

def ask(question: str, version: str = "v1"):
    with sentry_sdk.start_span(op="gen_ai.invoke_agent", name=f"invoke_agent {AGENT_NAME}") as agent_span:
        agent_span.set_data("gen_ai.operation.name", "invoke_agent")
        agent_span.set_data("gen_ai.agent.name", AGENT_NAME)
        agent_span.set_data("gen_ai.request.model", MODEL)
        ...  # the loop: client().chat.completions.create(...), then run_tool() for each tool call
        agent_span.set_data("typhoon_desk.verdict", verdict or "NONE")

# scripts/run_eval.py: one transaction per repeat, each with its own conversation id
with sentry_sdk.start_transaction(op="function", name=f"ask {q['id']}"):
    sentry_sdk.set_tag("question", q["id"])
    sentry_sdk.set_tag("run", r)
    sentry_sdk.ai.set_conversation_id(f"{a.version}-{q['id']}-r{r}")
    res = ask(q["text"], version=a.version)
```

The real `run_tool()` also catches a `TypeError` from bad arguments and marks the span the same way. Each agent run is then one transaction:

```
ask q02                                  op=function, tags: question, run, version
└─ invoke_agent Typhoon Desk             op=gen_ai.invoke_agent   (agent.py)
   ├─ chat qwen2.5-7b-instruct-q4_k_m    op=gen_ai.chat           (OpenAI integration: prompt, response, tokens)
   ├─ execute_tool lookup_place          op=gen_ai.execute_tool   (agent.py)
   ├─ execute_tool get_closures
   └─ chat qwen2.5-7b-instruct-q4_k_m
```

- **Model calls:** `gen_ai.chat` spans with `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` and `gen_ai.usage.input_tokens.cached`.
- **Tool calls:** `gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, and an error status with `error.type` when a tool fails.
- **The run:** a `gen_ai.invoke_agent` span with the agent name, model and the final verdict.
- **Repeats:** `gen_ai.conversation.id` (`v1-q02-r3`) plus `question`, `run` and `version` tags, so runs of one question can be lined up.

I don't have a Sentry account yet, so the traces went to **Sentry Spotlight** on my machine. A `before_send_transaction` hook also writes each transaction to `runs/<version>/<question>_r<n>.json`. Those files are exactly what the SDK sent, and the numbers below are computed from them.

## What the Traces Showed

I ran {{sample_size}} questions five times each, temperature 0.7. That is a small sample: {{sample_note}}.

### 1. How the agent performs

| v1 | per run |
|---|---|
| Model calls (mean) | {{v1.chat_calls_mean}} |
| Tool calls (mean) | {{v1.tool_calls_mean}} |
| Input tokens (mean) | {{v1.input_tokens_mean}} |
| Output tokens (mean) | {{v1.output_tokens_mean}} |
| Seconds (median / p90) | {{v1.latency_s_median|int}} / {{v1.latency_s_p90|int}} |

{{v1.model_time_share|pct2}} of the agent time is inside `gen_ai.chat` spans. Tool spans take well under a millisecond. The model runs mostly on the CPU next to other jobs, so the seconds are slow and noisy. Cost is zero because the model is local, so tokens are the number to watch.

### 2. What went wrong

q02: "I live in Wulai and commute to my office in Da'an, Taipei. Do I have to go in on 2024-11-01?" Wulai was closed, Da'an was open, so the right answer is MAY_STAY_HOME.

v1 answered {{q02_v1_verdicts}}.

Runs {{q02_v1_group_runs}} called the same tools in the same order and got identical `gen_ai.tool.call.result` values. The closure result for New Taipei says Wulai is `work_and_class`, closed. Then the last `gen_ai.chat` span, which reads all of that and writes the answer, went three different ways:

- **WORK:** it wrote that Wulai offices were closed, then looked only at the workplace.
- **NO_WORK:** it treated "closed where you live" as "closed where you work". Those are separate cases in the rule.
- **MAY_STAY_HOME:** right.

[SENTRY_UI_SCREENSHOT] the q02 run 1 trace, with the final chat span open on its response (`VERDICT: WORK`)

q07 (Banqiao to Xinyi, both open, right answer WORK) went wrong in a different way. Run 1 skipped the closure lookup for Taipei, where the person works, called `get_labor_rule`, and answered NO_WORK. Runs 2 to 5 never called `get_labor_rule`. They had identical tool results and gave two answers: WORK 3 times and MAY_STAY_HOME once.

So in both questions there were runs where the lookups and the data were the same and the verdict still changed. The model was applying a three-case rule in prose, and at temperature 0.7 the prose went different ways.

### What a log alone would have missed

`run_eval.py` prints one line per run: the verdict, the tool names and the seconds. From those lines, q02 runs 1, 2, 3 and 5 look identical up to the answer. You can't tell whether a tool returned something different, whether the model got different input, or whether it read the same input and decided differently. Without the spans I would have tuned the prompt or lowered the temperature and hoped.

The spans answered that. The `gen_ai.tool.call.result` values were byte for byte the same, and the final `gen_ai.chat` span read the same 1,301 input tokens in all four runs. The only thing that differed was the response text of that last chat span. That pointed at one fix: take the rule away from the model. The tool error in q02 run 4 (`internal_error` on `get_closures`) would also have been invisible in a verdict log, because that run still got the right answer by luck.

### 3. How I fixed it

v2 moves the rule out of the model:

1. A new tool, `check_work_day(date, home, work, route)`, applies point 6 in code. The model only finds the places and passes them in.
2. The prompt says to copy the tool's verdict and answer in under 80 words. `get_labor_rule` is no longer offered.
3. A guard in the harness: if the model's VERDICT line differs from what `check_work_day` returned, the code verdict wins and the `invoke_agent` span gets `typhoon_desk.verdict_override` with both values.
4. `get_closures` and `check_work_day` accept mixed names like `" Taipei市"`, and the prompt says to fix the argument and call again after a tool error (see Bonus).

Same {{sample_size}} questions, five runs each:

| | v1 | v2 | no tools |
|---|---|---|---|
| Right answers | {{v1.correct_runs}} / {{v1.runs}} | {{v2.correct_runs}} / {{v2.runs}} | {{no_tools.correct_runs}} / {{no_tools.runs}} |
| q02 right answers | {{by_question.v1.q02.correct_runs}} / 5 | {{by_question.v2.q02.correct_runs}} / 5 | {{by_question.no_tools.q02.correct_runs}} / 5 |
| Questions with one answer in all 5 runs | {{v1.questions_same_verdict_every_run}} / {{v1.questions}} | {{v2.questions_same_verdict_every_run}} / {{v2.questions}} | {{no_tools.questions_same_verdict_every_run}} / {{no_tools.questions}} |
| Verdicts replaced by the guard | n/a | {{v2.guard_overrides}} | n/a |
| Input tokens per run (mean) | {{v1.input_tokens_mean}} | {{v2.input_tokens_mean}} | {{no_tools.input_tokens_mean}} |
| Output tokens per run (mean) | {{v1.output_tokens_mean}} | {{v2.output_tokens_mean}} | {{no_tools.output_tokens_mean}} |
| Seconds per run (median) | {{v1.latency_s_median|int}} | {{v2.latency_s_median|int}} | {{no_tools.latency_s_median|int}} |

**Read the v2 column with care.** `check_work_day` and my grader call the same function, `truth()` in `typhoon_desk/tools.py`. So once the model passes the right places to the tool, v2 is right by construction: the {{v2.correct_runs}} / {{v2.runs}} is guaranteed by the design, not something the model earned. What the v2 runs actually measure is whether the model still causes a split. It didn't: in all {{v2.runs}} runs it looked up the places correctly, called `check_work_day`, and copied its verdict, so the guard never fired. The remaining ways v2 can go wrong are a wrong place lookup or a skipped tool call, and both would show up as `execute_tool` spans.

In these {{v2.runs}} runs, the v1 failure (same tool results, different verdicts) did not happen. By design it can no longer come from the model, because the verdict is written by code, but {{v2.runs}} runs on 2 questions is not enough to say more than that.

The no-tools baseline also got {{no_tools.correct_runs}} of {{no_tools.runs}}, the same count as v1. It answered MAY_STAY_HOME in most runs without looking anything up, which is right for q02 and wrong for q07. You only see this in the per-question rows.

About the seconds: v1 ran while the machine was busy with other jobs, and v2 ran later when it was quieter, so the seconds are not a fair comparison. Model calls and tokens are.

The "no tools" column is the same model with no tools and a one-line prompt. It shows what the tools are for.

## How this maps to the judging criteria

- **Meaningful use of Sentry Agent Tracing:** the split was found by comparing `gen_ai.tool.call.result` across five `execute_tool` spans per run and then opening the final `gen_ai.chat` span. The fix is visible in the trace too: v2 adds a `check_work_day` tool span, tool failures carry `internal_error` and `error.type`, and the guard writes `typhoon_desk.verdict_override` on the agent span.
- **How clearly the traces are explained:** the span tree and attribute list above, the trimmed code that creates each span, and screenshots below that name the span and the attribute they show. Every number comes from the exported transactions in `runs/`.
- **Originality:** the test is asking one question five times, which turns tracing into a way to find where repeats diverge. The domain is a real Taiwan labor rule with a real closure notice, run on a local 7B model with no API cost.

## Traces and Screenshots

[SENTRY_UI_SCREENSHOT] AI Agents view in Sentry: Typhoon Desk runs grouped by agent, model and tool, with token use per model call.

[SENTRY_UI_SCREENSHOT] Conversations view in Sentry: the five conversations `v1-q02-r1` to `v1-q02-r5` next to each other.

[SENTRY_UI_SCREENSHOT] v1, q02, run 1: the trace waterfall. One `invoke_agent` span, two `gen_ai.chat` spans that take nearly all the time, five `execute_tool` spans under a millisecond.

![Spotlight trace waterfall, v1 q02 run 1](docs/img/spotlight_v1_q02_r1_waterfall.png)

[SENTRY_UI_SCREENSHOT] the final `gen_ai.chat` span of that run: 1,301 input tokens, 103 output tokens, and the response ending in `VERDICT: WORK`.

![Final chat span, tokens](docs/img/spotlight_v1_q02_r1_final_chat_tokens.png)
![Final chat span, response](docs/img/spotlight_v1_q02_r1_final_chat_response.png)

[SENTRY_UI_SCREENSHOT] v2, q02: the trace with the `check_work_day` tool span and its result.

![v2 q02 run 1: the check_work_day span, arguments and result](docs/img/spotlight_v2_q02_r1_check_work_day.png)

[SENTRY_UI_SCREENSHOT] the AI view, every `gen_ai` span from the runs.

![AI spans](docs/img/spotlight_ai_view.png)

The runs side by side, drawn from the same exported spans (`report/index.html`):

![Runs side by side](docs/img/report_runs.png)

## Bonus

- **Conversations:** each repeat has its own `gen_ai.conversation.id` (`v1-q02-r1` to `v1-q02-r5`), which made it easy to put five runs of one question next to each other.
- **Broken tool calls:** in q02 run 4 the model sent `" Taipei市"` (English and Chinese mixed, with a leading space) to `get_closures`. The tool returned an error and the span got `internal_error`. The model never retried and answered without the workplace status. In q07 run 1 the model skipped `get_closures` for Taipei, where the person works. Both show up by counting `execute_tool` spans per run, before reading any of the prose. v2 accepts names like `" Taipei市"` and the prompt says to retry after a tool error.
- **Token and cache use:** {{v1.cached_input_share|pct}} of v1 input tokens were served from llama.cpp's prompt cache (`gen_ai.usage.input_tokens.cached` on the chat spans), mostly the system prompt and tool list sent again on every model call. v2 did not save input tokens: it reads more ({{v1.input_tokens_mean}} per run in v1, {{v2.input_tokens_mean}} in v2) because the model calls `lookup_place` and `check_work_day` in separate turns, so each run has {{v2.chat_calls_mean}} model calls instead of {{v1.chat_calls_mean}}. {{v2.cached_input_share|pct}} of v2 input tokens came from the cache. Output tokens went down, from {{v1.output_tokens_mean}} to {{v2.output_tokens_mean}}, because the model no longer explains the rule. A next step is one `resolve_and_check` tool so the run needs two model calls.

Limits: {{sample_note}}, one local 7B model, and a simplified copy of the closure notice that leaves out Hualien and Taitung. Do not use it to decide whether to go to work.

Next, I want to run all 16 questions ten times each into a Sentry project and watch the AI Agents dashboard for the same split.
