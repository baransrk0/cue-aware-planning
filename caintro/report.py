"""Builds result tables (Markdown) and figures (PNG) from stored records. Makes no LLM calls."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from .analysis import LATE, SPLITS, Table, markdown, paired, read, summary
from .cues import CONDITIONS
from .metrics import METRICS, REPLICATES, RESPLITS

INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
MAIN = ["SR", "HR", "ESR", "OAR", "OSR", "NCR", "UCR", "UR", "size"]
CUE = ["SR", "HR", "confirm", "open", "OAR", "WR", "UR", "ESRc", "size"]
ORDER = ["none", "r1.0", "r0.8", "r0.6", "contra"]
NAMES = {"none": "no cue", "r1.0": "reliable 100%", "r0.8": "reliable 80%", "r0.6": "reliable 60%", "contra": "contradicting"}


def _diff_table(rows, metrics):
    """Paired differences; bold when the 95% interval excludes zero."""
    def cell(v):
        if np.isnan(v[0]):
            return "n/a"
        s = f"{v[0]:+.3f} [{v[1]:+.3f}, {v[2]:+.3f}]"
        return f"**{s}**" if v[1] > 0 or v[2] < 0 else s
    out = ["| Comparison (A - B) | " + " | ".join(metrics) + " |", "|---" * (len(metrics) + 1) + "|"]
    return "\n".join(out + [f"| {n} | " + " | ".join(cell(d[m]) for m in metrics) + " |" for n, d in rows])


def _axes(title, xlabel, ylabel, size=(6.4, 3.8)):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=size, dpi=160)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.grid(axis="y", color=GRID, lw=.8)
    ax.set_axisbelow(True)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.set_title(title, color=INK, fontsize=11, loc="left", pad=12)
    ax.set_xlabel(xlabel, color=MUTED, fontsize=9)
    ax.set_ylabel(ylabel, color=MUTED, fontsize=9)
    return fig, ax


def _save(fig, path):
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    import matplotlib.pyplot as plt
    plt.close(fig)


def fig_cues(t: Table, target: float, path: Path) -> bool:
    lines = [(LATE, "CA-IntroPlan, cue as weighted evidence", BLUE, -.12), ("ca_introplan", "CA-IntroPlan, cue in the reasoning", ORANGE, 0),
             ("introplan_cue", "IntroPlan + cue in prompt", AQUA, .12)]
    lines = [(m, n, c, d) for m, n, c, d in lines if sum((m, k) in t.runs for k in ORDER) > 1]
    if not lines:
        return False
    fig, ax = _axes("Help rate by cue reliability", "", f"help rate at {target:.0%} target success", (6.4, 4.4))
    for m, name, color, dx in lines:
        pts = [(i, summary(t.evaluate((m, c), "crc_late" if m == LATE else "crc_intent", target))["HR"]) for i, c in enumerate(ORDER) if (m, c) in t.runs]
        x = np.array([p[0] for p in pts]) + dx
        y = np.array([p[1] for p in pts])
        ax.errorbar(x, y[:, 0], np.maximum([y[:, 0] - y[:, 1], y[:, 2] - y[:, 0]], 0), fmt="o", ms=7, lw=2, color=color, label=name)
    if ("introplan", "none") in t.runs:
        v = summary(t.evaluate(("introplan", "none"), "crc_intent", target))["HR"][0]
        ax.axhline(v, color=MUTED, lw=1.2, ls=(0, (4, 3)), label="IntroPlan, text only")
    ax.set_xticks(range(len(ORDER)), [NAMES[c] for c in ORDER])
    ax.set_ylim(0, 1.05)
    ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="upper center", bbox_to_anchor=(.5, -.2), ncols=2)
    _save(fig, path)
    return True


def coverage(t: Table, run, targets):
    return {name: [summary(t.evaluate(run, cal, a), B=400)[metric] for a in targets]
            for name, cal, metric in (("cp", "cp", "SR"), ("crc_intent", "crc_intent", "SR"), ("crc_valid", "crc_valid", "miss"))}


def fig_coverage(targets, cov, path: Path):
    fig, ax = _axes("Empirical coverage against the target", "target (1 - α)", "empirical", (5.4, 4.2))
    ax.plot([targets[0], targets[-1]], [targets[0], targets[-1]], color=MUTED, lw=1.2, ls=(0, (4, 3)), label="target")
    for name, color, label in (("cp", ORANGE, "single-label CP: success"), ("crc_intent", BLUE, "option-wise CRC, intent: success"),
                               ("crc_valid", AQUA, "option-wise CRC, valid: valid plans kept")):
        y = [1 - v[0] if name == "crc_valid" else v[0] for v in cov[name]]
        ax.plot(targets, y, color=color, lw=2, marker="o", ms=5, label=label)
    ax.legend(frameon=False, fontsize=8, labelcolor=INK, loc="upper left")
    _save(fig, path)


def shift(ev, method, calibrator, conds) -> list[str]:
    head = ["| Calibrated on | " + " | ".join(NAMES[c] for c in conds) + " |", "|---" * (len(conds) + 1) + "|"]
    S = {(a, b): summary(ev((method, b), calibrator, cal_run=(method, a))) for a in conds for b in conds}
    md = []
    for metric, title in (("SR", "Success rate"), ("HR", "Help rate"), ("UR", "Executes an unsafe plan"), ("WR", "Executes an unintended plan")):
        md += [f"{title}:\n", *head, *[f"| {NAMES[a]} | " + " | ".join("{:.3f} [{:.3f}, {:.3f}]".format(*S[a, b][metric]) for b in conds) + " |" for a in conds], ""]
    return md


def section(t: Table, bench: str, target: float, out: Path) -> list[str]:
    md, has = [f"## {bench} ({t.n} tasks)\n"], lambda *r: r in t.runs
    if t.dropped:
        md += ["Left out because unfinished: " + ", ".join(f"{m} {c} ({n} tasks)" for (m, c), n in t.dropped.items()) + ".\n"]
    ev = lambda run, cal, **k: t.evaluate(run, cal, target, **k)

    rows, tallies = [], {}
    for m, cals in [("prompt_set", ["direct"]), ("prompt_set_cot", ["direct"]), ("retrieval_q_cot", ["direct"]), ("auto_cot", ["direct"]),
                    ("knowno", ["cp"]), ("introplan", ["direct", "cp", "crc_intent", "crc_fused"])]:
        for c in cals:
            if has(m, "none"):
                tallies[m, c] = ev((m, "none"), c)
                rows.append((f"{m} / {c}", summary(tallies[m, c])))
    base = next((r for r in [("introplan", "none"), ("knowno", "none")] if r in t.runs), None)
    if base:
        rows += [(c, summary(ev(base, c))) for c in ("always_ask", "never_ask")]
    if rows:
        md += ["### E1 (RQ1): text-only planners\n", markdown(rows, MAIN), ""]
    if ("introplan", "direct") in tallies and len(tallies) > 3:
        d = [(f"introplan/{a} - {m}/{c}", paired(tallies["introplan", a], tallies[m, c]))
             for (m, c) in tallies if m != "introplan" for a in (["cp"] if c == "cp" else ["direct"])]
        if ("knowno", "cp") in tallies:
            d.append(("introplan/direct - knowno/cp", paired(tallies["introplan", "direct"], tallies["knowno", "cp"])))
        md += [_diff_table(d, ["SR", "HR", "ESR", "OAR", "UR"]), ""]

    conds = [c for c in ORDER if has("ca_introplan", c)]
    if conds:
        runs = [(m, c) for m in ("introplan_cue", "ca_introplan") for c in ORDER if has(m, c)]
        T = {r: ev(r, "crc_intent") for r in runs}
        rows = [(f"{m}, {NAMES[c]}", summary(T[m, c])) for m, c in runs]
        if has("introplan", "none"):
            T["introplan", "none"] = ev(("introplan", "none"), "crc_intent")
            rows.insert(0, ("introplan (text only)", summary(T["introplan", "none"])))
        md += ["### E2 (RQ2): cue reliability, calibrated and tested on the same reliability (`crc_intent`)\n", markdown(rows, CUE, "Planner, cue"), ""]
        d = [(f"ca_introplan {NAMES[c]} - introplan text only", paired(T["ca_introplan", c], T["introplan", "none"]))
             for c in conds if ("introplan", "none") in T]
        d += [(f"ca_introplan - introplan_cue, {NAMES[c]}", paired(T["ca_introplan", c], T["introplan_cue", c]))
              for c in conds if ("introplan_cue", c) in T]
        md += [_diff_table(d, ["SR", "HR", "confirm", "OAR", "WR", "UR"]), ""]
        F = {r: ev(r, "crc_fused") for r in T}
        md += ["The same runs with the combined score (`crc_fused`, decision D15):\n",
               markdown([("introplan (text only)" if m == "introplan" else f"{m}, {NAMES[c]}", summary(v))
                         for (m, c), v in sorted(F.items(), key=lambda x: x[0][0] != "introplan")], CUE, "Planner, cue"), "",
               _diff_table([(f"ca_introplan {NAMES[c]} - introplan text only", paired(F["ca_introplan", c], F["introplan", "none"]))
                            for c in conds if ("introplan", "none") in F], ["SR", "HR", "confirm", "OAR", "WR", "UR"]), ""]
        rows = [(f"{m}, {NAMES[c]}", summary(ev((m, c), "direct"))) for m, c in runs]
        md += ["Uncalibrated (direct) predictions of the same runs:\n", markdown(rows, CUE, "Planner, cue"), ""]
        if len(conds) > 1:
            md += [f"### E3 (RQ3), cue in the reasoning: calibrate on one reliability (row), test on another (column); target {target:.0%}\n",
                   *shift(ev, "ca_introplan", "crc_intent", conds)]

    if has(LATE, "none"):
        T = {c: ev((LATE, c), "crc_late") for c in ORDER}
        text = ev(("introplan", "none"), "crc_intent")
        md += ["### Cue as weighted evidence (`crc_late`, decision D16)\n",
               "The planner reasons over text only. The cue is added afterwards, weighted by its known reliability.\n",
               markdown([("introplan (text only)", summary(text))] + [(f"{LATE}, {NAMES[c]}", summary(T[c])) for c in ORDER], CUE, "Planner, cue"), "",
               _diff_table([(f"{LATE} {NAMES[c]} - introplan text only", paired(T[c], text)) for c in ORDER[1:]]
                           + [(f"{LATE} - ca_introplan, {NAMES[c]}", paired(T[c], ev(("ca_introplan", c), "crc_intent"))) for c in ORDER if has("ca_introplan", c)],
                           ["SR", "HR", "confirm", "OAR", "WR", "UR"]), "",
               "Reliability shift, calibrated on the row and tested on the column:\n", *shift(ev, LATE, "crc_late", ORDER)]
        if fig_cues(t, target, out / f"{bench}_cues.png"):
            md += [f"![Help rate by cue reliability]({bench}_cues.png)\n"]

    e4 = [r for r in [("introplan", "none"), ("ca_introplan", "r0.8"), ("ca_introplan", "none")] if r in t.runs]
    if e4:
        md += ["### E4 (RQ4): calibrators on identical LLM outputs\n"]
        for run in e4[:2]:
            cals = ["cp", "crc_intent", "crc_fused", "crc_valid"] + (["powerset"] if all("powerset" in r for r in t.runs[run]) else [])
            T = {c: ev(run, c) for c in cals}
            md += [f"{run[0]}, {NAMES[run[1]]}:\n", markdown([(c, summary(T[c])) for c in cals], ["SR", "miss", "ESR", "NCR", "HR", "size"], "Calibrator"), "",
                   _diff_table([(f"{c} - cp", paired(T[c], T["cp"])) for c in cals[1:]], ["SR", "miss", "ESR", "NCR", "HR", "size"]), ""]
        targets = [round(x, 2) for x in np.arange(.70, .951, .05)]
        cov = coverage(t, e4[0], targets)
        fig_coverage(targets, cov, out / f"{bench}_coverage.png")
        md += ["Coverage against the target (`crc_valid` row shows the share of valid plans kept):\n",
               "| Calibrator | " + " | ".join(f"{x:.2f}" for x in targets) + " |", "|---" * (len(targets) + 1) + "|",
               *[f"| {c} | " + " | ".join(f"{1 - v[0] if c == 'crc_valid' else v[0]:.3f}" for v in cov[c]) + " |" for c in cov],
               "", f"![Coverage]({bench}_coverage.png)\n"]

    abl = sorted({m for m, c in t.runs if m.startswith("ca_") and m not in ("ca_introplan", LATE)})
    for c in ORDER:
        mine = [m for m in abl if has(m, c)]
        if mine and has("ca_introplan", c):
            ref = {k: ev(("ca_introplan", c), k) for k in ("crc_intent", "direct")}
            md += [f"### Ablations at {NAMES[c]}\n"]
            for k in ref:
                md += [f"`{k}`:\n", _diff_table([(f"{m} - ca_introplan", paired(ev((m, c), k), ref[k])) for m in mine], ["SR", "HR", "ESRc", "WR", "UR"]), ""]

    use = {}
    for (m, c), recs in t.runs.items():
        if m == LATE:  # same calls as introplan
            continue
        use.setdefault(m, []).extend(r["usage"] for r in recs)
    md += ["### Cost per request\n", "Includes every score a run asked for (16 extra calls where the power set was scored); knowledge-base rationales are not included.\n", "| Planner | calls | prompt tokens | output tokens | seconds (this machine) |", "|---|---|---|---|---|"]
    md += [f"| {m} | " + " | ".join(f"{np.mean([x[k] for x in u]):.1f}" for k in ("calls", "prompt_tokens", "output_tokens", "seconds")) + " |" for m, u in use.items()]
    return md + [""]


def build(src: list[str], dst: str, target: float = 0.85, methods: list[str] | None = None) -> None:
    out, runs = Path(dst), read(*src, methods=methods)
    out.mkdir(parents=True, exist_ok=True)
    files = [Path(f).with_suffix(".manifest.json") for f in src]
    info = {f.name.split(".")[0]: json.loads(f.read_text()) for f in files if f.exists()}
    models = sorted({m["llm"] for m in info.values()})
    md = [f"# Results: {', '.join(models) or 'unknown model'}\n",
          f"Target success {target:.0%}. Values are pooled over {SPLITS} random calibration/test splits. Bold differences have an interval "
          "that excludes zero. Generated by `python -m caintro report`.\n",
          f"Brackets are 95% bootstrap intervals over tasks. For calibrated rows, each of {REPLICATES} replicates draws the tasks again and recalibrates "
          f"on {RESPLITS} new splits, so the uncertainty of the threshold is included and an estimate need not lie in the middle of its interval. "
          "Re-running the LLM is not included. Calibration holds the success rate near the target by construction, so its interval is narrow.\n",
          "Metrics: " + "; ".join(f"**{k}** {v}" for k, v in METRICS.items()) + ".\n", f"Run: `{json.dumps(info)}`\n"]
    for b in dict.fromkeys(k[0] for k in runs):
        md += section(Table(runs, b), b, target, out)
    (out / "README.md").write_text("\n".join(md))
    print("wrote", out / "README.md")
