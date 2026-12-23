# Handoff for teammates' agents

State on 2026-12-24, branch `ca-introplan`. The presentation is on 2026-12-30, so the work below is ordered by importance.

## 1. Where things stand
- The whole pipeline works and is tested: benchmarks, cue simulator, 8 planners, calibration, metrics, reports.
- It ran on one free local model (Qwen3-4B) and one benchmark (Safe Mobile, 213 unique tasks). No API model has been used.
- At 85% success, a 100% reliable cue cuts the help rate from about 60% to 16% on 153 tasks not used for design (`ca_late`, difference -0.448 [-0.521, -0.271]).
- **The confidence intervals were corrected on 2026-12-24** (D8). They are roughly 2 to 5 times as wide, and three of the claims tested in advance no longer hold.
  `RESULTS.md` lists each one. No estimate changed. Do not quote intervals from before that date.
- **The order of the planners depends on the score** (letter, Yes/No or combined). With 80% reliable cues no planner is shown to be best.
- **Open problem:** the proposal's cue-aware knowledge base (`ca_introplan`) did worse than the simple baseline that only adds
  the cue to the prompt (`introplan_cue`). Uncalibrated, with 100% reliable cues: success 0.847 against 0.932 and help rate 0.153 against 0.034.
  Task A, running now, tests that baseline with unreliable cues and decides what the paper can claim.

Read next: `RESULTS.md` (numbers), then `DECISIONS.md` (D1, D4, D15 and D16 matter most).

## 2. Set up and check
```bash
git clone -b ca-introplan https://github.com/baransrk0/cue-aware-planning && cd cue-aware-planning
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pytest -q            # expect: 49 passed
scripts/make_reports.sh        # rebuilds results/ from stored outputs; git diff should show no changed numbers
```
To run the local model as well:
```bash
scripts/get_models.sh          # 3.5 GB
mkdir -p .cache && gunzip -c results/qwen3-4b/llm_cache.sqlite.gz > .cache/llm.sqlite   # all answers so far
python -m caintro check --llm gguf:models/qwen3-4b-q4_0.gguf
```
Keep the model file name: it is part of the cache key. One request took about 35 s on 2 CPU cores.
On a Mac, `CAINTRO_GPU_LAYERS=99` should use the GPU and be much faster; this is **untested**.

## 3. Work to do
Names are a suggestion based on ownership in the proposal. Tasks A to C can run in parallel. Write to the `--out` files
given here, so that two people never append to the same file.

### A. Does the simple baseline survive unreliable cues? (cue channel: Fatih) - running since 2026-12-24, do not start it again
`introplan_cue` runs on all 213 tasks with 100% and 80% reliable and with contradicting cues. The tests were fixed before any output was looked at (D17).
Its records belong in `results/qwen3-4b/`: tasks 1-60 in `run.jsonl`, 61-120 in `confirm.jsonl`, 121-213 in `rest.jsonl`. Nothing else may append there.
```bash
export PYTHONPATH=.
python scripts/compare_prompt_cue.py r0.8                  # also r1.0 and contra; prints the number of tasks
python scripts/compare_prompt_cue.py r0.8 --tasks 61-120   # tasks 61-120 alone, as D17 asks; 61-213 works too
```
Done when these print 213 tasks (120 for the part with `ca_introplan`; 60 with contradicting cues) and `RESULTS.md` gives the outcome of each test in D17.
- If `introplan_cue` also wins with unreliable cues, the cue-aware knowledge base is a negative result. Report it as one.
- If it breaks, `ca_late` becomes the main contribution. Also try the cue-as-evidence idea on top of `introplan_cue`.
- If the intervals include zero or the scores disagree, the data do not separate the planners. Say so.

### B. Run on an API model (baselines and budget: Baran)
**Needs a person to provide the key and approve the cost.** The HTTP client has not been used against a live server.
```bash
export CAINTRO_API_KEY=...     # never in a file
python -m caintro check --llm openai:gpt-4.1-nano
python -m caintro run --llm openai:gpt-4.1-nano --limit 20 --max-calls 3000 --out results/gpt-4.1-nano/run.jsonl
```
Check that log-probabilities appear and look at the token counts, then drop `--limit`. Planners `e1 e2` over all conditions on Safe Mobile need at most
about 24,000 calls and 9M prompt tokens, roughly $1-2 at the proposal's price estimate. Check current prices first.
Done when `python -m caintro report` covers `safe` for one API model, then `mobile`, then a second model.

### C. Missing baselines and ablations (calibration and evaluation: Süleyman)
```bash
M=gguf:models/qwen3-4b-q4_0.gguf
python -m caintro run --llm $M --limit 60 --methods prompt_set_cot auto_cot retrieval_q_cot --out results/qwen3-4b/cot.jsonl
python -m caintro run --llm $M --limit 60 --methods ca_no_safety_step ca_no_cue_step --conditions contra r0.8 --out results/qwen3-4b/ablations.jsonl
```
Then add both files to the first `report` line in `scripts/make_reports.sh`. Knowledge-base size and number of examples are `ca_kb50 ca_kb100 ca_m1 ca_m5`.
Done when the RQ1 table and an ablation table in `RESULTS.md` are complete. A2 (no safety step) matters most, because RQ3 makes a safety claim.

### D. Why does the cue-aware knowledge base hurt? (after A)
Untested guesses: its examples use 80% reliable cues (`KB_CUE_CONDITION` in `methods.py`) and may teach the model to doubt good cues; the
45-word limit may be too short for three reasoning steps. Try changes with `--dev` only.

### E. For people, not agents
- Check about 30 labels by hand (D11: some plastic bowls in the microwave are marked valid).
- Decide which guarantee is the headline: the intended plan (`crc_intent`) or all valid plans (`crc_valid`). See D1.
- Tell the supervisor about the differences from the proposal: D1, D2 (fewer tasks than stated), D3 (our own Tabletop generator).

## 4. Rules that protect the results
1. **Do not tune on evaluation tasks.** Tasks 1-60 were used to design D15 and D16. Tasks 61-213 have now been opened too, so use `--dev` for any new idea
   and write the test down in `DECISIONS.md` before running it.
2. Keep seed 0. Options are shuffled per seed, and records from different seeds cannot be mixed.
3. The knowledge base, calibration and test tasks stay separate, and scoring prompts never contain labels or the parsed `Prediction:` line. Tests
   check this word for word. The reasoning is part of the scoring prompt, and in 456 of 692 records it names the predicted letters itself. This happens in
   calibration and test tasks alike, so the guarantee is not affected.
4. `FakeLLM` is for tests only. Its output never goes into `results/`.
5. No keys in files, and no paid call without a person's approval. `--max-calls` is the safety limit.
6. Work on a feature branch and open a pull request into `ca-introplan`. Leave `main` alone.
7. Report negative results and intervals, not only the best row.

## 5. Things that will trip you up
- Reports leave out unfinished runs and say so at the top of the section. `introplan_cue` is one task short right now.
- Runs resume: repeat the same command. Finished tasks are skipped and answers come from the cache.
- The 4B model needs about 4 GB of memory. Two copies at once crashed an 8 GB machine.
- "80% reliable" is a probability, not an exact share. It came out as 72% on tasks 1-60 and 90% on 61-120. Pool them, or report the realised share.
- Name the score with every help rate. On the same score, single-label CP and option-wise CRC for the intended plan are the same thing (RQ4).
- After reasoning, the model's Yes/No scores are almost exactly 0 or 1. If direct accuracy is close to the target, the help rate can jump. This is why D15 exists.
- `tokenizers` must stay below 0.23. Version 1.0 removed the calls we use.

## 6. Agents
`.claude/agents/` has `orchestrator`, `planner`, `developer` and `tester`. Start with `claude --agent orchestrator` and give it one task from Section 3.
In the first session the main session did the planning and coding itself to save credits. Only the tester ran separately, and it found real bugs: use it before every long run.
