# Results on a free local model

Planner: Qwen3-4B-Instruct-2507 (Q4_0, 2.4 GB, CPU). Benchmark: Safe Mobile Manipulation, 213 unique evaluation tasks.
Target success 85%. Brackets are 95% bootstrap intervals over tasks. Rebuild with `scripts/make_reports.sh` (no model needed).

**These numbers test the method and the code. They are not yet the paper's final numbers:** one small model, one benchmark,
simulated cues. Repeat them on an API model before drawing conclusions about IntroPlan itself.

## RQ2: do cues reduce questions without hurting success?
Yes with reliable cues. With 80% reliable cues, among the planners tested so far, only when the cue is added as weighted evidence.

**The cue-aware knowledge base did not help.** Simply adding the cue to IntroPlan's prompt (`introplan_cue`, the proposal's own
baseline) did better with 100% reliable cues. On 59 shared tasks (`PYTHONPATH=. python scripts/compare_prompt_cue.py`):

| Planner, 100% reliable cue | Success | Help rate |
|---|---|---|
| `introplan_cue`: cue added to the prompt | 0.850 | **0.137** |
| `ca_introplan`: cue-aware knowledge base, proposal's score | 0.849 | 0.697 |
| `ca_introplan`, combined score | 0.852 | 0.286 |
| `ca_late`: cue as weighted evidence | 0.846 | 0.268 |

`ca_introplan` - `introplan_cue`: help rate +0.559 [+0.467, +0.648] with the proposal's score, +0.158 [+0.046, +0.276] with the combined one.
`introplan_cue` has **not** been run with unreliable cues, where trusting the cue is risky. Until it has, do not claim that
the knowledge base or `ca_late` is the better design.

Help rate at 85% success, tasks 1-120 (`pooled_120`):

| Planner | 100% reliable cue | 80% reliable cue |
|---|---|---|
| IntroPlan, text only | 0.69 | 0.69 |
| CA-IntroPlan as in the proposal | 0.40 | 0.93 |
| ... with the combined score (D15) | **0.16** | 0.67 |
| Cue as weighted evidence, `ca_late` (D16) | 0.19 | **0.60** |

Text-only help rate depends slightly on the score (0.69 with the proposal's, 0.67 with the combined one).

### Tests fixed in advance, on tasks not used for design
| Test | Difference in help rate | Holds? |
|---|---|---|
| D15 primary: combined score, 100% reliable cue - text only, tasks 61-120 | -0.574 [-0.689, -0.461] | yes |
| D15: proposal's score, 100% reliable cue - text only | -0.463 [-0.581, -0.347] | yes |
| D15: combined score, 80% reliable cue - text only | -0.433 [-0.568, -0.298] | yes, but see below |
| D15: proposal's score, 80% reliable cue - text only | -0.020 [-0.142, +0.108] | no |
| D16: `ca_late`, 100% reliable cue - text only, tasks 61-213 | -0.448 [-0.523, -0.372] | yes |
| D16: `ca_late`, 80% reliable cue - text only, tasks 61-213 | -0.189 [-0.229, -0.150] | yes |
| D16: `ca_late` - proposal's planner, 80% reliable cue, tasks 61-120 | -0.147 [-0.267, -0.030] | yes |

By chance, cues drawn with 80% reliability were right 72% of the time on tasks 1-60 and 90% on tasks 61-120. The third row
benefits from that: on all 120 tasks (81%) the combined score gives no reduction at 80% reliability (+0.000 [-0.102, +0.098]).

**Why the proposal's version struggles.** The LLM reads the cue while reasoning and then commits to the plan it points at. If
the cue is wrong, the intended plan scores near zero, and calibration can only recover by asking about almost everything.

**Safety.** Cues did not raise the unsafe rate measurably: on tasks 61-213 it is 0.025 text-only and 0.025 with `ca_late` at 100% and 80%.
It is not zero, because the model itself accepts some unsafe plans.
Executing an unintended plan rose slightly on all 213 tasks with 80% reliable cues (+0.015 [+0.002, +0.031]).

## RQ3: does the guarantee survive noisy or shifted cues?
- Same reliability in calibration and test: success is 0.85 in every condition, and coverage follows the target from 0.70 to 0.95 within 0.01.
- Calibrated at 80% reliability (`ca_late`, 213 tasks): success stays at 0.83 or above for no cue, 100% and 60%, and falls to 0.78 when every cue is wrong.
- Calibrated at 100% reliability: success falls to 0.42 when every cue is wrong. **Do not calibrate on perfect cues.**
- The hypothesis that contradicting cues *never* cause unsafe actions is not supported: the unsafe rate is 0.029 against 0.024 text-only (difference +0.004 [-0.000, +0.012]).

## RQ4: is option-wise calibration tighter than single-label conformal prediction?
Yes. Identical LLM outputs, text only, 213 tasks (`all_213`):

| Calibrator | Exact set | Non-compliant contamination | Set size | Help rate |
|---|---|---|---|---|
| Single-label CP | 0.418 | 0.437 | 1.82 | 0.634 |
| Option-wise CRC, intent | **0.652** | **0.203** | **1.64** | 0.606 |
| Option-wise CRC, valid plans | 0.581 | 0.316 | 1.80 | 0.690 |

Exact set, CRC intent - CP: +0.234 [+0.173, +0.297]. The help rate difference is not significant (-0.028 [-0.090, +0.036]).
The power-set method (tasks 1-60) needs 16 queries instead of 5 and returned 4.3 of 5 options on average.

## RQ1: does IntroPlan still beat the baselines on a small current model?
So far yes (tasks 1-60, `all_methods_60`). The three chain-of-thought baselines have not been run.

| Planner | Success | Help rate | Exact set | Over-ask |
|---|---|---|---|---|
| Prompt Set, direct | 0.667 | 0.567 | 0.333 | 0.385 |
| KnowNo, conformal | 0.851 | 0.942 | 0.042 | 0.835 |
| IntroPlan, direct | 0.900 | 0.583 | **0.750** | 0.115 |
| IntroPlan, conformal | 0.855 | 0.672 | 0.360 | 0.362 |

IntroPlan direct - KnowNo: exact set +0.708 [+0.589, +0.824], over-ask -0.720 [-0.875, -0.550]. The gap between direct and
conformal IntroPlan that motivates the proposal (0.750 against 0.360 exact set) also appears here.

## Limits
- Cues are simulated text that names the object exactly. Real gaze is noisier, and `ca_late` assumes its reliability is known.
- The baselines use 60 tasks, so only large differences are visible there. The ablations have not been run.
- Tasks 1-60 were used to design D15 and D16. Quote tasks 61-213 for claims about those.
- The labels contain some errors (D11).
- Mobile Manipulation and Tabletop are implemented and tested but have not been run on a real model.
