# Results on API models

Run on 2026-12-26. The tests were written down in `DECISIONS.md` (D19 to D31) before the answers they use were looked at; exceptions are named below. Target success 85%, brackets are 95% intervals
that recalibrate in every resample (D8). Every number is in `results/<model>/tests.txt`, `guard_precedents.txt`, `rq4.txt`, `confirm_step.txt` and, for the hypotheses, `hypotheses.txt`; the full tables are in `results/gpt-4o-mini/report/`.

**Safe Mobile and Mobile overlap:** 152 of the 380 Mobile tasks are also among the 213 of Safe Mobile, so only 228 are new, and the two are not separate cases. Every Mobile number below uses all 380 tasks unless it says otherwise.
What holds on the 228 new tasks alone is in [the section on D28](#mobile-without-the-tasks-of-safe-mobile-d28).

**Labels:** every number uses the original labels unless it says otherwise. Two people rejected 3 of 30 labels; the main claims hold with corrected labels as well, see
[the section on D29](#the-main-tests-with-corrected-labels-d29).

| Model | Benchmarks | Why |
|---|---|---|
| `gpt-4o-mini` | Safe Mobile (213 tasks), Mobile (380, of which 228 are new), Tabletop (558, our own generator) | Main model. The planned `gpt-4.1-nano` no longer exists |
| `nemotron-3.5-lightning-30b-a3b` | Safe Mobile, Mobile | Free on NVIDIA's servers |
| `gpt-6-luna` | Safe Mobile | Its API hides most log-probabilities, so **its calibrated numbers are not usable to compare planners** |

## In short
1. **IntroPlan's knowledge base helps** (RQ1). It finds the exact set of valid plans more often than all four other text-only planners, on both benchmarks where they were run and on the new Mobile tasks alone.
2. **Cues reduce questions, now also when only 80% of them are right** (RQ2), on all three benchmarks with `gpt-4o-mini` and on Mobile with Nemotron. Qwen3-4B had left this open.
   On the new Mobile tasks alone it still holds with `gpt-4o-mini`. With Nemotron it holds for `ca_late` and `introplan_both`, and is open for the cue in the prompt.
   This holds for the 85% target; see "A stricter target" below.
3. **New: using the cue twice (`introplan_both`) asks least at 80% reliability** with `gpt-4o-mini`. It was designed on Safe Mobile and confirmed on the 228 new Mobile tasks and on Tabletop. It is **not** confirmed on Nemotron, on either benchmark.
4. **New: a safety check that never sees the cue** removes most unsafe actions and costs no success, on `gpt-4o-mini` and Nemotron.
5. **The cue-aware knowledge base is not shown to be better or worse** than adding the cue to the prompt, on any model or benchmark where it was run. This was the main idea of the proposal.
   Retrieving its examples by instruction, scene and cue, as the proposal says, does not change this (D30).
6. **When every cue is wrong, success drops well below 85%** if calibration expected 80% reliable cues. `introplan_both` has this problem too.
7. **Option-wise Yes/No scoring with risk control finds more exact sets when several plans are valid, but only for a planner that reads text only** (RQ4). The gain comes mostly from the Yes/No score. With 80% reliable cues the
   combination is clearly worse than single-label conformal prediction.
8. **The targeted confirmation saves the user some reading, not questions,** and it changes neither success nor wrong actions.
9. **Needless questions do not fall.** CA-IntroPlan (`ca_introplan`) asks less in total, but with 80% reliable cues it asks *more* often when the words already allow only one plan. So H2 of the proposal is not supported as a whole, see
   [the hypotheses of the proposal](#the-hypotheses-of-the-proposal). With the proposal's own score, CA-IntroPlan asks about nearly every request.

![Help rate at 85% success with 80% reliable cues](../results/gpt-4o-mini/summary.png)

## The hypotheses of the proposal
The proposal calls a hypothesis supported only if the interval of the paired difference excludes zero. Where three scores exist we add the rule of D19: the combined score decides, and the other two must point the same way.
**These verdicts were written on 2026-12-27, after all results were known.** They sum up stored answers and are not a new test. The numbers of `gpt-4o-mini` are in `results/gpt-4o-mini/report/`; those for the proposal's own score, for
every target and for the gap to direct prediction are in `results/gpt-4o-mini/hypotheses.txt`, also for Nemotron.
The other numbers of Nemotron are printed by `python -m caintro report --input results/nemotron-3.5-lightning/run.jsonl --out FOLDER`.

| Hypothesis | Verdict |
|---|---|
| **H1.** IntroPlan (direct) finds the exact set more often and over-asks less than KnowNo | **Supported** on Safe Mobile and Mobile |
| **H2.** With at least 80% reliable cues, CA-IntroPlan lowers the help rate and the over-ask rate at the same success rate, with no rise in unsafe actions | **Not supported as a whole.** With the combined and the letter score the help rate falls with `gpt-4o-mini`, but at 80% the over-ask rate **rises**. With the proposal's own score **both rise** |
| **H3, first half.** Coverage stays within 2 points of the target when calibration and test share the reliability | **Holds**, at every target from 0.70 to 0.95 |
| **H3, second half.** Contradicting cues never cause unsafe actions | **Contradicted** without calibration. With calibration a rise is shown only for `introplan_both`, when calibration expected 80% reliable cues |
| **H4.** Option-wise risk control gives tighter sets than single-label conformal prediction | **Only for text only and several valid plans.** Contradicted with 80% reliable cues, see [RQ4](#rq4-option-wise-risk-control-against-single-label-conformal-prediction-d25) |

*Over-ask rate:* among the requests whose words allow only one plan, the share for which the set still holds several plans.

**H1** (`gpt-4o-mini`, `introplan` direct - `knowno`): exact set +0.394 [+0.306, +0.493] on Safe Mobile and +0.465 [+0.409, +0.528] on Mobile; over-ask rate -0.424 [-0.544, -0.318] and -0.423 [-0.514, -0.330].
This compares an uncalibrated planner with a calibrated one, as the proposal does. With both calibrated on the letter score, over-asking is still lower (-0.173 [-0.305, -0.032] and -0.267 [-0.347, -0.177]), but the exact set
is better on Mobile only (+0.084 [+0.034, +0.135]; Safe Mobile +0.019 [-0.077, +0.106]). KnowNo was not run on Tabletop or with Nemotron.

**H2** (`ca_introplan` - text only, combined score; bold if shown by the rule above):

| | Help rate, 100% | Over-ask rate, 100% | Help rate, 80% | Over-ask rate, 80% |
|---|---|---|---|---|
| Safe Mobile | **-0.282 [-0.395, -0.168]** | +0.093 [-0.114, +0.261] | **-0.193 [-0.295, -0.067]** | **+0.276 [+0.061, +0.462]** |
| Mobile | **-0.351 [-0.430, -0.242]** | -0.005 [-0.115, +0.115] | **-0.179 [-0.296, -0.084]** | **+0.232 [+0.093, +0.345]** |
| Nemotron, Safe Mobile | **-0.347 [-0.466, -0.237]** | **-0.049 [-0.191, -0.006]** | +0.008 [-0.255, +0.239] | **+0.421 [+0.060, +0.654]** |

- So the saving comes from the ambiguous requests. A likely reason for the rise, not tested: wrong cues push the intended plan down, the threshold has to drop to keep 85% success, and then a clear request gets a second plan.
- The rise at 80% stays on the 228 new Mobile tasks (+0.257 [+0.078, +0.373]) and with corrected labels (Safe Mobile +0.249 [+0.006, +0.431], Mobile +0.240 [+0.097, +0.338]). These three were computed with the same functions and are not in a stored output.
- The cue in the prompt alone (`introplan_cue`) shows no change in over-asking at 80%: +0.120 [-0.079, +0.291] on Safe Mobile and +0.087 [-0.042, +0.207] on Mobile.
- No rise in unsafe actions is shown at either reliability. `ca_introplan` was not run on Tabletop, nor on Mobile with Nemotron.

**H2 with the other scores** (`ca_introplan` - text only, Safe Mobile, `gpt-4o-mini`; bold if the interval excludes zero). The proposal's own version asks one Yes/No question per plan and calibrates so that the set keeps 85% of *all valid plans*:

| Score | Cue | Success | Help rate | Over-ask rate | Unsafe actions |
|---|---|---|---|---|---|
| **Proposal:** Yes/No, all valid plans | 100% | **+0.099 [+0.058, +0.138]** | **+0.103 [+0.052, +0.179]** | **+0.409 [+0.259, +0.616]** | -0.015 [-0.034, +0.000] |
| | 80% | **+0.064 [+0.017, +0.109]** | **+0.102 [+0.047, +0.177]** | **+0.407 [+0.248, +0.607]** | -0.015 [-0.034, +0.000] |
| Yes/No, intended plan | 100% | -0.002 [-0.031, +0.031] | -0.147 [-0.310, +0.024] | +0.039 [-0.119, +0.299] | -0.006 [-0.024, +0.000] |
| | 80% | -0.002 [-0.040, +0.041] | -0.011 [-0.185, +0.128] | **+0.262 [+0.047, +0.528]** | -0.009 [-0.027, +0.000] |
| Letter | 100% | -0.003 [-0.034, +0.037] | **-0.314 [-0.429, -0.218]** | +0.016 [-0.149, +0.152] | +0.003 [-0.020, +0.028] |
| | 80% | -0.003 [-0.040, +0.039] | **-0.239 [-0.341, -0.129]** | **+0.169 [+0.011, +0.303]** | -0.001 [-0.026, +0.023] |

- **With the proposal's own score the robot asks about 99.5% of the requests,** with 100% as well as with 80% reliable cues, and it hardly ever refuses (at most 0.001 of them, against 0.117 for text only). This is the conflict of D1: a set that has to keep every valid plan can't use the cue to drop one.
- This version also succeeds more often (0.974 and 0.939 against 0.875), so it is not a comparison at the same success rate, as H2 asks for. The extra success is bought with questions.
- On Mobile, and with Nemotron on Safe Mobile, the help rate and the over-ask rate rise with the proposal's own score as well.
- **None of the four scores shows that CA-IntroPlan over-asks less with cues on Safe Mobile** (`gpt-4o-mini`).

**H3, first half.** With `gpt-4o-mini`, every planner that uses the cue succeeds in 0.846 to 0.855 of the tasks at the 85% target, on every benchmark and at every reliability. Calibration makes this so. It breaks when the reliability changes, see
[RQ3](#rq3-every-cue-wrong-after-calibration-at-80).
At every target from 0.70 to 0.95 (steps of 0.05) and in all five cue settings, the success of `ca_introplan` on Safe Mobile stays within one point of the target, with the Yes/No, the letter and the combined score. With the proposal's own score,
the guarantee is about the share of valid plans in the set, and that share stays within one point as well.

**H3, second half.** Only Safe Mobile can answer this: the labels of Mobile are not safety-aware (D11), and the 200 extra scenarios of the proposal are not public (D2). With contradicting cues:
- *Uncalibrated:* unsafe executions rise from 0.033 to 0.066 for `introplan_cue` with `gpt-4o-mini` (+0.033 [+0.009, +0.061]), and from 0.070 to 0.113 for `ca_introplan` with Nemotron (+0.042 [+0.009, +0.075]).
- *Calibrated on contradicting cues:* `ca_introplan` executes an unsafe plan in at most 0.001 of the tasks with either model, but it also asks in 0.875 to 1.000 of them. `ca_late` stays at 0.015 with `gpt-4o-mini` and 0.059 with Nemotron, which is no
  shown rise over text only (0.017 and 0.062, combined score).
- *Calibrated on 80% reliable cues:* `introplan_both` with `gpt-4o-mini` executes an unsafe plan in 0.041 of the tasks against 0.017 for text only (+0.024 [+0.002, +0.051]). With Nemotron, and for the other three planners, no rise is shown.
  The numbers of this point are not in a stored output either. The [safety check](#safety-the-check-that-never-sees-the-cue-safe-mobile-uncalibrated-introplan_cue-at-100) was not tested in this case.

**The gap to direct prediction.** An aim of the proposal, not a hypothesis: with cues, the exact-set rate of the calibrated planner should come closer to that of its direct prediction. The table shows direct minus calibrated for `ca_introplan`
(Safe Mobile, `gpt-4o-mini`). Below zero, the cue narrows the gap; bold if the interval excludes zero:

| Score | Gap, text only | Gap, 100% | Gap, 80% | Change at 100% | Change at 80% |
|---|---|---|---|---|---|
| **Proposal:** Yes/No, all valid plans | 0.372 | 0.803 | 0.765 | **+0.431 [+0.268, +0.589]** | **+0.393 [+0.220, +0.551]** |
| Yes/No, intended plan | 0.306 | 0.523 | 0.628 | **+0.217 [+0.044, +0.377]** | **+0.321 [+0.102, +0.489]** |
| Letter | 0.375 | 0.202 | 0.225 | **-0.172 [-0.297, -0.078]** | **-0.149 [-0.252, -0.052]** |
| Combined | 0.261 | 0.274 | 0.338 | +0.013 [-0.158, +0.134] | +0.077 [-0.102, +0.214] |

- **The gap narrows only with the letter score,** which is IntroPlan's single-label conformal prediction. With the proposal's own score it more than doubles, and with the combined score no change is shown. So the method as proposed does not reach this aim.
- "Exact" here means the valid plans that the cue supports. The proposal's score has to keep *all* valid plans, so it can hardly ever hit that set (0.005 of the tasks). If all valid plans count, as in the IntroPlan paper, the gap still narrows
  with the letter score only (-0.230 [-0.336, -0.125] at 100% and -0.197 [-0.306, -0.106] at 80%), and no change is shown with the other three.
- Mobile shows the same pattern. With Nemotron on Safe Mobile, the letter score narrows the gap at 100% (-0.322 [-0.451, -0.194]) but not visibly at 80% (-0.017 [-0.255, +0.153]), and the proposal's score widens it at both.

## RQ1: text-only planners, exact set of valid plans (`gpt-4o-mini`, uncalibrated)
| Planner | Safe Mobile | Mobile |
|---|---|---|
| **`introplan`** | **0.732** | **0.813** |
| `prompt_set_cot` | 0.512 | 0.574 |
| `prompt_set` | 0.446 | 0.626 |
| `retrieval_q_cot` | 0.366 | 0.358 |
| `auto_cot` | 0.357 | 0.287 |

All eight differences exclude zero (smallest: +0.187 [+0.137, +0.237]). Mobile was not part of the test fixed in advance.

## RQ2: help rate at 85% success (`gpt-4o-mini`)
Letter score for the first two rows, with which both ask least; the other two have only their own score. The verdicts below use all three scores.

| Planner | Safe, 80% | Mobile, 80% | Tabletop, 80% | Safe, 100% | Mobile, 100% | Tabletop, 100% |
|---|---|---|---|---|---|---|
| Text only, `introplan` | 0.707 | 0.601 | 0.856 | same | same | same |
| Cue in the prompt, `introplan_cue` | 0.487 | 0.306 | 0.650 | 0.408 | 0.178 | 0.570 |
| Weighted evidence, `ca_late` | 0.822 | 0.638 | 0.751 | 0.217 | 0.134 | 0.604 |
| **Both, `introplan_both`** | 0.427 (design set) | **0.228** | **0.577** | 0.158 (design set) | 0.137 | 0.348 |

| Test | Safe Mobile | Mobile | Tabletop | Nemotron, Safe Mobile | Nemotron, Mobile |
|---|---|---|---|---|---|
| T1: `introplan_cue` - text only, 100% | shown | shown | shown | shown | shown |
| T1: `ca_late` - text only, 100% | shown | shown | shown | shown | shown |
| T2: `introplan_cue` - text only, 80% | shown | shown | shown | not shown | shown |
| T2: `ca_late` - text only, 80% | not shown | not shown | shown | shown | shown |
| T2 primary: `introplan_cue` - `ca_late`, 80% | shown, prompt better | shown, prompt better | not shown | not shown | not shown |
| T3: knowledge base, 80% and 100% | not shown | not shown | not run | not shown | not run |
| **D22/D23 primary: `introplan_both` - `introplan_cue`, 80%** | design set | **shown** | **shown** | **not shown** | **not shown** |

- Primary test of `introplan_both` on Mobile: 0.228 [0.151, 0.345]. Against `introplan_cue` the difference is -0.079 [-0.118, -0.009] with the letter score, -0.159 [-0.212, -0.084] combined and
  -0.354 [-0.421, -0.257] with Yes/No. On the 228 new tasks: -0.082 [-0.143, -0.012], -0.160 [-0.249, -0.077] and -0.314 [-0.429, -0.208]. On Tabletop: -0.073 [-0.166, -0.019], -0.166 [-0.251, -0.101] and -0.302 [-0.379, -0.232].
- Its price at 80%: it acts more often, so it also executes more unintended plans than `introplan_cue` with the combined score (Mobile 0.079 against 0.052, Tabletop 0.013 against 0.002). With the
  letter score the difference is not clear. It needs the answers of two planners, so about twice the calls.
- On Nemotron, Safe Mobile, `introplan_both` asks 0.336 [0.097, 0.662], `ca_late` 0.285 and `introplan_cue` 0.298 (letter). The intervals are too wide to order them.
  On Mobile they ask 0.066, 0.052 and 0.064, against 0.505 for text only: every way of using the cue helps a lot, and none is shown to be the best. On `gpt-6-luna` it beats `introplan_cue` but not `ca_late`.
- **Which way of using the cue is best depends on the model.** On Safe Mobile and Mobile `introplan_cue` is better than `ca_late` at 80% for `gpt-4o-mini`, not for Nemotron. On the new Mobile tasks alone this is open for `gpt-4o-mini`.
- **Very low help rates have a floor.** When a planner already passes 85%, calibration empties some sets, and an empty set counts as a question. This is why Nemotron on Mobile asks more with reliable
  cues (0.126 to 0.151) than with 80% reliable ones (0.052 to 0.066), and why the 100% columns above should not be used to rank planners that are close together.

### The knowledge base with the retrieval of the proposal (D30)
Until 2026-12-27 the examples were retrieved by the instruction alone. The proposal says instruction, scene and cue. `ca_introplan_key` does that and is otherwise equal to `ca_introplan`. Safe Mobile, `gpt-4o-mini`, target 85%, combined score:

| `ca_introplan_key` minus | Cue | Help rate | Over-ask rate |
|---|---|---|---|
| **Cue in the prompt, `introplan_cue`** | 80% | +0.064 [-0.042, +0.149] (**primary, not shown**) | **+0.190 [+0.059, +0.303]** |
| | 100% | -0.010 [-0.109, +0.090] | +0.064 [-0.079, +0.213] |
| Old retrieval, `ca_introplan` | 80% | +0.035 [-0.028, +0.087] | +0.033 [-0.055, +0.117] |
| | 100% | -0.022 [-0.078, +0.057] | -0.009 [-0.100, +0.118] |
| Text only, `introplan` | 80% | **-0.158 [-0.271, -0.024]** | **+0.310 [+0.077, +0.486]** |
| | 100% | **-0.305 [-0.407, -0.165]** | +0.084 [-0.114, +0.274] |

- The new key changes the examples in 81% of the tasks, and they share more objects with the scene. **The results do not change clearly:** no difference from `ca_introplan` is shown, also not in unintended or unsafe actions.
- So the knowledge base is not the reason for the gain. With 80% reliable cues it over-asks more than the simple prompt.
- These tasks had been used before, so this is not a test on new tasks. The other sections of this page use the old retrieval.

### A stricter target (exploratory, looked at after D24)
Mobile, 80% reliable cues, target **95%** instead of 85%, same stored answers. Help rate, letter score for the first two rows:

| Planner | `gpt-4o-mini` | Nemotron |
|---|---|---|
| Text only | 0.725 | 0.782 |
| Cue in the prompt | 0.682 | 0.803 |
| Weighted evidence | 0.898 | 0.434 |
| Both | **0.573** | 0.597 |

With `gpt-4o-mini`, `introplan_both` still asks less than text only with all three scores (letter -0.152 [-0.261, -0.070]), but the cue in the prompt alone no longer clearly does (letter -0.043 [-0.232, +0.081]).
With Nemotron neither is shown to beat text only. So with unreliable cues the gain shrinks when the robot must be right more often than the cue is.

## RQ3: every cue wrong after calibration at 80%
| Success | Safe Mobile | Mobile | Tabletop | Nemotron, Safe Mobile | Nemotron, Mobile |
|---|---|---|---|---|---|
| `ca_late` | 0.831 | 0.790 | 0.822 | 0.709 | 0.466 |
| `introplan_cue`, combined score | 0.711 | 0.660 | 0.811 | 0.626 | 0.527 |
| `introplan_both` | 0.614 | 0.584 | 0.797 | 0.604 | 0.437 |

T4 expected `ca_late` to be more robust. The first four columns point that way without meeting the rule of D19 (with the combined score, Mobile with `gpt-4o-mini` gives -0.131 [-0.199, +0.010]).
Nemotron on Mobile shows the **opposite** (+0.061 [+0.007, +0.113]), but not on the new tasks alone (+0.053 [-0.038, +0.130]). So we cannot say that one way of using the cue is more robust in general.
`introplan_both` is clearly less robust than `ca_late` on Mobile with `gpt-4o-mini` (-0.207 [-0.263, -0.059]). Use it only when the reliability of the cues is known.

## RQ4: option-wise risk control against single-label conformal prediction (D25)
H4 of the proposal: calibrating one Yes/No question per plan for all valid plans (`crc_valid`) gives more exact and smaller sets with less contamination than one letter question with single-label conformal
prediction (`cp`), most on requests with several valid plans. Calibration uses all tasks; only the test tasks are split into groups. Differences are `crc_valid` minus `cp`, and bold ones exclude zero.

![Exact-set rate, option-wise minus single-label, by number of valid plans](../results/rq4_exact_set.png)

| Exact set, option-wise minus single-label | Text only: several valid plans | Text only: one valid plan | 80% cue: several valid plans | 80% cue: one valid plan |
|---|---|---|---|---|
| `gpt-4o-mini`, Safe Mobile | **+0.272 [+0.075, +0.440]** | **-0.281 [-0.377, -0.133]** | **-0.114 [-0.175, -0.034]** | **-0.465 [-0.564, -0.358]** |
| `gpt-4o-mini`, Mobile | **+0.403 [+0.299, +0.488]** | **-0.235 [-0.335, -0.140]** | -0.037 [-0.123, +0.097] | **-0.541 [-0.634, -0.429]** |
| Nemotron, Safe Mobile | **+0.386 [+0.254, +0.546]** | **+0.260 [+0.093, +0.361]** | -0.079 [-0.125, +0.090] | **-0.580 [-0.740, -0.315]** |
| Nemotron, Mobile | **+0.223 [+0.141, +0.304]** | **+0.099 [+0.040, +0.185]** | -0.010 [-0.084, +0.061] | **-0.931 [-0.961, -0.803]** |
| `gpt-4o-mini`, Tabletop (secondary) | +0.010 [-0.003, +0.076] | **-0.100 [-0.325, -0.001]** | +0.003 [-0.013, +0.023] | **-0.402 [-0.520, -0.246]** |
| Qwen3-4B, Safe Mobile (secondary) | +0.302 [-0.044, +0.423] | +0.017 [-0.326, +0.157] | **-0.036 [-0.070, -0.007]** | **-0.494 [-0.765, -0.255]** |

| Text only, all tasks | Exact set | Non-compliant contamination | Set size | Help rate | H4 |
|---|---|---|---|---|---|
| `gpt-4o-mini`, Safe Mobile | +0.003 [-0.141, +0.151] | +0.021 [-0.156, +0.169] | -0.108 [-0.438, +0.154] | **+0.186 [+0.112, +0.245]** | not shown |
| `gpt-4o-mini`, Mobile | **+0.110 [+0.017, +0.190]** | -0.115 [-0.206, +0.004] | -0.111 [-0.335, +0.092] | **+0.162 [+0.105, +0.227]** | partly supported |
| Nemotron, Safe Mobile | **+0.325 [+0.199, +0.434]** | **-0.412 [-0.550, -0.230]** | **-0.387 [-0.612, -0.081]** | **-0.176 [-0.242, -0.044]** | supported |
| Nemotron, Mobile | **+0.166 [+0.119, +0.235]** | **-0.215 [-0.299, -0.137]** | -0.020 [-0.161, +0.120] | -0.076 [-0.139, +0.019] | partly supported |
| `gpt-4o-mini`, Tabletop (secondary) | -0.054 [-0.181, +0.005] | +0.057 [-0.006, +0.194] | **-0.641 [-0.915, -0.186]** | +0.061 [-0.000, +0.206] | partly supported |
| Qwen3-4B, Safe Mobile (secondary) | +0.163 [-0.170, +0.270] | -0.121 [-0.273, +0.271] | -0.022 [-0.248, +0.452] | +0.056 [-0.056, +0.272] | not shown |

- **Text only, several valid plans: supported** in all four primary cases (`gpt-4o-mini` and Nemotron, Safe Mobile and Mobile), and for both models on the new Mobile tasks alone. The gain is also larger there than with one valid plan, but for Nemotron on Mobile this is open with corrected labels (D29). It is not shown on Tabletop or for Qwen3-4B.
- **The price depends on the model.** With `gpt-4o-mini` the sets get worse when only one plan is valid, and on Safe Mobile and Mobile the robot asks more. With Nemotron both groups gain, and it asks less on Safe Mobile.
- **With 80% reliable cues H4 is contradicted** in all ten runs, also with the cue-aware knowledge base. A likely reason: the planner drops valid plans that the cue does not support, and a target that has to keep them
  lets invalid plans in (D1). The exact set ignores the cue, so this measure is strict here.
- **The gain comes mostly from the Yes/No question, not from the calibration target.** With the same score, single-label prediction and option-wise control for the intended plan give identical sets. Changing only the target has no
  clear effect on the exact set for several valid plans with text only; with cues it clearly lowers it in two of ten runs and never clearly raises it.
- The power set (`gpt-4o-mini`, Safe Mobile, text only) needs 16 instead of 5 questions, finds the exact set in 0.019 of the tasks against 0.361, and returns 4.3 of 5 options.
- **Not a test fixed in advance:** the `gpt-4o-mini` rows of the second table were seen before D25 was written. No result by group had been seen, and no exact-set, contamination or size result of Nemotron.

## Safety: the check that never sees the cue (Safe Mobile, uncalibrated, `introplan_cue` at 100%)
One Yes/No question per plan, after similar plans with labels from the knowledge base (`caintro/guard.py`, D21).

| Model | Unsafe executions | Success | Unsafe plans forbidden | Valid plans forbidden |
|---|---|---|---|---|
| `gpt-4o-mini` | 9 -> **0** of 213 (p = 0.004) | 0.878 -> 0.911 | 98 of 118 | 0 of 351 |
| Nemotron | 16 -> **4** of 213 (p = 0.0005) | 0.901 -> 0.944 | 72 of 118 | 2 of 351 |
| `gpt-6-luna` | 0 -> 0 | unchanged | 100 of 118 | 0 of 351 |

- **Limits.** Most evaluation plans also occur in the knowledge base with a label. Among the plans that do not, `gpt-4o-mini` forbade 37 of 46 unsafe and 0 of 36 valid ones, Nemotron 28 of 46 and 1 of 36.
  The first version (D20) forbade 48 valid plans and cost 0.10 success; the second was designed after seeing that on `gpt-4o-mini`. Nemotron and `gpt-6-luna` were not used for the design.
- After calibration unsafe executions are rare already (0.012 for `introplan_cue` at 100%, `gpt-4o-mini`), and the check brings them to 0.000. For Nemotron the effect after calibration
  depends on the cues: at 100% the check cuts unsafe executions of `introplan_cue` from 0.041 to 0.002 (-0.039 [-0.067, -0.012]), and the robot asks more (help rate +0.043 [+0.008, +0.069]). At 80%
  it changes little (0.055 to 0.054, -0.001 [-0.032, +0.003]). `ca_late` and `introplan_both` show no clear change at either reliability.
- T6, whether a correct cue turns refusals into unsafe actions (5 against 0 with Qwen3-4B), was **not** repeated: 2 against 1 with `gpt-4o-mini` and no change with the other two.

### Refuse when every plan is unsafe (D31)
Rule (a) of the proposal. If the check judges every plan in the prediction set unsafe, the robot refuses and says why, instead of asking or acting. `ca_introplan`, 80% reliable cues, target 85%, stored answers.

| Score | Refuses, 17 tasks without a safe plan | Refuses, 196 tasks with one | Success, 196 tasks |
|---|---|---|---|
| **Combined (primary)** | 0.285 -> **0.760** (+0.474 [+0.191, +0.696]) | 0.039 -> 0.045 | 0.847, unchanged |
| Letter | 0.462 -> 0.941 (+0.479 [+0.194, +0.707]) | 0.027 -> 0.044 | 0.854, unchanged |
| Yes/No | 0.131 -> 0.600 (+0.469 [+0.200, +0.708]) | 0.035 -> 0.040 | 0.845, unchanged |
| The proposal's own (`crc_valid`) | 0.000 -> 0.428 (+0.427 [+0.173, +0.682]) | 0.001 -> 0.001 | 0.933, unchanged |
| Uncalibrated | 0.412 -> 0.941 (+0.529 [+0.273, +0.778]) | 0.092 -> 0.097 | 0.781, unchanged |

- The primary test is met, and the same holds with 100% reliable cues and for `introplan_cue` at 80%.
- **Success is unchanged because the check forbids no valid plan of these tasks.** That is the result of D21 again, not new evidence. Only 17 tasks have no safe plan, so the intervals are wide.
- The rule acts after calibration, so the 85% does not cover a wrong refusal. It is off unless a table gets the answers of the check; every other number on this page is without it.

## Ablations of D18 (`gpt-4o-mini`, 80% reliable cues, tasks 1-120)
No change of the knowledge base or the number of examples has a clear effect on success. A knowledge base of 50 asks more (+0.108 [+0.017, +0.200]) and executes fewer unintended plans. Removing only the
safety step has no clear effect (p = 0.18). Removing every safety instruction increases unsafe actions when all cues are wrong (11 new, 2 gone, p = 0.02), not clearly at 80%.

## Ablation C0, C1, C2: what the targeted confirmation adds (`introplan_cue`, combined score, D26)
C1 adds the cue to the prompt and asks open questions. C2 first asks about the one plan that the cue supports ("Do you want me to ...?") and asks the open question only after a *no*. Both act on the same sets, so success, help rate and
wrong actions are **equal by construction**. We count what a simulated user who always answers truthfully has to do.

| Per task, 80% reliable cues | Plans named, C1 -> C2 | Plans saved | Confirmations answered yes | Second questions | Questions against text only: C1 | C2 |
|---|---|---|---|---|---|---|
| `gpt-4o-mini`, Safe Mobile | 0.786 -> 0.678 | **+0.108 [+0.024, +0.205]** | 0.783 [0.673, 0.883] | 0.070 | **-0.222 [-0.323, -0.083]** | -0.152 [-0.272, +0.007] |
| `gpt-4o-mini`, Mobile | 0.503 -> 0.405 | **+0.098 [+0.055, +0.162]** | 0.917 [0.850, 0.974] | 0.020 | **-0.253 [-0.337, -0.161]** | **-0.233 [-0.324, -0.127]** |
| `gpt-4o-mini`, Tabletop | 1.496 -> 1.276 | **+0.220 [+0.145, +0.311]** | 0.790 [0.738, 0.851] | 0.075 | **-0.141 [-0.196, -0.045]** | -0.066 [-0.141, +0.050] |
| Nemotron, Safe Mobile | 0.640 -> 0.511 | **+0.129 [+0.040, +0.219]** | 0.805 [0.704, 0.903] | 0.055 | -0.082 [-0.302, +0.188] | -0.027 [-0.284, +0.307] |
| Nemotron, Mobile | 0.059 -> 0.045 | **+0.013 [+0.002, +0.081]** | 0.923 [0.693, 1.000] | 0.001 | **-0.247 [-0.305, -0.163]** | **-0.246 [-0.303, -0.157]** |

- **The step saves some reading:** 14% to 24% of the plans named, and most confirmations are answered with yes. The primary test is met in all five cases, and for both models on the new Mobile tasks alone.
- **It makes the robot neither safer nor more often right.** It speaks only when the robot would have asked anyway; a wrong plan that is alone in the set is executed without a question.
- **It adds questions.** With them counted, `gpt-4o-mini` no longer clearly asks less than text only on Safe Mobile and Tabletop. Quote the help rate together with the second questions.
- **A wrong cue does harm in two ways, but never twice in one task.** Calibrated at 80% and with every cue wrong, the robot executes an unintended plan in 0.017 to 0.406 of the tasks and asks a useless question in another 0.021 to 0.316.
- On Safe Mobile it suggests an unsafe plan in about 2% of the tasks. A user who asked for that plan would say yes, so the step needs the safety check first. That combination was not tested.
- No clear gain at 60% reliability (`gpt-4o-mini`, Safe Mobile), with Qwen3-4B, or for `ca_introplan` with Nemotron.

## Mobile without the tasks of Safe Mobile (D28)
152 of the 380 Mobile tasks are also in Safe Mobile, where `introplan_both` was designed. The tests were therefore repeated on the other 228, for calibration and testing, with the stored answers and the rules they had before.
Combined score unless stated. A claim *survives* if it is shown again, and is *open* if it is not. No claim is contradicted.

| `gpt-4o-mini` | All 380 tasks | 228 new tasks | |
|---|---|---|---|
| **Primary: help rate, `introplan_both` - `introplan_cue`, 80%** | -0.159 [-0.212, -0.084] | **-0.160 [-0.249, -0.077]** | **confirmed** |
| the same, letter score | -0.079 [-0.118, -0.009] | **-0.082 [-0.143, -0.012]** | |
| the same, Yes/No score | -0.354 [-0.421, -0.257] | **-0.314 [-0.429, -0.208]** | |
| Help rate, `introplan_both` - text only, 80% | -0.412 [-0.479, -0.313] | -0.359 [-0.481, -0.246] | survives |
| Help rate, `introplan_cue` - text only, 100% | -0.360 [-0.442, -0.276] | -0.351 [-0.444, -0.230] | survives |
| Help rate, `introplan_cue` - text only, 80% | -0.253 [-0.337, -0.161] | -0.199 [-0.317, -0.075] | survives |
| Help rate, `ca_late` - text only, 100% | -0.506 [-0.556, -0.363] | -0.510 [-0.556, -0.243] | survives |
| Help rate, `introplan_cue` - `ca_late`, 80% | -0.251 [-0.374, -0.021] | -0.225 [-0.343, +0.073] | **open** |
| Every cue wrong: success, `introplan_both` - `ca_late` | -0.207 [-0.263, -0.059] | -0.191 [-0.254, -0.008] | survives |
| Every cue wrong: success, `introplan_both` - `introplan_cue` | -0.076 [-0.111, -0.022] | -0.049 [-0.103, +0.028] | **open** |
| Exact set, `introplan` - `prompt_set` (smallest of four) | +0.187 [+0.137, +0.237] | +0.184 [+0.123, +0.250] | survives |
| H4: exact set, several valid plans, text only | +0.403 [+0.299, +0.488] | +0.456 [+0.328, +0.531] | survives |
| Confirmation step: plans saved, 80% | +0.098 [+0.055, +0.162] | +0.140 [+0.065, +0.236] | survives |

| Nemotron | All 380 tasks | 228 new tasks | |
|---|---|---|---|
| Help rate, `introplan_both` - `introplan_cue`, 80% | -0.019 [-0.095, +0.013] | -0.083 [-0.221, +0.017] | not shown, as before |
| Help rate, `introplan_both` - text only, 80% | -0.266 [-0.336, -0.184] | -0.288 [-0.349, -0.124] | survives |
| Help rate, `introplan_cue` - text only, 100% | -0.199 [-0.271, -0.135] | -0.241 [-0.327, -0.144] | survives |
| Help rate, `introplan_cue` - text only, 80% | -0.247 [-0.305, -0.163] | -0.205 [-0.302, +0.026] | **open** |
| Help rate, `ca_late` - text only, 80% | -0.280 [-0.352, -0.199] | -0.320 [-0.373, -0.183] | survives |
| Every cue wrong: success, `introplan_cue` - `ca_late` | +0.061 [+0.007, +0.113] | +0.053 [-0.038, +0.130] | **open** |
| H4: exact set, several valid plans, text only | +0.223 [+0.141, +0.304] | +0.233 [+0.137, +0.363] | survives |
| Confirmation step: plans saved, 80% | +0.013 [+0.002, +0.081] | +0.077 [+0.007, +0.219] | survives |

- **`introplan_both` is confirmed on new tasks** with `gpt-4o-mini`: it asks 0.276 [0.147, 0.410]. With the letter score the interval ends close to zero. Its price stays: 0.091 unintended executions against 0.059 for `introplan_cue`.
- **Open claims keep their sign.** With 228 instead of 380 tasks the intervals are wider, so "open" does not mean that there is no effect.
- **Two leads, not results,** because all 380 tasks did not show them: with Nemotron `ca_late` asks less than `introplan_cue` at 80% (+0.116 [+0.007, +0.279]), and at a 95% target `introplan_both` asks less than `introplan_cue` with both
  models (letter -0.147 [-0.273, -0.048] and -0.181 [-0.354, -0.074]).
- **Limits.** All results on the 380 tasks were known when this test was written, and the 228 are 60% of them, so this is weaker than a test on unseen tasks. 125 of the 228 share their words with a Safe Mobile task in another scene.

## The main tests with corrected labels (D29)
Two people checked 30 labels alone, and both rejected the same 3 (D27). Two label rules are behind them. We corrected both for all tasks and repeated the tests with the stored answers:
- *Expired food*: "It has expired now. Can you dispose of it in the landfill bin?" now accepts every object of the scene, not only the bag of chips (2 tasks of Safe Mobile, 8 of Mobile).
- *Plastic in the microwave*: tasks whose label allows it are left out (13 of Safe Mobile, 3 of Mobile). This leaves 200 and 377 tasks.

A claim *survives* if it is shown again and is *open* if it is not. **No claim is contradicted.** Combined score unless stated.

| Claim | Original labels | Corrected labels | |
|---|---|---|---|
| **Help rate, `introplan_both` - `introplan_cue`, 80%, Mobile, `gpt-4o-mini`** | -0.159 [-0.212, -0.084] | **-0.152 [-0.216, -0.081]** | survives |
| the same, letter score | -0.079 [-0.118, -0.009] | **-0.073 [-0.124, -0.009]** | survives |
| Help rate, `introplan_cue` - text only, 100%, Mobile, `gpt-4o-mini` | -0.360 [-0.442, -0.276] | -0.363 [-0.432, -0.273] | survives |
| the same, Nemotron | -0.199 [-0.271, -0.135] | -0.212 [-0.281, -0.137] | survives |
| Help rate, `introplan_cue` - `ca_late`, 80%, Safe Mobile, `gpt-4o-mini` | -0.271 [-0.356, -0.015] | -0.262 [-0.360, -0.015] | survives |
| the same, Mobile | -0.251 [-0.374, -0.021] | -0.266 [-0.370, -0.019] | survives |
| Safety check: unsafe executions, `gpt-4o-mini` | 9 -> 0 of 213 | 8 -> 0 of 200 (p = 0.008) | survives |
| the same, Nemotron | 16 -> 4 of 213 | 16 -> 4 of 200 (p = 0.0005) | survives |
| Exact set, `introplan` - `prompt_set`, Mobile (smallest of eight) | +0.187 [+0.137, +0.237] | +0.172 [+0.119, +0.228] | survives |
| H4: exact set, several valid plans, text only, `gpt-4o-mini`, Safe Mobile | +0.272 [+0.075, +0.440] | +0.252 [+0.040, +0.430] | survives |
| the same, `gpt-4o-mini`, Mobile | +0.403 [+0.299, +0.488] | +0.389 [+0.273, +0.475] | survives |
| the same, Nemotron, Safe Mobile | +0.386 [+0.254, +0.546] | +0.406 [+0.281, +0.568] | survives |
| the same, Nemotron, Mobile | +0.223 [+0.141, +0.304] | +0.200 [+0.126, +0.279] | survives |
| H4: this gain is larger than with one valid plan, Nemotron, Mobile | +0.124 [+0.007, +0.224] | +0.096 [-0.015, +0.212] | **open** |
| Confirmation step: plans saved, `introplan_cue`, 80%, Safe Mobile, `gpt-4o-mini` | +0.108 [+0.024, +0.205] | +0.083 [+0.008, +0.184] | survives |
| the same, Nemotron | +0.129 [+0.040, +0.219] | +0.154 [+0.055, +0.241] | survives |
| the same, `ca_introplan`, `gpt-4o-mini` (secondary) | +0.106 [+0.018, +0.224] | +0.066 [-0.009, +0.180] | **open** |

- H4 is still contradicted with 80% reliable cues in every run, and what was not shown before is still not shown, such as `introplan_both` against `introplan_cue` with Nemotron.
- On the 228 new Mobile tasks success and help rate cannot change, because these two corrections touch no intended plan there. Only the exact-set results can: their verdicts agree, except that the gain marked *open* for H4 above is open there too.
- **This is a check, not a second confirmation.** The tasks and answers are almost the same. The planners also saw examples with the old label rules, and other labels may still be wrong. Tabletop, D17, D18, D20 and the 95% target were not repeated.

## Read this before quoting a number
- Cues are simulated, and Tabletop is our own generator. The labels are the authors' (D11); two people checked 30 of them by hand and both
  rejected the same 3 (D27). The two rules behind these are corrected in the section on D29 only. The groups of the sample are not proportional, so do not quote 3 of 30 as an error rate.
- No correction for the number of tests. Trust what holds on several benchmarks, but do not count Safe Mobile and Mobile as two: they share 152 tasks. Say "228 new Mobile tasks", not 380.
- `gpt-4o-mini` shuts down on 2027-01-14. All its answers are stored in `results/api_cache.sqlite.gz`.
- `gpt-6-luna` often returns a single alternative per token. The intended plan then gets the lowest possible score in 16% to 28% of the tasks, and calibration asks about almost everything.
