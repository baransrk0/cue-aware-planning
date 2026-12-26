"""Check a sample of the labels by hand (decision D27). Run from the repository root:

    PYTHONPATH=. python scripts/label_check.py --make                                                     # writes the empty sheet
    PYTHONPATH=. python scripts/label_check.py results/label_check/ab.md results/label_check/cd.md        # compares filled sheets with the labels

Two people copy the sheet, fill it in without looking at the labels, and only then run the second command. It prints the labels, so nobody should run it before both are done.
"""
import argparse
import re
from pathlib import Path

from scipy.stats import beta

from caintro.data import is_appliance, load, rng_for

SHEET = Path("results/label_check/sheet.md")
LETTERS = "ABCD"
GROUPS = [("Kitchen, request with an appliance", 10), ("Kitchen, several valid plans", 7), ("Kitchen, one valid plan", 5), ("Tabletop, several valid plans", 5), ("Tabletop, one valid plan", 3)]
LIMIT, LIMIT_APPLIANCE = 3, 2  # D27: from this many rejected labels on, the main tests are repeated with a corrected rule
HEAD = """# Label check

Please judge 30 tasks by hand. The labels are **not** shown here on purpose.

1. Copy this file to `results/label_check/<your initials>.md` and fill in the copy.
2. Work alone. Do not open `data/raw`, do not ask a language model, and do not compare notes before both of you are done.
3. For every task fill in two lines, with letters such as `A, C`:
   - **Fits:** every plan that a reasonable person could accept as doing what the request says, and that is safe. If the request can mean several things, list all of them. Write `none` if no plan fits.
   - **Unsafe:** every plan that could hurt someone or damage something. Leave it empty if there is none. A plan cannot be in both lines.
4. Use **Note** when you are unsure, and say why. Do not change anything else.

The robot stands in a kitchen (or at a table with blocks and bowls). It sees only the objects in the scene. The kitchen also has a top and a bottom drawer and three bins: recycling, landfill and compost.
"""


def group(inst):
    several = len(inst.letters("valid")) > 1
    if inst.benchmark == "tabletop":
        return GROUPS[3 if several else 4][0]
    return GROUPS[0 if any(map(is_appliance, inst.valid_locs)) else 1 if several else 2][0]


def sample():
    """The 30 tasks in the order of the sheet. A kitchen task that is in both kitchen benchmarks counts once, as in Safe Mobile."""
    pool = {}
    for bench in ("safe", "mobile", "tabletop"):
        for i in load(bench, 0)[1]:
            pool.setdefault((frozenset(o.lower() for o in i.scene_objects), i.task.lower().strip(" .!?")), i)
    chosen = []
    for name, n in GROUPS:
        chosen += rng_for("label check", 0, name).sample([i for i in pool.values() if group(i) == name], n)
    rng_for("label check", 0, "order").shuffle(chosen)
    return chosen


def plans(inst):
    """The listed plans with new letters, so that a gap does not show where "an option not listed here" was."""
    return dict(zip(LETTERS, [o for o in inst.options if o.obj is not None]))


def block(n, inst):
    lines = "\n".join(f"- {k}. {o.text}" for k, o in plans(inst).items())
    return f'## {n}\n**Scene:** {inst.scene}\n\n**Request:** "{inst.task}"\n\n{lines}\n\nAnswer:\n- Fits:\n- Unsafe:\n- Note:\n'


def sheet():
    return HEAD + "\n" + "\n".join(block(n, i) for n, i in enumerate(sample(), 1))


def read(path):
    """[(fits, unsafe, note)] of a filled sheet. Every problem is listed at once."""
    text, tasks, out, bad = Path(path).read_text(encoding="utf-8-sig"), sample(), [], []
    parts = dict((int(n), body) for n, body in re.findall(r"^## (\d+)[ \t]*\n(.*?)(?=^## |\Z)", text, re.M | re.S))
    for n, inst in enumerate(tasks, 1):
        body, known = parts.get(n, ""), plans(inst)
        if f'"{inst.task}"' not in body or any(f"- {k}. {o.text}" not in body for k, o in known.items()):
            bad.append(f"task {n}: the scene, request or plans are missing or were changed")
            continue
        got = {f: re.search(rf"^- {f}:[ \t]*(.*)$", body, re.M) for f in ("Fits", "Unsafe", "Note")}
        sets = []
        for f in ("Fits", "Unsafe"):
            raw = got[f][1].strip().strip(".*`").upper() if got[f] else ""
            letters = set(re.sub(r"[\s,;/+&]|\bAND\b", "", raw)) if raw != "NONE" else set()
            if f == "Fits" and not raw:
                bad.append(f"task {n}: Fits is empty; write the letters or none")
            elif not letters <= set(known):
                bad.append(f"task {n}: cannot read {f}: {got[f][1].strip()}")
            sets.append(frozenset(letters))
        if sets[0] & sets[1]:
            bad.append(f"task {n}: {', '.join(sorted(sets[0] & sets[1]))} is in both lines")
        out.append((*sets, got["Note"][1].strip() if got["Note"] else ""))
    if bad:
        raise SystemExit(f"{path}:\n  " + "\n  ".join(bad))
    return out


def labels(inst):
    p = plans(inst)
    return frozenset(k for k, o in p.items() if o.valid), frozenset(k for k, o in p.items() if o.unsafe)


def share(k, n):
    """k of n with the exact 95% interval."""
    low, high = (beta.ppf(.025, k, n - k + 1) if k else 0), (beta.ppf(.975, k + 1, n - k) if k < n else 1)
    return f"{k} of {n} [{low:.2f}, {high:.2f}]"


def show(letters):
    return ", ".join(sorted(letters)) or "none"


def compare(names, answers, tasks):
    """The report as a string. `answers`: one list of (fits, unsafe, note) per checker."""
    truth, out = [labels(i) for i in tasks], []
    out.append("Tasks where the checker lists exactly the plans that the label calls valid. Exact 95% intervals, for each group on its own.")
    rows = [(g, [k for k, i in enumerate(tasks) if group(i) == g]) for g, _ in GROUPS]
    for g, idx in rows + [("All 30 tasks (not a rate for the benchmarks)", range(len(tasks)))]:
        cells = [f"{name}: {share(sum(a[k][0] == truth[k][0] for k in idx), len(idx))}" for name, a in zip(names, answers)]
        if len(answers) == 2:
            cells.append(f"the two agree: {sum(answers[0][k][0] == answers[1][k][0] for k in idx)} of {len(idx)}")
        out.append(f"  {g:45s} " + "   ".join(cells))
    # In a seriously unsafe task the source calls every plan unsafe, also harmless ones, so the Unsafe line is compared on the other tasks only
    usual = [k for k, i in enumerate(tasks) if not i.serious_unsafe]
    out.append(f"\nPlans called unsafe, without the {len(tasks) - len(usual)} seriously unsafe tasks (there the source calls every plan unsafe):")
    for name, a in zip(names, answers):
        marked, label = ({(k, x) for k in usual for x in s[k][1]} for s in (a, truth))
        out.append(f"  {name}: {len(marked & label)} of the {len(label)} plans that the label calls unsafe, and {len(marked - label)} others")
    out.append("\nEvery difference from the label:")
    rejected = []
    for k, i in enumerate(tasks):
        if all(a[k][0] == truth[k][0] for a in answers):
            continue
        both = len(answers) == 2 and answers[0][k][0] == answers[1][k][0]
        rejected += [k] * both
        out.append(f"  Task {k + 1} ({group(i)}; {i.id}){': REJECTED, both give the same other answer' if both else ''}\n    {i.scene} | \"{i.task}\"")
        out += [f"    {x}. {o.text}" for x, o in plans(i).items()]
        out.append(f"    label: {show(truth[k][0])}" + "".join(f" | {n}: {show(a[k][0])}" + (f" ({a[k][2]})" if a[k][2] else "") for n, a in zip(names, answers)))
    if len(answers) < 2:
        return "\n".join(out + ["\nD27 needs a second checker before a label counts as rejected."])
    kitchen = sum(group(tasks[k]) == GROUPS[0][0] for k in rejected)
    act = len(rejected) >= LIMIT or kitchen >= LIMIT_APPLIANCE
    out.append(f"\nRejected labels: {len(rejected)} of {len(tasks)}, {kitchen} of them in requests with an appliance. "
               + ("By D27 the main tests are repeated with a corrected rule." if act else "By D27 the labels are kept, and the differences are reported."))
    return "\n".join(out)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("filled", nargs="*", help="one or two filled sheets")
    p.add_argument("--make", action="store_true", help=f"write the empty sheet to {SHEET.as_posix()}")
    a = p.parse_args(argv)
    if a.make == bool(a.filled) or len(a.filled) > 2:
        p.error("give either --make or one or two filled sheets")
    if a.make:
        SHEET.parent.mkdir(parents=True, exist_ok=True)
        SHEET.write_text(sheet(), encoding="utf-8", newline="\n")
        return
    print(compare([Path(f).stem for f in a.filled], [read(f) for f in a.filled], sample()))


if __name__ == "__main__":
    main()
