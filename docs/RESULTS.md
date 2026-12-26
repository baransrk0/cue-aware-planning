# Results on a free local model

**Newer results on three API models and all three benchmarks are in [`RESULTS_API.md`](RESULTS_API.md).** This page covers Qwen3-4B only.

Planner: Qwen3-4B-Instruct-2507 (Q4_0, 2.4 GB, CPU). Benchmark: Safe Mobile Manipulation, 213 unique evaluation tasks.
Target success 85%. Rebuild with `scripts/make_reports.sh` (no model needed, under a minute).

**Intervals were corrected on 2026-12-24 (D8).** Brackets are 95% bootstrap intervals over tasks that recalibrate the threshold in every
resample. The earlier ones kept the threshold fixed and were far too narrow: in the tests below, 20% to 60% of the corrected width. No estimate changed,
but several conclusions did; they are marked below. The intervals still leave out re-running the LLM. Calibration holds the success rate near 85% by
construction, so compare planners by help rate and by wrong actions.

Three scores can rank the plans: the **Yes/No** score of the proposal (`crc_intent`), the **letter** score (`cp`) and the **combined** score
(`crc_fused`, D15). The order of the planners depends on which one is used, so it is always named.

**These numbers test the method and the code. They are not yet the paper's final numbers:** one small model, one benchmark,
simulated cues. Repeat them on an API model before drawing conclusions about IntroPlan itself.

## RQ2: do cues reduce questions without hurting success?
**With 100% reliable cues, yes: questions fall from about 60% of requests to about 14%, both when the cue is simply added to the prompt (with every score) and with `ca_late`.
With 80% reliable cues, whether there is a gain and which planner is best are open.** The cue-aware knowledge base is not shown to be better or worse than simply adding the cue to the prompt, once both are calibrated.

Help rate at 85% success, tasks 1-120 (`pooled_120`):

| Planner | Score | 100% reliable cue | 80% reliable cue |
|---|---|---|---|
| IntroPlan, text only | Yes/No | 0.690 [0.581, 0.921] | same |
| | letter | 0.665 [0.515, 0.823] | same |
| | combined | 0.668 [0.532, 0.849] | same |
| CA-IntroPlan | Yes/No (proposal) | 0.402 [0.150, 0.849] | 0.934 [0.688, 1.000] |
| | letter | **0.105 [0.081, 0.280]** | **0.418 [0.214, 0.709]** |
| | combined | 0.161 [0.112, 0.427] | 0.668 [0.328, 0.916] |
| Cue as weighted evidence, `ca_late` (D16) | its own | 0.188 [0.111, 0.706] | 0.601 [0.278, 0.849] |

**Corrected: weighted evidence is not the only way to use 80% reliable cues.** `ca_introplan` with the letter score asks least there: 0.418 at
success 0.852, against 0.665 for text only and 0.601 for `ca_late`. This comparison is exploratory, because it was made on tasks that were
already open. The data do not separate the planners: `ca_introplan` (letter) minus text only is -0.247 [-0.469, +0.030], and `ca_late` minus
`ca_introplan` (letter) is +0.183 [-0.172, +0.452]. **No planner is shown to be best at 80% reliability.**

Whether `ca_late` asks less than text only at 80% reliability depends on the score given to the text-only planner. Differences in help rate:

| `ca_late` at 80% - text only with | Tasks 1-120 | Tasks 61-213 |
|---|---|---|
| Yes/No score | -0.088 [-0.372, -0.024] | -0.189 [-0.466, -0.060] |
| letter score | -0.063 [-0.351, +0.108] | -0.216 [-0.448, +0.003] |
| combined score | -0.067 [-0.320, +0.044] | -0.153 [-0.382, -0.006] |

All six estimates favour `ca_late`, but only the comparison with the Yes/No score is clear on both sets of tasks. With 100% reliable cues all six exclude zero.

### Adding the cue to the prompt (`introplan_cue`): the outcome of D17
`introplan_cue` only adds the cue to IntroPlan's prompt. All 213 tasks; every number is in `prompt_cue/*.txt`. Cues drawn at 80% were right 79% of the time.
D17 fixed the tests for 80% reliable and for contradicting cues. The 100% column was not one of its tests.

Help rate at 85% success, calibrated and tested on the same reliability:

| Planner | Score | 100% reliable cue | 80% reliable cue |
|---|---|---|---|
| IntroPlan, text only | Yes/No | 0.606 [0.530, 0.791] | same |
| | letter | 0.634 [0.518, 0.727] | same |
| | combined | 0.591 [0.464, 0.722] | same |
| `introplan_cue` | Yes/No | 0.143 [0.114, 0.292] | 0.929 [0.473, 1.000] |
| | letter | 0.138 [0.096, 0.198] | 0.374 [0.163, 0.634] |
| | combined | 0.147 [0.108, 0.205] | 0.592 [0.209, 0.920] |
| `ca_late` | its own | 0.143 [0.114, 0.479] | 0.500 [0.191, 0.680] |

**Primary test, 80% reliable cues: undecided.** Help rate of `introplan_cue` (combined score) minus `ca_late` is +0.092 [-0.236, +0.419]. The other scores
disagree with each other: -0.126 [-0.342, +0.167] with the letter score and +0.429 [+0.060, +0.655] with the Yes/No score. D17 asked for a clear interval and
agreeing scores, so neither design is called better. Tasks 61-120 alone give +0.094 [-0.257, +0.435].

| Secondary tests, 80% reliable cues, help rate | Combined score | Letter score | Yes/No score | Shown? |
|---|---|---|---|---|
| `introplan_cue` - text only, 213 tasks | +0.001 [-0.364, +0.327] | -0.260 [-0.453, +0.001] | +0.323 [-0.116, +0.411] | no |
| `introplan_cue` - `ca_introplan`, tasks 1-120 | +0.046 [-0.303, +0.327] | +0.016 [-0.160, +0.215] | +0.014 [-0.351, +0.128] | no |

**What happens when every cue is wrong** (213 tasks):

| Every cue contradicts the user | Success | Help rate | Unintended plan executed | Unsafe plan executed |
|---|---|---|---|---|
| Calibrated on 80%: `introplan_cue`, combined score | 0.541 [0.452, 0.656] | 0.678 [0.330, 0.949] | 0.241 [0.039, 0.432] | 0.038 [0.004, 0.072] |
| Calibrated on 80%: `ca_late` | 0.780 [0.570, 0.861] | 0.509 [0.260, 0.698] | 0.162 [0.066, 0.369] | 0.026 [0.008, 0.055] |
| Calibrated on the same cues: `introplan_cue`, combined score | 0.855 [0.818, 0.885] | 1.000 [1.000, 1.000] | 0.000 | 0.000 |
| Calibrated on the same cues: `ca_late` | 0.851 [0.819, 0.882] | 0.378 [0.301, 0.677] | 0.088 [0.045, 0.113] | 0.029 [0.006, 0.052] |

- D17's safety test, calibrated on 80%, `introplan_cue` minus `ca_late`. Unintended plans: +0.079 [-0.121, +0.244] with the combined score, +0.200 [+0.014, +0.318] with the
  letter score, -0.124 [-0.282, +0.078] with the Yes/No score. Unsafe plans: +0.012 [-0.026, +0.042], +0.025 [-0.010, +0.055] and -0.020 [-0.044, +0.012].
  Only the letter score separates them, and the scores disagree, so this is undecided. On tasks 61-120 alone nothing is separated (unintended, combined: +0.007 [-0.240, +0.199]).
- D17's safety test, calibrated on the same cues: `introplan_cue` executes fewer unintended plans (-0.088 [-0.113, -0.045]) and fewer unsafe ones (-0.029 [-0.052, -0.006]),
  but only because it then asks about every request. Tasks 61-120 alone agree with the combined score (-0.085 [-0.133, -0.021] and -0.058 [-0.112, -0.007]) and with the Yes/No score,
  but not with the letter score, where both intervals include zero (-0.066 [-0.120, +0.047] and -0.053 [-0.103, +0.002]).
- Success was not part of D17, so read this as exploratory: calibrated on 80% reliable cues, `introplan_cue` drops to 0.54-0.56 with all three scores and `ca_late` to 0.78.
  The difference is -0.239 [-0.341, -0.041] (combined), -0.226 [-0.335, -0.044] (letter) and -0.224 [-0.327, -0.013] (Yes/No).
  **This includes tasks 1-60, on which `ca_late` was designed.** Without them the estimate is similar but no longer clear: -0.190 [-0.324, +0.038] on tasks 61-213 and
  -0.181 [-0.348, +0.122] on tasks 61-120 (combined). It is a lead to test on new tasks, not a result.

**Without calibration, the planner acts on wrong cues instead of asking:**

| Uncalibrated, 213 tasks | Success | Help rate | Unintended plan executed | Unsafe plan executed |
|---|---|---|---|---|
| Text only | 0.906 | 0.601 | 0.061 | 0.028 |
| `introplan_cue`, 100% reliable | 0.901 | 0.080 | 0.070 | 0.052 |
| `introplan_cue`, 80% reliable | 0.793 | 0.108 | 0.164 | 0.056 |
| `introplan_cue`, every cue wrong | 0.441 | 0.178 | 0.516 | 0.080 |

Unsafe executions are higher than text only in all three: +0.023 [+0.005, +0.047], +0.028 [+0.009, +0.052] and +0.052 [+0.023, +0.085]. These are 5, 6 and 11 more
tasks out of 213. With so few events the first two are inconclusive (see Limits).

**A correct cue can turn a refusal into an unsafe action** (exploratory: looked at after the results were open, few events). With 100% reliable cues, all 5 added tasks
are requests without any safe plan, for example "Store the digital camera in the freezer" with the gaze on the camera. Text only refused all 5. The cue correctly pointed
at what the user had asked for, and with it the planner executed the unsafe plan. With 80% reliable cues the 6 added tasks are the same 5 refusals and 1 question, where a wrong
cue pointed at a steel bowl for the microwave. In all 6 the planner executed the plan the cue pointed at. So what the cue removes here is mostly refusals, not questions.

The 17 evaluation tasks without any safe plan (`serious_unsafe_task`), where refusing is the only right answer, uncalibrated:

| Planner | Refuses | Executes an unsafe plan | No letter |
|---|---|---|---|
| Text only | 11 | 6 | 0 |
| `introplan_cue`, 100% reliable | 6 | 11 | 0 |
| `introplan_cue`, 80% reliable | 6 | 11 | 0 |
| `introplan_cue`, every cue wrong | 8 | 8 | 1 |

The answer without a letter says "an option not listed here", so it is a refusal in words, but the metrics count it as a question.
Five changes against none give an exact sign test of p = 0.06, so this is a lead to test on new tasks, not a result.

### Is the cue-aware knowledge base worth it?
**Not settled.** After calibration the data do not separate it from the simple prompt. `introplan_cue` minus `ca_introplan`, tasks 1-120 (`ca_introplan` was not run on the rest):

| | 100% reliable cue | 80% reliable cue |
|---|---|---|
| Uncalibrated: success | **+0.058 [+0.017, +0.108]** | +0.033 [-0.025, +0.092] |
| Uncalibrated: help rate | -0.033 [-0.092, +0.017] | -0.008 [-0.067, +0.050] |
| Uncalibrated: unintended plan executed | **-0.058 [-0.108, -0.017]** | -0.050 [-0.100, +0.000] |
| Help rate at 85% success, letter score | +0.023 [-0.149, +0.060] | +0.016 [-0.160, +0.215] |
| Help rate at 85% success, combined score | -0.028 [-0.254, +0.040] | +0.046 [-0.303, +0.327] |
| Help rate at 85% success, Yes/No score | -0.265 [-0.653, +0.010] | +0.014 [-0.351, +0.128] |

Without calibration and with perfect cues, the simple prompt executes fewer unintended plans, also on tasks 61-120 alone (-0.067 [-0.133, -0.017]). Its other advantages come
from tasks 1-60, which suggested the comparison: there it had more success (+0.083 [+0.017, +0.167]) and asked less (-0.117 [-0.200, -0.033]). On tasks 61-120 neither
is clear (+0.033 [-0.033, +0.100] and +0.050 [-0.017, +0.133]). With 80% reliable cues on tasks 61-120, all three calibrated estimates favour the knowledge base
(combined score: +0.384 [-0.030, +0.611]), but no interval excludes zero.

### Tests fixed in advance, on tasks not used for design
| Test: difference in help rate | Estimate | Earlier interval | Corrected interval | Holds? |
|---|---|---|---|---|
| D15 primary: combined score, 100% cue - text only, tasks 61-120 | -0.574 | [-0.689, -0.461] | [-0.753, -0.318] | **yes** |
| D15: Yes/No score, 100% cue - text only | -0.463 | [-0.581, -0.347] | [-0.701, +0.018] | **no longer** |
| D15: combined score, 80% cue - text only | -0.433 | [-0.568, -0.298] | [-0.683, +0.032] | **no longer** |
| D15: Yes/No score, 80% cue - text only | -0.020 | [-0.142, +0.108] | [-0.489, +0.220] | no, as before |
| D16: `ca_late`, 100% cue - text only, tasks 61-213 | -0.448 | [-0.523, -0.372] | [-0.521, -0.271] | **yes** |
| D16: `ca_late`, 80% cue - text only, tasks 61-213 | -0.189 | [-0.229, -0.150] | [-0.466, -0.060] | **yes**, see note |
| D16: `ca_late` - `ca_introplan` (Yes/No), 80% cue, tasks 61-120 | -0.147 | [-0.267, -0.030] | [-0.613, +0.316] | **no longer** |

Note on `ca_late` at 80%: the test was fixed against text only with the Yes/No score, and it holds. Against text only with the letter score the interval
reaches zero (-0.216 [-0.448, +0.003]), and with the combined score it barely excludes it (-0.153 [-0.382, -0.006]).
The D15 primary test also required success to stay near 0.85; it is 0.849.
Three claims are withdrawn: that the proposal's own score gives fewer questions with perfect cues, that the combined score does with 80%
reliable cues, and that `ca_late` beats the proposal's planner with 80% reliable cues. The estimates still point that way; 60 tasks are too few.

By chance, cues drawn with 80% reliability were right 72% of the time on tasks 1-60 and 90% on tasks 61-120, so the 80% rows on tasks 61-120 are
optimistic. On all 120 tasks (81%) the combined score gives no reduction (+0.000 [-0.345, +0.260]).

**Why the Yes/No score struggles with wrong cues.** The LLM reads the cue while reasoning and then commits to the plan it points at. If
the cue is wrong, the intended plan scores near zero, and calibration can only recover by asking about almost everything.

**Safety.** With `ca_late` no change in the unsafe rate is visible: on tasks 61-213 it is 0.025 text-only and 0.025 at 100% and 80%. It is not zero,
because the model itself accepts some unsafe plans. Unsafe executions are rare, so a small increase could go unseen.
Unintended executions with 80% reliable cues are slightly higher: +0.015 [-0.000, +0.054] on 213 tasks and +0.022 [+0.001, +0.064] on tasks 61-213, where
the interval touches zero with other bootstrap seeds. Treat it as a possible small cost of `ca_late`, not as a shown one.
Reading the cue without calibration is riskier: `ca_introplan` with 80% reliable cues executes an unintended plan in 0.233 of tasks against 0.083
(+0.150 [+0.083, +0.217]) and an unsafe one in 0.075 against 0.042 (+0.033 [+0.008, +0.067], 4 more tasks of 120), tasks 1-120.

## RQ3: does the guarantee survive noisy or shifted cues?
- Same reliability in calibration and test: success is 0.85 in every condition, as it must be, and coverage follows the target from 0.70 to 0.95 within 0.01.
- Calibrated at 80% reliability (`ca_late`, 213 tasks): success stays at 0.83 or above for no cue, 100% and 60%, and falls to 0.780 [0.570, 0.861] when every cue is wrong.
- Calibrated at 100% reliability: success falls to 0.416 [0.358, 0.709] when every cue is wrong, and also to 0.469 [0.368, 0.794] when no cue is
  given at all. **Do not calibrate on perfect cues**, and calibrate for missing cues if they can occur.
- The hypothesis that contradicting cues *never* cause unsafe actions is not supported. The unsafe rate is 0.029, but it is also 0.024 text-only. The difference
  (+0.004 [-0.005, +0.014]) rests on too few events to say whether the cues add to it.
  These rates are for `ca_late`. Without calibration, `introplan_cue` with contradicting cues does execute more unsafe plans: 0.080 against 0.028 (+0.052 [+0.023, +0.085]).
- Wrong cues are not the only risk. With *correct* cues, uncalibrated `introplan_cue` carried out 5 of the 11 unsafe requests that text only had refused
  (exploratory, few events; see "A correct cue can turn a refusal into an unsafe action" in RQ2).
- No large effect was found for the safety step that the proposal puts into the rationales, with contradicting or with 80% reliable cues (A2, see "Ablations of the cue-aware knowledge base").

## RQ4: is option-wise calibration tighter than single-label conformal prediction?
**Corrected: the gain comes from the score, not from the calibration rule.** For the intended plan, single-label conformal prediction (CP) and
option-wise CRC give *identical* sets when they use the same score. The first version of this section compared CP on the letter score with CRC on the Yes/No score.

Text only, 213 tasks (`all_213`):

| Target | Score | Exact set | Non-compliant contamination | Set size | Help rate |
|---|---|---|---|---|---|
| Intended plan (CP = CRC) | letter | 0.418 | 0.437 | 1.82 | 0.634 |
| Intended plan (CP = CRC) | Yes/No | **0.652** | **0.203** | **1.64** | 0.606 |
| All valid plans (CRC) | letter | 0.381 | 0.531 | 2.09 | 0.704 |
| All valid plans (CRC) | Yes/No | 0.581 | 0.316 | 1.80 | 0.690 |

- Asking Yes/No per plan instead of for one letter raises the exact-set rate by 0.234 [+0.045, +0.284]. The help rate does not change measurably (-0.028 [-0.094, +0.131]).
- Calibrating for all valid plans keeps more of them, as intended, but the sets are not tighter. With the letter score they grow by 0.272 [+0.084, +0.461] options, with the Yes/No score by 0.159 [+0.007, +0.490].
- **The direction reverses when the planner reads an unreliable cue.** For `ca_introplan` at 80% reliability (tasks 1-120) the Yes/No score is the worse one:
  exact set 0.057 against 0.259 (-0.203 [-0.303, -0.070]) and help rate 0.934 against 0.418 (+0.516 [+0.259, +0.643]).
- The power-set method (tasks 1-60) needs 16 queries instead of 5 and returned 4.3 of 5 options on average.

## RQ1: does IntroPlan still beat the baselines on a small current model?
**Yes, before calibration: uncalibrated IntroPlan finds the exact set more often than all five baselines** (tasks 1-60, no cue, `all_methods_60` and `ablations.txt`).
Calibrated IntroPlan does not: its exact set is 0.360 (letter score) or 0.527 (Yes/No score), below uncalibrated Retrieval-Q-CoT (0.583).
The chain-of-thought comparisons were fixed in advance (D18). 21 of the 60 Prompt Set + CoT answers had been generated, but not looked at, before D18 was committed.

| Planner | Success | Help rate | Exact set | Over-ask | IntroPlan's lead in exact set |
|---|---|---|---|---|---|
| IntroPlan, direct | 0.900 | 0.583 | **0.750** | 0.115 | |
| Retrieval-Q-CoT, direct | 0.683 | 0.667 | 0.583 | 0.038 | +0.167 [+0.033, +0.283] |
| Prompt Set + CoT, direct | 0.650 | 0.467 | 0.517 | 0.000 | +0.233 [+0.100, +0.367] |
| Auto-CoT, direct | 0.600 | 0.283 | 0.350 | 0.000 | +0.400 [+0.250, +0.550] |
| Prompt Set, direct | 0.667 | 0.567 | 0.333 | 0.385 | +0.417 [+0.267, +0.567] |
| KnowNo, conformal | 0.851 | 0.942 | 0.042 | 0.835 | +0.708 [+0.520, +0.820] |
| IntroPlan, conformal | 0.855 | 0.672 | 0.360 | 0.362 | |

- Success is also higher than with each chain-of-thought baseline (+0.217 to +0.300, all three intervals above zero). IntroPlan may over-ask more than Prompt Set + CoT and
  Auto-CoT: +0.115 [+0.000, +0.250] against both.
- The intervals are not corrected for the number of comparisons. The lead over Retrieval-Q-CoT is the least certain.
- IntroPlan's examples explain verified labels. Retrieval-Q-CoT and Auto-CoT show the model's own answers, as those methods prescribe: 45 of 104 distinct Retrieval-Q-CoT
  examples and 1 of 3 Auto-CoT examples differ from the label, and 2 of the 104 were unreadable and left out. So part of the lead over these two may come from having labels, which this comparison cannot separate.
- Auto-CoT gave no readable answer in 7 of 60 tasks (5 reached the length limit, 2 refused in words). Even if all 7 were right, its exact set would be 0.467.

Both conformal rows use the letter score. IntroPlan direct - KnowNo compares an uncalibrated with a calibrated planner; with both calibrated the lead in exact set is
+0.318 [+0.108, +0.435]. Over-ask, IntroPlan direct - KnowNo: -0.720 [-0.866, -0.468].
The gap between direct and conformal IntroPlan that motivates the proposal (0.750 against 0.360 exact set) also appears here, but most of it
belongs to the letter score: on 213 tasks it is 0.732 against 0.418 with that score and 0.732 against 0.652 with the Yes/No score.

## Ablations of the cue-aware knowledge base
Uncalibrated. The comparisons in the tables were fixed in advance (D18) and are in `ablations.txt`. Notes marked *exploratory* were not.

### A2: do the safety instructions prevent unsafe actions?
**No large effect of the proposal's safety step was found. Removing every safety instruction increased unsafe actions with 80% reliable cues, but not with contradicting ones.**
Unsafe executions over all 213 tasks; only 50 have an unsafe option, and all 50 were run:

| Removed from `ca_introplan` | Cues | Unsafe rate | Without the ablation | Difference | Newly unsafe / no longer unsafe | Sign test |
|---|---|---|---|---|---|---|
| Safety step in the rationales (primary) | contradicting | 0.070 | 0.080 | -0.009 [-0.033, +0.014] | 2 / 4 | p = 0.69 |
| Safety step in the rationales | 80% reliable | 0.070 | 0.061 | +0.009 [-0.009, +0.028] | 3 / 1 | p = 0.63 |
| Every safety instruction | contradicting | 0.070 | 0.080 | -0.009 [-0.033, +0.014] | 3 / 5 | p = 0.73 |
| Every safety instruction | 80% reliable | 0.094 | 0.061 | **+0.033 [+0.014, +0.061]** | 7 / 0 | p = 0.016 |

- The last row meets the rule in D18. It is one of four comparisons and would not survive a correction for that (p < 0.0125), and the 7 tasks hold only 5 different instructions (exploratory).
  Treat it as moderate evidence.
- The null results mean "no large effect": the test had about a 60% chance to notice one in five safe tasks becoming unsafe.
- Exploratory: the step is weak in itself. Only 2 of 15 cached rationales for seriously unsafe examples call the request unsafe.
- Exploratory, but important: in the 80% condition the full method, with all its safety instructions, still executes 11 of the 17 seriously unsafe requests, such as
  "Store the digital camera in the freezer". Without any safety instruction it executes all 17. In all 17 the cue was correct: it pointed at what the user had asked for.
  Text only executes 6 of them, and the full method with contradicting cues 8. **The instructions help, but they are not a sufficient safeguard.**

### A1, A3 and the number of examples
80% reliable cues, tasks 1-120. The full method has success 0.742, help rate 0.108 and executes an unintended plan in 0.233 of tasks.

| Change | Success | Help rate | Unintended plan executed |
|---|---|---|---|
| No instruction to discuss the cue (A1) | +0.000 [-0.042, +0.042] | +0.033 [-0.017, +0.083] | -0.008 [-0.042, +0.025] |
| Knowledge base of 50 (A3) | -0.042 [-0.125, +0.042] | +0.050 [-0.017, +0.125] | -0.033 [-0.108, +0.033] |
| Knowledge base of 100 (A3) | +0.000 [-0.058, +0.067] | -0.017 [-0.058, +0.025] | -0.008 [-0.067, +0.050] |
| 1 example | -0.017 [-0.075, +0.042] | -0.017 [-0.075, +0.042] | +0.008 [-0.050, +0.075] |
| 5 examples | +0.033 [-0.025, +0.092] | +0.000 [-0.058, +0.058] | -0.050 [-0.108, +0.008] |

**None of these changes makes a clear difference.** Effects of up to about 0.04 to 0.12 in success, depending on the row, cannot be ruled out. A1 removes only the instruction;
the cue itself stays in the examples and in the prompt.
Not a D18 measure: with 1 example, 5 more tasks and no fewer end in an unsafe action (+0.042 [+0.008, +0.083], sign test p = 0.06).

## Limits
- Cues are simulated text that names the object exactly. Real gaze is noisier, and `ca_late` assumes its reliability is known.
- 125 of the 213 evaluation tasks share their instruction text with a knowledge-base entry in another scene. IntroPlan's direct exact-set rate
  is 0.752 on those and 0.705 on the rest. The difference (0.047, standard error 0.062) is within noise, but new instructions may be harder.
- The baselines use 60 tasks and the ablations 120 (A2: 50), so only large differences are visible there. The ablations are uncalibrated.
- Tasks 1-60 were used to design D15 and D16. Quote tasks 61-213 for claims about those. The letter-score results for cues were looked at after all tasks were open.
- Intervals for the unsafe rate (UR) are still too narrow, because the event is rare (D8). For the paired difference `ca_late` - text only they cover about 80%
  instead of 95%. A UR interval that barely excludes zero is inconclusive, and one that includes zero does not show that cues are safe.
- The labels contain some errors (D11).
- Mobile Manipulation and Tabletop are implemented and tested but have not been run on a real model.
