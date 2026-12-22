"""Decision D15: compares option scores on the tasks used for exploration (1-60). Run from the repository root."""
import numpy as np

from caintro.analysis import SPLITS, Table, read
from caintro.calibration import crc_threshold, predict
from caintro.data import LETTERS
from caintro.metrics import Tally, summary

t = Table(read("results/qwen3-4b/explore.jsonl"), "safe")
for run in (("introplan", "none"), ("ca_introplan", "r1.0")):
    L = t.labels(run)
    raw = {k: np.array([[r[k][l] for l in LETTERS] for r in t.runs[run]]) for k in ("option", "plain", "letter")}
    odds = {k: raw[k] - np.log(np.maximum(-np.expm1(raw[k]), 1e-12)) for k in ("option", "plain")}
    variants = {"option (proposal)": odds["option"], "plain": odds["plain"], "option + plain": odds["option"] + odds["plain"],
                "fused (option + letter)": t.scores(run, "fused"), "letter": raw["letter"]}
    for name, x in variants.items():
        T = Tally(t.n)
        for cal, test in t.splits(SPLITS):
            T.add(test, predict(x[test], crc_threshold(x[cal], L.intent[cal], .15, "any")), L[test])
        s = summary(T)
        print(f"{run[0]:13s} {run[1]:5s} {name:24s} " + "  ".join(f"{m} {s[m][0]:.3f}" for m in ("SR", "HR", "WR", "UR")))
