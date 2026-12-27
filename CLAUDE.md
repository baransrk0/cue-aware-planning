# CA-IntroPlan
Training-free, cue-aware, calibrated LLM planning. Start with `docs/NEXT_STEPS.md` (next work) and `docs/HANDOFF.md` (state). Read `docs/PLAN.md` (steps, status) and
`docs/DECISIONS.md` (choices that differ from the proposal) before changing anything.

- Tests: `python -m pytest -q` (offline, no model, no key).
- Run: `python -m caintro --help`. Never call a paid API without the user's explicit go-ahead.
- API keys come from environment variables only. Never write one to a file, a log or a commit.
- `FakeLLM` output is for tests only and must never appear in `results/` or the report.
- Local models must be under 5 GB.
- Agents: the main session acts as **orchestrator** and uses `planner`, `developer`, `tester`.
  Use an agent only when a fresh context helps; small edits are done directly to save credits.
