"""Sentry setup.

- With SENTRY_DSN set (user environment variable), traces go to your Sentry project.
- Without it, traces go to Sentry Spotlight on this machine (npx @spotlightjs/spotlight), no account needed.
- Every finished transaction is also written to runs/<version>/<question>_r<n>.json so the numbers in
  the write-up can be recomputed from the same spans Sentry received.
"""
import json
import os
from pathlib import Path

import sentry_sdk
from sentry_sdk.integrations.openai import OpenAIIntegration

ROOT = Path(__file__).resolve().parent.parent
_export_path = None


def set_export_path(path):
    global _export_path
    _export_path = Path(path) if path else None


def _before_send_transaction(event, hint):
    if _export_path is not None:
        _export_path.parent.mkdir(parents=True, exist_ok=True)
        keep = {k: event.get(k) for k in ("event_id", "transaction", "start_timestamp", "timestamp",
                                          "contexts", "tags", "spans", "release", "environment")}
        _export_path.write_text(json.dumps(keep, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    return event


def init(version: str):
    dsn = os.environ.get("SENTRY_DSN") or None
    spotlight = os.environ.get("TD_SPOTLIGHT", "1") == "1"
    sentry_sdk.init(
        dsn=dsn,
        spotlight=spotlight,
        traces_sample_rate=1.0,
        send_default_pii=True,  # needed for prompts and tool payloads; the demo data has no personal data
        integrations=[OpenAIIntegration(include_prompts=True)],
        release=f"typhoon-desk@{version}",
        environment=version,
        before_send_transaction=_before_send_transaction,
        server_name="typhoon-desk-local",  # keep the machine name out of shared traces
    )
    return {"dsn": bool(dsn), "spotlight": spotlight}
