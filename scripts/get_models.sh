#!/usr/bin/env bash
# Downloads the free local models used for testing (about 3.2 GB in total; each under 5 GB).
set -euo pipefail
cd "$(dirname "$0")/.."
mkdir -p models/minilm
get() { [ -s "$2" ] || curl -fL --retry 3 -o "$2" "https://huggingface.co/$1"; }
get sentence-transformers/all-MiniLM-L6-v2/resolve/main/onnx/model.onnx models/minilm/model.onnx
get sentence-transformers/all-MiniLM-L6-v2/resolve/main/tokenizer.json models/minilm/tokenizer.json
get Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf models/qwen2.5-1.5b.gguf
get Qwen/Qwen2.5-3B-Instruct-GGUF/resolve/main/qwen2.5-3b-instruct-q4_k_m.gguf models/qwen2.5-3b.gguf
