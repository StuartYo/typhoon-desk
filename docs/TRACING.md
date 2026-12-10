# How Typhoon Desk is traced

One agent run is one Sentry transaction:

```
ask q07                                   (transaction, op=function, tags: question, run, version)
└─ invoke_agent Typhoon Desk              (op=gen_ai.invoke_agent)
   ├─ chat qwen2.5-7b-instruct-q4_k_m     (op=gen_ai.chat, from sentry-sdk's OpenAI integration)
   ├─ execute_tool lookup_place           (op=gen_ai.execute_tool, written in agent.py)
   ├─ execute_tool get_closures
   ├─ chat ...
   └─ ...
```

| What | Where it is set | Attribute |
|---|---|---|
| Model call, prompt, response, token usage | `OpenAIIntegration(include_prompts=True)` in `typhoon_desk/tracing.py` | `gen_ai.request.model`, `gen_ai.request.messages`, `gen_ai.response.text`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens` |
| Agent run | `ask()` in `typhoon_desk/agent.py` | `gen_ai.operation.name=invoke_agent`, `gen_ai.agent.name`, `typhoon_desk.verdict`, `typhoon_desk.tool_calls` |
| Tool call | `run_tool()` in `typhoon_desk/agent.py` | `gen_ai.tool.name`, `gen_ai.tool.call.arguments`, `gen_ai.tool.call.result`, span status and `error.type` when a tool returns an error |
| Which question and which repeat | `scripts/run_eval.py` | tags `question`, `run`, `version`; `gen_ai.conversation.id` = `<version>-<question>-r<run>` |

Where the traces go:

- `SENTRY_DSN` set as an environment variable: your Sentry project (AI Agents dashboards, trace view, Conversations).
- Not set: Sentry Spotlight on this machine (`npx @spotlightjs/spotlight`, UI at http://localhost:8969). No account needed.
- Always: `runs/<version>/<question>_r<n>.json`, a copy of the transaction exactly as the SDK sent it (written by `before_send_transaction`). `scripts/report.py` computes every number in the write-up from these files.
