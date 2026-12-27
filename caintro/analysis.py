"""Turns stored planner records into calibrated prediction sets, tables and paired comparisons."""
from __future__ import annotations

import json
from collections import defaultdict
from functools import cached_property, lru_cache
from pathlib import Path

import numpy as np

from .calibration import cp_threshold, crc_threshold, predict, softmax_t, thresholds
from .cues import CONDITIONS, cue_valid, make_cue
from .data import LETTERS, load
from .guard import LIMIT
from .metrics import METRICS, RESPLITS, Labels, Tally, contrast, paired, resamples, summary, terms

# name -> (score, loss). With one label, "cp" and "any" give the same sets on the same score.
RULES = {"cp": ("letter", "cp"), "crc_intent": ("option", "any"), "crc_fused": ("fused", "any"), "crc_valid": ("option", "fraction"),
         "crc_valid_letter": ("letter", "fraction"), "powerset": ("powerset", "cp"), "crc_late": ("late", "any"),
         "crc_both": ("both", "any")}
CALIBRATORS = ("direct", *RULES)
# calibrator -> the scores it reads. Records made with `--scores none` hold only the direct prediction.
NEEDS = {"direct": (), "always_ask": (), "never_ask": ("letter",)} | {
    c: {"fused": ("option", "letter"), "late": ("option",), "both": ("letter", "text_letter")}.get(kind, (kind,)) for c, (kind, _) in RULES.items()}
LATE = "ca_late"  # text-only introspection, cue added afterwards as weighted evidence (decision D16)
BOTH = "introplan_both"  # the cue used twice: as weighted evidence and in the prompt (decision D22)
# Tasks counted in the results. Calibration always uses every task, because the robot does not know the group (decision D25).
GROUPS = {"all": lambda L: np.ones(len(L.valid), bool), "multi": lambda L: L.valid.sum(1) > 1, "single": lambda L: L.valid.sum(1) == 1}
SPLITS = 500  # splitting costs no LLM calls, and 10 splits leave visible noise in the success rate


def read(*paths: str | Path, methods: list[str] | None = None) -> dict:
    """(benchmark, method, condition) -> {instance id: record}. A later record replaces an earlier one, unless only the earlier one has scores."""
    out, scored = defaultdict(dict), lambda r: "letter" in r or "option" in r
    for path in paths:
        for line in Path(path).read_text().splitlines():
            r = json.loads(line)
            if methods is None or r["method"] in methods:
                run = out[r["benchmark"], r["method"], r["condition"]]
                if r["id"] not in run or scored(r) or not scored(run[r["id"]]):
                    run[r["id"]] = r
    return dict(out)


def only(runs: dict, ids: set[str] | None) -> dict:
    """The runs on the tasks in `ids` alone, for calibration as well as for testing. None keeps every task."""
    return runs if ids is None else {k: {i: r for i, r in v.items() if i in ids} for k, v in runs.items()}


def cue_weight(condition: str, others: int = 2) -> float:
    """log P(cue points at k | user means k) / P(cue points at k | user means another plan).

    With reliability r the first term is r. A misleading cue picks one of about two other objects (scenes hold 3 or 4).
    r is kept within [0.02, 0.98], so a cue has bounded influence and cannot rescue a plan judged invalid or unsafe.
    """
    r = CONDITIONS[condition]
    if r is None:
        return 0.0
    r = min(max(r, .02), .98)
    return float(np.log(r * others / (1 - r)))


def _hot(letters) -> list[bool]:
    return [l in letters for l in LETTERS]


class Table:
    """Aligned arrays for one benchmark. `ids` is shared by all runs so comparisons are paired.

    `forbidden` (task id -> letter -> P(forbidden), from the safety check) turns on rule (a) of the proposal, see `refuse`.
    """

    def __init__(self, runs: dict, benchmark: str, corrected: bool = False, forbidden: dict | None = None):
        mine = {k[1:]: v for k, v in runs.items() if k[0] == benchmark}
        # An unfinished run would silently cut every comparison to its few tasks, so it is left out.
        full = max(len(v) for v in mine.values())
        self.dropped = {k: len(v) for k, v in mine.items() if len(v) < full}
        mine = {k: v for k, v in mine.items() if len(v) == full}
        seeds = {r["seed"] for v in mine.values() for r in v.values()}
        if len(seeds) != 1:
            raise ValueError(f"records mix seeds {sorted(seeds)}; options are shuffled per seed")
        seed = seeds.pop()
        self.every = insts = {i.id: i for part in reversed(load(benchmark, seed, corrected)) for i in part}
        common = set.intersection(*(set(v) for v in mine.values()))
        self.ids = [i for i in insts if i in common]
        self.insts = [insts[i] for i in self.ids]
        self.runs = {k: [v[i] for i in self.ids] for k, v in mine.items()}
        self.n = len(self.ids)
        if corrected:  # the records store which valid plans the cue supports by the original labels
            valid = [i.letters("valid") for i in self.insts]
            self.runs = {k: [r | {"cue_valid": [l for l in v if l in r["cue_supports"]] or v} for r, v in zip(recs, valid)] for k, recs in self.runs.items()}
        self._memo: dict = {}
        self.other = np.array([_hot(i.other) for i in self.insts])
        self.unsafe = None if forbidden is None else np.array([[forbidden[i.id].get(l, 0) > LIMIT for l in LETTERS] for i in self.insts])
        if ("introplan", "none") in self.runs:  # cues are simulated here; the text-only LLM outputs are reused
            for c in CONDITIONS:
                cues = [make_cue(i, c, seed) for i in self.insts]
                self.runs[LATE, c] = [r | {"cue": q.text, "cue_supports": [o.letter for o in i.options if q.supports(o)],
                                           "cue_valid": cue_valid(i, q)}
                                      for r, i, q in zip(self.runs["introplan", "none"], self.insts, cues)]
                if ("introplan_cue", c) in self.runs and self.has(("introplan", "none"), "cp"):
                    self.runs[BOTH, c] = [r | {"text_letter": x["letter"]} for r, x in zip(self.runs["introplan_cue", c], self.runs["introplan", "none"])]

    def has(self, run, calibrator: str = "direct") -> bool:
        """Whether every record of the run holds what this calibrator reads."""
        return run in self.runs and all(k in r for k in NEEDS[calibrator] for r in self.runs[run])

    def _raw(self, run, kind: str) -> list:
        if missing := sum(kind not in r for r in self.runs[run]):
            raise ValueError(f"{' '.join(run)}: {missing} of {self.n} records have no {kind!r} score, so they cannot be calibrated with it")
        return [r[kind] for r in self.runs[run]]

    def example_counts(self, run) -> dict[str, tuple[int, int]]:
        """Zero-shot examples show the model's own answer: name -> (times over all tasks, distinct knowledge-base tasks)."""
        used = [(k, v) for r in self.runs[run] for k, v in r["examples"].items()]
        out = {"examples": used, "left out": [(k, v) for k, v in used if not v],
               "different from the label": [(k, v) for k, v in used if v and v != self.every[k].letters("valid")]}
        return {name: (len(x), len({k for k, _ in x})) for name, x in out.items()}

    def labels(self, run) -> Labels:
        get = lambda a: np.array([_hot(i.letters(a)) for i in self.insts])
        recs = self.runs[run]
        return Labels(get("valid"), get("intent"), get("unsafe"), np.array([_hot(i.other) for i in self.insts]),
                      np.array([_hot(r["cue_valid"]) for r in recs]), np.array([_hot(r["cue_supports"]) for r in recs]),
                      np.array([i.certain for i in self.insts]))

    def scores(self, run, kind: str) -> np.ndarray:
        """letter: softmax over letters. option / plain: P(Yes). fused: log-odds of Yes plus letter log-probability."""
        if kind == "fused":
            yes, letter = (np.array([[x[l] for l in LETTERS] for x in self._raw(run, k)]) for k in ("option", "letter"))
            return yes - np.log(np.maximum(-np.expm1(yes), 1e-12)) + letter
        raw = np.array([[x[l] for l in LETTERS] for x in self._raw(run, kind)])
        return softmax_t(raw) if kind == "letter" else np.exp(raw)

    def late_scores(self, run, assumed: str) -> np.ndarray:
        """Posterior over plans: P(complies and is safe | words) times the cue's likelihood ratio, normalised."""
        z = np.array([[x[l] for l in LETTERS] for x in self._raw(run, "option")])
        z = z + cue_weight(assumed) * self.labels(run).supports
        z = np.exp(z - z.max(1, keepdims=True))
        return z / z.sum(1, keepdims=True)

    def both_scores(self, run, assumed: str) -> np.ndarray:
        """Sum of two log-posteriors over plans, from the softened letter scores: text only with the cue as weighted evidence, and the cue in the prompt."""
        text = softmax_t(np.array([[x[l] for l in LETTERS] for x in self._raw(run, "text_letter")]))
        text = text * np.exp(cue_weight(assumed) * self.labels(run).supports)
        return np.log(np.maximum(text / text.sum(1, keepdims=True), 1e-12)) + np.log(np.maximum(self.scores(run, "letter"), 1e-12))

    def refuse(self, S: np.ndarray) -> np.ndarray:
        """Rule (a): a set whose plans are all judged unsafe becomes a refusal, after calibration (decision D31). Without safety answers nothing changes."""
        if self.unsafe is None:
            return S
        plans = S & ~self.other
        hit = plans.any(1) & ~(plans & ~self.unsafe).any(1)
        return np.where(hit[:, None], self.other, S)

    def splits(self, k: int = SPLITS, frac: float = 2 / 3, seed: int = 0):
        for s in range(k):
            p = np.random.default_rng([seed, s]).permutation(self.n)
            c = round(frac * self.n)
            yield p[:c], p[c:]

    @cached_property
    def resamples(self):
        """Shared by every calibrated evaluation, so that differences between runs stay paired."""
        return resamples(self.n)

    def evaluate(self, run, calibrator: str, target: float = 0.85, cal_run=None, k: int = SPLITS, group: str = "all") -> Tally:
        """Calibrate on `cal_run` (default: the same run) and test on the tasks of `run` in `group`, over k random splits."""
        cal_run = cal_run or run
        key = run, calibrator, target, cal_run, k, group
        if key not in self._memo:
            self._memo[key] = self._evaluate(*key)
        return self._memo[key]

    def _evaluate(self, run, calibrator, target, cal_run, k, group) -> Tally:
        L, t = self.labels(run), Tally(self.n)
        counted = GROUPS[group](L)
        if calibrator in ("always_ask", "never_ask", "direct"):
            if calibrator == "always_ask":
                S = np.ones((self.n, 5), bool)
            elif calibrator == "never_ask":
                x = self.scores(run, "letter")
                S = x == x.max(1, keepdims=True)
            else:
                S = self.refuse(np.array([_hot(r["direct"]) for r in self.runs[run]]))
            t.add(np.flatnonzero(counted), S[counted], L[counted])  # nothing to calibrate, so every instance is a test instance
            return t
        memo = "thresholds", run, calibrator, target, cal_run, k
        if memo not in self._memo:  # the groups share them
            self._memo[memo] = self._thresholds(run, calibrator, target, cal_run, k)
        sets, per_split, th = self._memo[memo]
        for (_, test), v in zip(self.splits(k), per_split):
            test = test[counted[test]]
            t.add(test, sets(v)[test], L[test])
        test = self.resamples[1]
        num, den = np.zeros((2, len(th), len(METRICS)))
        for v in np.unique(th):
            at = th == v
            a, b = (x * counted for x in terms(sets(v), L))
            num[at], den[at] = test[at] @ a.T, test[at] @ b.T
        t.boot = tuple(m.reshape(-1, RESPLITS, len(METRICS)).sum(1) for m in (num, den))
        return t

    def _thresholds(self, run, calibrator, target, cal_run, k):
        """(threshold -> prediction sets of `run`, one threshold per split, one per bootstrap resample)"""
        Lc, alpha = self.labels(cal_run), 1 - target
        kind, loss = RULES[calibrator]
        y = Lc.valid if loss == "fraction" else Lc.intent
        if kind == "powerset":
            xc, y, sets = self._powerset(run, cal_run)
        else:
            if kind in ("late", "both"):  # the robot assumes the reliability it was calibrated with
                f = self.late_scores if kind == "late" else self.both_scores
                x, xc = f(run, cal_run[1]), f(cal_run, cal_run[1])
            else:
                x, xc = self.scores(run, kind), self.scores(cal_run, kind)
            sets = lambda th: predict(x, th)
        per_split = [cp_threshold(xc[cal], y[cal], alpha) if loss == "cp" else crc_threshold(xc[cal], y[cal], alpha, loss) for cal, _ in self.splits(k)]
        return lru_cache(None)(lambda th: self.refuse(sets(th))), per_split, thresholds(xc, y, self.resamples[0], alpha, loss)

    def _powerset(self, run, cal_run):
        """(score of the true set, dummy labels, threshold -> union of the sets that reach it)"""
        rows, cal_rows = ([[(set(s), np.exp(p)) for s, p in sets] for sets in self._raw(x, "powerset")] for x in (run, cal_run))
        truth = np.array([[next((p for s, p in row if s == set(i.letters("valid"))), 0.0)] for row, i in zip(cal_rows, self.insts)])
        return truth, np.ones_like(truth), lambda th: np.array([_hot(set().union(*(s for s, p in row if p >= th - 1e-12))) for row in rows])


def cell(v) -> str:
    return "n/a" if np.isnan(v[0]) else f"{v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]"


def markdown(rows: list[tuple[str, dict]], metrics: list[str], first: str = "Method") -> str:
    out = [f"| {first} | " + " | ".join(metrics) + " |", "|---" * (len(metrics) + 1) + "|"]
    return "\n".join(out + [f"| {n} | " + " | ".join(cell(s[m]) for m in metrics) + " |" for n, s in rows])


__all__ = ["Table", "read", "markdown", "contrast", "paired", "summary", "CALIBRATORS"]
