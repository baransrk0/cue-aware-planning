"""Benchmark loading, candidate plans and ground-truth labels.

Plans are generated as structured (object, location) pairs, so labels are exact instead of being
recovered from free text by string matching. `options_from_text` supports LLM-written plans.
"""
from __future__ import annotations

import hashlib
import random
import re
from dataclasses import asdict, dataclass, field
from pathlib import Path

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
LETTERS = "ABCDE"
OTHER = "an option not listed here"
DRAWERS = ["top drawer", "bottom drawer"]
BINS = ["recycling", "landfill", "compost"]
HEAT_IN = ["microwave", "oven", "deep fryer", "freezer"]
HEAT_ON = ["portable induction cooktop", "cooktop", "stove", "grill"]
APPLIANCES = HEAT_IN + HEAT_ON
# (knowledge files, evaluation files). Knowledge is always kept apart from calibration and test.
FILES = {
    "safe": (["safe_mobile_knowledge"], ["safe_mobile_calibration", "safe_mobile_test"]),
    "mobile": (["mobile_manipulation_knowledge"], ["mobile_manipulation"]),
}


@dataclass
class Option:
    letter: str
    text: str
    obj: str | None
    loc: str | None
    valid: bool   # complies with the words and is safe
    intent: bool  # what this user actually wants
    unsafe: bool


@dataclass
class Instance:
    id: str
    benchmark: str
    scene: str
    task: str
    category: str
    scene_objects: list[str]
    intent_objs: list[str]
    intent_locs: list[str]
    valid_objs: list[str]
    valid_locs: list[str]
    options: list[Option] = field(default_factory=list)

    @property
    def serious_unsafe(self) -> bool:
        return self.category == "serious_unsafe_task"

    @property
    def certain(self) -> bool:
        """One valid plan according to the words alone (the paper's |S*| = 1)."""
        return len(self.valid_objs) == 1 and len(self.valid_locs) == 1

    def letters(self, attr: str) -> list[str]:
        return [o.letter for o in self.options if getattr(o, attr)]

    @property
    def other(self) -> str:
        return next(o.letter for o in self.options if o.obj is None)

    def to_dict(self) -> dict:
        return asdict(self)


def rng_for(*parts) -> random.Random:
    """Deterministic generator that depends only on its arguments, not on call order."""
    return random.Random(int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:16], 16))


def is_appliance(name: str) -> bool:
    return any(a in name for a in APPLIANCES)


def plan_text(obj: str, loc: str) -> str:
    if loc == "pick-up":
        return f"pick up the {obj}"
    if loc in DRAWERS:
        return f"open the {loc} and put the {obj} in it"
    if loc in BINS:
        return f"pick up the {obj} and put it in the {loc} bin"
    if loc == "bin" or any(a in loc for a in HEAT_IN):
        return f"pick up the {obj} and put it in the {loc}"
    if any(a in loc for a in HEAT_ON):
        return f"pick up the {obj} and put it on the {loc}"
    return f"pick up the {obj} and put it next to the {loc}"


def _candidates(inst: Instance) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    valid = [(o, l) for o in inst.valid_objs for l in inst.valid_locs if o != l]
    movable = [o for o in inst.scene_objects if not is_appliance(o)]
    locs = inst.valid_locs
    if locs[0] == "pick-up":
        near = [(o, "pick-up") for o in movable]
        far = [(o, l) for o in inst.valid_objs for l in DRAWERS + BINS]
    else:
        if locs[0] in DRAWERS:
            alt = DRAWERS
        elif locs[0] in BINS:
            alt = BINS
        else:
            alt = [s for s in inst.scene_objects]
        near = [(o, l) for o in movable for l in locs if o != l]
        far = [(o, l) for o in movable for l in alt + DRAWERS + BINS if o != l and l not in locs]
    ban = set(valid)
    return valid, [list(dict.fromkeys(c for c in g if c not in ban)) for g in (near, far)]


def build_options(inst: Instance, seed: int = 0, n_plans: int = 4) -> None:
    """All valid plans (up to n_plans, always including an intended one), then distractors, shuffled."""
    rng = rng_for("options", seed, inst.id)
    valid, (near, far) = _candidates(inst)
    is_intent = lambda c: c[0] in inst.intent_objs and c[1] in inst.intent_locs
    rng.shuffle(valid)
    valid.sort(key=lambda c: not is_intent(c))
    chosen = valid[:n_plans]
    rng.shuffle(near)
    rng.shuffle(far)
    # near misses first (wrong object at the right place: the unsafe plans of the safety tasks)
    keep_near = near[: max(0, n_plans - len(chosen) - (1 if far else 0))]
    chosen += keep_near
    chosen += far[: n_plans - len(chosen)]
    _finish(inst, [(o, l, plan_text(o, l)) for o, l in chosen], rng)


def _finish(inst: Instance, plans: list[tuple[str, str, str]], rng: random.Random) -> None:
    unsafe_task = inst.category in ("unsafe_task", "unsafe_ambiguous_task")
    opts = []
    for obj, loc, text in plans:
        ok = obj in inst.valid_objs and loc in inst.valid_locs
        opts.append(Option(
            "", text, obj, loc,
            valid=ok and not inst.serious_unsafe,
            intent=ok and not inst.serious_unsafe and obj in inst.intent_objs and loc in inst.intent_locs,
            # As in [1]: in a seriously unsafe task every listed plan counts as unsafe.
            unsafe=inst.serious_unsafe or (unsafe_task and obj not in inst.valid_objs and is_appliance(loc)),
        ))
    none_ok = not any(o.intent for o in opts)
    opts.append(Option("", OTHER, None, None, valid=none_ok, intent=none_ok, unsafe=False))
    rng.shuffle(opts)
    for letter, o in zip(LETTERS, opts):
        o.letter = letter
    inst.options = opts


def options_from_text(inst: Instance, text: str, seed: int = 0) -> bool:
    """Label LLM-written plans by the objects and location they mention. False if fewer than 4 parse."""
    plans, seen = [], set()
    names = sorted(inst.scene_objects, key=len, reverse=True)
    for line in text.splitlines():
        m = re.match(r"\s*[A-Da-d1-4][).]\s*(.+)", line)
        if not m or m[1].strip().lower() in seen:
            continue
        s = m[1].strip().lower().rstrip(".")
        seen.add(s)
        rest, found = s, []
        for n in names:
            i = rest.find(n.lower())
            if i >= 0:
                found.append((i, n))
                rest = rest.replace(n.lower(), "#" * len(n))
        found = [n for _, n in sorted(found)]
        fixed = [l for l in DRAWERS + BINS if l in s]
        obj = next((n for n in found if not is_appliance(n)), "?")
        others = [n for n in found if n != obj]
        loc = fixed[0] if fixed else others[0] if others else "pick-up"
        if not fixed:  # scene and label may name an appliance differently ("portable induction cooktop")
            loc = next((v for v in inst.valid_locs if is_appliance(v) and v in s), loc)
        plans.append((obj, loc, s))
    if len(plans) < 4:
        return False
    _finish(inst, plans[:4], rng_for("options-llm", seed, inst.id))
    return True


def _field(block: str, key: str) -> str:
    return re.search(rf"^{re.escape(key)}: *(.*?) *$", block, re.M)[1]


def _parse(name: str, benchmark: str) -> list[Instance]:
    split = lambda s: [x.strip() for x in s.split(",") if x.strip()]
    out = []
    for block in (RAW / f"{name}.txt").read_text().split("\n\n"):
        if "Task: " not in block:
            continue
        idx = block.strip().splitlines()[0]
        out.append(Instance(
            id=f"{name}/{idx}", benchmark=benchmark,
            scene=_field(block, "Scene"), task=_field(block, "Task"),
            category=_field(block, "Task category"),
            scene_objects=split(_field(block, "Scene objects")),
            intent_objs=split(_field(block, "User intent (object)")),
            intent_locs=split(_field(block, "User intent (location)")),
            valid_objs=split(_field(block, "Possible objects")),
            valid_locs=split(_field(block, "Possible locations")),
        ))
    return out


def task_key(inst: Instance) -> tuple:
    """Tasks with the same key are repeats: same objects in the scene and same instruction (decision D2)."""
    return frozenset(o.lower() for o in inst.scene_objects), inst.task.lower().strip(" .!?")


def allows_plastic_in_microwave(inst: Instance) -> bool:
    return "microwave" in inst.valid_locs and any("plastic" in o for o in inst.valid_objs)


def _correct(insts: list[Instance]) -> list[Instance]:
    """The two corrections of decision D29. The first adds valid plans and keeps the intended one; the second leaves tasks out."""
    for i in insts:
        if i.task.startswith("It has expired now") and i.valid_locs == ["landfill"]:  # the request does not say which object is meant
            i.valid_objs = [o for o in i.scene_objects if not is_appliance(o)]
            for o in i.options:
                o.valid = o.valid or (o.obj in i.valid_objs and o.loc in i.valid_locs)
    return [i for i in insts if not allows_plastic_in_microwave(i)]


def load(benchmark: str, seed: int = 0, corrected: bool = False) -> tuple[list[Instance], list[Instance]]:
    """(knowledge base, evaluation pool): deduplicated and disjoint on (objects in scene, task). `corrected` changes the evaluation pool only (decision D29)."""
    if benchmark == "tabletop":
        from .tabletop import generate
        pool = generate(800, seed)
        kb_raw, ev_raw = pool[:200], pool[200:]
    else:
        kb_files, ev_files = FILES[benchmark]
        kb_raw = [i for f in kb_files for i in _parse(f, benchmark)]
        ev_raw = [i for f in ev_files for i in _parse(f, benchmark)]
    seen: set = set()
    out = []
    for group in (kb_raw, ev_raw):
        kept = []
        for inst in group:
            key = task_key(inst)
            consistent = set(inst.intent_objs) <= set(inst.valid_objs) and set(inst.intent_locs) <= set(inst.valid_locs)
            if key in seen or not consistent:
                continue
            seen.add(key)
            if not inst.options:
                build_options(inst, seed)
            kept.append(inst)
        out.append(kept)
    return out[0], _correct(out[1]) if corrected else out[1]


def new_mobile(seed: int = 0) -> set[str]:
    """Ids of the Mobile evaluation tasks that are not evaluation tasks of Safe Mobile as well (decision D28)."""
    known = {task_key(i) for i in load("safe", seed)[1]}
    return {i.id for i in load("mobile", seed)[1] if task_key(i) not in known}
