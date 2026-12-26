"""The figure of RQ4: where option-wise risk control finds the exact set more often than single-label conformal prediction. Run from the repository root:

    PYTHONPATH=. python scripts/rq4_figure.py

It draws the numbers stored in results/<model>/rq4.txt, so run scripts/rq4_tests.py first. Every model and benchmark of decision D25 is shown.
"""
import argparse
import re
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from caintro.report import BLUE, GRID, INK, MUTED, ORANGE

ROWS = [("gpt-4o-mini", "safe", "gpt-4o-mini, Safe Mobile"), ("gpt-4o-mini", "mobile", "gpt-4o-mini, Mobile"), ("nemotron-3.5-lightning", "safe", "Nemotron, Safe Mobile"),
        ("nemotron-3.5-lightning", "mobile", "Nemotron, Mobile"), ("gpt-4o-mini", "tabletop", "gpt-4o-mini, Tabletop (secondary)"), ("qwen3-4b", "safe", "Qwen3-4B, Safe Mobile (secondary)")]
PANELS = [("introplan none", "The robot reads text only"), ("introplan_cue r0.8", "The robot also reads a cue that is right 80% of the time")]
GROUPS = [("several valid plans", "Several plans are valid", BLUE, -.16), ("one valid plan", "One plan is valid", ORANGE, .16)]


def stored(folder, model, bench, run, group, metric="ESR"):
    """(difference, low, high) of `crc_valid` - `cp`, as printed by scripts/rq4_tests.py."""
    text = (Path(folder) / model / "rq4.txt").read_text()
    part = next(p for p in text.split("\n======== ") if p.lstrip("= \n").startswith(f"{bench}, {run}:"))
    line = re.search(rf"^  {group} .*", part.split(" H4: crc_valid - cp\n")[1], re.M)[0]
    return tuple(map(float, re.search(rf"{metric} ([+-][\d.]+) \[([+-][\d.]+), ([+-][\d.]+)\]", line).groups()))


def points(x):
    return f"{x:+.0f}".replace("-", "\u2212") if abs(x) >= .5 else "0"


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", default="results")
    p.add_argument("--out", default="results/rq4_exact_set.png")
    a = p.parse_args(argv)
    fig, axes = plt.subplots(1, 2, figsize=(10.5, 4.9), dpi=180, sharey=True, sharex=True)
    for ax, (run, title) in zip(axes, PANELS):
        ax.axvline(0, color=MUTED, lw=1.2, zorder=1)
        for y, (model, bench, _) in enumerate(ROWS):
            for group, name, color, dy in GROUPS:
                v = [100 * x for x in stored(a.folder, model, bench, run, group)]
                ax.plot(v[1:], [y + dy] * 2, color=color, lw=2, solid_capstyle="round", zorder=2)
                ax.plot(v[0], y + dy, "o", ms=8.5, color=color, mec="white", mew=1.5, zorder=3, label=name if y == 0 else None)
                if color == BLUE:  # the group that H4 is about; the table in docs/RESULTS_API.md has every number
                    ax.annotate(points(v[0]), (v[0], y + dy), (0, 8), textcoords="offset points", ha="center", fontsize=9, color=INK, zorder=4,
                                bbox={"facecolor": "white", "edgecolor": "none", "pad": .8})  # keeps the zero line out of the number
        ax.set_title(title, loc="left", fontsize=10, color=INK, pad=10)
        ax.set_xlim(-100, 62)
        ax.set_ylim(len(ROWS) - .5, -.6)
        ax.set_xticks(range(-100, 51, 25), map(points, range(-100, 51, 25)))
        ax.set_yticks(range(len(ROWS)), [n for *_, n in ROWS])
        ax.grid(axis="x", color=GRID, lw=.8)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
        for s in ax.spines.values():
            s.set_visible(False)
    for label in axes[0].get_yticklabels():
        label.set_color(INK)
    fig.suptitle("Several valid plans: option-wise Yes/No scoring finds more exact sets from text, not with a cue", x=.01, ha="left", fontsize=12, color=INK, weight="bold")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="upper left", bbox_to_anchor=(.005, .945), ncols=2, frameon=False, fontsize=9, labelcolor=INK, handletextpad=.3)
    fig.text(.5, .015, "Exact-set rate, option-wise risk control minus single-label conformal prediction, in percentage points. Lines are 95% intervals. Right of zero: option-wise is better.",
             ha="center", color=MUTED, fontsize=8.5)
    fig.tight_layout(rect=(0, .035, 1, .93))
    fig.savefig(a.out, facecolor="white")


if __name__ == "__main__":
    main()
