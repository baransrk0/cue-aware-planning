"""Is the cue-aware knowledge base worth it? Compares it with simply adding the cue to IntroPlan's prompt.

Uses the tasks finished for both (the report skips `introplan_cue` until its run is complete). Run from the repository root.
"""
import sys

from caintro.analysis import LATE, Table, paired, read, summary

cond = sys.argv[1] if len(sys.argv) > 1 else "r1.0"
runs = read("results/qwen3-4b/run.jsonl")
done = set(runs["safe", "introplan_cue", cond])
keep = {("introplan_cue", cond), ("ca_introplan", cond), ("introplan", "none")}
t = Table({k: {i: r for i, r in v.items() if i in done} for k, v in runs.items() if k[1:] in keep}, "safe")
print(f"{t.n} tasks, cue {cond}, target 85%")
show = lambda name, s: print(f"{name:38s}" + "  ".join(f"{m} {s[m][0]:+.3f} [{s[m][1]:+.3f}, {s[m][2]:+.3f}]" for m in ("SR", "HR", "WR", "UR")))
rows = {"introplan, text only (proposal score)": (("introplan", "none"), "crc_intent"),
        "introplan_cue (proposal score)": (("introplan_cue", cond), "crc_intent"),
        "introplan_cue (combined score)": (("introplan_cue", cond), "crc_fused"),
        "ca_introplan (proposal score)": (("ca_introplan", cond), "crc_intent"),
        "ca_introplan (combined score)": (("ca_introplan", cond), "crc_fused"),
        "ca_late": ((LATE, cond), "crc_late"),
        "introplan_cue, uncalibrated": (("introplan_cue", cond), "direct"),
        "ca_introplan, uncalibrated": (("ca_introplan", cond), "direct")}
T = {k: t.evaluate(*v) for k, v in rows.items()}
for k in T:
    show(k, summary(T[k]))
print("\nPaired differences")
for a, b in (("ca_introplan (proposal score)", "introplan_cue (proposal score)"), ("ca_introplan (combined score)", "introplan_cue (combined score)"),
             ("ca_late", "introplan_cue (proposal score)"), ("ca_introplan, uncalibrated", "introplan_cue, uncalibrated")):
    print(f"{a} - {b}")
    show("", paired(T[a], T[b]))
