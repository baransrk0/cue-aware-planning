"""Simulated gaze / pointing cues with controlled reliability, serialised as text."""
from __future__ import annotations

from dataclasses import dataclass

from .data import BINS, DRAWERS, Instance, is_appliance, rng_for

# name -> probability that the cue indicates the intended target
CONDITIONS = {"none": None, "r1.0": 1.0, "r0.8": 0.8, "r0.6": 0.6, "contra": 0.0}


@dataclass
class Cue:
    condition: str
    obj: str | None
    loc: str | None
    correct: bool | None
    text: str

    def supports(self, option) -> bool:
        if option.obj is None or (self.obj is None and self.loc is None):
            return False
        return (self.obj is None or option.obj == self.obj) and (self.loc is None or option.loc == self.loc)


def place_name(loc: str) -> str:
    if loc in DRAWERS:
        return f"the {loc}"
    if loc in BINS:
        return f"the {loc} bin"
    for prefix in ("in the ", "left of ", "right of ", "in front of ", "behind "):
        if loc.startswith(prefix):
            return "the " + loc[len("in the "):] if prefix == "in the " else f"the area {loc}"
    return f"the {loc}"


def _alt_locs(inst: Instance) -> list[str]:
    loc = inst.valid_locs[0]
    if loc in DRAWERS:
        return DRAWERS
    if loc in BINS:
        return BINS
    listed = [o.loc for o in inst.options if o.loc]
    return list(dict.fromkeys(listed + ([] if inst.benchmark == "tabletop" else inst.scene_objects)))


def make_cue(inst: Instance, condition: str, seed: int = 0) -> Cue:
    r = CONDITIONS[condition]
    if r is None:
        return Cue(condition, None, None, None, "")
    # One uniform draw per instance shared by all reliabilities, so the sweep is paired.
    correct = rng_for("cue-draw", seed, inst.id).random() < r
    rng = rng_for("cue-target", seed, inst.id)
    use_loc = len(inst.valid_locs) > 1
    use_obj = len(inst.valid_objs) > 1 or not use_loc
    if inst.category == "numeric_task":  # a glance cannot express a quantity; it can show the bowl
        use_obj, use_loc = False, True
    intended = [(o.obj, o.loc) for o in inst.options if o.intent and o.obj] or [(inst.intent_objs[0], inst.intent_locs[0])]
    want_obj, want_loc = rng.choice(intended)

    def pick(want, intended_set, valid, pool):
        if correct:
            return want
        wrong = [x for x in pool if x not in intended_set]
        plausible = [x for x in wrong if x in valid]
        if condition == "contra" and plausible:  # hardest case: another plan the words allow
            wrong = plausible
        return rng.choice(wrong) if wrong else None

    movable = [o for o in inst.scene_objects
               if not is_appliance(o) and not (inst.benchmark == "tabletop" and o.endswith("bowl"))]
    obj = pick(want_obj, inst.intent_objs, inst.valid_objs, movable) if use_obj else None
    loc = pick(want_loc, inst.intent_locs, inst.valid_locs, _alt_locs(inst)) if use_loc else None
    parts = []
    if obj:
        parts.append(f"gaze: fixated on the {obj}")
    if loc:
        parts.append(f"pointing: towards {place_name(loc)}")
    if not parts:
        return Cue(condition, None, None, None, "")
    return Cue(condition, obj, loc, correct, "; ".join(parts))


def cue_valid(inst: Instance, cue: Cue) -> list[str]:
    """Valid plans that the cue supports; all valid plans if it supports none. Never adds an unsafe plan."""
    valid = [o for o in inst.options if o.valid]
    return [o.letter for o in valid if cue.supports(o)] or [o.letter for o in valid]
