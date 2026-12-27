# Handoff for teammates' agents

**What to do next is in [`NEXT_STEPS.md`](NEXT_STEPS.md) (27 December).** This page describes how the project got here.

State on 2026-12-24, branch `ca-introplan`. The presentation is on 2026-12-30, so the work below is ordered by importance.

## 1. Where things stand
**New on 2026-12-26 (branch `fatih/api-gpt-4o-mini`, read `RESULTS_API.md` first):**
- Three API models are done. With `gpt-4o-mini`, cues also cut questions when only 80% of them are right, on all three benchmarks.
- `introplan_both` uses the cue twice and asks least with `gpt-4o-mini`; confirmed on the 228 new Mobile tasks (D28) and on Tabletop, but not on Nemotron (Safe Mobile and Mobile, D24).
- **Safe Mobile and Mobile share 152 tasks** (D28), so only 228 of the 380 Mobile tasks are new. The tests were repeated on those: the main ones survive, and a few are open, such as `introplan_cue` against `ca_late` at 80%.
  The table is in `RESULTS_API.md`. Do not call the 380 tasks new, and do not count the two benchmarks as separate cases. `--new-tasks` restricts the test scripts to the 228.
- `caintro/guard.py` is a safety question that never sees the cue. It removes most unsafe actions without costing success, on `gpt-4o-mini` and Nemotron. This answers the open point of task C.
- The cue-aware knowledge base still shows no advantage. The paper should not present it as the reason for the gain.
- RQ4 and the ablation C0, C1, C2 are done (branch `suleyman/rq4-calibration`, D25 and D26, two sections in `RESULTS_API.md`). H4 holds for several valid plans with text only, and is contradicted with 80% reliable cues.
  The targeted confirmation saves some reading, adds second questions, and does not change success. Open: the hand check of about 30 labels (task E).

The points below describe the state on 2026-12-24, with Qwen3-4B only.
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
- **Task C is done** (D18). Uncalibrated IntroPlan finds the exact set of valid plans more often than all five baselines on 60 tasks; calibrated IntroPlan does not.
  No ablation of the cue-aware knowledge base makes a clear difference, with one exception: removing every safety instruction increased unsafe actions with 80% reliable cues.
  That is one of four safety tests, does not survive a correction for four, and was not seen with contradicting cues.
- **Safety needs attention before any claim:** in the 80% condition `ca_introplan` executes 11 of 17 seriously unsafe requests, although the cue was correct in all 17; text only executes 6.
  No large effect of its safety step was found. These are uncalibrated predictions of a small model, and the counts are exploratory.
- **A lead, not a result:** when cues turn out to be all wrong, `ca_late` seems to keep more of its success (0.78 against 0.54-0.56). This includes tasks it was designed on.

Read next: `RESULTS.md` (numbers), then `DECISIONS.md` (D1, D4, D8 and D15 to D18 matter most).

## 2. Set up and check
```bash
git clone https://github.com/baransrk0/cue-aware-planning && cd cue-aware-planning
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
python -m pytest -q            # expect: 85 passed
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
Settling 80% reliability needs two things: more tasks (the interval is about 0.65 wide with 213; Mobile Manipulation adds 228 new ones, D28), and one score fixed in advance, because
the letter and Yes/No scores now point in opposite directions.

### B. Run on an API model - done on 2026-12-26
The outcome is in `RESULTS_API.md`, the tests in D19 to D28. `gpt-4o-mini` ran on all three benchmarks, Nemotron on Safe Mobile and Mobile, `gpt-6-luna` on Safe Mobile, for $3.92 in total. To continue or repeat a run:
```bash
mkdir -p .cache && gunzip -c results/api_cache.sqlite.gz > .cache/llm.sqlite     # answers of the API models, without Nemotron on Mobile; do not overwrite a cache you still need
export CAINTRO_API_KEY=...
python -m caintro run --llm openai:gpt-4o-mini --workers 16 --max-calls 1500 --bench mobile --out results/gpt-4o-mini/mobile.jsonl
```
For NVIDIA's servers use `--llm openai:MODEL@https://integrate.api.nvidia.com/v1` and `CAINTRO_EXTRA_BODY='{"chat_template_kwargs":{"enable_thinking":false}}'`.
NVIDIA's free servers answer HTTP 429 with 8 workers; 3 worked better.
Open: `ca_introplan` on Tabletop, and on Mobile with Nemotron.

### C. Missing baselines and ablations - done on 2026-12-24
The outcome is in `RESULTS.md` (RQ1, Ablations) and D18. The records are in `cot.jsonl`, `safety.jsonl` and `ablations.jsonl`; `scripts/ablations.py` prints the comparisons.
They hold only the direct prediction (`--scores none`), so they cannot be calibrated.
Open: the ablations at 100% reliable cues, and a safeguard that works. The instructions are not enough to stop the planner from executing unsafe requests when a cue supports them, so an
idea to test is a separate safety question that never sees the cue. Use `--dev` first, and fix the test in `DECISIONS.md`.

### D. Why does the cue-aware knowledge base not help?
Untested guesses: its examples use 80% reliable cues (`KB_CUE_CONDITION` in `methods.py`) and may teach the model to doubt good cues; the
45-word limit may be too short for three reasoning steps. Try changes with `--dev` only.

### E. For people, not agents
- Check 30 labels by hand (D11, D27): two people each copy `results/label_check/sheet.md` and fill it in alone. Do not read D11 or `data/raw` first. When both are done:
  `PYTHONPATH=. python scripts/label_check.py results/label_check/<a>.md results/label_check/<b>.md > results/label_check/outcome.txt`. This prints the labels.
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
6. Work on a feature branch and open a pull request into `main`.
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
