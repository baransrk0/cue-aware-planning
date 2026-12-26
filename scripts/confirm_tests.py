"""The ablation C0, C1, C2 fixed in decision D26: what the targeted confirmation adds. Run from the repository root:

    PYTHONPATH=. python scripts/confirm_tests.py --folder results/gpt-4o-mini > results/gpt-4o-mini/confirm_step.txt

C0 is text only. C1 adds the cue to the prompt and asks open questions. C2 has the same prediction sets as C1, but first asks about the one plan that the cue
supports; after "no" it asks the open question as well. So C1 and C2 share success, help rate and wrong actions, and differ only in what the user has to do.
Brackets are 95% intervals that recalibrate in every resample; a star marks an interval that excludes zero.
`--new-tasks` repeats this for Mobile on the tasks that are not in Safe Mobile (D28), where every test is secondary.
`--corrected` repeats it for Safe Mobile and Mobile with corrected labels (D29).
"""
import argparse
from pathlib import Path

from caintro.__main__ import pool
from caintro.analysis import Table, only, paired, read, summary
from caintro.data import new_mobile
from scripts.rq4_tests import FILES, side

PRIMARY = ("gpt-4o-mini", "nemotron-3.5-lightning")  # the models of the primary test
TEXT, PLANNERS = ("introplan", "none"), ("introplan_cue", "ca_introplan")
SCORES = {"combined score": "crc_fused", "letter score": "cp", "Yes/No score": "crc_intent"}  # the rule of D19 uses these three, the first one with its interval
EXTRA = {"proposal's target": "crc_valid"}
CUES = [("r0.8", "r0.8"), ("r1.0", "r1.0"), ("r0.6", "r0.6"), ("contra", "contra"), ("contra", "r0.8")]  # (tested on, calibrated on)


def verdict(s):
    """`s` holds one summary per score, the combined score first."""
    first, *others = s
    way = side(first["saved"])
    if not way or not all(x["saved"][0] * way > 0 for x in others):
        return "no clear change in reading"
    if way < 0:
        return "costs reading"
    worth = first["YC"][1] > .5 and all(x["YC"][0] > .5 for x in others)
    return "saves reading, " + ("worth having" if worth else "but not shown to settle more questions than it adds")


def num(v, sign="", star=False):
    if v[0] != v[0]:
        return "n/a (never asked)"
    return f"{v[0]:{sign}.3f} [{v[1]:{sign}.3f}, {v[2]:{sign}.3f}]" + ("*" if star and side(v) else "")


def block(t, run, cal, target):
    got = {}
    for name, rule in (SCORES | EXTRA).items():
        a, b = t.evaluate(run, rule, target, cal), t.evaluate(TEXT, rule, target)
        got[name] = summary(a), summary(b), paired(a, b)
    print("  C2 against C1")
    for name, (s, _, _) in got.items():
        print(f"    {name:18s} help rate {s['HR'][0]:.3f}, confirms {s['confirm'][0]:.3f}, yes {num(s['YC'])}, second question {num(s['no'])}, "
              f"plans named {s['P1'][0]:.3f} -> {s['P2'][0]:.3f}, saved {num(s['saved'], '+', True)}")
    print(f"    The step: {verdict([got[n][0] for n in SCORES])}.")
    print("  Actions, equal in C1 and C2, and suggestions of an unsafe plan in C2")
    for name, (s, _, _) in got.items():
        print(f"    {name:18s} success {s['SR'][0]:.3f}, unintended {num(s['WR'])}, unsafe {s['UR'][0]:.3f}, unsafe suggestion {num(s['CU'])}")
    print("  Against C0, text only")
    for name, (_, z, d) in got.items():
        print(f"    {name:18s} C0 help rate {z['HR'][0]:.3f}, plans named {z['P1'][0]:.3f}; C1 - C0 help rate {num(d['HR'], '+', True)}, plans named {num(d['P1'], '+', True)}; "
              f"C2 - C0 questions {num(d['Q'], '+', True)}, plans named {num(d['P2'], '+', True)}")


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
        runs, total = only(read(*paths, methods=[TEXT[0], *PLANNERS]), ids), len(ids)
        if not runs:
            continue
        print(f"\n======== {bench}{', new tasks only' if new else ''}{', corrected labels' if a.corrected else ''}, {total} tasks, target {a.target:.0%}")
        full = {k: v for k, v in runs.items() if k[0] == bench and len(v) == total}
        if short := [f"{m} {c} ({len(v)})" for (b, m, c), v in runs.items() if b == bench and len(v) < total]:
            print("Left out because unfinished: " + ", ".join(short))
        if (bench, *TEXT) not in full:
            print("SKIPPED, text only is unfinished")
            continue
        t = Table(full, bench, a.corrected)
        for m in PLANNERS:
            for c, cal in CUES:
                if t.has((m, c), "crc_fused") and t.has((m, cal), "crc_fused"):
                    role = "primary" if (m, c) == ("introplan_cue", "r0.8") and Path(a.folder).name in PRIMARY and not new else "secondary"
                    print(f"\n== {m}, cue {c}, calibrated on {cal} ({role})")
                    block(t, (m, c), (m, cal), a.target)


if __name__ == "__main__":
    main()
