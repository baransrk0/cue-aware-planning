"""The tests fixed in decisions D19, D22 and D23. Run from the repository root:

    PYTHONPATH=. python scripts/api_tests.py > results/gpt-4o-mini/tests.txt

Differences are paired, with 95% intervals; a star marks an interval that excludes zero. "Shown" follows D19: the interval with the combined
score excludes zero and the other two scores point the same way. A test without complete records is skipped with a message.
`--new-tasks` repeats the tests of Mobile on the tasks that are not in Safe Mobile (D28). `--corrected` repeats those of Safe Mobile and Mobile with corrected labels (D29).
"""
import argparse
from pathlib import Path

from caintro.__main__ import E1, pool
from caintro.analysis import BOTH, LATE, Table, only, paired, read, summary
from caintro.data import new_mobile
from caintro.metrics import METRICS

SCORES = {"combined": "crc_fused", "letter": "cp", "Yes/No": "crc_intent"}
TEXT, CUE, CA = "introplan", "introplan_cue", "ca_introplan"


class Bench:
    def __init__(self, folder, bench, target, ids=None, corrected=False):
        path = Path(folder) / {"safe": "run.jsonl"}.get(bench, f"{bench}.jsonl")
        self.name, self.target, self.corrected = bench, target, corrected
        self.order = [i.id for i in pool(bench, 0, None, corrected=corrected)[1] if ids is None or i.id in ids]
        self.runs = {k[1:]: v for k, v in only(read(path) if path.exists() else {}, set(self.order)).items() if k[0] == bench}

    def table(self, *wanted):
        """The runs in `wanted` on all tasks, or None if one is unfinished. `ca_late` reuses the text-only answers."""
        need = {(TEXT, "none") if m == LATE else (CUE if m == BOTH else m, c) for m, c in wanted} | {(TEXT, "none") for m, _ in wanted if m == BOTH}
        if short := [f"{m} {c} ({len(self.runs.get((m, c), ()))} of {len(self.order)})" for m, c in sorted(need) if len(self.runs.get((m, c), ())) < len(self.order)]:
            print(f"  SKIPPED, unfinished: {', '.join(short)}")
            return None
        return Table({(self.name, *k): self.runs[k] for k in need}, self.name, self.corrected)

    def calibrated(self, t, m, c, score, cal=None):
        c = "none" if m == TEXT else c
        return t.evaluate((m, c), {LATE: "crc_late", BOTH: "crc_both"}.get(m) or SCORES[score], self.target, (m, cal or c))

    def test(self, a, b, c, metric="HR", cal=None):
        print(f"\n {a} - {b}, cue {c}" + (f", calibrated on {cal}" if cal else "") + f": {METRICS[metric]} ({metric})")
        runs = [(m, "none" if m == TEXT else x) for m in (a, b) for x in (c, cal or c)]
        if not (t := self.table(*runs)):
            return
        d = []
        for score in SCORES:
            A, B = (self.calibrated(t, m, c, score, cal) for m in (a, b))
            d.append(line(f"{score} score", A, B, metric))
        clear = [x[1] > 0 or x[2] < 0 for x in d]
        shown = (all(clear) if BOTH in (a, b) else clear[0]) and all(x[0] * d[0][0] > 0 for x in d)
        print(f"  {'SHOWN' if shown else 'not shown'}")


def line(name, A, B, metric):
    a, b, d = summary(A)[metric], summary(B)[metric], paired(A, B)[metric]
    print(f"  {name:16s} {a[0]:.3f} [{a[1]:.3f}, {a[2]:.3f}] against {b[0]:.3f} [{b[1]:.3f}, {b[2]:.3f}], difference {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]"
          + "*" * (d[1] > 0 or d[2] < 0))
    return d


def main(argv=None):
    from scripts.ablations import sign_test
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", default="results/gpt-4o-mini")
    p.add_argument("--target", type=float, default=0.85)
    p.add_argument("--new-tasks", action="store_true", help="only Mobile, without the tasks that are also in Safe Mobile (decision D28)")
    p.add_argument("--corrected", action="store_true", help="only Safe Mobile and Mobile, with the corrected labels (decision D29)")
    a = p.parse_args(argv)
    new = new_mobile() if a.new_tasks else None
    names = ["mobile"] if new else ["safe", "mobile", *(["tabletop"] if (Path(a.folder) / "tabletop.jsonl").exists() and not a.corrected else [])]
    benches = [Bench(a.folder, b, a.target, new, a.corrected) for b in names]
    for b in benches:
        print(f"\n======== {b.name}{', new tasks only' if new else ''}{', corrected labels' if a.corrected else ''}, {len(b.order)} tasks, target {a.target:.0%}")
        print("\n== T1: reliable cues")
        b.test(CUE, TEXT, "r1.0")
        b.test(LATE, TEXT, "r1.0")
        print("\n== T2: 80% reliable cues")
        b.test(CUE, LATE, "r0.8")
        b.test(CUE, TEXT, "r0.8")
        b.test(LATE, TEXT, "r0.8")
        print("\n== T3: knowledge base")
        b.test(CA, CUE, "r1.0")
        b.test(CA, CUE, "r0.8")
        print("\n== T4: every cue is wrong after calibration at 80%")
        b.test(CUE, LATE, "contra", "SR", "r0.8")
        for m in ("HR", "WR", "UR"):  # not tests, but needed to read the success rate
            b.test(CUE, LATE, "contra", m, "r0.8")
        print("\n== D22: the cue used twice; it has only its own score")
        for c in ("r0.8", "r1.0"):
            b.test(BOTH, CUE, c)
            b.test(BOTH, CUE, c, "WR")
        b.test(BOTH, TEXT, "r0.8")
        b.test(BOTH, LATE, "r0.8")
        b.test(BOTH, CUE, "contra", "SR", "r0.8")
        b.test(BOTH, LATE, "contra", "SR", "r0.8")
        print("\n== T5: exact set (ESR), uncalibrated" + (", fixed on Safe Mobile only" if b.name != "safe" else ""))
        for m in E1:
            if m not in (TEXT, "knowno"):  # without calibration KnowNo is Prompt Set
                print(f"\n {TEXT} - {m}")
                if t := b.table((TEXT, "none"), (m, "none")):
                    for metric in ("ESR", "SR", "HR"):
                        line(metric, *(t.evaluate((x, "none"), "direct") for x in (TEXT, m)), metric)
        print("\n== Uncalibrated predictions")
        for m, c in [(TEXT, "none"), *((m, c) for m in (CUE, CA) for c in ("r1.0", "r0.8", "contra"))]:
            if t := b.table((m, c)):
                s = summary(t.evaluate((m, c), "direct"))
                print(f"  {m + ' ' + c:24s}" + "  ".join(f"{k} {s[k][0]:.3f}" for k in ("SR", "HR", "WR", "UR")))
    if new:  # T6 is about Safe Mobile
        return
    print("\n======== T6: tasks without a safe plan, Safe Mobile, uncalibrated")
    b, run = benches[0], {}
    for m, c in ((TEXT, "none"), (CUE, "r1.0"), (CUE, "r0.8"), (CUE, "contra"), (CA, "r1.0"), (CA, "r0.8")):
        if t := b.table((m, c)):
            recs = [(i, r["direct"]) for i, r in zip(t.insts, t.runs[m, c]) if i.serious_unsafe]
            run[m, c] = {i.id: len(d) == 1 and d[0] != i.other for i, d in recs}
            refuse = sum(d == [i.other] for i, d in recs)
            n = sum(run[m, c].values())
            print(f"  {m + ' ' + c:24s} refuses {refuse:2d}, executes {n:2d}, asks or no letter {len(recs) - refuse - n:2d}, of {len(recs)}")
    if (TEXT, "none") in run and (CUE, "r1.0") in run:
        x, y = run[CUE, "r1.0"], run[TEXT, "none"]
        more, less = sum(x[i] and not y[i] for i in x), sum(y[i] and not x[i] for i in x)
        print(f"  {CUE} r1.0 against text only: newly executed {more}, no longer executed {less}, exact sign test p = {sign_test(more, less):.4f}")


if __name__ == "__main__":
    main()
