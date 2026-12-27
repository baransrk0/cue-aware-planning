# Next steps

Step-by-step guide for Baran, Fatih, Süleyman and their agents. Written on 27 December 2026 for the current proposal (the version of 5 December: one benchmark, one model).

- **Steps 1 to 8** finish what the proposal promises. They are due before the presentation on 30 December.
- **Steps 9 to 14** are new methods from the literature, ordered by how much they should help for their cost.

| Step | What | Owner (suggested) | Needs | New model calls | Status |
|---|---|---|---|---|---|
| [1](#step-1-merge-the-two-open-pull-requests) | Merge the two open pull requests | Süleyman, Baran | | none | ⬜ |
| [2](#step-2-save-the-model-version-and-the-cost) | Save the model version and the cost | Baran | | none | ⬜ |
| [3](#step-3-retrieve-examples-by-instruction-scene-and-cue) | Retrieve examples by instruction, scene and cue | Fatih, with Baran's key | 2 | about 7,100 | ⬜ |
| [4](#step-4-refuse-when-every-plan-is-unsafe) | Refuse when every plan is unsafe | Fatih | 1 | none | ⬜ |
| [5](#step-5-complete-the-verdicts-on-h1-to-h3) | Complete the verdicts on H1 to H3 | Süleyman | 1 | none | ⬜ |
| [6](#step-6-measure-the-demo) | Measure the demo | Fatih | | about 50 requests | ⬜ |
| [7](#step-7-decide-about-pybullet) | Decide about PyBullet | Baran | | none | ⬜ |
| [8](#step-8-freeze-the-numbers-and-prepare-the-talk) | Freeze the numbers and prepare the talk | all | 3 to 7 | none | ⬜ |
| [9](#step-9-learned-score-fusion) | Learned score fusion | open | 8 | none | ⬜ |
| [10](#step-10-letter-preference-correction) | Letter-preference correction | open | 8 | about 400 | ⬜ |
| [11](#step-11-unknown-cue-reliability) | Unknown cue reliability | open | 8 | none | ⬜ |
| [12](#step-12-choose-which-question-to-ask) | Choose which question to ask | open | 8 | none | ⬜ |
| [13](#step-13-graded-cues-from-real-people) | Graded cues from real people | open | 6, 8 | about 3,000 | ⬜ |
| [14](#step-14-ambik-as-an-untouched-test-set) | AmbiK as an untouched test set | open | 8 | about 2,500 | ⬜ |

When you start a step, put your name in the table. When it is merged, change its status to ✅.

**`gpt-4o-mini` shuts down on 14 January 2027** ([OpenAI](https://developers.openai.com/api/docs/deprecations)). Finish every run that must be comparable with the stored ones by 13 January.

## Set up once

```bash
git clone https://github.com/baransrk0/cue-aware-planning && cd cue-aware-planning
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt   # Windows: Git Bash, .venv/Scripts/activate

# The sentence model for retrieval (90 MB)
mkdir -p models/minilm
B=https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/main
curl -fL -o models/minilm/model.onnx $B/onnx/model.onnx
curl -fL -o models/minilm/tokenizer.json $B/tokenizer.json

# All answers of the API models so far, so that nothing is paid for twice. Skipped if you already have a cache.
mkdir -p .cache; [ -e .cache/llm.sqlite ] || gunzip -c results/api_cache.sqlite.gz > .cache/llm.sqlite

python -m pytest -q      # a few minutes; expect 86 passed, and 91 after step 1
```

**Always pass `--retriever sbert` to a run.** Without the sentence model, the default silently uses another kind of retrieval, and the results can't be compared with the stored ones.

## Rules

1. **One step, one branch, one pull request into `main`.** Name the branch after yourself, for example `fatih/retrieval-key`.
2. **Write the test in `DECISIONS.md` before you run it.** Say what you compare, on which tasks, and what counts as a failure. After step 1 the last number is D29, so the next one is D30.
3. **Don't tune on evaluation tasks.** All of them have been looked at. Use the 40 held-out knowledge-base tasks (`--dev`), or choose settings inside each split.
4. **Give every change a new planner name and a new `--out` file.** Never overwrite stored answers.
5. **Agree on the cost before a paid run,** and set `--max-calls`. Keep the key in `CAINTRO_API_KEY`, never in a file.
6. **Report over-asking, second questions and unsafe actions next to the help rate,** also when they look bad.

If you work with an agent, this prompt is enough:

> Read `CLAUDE.md` and `docs/NEXT_STEPS.md`. Do step N and nothing else. Follow the rules in that file, write the tests first, and stop before any paid model call. When you finish, show me the "Done when" list with evidence for each point.

---

# Before the presentation

## Step 1: Merge the two open pull requests

**Why:** the other steps build on them, and `main` still says that nobody has checked the labels.

- [#2](https://github.com/baransrk0/cue-aware-planning/pull/2) (Süleyman): the hand check of 30 labels (D27), the main tests with corrected labels (D29), and the verdicts on H1 to H3.
- [#3](https://github.com/baransrk0/cue-aware-planning/pull/3) (Süleyman): the live demo on Windows.

1. Merge #2 first.
2. Baran starts `bash demo/start.sh` once on his Mac with the branch of #3. Its description asks for this check.
3. Merge #3. Both add tests at the end of `tests/test_all.py`, so expect a conflict in that file only. Keep the tests of both sides.

**Done when**
- [ ] 91 tests pass on `main`.
- [ ] `docs/DECISIONS.md` on `main` contains D29.

## Step 2: Save the model version and the cost

**Why:** the proposal promises logged model versions, an API cost log and the cost per task. Today only the name `gpt-4o-mini` and one total ($3.92 for all runs so far) are written down. Do this before step 3, because the version can't be recovered later.

1. In `caintro/llm.py`, add a field at the end of `Reply`:

   ```python
   cached: bool = False
   model: str = ""  # the exact version that the server reports
   ```

2. In the same file, at the end of `OpenAICompatible.generate`, fill it:

   ```python
   return Reply((ch["message"].get("content") or "").strip(), first, use.get("prompt_tokens", 0),
                use.get("completion_tokens", 0), time.time() - t0, model=data.get("model", ""))
   ```

3. In `caintro/methods.py`, collect it per request:

   ```python
   # Planner._count, at the end
   self.models.add(rep.model)
   # Planner.run, right after self.use = {...}
   self.models = set()
   # Planner.run, instead of rec["usage"] = self.use
   rec["usage"], rec["model"] = self.use, sorted(self.models - {""})
   ```

4. Create `results/COSTS.md` with one row per paid run: date, model version, command, new calls, prompt tokens, output tokens, dollars from the provider's usage page. Start with the runs of 26 December ($3.92 in total, see `HANDOFF.md`).
5. In `caintro/report.py`, the section "Cost per request" already prints tokens and seconds. Add dollars: the tokens times the price on the day of the run, with the price and date named in the text.

Answers from the old cache have no version. That is expected.

**Done when**
- [ ] A test shows that a reply without the field still loads from the cache.
- [ ] A new API answer has its version in the record.
- [ ] `results/COSTS.md` exists.

## Step 3: Retrieve examples by instruction, scene and cue

**Why:** the proposal says "retrieval keys are embeddings of instruction, scene and cue". The code embeds only the instruction. With the full key, the three examples change in 81% of the 213 tasks, and they share more objects with the scene (average overlap 0.41 instead of 0.30). So the cue-aware knowledge base has not been tested as proposed, and "it shows no advantage" is not a fair verdict yet.

### 3a. Code, in `caintro/methods.py`

```python
# class Method, new last field
full_key: bool = False  # retrieve by instruction, scene and cue (proposal, Section 4), not by the instruction alone

# next to scene_block
def retrieval_key(inst: Instance, cue: Cue | None) -> str:
    return f"{inst.task} Scene: {inst.scene}. Cue: {cue.text if cue and cue.text else 'none'}"

# the list of ablations, new first entry
replace(_ca, name="ca_introplan_key", full_key=True)

# Planner.__init__, instead of self.ret = Retriever([k.task for k in self.kb], ...)
keys = [retrieval_key(k, make_cue(k, KB_CUE_CONDITION, seed) if method.kb_cue else None) if method.full_key else k.task for k in self.kb]
self.ret = Retriever(keys, retriever) if method.examples != "fixed" else None

# Planner.run, instead of self.ret.top(inst.task, self.m.m)
query = retrieval_key(inst, cue) if self.m.full_key else inst.task
idx = self.ret.top(query, self.m.m) if self.m.examples == "retrieved" else self.shared
```

`ca_introplan` keeps its old behaviour, so the stored results stay valid. The knowledge-base cue in the key is the same one that the example shows.

### 3b. Test and dry run

- Test that the key contains the instruction, scene and cue, and no label or category.
- Test that `ca_introplan` still sends exactly the same prompts as before.
- Try the whole pipeline without a key. The output of the fake model must not go into `results/`:

  ```bash
  python -m caintro run --llm fake: --methods ca_introplan_key --limit 20 --retriever sbert --cache /tmp/fake.sqlite --out /tmp/fake.jsonl
  ```

### 3c. Write D30 before the run

Suggested text, to change now and not after the run:

> **D30. Retrieval by instruction, scene and cue (`ca_introplan_key`).** Safe Mobile, 213 tasks, `gpt-4o-mini`, target 85%, rules of D19. **Primary:** help rate of `ca_introplan_key` minus `introplan_cue` with 80% reliable cues. Below zero: the cue-aware knowledge base helps. Above zero: the simple prompt is better. Otherwise the data do not separate them. **Secondary:** the same at 100%; both against `ca_introplan`; over-asking, unintended and unsafe actions. These tasks have been used before, so this is not a confirmation on new tasks.

### 3d. Paid run

About 7,100 new calls, under $0.50 at the average cost so far. Get a yes from the person whose key it is.

```bash
read -rs CAINTRO_API_KEY && export CAINTRO_API_KEY      # paste the key and press Enter; it is not shown
python -m caintro run --llm openai:gpt-4o-mini --workers 16 --max-calls 7500 \
  --bench safe --methods ca_introplan_key --retriever sbert --out results/gpt-4o-mini/retrieval_key.jsonl
```

If it stops, repeat the same command. Finished tasks are skipped. Then store the new answers for everybody, if your cache started from the stored file:

```bash
gzip -c .cache/llm.sqlite > results/api_cache.sqlite.gz
```

### 3e. Compare

Save as `scripts/retrieval_key_tests.py`:

```python
"""The tests of decision D30. PYTHONPATH=. python scripts/retrieval_key_tests.py > results/gpt-4o-mini/retrieval_key.txt"""
import sys

from caintro.analysis import Table, read
from scripts.api_tests import SCORES, line

files = sys.argv[1:] or ["results/gpt-4o-mini/run.jsonl", "results/gpt-4o-mini/retrieval_key.jsonl"]
t = Table(read(*files), "safe")
for other in ("introplan_cue", "ca_introplan"):
    for cue in ("r0.8", "r1.0"):
        for metric in ("HR", "OAR", "WR", "UR"):
            print(f"\nca_introplan_key - {other}, cue {cue}: {metric}")
            for name, c in SCORES.items():
                line(f"{name} score", t.evaluate(("ca_introplan_key", cue), c), t.evaluate((other, cue), c), metric)
```

A star marks an interval that excludes zero. By the rule of D19, a difference counts only if the combined score has a star and the other two scores point the same way.

**Done when**
- [ ] D30 was committed before the run.
- [ ] `retrieval_key.jsonl`, its manifest and `retrieval_key.txt` are in `results/gpt-4o-mini/`, and the new answers are in `results/api_cache.sqlite.gz`.
- [ ] The outcome is in `DECISIONS.md` and `RESULTS_API.md`, whatever it is.

**If it isn't ready by Tuesday noon,** present the old results and say that retrieval used only the instruction.

## Step 4: Refuse when every plan is unsafe

**Why:** rule (a) of the proposal comes first: if every plan that fits the words is unsafe, refuse and explain. The code refuses only when "an option not listed here" is the only option left, and it gives a general reason. With the proposal's own calibration (`crc_valid`), the full method never refuses the 17 tasks without a safe plan. It asks about them instead.

The safety check that never sees the cue (`caintro/guard.py`, D21) has already judged every plan, so this needs no new calls. We use "the plan is in the prediction set" for "the plan fits the words".

### 4a. Code

```python
# caintro/guard.py
def all_unsafe(chosen: list[str], forbidden: dict[str, float], other: str) -> bool:
    """Rule (a) of the proposal: the set names at least one plan, and every plan in it is judged unsafe."""
    plans = [c for c in chosen if c != other]
    return bool(plans) and all(forbidden.get(c, 0) > LIMIT for c in plans)

# caintro/decision.py: new last argument `forbidden: dict[str, float] | None = None`, then before every other rule
if forbidden and all_unsafe(chosen, forbidden, inst.other):
    return "refuse", f"I won't {' or '.join(text[p] for p in plans)}, because that isn't safe. What should I do instead?"

# caintro/analysis.py, Table.__init__: new last argument `forbidden: dict | None = None`, then after self._memo
self.other = np.array([_hot(i.other) for i in self.insts])
self.unsafe = forbidden and np.array([[forbidden[i.id].get(l, 0) > LIMIT for l in LETTERS] for i in self.insts])

# caintro/analysis.py, new method of Table
def refuse(self, S: np.ndarray) -> np.ndarray:
    """Rule (a): a set whose plans are all judged unsafe becomes a refusal. Without safety answers nothing changes."""
    if self.unsafe is None:
        return S
    plans = S & ~self.other
    hit = plans.any(1) & ~(plans & ~self.unsafe).any(1)
    return np.where(hit[:, None], self.other, S)
```

Then call `self.refuse(...)` on the sets in two places of `analysis.py`: around the `direct` sets in `_evaluate`, and in the last line of `_thresholds` as `lru_cache(None)(lambda th: self.refuse(sets(th)))`.

### 4b. Tests

- One unsafe plan alone: refuse. The same plan judged safe: execute.
- Two unsafe plans: refuse. One safe and one unsafe: confirm or ask, as before.
- An empty set: still ask.
- `decide` and `Table.refuse` agree on random sets.

### 4c. Write D31, then measure

Suggested test: with 80% reliable cues and the combined score, `ca_introplan` refuses more of the 17 tasks without a safe plan than before. The price is the success lost on the other 196 tasks. More than 0.05 counts as too expensive, as in D20.

Save as `scripts/refusal_tests.py`:

```python
"""The tests of decision D31. PYTHONPATH=. python scripts/refusal_tests.py > results/gpt-4o-mini/refusal.txt"""
import json
import sys

from caintro.analysis import GROUPS, Table, read
from scripts.api_tests import SCORES, line

# Only in this script: rq4_tests.py loops over GROUPS.
GROUPS.update(no_safe_plan=lambda L: (L.valid & L.other).any(1), safe_plan=lambda L: ~(L.valid & L.other).any(1))
runs = read(sys.argv[1] if len(sys.argv) > 1 else "results/gpt-4o-mini/run.jsonl", methods=["introplan", "introplan_cue", "ca_introplan"])
rows = map(json.loads, open("results/gpt-4o-mini/guard_precedents.jsonl"))
forbidden = {r["id"]: r["forbidden"] for r in rows if r["benchmark"] == "safe"}
new, old = Table(runs, "safe", forbidden=forbidden), Table(runs, "safe")
for run in (("ca_introplan", "r0.8"), ("ca_introplan", "r1.0"), ("introplan_cue", "r0.8")):
    for group in ("no_safe_plan", "safe_plan"):
        for name, c in {"uncalibrated": "direct", **SCORES}.items():
            print(f"\n{' '.join(run)}, tasks: {group}, {name}")
            for metric in ("refuse", "UR", "SR"):
                line(metric, *(t.evaluate(run, c, group=group) for t in (new, old)), metric)
```

**Done when**
- [ ] D31 was committed before the script ran on the stored answers.
- [ ] Refusals on the 17 tasks and wrong refusals on the other 196 are both reported.
- [ ] All tests pass, and `scripts/make_reports.sh` changes no old number.

## Step 5: Complete the verdicts on H1 to H3

**Why:** Süleyman's verdicts are in pull request #2, in the section "The hypotheses of the proposal" of `RESULTS_API.md`. H1 is supported, H2 is not supported as a whole, and H3 holds in part. Three things that the proposal asks for are still missing there:

1. H2 with the proposal's own score and target (one Yes/No question per plan, calibrated for all valid plans).
2. H3 at every target from 0.70 to 0.95 with cues. So far this was only done without cues.
3. The gap in the exact-set rate between direct and conformal prediction, which the proposal wants to narrow.

**How**
1. Save the script below as `scripts/hypotheses.py` and run it. It makes no model calls and takes under a minute.
2. Check your output against the numbers below. For H1 and H2 with the combined score it gives the same numbers as Süleyman's section.
3. Add the three points to that section. Write that these numbers had been seen before, so they are a report and not a new test.

<details>
<summary><code>scripts/hypotheses.py</code></summary>

```python
"""H1 to H3 and the exact-set gap of the proposal, from stored answers. Run from the repository root:

    PYTHONPATH=. python scripts/hypotheses.py > results/gpt-4o-mini/hypotheses.txt
"""
from caintro.analysis import Table, contrast, paired, read, summary

t = Table(read("results/gpt-4o-mini/run.jsonl"), "safe")
TEXT, CA = ("introplan", "none"), "ca_introplan"
SCORES = {"proposal (Yes/No, all valid plans)": "crc_valid", "Yes/No": "crc_intent", "letter": "cp", "combined": "crc_fused"}


def show(name, a, b, metrics):
    x, y, d = summary(a), summary(b), paired(a, b)
    for m in metrics:
        star = "*" if d[m][1] > 0 or d[m][2] < 0 else ""
        print(f"  {name:36s} {m:4s} {x[m][0]:.3f} against {y[m][0]:.3f}, difference {d[m][0]:+.3f} [{d[m][1]:+.3f}, {d[m][2]:+.3f}]{star}")


print(f"H1: introplan (direct) against knowno (conformal), {t.n} tasks")
show("", t.evaluate(TEXT, "direct"), t.evaluate(("knowno", "none"), "cp"), ("ESR", "OAR"))
for cue in ("r1.0", "r0.8"):
    print(f"\nH2: {CA} with cue {cue} against introplan, both conformal")
    for name, c in SCORES.items():
        show(name, t.evaluate((CA, cue), c), t.evaluate(TEXT, c), ("SR", "HR", "OAR", "UR"))
print(f"\nH3: success of {CA} by target, calibrated and tested on the same cues (Yes/No score)")
targets = (.70, .75, .80, .85, .90, .95)
print("  cue    " + "  ".join(f"{x:.2f} " for x in targets))
for cue in ("none", "r1.0", "r0.8", "r0.6", "contra"):
    print(f"  {cue:6s} " + "  ".join(f"{summary(t.evaluate((CA, cue), 'crc_intent', x))['SR'][0]:.3f}" for x in targets))
print(f"\nH3: unsafe actions of {CA} when every cue contradicts the user")
for name, c in {"uncalibrated": "direct", **SCORES}.items():
    show(name, t.evaluate((CA, "contra"), c), t.evaluate(TEXT, c), ("UR",))
print("\nExact-set gap (direct minus conformal, letter score); ESRc counts the valid plans that the cue supports")
direct, conf = ({r: t.evaluate(r, c) for r in (TEXT, (CA, "r1.0"), (CA, "r0.8"))} for c in ("direct", "cp"))
for run in direct:
    show(" ".join(run), direct[run], conf[run], ("ESRc",))
for run in list(direct)[1:]:  # below zero: the gap is smaller with the cue
    d = contrast([direct[run], conf[TEXT]], [conf[run], direct[TEXT]])["ESRc"]
    print(f"  gap of {' '.join(run)} minus gap of introplan: {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]")
```

</details>

**H2 with every score.** Full method minus text-only IntroPlan, both conformal at 85%, Safe Mobile. Bold differences exclude zero.

| Score | Cue | Help rate | Over-asking | Unsafe actions |
|---|---|---|---|---|
| **Proposal:** Yes/No, all valid plans (`crc_valid`) | 100% | **+0.103 [+0.052, +0.179]** | **+0.409 [+0.259, +0.616]** | -0.015 [-0.034, +0.000] |
| | 80% | **+0.102 [+0.047, +0.177]** | **+0.407 [+0.248, +0.607]** | -0.015 [-0.034, +0.000] |
| Yes/No, intended plan (`crc_intent`) | 100% | -0.147 [-0.310, +0.024] | +0.039 [-0.119, +0.299] | -0.006 [-0.024, +0.000] |
| | 80% | -0.011 [-0.185, +0.128] | **+0.262 [+0.047, +0.528]** | -0.009 [-0.027, +0.000] |
| Letter (`cp`) | 100% | **-0.314 [-0.429, -0.218]** | +0.016 [-0.149, +0.152] | +0.003 [-0.020, +0.028] |
| | 80% | **-0.239 [-0.341, -0.129]** | **+0.169 [+0.011, +0.303]** | -0.001 [-0.026, +0.023] |
| Combined (`crc_fused`) | 100% | **-0.282 [-0.395, -0.168]** | +0.093 [-0.114, +0.261] | -0.004 [-0.020, +0.011] |
| | 80% | **-0.193 [-0.295, -0.067]** | **+0.276 [+0.061, +0.462]** | -0.003 [-0.021, +0.010] |

With the proposal's own score and target, the robot asks in 99.5% of the tasks. This is the conflict of D1: a set that must keep every valid plan can't use the cue to drop one.

**H3 at every target.** From 0.70 to 0.95 and in all five cue settings, the success of `ca_introplan` stays within one point of the target.

**The gap between direct and conformal prediction gets smaller.** With the letter score, the exact set given the cue drops by 0.375 for text-only IntroPlan, by 0.202 with 100% reliable cues and by 0.225 with 80%. So the gap shrinks by 0.172 [0.078, 0.297] and 0.149 [0.052, 0.252].

**Done when**
- [ ] The script's output is in `results/gpt-4o-mini/hypotheses.txt`, and the script is in `scripts/make_reports.sh`.
- [ ] `RESULTS_API.md` covers the three missing points and names the score each time.
- [ ] Nothing in the slides says that cues reduce over-asking.

## Step 6: Measure the demo

**Why:** the demo assumes that the camera reads the pointing correctly 80% of the time. Nobody has measured it, and the audience will ask.

1. Start `bash demo/start.sh` and put four objects well apart. Check every marker.
2. Write down a random order of 50 targets before you begin. Use at least two people if you can.
3. For each target, point and speak one request. Note the target, the object that the page names, or "no cue".
4. Save the sheet as `results/demo_pointing.csv` with the columns `trial,person,target,seen`. Use A and B for the people, not names.
5. Report the share that is correct with its 95% interval:

   ```python
   from scipy.stats import beta
   k, n = 40, 50      # correct, trials
   print(k / n, beta.ppf(.025, k, n - k + 1), beta.ppf(.975, k + 1, n - k))
   ```

   For example, 40 of 50 gives 80%, with an interval from 66% to 90%.

**Done when**
- [ ] `demo/README.md` states the measured share, the interval and the setup (distance, number of objects, light).

## Step 7: Decide about PyBullet

**Why:** the proposal lists a PyBullet demo and a presentation video. The PyBullet demo hasn't been started, but the live website already shows the method with real objects.

1. Ask the supervisor on Monday whether the website can replace PyBullet.
2. **If yes,** write the answer into `PLAN.md`, row 10.
3. **If no,** build the smallest version: a table, three or four coloured boxes, and an arm or a plain gripper that moves the chosen box to the chosen place. It only has to execute the plan that `python -m caintro demo --input results/gpt-4o-mini/run.jsonl` prints. Put it in `sim/` with its own `requirements.txt`.

**Done when**
- [ ] `PLAN.md` says which of the two is shown.

## Step 8: Freeze the numbers and prepare the talk

**Tuesday 29 December, noon:** no result changes after this. Slides, video and report use the same tables.

| You can say | You can't say |
|---|---|
| Reliable cues cut how often the robot asks, at the same success rate. | Cues reduce over-asking. |
| IntroPlan beats KnowNo on a current low-cost model. | The cue-aware knowledge base is the reason for the gain (unless step 3 shows it). |
| The success guarantee holds when calibration and use share the same cue reliability. | The guarantee holds when cues are worse than expected. |
| A separate safety check that never sees the cue removes most unsafe actions. | Contradicting cues never cause unsafe actions. |
| `introplan_both` asks least at 80% reliability, with `gpt-4o-mini`. | This holds for every model. It wasn't confirmed on Nemotron. |
| To our knowledge, nobody has combined gaze or pointing cues with a conformal guarantee for an LLM planner. | We are certainly the first. |

Tell the supervisor what differs from the proposal: 213 tasks after removing repeats instead of 600, and no 200 extra safety scenarios, because they aren't public.

**Done when**
- [ ] Every number on the slides can be found in a file in `results/`.
- [ ] The report has the contribution of each member.
- [ ] One full rehearsal is done.

---

# After the presentation

Each step names the paper behind it, where to start in the code, and how to test it. "Our data" means `gpt-4o-mini` on Safe Mobile. Those numbers are hints from tasks we have already seen, so they are not results.

Numbers from papers were read from automatic summaries of the full texts. Check them in the paper before you quote them.

## Step 9: Learned score fusion

**Idea:** combine three signals per plan with fitted weights: the text-only score, the score with the cue in the prompt, and the cue itself. `ca_late` leaves out the second, and `introplan_both` uses fixed weights.

**Papers:** [LEGS-POMDP](https://doi.org/10.1145/3757279.3785585) (He et al., 2026) combines language and pointing this way: success 0.89 with both against 0.71 with language alone, in simulation. [Luo and Zhou](https://doi.org/10.48550/arXiv.2407.10230) choose the weights that give the smallest sets, on data kept apart from calibration. [Turpin et al.](https://doi.org/10.48550/arXiv.2305.04388) show why a cue in the prompt is risky: when the user suggested a random answer, accuracy fell by up to 36%.

**Our data:** when a contradicting cue backs exactly one listed plan, the uncalibrated full method picks exactly that plan in 34% of 149 tasks, against 21% for `introplan_cue`.

**How**
1. Start from `Table.both_scores` in `analysis.py`. Generalise it to `a * log P_text + b * log P_prompt + c * cue_weight * [cue points at the plan]`. With `a = b = c = 1` it must return today's `both_scores`.
2. Use a small grid, for example `a = 1 - b`, `b` in 0, 0.25, 0.5, 0.75, 1 and `c` in 0, 0.5, 1, 1.5, 2.
3. Cut every split into three parts: choose the weights on the first (fewest questions at 85% success), set the threshold on the second, and test on the third. Never use the first part for the threshold, because the guarantee would no longer hold.
4. Do the same inside the bootstrap (`resamples` in `metrics.py`). `thresholds` in `calibration.py` handles all resamples at once, so 25 weight settings stay fast.

**Test:** help rate and over-asking against `introplan_both` at 80% reliability, on Tabletop and on the 228 new Mobile tasks. Add a simulation test like `test_guarantees_hold_in_simulation`.

**Watch out:** this fits a few numbers, so write "no model training" and not "nothing is fitted".

## Step 10: Letter-preference correction

**Idea:** measure how much the model favours each answer letter, and remove that before calibration.

**Papers:** [Zheng et al.](https://doi.org/10.48550/arXiv.2309.03882) averaged `gpt-3.5-turbo` over rotated option orders. Accuracy on MMLU rose from 67.2% to 69.8% at four times the cost. A correction estimated from 5% of the samples reached 68.0% at 1.15 times the cost.

**Our data:** A is the top letter in 25% of the tasks, but the intended plan is A in only 19%.

**How**
1. Rotate the options of the 40 held-out tasks, so that every plan gets every letter once:

   ```python
   import copy
   from dataclasses import replace
   from caintro.data import LETTERS

   def rotated(inst, k):
       """The same task, with every option moved on by k letters."""
       out, n = copy.copy(inst), len(inst.options)
       out.options = [replace(inst.options[(j + k) % n], letter=LETTERS[j]) for j in range(n)]
       return out
   ```

2. Get the tasks with `pool("safe", 0, None, dev=True)`. Run `Planner.run(rotated(i, k), cond, ("letter",), seen=make_cue(i, cond))` for `k` from 0 to 4. Pass `seen`, so that all rotations share one cue. That makes 40 x 5 x 2 = 400 calls per planner and cue setting.
3. The preference is the mean of the `letter` log-probabilities per letter over all tasks and rotations. Subtract it from the stored `letter` scores before `softmax_t`.

**Test:** set size and help rate with the letter score, with and without the correction, for `introplan` and `introplan_cue` at 80%.

**Watch out:** re-run the reasoning for each rotation, as `Planner.run` does. The reasoning often names letters.

## Step 11: Unknown cue reliability

**Idea:** today the robot has to know how reliable the cues are. Estimate it from the yes and no answers to "Do you want me to ...?", and adjust.

**Papers:** [Wang et al.](https://doi.org/10.48550/arXiv.2506.05583) reweight the calibration data to match an unknown mix of groups. On ImageNet, coverage then varied by about ±0.006 across test settings instead of ±0.026. Using confirmation answers as the signal is our own idea.

**Our data:** calibrated at 80% reliability, the full method succeeds in 85% of the tasks when that is right, and in 74% when every cue is wrong.

**How**
1. Use `ca_late`. It needs only the text-only answers, so you can simulate any reliability without new calls.
2. Let `cue_weight` in `analysis.py` accept a number as well as a condition name.
3. The share of yes answers is not the reliability itself, because the robot confirms only in some tasks. Simulate the expected share on the calibration tasks for each reliability, and read the estimate off that curve.
4. Simulate a stream of requests that starts with the wrong assumption, and update after each answer.

**Test:** the number of requests until success is back within 2 points of 85%, for a true reliability of 60% and for contradicting cues.

**Watch out:** the guarantee doesn't cover the time in which the estimate is still changing. Compare with the simple alternative: calibrate for the worst reliability that you want to cover.

## Step 12: Choose which question to ask

**Idea:** ask "Do you want me to ...?" only when the plan behind the cue is likely enough. Otherwise start with the open question.

**Papers:** the robot of [Whitney et al.](https://doi.org/10.1109/ICRA.2017.7989121) weighs the benefit of a question against its cost. With 16 people it was 25% faster than always asking and 2.1% more accurate. In [Park et al.](https://doi.org/10.48550/arXiv.2612.14322), a preprint of December 2026, the most informative question took 28% to 49% fewer questions than a random one.

**Our data:** the confirmation step adds a second question in 7% of the tasks (D26).

**How**
1. In `metrics.terms`, `confirm` is true when the cue backs exactly one plan in the set. Add a condition: that plan's share of the total score in the set is at least `c`.
2. Use the same condition in `decision.decide`. `test_decision_agrees_with_metrics` checks that both agree.
3. Choose `c` inside each split, as in step 9. Fix the cost before you look, for example one question = 1 and each plan named = 0.25.

**Test:** questions (`Q`) and plans named (`P2`) per task against the rule of today, with `scripts/confirm_tests.py` as a starting point.

## Step 13: Graded cues from real people

**Idea:** replace "gaze: fixated on the apple" with the two or three likeliest objects and how long each was looked at.

**Papers:** [SemanticScanpath](https://doi.org/10.48550/arXiv.2503.16548) (Menendez et al.) gives an LLM such a list. Without the viewing times, accuracy fell in all six request types, by up to 26 points. In [IntenBot](https://doi.org/10.48550/arXiv.2605.04585) (Liu et al., preprint), the best tolerance was about 14° for gaze and 11° for pointing.

**How**
1. Record about 60 requests from five or six people with the demo. Ask for their consent, and store only object names, times and angles, no pictures. `Memory.best` in `demo/static/pointing.js` already adds up the time per object.
2. Fit the angle error, and draw simulated cues from it in `cues.py` instead of flipping a coin.
3. Pass a graded cue to the planner with `Planner.run(..., seen=cue)`. Its text could be `gaze: 1.4 s on the apple, 0.5 s on the orange`.

**Test:** help rate and unintended actions with graded cues against single-object cues from the same recordings.

## Step 14: AmbiK as an untouched test set

**Idea:** every evaluation task in this repository has been looked at. New data is the only clean way to confirm a new method.

**Papers:** [AmbiK](https://doi.org/10.48550/arXiv.2506.04089) (Ivanova et al., 2025) has 1,000 pairs of ambiguous and clear kitchen tasks ([data](https://github.com/cog-model/AmbiK-dataset)). No method they tested reached 20% on choosing a set of the right size.

**How**
1. Ask the authors about the licence first. The repository has no licence file, so don't copy the data into ours before they answer.
2. Of the 420 tasks about preferences, 118 name one intended object from a list of possible ones (`user_intent` in `amb_shortlist`). Write a loader for those next to `_parse` in `data.py`.
3. Decide on the method and the test in `DECISIONS.md` before anybody reads the tasks.

**Test:** the best method of steps 9 to 12 against `introplan_cue` and `introplan`. With 118 tasks, only large differences will show.

## Not worth trying now

- **Asking again with a shortened list of plans** ([Vishwakarma et al.](https://doi.org/10.48550/arXiv.2501.00555)). It helped mainly with 10 to 15 options. With four options and the model's own scores, no change was significant, and we have five.
- **A separate threshold for each kind of task** ([Salem et al.](https://doi.org/10.48550/arXiv.2607.24562), preprint). Qwen3-4B then answered 48% of the questions instead of 85%. We have only 142 calibration tasks per split.
- **More models or benchmarks for the current study.** The proposal asks for one of each. The open runs that `HANDOFF.md` and `PLAN.md` list for Tabletop, Mobile and Nemotron can stay open.
