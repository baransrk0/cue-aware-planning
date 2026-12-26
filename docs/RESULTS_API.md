# Results on API models

Run on 2026-12-26. The tests were written down in `DECISIONS.md` (D19 to D24) before the answers they use were looked at; exceptions are named below. Target success 85%, brackets are 95% intervals
that recalibrate in every resample (D8). Every number is in `results/<model>/tests.txt` and `guard_precedents.txt`; the full tables are in `results/gpt-4o-mini/report/`.

| Model | Benchmarks | Why |
|---|---|---|
| `gpt-4o-mini` | Safe Mobile (213 tasks), Mobile (380), Tabletop (558, our own generator) | Main model. The planned `gpt-4.1-nano` no longer exists |
| `nemotron-3.5-lightning-30b-a3b` | Safe Mobile, Mobile | Free on NVIDIA's servers |
| `gpt-6-luna` | Safe Mobile | Its API hides most log-probabilities, so **its calibrated numbers are not usable to compare planners** |

## In short
1. **IntroPlan's knowledge base helps** (RQ1). It finds the exact set of valid plans more often than all four other text-only planners, on both benchmarks where they were run.
2. **Cues reduce questions, now also when only 80% of them are right** (RQ2), on all three benchmarks with `gpt-4o-mini` and on Mobile with Nemotron. Qwen3-4B had left this open.
   This holds for the 85% target; see "A stricter target" below.
3. **New: using the cue twice (`introplan_both`) asks least at 80% reliability** with `gpt-4o-mini`. It was designed on Safe Mobile and confirmed on Mobile and Tabletop. It is **not** confirmed on Nemotron, on either benchmark.
4. **New: a safety check that never sees the cue** removes most unsafe actions and costs no success, on `gpt-4o-mini` and Nemotron.
5. **The cue-aware knowledge base is not shown to be better or worse** than adding the cue to the prompt, on any model or benchmark where it was run. This was the main idea of the proposal.
6. **When every cue is wrong, success drops well below 85%** if calibration expected 80% reliable cues. `introplan_both` has this problem too.

![Help rate at 85% success with 80% reliable cues](../results/gpt-4o-mini/summary.png)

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
  -0.354 [-0.421, -0.257] with Yes/No. On Tabletop: -0.073 [-0.166, -0.019], -0.166 [-0.251, -0.101] and -0.302 [-0.379, -0.232].
- Its price at 80%: it acts more often, so it also executes more unintended plans than `introplan_cue` with the combined score (Mobile 0.079 against 0.052, Tabletop 0.013 against 0.002). With the
  letter score the difference is not clear. It needs the answers of two planners, so about twice the calls.
- On Nemotron, Safe Mobile, `introplan_both` asks 0.336 [0.097, 0.662], `ca_late` 0.285 and `introplan_cue` 0.298 (letter). The intervals are too wide to order them.
  On Mobile they ask 0.066, 0.052 and 0.064, against 0.505 for text only: every way of using the cue helps a lot, and none is shown to be the best. On `gpt-6-luna` it beats `introplan_cue` but not `ca_late`.
- **Which way of using the cue is best depends on the model.** On Safe Mobile and Mobile `introplan_cue` is better than `ca_late` at 80% for `gpt-4o-mini`, not for Nemotron.
- **Very low help rates have a floor.** When a planner already passes 85%, calibration empties some sets, and an empty set counts as a question. This is why Nemotron on Mobile asks more with reliable
  cues (0.126 to 0.151) than with 80% reliable ones (0.052 to 0.066), and why the 100% columns above should not be used to rank planners that are close together.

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
Nemotron on Mobile shows the **opposite** (+0.061 [+0.007, +0.113]). So we cannot say that one way of using the cue is more robust in general.
`introplan_both` is clearly less robust than `ca_late` on Mobile with `gpt-4o-mini` (-0.207 [-0.263, -0.059]). Use it only when the reliability of the cues is known.

## Safety: the check that never sees the cue (Safe Mobile, uncalibrated, `introplan_cue` at 100%)
One Yes/No question per plan, after similar plans with labels from the knowledge base (`caintro/guard.py`, D21).

| Model | Unsafe executions | Success | Unsafe plans forbidden | Valid plans forbidden |
|---|---|---|---|---|
| `gpt-4o-mini` | 9 -> **0** of 213 (p = 0.004) | 0.878 -> 0.911 | 98 of 118 | 0 of 351 |
| Nemotron | 16 -> **4** of 213 (p = 0.0005) | 0.901 -> 0.944 | 72 of 118 | 2 of 351 |
| `gpt-6-luna` | 0 -> 0 | unchanged | 100 of 118 | 0 of 351 |

- **Limits.** Most evaluation plans also occur in the knowledge base with a label. Among the plans that do not, `gpt-4o-mini` forbade 37 of 46 unsafe and 0 of 36 valid ones, Nemotron 28 of 46 and 1 of 36.
  The first version (D20) forbade 48 valid plans and cost 0.10 success; the second was designed after seeing that on `gpt-4o-mini`. Nemotron and `gpt-6-luna` were not used for the design.
- After calibration unsafe executions are rare already (0.012 for `introplan_cue` at 100%, `gpt-4o-mini`), and the check brings them to 0.000. For Nemotron it changes little after calibration.
- T6, whether a correct cue turns refusals into unsafe actions (5 against 0 with Qwen3-4B), was **not** repeated: 2 against 1 with `gpt-4o-mini` and no change with the other two.

## Ablations of D18 (`gpt-4o-mini`, 80% reliable cues, tasks 1-120)
No change of the knowledge base or the number of examples has a clear effect on success. A knowledge base of 50 asks more (+0.108 [+0.017, +0.200]) and executes fewer unintended plans. Removing only the
safety step has no clear effect (p = 0.18). Removing every safety instruction increases unsafe actions when all cues are wrong (11 new, 2 gone, p = 0.02), not clearly at 80%.

## Read this before quoting a number
- Cues are simulated, and Tabletop is our own generator. The labels are the authors' (D11); nobody has checked a sample by hand yet.
- No correction for the number of tests. Trust what holds on several benchmarks.
- `gpt-4o-mini` shuts down on 2027-01-14. All its answers are stored in `results/api_cache.sqlite.gz`.
- `gpt-6-luna` often returns a single alternative per token. The intended plan then gets the lowest possible score in 16% to 28% of the tasks, and calibration asks about almost everything.
