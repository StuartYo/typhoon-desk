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

from .tools import TOOLS, TOOL_SPECS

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
SYSTEM_V2 = SYSTEM_V1

CONFIG = {
    "v1": {"system": SYSTEM_V1, "temperature": 0.7, "tools": True},
    "v2": {"system": SYSTEM_V2, "temperature": 0.7, "tools": True},
    "no_tools": {"system": "You answer whether people in Taiwan must go to work on typhoon days. "
                 "End with one line: VERDICT: NO_WORK, VERDICT: MAY_STAY_HOME or VERDICT: WORK.",
                 "temperature": 0.7, "tools": False},
}

_client = None


def client():
    global _client
    if _client is None:
        _client = OpenAI(base_url=BASE_URL, api_key=os.environ.get("TD_LOCAL_KEY", "local-no-key"))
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
                kwargs["tools"] = TOOL_SPECS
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
        agent_span.set_data("gen_ai.output.messages", json.dumps(
            [{"role": "assistant", "parts": [{"type": "text", "content": answer}]}], ensure_ascii=False))
        agent_span.set_data("typhoon_desk.verdict", verdict or "NONE")
        agent_span.set_data("typhoon_desk.tool_calls", len(steps))
    return {"answer": answer, "verdict": verdict, "steps": steps}
