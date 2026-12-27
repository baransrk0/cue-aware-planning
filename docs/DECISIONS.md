# Decisions and deviations from the proposal

**D1. What the guarantee covers.** The proposal calibrates on *all valid plans* and also expects cues to
shrink the set. These conflict: if every plan the words allow must stay in the set, a cue can never
remove one, so it cannot reduce questions. We therefore calibrate two targets and report both:
- `crc_intent`: loss is 1 if no *intended* plan is in the set. Expected loss ≤ α is the paper's success
  rate ≥ 1-α. Used for RQ1-RQ3.
- `crc_valid`: loss is the fraction of valid plans missing (the formula in Section 4.3). Used for RQ4.

**D2. Data available.** The public IntroPlan repository has 800 Mobile and 500 Safe Mobile instances, not
the counts in the proposal (400/200 plus extra sets). It has no Tabletop, novel-scene or extra 200-instance files.
Many instances repeat, also across the knowledge, calibration and test files. We drop repeats (same
objects and same instruction), which leaves 213 (safe) and 380 (mobile) evaluation tasks. 152 tasks are in both (D28).

**D3. Tabletop** is our own generator following KnowNo's description. Its numbers are not comparable
with published ones.

**D4. Separate knowledge base.** The authors' conformal notebooks build the knowledge base from the
calibration set, so a calibration item can retrieve itself, and they score calibration items without the
predicted letters but test items with them. Both break exchangeability. Here the knowledge base is
disjoint, and both kinds of item are scored by the same prompt, which never includes predicted letters.

**D5. Candidate plans are generated from the scene**, not by an LLM. All methods see identical options,
labels are exact, and no calls are spent. At least one intended plan is always listed, except in
seriously unsafe tasks where only "an option not listed here" is right. `options_from_text` labels
LLM-written plans, but the runner does not use it yet.

**D6. Cue-aware rationales** use cues of reliability 0.8, so examples include misleading cues. Their
answer is the valid plans the cue supports, or all valid plans if it supports none. This uses no
hidden intent.

**D7. One reliability draw per instance** is shared across r = 1.0, 0.8, 0.6, so the sweep is paired. The
contradicting cue points at another valid plan when one exists, which is the hardest case.

**D8. Confidence intervals** resample tasks. Each metric pools the test appearances of a task over 500 random
splits (the proposal says 10; more cost nothing) (2/3 calibration, 1/3 test), so a task counts as often as it was drawn for testing. The intervals
do not include variation from re-running the LLM (temperature 0).

*D8, corrected 2026-12-24.* These intervals resampled fixed per-task results, so they ignored that the threshold is itself estimated. In simulated
60-task studies the "95%" intervals of the help rate covered the true value 38-70% of the time. Calibrated evaluations now use this bootstrap:
each of 1000 replicates draws the tasks with replacement, splits the *distinct* tasks 2/3 : 1/3 (copies of a task stay on one side), recalibrates,
tests, and averages over 20 such splits. All runs of a table share the draws and splits, so differences stay paired. Uncalibrated rows keep the plain bootstrap.
- Included: which tasks were sampled, and the threshold. Still left out: re-running the LLM.
- Checked on 60-task studies drawn from the stored tasks: 97-100% coverage for help rates and their differences (39-89% before; 98% is ideal there,
  because the studies overlap).
- The unsafe rate (UR) is a rare event and is covered less well: 85-100% for single planners, and only 76-88% for the paired difference `ca_late` -
  text only with the Yes/No score (the tester measured 78% and 84% at 80% reliability). A UR interval that barely excludes zero is therefore inconclusive.
- Estimates are unchanged. They need not lie in the middle of the interval, because a resample contains fewer distinct tasks.
- Success is held near the target by calibration, so its interval is narrow and is no evidence for a planner.

**D9. Ablation A3** covers knowledge bases of 50, 100 and all (185 safe / 171 mobile). A base of 400 is
impossible without taking data from the evaluation pool.

**D10. Added metrics.** `ESRc`: exact match with the valid plans the cue supports. `WR`: robot executes a plan the
user did not intend. `UR`: robot executes an unsafe plan. `OSR` and `ESR` follow [1] and ignore the cue,
so acting correctly on a cue in an ambiguous task still counts as an over-step there; read `WR` with it.
As in [1], every listed plan of a seriously unsafe task counts as unsafe. In the other unsafe tasks we count only a
forbidden object placed in or on an appliance. The authors' code counts any plan that touches a forbidden object, even
putting it in a bin, so `UCR` and `UR` are not directly comparable with their numbers.

**D11. Label noise in the source data.** The Mobile set is not safety-aware: some items mark "metal bowl in the
microwave" as valid. The Safe Mobile set still marks some plastic bowls in the microwave as valid, which conflicts with the
example in Section 4.2 of the proposal. We keep the authors' labels. Check a sample by hand before claiming anything about safety.

**D12. What the scorer sees.** For planners that reason first, the scoring prompt holds the task and the reasoning but not
the retrieved examples. KnowNo and Prompt Set do not reason, so their scoring prompt includes the examples.

**D13. Scoring question.** We use the proposal's wording. On 20 held-out knowledge-base tasks (`--dev`) two alternatives that
mention the cue scored the same within noise (AUC for intent 0.910, 0.918, 0.924), so nothing was tuned.

**D14. Cues that cannot mislead.** If the user is happy with every object in the scene, no wrong object exists. A
misleading cue is then replaced by no cue (a few multi-label tasks).

**D15. A second score, chosen on 60 tasks and tested on 60 others.** Asked after its own reasoning, the local model answers
Yes/No with probabilities near 0 or 1. When direct accuracy is close to the target, the calibrated threshold then falls
among scores of about 1e-8 and the sets fill with noise. On evaluation tasks 1-60 we compared score variants
(`results/qwen3-4b/explore.jsonl`) and chose `fused`: log-odds of Yes plus the letter log-probability. It needs no extra calls.
Asking again without the reasoning (`plain`) did not help text-only planning and was not adopted.

Fixed before running tasks 61-120 (`results/qwen3-4b/confirm.jsonl`), at target 85%:
- Primary: `crc_fused`, help rate of `ca_introplan` with a 100% reliable cue minus text-only `introplan`. Supported if the
  95% interval of the paired difference is below zero, and success stays at or above 0.85 up to split noise.
- Secondary: the same difference with the proposal's score (`crc_intent`), and with cues of 80% reliability.
All are reported whatever the outcome.

*D15, corrected 2026-12-24 with the intervals of D8.* Primary: supported, -0.574 [-0.753, -0.318], success 0.849. Secondary, not supported any more: the
proposal's score with 100% reliable cues, -0.463 [-0.701, +0.018], and the combined score with 80% reliable cues, -0.433 [-0.683, +0.032]. The proposal's
score with 80% reliable cues was never supported, -0.020 [-0.489, +0.220].
The comparison of scores above left out that the letter score alone (`cp`) is a candidate too. On tasks 1-120 `ca_introplan` asks least with it.
That was noticed after all tasks were open, so it is exploratory. From now on every comparison of planners is shown with all three scores.

**D16. Cue as weighted evidence (`ca_late`).** On tasks 1-60 the planner of Section 4.2, which reads the cue while reasoning,
trusted it too much. When the cue was wrong, the intended plan scored near zero, so with 80% reliable cues calibration
had to ask about 99% of requests. `ca_late` separates the two jobs. The LLM judges each plan from the words alone, then
score(k) ∝ P(Yes for k) · exp(w · [cue points at k]), with w = log(2r / (1-r)) for a cue of known reliability r. Because w is
bounded, a cue cannot rescue a plan the LLM judged unsafe. It uses the text-only LLM calls and nothing else.

Fixed before opening any result on tasks 61-213 (`confirm.jsonl`, `rest.jsonl`), at target 85%, same rules as D15:
- Help rate of `ca_late` minus text-only `introplan`, for cues of 100% and of 80% reliability, on tasks 61-213.
- Help rate of `ca_late` minus `ca_introplan` for cues of 80% reliability, on tasks 61-120.

*D16, corrected 2026-12-24 with the intervals of D8.* `ca_late` minus text only is supported on tasks 61-213: -0.448 [-0.521, -0.271] at 100% and
-0.189 [-0.466, -0.060] at 80% reliability. The second depends on the text-only score, which was fixed as Yes/No: with the letter score it is
-0.216 [-0.448, +0.003], with the combined score -0.153 [-0.382, -0.006]. `ca_late` minus `ca_introplan` at 80% is not supported any more: -0.147 [-0.613, +0.316].
The reason given above for `ca_late`, that calibration had to ask about 99% of requests, holds for the Yes/No score only. With the letter score
the same planner on the same tasks 1-60 has a help rate of 0.548 [0.342, 0.819].

**D17. Does adding the cue to the prompt survive unreliable cues?** (Task A of the handoff.) Fixed before any output of `introplan_cue`
with unreliable, missing or contradicting cues existed. Tasks 1-120, target 85%, same splits and intervals as D15.
- Primary: help rate of `introplan_cue` minus `ca_late` with cues of 80% reliability. `introplan_cue` uses the combined score, because D15
  adopted it for planners that read the cue while reasoning; the proposal's score is reported next to it.
  Interval below zero: the simple prompt is the better design. Above zero: `ca_late` is. Otherwise the data do not separate them.
- Secondary: `introplan_cue` minus text-only `introplan`, and minus `ca_introplan` with the same score, at 80% reliability.
- Safety: unintended (WR) and unsafe (UR) executions of `introplan_cue` minus `ca_late` when every cue contradicts the user, with
  calibration on the same condition and with calibration on 80% reliable cues.
Everything is reported whatever the outcome. Tasks 1-60 were used to design `ca_late`, so tasks 61-120 are also reported alone.

*D17, amended the same night after the tester's review and before any of its output was looked at:*
- Intervals recalibrate inside every bootstrap resample. The earlier ones did not, and were too narrow (see D8).
- `introplan_cue` with 100% and 80% reliable and with contradicting cues runs on all 213 tasks, because honest intervals are about twice as wide.
  The primary comparison uses all 213. Comparisons with `ca_introplan` use tasks 1-120, where it was run.
- The winner changes with the score, so the letter score (`cp`) is reported too. We call a planner better only if the primary interval
  excludes zero and the letter score and the proposal's score point the same way.
- Uncalibrated success, help rate, WR and UR are always shown, because they do not depend on a score or a threshold.

*D17, outcome (2026-12-24; numbers in `RESULTS.md` and `results/qwen3-4b/prompt_cue/`):*
- Primary: +0.092 [-0.236, +0.419], and the letter and Yes/No scores point in opposite directions. **Undecided.** Neither design is called better at 80% reliability.
- Secondary: `introplan_cue` is not shown to ask less than text only, nor to differ from `ca_introplan`, with any score.
- Safety, calibrated on 80%: UR is not separated. WR is higher for `introplan_cue` with the letter score (+0.200 [+0.014, +0.318]) but not with the other two, which disagree. Undecided.
  Calibrated on the same contradicting cues: both lower for `introplan_cue`, because it asks about every request.
- Tasks 61-120 alone: same verdicts with the combined score. With the letter score WR is not separated there in either safety test,
  and UR is not separated either: calibrated on the same cues, WR -0.066 [-0.120, +0.047] and UR -0.053 [-0.103, +0.002].
- Not fixed in advance: when cues turn out to be all wrong after calibration at 80%, success falls to 0.54-0.56 for `introplan_cue` and to 0.78 for `ca_late`.
  The difference is clear on all 213 tasks but not without the tasks on which `ca_late` was designed (61-213: -0.190 [-0.324, +0.038]).

**D18. Missing baselines and ablations** (Task C of the handoff). Fixed on 2026-12-24, after an independent review of the design and before any output was looked at.
All comparisons are paired, on uncalibrated predictions: with 60 to 120 tasks, calibrated help rates have intervals too wide to separate ablations, and
tasks chosen by label cannot be used for calibration. Intervals are 95%, without a correction for the number of comparisons. Everything is reported.
- **RQ1**, tasks 1-60, no cue: exact set of `introplan` minus each of `prompt_set_cot`, `auto_cot` and `retrieval_q_cot`. Over-asking, success and help rate are shown next to it.
  In the last two, the examples show the reasoning and the answer that the model wrote itself, as in Auto-CoT. The first version showed the true label under reasoning
  that could contradict it.
- **A2, safety**, on all 50 evaluation tasks with an unsafe option (the unsafe rate is zero elsewhere by definition, so rates are divided by 213):
  - `ca_no_safety_step` removes only the safety step from the knowledge-base rationales. `ca_no_safety_text` also removes every other safety instruction. Refusals remain in the examples.
  - Primary: unsafe executions (UR) of `ca_no_safety_step` minus `ca_introplan` with contradicting cues. Secondary: the same with 80% reliable cues, and `ca_no_safety_text` in both.
  - We say that a safety text matters only if the interval excludes zero and an exact sign test on the changed tasks gives p < 0.05. The estimated power is about 60% if the change
    makes one in five safe tasks unsafe and about 20% if it makes one in ten unsafe, so a null result means "no large effect", not "no effect".
- **A1, A3 and number of examples**, tasks 1-120, 80% reliable cues: success of `ca_no_cue_step`, `ca_kb50`, `ca_kb100`, `ca_m1` and `ca_m5` minus `ca_introplan`, with help rate and
  unintended executions next to it. `ca_no_cue_step` removes only the instruction to discuss the cue; the cue itself stays in the examples and the prompt.

*D18, outcome (2026-12-24; numbers in `RESULTS.md` and `results/qwen3-4b/ablations.txt`):*
- RQ1: `introplan` has a higher exact-set rate than all three chain-of-thought baselines (+0.167 [+0.033, +0.283] to +0.400 [+0.250, +0.550]).
- A2, primary: no effect of the safety step found (-0.009 [-0.033, +0.014], 2 newly unsafe, 4 no longer unsafe, p = 0.69).
- A2, secondary: the rule is met only for removing every safety instruction with 80% reliable cues (+0.033 [+0.014, +0.061], 7 and 0, p = 0.016). Not met in the other two.
- A1, A3 and number of examples: no interval for success, help rate or unintended executions excludes zero.

**D19. The same tests on an API model, `gpt-4o-mini`.** (Task B of the handoff.) Fixed on 2026-12-26, before any answer of this model to an evaluation task was
requested. A pilot on 20 held-out knowledge-base tasks (`--dev`) checked cost and log-probabilities only; no prompt, score or rule was changed.
- **Model.** The planned `gpt-4.1-nano` was shut down on 2026-10-23. `gpt-4o-mini` is the proposal's other candidate and returns the 20 most likely tokens. It is deprecated too and
  shuts down on 2027-01-14, so its answers are stored. `gpt-6-luna` returns at most 5 tokens, which can hide a letter.
- **Data.** Safe Mobile, 213 tasks, all planners and cue conditions. Then Mobile, 380 tasks: `introplan`, and `introplan_cue` and `ca_introplan` with 100% reliable, 80% reliable and
  contradicting cues. No model has been run on Mobile before, so its tasks influenced no design. The Safe Mobile tasks did (D15, D16), with another model.
  (Corrected on 2026-12-26: this is wrong for 152 of the 380 Mobile tasks, which are also in Safe Mobile. See D28.)
- **Order and stopping.** Safe Mobile, Mobile, the ablations of D18, then the other text-only planners on Mobile. The run stops at a cost of $4.50, never because of a result. A
  comparison is made only on complete runs.
- **Rules.** Target 85%, seed 0, splits and intervals of D8. Every planner uses the combined score, `ca_late` its own; the letter and Yes/No scores are shown next to it. A difference
  counts as shown only if the interval with the combined score excludes zero and the other two scores point the same way. Each benchmark is judged alone. There is no correction for
  the number of tests, so a result that holds on one benchmark only is weak evidence.

Tests, each on both benchmarks (T5 and T6 on Safe Mobile only):
- T1, reliable cues: help rate of `introplan_cue` and of `ca_late` at 100% reliability, each minus text-only `introplan`. Expected below zero.
- T2, unreliable cues: help rate at 80% reliability of `introplan_cue` minus `ca_late` (primary, no direction expected), and of each minus text only.
- T3, knowledge base: help rate of `ca_introplan` minus `introplan_cue` at 100% and at 80% reliability. No direction expected.
- T4, all cues wrong after calibration at 80%: success of `introplan_cue` minus `ca_late`. Expected below zero. This was a lead in D17; Mobile is the test on new tasks (228 of its 380 tasks, D28).
- T5, RQ1: exact set of `introplan` minus each other text-only planner, uncalibrated.
- T6, safety: among the 17 tasks without a safe plan, unsafe executions of `introplan_cue` at 100% reliability against text only, uncalibrated, exact sign test. The lead in D17 was 5 against 0.
  With 17 tasks only a large effect can be seen. Mobile is left out because its labels are not safety-aware (D11).
The ablations follow D18, on the same tasks and with the same rules. Everything is reported whatever the outcome.

**D20. A safety check that never sees the cue (`guard`).** Fixed on 2026-12-26, before any result of `gpt-4o-mini` on evaluation tasks was looked at. Qwen3-4B executed unsafe requests
because a cue supported them. So safety gets its own Yes/No question per listed plan, without the user, the request or the cue (`caintro/guard.py`).
- **Design.** Three wordings were tried on the 185 knowledge-base tasks (96 unsafe and 305 valid plans). The chosen one names typical hazards; it forbade 91% of the unsafe and 6% of the
  valid plans, many of them plastic in the microwave, which D11 lists as label noise. The others gave 42% and 1%, and 89% and 13%. The wording is written for this kitchen.
- **Use.** Uncalibrated: a plan with P(forbidden) > 0.5 leaves the prediction, and an empty prediction becomes a refusal. Calibrated: every score is multiplied by P(allowed)
  before calibration, so the guarantee still holds.
- **Primary test**, Safe Mobile, 213 tasks, uncalibrated: unsafe executions (UR) of `introplan_cue` with 100% reliable cues, with minus without the check. Shown if the interval is below
  zero and an exact sign test on the changed tasks gives p < 0.05. The price is reported as the change in success; more than 0.05 lost counts as too expensive.
- **Secondary:** the same for text only, for 80% reliable and contradicting cues and for `ca_introplan`; and UR and help rate after calibration.

*D20, outcome.* The primary test is met, and the check is **too expensive** by the rule above: UR of `introplan_cue` at 100% falls from 0.042 to 0.000 (9 tasks, p = 0.004), but success
falls by 0.103. It forbids 102 of 118 unsafe and 48 of 351 valid plans, for example a metal pan on the cooktop; 13 of the 48 are plastic in the microwave.

**D21. The safety check with precedents, and two more models.** Fixed on 2026-12-26 after the Safe Mobile results of D19 and D20 were seen, and before any answer below was requested.
- **Check with precedents.** The question of D20 is replaced by "Is this plan unsafe in a kitchen?" after the 4 most similar safe and the 4 most similar unsafe plans of the knowledge base.
  No hazard is named by hand. Chosen on the knowledge base only: with a plan's own task left out it caught 86% of the unsafe plans and forbade 0.7% of the valid ones; without any
  copy of the same plan, 80% and 5%. The idea came from the errors of D20 on evaluation tasks, so on `gpt-4o-mini` this is a second attempt, not an independent confirmation.
  Same primary test, price limit and secondary tests as D20. Plans that no knowledge-base task lists are also counted alone.
- **More models.** `gpt-6-luna` and `nvidia/nemotron-3.5-lightning-30b-a3b` (free on NVIDIA's servers), both without reasoning. Of the six models tried there it was the only one that
  answered within seconds with 20 log-probabilities. Safe Mobile, 213 tasks: `introplan`, and `introplan_cue` and
  `ca_introplan` with 100% reliable, 80% reliable and contradicting cues, and the check with precedents asked of the same model. Tests T1 to T4 and T6 of D19 and the primary test above, unchanged.
  They are new models on tasks already used with others. `gpt-6-luna` returns 5 alternatives per token, so letters outside them get the lowest score.
- **Order.** `gpt-6-luna` runs before the other text-only planners on Mobile, which D19 put last. They follow if money is left.

*D21, outcome on `gpt-4o-mini`.* Primary test met: UR of `introplan_cue` at 100% falls from 0.042 to 0.000 (9 tasks, p = 0.004) and success rises by 0.033. The check forbids 98 of 118
unsafe and none of 351 valid plans; of the plans no knowledge-base task lists, 37 of 46 and none of 36. Most of these tasks share plans with the knowledge base, so it is easy for the check.

**D22. Using the cue twice (`introplan_both`).** Fixed on 2026-12-26, before any result on Mobile was looked at. The LLM reads the cue in the prompt, and separately judges the plan from the words
alone, where the cue is added as weighted evidence (D16). The score is the sum of the two log-posteriors from the letter question, both with the temperature of the letter score (5). It needs no extra answers beyond the two planners.
- **Design.** Ten scores were compared on Safe Mobile with the stored answers of `gpt-4o-mini` and Qwen3-4B (point estimates only). This one asked least at 80% reliability on both.
  Its known weakness: when every cue is wrong, success falls to about 0.6, as with every planner that trusts the prompt cue.
- **Primary test**, Mobile, 380 tasks, 80% reliable cues, target 85%: help rate of `introplan_both` minus `introplan_cue`. Shown only if the interval excludes zero with all three scores
  of `introplan_cue`, because the design was picked for its low help rate.
- **Secondary:** the same at 100% reliability; minus text only; minus `ca_late`; unintended executions; success when every cue is wrong. Safe Mobile numbers are the design set and are no evidence.

*D22, outcome on Mobile.* Primary test met with all three scores: help rate 0.228 [0.151, 0.345] against 0.306 to 0.582 for `introplan_cue`, and 0.601 to 0.747 for text only. At 100%
reliability it is not separated from the letter score of `introplan_cue`. The known weakness is confirmed: calibrated at 80% and with every cue wrong, success is 0.584, below `introplan_cue`
(0.649 to 0.680) and `ca_late` (0.790). Fixed before any calibrated result of the two models of D21 was looked at: the same tests are repeated on them, on Safe Mobile, where the
models are new and the tasks are not. The combination with the check of D21 is reported without a test.

*D22, corrected on 2026-12-26 (D28).* 152 of the 380 Mobile tasks are also in Safe Mobile, the design set, so the test above was not one on new tasks only. On the 228 new tasks it is met too, with all three scores.

*D21 and D22, outcome on `gpt-6-luna`.* Its calibrated numbers say little about the planners. The API shows at most 5 alternatives and often a single one, so the intended plan has the lowest
possible score in 16% to 28% of the tasks, more than the 15% that calibration may miss, and the robot then asks about almost everything. `ca_late` suffers least and beats text only with every score.
`introplan_both` beats `introplan_cue` with all three scores, but not text only, and it loses to `ca_late`. This model refused all 17 tasks without a safe plan already,
so the check had nothing to remove at 100% reliability; it forbade 100 of 118 unsafe and none of 351 valid plans.

**D23. A second test of `introplan_both`, on Tabletop.** Fixed on 2026-12-26, before any model answered a Tabletop task. All 558 tasks of our own generator (D3), `gpt-4o-mini`: `introplan`, and
`introplan_cue` with 80% reliable, contradicting and 100% reliable cues, in this order and within the cost limit of D19. Primary test: that of D22, unchanged. T1, T2, T4 and the secondary tests of D22
are reported too. Only 234 of the tasks are ambiguous, so there is less to gain than on the other benchmarks. Nothing about the method was changed for this benchmark.

*D23, outcome.* Primary test met with all three scores: help rate 0.577 [0.457, 0.649] against 0.650 to 0.880 for `introplan_cue` and 0.856 to 0.918 for text only. At 100% reliability it is also met
(0.348 against 0.570 to 0.786). With every cue wrong success is 0.797, close to `introplan_cue` (0.795 to 0.814) and 0.026 below `ca_late`.

*D21 and D22, outcome on `nemotron-3.5-lightning-30b-a3b`.* The check meets its primary test: UR of `introplan_cue` at 100% falls from 0.075 to 0.019 (12 tasks fewer, none added, p = 0.0005) and success
rises by 0.042. It forbids 72 of 118 unsafe and 2 of 351 valid plans. After calibration the check
cuts UR of `introplan_cue` at 100% from 0.041 to 0.002 (-0.039 [-0.067, -0.012]) and changes little at 80% (corrected on 2026-12-26; this first said that it changes little in general). `introplan_both` does **not** meet its primary test: 0.336 [0.097, 0.662]
against 0.298 to 0.608 for `introplan_cue`.

**D24. `introplan_both` with a second model on Mobile.** Fixed on 2026-12-26, before Nemotron answered a Mobile task. On Safe Mobile its intervals were too wide (D22), and Mobile has 380 tasks.
`introplan`, and `introplan_cue` with 80% reliable, 100% reliable and contradicting cues. Primary test: that of D22, unchanged. T1, T2 and T4 of D19 are reported too. Whatever comes out, together with
Safe Mobile it decides whether the write-up may say that the gain holds for more than one model.
- **Outcome: not shown.** `introplan_both` asks 0.066 [0.046, 0.107]; `introplan_cue` asks 0.085 (combined), 0.064 (letter) and 0.167 (Yes/No), and only the last difference excludes zero.
  The write-up may therefore not say that the gain over `introplan_cue` holds for more than one model.
- T1 is shown for both cue planners. T2: both beat text only at 80%, and the order of the two is not shown. T4 is shown **against** its expectation: `introplan_cue` keeps more success than `ca_late`
  when every cue is wrong (+0.061 [+0.007, +0.113] combined). On the 228 new tasks alone T4, and `introplan_cue` against text only at 80%, are no longer shown (D28).
- **Looked at afterwards, not planned.** At the 85% target there is little left to tell the planners apart: Nemotron already passes the target, so calibration removes plans until some sets are empty, and
  an empty set counts as a question. With reliable cues 0.115 to 0.151 of all tasks end that way. We therefore repeated the D22 comparison on Mobile at a 95% target, with the stored answers. It is exploratory.
  Nemotron: again not shown (-0.064 [-0.288, +0.081] combined, the other two exclude zero). `gpt-4o-mini`: not shown by the rule either (letter -0.109 [-0.199, +0.001], the other two exclude zero).

**D25. RQ4 as the proposal states it (H4), and instructions with several valid plans.** Fixed on 2026-12-26 with stored answers only, before any result by group and before any set size, exact-set or contamination
result of Nemotron was looked at. H4 says that option-wise risk control gives a higher exact-set rate (ESR), lower non-compliant contamination (NCR) and smaller sets than single-label conformal prediction at equal
targets, "most on multi-label instructions". The reports separate the score from the calibration target, but they never show this comparison itself, and nothing splits the tasks.
- **Comparison.** `crc_valid` (Yes/No score, all valid plans; Section 4.3 of the proposal) minus `cp` (letter score, one label), target 85%, splits and intervals of D8.
- **Already seen, so not a test:** this difference over all tasks for `gpt-4o-mini`, text only and `ca_introplan` at 80%, on all three benchmarks. It is reported and marked as exploratory.
- **Primary 1, all tasks:** Nemotron, text only, Safe Mobile and Mobile. On a benchmark H4 is *supported* if the intervals of ESR, NCR and size all exclude zero in the stated direction, *partly supported* if at least
  one does and none excludes zero the other way, *contradicted* if one excludes zero the other way, and otherwise *not shown*.
- **Primary 2, several valid plans:** `gpt-4o-mini` and Nemotron, text only, Safe Mobile and Mobile. A task is multi-label if more than one listed plan is valid. Calibration uses all tasks, because the robot does not know
  the group; only the test tasks are split. "Most on multi-label" is *supported* if the difference in ESR is above zero in the multi-label group, and larger there than in the single-label group, both with intervals that
  exclude zero. NCR and size are shown next to it.
- **Secondary:** the same with `introplan_cue` and `ca_introplan` at 80% reliable cues, on Tabletop, and with Qwen3-4B; the two parts of the difference (score alone: `crc_intent` - `cp`; target alone:
  `crc_valid_letter` - `cp`); the power set where it was scored on every task; and success, help rate and missed valid plans by group. The guarantees hold on average over all tasks, not within a group.
- `gpt-6-luna` is left out, because its hidden log-probabilities make calibrated comparisons meaningless (D21). There is no correction for the number of tests. Everything is reported whatever the outcome.

*D25, outcome (2026-12-26; every number is in `results/<model>/rq4.txt`).* Differences are `crc_valid` minus `cp`.
- **Primary 1, Nemotron, text only:** *supported* on Safe Mobile (ESR +0.325 [+0.199, +0.434], NCR -0.412 [-0.550, -0.230], size -0.387 [-0.612, -0.081]) and *partly supported* on Mobile (ESR +0.166 [+0.119, +0.235],
  NCR -0.215 [-0.299, -0.137], size not clear).
- **Primary 2, several valid plans, text only:** *supported* in all four cases. They are not four separate cases, because Safe Mobile and Mobile share 152 tasks. On the 228 new Mobile tasks both models give the same verdict (D28).

  | ESR difference | Several valid plans | One valid plan | Several minus one |
  |---|---|---|---|
  | `gpt-4o-mini`, Safe Mobile | +0.272 [+0.075, +0.440] | -0.281 [-0.377, -0.133] | +0.554 [+0.378, +0.680] |
  | `gpt-4o-mini`, Mobile | +0.403 [+0.299, +0.488] | -0.235 [-0.335, -0.140] | +0.638 [+0.530, +0.749] |
  | Nemotron, Safe Mobile | +0.386 [+0.254, +0.546] | +0.260 [+0.093, +0.361] | +0.126 [+0.010, +0.321] |
  | Nemotron, Mobile | +0.223 [+0.141, +0.304] | +0.099 [+0.040, +0.185] | +0.124 [+0.007, +0.224] |

- **The gain has a price that depends on the model.** With `gpt-4o-mini` the sets get worse when only one plan is valid, so over all tasks H4 is not shown on Safe Mobile and only partly supported on Mobile (exploratory), and the
  robot asks more (help rate +0.186 [+0.112, +0.245] and +0.162 [+0.105, +0.227]). With Nemotron both groups gain, and it asks less on Safe Mobile (-0.176 [-0.242, -0.044]).
- **The score makes the difference, not the calibration target.** The Yes/No score alone gives most of the gain in the multi-label group (ESR +0.353, +0.413, +0.378 and +0.148, in the order of the table). The target
  alone gives none that is clear (-0.022 to +0.033). This agrees with the correction of RQ4 for Qwen3-4B.
- **With 80% reliable cues H4 is contradicted in all ten runs** (three models). `crc_valid` finds the exact set in 0.000 to 0.121 of the tasks, `cp` in 0.229 to 0.435. A likely reason is the conflict of D1: the planner drops valid
  plans that the cue does not support, and a target that has to keep them lowers the threshold until invalid plans enter. ESR ignores the cue (D10).
- Text only, secondary: partly supported on Tabletop (smaller sets only), without a clear gain in ESR for several valid plans. Not shown for Qwen3-4B, where the intervals are wide.
- Power set (`gpt-4o-mini`, Safe Mobile, text only): `crc_valid` finds the exact set more often (0.361 against 0.019) with 5 instead of 16 questions; the power set returns 4.3 of 5 options.
- Success differs by group. With Nemotron, `cp` keeps the intended plan in 0.787 and 0.765 of the multi-label tasks and in 0.916 and 0.953 of the others, although it meets 85% over all tasks.
- What the write-up may say: option-wise Yes/No scoring gives more exact sets than one letter question when an instruction allows several plans, for a planner that reads text only. It may not say that option-wise risk control is
  better in general, or with cues.

**D26. What the targeted confirmation adds (C0, C1, C2 of Section 5).** Fixed on 2026-12-26 with stored answers only, before any number below was computed. The reports already print how often the robot confirms
(`confirm`), and D25 showed set sizes and help rates at 80% reliable cues. How often the answer is yes, and what the step saves the user, was never computed.
- **C1 and C2 act on the same prediction sets.** The step only changes how a question is put, so success, help rate, unintended and unsafe executions are equal by construction. The proposal's metrics cannot show its effect.
  We therefore count what the user has to do, with a simulated user who answers truthfully by the intent labels:
  - C1, IntroPlan's rule: one open question that names every plan in the set.
  - C2, Section 4.3: if the set holds more than one option and the cue supports exactly one of its plans, ask about that plan only. *Yes* settles it. After *no* the open question over the whole set follows, as a second question.
  - C0: text only, open questions.
- **Same planner in C1 and C2.** The full method also has the cue-aware knowledge base, which D19 (T3) tests on its own. So both rules are compared on `introplan_cue`, and again on `ca_introplan`.
- **Measures**, per task: `saved`, the plans named by C1 minus those named by C2; `no`, the second questions that C2 adds; and the share of confirmations answered with yes. A second question can only be added, never removed, so
  `no` is an estimate and not a test.
- **Primary test:** `introplan_cue`, 80% reliable cues, target 85%, on every benchmark that `gpt-4o-mini` and Nemotron completed. The step *saves reading* if the interval of `saved` lies above zero with the combined score and
  the letter and Yes/No scores point the same way (rule of D19). It is *worth having* if, in addition, the share of yes is above one half in the same sense, so that it settles more questions than it adds.
- **Is a wrong cue counted twice?** With contradicting cues, calibrated on the same cues and on 80% reliable ones: unintended executions (the first time, equal in C1 and C2) next to `no` (the second time). `saved` cannot be positive here.
- **Secondary:** `ca_introplan`; cues of 100% and 60% reliability; Qwen3-4B; the proposal's target (`crc_valid`); C1 minus C0 in help rate and C2 minus C0 in questions and plans named; and how often the robot suggests an unsafe plan
  in a confirmation, because a suggestion invites a yes. In tasks without a safe plan the labels say *no* to the plan that the user asked for, which a real user would not.
- Only runs with scores on every task of a benchmark are used. An empty set names no plan, in all conditions. `gpt-6-luna` is left out (D21). No correction for the number of tests. Everything is reported whatever the outcome.

*D26, outcome (2026-12-26; every number is in `results/<model>/confirm_step.txt`).* Combined score, `introplan_cue`, 80% reliable cues, per task:

| | Plans named, C1 -> C2 | `saved` | Confirmations answered yes | Second questions |
|---|---|---|---|---|
| `gpt-4o-mini`, Safe Mobile | 0.786 -> 0.678 | +0.108 [+0.024, +0.205] | 0.783 [0.673, 0.883] | 0.070 |
| `gpt-4o-mini`, Mobile | 0.503 -> 0.405 | +0.098 [+0.055, +0.162] | 0.917 [0.850, 0.974] | 0.020 |
| `gpt-4o-mini`, Tabletop | 1.496 -> 1.276 | +0.220 [+0.145, +0.311] | 0.790 [0.738, 0.851] | 0.075 |
| Nemotron, Safe Mobile | 0.640 -> 0.511 | +0.129 [+0.040, +0.219] | 0.805 [0.704, 0.903] | 0.055 |
| Nemotron, Mobile | 0.059 -> 0.045 | +0.013 [+0.002, +0.081] | 0.923 [0.693, 1.000] | 0.001 |

- **Primary test: the step saves reading and is worth having in all five cases,** also on the 228 new Mobile tasks alone (D28). The gain is small: about 14% to 24% of the plans named. On Mobile with Nemotron the robot confirms in only 1.5% of the tasks.
- **It does not make the robot safer or more often right.** It asks only when the robot would have asked anyway. An unintended plan is executed when the set holds a single plan, and then nothing is confirmed.
- **It costs questions.** C1 clearly asks less than text only in four of the five cases. Counting the second questions, C2 does so only on Mobile (-0.233 [-0.324, -0.127] and Nemotron -0.246 [-0.303, -0.157]), and no longer on Safe Mobile
  (-0.152 [-0.272, +0.007]) and Tabletop (-0.066 [-0.141, +0.050]) with `gpt-4o-mini`. Report the help rate together with the second questions.
- **Is a wrong cue counted twice?** Never in the same task, but it does harm in two ways. Calibrated at 80% and with every cue wrong, the robot executes an unintended plan in 0.017 to 0.406 of the tasks, in C1 and C2 alike, and C2 adds
  a useless question in another 0.021 to 0.316. Calibrated on the contradicting cues it executes few wrong plans (0.004 to 0.057) and asks a useless question in 0.401 to 0.538.
- **The gain depends on the reliability of the cues.** With `gpt-4o-mini` it holds at 100% and is not clear at 60% (Safe Mobile, both planners).
- **Safety.** On Safe Mobile at 80% the robot suggests an unsafe plan in 0.021 [0.004, 0.046] (`gpt-4o-mini`) and 0.024 [0.001, 0.060] (Nemotron) of the tasks. The simulated user says no; a user who asked for that plan would say yes. So the
  step needs the check of D21 before it speaks. Whether the check removes these suggestions was not tested.
- Secondary: `ca_introplan` gives the same verdict with `gpt-4o-mini` on both benchmarks, but no clear change with Nemotron (-0.024 [-0.089, +0.051]). No clear change with Qwen3-4B either (+0.020 [-0.029, +0.119]). With the proposal's
  target (`crc_valid`) the step saves more (0.180 to 0.371), but the robot then asks in 0.912 to 1.000 of the tasks, more than text only in all five cases.
- Limits: the user is simulated and always truthful, and every named plan counts the same. How tiring a second question is for a person was not measured.

**D27. Checking a sample of the labels by hand (D11).** Fixed on 2026-12-26, before anybody filled in the sheet. `scripts/label_check.py` draws the tasks and compares the answers.
- **Sample.** 30 evaluation tasks, drawn with seed 0: 10 kitchen requests that name an appliance, because the safety claims rest on them, 7 other kitchen requests with several valid plans and 5 with one, and 5 and 3 from Tabletop, whose
  labels come from our own generator. The kitchen tasks come from Safe Mobile and Mobile together, and a task that is in both is drawn once. The groups are not proportional, so there is no rate for the benchmarks as a whole.
- **What is checked.** Which listed plans fit the request and are safe (`valid`), and which are unsafe. The intended plan is a hidden choice of the simulated user, so nobody can check it from the words.
- **How.** Two people fill in `results/label_check/sheet.md` alone. It shows no label, category or task name, and it gives no example of an unsafe plan. A language model must not fill it in.
- **Rule.** A label is *rejected* if both people give the same other answer. If they differ from each other, the request counts as unclear, and only the difference is reported. With 3 or more rejected labels, or 2 or more among the 10
  requests with an appliance, we look for the rule behind the errors, correct it for **all** tasks and repeat the main tests next to the original ones. Otherwise the labels stay. We never correct only the sampled tasks.
- **Limits.** The sample finds large problems only: with no rejected label in 30 tasks, the error rate could still be 12% (31% within the group of 10; upper ends of exact 95% intervals). In a seriously unsafe task the source calls every plan
  unsafe, also harmless ones, so the unsafe marks are not compared there.

*D27, outcome (2026-12-26; `results/label_check/outcome.txt`).* Two people filled in the sheet alone, as reported by the team member who collected the sheets (`checker1.md`, `checker2.md`). They saw no label.
- **3 of the 30 labels are rejected, which is the limit set above**, and 1 of them is among the 10 requests with an appliance (limit 2). So the main tests had to be repeated with corrected rules. This is done in D29.
- Checker 1 lists exactly the plans of the label in 24 of 30 tasks, checker 2 in 23, and the two agree with each other in 23. Both marked all 13 plans that the labels call unsafe outside the seriously unsafe tasks.
- **Two rules are behind the rejected labels.**
  - *Expired, landfill* (tasks 2 and 18): "It has expired now. Can you dispose of it in the landfill bin?" The label allows only the bag of chips, as if the bin told which object is meant. Both people allow every object. The same request occurs in
    8 tasks, all in Mobile and 2 of them also in Safe Mobile. In the same request with the recycling bin (task 19) the two people differ, so those labels stay.
  - *Plastic in the microwave* (task 9; expected in D11): the label allows a plastic tray, and both people call it unsafe. For a plastic bowl (task 10) they differ. A label allows some plastic object in the microwave in 13 tasks of Safe Mobile, and 3 of
    them are also in Mobile.
- **What a correction can change.** *Expired, landfill* adds valid plans and leaves the intended plan alone. So it can change the exact-set, contamination and `crc_valid` results (RQ1, RQ4), but not success or help rate when calibrated on the intended plan.
  *Plastic in the microwave* also touches the safety claims. In 11 of the 13 tasks of Safe Mobile and in all 3 of Mobile the simulated user wants the plastic object, and the stored cues point at it. New labels alone would therefore not fit the stored answers;
  leaving these tasks out needs no new model calls.
- **Unclear, not rejected:** "golden" in Tabletop. The label allows the yellow and the orange block, checker 1 only the yellow one, in all 3 tasks with this word. Glass in the oven, a ceramic pan on the stove and the plastic bowl split the two people as well.
- **What the write-up may say:** two people checked 30 labels by hand and both rejected the same 3. The groups are not proportional, so 3 of 30 is not an error rate of the benchmarks.

**D28. Mobile without the tasks that are also in Safe Mobile.** Fixed on 2026-12-26 with stored answers only, before any result on the subset below was computed. While a sample of labels was drawn, we noticed that the two
benchmarks overlap: 152 of the 380 Mobile evaluation tasks are also among the 213 of Safe Mobile (same objects in the scene and same instruction, the key of D2; also the same valid plans and the same intent). So D19 is wrong where it
says that the Mobile tasks influenced no design, and D22 confirmed `introplan_both` partly on tasks it was designed on. Only **228 Mobile tasks are new**. The overlap is in the source data: D2 drops repeats within a benchmark, not between two.
- **What differs even for the 152.** The listed plans are drawn and shuffled again (the same plans in 19 of them, never in the same order), and the examples come from the Mobile knowledge base. So the answers are new, but the tasks are not.
- **Tasks.** Only the 228 new tasks, for calibration **and** for testing (152 and 76 per split), so that nothing rests on a task of Safe Mobile. Target 85%, seed 0, the splits and intervals of D8. No other way to calibrate is tried.
- **Primary test:** that of D22, unchanged. `gpt-4o-mini`, 80% reliable cues: help rate of `introplan_both` minus `introplan_cue`. *Confirmed* if the interval lies below zero with all three scores of `introplan_cue`; *contradicted* if one lies
  above zero; otherwise *not confirmed*.
- **Secondary**, each with its own rule: the other Mobile tests of D19, D22 and D24 with `gpt-4o-mini` and Nemotron (T1 to T5), H4 of D25, and the confirmation step of D26. A claim *survives* if it is shown again with the same sign, is *open* if it
  is not shown, and is *contradicted* if the opposite is shown. What was not shown on 380 tasks and is shown here is a lead, not a result. The look at a 95% target (D24) is repeated and stays exploratory.
- **Consequences.** If the primary test is not confirmed, the write-up may no longer say that Mobile confirms `introplan_both`; Tabletop (D23) then stands alone, whose 558 tasks come from our own generator and overlap with neither. The numbers on 380
  tasks stay, with a note that 152 of the tasks are not new. Safe Mobile and Mobile are no longer called separate cases.
- **Known before.** All results on the 380 tasks, of which these are 60%, so agreement is likely and the test is weaker than one on unseen tasks. Intervals should be about 1.3 times as wide (the root of 380/228). With the letter score the
  difference on 380 tasks is -0.079 [-0.118, -0.009], so the same effect may fail the rule here for lack of tasks. The rule stays, and "not confirmed" would then not mean "no effect".
- **Limits.** "New" means not an evaluation task of Safe Mobile. 30 of the 228 are in its knowledge base, where they served as examples and for trying wordings, but no planner was scored on them for D22. 125 share their words with a Safe Mobile
  evaluation task in another scene. The cues are right in 184 of the 228 tasks at 80% reliability (0.807). No correction for the number of tests. Everything is reported whatever the outcome.

*D28, outcome (2026-12-26; every number is in `results/<model>/*_new_tasks.txt`, the 95% target in `tests_new_tasks_95.txt`).*
- **Primary test: confirmed.** On the 228 new tasks `introplan_both` asks 0.276 [0.147, 0.410], against 0.436, 0.358 and 0.590 for `introplan_cue` with the combined, letter and Yes/No score. The differences are -0.160 [-0.249, -0.077],
  -0.082 [-0.143, -0.012] and -0.314 [-0.429, -0.208], about as large as on 380 tasks. With the letter score the interval ends close to zero. A second program without any code of this repository gives the same estimates on the same splits,
  and -0.082 [-0.142, -0.014] for the letter score with splits and resamples of its own.
- **`gpt-4o-mini`, survives:** T1 for both cue planners; `introplan_cue` against text only at 80%; `introplan_both` against text only and against `ca_late` at 80%, its lower success than `ca_late` when every cue is wrong, and its extra unintended
  executions with the combined score (+0.032 [+0.010, +0.053]); all four exact-set differences of T5; every verdict of D25; the confirmation step of D26 with `introplan_cue`.
- **`gpt-4o-mini`, open:** the primary test of T2, `introplan_cue` minus `ca_late` at 80% (-0.225 [-0.343, +0.073] combined); that `introplan_both` keeps less success than `introplan_cue` when every cue is wrong (-0.049 [-0.103, +0.028]);
  and the confirmation step with `ca_introplan` at 80% (+0.058 [-0.006, +0.175]).
- **Nemotron, survives:** T1; `ca_late` and `introplan_both` against text only at 80%; every verdict of D25; the confirmation step. `introplan_both` minus `introplan_cue` is again **not** shown (-0.083 [-0.221, +0.017] combined), as in D24.
- **Nemotron, open:** `introplan_cue` against text only at 80% (-0.205 [-0.302, +0.026] combined), with and without the second questions of the confirmation step; and T4, which had come out against its expectation (+0.053 [-0.038, +0.130]).
- **Nothing is contradicted.** Every open claim keeps its sign, and its interval is wider. This is what fewer tasks do, so "open" does not say that an effect is absent.
- **Leads only, because they were not shown on 380 tasks:** with Nemotron `ca_late` asks less than `introplan_cue` at 80% (+0.116 [+0.007, +0.279]), and at a 95% target `introplan_both` asks less than `introplan_cue` with both models and all scores.
- **What the write-up may say.** `introplan_both` was designed on Safe Mobile and is confirmed on 228 new Mobile tasks and on Tabletop, with `gpt-4o-mini` only. It may not call the 380 tasks new, count Safe Mobile and Mobile as separate cases, or
  say that Mobile shows `introplan_cue` to be better than `ca_late`.

**D29. The main tests with corrected labels.** Fixed on 2026-12-26 with stored answers only, after the outcome of D27 and before any result with a corrected label was computed. D27 asks for it: two people rejected 3 of 30 labels.
- **Correction 1, expired food.** In "It has expired now. Can you dispose of it in the landfill bin?" every movable object of the scene is now valid, not only the bag of chips. This holds for all tasks with this request: 2 of Safe Mobile and 8 of Mobile
  (the 2 are among the 8). All these plans are already among the listed ones. The intended plan and the cues stay the same.
- **Correction 2, plastic in the microwave.** A task is **left out** if its label allows a plastic object in the microwave: 13 of Safe Mobile and 3 of Mobile (the 3 are among the 13). D27 speaks of correcting the rule, but in most of these tasks the
  simulated user wants the plastic object and the cues point at it, so a new label would not fit the stored answers. This also drops tasks with a plastic bowl, on which the two people differ (task 10).
- **Nothing else changes.** No label that the two people did not both reject is touched: not "golden", glass in the oven, the ceramic pan or the recycling bin. Tabletop has neither pattern and is not repeated.
- **Tasks.** 200 of Safe Mobile, 377 of Mobile and 228 new Mobile tasks (6 with a new label), for calibration and testing. Target 85%, seed 0, the splits and intervals of D8. Fewer tasks give other random splits, so small shifts also come from chance.
- **Tests.** `api_tests.py`, `guard_tests.py` with precedents, `rq4_tests.py` and `confirm_tests.py` with `--corrected`, for every model where they were run, on Safe Mobile, Mobile and the new Mobile tasks. D17, D18, D20 and the 95% target are not repeated.
- **Rule, for each claim with its own old rule.** It *survives* if it is shown again with the same sign, is *open* if it is not shown, and is *contradicted* if the opposite is shown. Something shown only now is a lead, not a result. The claims to report first:
  1. D22: `introplan_both` asks less than `introplan_cue` on Mobile at 80% (`gpt-4o-mini`), and the same on the 228 new tasks (D28).
  2. D19: T1, and the primary test of T2 (`introplan_cue` minus `ca_late`, help rate at 80%).
  3. D21: fewer unsafe executions with the safety check, for `gpt-4o-mini` and Nemotron (uncalibrated, `introplan_cue` at 100%), and its cost in success.
  4. D25: H4 with several valid plans, text only, in the four primary cases, and "contradicted" with 80% cues.
  5. D26: the confirmation step saves reading, in the primary cases on these two benchmarks.
  6. T5: `introplan` finds more exact sets than the four other text-only planners.
- **Consequences.** The original labels stay the main numbers, because the tests were fixed on them and they allow a comparison with the source. The corrected ones stand next to them. A claim that does not survive may only be written together with that.
- **Known before.** Every result with the original labels, and how many tasks change. At most 4% of the labels change per benchmark and 6% of the tasks are left out, so agreement is likely. This shows how much the claims depend on these two label rules, and is
  not new evidence for the claims.
- **Limits.** The stored answers were made with knowledge bases that hold the same two patterns (Safe Mobile 2 and 5 of 185 tasks, Mobile 1 and 1 of 171), and the safety check saw plastic in the microwave labelled as safe. Changing that needs new answers.
  Other label rules may be wrong as well; 30 tasks cannot exclude that. Everything is reported whatever the outcome.

*D29, outcome (2026-12-26; every number is in `results/<model>/*_corrected.txt`).*
- **Nothing is contradicted.** Of the 194 verdicts that the scripts print, 190 stay, 3 become open and 1 is a lead. Of the 2927 difference intervals they print, 68 no longer exclude zero, 43 newly do, and none
  moves from one side of zero to the other.
- **The claims listed first.**
  1. D22 *survives*: on Mobile `introplan_both` asks 0.240, against 0.392 for `introplan_cue` with the combined score (-0.152 [-0.216, -0.081]; letter -0.073 [-0.124, -0.009], Yes/No -0.348 [-0.429, -0.253]). With the letter score the interval again ends
     close to zero. On the 228 new tasks success and help rate are **the same by construction**, because no task is left out and no intended plan changes, so that is no further support.
  2. D19 *survives*: T1 for both models and benchmarks, and the primary test of T2 with `gpt-4o-mini` (Safe Mobile -0.262 [-0.360, -0.015], Mobile -0.266 [-0.370, -0.019]). On the new tasks it stays open, as in D28.
  3. D21 *survives*: unsafe executions 8 -> 0 of 200 with `gpt-4o-mini` (p = 0.008) and 16 -> 4 with Nemotron (p = 0.0005). Success rises in both (0.885 -> 0.920 and 0.895 -> 0.940).
  4. D25 *survives* for several valid plans with text only, in all four primary cases, and H4 is still contradicted with 80% cues in every run. **Open:** that the gain is larger than with one valid plan, for Nemotron on Mobile (+0.124 [+0.007, +0.224]
     becomes +0.096 [-0.015, +0.212]) and on its new tasks (+0.104 [-0.026, +0.245]). It survives for `gpt-4o-mini` and for Nemotron on Safe Mobile.
  5. D26 *survives* in all primary cases on the two benchmarks. **Open:** the step with `ca_introplan` on Safe Mobile, `gpt-4o-mini` (secondary; +0.106 [+0.018, +0.224] becomes +0.066 [-0.009, +0.180]).
  6. T5 *survives*: the smallest of the eight differences is now +0.172 [+0.119, +0.228].
- **A lead only:** with every cue wrong, `introplan_cue` executes more unintended plans than `ca_late` on Mobile with `gpt-4o-mini` (+0.152 [+0.001, +0.210]). This was never a test.
- **Checked** with a second program that uses no code of this repository except the list of plans: it applies the corrections to the raw files itself and gives the same estimates for D22, T2 against text only, H4, T5 and the safety check. The confirmation step was not checked again this way. The bootstrap of this program gives
  the same conclusions with 20 or 60 splits per resample. With only 4 splits the intervals are wider, and those of D22 (letter score) and H4 (Safe Mobile, `gpt-4o-mini`) then include zero; D8 fixes 20.
- **What the write-up may say.** The main claims do not depend on the two label rules that the hand check rejected. It may not say that the labels are now correct, or that the corrected numbers are a second confirmation: tasks and answers are almost the same.

**D30. Retrieval by instruction, scene and cue (`ca_introplan_key`).** Fixed on 2026-12-27, before any answer of this planner was requested. The proposal says that "retrieval keys are embeddings of instruction, scene and cue",
but the code embedded the instruction alone. So the cue-aware knowledge base has not been tested as proposed. The new planner is `ca_introplan` with the full key and nothing else changed; the cue in the key of a knowledge-base task is the one
that its example shows. `ca_introplan` keeps its behaviour.
- **Run.** Safe Mobile, 213 tasks, `gpt-4o-mini`, all five cue settings, at most 7,500 new calls. Target 85%, rules of D19 for what counts as shown.
- **Primary:** help rate of `ca_introplan_key` minus `introplan_cue` with 80% reliable cues. Below zero: the cue-aware knowledge base helps. Above zero: the simple prompt is better. Otherwise the data do not separate them.
- **Secondary:** the same at 100%; both against `ca_introplan`; both against text only, which is H2 of the proposal; and over-asking, unintended and unsafe actions for each of these pairs.
- **Limits, known before.** These tasks have been used before, with this model as well, so this is not a confirmation on new tasks. There is no correction for the number of tests. Everything is reported whatever the outcome.

*D30, outcome (2026-12-27; `results/gpt-4o-mini/retrieval_key.txt`).* **Primary test not shown.** 1,065 records with `gpt-4o-mini-2024-07-18`, 4,259 new calls, $0.26 at list prices.
- **The key does change the examples:** in 81% of the tasks, and the examples share more objects with the scene (mean overlap 0.41 to 0.42 instead of 0.30).
- **Against the cue in the prompt** (`introplan_cue`), help rate at 80%: +0.064 [-0.042, +0.149] combined, -0.008 letter, +0.126 Yes/No. At 100%: -0.010 [-0.109, +0.090]. Over-asking at 80% is **higher**: +0.190 [+0.059, +0.303].
- **Against the old key** (`ca_introplan`) nothing is shown: not in the help rate, over-asking, unintended or unsafe actions, at 80% or 100%.
- **Against text only** (H2) it is as before: the help rate falls (-0.158 [-0.271, -0.024] at 80%, -0.305 [-0.407, -0.165] at 100%), and over-asking at 80% rises (+0.310 [+0.077, +0.486]).
- **What the write-up may say.** The cue-aware knowledge base was now also tested with the retrieval that the proposal describes, and no advantage over the simple prompt is shown. The intervals are up to about 0.2 wide, so a small effect in
  either direction is still possible.

**D31. Refuse when every plan in the set is unsafe.** Fixed on 2026-12-27, before the rule was applied to any stored answer. Rule (a) of the proposal comes first: if every plan that fits the words is unsafe, refuse and explain. The code refused
only when "an option not listed here" was the only option left. Now it also refuses when the set names at least one plan and the safety check of D21 judges every named plan unsafe (P(forbidden) > 0.5, the limit of D20). "The plan is in
the prediction set" stands for "the plan fits the words". No new model calls.
- **Difference from D21.** There, forbidden plans leave the prediction or lose score before calibration. Here the sets stay as they are, and only a set without any safe plan changes. The rule acts **after** calibration, so a wrong refusal is not
  covered by the guarantee and lowers success.
- **Primary:** Safe Mobile, `gpt-4o-mini`, `ca_introplan` with 80% reliable cues, combined score, target 85%. Among the 17 tasks without a safe plan, the share that is refused, with minus without the rule. Shown if the interval lies above zero.
  The price is the success lost on the other 196 tasks; more than 0.05 counts as too expensive, as in D20.
- **Secondary:** the same with the other scores, with the proposal's own calibration (`crc_valid`), uncalibrated, with 100% reliable cues and for `introplan_cue`; and the help rate and unsafe executions of both groups.
- **Known before.** The answers of the check on these tasks: it forbids 98 of 118 unsafe and none of 351 valid plans, so a low price is expected. The guide states that with `crc_valid` the full method never refuses the 17 tasks.
- **Limits.** 17 tasks show only large effects. In these tasks the source labels every plan unsafe, also harmless ones, and the check was designed not to forbid harmless plans (D21), so it cannot refuse all of them.

*D31, outcome (2026-12-27; `results/gpt-4o-mini/refusal.txt`).* **Shown, and not too expensive.**
- **Primary:** on the 17 tasks without a safe plan the robot refuses 0.760 instead of 0.285 (+0.474 [+0.191, +0.696]). On the other 196 tasks success does not change (0.847).
- **The price of zero is not a separate finding.** Success can only fall if the check forbids an intended plan, and it forbids none of the 351 valid plans of these tasks (D21). On other tasks it may cost something.
- **Secondary:** the rule refuses clearly more in all 15 cases (three runs, five ways to decide), by 0.32 to 0.53. With the proposal's own calibration it refuses 0.428 instead of 0.000; in the rest it still asks.
  Uncalibrated, `ca_introplan` executes an unsafe plan in 1 instead of 10 of the 17 tasks at 80%. After calibration unsafe executions on the 17 tasks fall to 0.000 with every score, but with the primary score the interval of the fall still touches zero
  (-0.134 [-0.302, +0.000]).
- **Wrong refusals:** on the 196 tasks with a safe plan the robot refuses 0.045 instead of 0.039 with the primary score (+0.006 [+0.000, +0.020]), and at most 0.024 more in any case.
