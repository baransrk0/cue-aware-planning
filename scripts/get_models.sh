#!/usr/bin/env bash
# Downloads the free local models used for testing (about 3.5 GB in total; each under 5 GB).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models/minilm
get() { [ -s "$2" ] || curl -fL --retry 3 -o "$2" "https://huggingface.co/$1"; }
get sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx models/minilm/model.onnx
get sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json models/minilm/tokenizer.json
get unsloth/Qwen3-4B-Instruct-2507-GGUF/resolve/main/Qwen3-4B-Instruct-2507-Q4_0.gguf models/qwen3-4b-q4_0.gguf
get Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_0.gguf models/q1.5-q4_0.gguf
