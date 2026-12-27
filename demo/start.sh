#!/usr/bin/env bash
# Starts the live demo. The first run installs what it needs (about 150 MB); --local adds the free Qwen model (2.4 GB), which needs no key.
set -euo pipefail
cd "$(dirname "$0")/.."
get() { [ -s "$2" ] || { echo "Downloading $(basename "$2") ..."; mkdir -p "$(dirname "$2")"; curl -fL --retry 3 --progress-bar -o "$2.part" "$1" && mv "$2.part" "$2"; }; }

# Windows has python or py instead of python3, and .venv/Scripts instead of .venv/bin.
find_venv() { for venv in .venv/bin/python .venv/Scripts/python.exe; do if [ -x "$venv" ]; then return 0; fi; done; return 1; }
if ! find_venv; then
  for p in python3.13 python3.12 python3.11 python3.10 python3 python "py -3"; do  # $p stays unquoted below because of "py -3"
    if command -v "${p%% *}" >/dev/null && $p -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then py=$p; break; fi
  done
  [ -n "${py:-}" ] || { echo "This needs Python 3.10 or newer. Install it from https://www.python.org/downloads/ and run this again."; exit 1; }
  $py -m venv .venv
  find_venv || { echo "Python made no working environment in .venv. Delete that folder and run this again."; exit 1; }
fi
"$venv" -c 'import numpy, sklearn, onnxruntime, tokenizers, certifi' 2>/dev/null || { echo "Installing Python packages ..."; "$venv" -m pip install -q -r demo/requirements.txt; }

hf=https://huggingface.co
get $hf/sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx models/minilm/model.onnx
get $hf/sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json models/minilm/tokenizer.json
v=demo/static/vendor
get $hf/litert-community/MediaPipe-HandLandmarker-Full/resolve/main/hand_landmarker.task $v/hand_landmarker.task
get $hf/litert-community/MediaPipe-FaceLandmarker/resolve/main/face_landmarker.task $v/face_landmarker.task
if [ ! -s $v/wasm/vision_wasm_internal.wasm ]; then
  get https://registry.npmjs.org/@mediapipe/tasks-vision/-/tasks-vision-1.5.0.tgz .cache/vision.tgz
  mkdir -p .cache/vision $v/wasm && tar xzf .cache/vision.tgz -C .cache/vision
  cp .cache/vision/package/vision_bundle.mjs $v/ && cp .cache/vision/package/LICENSE $v/LICENSE-mediapipe
  cp .cache/vision/package/wasm/vision_wasm_internal.js .cache/vision/package/wasm/vision_wasm_internal.wasm $v/wasm/
  rm -r .cache/vision .cache/vision.tgz
fi
if [ "${1:-}" = "--local" ]; then
  shift
  "$venv" -c 'import llama_cpp' 2>/dev/null || { echo "Installing llama.cpp (this can take some minutes) ..."; "$venv" -m pip install -q "llama-cpp-python>=0.3.16"; }
  get $hf/unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_0.gguf models/qwen3-4b-q4_0.gguf
fi
if [ "$(uname -sm)" = "Darwin arm64" ]; then export CAINTRO_GPU_LAYERS="${CAINTRO_GPU_LAYERS:-99}"; fi
exec "$venv" demo/server.py "$@"
