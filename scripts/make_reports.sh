#!/usr/bin/env bash
# Rebuilds every table and figure from the stored LLM outputs. No model needed.
set -euo pipefail
cd "$(dirname "$0")/.."
D=results/qwen3-4b
python -m caintro report --input $D/run.jsonl --out $D/all_methods_60                                   # tasks 1-60, every planner
python -m caintro report --input $D/confirm.jsonl --out $D/fresh_60                                     # tasks 61-120
python -m caintro report --input $D/run.jsonl $D/confirm.jsonl --out $D/pooled_120                      # tasks 1-120
python -m caintro report --input $D/confirm.jsonl $D/rest.jsonl --methods introplan --out $D/fresh_153  # tasks 61-213
python -m caintro report --input $D/run.jsonl $D/confirm.jsonl $D/rest.jsonl --methods introplan --out $D/all_213
