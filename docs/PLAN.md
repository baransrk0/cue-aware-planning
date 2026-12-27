# Plan

Source: YZV406E proposal, "Cue-Aware Introspective Planning". RQ numbers are the proposal's.
Status: ✅ done and tested, 🔶 done on a small local model only, ⬜ open.

| # | Step | Serves | Acceptance check | Status |
|---|---|---|---|---|
| 1 | Load benchmarks, remove repeats, build labelled candidate plans | all | `test_options_and_labels`, `test_no_duplicates_or_leakage` | ✅ |
| 2 | Cue simulator (r = 1.0, 0.8, 0.6, none, contradicting) and released cue files | RQ2, RQ3 | `test_cue_reliability`; `python -m caintro cues` | ✅ |
| 3 | LLM client: local GGUF, any OpenAI-compatible API, cache, call limit, sampling fallback | all | `test_sampling_fallback`; `python -m caintro check` | ✅ |
| 4 | Baselines: Prompt Set, +CoT, Retrieval-Q-CoT, Auto-CoT, KnowNo, IntroPlan | RQ1 | `test_end_to_end_resume_and_report` | ✅ |
| 5 | Cue-aware knowledge base and CA-IntroPlan | RQ2 | `test_calibration_and_test_prompts_are_built_alike_and_hide_labels` | ✅ |
| 6 | Calibration: single-label CP, option-wise CRC, power set | RQ3, RQ4 | `test_crc_matches_definition`, `test_guarantees_hold_in_simulation` | ✅ |
| 7 | Decision rule, metrics, paired bootstrap | all | `test_metric_definitions`, `test_decision_agrees_with_metrics` | ✅ |
| 8 | E1-E4 and ablations on a free local model | all | `scripts/make_reports.sh` rebuilds `results/` | 🔶 E1-E4 and ablations done on Safe Mobile; open: `ca_introplan` on tasks 121-213, baselines on 61-213, ablations at 100% reliable cues |
| 9 | E1-E4 on `gpt-4o-mini`, plus a second and third model | all | `RESULTS_API.md`; tests in D19 to D24 | ✅ `gpt-4o-mini` on all benchmarks (Tabletop without `ca_introplan` and the other text-only planners); Nemotron on Safe Mobile and Mobile (Mobile without `ca_introplan`); `gpt-6-luna` on Safe Mobile |
| 9b | Safety check without the cue; planner that uses the cue twice | RQ2, RQ3 | `test_guard_never_sees_the_request_or_the_cue_and_acts_as_stated`, `test_both_scores_by_hand` | ✅ |
| 10 | PyBullet demonstration (the current proposal no longer calls it optional) | video | step 7 of `NEXT_STEPS.md` | ⬜ |
| 11 | Live website: real objects, camera pointing, speech, choice of model | video | `demo/README.md`; run `demo/start.sh` | 🔶 first version, not yet tried with a real camera and microphone; open: robot voice |

## Workflow
`planner` proposes steps, `orchestrator` checks them against the proposal, `developer` implements and
pushes a feature branch, `tester` verifies without seeing the developer's reasoning.
Definitions are in `.claude/agents/`. Start with `claude --agent orchestrator`.
