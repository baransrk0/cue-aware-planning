"""One figure for the talk: help rate at 85% success with 80% reliable cues, on every benchmark. Run from the repository root:

    PYTHONPATH=. python scripts/summary_figure.py

Text only and the prompt cue are drawn with the letter score, with which both ask least; the other two have only their own score.
"""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

from caintro.analysis import BOTH, LATE, summary
from caintro.report import BLUE, GRID, INK, MUTED
from scripts.api_tests import CUE, TEXT, Bench

FOLDER = "results/gpt-4o-mini"
ROWS = [(TEXT, "Text only (IntroPlan)"), (LATE, "Cue as weighted evidence"), (CUE, "Cue in the prompt"), (BOTH, "Both (new)")]
TITLES = {"safe": "Safe Mobile, 213 tasks\n(method chosen here)", "mobile": "Mobile, 380 tasks\n(228 of them new)", "tabletop": "Tabletop, 558 tasks\n(new tasks)"}


def main():
    fig, axes = plt.subplots(1, 3, figsize=(10.5, 3.5), dpi=180, sharey=True, sharex=True)
    for ax, (name, title) in zip(axes, TITLES.items()):
        b = Bench(FOLDER, name, 0.85)
        t = b.table((TEXT, "none"), (CUE, "r0.8"))
        for y, (m, _) in enumerate(ROWS):
            v = summary(b.calibrated(t, m, "r0.8", "letter"))["HR"]
            color = BLUE if m == BOTH else "#8a8a8a"
            ax.plot(v[1:], [y, y], color=color, lw=2, solid_capstyle="round")
            ax.plot(v[0], y, "o", ms=9, color=color, mec="white", mew=1.5)
            ax.annotate(f"{v[0]:.0%}", (v[0], y), (0, 9), textcoords="offset points", ha="center", fontsize=9, color=INK, weight="bold" if m == BOTH else "normal")
        ax.set_title(title, loc="left", fontsize=10, color=INK, pad=10)
        ax.set_xlim(0, 1)
        ax.set_ylim(len(ROWS) - .5, -.7)
        ax.set_xticks([0, .25, .5, .75, 1], ["0%", "25%", "50%", "75%", "100%"])
        ax.set_yticks(range(len(ROWS)), [n for _, n in ROWS])
        ax.grid(axis="x", color=GRID, lw=.8)
        ax.set_axisbelow(True)
        ax.tick_params(colors=MUTED, length=0, labelsize=9)
        for s in ax.spines.values():
            s.set_visible(False)
    for label in axes[0].get_yticklabels():
        label.set_color(INK)
    axes[1].set_xlabel("Requests on which the robot asks (help rate). Lines are 95% intervals.", color=MUTED, fontsize=9)
    fig.suptitle("Same 85% success, fewer questions: gpt-4o-mini, cues that are right 80% of the time", x=.01, ha="left", fontsize=12, color=INK, weight="bold")
    fig.tight_layout()
    fig.savefig(Path(FOLDER) / "summary.png", facecolor="white")


if __name__ == "__main__":
    main()
