# cue-aware-planning

CA-IntroPlan: a training-free extension of [IntroPlan](https://github.com/kevinliang888/IntroPlan) (NeurIPS 2024).
An LLM-based robot planner uses gaze and pointing cues to resolve ambiguous instructions, and conformal
calibration controls how often the user's intended plan is missed.

**Want to continue the work? Start with [`docs/NEXT_STEPS.md`](docs/NEXT_STEPS.md)**, the step-by-step guide.
New here, or an agent taking over? Read [`docs/HANDOFF.md`](docs/HANDOFF.md). Results so far: [API models](docs/RESULTS_API.md), [local model](docs/RESULTS.md).

## Quick start (free, no API key)
```bash
python -m venv .venv && source .venv/bin/activate   # Windows: use Git Bash and .venv/Scripts/activate
pip install -r requirements.txt
python -m pytest -q                 # offline, a few minutes
scripts/get_models.sh               # local models from Hugging Face
python -m caintro check  --llm gguf:models/qwen3-4b-q4_0.gguf
python -m caintro run    --llm gguf:models/qwen3-4b-q4_0.gguf --limit 20 --out results/try/run.jsonl
python -m caintro report --input results/try/run.jsonl --out results/try
```
Runs are cached and resumable: repeat the same command to continue.
`scripts/make_reports.sh` rebuilds every table and figure from the stored answers. It needs no model and no key.

## Live demo
A website on your own computer: speak to the robot and point at real objects in front of a camera. See [`demo/README.md`](demo/README.md).

## Other models
| Backend | `--llm` |
|---|---|
| Ollama | `openai:qwen3:4b@http://localhost:11434/v1` |
| OpenAI | `openai:gpt-4o-mini` |
| Together, DeepSeek and others | `openai:MODEL@https://.../v1` |

Put a key in the `CAINTRO_API_KEY` environment variable, never in a file. Use `--max-calls` to cap spending.
For servers without token log-probabilities set `CAINTRO_NO_LOGPROBS=1`; scores then come from 10 samples.

## Layout
| Path | Content |
|---|---|
| `caintro/data.py`, `tabletop.py` | benchmarks, candidate plans, labels |
| `caintro/cues.py` | cue simulator |
| `caintro/methods.py` | all planners and prompts |
| `caintro/guard.py` | safety question that never sees the cue |
| `caintro/calibration.py`, `decision.py`, `metrics.py` | statistics and decision rule |
| `caintro/analysis.py`, `report.py` | splits, tables, figures |
| `scripts/` | tests of the claims, figures, downloads |
| `results/` | stored answers and outputs of every model |
| `demo/` | live website |
| `docs/PLAN.md`, `docs/DECISIONS.md` | steps and status; where and why this differs from the proposal |
| `.claude/agents/` | orchestrator, planner, developer, tester |

Benchmark files in `data/raw` are from IntroPlan (MIT licence).
