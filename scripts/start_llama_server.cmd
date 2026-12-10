@echo off
rem Start llama.cpp's OpenAI-compatible server for Typhoon Desk.
rem Set LLAMA_DIR to your llama.cpp build and MODEL to the GGUF file.
rem NGL = layers on the GPU. 99 puts the whole model on the GPU. The recorded runs used 12 on a shared 6 GB card.
if "%LLAMA_DIR%"=="" set LLAMA_DIR=F:\tools\llama.cpp\bin
if "%MODEL%"=="" set MODEL=F:\ai-models\qwen2.5-7b-instruct\Qwen2.5-7B-Instruct-Q4_K_M.gguf
if "%NGL%"=="" set NGL=99
"%LLAMA_DIR%\llama-server.exe" -m "%MODEL%" --alias qwen2.5-7b-instruct-q4_k_m -c 4096 -ngl %NGL% --jinja --host 127.0.0.1 --port 18080
