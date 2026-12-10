#!/usr/bin/env bash
# Wait for the local model, then run v1 and the no-tools baseline, then compute results.json.
cd /e/projects/sentry-agent-tracing-typhoon-desk
export SENTRY_SPOTLIGHT=http://localhost:8969/stream
until curl -s -m 5 http://127.0.0.1:18080/health | grep -q '"ok"'; do sleep 10; done
echo "MODEL_READY $(date)"
.venv/Scripts/python.exe scripts/run_eval.py --version v1 --runs 1 --only q07 --out _smoke 2>&1
echo "SMOKE_DONE $(date)"
.venv/Scripts/python.exe scripts/run_eval.py --version v1 --runs 5 2>&1
echo "V1_DONE $(date)"
.venv/Scripts/python.exe scripts/run_eval.py --version no_tools --runs 5 2>&1
echo "BASE_DONE $(date)"
.venv/Scripts/python.exe scripts/report.py v1 no_tools 2>&1
echo "CHAIN_DONE $(date)"
