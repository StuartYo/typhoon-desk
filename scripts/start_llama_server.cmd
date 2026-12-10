@echo off
rem Start llama.cpp's OpenAI-compatible server for Typhoon Desk. Run it from the repo root.
rem MODEL     GGUF file, relative to the repo root or absolute. Default: models\Qwen2.5-7B-Instruct-Q4_K_M.gguf
rem LLAMA_DIR folder that holds llama-server.exe. Leave unset if llama-server.exe is on your PATH.
rem NGL       layers on the GPU. 99 puts the whole model on the GPU. The recorded runs used 12 on a shared 6 GB card.
if "%MODEL%"=="" set MODEL=models\Qwen2.5-7B-Instruct-Q4_K_M.gguf
if "%NGL%"=="" set NGL=99
set SERVER=llama-server.exe
if not "%LLAMA_DIR%"=="" set SERVER=%LLAMA_DIR%\llama-server.exe
if not exist "%MODEL%" (
  echo Model file not found: %MODEL%
  echo Download Qwen2.5-7B-Instruct-Q4_K_M.gguf into models\ or set MODEL to its path.
  exit /b 1
)
"%SERVER%" -m "%MODEL%" --alias qwen2.5-7b-instruct-q4_k_m -c 4096 -ngl %NGL% --jinja --host 127.0.0.1 --port 18080
