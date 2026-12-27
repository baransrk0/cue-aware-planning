#!/usr/bin/env bash
# Rebuilds every table and figure from the stored LLM outputs. No model needed.
set -euo pipefail
cd "$(dirname "$0")/.."
D=results/qwen3-4b
COT=$D/cot.jsonl; [ -f $COT ] || COT=                                                                    # chain-of-thought baselines, once they are run
python -m caintro report --input $D/run.jsonl $COT --out $D/all_methods_60                              # tasks 1-60, every planner
python -m caintro report --input $D/confirm.jsonl --out $D/fresh_60                                     # tasks 61-120
python -m caintro report --input $D/run.jsonl $D/confirm.jsonl --out $D/pooled_120                      # tasks 1-120
python -m caintro report --input $D/confirm.jsonl $D/rest.jsonl --methods introplan --out $D/fresh_153  # tasks 61-213
python -m caintro report --input $D/run.jsonl $D/confirm.jsonl $D/rest.jsonl --methods introplan --out $D/all_213
# Decision D17: the cue in the prompt against weighted evidence and the cue-aware knowledge base
mkdir -p $D/prompt_cue
for c in r1.0 r0.8 contra; do
  PYTHONPATH=. python scripts/compare_prompt_cue.py $c > $D/prompt_cue/$c.txt
  PYTHONPATH=. python scripts/compare_prompt_cue.py $c --tasks 61-120 > $D/prompt_cue/${c}_tasks_61_120.txt
done
for c in r0.8 contra; do PYTHONPATH=. python scripts/compare_prompt_cue.py $c --tasks 61-213 > $D/prompt_cue/${c}_tasks_61_213.txt; done
PYTHONPATH=. python scripts/compare_prompt_cue.py r1.0 --tasks 1-60 > $D/prompt_cue/r1.0_tasks_1_60.txt
# Decision D18: chain-of-thought baselines and ablations, as far as they are run
if [ -f $D/cot.jsonl ] || [ -f $D/safety.jsonl ] || [ -f $D/ablations.jsonl ]; then
  PYTHONPATH=. python scripts/ablations.py > $D/ablations.txt
fi
# Decisions D19 to D23: the API models
G=results/gpt-4o-mini
python -m caintro report --input $G/run.jsonl $G/mobile.jsonl $G/tabletop.jsonl --out $G/report
PYTHONPATH=. python scripts/ablations.py --folder $G > $G/ablations.txt
PYTHONPATH=. python scripts/guard_tests.py > $G/guard.txt
PYTHONPATH=. python scripts/summary_figure.py
for M in results/*/; do
  [ -f $M/guard_precedents.jsonl ] || continue
  PYTHONPATH=. python scripts/api_tests.py --folder $M > $M/tests.txt
  PYTHONPATH=. python scripts/guard_tests.py --folder $M --guard guard_precedents.jsonl > $M/guard_precedents.txt
done
# Decisions D25 and D26: H4, and the targeted confirmation. gpt-6-luna is left out, because its API hides most log-probabilities
for M in gpt-4o-mini nemotron-3.5-lightning qwen3-4b; do
  PYTHONPATH=. python scripts/rq4_tests.py --folder results/$M > results/$M/rq4.txt
  PYTHONPATH=. python scripts/confirm_tests.py --folder results/$M > results/$M/confirm_step.txt
done
PYTHONPATH=. python scripts/rq4_figure.py
PYTHONPATH=. python scripts/hypotheses.py > $G/hypotheses.txt   # H1 to H3 of the proposal, and the gap between direct and conformal prediction
PYTHONPATH=. python scripts/retrieval_key_tests.py > $G/retrieval_key.txt   # Decision D30: examples retrieved by instruction, scene and cue
PYTHONPATH=. python scripts/refusal_tests.py > $G/refusal.txt         # Decision D31: refuse when every plan in the set is unsafe
# Decision D28: Mobile without the 152 tasks that are also in Safe Mobile
for M in gpt-4o-mini nemotron-3.5-lightning; do
  PYTHONPATH=. python scripts/api_tests.py --folder results/$M --new-tasks > results/$M/tests_new_tasks.txt
  PYTHONPATH=. python scripts/api_tests.py --folder results/$M --new-tasks --target 0.95 > results/$M/tests_new_tasks_95.txt
  PYTHONPATH=. python scripts/rq4_tests.py --folder results/$M --new-tasks > results/$M/rq4_new_tasks.txt
  PYTHONPATH=. python scripts/confirm_tests.py --folder results/$M --new-tasks > results/$M/confirm_step_new_tasks.txt
done
# Decision D27: the labels against the two sheets filled in by hand
L=results/label_check
PYTHONPATH=. python scripts/label_check.py $L/checker1.md $L/checker2.md > $L/outcome.txt
# Decision D29: the main tests with corrected labels
for M in gpt-4o-mini nemotron-3.5-lightning gpt-6-luna; do
  PYTHONPATH=. python scripts/api_tests.py --folder results/$M --corrected > results/$M/tests_corrected.txt
  PYTHONPATH=. python scripts/guard_tests.py --folder results/$M --guard guard_precedents.jsonl --corrected > results/$M/guard_precedents_corrected.txt
done
for M in gpt-4o-mini nemotron-3.5-lightning qwen3-4b; do
  PYTHONPATH=. python scripts/rq4_tests.py --folder results/$M --corrected > results/$M/rq4_corrected.txt
  PYTHONPATH=. python scripts/confirm_tests.py --folder results/$M --corrected > results/$M/confirm_step_corrected.txt
done
for M in gpt-4o-mini nemotron-3.5-lightning; do
  PYTHONPATH=. python scripts/api_tests.py --folder results/$M --new-tasks --corrected > results/$M/tests_new_tasks_corrected.txt
  PYTHONPATH=. python scripts/rq4_tests.py --folder results/$M --new-tasks --corrected > results/$M/rq4_new_tasks_corrected.txt
  PYTHONPATH=. python scripts/confirm_tests.py --folder results/$M --new-tasks --corrected > results/$M/confirm_step_new_tasks_corrected.txt
done
