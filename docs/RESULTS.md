# Results on a free local model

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
**With 100% reliable cues, yes. With 80% reliable cues, the size of the gain and the best planner are open.**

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

### Cue-aware knowledge base against the cue in the prompt, 100% reliable cues
59 shared tasks, `PYTHONPATH=. python scripts/compare_prompt_cue.py r1.0`. `introplan_cue` only adds the cue to IntroPlan's prompt.
The uncalibrated predictions depend on no score and no threshold, so they come first:

| Uncalibrated | Success | Help rate | Unintended plan executed |
|---|---|---|---|
| `introplan_cue` | 0.932 | 0.034 | 0.068 |
| `ca_introplan` | 0.847 | 0.153 | 0.119 |
| Difference | +0.085 [+0.017, +0.169] | -0.119 [-0.203, -0.051] | -0.051 [-0.119, +0.000] |

So the simple prompt does better: more success and fewer questions. After calibration the size of the gap is mostly an effect of the score and its threshold:

| Help rate at 85% success | `introplan_cue` | `ca_introplan` | Difference |
|---|---|---|---|
| Letter score | 0.123 | 0.159 | -0.036 [-0.297, +0.056] |
| Combined score | 0.127 | 0.286 | -0.158 [-0.555, +0.041] |
| Yes/No score (proposal) | 0.137 | 0.697 | -0.559 [-0.785, -0.005] |

Only the last interval excludes zero, and only just. `ca_late` is at 0.268 on these tasks and is not separated from `introplan_cue` with any score.
Unreliable cues for `introplan_cue` are the subject of Task A (D17), which is running. Until it is done, do not claim that any of the three designs is best.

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
So far yes (tasks 1-60, `all_methods_60`). The three chain-of-thought baselines have not been run.

| Planner | Success | Help rate | Exact set | Over-ask |
|---|---|---|---|---|
| Prompt Set, direct | 0.667 | 0.567 | 0.333 | 0.385 |
| KnowNo, conformal | 0.851 | 0.942 | 0.042 | 0.835 |
| IntroPlan, direct | 0.900 | 0.583 | **0.750** | 0.115 |
| IntroPlan, conformal | 0.855 | 0.672 | 0.360 | 0.362 |

Both conformal rows use the letter score. IntroPlan direct - KnowNo: exact set +0.708 [+0.520, +0.820], over-ask -0.720 [-0.866, -0.468].
The gap between direct and conformal IntroPlan that motivates the proposal (0.750 against 0.360 exact set) also appears here, but most of it
belongs to the letter score: on 213 tasks it is 0.732 against 0.418 with that score and 0.732 against 0.652 with the Yes/No score.

## Limits
- Cues are simulated text that names the object exactly. Real gaze is noisier, and `ca_late` assumes its reliability is known.
- 125 of the 213 evaluation tasks share their instruction text with a knowledge-base entry in another scene. IntroPlan's direct exact-set rate
  is 0.752 on those and 0.705 on the rest. The difference (0.047, standard error 0.062) is within noise, but new instructions may be harder.
- The baselines use 60 tasks, so only large differences are visible there. The ablations have not been run.
- Tasks 1-60 were used to design D15 and D16. Quote tasks 61-213 for claims about those. The letter-score results for cues were looked at after all tasks were open.
- Intervals for the unsafe rate (UR) are still too narrow, because the event is rare (D8). For the paired difference `ca_late` - text only they cover about 80%
  instead of 95%. A UR interval that barely excludes zero is inconclusive, and one that includes zero does not show that cues are safe.
- The labels contain some errors (D11).
- Mobile Manipulation and Tabletop are implemented and tested but have not been run on a real model.
