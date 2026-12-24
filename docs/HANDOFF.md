# Handoff for teammates' agents

State on 2026-12-24, branch `ca-introplan`. The presentation is on 2026-12-30, so the work below is ordered by importance.

## 1. Where things stand
- The whole pipeline works and is tested: benchmarks, cue simulator, 8 planners, calibration, metrics, reports.
- It ran on one free local model (Qwen3-4B) and one benchmark (Safe Mobile, 213 unique tasks). No API model has been used.
- At 85% success, a 100% reliable cue cuts the help rate from about 60% to 16% on 153 tasks not used for design (`ca_late`, difference -0.448 [-0.521, -0.271]).
- **The confidence intervals were corrected on 2026-12-24** (D8). They are roughly 2 to 5 times as wide, and three of the claims tested in advance no longer hold.
  `RESULTS.md` lists each one. No estimate changed. Do not quote intervals from before that date.
- **The order of the planners depends on the score** (letter, Yes/No or combined). With 80% reliable cues no planner is shown to be best.
- **Task A is done** (D17). With 100% reliable cues, simply adding the cue to the prompt cuts questions from about 60% to about 14% on 213 tasks. `ca_late` has a similar
  estimate. With 80% reliable cues the primary test is undecided.
- **What the paper can claim now:** reliable cues cut questions strongly, for the simple prompt (every score) and for `ca_late`.
- **What it cannot claim:** that any design is best at 80% reliability, or that the cue-aware knowledge base is better or worse than the simple prompt after calibration.
  The rule set beforehand was to call the knowledge base a negative result only if the simple prompt also won with unreliable cues. It did not, so say that the data do not separate them.
- **A lead, not a result:** when cues turn out to be all wrong, `ca_late` seems to keep more of its success (0.78 against 0.54-0.56). This includes tasks it was designed on.

Read next: `RESULTS.md` (numbers), then `DECISIONS.md` (D1, D4, D8 and D15 to D17 matter most).

## 2. Set up and check
```bash
git clone -b ca-introplan https://github.com/baransrk0/cue-aware-planning && cd cue-aware-planning
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pytest -q            # expect: 61 passed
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

### A. Does the simple baseline survive unreliable cues? - done on 2026-12-24
The outcome is in `RESULTS.md` (RQ2) and D17. The records are in `run.jsonl` (tasks 1-60), `confirm.jsonl` (61-120) and `rest.jsonl` (121-213). To print the comparisons:
```bash
PYTHONPATH=. python scripts/compare_prompt_cue.py r0.8                  # also r1.0 and contra
```
`introplan_cue` with no cue and with 60% reliable cues was not run, because D17 does not need it.
Settling 80% reliability needs two things: more tasks (the interval is about 0.65 wide with 213; Mobile Manipulation adds 380), and one score fixed in advance, because
the letter and Yes/No scores now point in opposite directions.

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

### C. Missing baselines and ablations (calibration and evaluation: Süleyman) - run in progress on 2026-12-24
The comparisons are fixed in D18. The local model is working through them and there are no results yet. The commands, one at a time because of memory:
```bash
M=gguf:models/qwen3-4b-q4_0.gguf; D=results/qwen3-4b
python -m caintro run --llm $M --limit 60 --methods prompt_set_cot auto_cot retrieval_q_cot --scores none --out $D/cot.jsonl
python -m caintro run --llm $M --unsafe-only --methods ca_introplan ca_no_safety_step ca_no_safety_text --conditions contra r0.8 --scores none --out $D/safety.jsonl
python -m caintro run --llm $M --limit 120 --methods ca_no_cue_step ca_kb50 ca_kb100 ca_m1 ca_m5 --conditions r0.8 --scores none --out $D/ablations.jsonl
scripts/make_reports.sh        # adds the baselines to all_methods_60 and writes ablations.txt
```
`--scores none` stores only the direct prediction, which is all D18 uses; such records cannot be calibrated. `--unsafe-only` keeps the 50 tasks with an unsafe option.
`scripts/ablations.py` skips comparisons that are not complete, and stops if `ca_introplan` in `safety.jsonl` disagrees with the records in `run.jsonl` or `confirm.jsonl`.
Done when the RQ1 table and an ablation table in `RESULTS.md` are complete. A2 (the safety instructions) matters most, because RQ3 makes a safety claim. Also report how many
examples of `auto_cot` and `retrieval_q_cot` were left out or show a wrong answer; the script prints it.

### D. Why does the cue-aware knowledge base not help?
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
- Reports leave out unfinished runs and say so at the top of the section.
- Runs resume: repeat the same command. Finished tasks are skipped and answers come from the cache.
- The 4B model needs about 4 GB of memory. Two copies at once crashed an 8 GB machine.
- "80% reliable" is a probability, not an exact share. It came out as 72% on tasks 1-60 and 90% on 61-120. Pool them, or report the realised share.
- Name the score with every help rate. On the same score, single-label CP and option-wise CRC for the intended plan are the same thing (RQ4).
- After reasoning, the model's Yes/No scores are almost exactly 0 or 1. If direct accuracy is close to the target, the help rate can jump. This is why D15 exists.
- `tokenizers` must stay below 0.23. Version 1.0 removed the calls we use.

## 6. Agents
`.claude/agents/` has `orchestrator`, `planner`, `developer` and `tester`. Start with `claude --agent orchestrator` and give it one task from Section 3.
In the first session the main session did the planning and coding itself to save credits. Only the tester ran separately, and it found real bugs: use it before every long run.
