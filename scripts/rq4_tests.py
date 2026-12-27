"""The tests of H4 fixed in decision D25. Run from the repository root:

    PYTHONPATH=. python scripts/rq4_tests.py --folder results/gpt-4o-mini > results/gpt-4o-mini/rq4.txt

H4: option-wise risk control as in the proposal (`crc_valid`) gives a higher exact-set rate (ESR), lower non-compliant contamination (NCR) and smaller
sets than single-label conformal prediction (`cp`), most on tasks with several valid plans. Differences are paired, with 95% intervals that recalibrate
in every resample; a star marks an interval that excludes zero. Calibration uses all tasks, and only the test tasks are split into groups.
`--new-tasks` repeats this for Mobile on the tasks that are not in Safe Mobile (D28).
`--corrected` repeats it for Safe Mobile and Mobile with corrected labels (D29).
"""
import argparse
from pathlib import Path

from caintro.analysis import GROUPS, Table, contrast, only, paired, read, summary
from caintro.__main__ import pool
from caintro.data import new_mobile

FILES = {"safe": ("run", "confirm", "rest"), "mobile": ("mobile",), "tabletop": ("tabletop",)}
RUNS = [("introplan", "none"), ("introplan_cue", "r0.8"), ("ca_introplan", "r0.8")]
NAMES = {"all": "all tasks", "multi": "several valid plans", "single": "one valid plan"}
H4 = {"ESR": 1, "NCR": -1, "size": -1}  # metric -> direction that H4 states
SHOWN = [*H4, "HR", "SR", "miss"]
PARTS = [("H4", "crc_valid", "cp"), ("score alone, intended plan", "crc_intent", "cp"), ("target alone, letter score", "crc_valid_letter", "cp"),
         ("against the power set", "crc_valid", "powerset")]


def side(d, sign=1):
    """1 if the interval lies on the stated side of zero, -1 if on the other side, 0 if it includes zero."""
    return 1 if min(d[1] * sign, d[2] * sign) > 0 else -1 if max(d[1] * sign, d[2] * sign) < 0 else 0


def verdict(d):
    got = [side(d[m], s) for m, s in H4.items()]
    return "contradicted" if -1 in got else "supported" if all(got) else "partly supported" if any(got) else "not shown"


def most_on_multi(multi, extra):
    return "supported" if side(multi["ESR"]) == side(extra["ESR"]) == 1 else "not supported"


def row(name, d):
    print(f"  {name:22s}" + "  ".join(f"{m} {d[m][0]:+.3f} [{d[m][1]:+.3f}, {d[m][2]:+.3f}]{'*' if side(d[m]) else ' '}" for m in SHOWN))


def block(t, run, target):
    ev = {(c, g): t.evaluate(run, c, target, group=g) for c in ("cp", "crc_intent", "crc_valid_letter", "crc_valid", "powerset") if t.has(run, c) for g in GROUPS}
    print("\n Rates")
    for g in GROUPS:
        for c in dict.fromkeys(c for c, _ in ev):
            s = summary(ev[c, g])
            print(f"  {NAMES[g]:20s} {c:17s}" + "  ".join(f"{m} {s[m][0]:.3f}" for m in SHOWN))
    for title, a, b in PARTS:
        if not all((c, "all") in ev for c in (a, b)):
            print(f"\n {title}: {a} - {b}: SKIPPED, not scored on every task")
            continue
        d = {g: paired(ev[a, g], ev[b, g]) for g in GROUPS}
        extra = contrast([ev[a, "multi"], ev[b, "single"]], [ev[b, "multi"], ev[a, "single"]])
        print(f"\n {title}: {a} - {b}")
        for g in GROUPS:
            row(NAMES[g], d[g])
        row("several minus one", extra)
        if title == "H4":
            print(f"  H4 on all tasks: {verdict(d['all'])}. Most on tasks with several valid plans: {most_on_multi(d['multi'], extra)}.")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", default="results/gpt-4o-mini")
    p.add_argument("--bench", nargs="+", default=list(FILES), choices=list(FILES))
    p.add_argument("--target", type=float, default=0.85)
    p.add_argument("--new-tasks", action="store_true", help="only Mobile, without the tasks that are also in Safe Mobile (decision D28)")
    p.add_argument("--corrected", action="store_true", help="only Safe Mobile and Mobile, with the corrected labels (decision D29)")
    a = p.parse_args(argv)
    new = new_mobile() if a.new_tasks else None
    for bench in ["mobile"] if new else [b for b in a.bench if b != "tabletop" or not a.corrected]:
        ids = {i.id for i in pool(bench, 0, None, corrected=a.corrected)[1] if new is None or i.id in new}
        paths = [f for f in (Path(a.folder) / f"{x}.jsonl" for x in FILES[bench]) if f.exists()]
        runs, total = only(read(*paths, methods=[m for m, _ in RUNS]), ids), len(ids)
        for run in RUNS:
            if (bench, *run) not in runs:
                continue
            t = Table({(bench, *run): runs[bench, *run]}, bench, a.corrected)
            several = int(GROUPS["multi"](t.labels(run)).sum())
            print(f"\n======== {bench}{', new tasks only' if new else ''}{', corrected labels' if a.corrected else ''}, {' '.join(run)}: {t.n} of {total} tasks, {several} with several valid plans, target {a.target:.0%}")
            block(t, run, a.target)


if __name__ == "__main__":
    main()
