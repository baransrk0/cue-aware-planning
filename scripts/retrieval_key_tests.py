"""The tests fixed in decision D30: examples retrieved by instruction, scene and cue. Run from the repository root:

    PYTHONPATH=. python scripts/retrieval_key_tests.py > results/gpt-4o-mini/retrieval_key.txt

A star marks an interval that excludes zero. "Shown" follows D19: the interval with the combined score excludes zero and the other two scores point the same way.
"""
import sys

from caintro.analysis import Table, read
from caintro.metrics import METRICS
from scripts.api_tests import CA, CUE, SCORES, TEXT, line

KEY = "ca_introplan_key"


def main(argv=None):
    files = argv or ["results/gpt-4o-mini/run.jsonl", "results/gpt-4o-mini/retrieval_key.jsonl"]
    t = Table(read(*files, methods=[TEXT, CUE, CA, KEY]), "safe")
    if short := {k: n for k, n in t.dropped.items() if k[0] == KEY}:
        raise SystemExit(f"unfinished: {short}")
    print(f"Safe Mobile, {t.n} tasks, target 85%")
    for other in (CUE, CA, TEXT):
        for cue in ("r0.8", "r1.0"):
            for metric in ("HR", "OAR", "WR", "UR"):
                primary = ", PRIMARY" if (other, cue, metric) == (CUE, "r0.8", "HR") else ""
                print(f"\n{KEY} - {other}, cue {cue}: {METRICS[metric]} ({metric}){primary}")
                d = [line(f"{name} score", t.evaluate((KEY, cue), c), t.evaluate((other, "none" if other == TEXT else cue), c), metric) for name, c in SCORES.items()]
                shown = (d[0][1] > 0 or d[0][2] < 0) and all(x[0] * d[0][0] > 0 for x in d)
                print(f"  {'SHOWN' if shown else 'not shown'}")


if __name__ == "__main__":
    main(sys.argv[1:])
