"""What the verdicts on H1 to H3 of the proposal need besides the report: H2 with the proposal's own score, H3 at every target, and the gap in the
exact-set rate between direct and conformal prediction. From stored answers, which had been seen before: a report, not a new test.

    PYTHONPATH=. python scripts/hypotheses.py > results/gpt-4o-mini/hypotheses.txt
"""
from caintro.analysis import Table, contrast, paired, read, summary

TEXT, CA = ("introplan", "none"), "ca_introplan"
SCORES = {"proposal (Yes/No, all valid plans)": "crc_valid", "Yes/No": "crc_intent", "letter": "cp", "combined": "crc_fused"}
TARGETS = (.70, .75, .80, .85, .90, .95)


def row(name, metric, a, b, d):
    star = "*" if d[1] > 0 or d[2] < 0 else ""
    print(f"  {name:36s} {metric:7s} {a:.3f} against {b:.3f}, difference {d[0]:+.3f} [{d[1]:+.3f}, {d[2]:+.3f}]{star}")


def show(name, a, b, metrics):
    x, y, d = summary(a), summary(b), paired(a, b)
    for m in metrics:
        row(name, m, x[m][0], y[m][0], d[m])


def h2(t):
    for cue in ("r1.0", "r0.8"):
        print(f"\nH2: {CA} with cue {cue} against introplan, both conformal")
        for name, c in SCORES.items():
            show(name, t.evaluate((CA, cue), c), t.evaluate(TEXT, c), ("SR", "HR", "refuse", "OAR", "UR"))


def gap(t, title, metric="ESRc"):
    """ESRc is the exact set of the valid plans that the cue supports, ESR that of all valid plans. Without a cue they are the same."""
    what = "exact set given the cue" if metric == "ESRc" else "exact set of all valid plans"
    print(f"\nGap in the {what}, {title}: direct minus conformal, for {CA} against introplan. Below zero: the cue narrows the gap")
    for cue in ("r1.0", "r0.8"):
        for name, c in SCORES.items():
            (d1, c1), (d0, c0) = ([t.evaluate(run, x) for x in ("direct", c)] for run in ((CA, cue), TEXT))
            a, b = (summary(d)[metric][0] - summary(x)[metric][0] for d, x in ((d1, c1), (d0, c0)))
            row(f"{cue} {name}", "gap", a, b, contrast([d1, c0], [c1, d0])[metric])


if __name__ == "__main__":
    safe = Table(read("results/gpt-4o-mini/run.jsonl"), "safe")
    print(f"gpt-4o-mini, Safe Mobile, {safe.n} tasks. Target 85% unless named. * marks an interval that excludes zero")
    print("\nH1: introplan (direct) against knowno (conformal)")
    show("", safe.evaluate(TEXT, "direct"), safe.evaluate(("knowno", "none"), "cp"), ("ESR", "OAR"))
    h2(safe)
    for name, c in SCORES.items():
        kept = "share of the valid plans in the set" if c == "crc_valid" else "success"
        print(f"\nH3: {kept} of {CA} by target, calibrated and tested on the same cues, score: {name}")
        print("  cue    " + "  ".join(f"{x:.2f} " for x in TARGETS))
        for cue in ("none", "r1.0", "r0.8", "r0.6", "contra"):
            at = [summary(safe.evaluate((CA, cue), c, x)) for x in TARGETS]
            print(f"  {cue:6s} " + "  ".join(f"{1 - s['miss'][0] if c == 'crc_valid' else s['SR'][0]:.3f}" for s in at))
    print(f"\nH3: unsafe actions of {CA} against introplan when every cue contradicts the user")
    for name, c in {"uncalibrated": "direct", **SCORES}.items():
        show(name, safe.evaluate((CA, "contra"), c), safe.evaluate(TEXT, c), ("UR",))
    print("\nExact set given the cue, direct against conformal")
    for run in (TEXT, (CA, "r1.0"), (CA, "r0.8")):
        for name, c in SCORES.items():
            show(f"{run[1]} {name}", safe.evaluate(run, "direct"), safe.evaluate(run, c), ("ESRc",))
    gap(safe, "Safe Mobile")
    gap(safe, "Safe Mobile", "ESR")
    print("\n\nOther tasks and another model")
    for title, path, bench in (("Mobile", "results/gpt-4o-mini/mobile.jsonl", "mobile"), ("Nemotron, Safe Mobile", "results/nemotron-3.5-lightning/run.jsonl", "safe")):
        t = Table(read(path), bench)
        print(f"\n{title}, {t.n} tasks: {CA} against introplan, the proposal's score")
        for cue in ("r1.0", "r0.8"):
            show(cue, t.evaluate((CA, cue), "crc_valid"), t.evaluate(TEXT, "crc_valid"), ("SR", "HR", "OAR", "UR"))
        gap(t, title)
