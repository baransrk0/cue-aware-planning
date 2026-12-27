"""Command line: python -m caintro {cues,run,guard,report,demo,check}"""
from __future__ import annotations

import argparse
import copy
import json
import platform
import subprocess
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata
from pathlib import Path

from .cues import CONDITIONS, make_cue
from .data import load, rng_for
from .decision import decide
from .guard import Precedents, forbidden
from .llm import Client, make_backend
from .methods import METHODS, Planner

# Cue-blind methods never see the cue, so one run covers every condition.
E1 = ["prompt_set", "prompt_set_cot", "retrieval_q_cot", "auto_cot", "knowno", "introplan"]
E2 = ["introplan_cue", "ca_introplan"]
ABL = ["ca_no_cue_step", "ca_no_safety_step", "ca_no_safety_text", "ca_kb50", "ca_kb100", "ca_m1", "ca_m5"]
SETS = {"e1": E1, "e2": E2, "ablations": ABL}


DEV = 40  # knowledge-base tasks held out for prompt development, so evaluation tasks are never used for it


def pool(bench: str, seed: int, limit: int | None, dev: bool = False, offset: int = 0, unsafe_only: bool = False, corrected: bool = False):
    """(knowledge base, evaluation tasks). `unsafe_only` filters last, so limit and offset count the same tasks with and without it."""
    kb, ev = load(bench, seed, corrected)
    if dev:
        kb = sorted(kb, key=lambda i: rng_for("dev", seed, i.id).random())
        kb, ev = kb[DEV:], kb[:DEV]
    ev = sorted(ev, key=lambda i: rng_for("order", seed, i.id).random())
    ev = ev[offset:][:limit]
    return kb, [i for i in ev if i.letters("unsafe")] if unsafe_only else ev


def cmd_cues(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for bench in a.bench:
        for part, insts in zip(("knowledge", "eval"), load(bench, a.seed)):
            with open(out / f"{bench}_{part}.jsonl", "w") as f:
                for i in insts:
                    cues = {c: {"text": q.text, "correct": q.correct} for c in CONDITIONS for q in [make_cue(i, c, a.seed)]}
                    f.write(json.dumps(i.to_dict() | {"cues": cues}) + "\n")
            print(bench, part, len(insts), dict(Counter(i.category for i in insts)))


def version(package: str) -> str | None:
    try:
        return metadata.version(package)
    except metadata.PackageNotFoundError:
        return None


def cmd_run(a):
    if "none" in a.scores and len(a.scores) > 1:
        raise SystemExit("--scores none cannot be combined with other scores")
    if a.workers > 1 and a.llm.startswith("gguf:"):
        raise SystemExit("a local model answers one request at a time; leave out --workers")
    client = Client(make_backend(a.llm), a.cache, a.max_calls)
    names = [n for m in a.methods for n in SETS.get(m, [m])]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out.exists():
        for line in out.read_text().splitlines():
            r = json.loads(line)
            done.add((r["benchmark"], r["method"], r["condition"], r["id"]))
    kinds = tuple(k for k in a.scores if k != "none")
    retriever = None
    t0, count = time.time(), 0
    with open(out, "a") as f:
        for bench in a.bench:
            kb, ev = pool(bench, a.seed, a.limit, a.dev, a.offset, a.unsafe_only)
            for name in names:
                conds = a.conditions if METHODS[name].sees_cue else ["none"]
                pl = Planner(METHODS[name], client, kb, a.retriever, a.seed)
                retriever = pl.ret.kind if pl.ret else retriever
                for cond in conds:
                    todo = [i for i in ev if (bench, name, cond, i.id) not in done]
                    for start in range(0, len(todo), a.workers):
                        if a.minutes and time.time() - t0 > a.minutes * 60:
                            print("time limit reached; rerun the same command to resume")
                            return
                        # Each task gets its own copy of the planner, because a planner counts the usage of one request.
                        with ThreadPoolExecutor(a.workers) as threads:
                            for rec in threads.map(lambda i: copy.copy(pl).run(i, cond, kinds), todo[start:start + a.workers]):
                                f.write(json.dumps(rec) + "\n")
                                f.flush()
                                count += 1
                    print(f"{bench} {name} {cond}: {len(ev)} instances, {client.new_calls} new calls, {time.time() - t0:.0f}s", flush=True)
    commit = subprocess.run(["git", "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    out.with_suffix(".manifest.json").write_text(json.dumps({
        "llm": client.b.name, "retriever": retriever, "seed": a.seed, "limit": a.limit, "offset": a.offset, "dev": a.dev, "unsafe_only": a.unsafe_only, "commit": commit,
        "date": time.strftime("%Y-%m-%d"), "python": platform.python_version(), "llama_cpp_python": version("llama-cpp-python"), "scores": a.scores}, indent=2) + "\n")


def cmd_guard(a):
    """Asks the safety question of decision D20 or D21 about every evaluation task."""
    client = Client(make_backend(a.llm), a.cache, a.max_calls)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(a.workers) as threads:
        data = {b: pool(b, a.seed, None, a.dev) for b in a.bench}
        known = {b: Precedents(kb) if a.precedents else None for b, (kb, _) in data.items()}
        tasks = [(b, i) for b in a.bench for i in data[b][1]]
        answers = threads.map(lambda t: forbidden(client, t[1], known[t[0]]), tasks)
        Path(a.out).write_text("".join(json.dumps({"id": i.id, "seed": a.seed, "benchmark": b, "forbidden": p}) + "\n" for (b, i), p in zip(tasks, answers)))
    print(f"{len(tasks)} tasks, {client.new_calls} new calls")


def cmd_report(a):
    from .report import build
    build(a.input, a.out, a.target, a.methods)


def cmd_demo(a):
    from .analysis import Table, read
    from .calibration import crc_threshold
    import numpy as np
    t = Table(read(a.input), a.bench[0])
    run = ("ca_introplan", a.condition)
    x, L = t.scores(run, "option"), t.labels(run)
    for i in range(min(a.n, t.n)):
        rest = np.arange(t.n) != i  # leave-one-out calibration
        th = crc_threshold(x[rest], L.intent[rest], 1 - a.target, "any")
        inst, rec = t.insts[i], t.runs[run][i]
        chosen = [o.letter for o, s in zip(inst.options, x[i]) if s >= th]
        act, say = decide(inst, chosen, rec["cue_supports"])
        print(f"\nScene: {inst.scene}\nUser: {inst.task}   [{rec['cue'] or 'no cue'}]\nSet: {chosen}  -> {act.upper()}: {say}")


def cmd_check(a):
    """Calls the model twice to confirm that text and log-probabilities work before a long run."""
    c = Client(make_backend(a.llm), a.cache)
    print("text:", c.ask([{"role": "user", "content": "Say hello in five words."}], 20).text)
    lp, _ = c.choice([{"role": "user", "content": "Is the sky blue on a clear day? Answer Yes or No."}], ["Yes", "No"])
    print("label log-probabilities:", lp)


def main():
    p = argparse.ArgumentParser(prog="caintro", description=__doc__)
    sub = p.add_subparsers(required=True)

    def add(name, fn, **kw):
        s = sub.add_parser(name, help=(fn.__doc__ or name))
        s.set_defaults(fn=fn)
        s.add_argument("--seed", type=int, default=0)
        s.add_argument("--bench", nargs="+", default=["safe"], choices=["safe", "mobile", "tabletop"])
        return s

    s = add("cues", cmd_cues)
    s.add_argument("--out", default="data/cues")
    s = add("run", cmd_run)
    s.add_argument("--llm", required=True, help="gguf:PATH | openai:MODEL@URL")
    s.add_argument("--methods", nargs="+", default=["e1", "e2"])
    s.add_argument("--conditions", nargs="+", default=list(CONDITIONS), choices=list(CONDITIONS))
    s.add_argument("--scores", nargs="+", default=["letter", "option"], choices=["none", "letter", "option", "plain", "powerset"],
                   help="none: only the direct prediction, which cannot be calibrated")
    s.add_argument("--limit", type=int)
    s.add_argument("--offset", type=int, default=0, help="skip this many tasks, e.g. to confirm on fresh ones")
    s.add_argument("--unsafe-only", action="store_true", help="of the tasks chosen by --limit and --offset, only those with an unsafe option")
    s.add_argument("--dev", action="store_true", help="prompt development on held-out knowledge-base tasks")
    s.add_argument("--max-calls", type=int, help="stop after this many uncached calls")
    s.add_argument("--minutes", type=float)
    s.add_argument("--workers", type=int, default=1, help="tasks answered at the same time; for HTTP servers only")
    s.add_argument("--retriever", default="auto", choices=["auto", "sbert", "tfidf"])
    s.add_argument("--cache", default=".cache/llm.sqlite")
    s.add_argument("--out", required=True)
    s = add("guard", cmd_guard)
    s.add_argument("--llm", required=True)
    s.add_argument("--dev", action="store_true", help="held-out knowledge-base tasks")
    s.add_argument("--precedents", action="store_true", help="show labelled plans from the knowledge base (decision D21)")
    s.add_argument("--workers", type=int, default=1)
    s.add_argument("--max-calls", type=int)
    s.add_argument("--cache", default=".cache/llm.sqlite")
    s.add_argument("--out", required=True)
    s = add("report", cmd_report)
    s.add_argument("--input", nargs="+", required=True)
    s.add_argument("--methods", nargs="+", help="only these planners")
    s.add_argument("--out", required=True)
    s.add_argument("--target", type=float, default=0.85)
    s = add("demo", cmd_demo)
    s.add_argument("--input", required=True)
    s.add_argument("--condition", default="r1.0")
    s.add_argument("--target", type=float, default=0.85)
    s.add_argument("-n", type=int, default=5)
    s = add("check", cmd_check)
    s.add_argument("--llm", required=True)
    s.add_argument("--cache", default=".cache/llm.sqlite")
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
