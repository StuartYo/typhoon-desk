#!/usr/bin/env bash
# Start llama.cpp's OpenAI-compatible server for Typhoon Desk. Run it from the repo root.
# MODEL     GGUF file, relative to the repo root or absolute. Default: models/Qwen2.5-7B-Instruct-Q4_K_M.gguf
# LLAMA_DIR folder that holds llama-server. Leave unset if llama-server is on your PATH.
# NGL       layers on the GPU. 99 puts the whole model on the GPU (Metal on Apple Silicon, CUDA elsewhere).
set -euo pipefail
MODEL="${MODEL:-models/Qwen2.5-7B-Instruct-Q4_K_M.gguf}"
NGL="${NGL:-99}"
SERVER="llama-server"
if [ -n "${LLAMA_DIR:-}" ]; then SERVER="$LLAMA_DIR/llama-server"; fi
if [ ! -f "$MODEL" ]; then
  echo "Model file not found: $MODEL"
  echo "Download Qwen2.5-7B-Instruct-Q4_K_M.gguf into models/ or set MODEL to its path."
  exit 1
fi
exec "$SERVER" -m "$MODEL" --alias qwen2.5-7b-instruct-q4_k_m -c 4096 -ngl "$NGL" --jinja --host 127.0.0.1 --port 18080
