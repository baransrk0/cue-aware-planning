"""The comparisons fixed in decision D17, for one cue condition. Run from the repository root:

    PYTHONPATH=. python scripts/compare_prompt_cue.py r0.8 --tasks 61-120

D17's primary test is the help rate of `introplan_cue - ca_late` with the combined score at r0.8, on all 213 tasks.
Uses the tasks finished for every planner in a table, so it also works on a partial run. A star marks a 95% interval that excludes zero.
"""
import argparse

from caintro.__main__ import pool
from caintro.analysis import LATE, Table, paired, read, summary

SCORES = {"letter score": "cp", "proposal's score": "crc_intent", "combined score": "crc_fused"}
METRICS = ("SR", "HR", "WR", "UR")
CUE, CA, TEXT = "introplan_cue", "ca_introplan", "introplan"


def table(runs, wanted, ids, bench="safe"):
    """The runs in `wanted`, on the tasks that all of them have."""
    if any((bench, *k) not in runs for k in wanted):
        return None
    both = ids.intersection(*(runs[bench, *k] for k in wanted))
    return Table({(bench, *k): {i: runs[bench, *k][i] for i in both} for k in wanted}, bench) if both else None


def show(name, s, sign=""):
    star = lambda v: "*" if sign and (v[1] > 0 or v[2] < 0) else " "
    print(f"  {name:52s}" + "  ".join(f"{m} {s[m][0]:{sign}.3f} [{s[m][1]:{sign}.3f}, {s[m][2]:{sign}.3f}]{star(s[m])}" for m in METRICS))


def compare(t, planners, cond, cal, target, pairs):
    """Rows for every planner and score, then the paired differences a - b with the same score (`ca_late` has only its own)."""
    def ev(m, score):
        if m == LATE:
            return None if score == "uncalibrated" else t.evaluate((LATE, cond), "crc_late", target, (LATE, cal))
        run, cal_run = ((m, "none"),) * 2 if m == TEXT else ((m, cond), (m, cal))
        return t.evaluate(run, "direct") if score == "uncalibrated" else t.evaluate(run, SCORES[score], target, cal_run)
    names = ["uncalibrated", *SCORES]
    for score in names:
        for m in planners:
            if m != LATE:
                show(f"{m}, {score}", summary(ev(m, score)))
    if LATE in planners:
        show(LATE, summary(ev(LATE, "")))
    print("  Paired differences")
    for a, b in pairs:
        for score in names:
            if ev(a, score) and ev(b, score):
                show(f"{a} - {b}, {score}", paired(ev(a, score), ev(b, score)), "+")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("condition", nargs="?", default="r1.0", choices=["none", "r1.0", "r0.8", "r0.6", "contra"])
    p.add_argument("--tasks", default="all", help="all, or a range in evaluation order such as 1-60, 61-120, 61-213")
    p.add_argument("--input", nargs="+", default=[f"results/qwen3-4b/{f}.jsonl" for f in ("run", "confirm", "rest")])
    p.add_argument("--target", type=float, default=0.85)
    p.add_argument("--bench", default="safe", choices=["safe", "mobile", "tabletop"])
    a = p.parse_args(argv)
    first, last = (1, None) if a.tasks == "all" else map(int, a.tasks.split("-"))
    ids, runs = {i.id for i in pool(a.bench, 0, None)[1][first - 1:last]}, read(*a.input)
    c, text = a.condition, (TEXT, "none")
    cals = [c] + ["r0.8"] * (c == "contra")
    for cal in cals:
        how = f"cue {c}, calibrated on {cal}, target {a.target:.0%}"
        t = table(runs, {text, (CUE, c), (CUE, cal)}, ids, a.bench)
        print(f"\n== {t.n if t else 0} tasks: {how}")
        if t:
            compare(t, [TEXT, CUE, LATE], c, cal, a.target, [(CUE, LATE), (CUE, TEXT)])
        t = table(runs, {text, (CUE, c), (CUE, cal), (CA, c), (CA, cal)}, ids, a.bench)
        print(f"\n== {t.n if t else 0} tasks that also have {CA}: {how}")
        if t:
            compare(t, [CUE, CA, LATE], c, cal, a.target, [(CUE, CA)])


if __name__ == "__main__":
    main()
