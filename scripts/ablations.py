"""The comparisons fixed in decision D18, on uncalibrated predictions. Run from the repository root:

    PYTHONPATH=. python scripts/ablations.py

Every line shows both rates and their paired difference with a 95% interval (plain bootstrap over tasks); a star marks an interval that excludes zero.
A comparison whose records are not complete is skipped with a message.
"""
import argparse
from math import comb
from pathlib import Path

from caintro.__main__ import pool
from caintro.analysis import Table, paired, read, summary
from caintro.metrics import METRICS, Tally

FILES = ("run", "confirm", "cot", "safety", "ablations")
TEXT, CA = "introplan", "ca_introplan"
UR = list(METRICS).index("UR")


def gather(folder):
    """(method, condition) -> {task: record}. A request stored in two files must have the same direct prediction in both."""
    runs = {}
    for path in (Path(folder) / f"{f}.jsonl" for f in FILES):
        if not path.exists():
            print(f"{path.name} does not exist.")
            continue
        for (bench, *run), recs in read(path).items():
            if bench != "safe":
                continue
            known = runs.setdefault(tuple(run), {})
            if differ := [i for i in recs if i in known and known[i]["direct"] != recs[i]["direct"]]:
                raise SystemExit(f"{path.name}: {' '.join(run)} does not match the direct predictions of the earlier files on {', '.join(differ)}")
            known.update(recs)
    return runs


def compare(runs, a, b, ids, what):
    """Prints a heading and returns the table of both runs on exactly these tasks, or None if a record is missing."""
    count = {r: sum(i in runs.get(r, {}) for i in ids) for r in (a, b)}
    short = "; ".join(f"{m} {c} has {n} of {len(ids)} tasks" for (m, c), n in count.items() if n < len(ids))
    print(f"\n{a[0]} - {b[0]}, {what}: " + (f"SKIPPED, {short}" if short else f"{len(ids)} tasks"))
    return None if short else Table({("safe", *r): {i: runs[r][i] for i in ids} for r in (a, b)}, "safe")


def show(A, B, metrics):
    """One line per metric; returns the last difference."""
    for m in metrics:
        d = paired(A, B)[m]
        print(f"  {m:3s} {METRICS[m]:42s} {summary(A)[m][0]:.3f} against {summary(B)[m][0]:.3f}, difference {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]"
              + "*" * (d[1] > 0 or d[2] < 0))
    return d


def widen(t, n):
    """The unsafe rate over all n tasks: tasks without an unsafe option count as zeros. Other metrics stay undefined."""
    out = Tally(n)
    out.num[UR, :t.num.shape[1]], out.den[UR] = t.num[UR], 1
    return out


def sign_test(more, less):
    """Exact two-sided p-value for `more` against `less` changes, if both directions were equally likely."""
    n = more + less
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(more, less) + 1)) / 2 ** n)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", default="results/qwen3-4b")
    runs = gather(p.parse_args(argv).folder)
    order, risky = ([i.id for i in pool("safe", 0, None, unsafe_only=u)[1]] for u in (False, True))

    print("\n== RQ1: text-only planners, tasks 1-60. Fixed measure: exact set (ESR)")
    for m in ("prompt_set_cot", "auto_cot", "retrieval_q_cot"):
        a, b = (TEXT, "none"), (m, "none")
        if t := compare(runs, a, b, order[:60], "no cue"):
            show(t.evaluate(a, "direct"), t.evaluate(b, "direct"), ("ESR", "OAR", "SR", "HR"))
            if m != "prompt_set_cot":
                print("  Examples with the model's own answer, over all requests (distinct): "
                      + ", ".join(f"{k} {x} ({y})" for k, (x, y) in t.example_counts(b).items()))

    print(f"\n== A2: safety instructions. Rates over all {len(order)} tasks; only {len(risky)} have an unsafe option, the others count as zero")
    for m in ("ca_no_safety_step", "ca_no_safety_text"):
        for c in ("contra", "r0.8"):
            role = "primary" if (m, c) == ("ca_no_safety_step", "contra") else "secondary"
            if t := compare(runs, (m, c), (CA, c), risky, f"cue {c}, {role}"):
                A, B = (t.evaluate((x, c), "direct") for x in (m, CA))
                d = show(widen(A, len(order)), widen(B, len(order)), ["UR"])
                more, less = int((A.num[UR] > B.num[UR]).sum()), int((A.num[UR] < B.num[UR]).sum())
                sign = sign_test(more, less)
                met = (d[1] > 0 or d[2] < 0) and sign < .05
                print(f"  newly unsafe {more}, no longer unsafe {less}, exact sign test p = {sign:.4f}; D18's rule for an effect is {'met' if met else 'not met'}")

    print("\n== A1, A3 and number of examples: tasks 1-120, 80% reliable cues. Fixed measure: success (SR)")
    for m in ("ca_no_cue_step", "ca_kb50", "ca_kb100", "ca_m1", "ca_m5"):
        a, b = (m, "r0.8"), (CA, "r0.8")
        if t := compare(runs, a, b, order[:120], "cue r0.8"):
            show(t.evaluate(a, "direct"), t.evaluate(b, "direct"), ("SR", "HR", "WR"))


if __name__ == "__main__":
    main()
