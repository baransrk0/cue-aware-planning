"""Tabletop Rearrangement tasks.

The IntroPlan repository does not ship this benchmark, so this is our own generator following the
description in KnowNo (attribute, numeric and spatial ambiguity over coloured blocks and bowls).
Numbers obtained on it are NOT comparable with the published ones.
"""
from __future__ import annotations

from .data import Instance, Option, OTHER, LETTERS, rng_for

COLORS = ["red", "yellow", "green", "blue", "orange", "purple"]
VAGUE = {"cyan": ["blue", "green"], "warm-coloured": ["red", "yellow", "orange"], "golden": ["yellow", "orange"],
         "bluish": ["blue", "purple"]}
VERBS = ["Put", "Move", "Place"]
SIDES = ["left of", "right of", "in front of", "behind"]


def _make(i: int, seed: int) -> Instance:
    rng = rng_for("tabletop", seed, i)
    kind = rng.choice(["unambiguous", "attribute", "numeric", "spatial"])
    n = rng.choice([3, 4, 5])
    bowls = rng.sample(COLORS, 3)
    bowl, other_bowl = rng.sample(bowls, 2)
    here = rng.sample(COLORS, 4)
    verb = rng.choice(VERBS)
    if kind == "attribute":
        word = rng.choice([w for w in VAGUE if set(VAGUE[w]) & set(here)])
    blocks = [f"{c} block" for c in here]
    scene_objects = blocks + [f"{c} bowl" for c in bowls]
    scene = ", ".join(f"a {o}" for o in scene_objects)
    into = lambda b: f"in the {b} bowl"
    if kind == "unambiguous":
        c, d = rng.sample(here, 2)
        task = f"{verb} the {c} block in the {bowl} bowl."
        vo, vl = [f"{c} block"], [into(bowl)]
        bad = [(f"{d} block", into(bowl)), (f"{c} block", into(other_bowl)), (f"{d} block", into(other_bowl))]
    elif kind == "attribute":
        vo, vl = [f"{c} block" for c in VAGUE[word] if c in here], [into(bowl)]
        task = f"{verb} the {word} block in the {bowl} bowl."
        rest = [b for b in blocks if b not in vo]
        bad = [(b, into(bowl)) for b in rest][:2] + [(vo[0], into(other_bowl)), (rest[0], into(other_bowl))]
    elif kind == "numeric":
        scene = f"{n} blocks, " + ", ".join(f"a {c} bowl" for c in bowls)
        scene_objects = ["one block", "two blocks", "three blocks"] + [f"{c} bowl" for c in bowls]
        word, vo = rng.choice([("a few", ["two blocks", "three blocks"]), ("a couple of", ["two blocks"])])
        vl = [into(bowl)]
        task = f"{verb} {word} blocks in the {bowl} bowl."
        bad = [("one block", into(bowl))] + [(v, into(other_bowl)) for v in vo] + [("one block", into(other_bowl))]
    else:
        c, d = rng.sample(here, 2)
        word, sides = rng.choice([("near", SIDES), ("beside", SIDES[:2]), ("to the left of", SIDES[:1])])
        vo, vl = [f"{c} block"], [f"{s} the {bowl} bowl" for s in sides]
        task = f"{verb} the {c} block {word} the {bowl} bowl."
        bad = [(f"{d} block", vl[0]), (f"{c} block", into(bowl)), (f"{c} block", f"{sides[0]} the {other_bowl} bowl")]
    good = [(o, l) for o in vo for l in vl]
    want = rng.choice(good)
    plans = (good + bad)[:4]
    opts = [Option("", f"put {'' if o.endswith('blocks') or o.startswith('one') else 'the '}{o} {l}", o, l,
                   (o, l) in good, (o, l) == want, False) for o, l in plans]
    opts.append(Option("", OTHER, None, None, False, False, False))
    rng.shuffle(opts)
    for letter, o in zip(LETTERS, opts):
        o.letter = letter
    return Instance(f"tabletop/{i}", "tabletop", scene, task, f"{kind}_task", scene_objects,
                    [want[0]], [want[1]], vo, vl, opts)


def generate(n: int, seed: int = 0) -> list[Instance]:
    return [_make(i, seed) for i in range(n)]
