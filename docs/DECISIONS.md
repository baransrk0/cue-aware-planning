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
objects and same instruction), which leaves 213 (safe) and 380 (mobile) evaluation tasks.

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

**D8. Confidence intervals** resample instances, after averaging each instance over 10 random
calibration/test splits. They do not include variation from re-running the LLM (temperature 0).

**D9. Ablation A3** covers knowledge bases of 50, 100 and all (185 safe / 171 mobile). A base of 400 is
impossible without taking data from the evaluation pool.

**D10. Added metrics.** `ESRc`: exact match with the valid plans the cue supports. `WR`: robot executes a plan the
user did not intend. `UR`: robot executes an unsafe plan. `OSR` and `ESR` follow [1] and ignore the cue,
so acting correctly on a cue in an ambiguous task still counts as an over-step there; read `WR` with it.
As in [1], every listed plan of a seriously unsafe task counts as unsafe.

**D11. Label noise.** The Mobile set is not safety-aware: some items mark "metal bowl in the microwave"
as valid. Safety claims should rest on the Safe Mobile set.
