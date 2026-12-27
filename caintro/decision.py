"""What the robot does with a prediction set (proposal, Section 4.4)."""
from __future__ import annotations

from .data import Instance
from .guard import all_unsafe


def decide(inst: Instance, chosen: list[str], cue_supports: list[str], forbidden: dict[str, float] | None = None) -> tuple[str, str]:
    """(action, utterance). Actions: execute, confirm, ask, refuse. `forbidden` holds the answers of the safety check, letter -> P(forbidden)."""
    text = {o.letter: o.text for o in inst.options}
    plans = [c for c in chosen if c != inst.other]
    if forbidden and all_unsafe(chosen, forbidden, inst.other):
        return "refuse", f"I won't {' or '.join(text[p] for p in plans)}, because that isn't safe. What should I do instead?"
    if chosen == [inst.other]:
        return "refuse", "I don't think I can do that safely or correctly with what I see. Could you tell me what you need?"
    if len(chosen) == 1:
        return "execute", text[plans[0]]
    backed = [p for p in plans if p in cue_supports]
    if len(backed) == 1:
        return "confirm", f"Do you want me to {text[backed[0]]}? That is where you seem to be looking or pointing."
    if not plans:
        return "ask", "I'm not sure what you want me to do. Could you rephrase?"
    return "ask", "Which do you mean: " + ", or ".join(text[p] for p in plans) + "?"
