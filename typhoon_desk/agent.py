"""Typhoon Desk: a small tool-calling agent that answers
"I live in A and work in B. Do I have to go to work on day D?" for Typhoon Kong-rey (2024).

Model: Qwen2.5-7B-Instruct (Q4_K_M GGUF) served by llama.cpp's OpenAI-compatible server.
Harness: this file (a plain loop over the OpenAI chat completions API).
Tracing: sentry-sdk. The OpenAI integration records every model call as a gen_ai.chat span;
this file adds the gen_ai.invoke_agent span around a run and a gen_ai.execute_tool span per tool call.
"""
import json
import os
import re
import time

import sentry_sdk
from openai import OpenAI

from .tools import TOOLS, TOOL_SPECS, TOOL_SPECS_V2

MODEL = os.environ.get("TD_MODEL", "qwen2.5-7b-instruct-q4_k_m")
BASE_URL = os.environ.get("TD_BASE_URL", "http://127.0.0.1:18080/v1")
AGENT_NAME = "Typhoon Desk"
VERDICTS = ("NO_WORK", "MAY_STAY_HOME", "WORK")

SYSTEM_V1 = """You are Typhoon Desk. People in Taiwan ask whether they must go to work on a typhoon day.
Use the tools to check the official announcements. Do not guess.
Steps: find the official names of the places the user mentions, check the closure announcement for the date,
and apply the Ministry of Labor rule.
End your final answer with one line: VERDICT: NO_WORK, VERDICT: MAY_STAY_HOME or VERDICT: WORK.
NO_WORK = offices at the workplace are closed. MAY_STAY_HOME = the workplace is open, but where the person lives
or must pass through on the commute is closed, so they may stay home without penalty. WORK = none of these are closed."""

# v2 is written after reading the v1 traces; see docs/FIX.md for what changed and why.
# In v1 the five runs of q02 made the same tool calls and got the same tool results,
# then split in the last gen_ai.chat span, where the model applies the labor rule in prose.
# v2 moves that rule into code (check_work_day) and keeps the model on place names.
SYSTEM_V2 = """You are Typhoon Desk. People in Taiwan ask whether they must go to work on a typhoon day.
Steps:
1. Call lookup_place for where the person lives, where they work, and any area they say they must pass through.
2. Call check_work_day with the date and the official county and town (and village, if given) from lookup_place.
3. Answer in under 80 words: say which places are closed, then copy the verdict from check_work_day.
Do not apply the labor rule yourself. check_work_day already does it.
If a tool returns an error, fix the argument and call the tool again.
End with one line: VERDICT: <the verdict check_work_day returned>."""

CONFIG = {
    "v1": {"system": SYSTEM_V1, "temperature": 0.7, "tools": TOOL_SPECS},
    "v2": {"system": SYSTEM_V2, "temperature": 0.7, "tools": TOOL_SPECS_V2, "guard": True},
    "no_tools": {"system": "You answer whether people in Taiwan must go to work on typhoon days. "
                 "End with one line: VERDICT: NO_WORK, VERDICT: MAY_STAY_HOME or VERDICT: WORK.",
                 "temperature": 0.7, "tools": None},
}

_client = None


def client():
    global _client
    if _client is None:
        _client = OpenAI(base_url=BASE_URL, api_key=os.environ.get("TD_API_KEY") or os.environ.get("TD_LOCAL_KEY", "local-no-key"))
    return _client


def parse_verdict(text: str):
    m = re.findall(r"VERDICT:\s*\**\s*(NO_WORK|MAY_STAY_HOME|WORK)", text or "")
    return m[-1] if m else None


def run_tool(name: str, args: dict):
    """Run one tool inside a gen_ai.execute_tool span."""
    fn = TOOLS.get(name)
    with sentry_sdk.start_span(op="gen_ai.execute_tool", name=f"execute_tool {name}") as span:
        span.set_data("gen_ai.operation.name", "execute_tool")
        span.set_data("gen_ai.agent.name", AGENT_NAME)
        span.set_data("gen_ai.tool.name", name)
        span.set_data("gen_ai.tool.type", "function")
        span.set_data("gen_ai.tool.call.arguments", json.dumps(args, ensure_ascii=False))
        if fn is None:
            result = {"error": f"unknown tool {name}"}
            span.set_status("internal_error")
            span.set_data("error.type", "UnknownTool")
        else:
            try:
                result = fn(**args)
            except TypeError as e:
                result = {"error": f"bad arguments for {name}: {e}"}
                span.set_status("internal_error")
                span.set_data("error.type", "TypeError")
        if isinstance(result, dict) and "error" in result and span.status != "internal_error":
            span.set_status("internal_error")
            span.set_data("error.type", "ToolReturnedError")
        out = json.dumps(result, ensure_ascii=False)
        span.set_data("gen_ai.tool.call.result", out)
        return out


def ask(question: str, version: str = "v1", max_steps: int = 8, seed=None):
    """One agent run. Returns dict with answer, verdict, steps (list of tool calls)."""
    cfg = CONFIG[version]
    messages = [{"role": "system", "content": cfg["system"]}, {"role": "user", "content": question}]
    steps = []
    answer = ""
    with sentry_sdk.start_span(op="gen_ai.invoke_agent", name=f"invoke_agent {AGENT_NAME}") as agent_span:
        agent_span.set_data("gen_ai.operation.name", "invoke_agent")
        agent_span.set_data("gen_ai.agent.name", AGENT_NAME)
        agent_span.set_data("gen_ai.request.model", MODEL)
        agent_span.set_data("gen_ai.system_instructions", cfg["system"])
        for step in range(max_steps):
            kwargs = dict(model=MODEL, messages=messages, temperature=cfg["temperature"])
            if seed is not None:
                kwargs["seed"] = seed
            if cfg["tools"]:
                kwargs["tools"] = cfg["tools"]
            resp = client().chat.completions.create(**kwargs)
            msg = resp.choices[0].message
            calls = msg.tool_calls or []
            messages.append(msg.model_dump(exclude_none=True))
            if not calls:
                answer = msg.content or ""
                break
            for c in calls:
                try:
                    args = json.loads(c.function.arguments or "{}")
                except json.JSONDecodeError:
                    args = {"_raw": c.function.arguments}
                out = run_tool(c.function.name, args) if "_raw" not in args else json.dumps(
                    {"error": "arguments were not valid JSON"})
                steps.append({"tool": c.function.name, "args": args, "result": json.loads(out)})
                messages.append({"role": "tool", "tool_call_id": c.id, "content": out})
        verdict = parse_verdict(answer)
        override = None
        if cfg.get("guard"):
            # The code verdict wins. If the model wrote something else, keep a record in the trace.
            checked = [s["result"].get("verdict") for s in steps
                       if s["tool"] == "check_work_day" and isinstance(s["result"], dict) and s["result"].get("verdict")]
            if checked and verdict != checked[-1]:
                override = {"model_said": verdict or "NONE", "code_said": checked[-1]}
                agent_span.set_data("typhoon_desk.verdict_override", json.dumps(override))
                sentry_sdk.add_breadcrumb(category="typhoon_desk", message="model verdict replaced by check_work_day",
                                          data=override, level="warning")
                verdict = checked[-1]
            elif not checked:
                agent_span.set_data("typhoon_desk.check_work_day_missing", True)
        agent_span.set_data("gen_ai.output.messages", json.dumps(
            [{"role": "assistant", "parts": [{"type": "text", "content": answer}]}], ensure_ascii=False))
        agent_span.set_data("typhoon_desk.verdict", verdict or "NONE")
        agent_span.set_data("typhoon_desk.tool_calls", len(steps))
    return {"answer": answer, "verdict": verdict, "steps": steps, "override": override}
