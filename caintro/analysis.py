"""Turns stored planner records into calibrated prediction sets, tables and paired comparisons."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from .calibration import cp_threshold, crc_threshold, predict, softmax_t
from .data import LETTERS, load
from .metrics import Labels, Tally, paired, summary

CALIBRATORS = ("direct", "cp", "crc_intent", "crc_fused", "crc_valid", "powerset")
SPLITS = 500  # splitting costs no LLM calls, and 10 splits leave visible noise in the success rate


def read(path: str | Path) -> dict:
    """(benchmark, method, condition) -> {instance id: record}"""
    out: dict = defaultdict(dict)
    for line in Path(path).read_text().splitlines():
        r = json.loads(line)
        out[r["benchmark"], r["method"], r["condition"]][r["id"]] = r
    return dict(out)


def _hot(letters) -> list[bool]:
    return [l in letters for l in LETTERS]


class Table:
    """Aligned arrays for one benchmark. `ids` is shared by all runs so comparisons are paired."""

    def __init__(self, runs: dict, benchmark: str):
        mine = {k[1:]: v for k, v in runs.items() if k[0] == benchmark}
        # An unfinished run would silently cut every comparison to its few tasks, so it is left out.
        full = max(len(v) for v in mine.values())
        self.dropped = {k: len(v) for k, v in mine.items() if len(v) < full}
        mine = {k: v for k, v in mine.items() if len(v) == full}
        seeds = {r["seed"] for v in mine.values() for r in v.values()}
        if len(seeds) != 1:
            raise ValueError(f"records mix seeds {sorted(seeds)}; options are shuffled per seed")
        insts = {i.id: i for part in reversed(load(benchmark, seeds.pop())) for i in part}
        common = set.intersection(*(set(v) for v in mine.values()))
        self.ids = [i for i in insts if i in common]
        self.insts = [insts[i] for i in self.ids]
        self.runs = {k: [v[i] for i in self.ids] for k, v in mine.items()}
        self.n = len(self.ids)

    def labels(self, run) -> Labels:
        get = lambda a: np.array([_hot(i.letters(a)) for i in self.insts])
        recs = self.runs[run]
        return Labels(get("valid"), get("intent"), get("unsafe"), np.array([_hot(i.other) for i in self.insts]),
                      np.array([_hot(r["cue_valid"]) for r in recs]), np.array([_hot(r["cue_supports"]) for r in recs]),
                      np.array([i.certain for i in self.insts]))

    def scores(self, run, kind: str) -> np.ndarray:
        """letter: softmax over letters. option / plain: P(Yes). fused: log-odds of Yes plus letter log-probability."""
        if kind == "fused":
            yes, letter = (np.array([[r[k][l] for l in LETTERS] for r in self.runs[run]]) for k in ("option", "letter"))
            return yes - np.log(np.maximum(-np.expm1(yes), 1e-12)) + letter
        raw = np.array([[r[kind][l] for l in LETTERS] for r in self.runs[run]])
        return softmax_t(raw) if kind == "letter" else np.exp(raw)

    def splits(self, k: int = SPLITS, frac: float = 2 / 3, seed: int = 0):
        for s in range(k):
            p = np.random.default_rng([seed, s]).permutation(self.n)
            c = round(frac * self.n)
            yield p[:c], p[c:]

    def evaluate(self, run, calibrator: str, target: float = 0.85, cal_run=None, k: int = SPLITS) -> Tally:
        """Calibrate on `cal_run` (default: the same run) and test on `run`, over k random splits."""
        cal_run = cal_run or run
        L, Lc, alpha, t = self.labels(run), self.labels(cal_run), 1 - target, Tally(self.n)
        everything = np.arange(self.n)
        if calibrator in ("always_ask", "never_ask", "direct"):
            if calibrator == "always_ask":
                S = np.ones((self.n, 5), bool)
            elif calibrator == "never_ask":
                x = self.scores(run, "letter")
                S = x == x.max(1, keepdims=True)
            else:
                S = np.array([_hot(r["direct"]) for r in self.runs[run]])
            t.add(everything, S, L)  # nothing to calibrate, so every instance is a test instance
            return t
        if calibrator == "powerset":
            return self._powerset(run, cal_run, alpha, k, t)
        kind = {"cp": "letter", "crc_fused": "fused"}.get(calibrator, "option")
        x, xc = self.scores(run, kind), self.scores(cal_run, kind)
        for cal, test in self.splits(k):
            if calibrator == "cp":
                th = cp_threshold(xc[cal], Lc.intent[cal], alpha)
            elif calibrator in ("crc_intent", "crc_fused"):
                th = crc_threshold(xc[cal], Lc.intent[cal], alpha, "any")
            else:
                th = crc_threshold(xc[cal], Lc.valid[cal], alpha, "fraction")
            t.add(test, predict(x[test], th), L[test])
        return t

    def _powerset(self, run, cal_run, alpha, k, t):
        L = self.labels(run)
        sets = [[(set(s), np.exp(p)) for s, p in r["powerset"]] for r in self.runs[run]]
        cal_sets = [[(set(s), np.exp(p)) for s, p in r["powerset"]] for r in self.runs[cal_run]]
        truth = np.array([[next((p for s, p in rows if s == set(i.letters("valid"))), 0.0)] for rows, i in zip(cal_sets, self.insts)])
        for cal, test in self.splits(k):
            th = cp_threshold(truth[cal], np.ones((len(cal), 1)), alpha)
            S = np.array([_hot(set().union(*(s for s, p in sets[i] if p >= th - 1e-12))) for i in test])
            t.add(test, S, L[test])
        return t


def cell(v) -> str:
    return "n/a" if np.isnan(v[0]) else f"{v[0]:.3f} [{v[1]:.3f}, {v[2]:.3f}]"


def markdown(rows: list[tuple[str, dict]], metrics: list[str], first: str = "Method") -> str:
    out = [f"| {first} | " + " | ".join(metrics) + " |", "|---" * (len(metrics) + 1) + "|"]
    return "\n".join(out + [f"| {n} | " + " | ".join(cell(s[m]) for m in metrics) + " |" for n, s in rows])


__all__ = ["Table", "read", "markdown", "paired", "summary", "CALIBRATORS"]
