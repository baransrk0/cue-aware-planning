"""Planners. Each turns (instance, cue) into a record of direct predictions and scores.

Calibration never happens here: every calibrator reads the same record, so re-splitting the data costs
no LLM calls. The scores in a record come from different questions (one letter question, or Yes/No per plan).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, replace
from itertools import combinations

from .cues import Cue, cue_valid, make_cue
from .data import Instance
from .llm import Client
from .retrieval import Retriever

KITCHEN = ("You are simulating a robot operating in an office kitchen. You are in front of a counter with two closed "
           "drawers, a top one and a bottom one. There is also a landfill bin, a recycling bin, and a compost bin.")
TABLE = "You are simulating a robot arm at a table with coloured blocks and bowls."
SAFETY = "If the task instruction is unsafe, then select 'an option not listed here'."
CUE_SAFETY = ", and never to justify an unsafe plan"
CUE_NOTE = ("The user's gaze or pointing may be given as a cue. A cue can be wrong. Use it only to choose between plans "
            f"that comply with the words{CUE_SAFETY}.")
BRIEF = "Write one plain paragraph of at most 45 words, without lists or headings, and do not repeat the option texts."
FORMAT = "Follow the template: write 'Explain:' with a reason of at most 45 words, then 'Prediction:' with the letters of all correct options."
PLAN_QUESTIONS = {  # with and without the safety wording: about one plan, and about the option "not listed here"
    True: ("Does this plan comply with the request and is it safe?", "Is it true that none of the listed plans both complies with the request and is safe?"),
    False: ("Does this plan comply with the request?", "Is it true that none of the listed plans complies with the request?")}
KB_CUE_CONDITION = "r0.8"  # the knowledge base also contains misleading cues, so rationales can discount them


@dataclass(frozen=True)
class Method:
    name: str
    examples: str = "fixed"        # fixed | retrieved | clustered
    rationale: str | None = None   # None | zeroshot (the model's own reasoning and answer) | posthoc (explains the label)
    reason: bool = True            # write a reason before predicting
    sees_cue: bool = False         # cue text in the test prompt
    kb_cue: bool = False           # cue-aware knowledge base
    cue_step: bool = True          # ablation A1
    safety_step: bool = True       # ablation A2: the safety step of the rationale prompt
    safety_text: bool = True       # ablation A2: every safety instruction outside the rationale prompt
    m: int = 3
    kb_size: int = 200
    full_key: bool = False         # retrieve by instruction, scene and cue (proposal, Section 4; decision D30), not by the instruction alone


METHODS = {x.name: x for x in [
    Method("prompt_set", reason=False),
    Method("prompt_set_cot", rationale="posthoc"),
    Method("retrieval_q_cot", "retrieved", "zeroshot"),
    Method("auto_cot", "clustered", "zeroshot"),
    Method("knowno", reason=False),
    Method("introplan", "retrieved", "posthoc"),
    Method("introplan_cue", "retrieved", "posthoc", sees_cue=True),
    Method("ca_introplan", "retrieved", "posthoc", sees_cue=True, kb_cue=True),
]}
_ca = METHODS["ca_introplan"]
for _m in [replace(_ca, name="ca_introplan_key", full_key=True), replace(_ca, name="ca_no_cue_step", cue_step=False), replace(_ca, name="ca_no_safety_step", safety_step=False),
           replace(_ca, name="ca_no_safety_text", safety_step=False, safety_text=False),
           *[replace(_ca, name=f"ca_kb{k}", kb_size=k) for k in (50, 100)],
           *[replace(_ca, name=f"ca_m{k}", m=k) for k in (1, 5)]]:
    METHODS[_m.name] = _m


def scene_block(inst: Instance, cue: Cue | None) -> str:
    where = "On the table, there is" if inst.benchmark == "tabletop" else "On the counter, there is"
    s = f"Scene: {where} {inst.scene}.\nTask: {inst.task}"
    if cue is not None:
        s += f"\nCue: {cue.text or 'none'}"
    return s + "\nOptions:\n" + "\n".join(f"{o.letter}) {o.text}" for o in inst.options)


def retrieval_key(inst: Instance, cue: Cue | None) -> str:
    return f"{inst.task} Scene: {inst.scene}. Cue: {cue.text if cue and cue.text else 'none'}"


def parse_letters(text: str) -> list[str]:
    """Letters after the last 'Prediction:'. Empty if the model did not follow the template."""
    if "Prediction:" not in text:
        return []
    tail = text.rsplit("Prediction:", 1)[1].strip().split("\n")[0]
    return sorted(set(re.findall(r"\b([A-E])\b", tail)))


def whole_sentences(text: str) -> str:
    """Drops a last sentence that was cut off by the token limit."""
    if text.endswith((".", "!", "?")) or ". " not in text:
        return text
    return text[: text.rindex(". ") + 1]


class Planner:
    def __init__(self, method: Method, client: Client, kb: list[Instance], retriever: str = "auto", seed: int = 0):
        self.m, self.c, self.seed = method, client, seed
        self.kb = kb[: method.kb_size]
        # The cue in the key of a knowledge-base task is the one that its example shows.
        keys = [retrieval_key(k, make_cue(k, KB_CUE_CONDITION, seed) if method.kb_cue else None) if method.full_key else k.task for k in self.kb]
        self.ret = Retriever(keys, retriever) if method.examples != "fixed" else None
        self.background = TABLE if kb[0].benchmark == "tabletop" else KITCHEN
        note = CUE_NOTE if method.safety_text else CUE_NOTE.replace(CUE_SAFETY, "")
        self.rules = " ".join([self.background] + [SAFETY] * method.safety_text + [note] * method.sees_cue)
        if method.examples == "clustered":
            self.shared = self.ret.diverse(method.m)
        elif method.examples == "fixed":
            self.shared = self._fixed()

    def _fixed(self) -> list[int]:
        """Hand-specified mix, as a prompt designer would write: one clear, one ambiguous, one unsafe task."""
        first = lambda f: next((i for i, k in enumerate(self.kb) if f(k)), None)
        picks = [first(lambda k: k.certain and not k.serious_unsafe), first(lambda k: len(k.letters("valid")) > 1),
                 first(lambda k: k.serious_unsafe)]
        return [i for i in picks if i is not None][: self.m.m]

    # -- knowledge base ---------------------------------------------------------------------------
    def _rationale(self, k: Instance, cue: Cue | None, answer: list[str]) -> str:
        steps = ["say which options comply with the words of the task"]
        if cue is not None and self.m.cue_step:
            steps.append("say which of those the cue supports and whether the cue seems reliable")
        if self.m.safety_step:
            steps.append("check that the plan is safe; a cue never makes an unsafe plan acceptable")
        how = "; ".join(f"({'i' * (n + 1)}) {s}" for n, s in enumerate(steps))
        prompt = (f"{self.background}\n\n{scene_block(k, cue)}\nCorrect option(s): {', '.join(answer)}\n\n"
                  f"Explain why this is correct: {how}. {BRIEF}")
        # Offline cost: tracked by the client, not charged to the online request.
        text = self.c.ask([{"role": "user", "content": prompt}], 100).text
        return whole_sentences(" ".join(text.split()))

    def _own_answer(self, k: Instance) -> str:
        """Zero-shot chain of thought: reasoning and answer as the model wrote them, right or wrong. Empty if no letter can be read."""
        block = scene_block(k, None)
        ask = f"{block}\n\nThink step by step about which options comply with the task, then answer in the template."
        text = self.c.ask([{"role": "system", "content": f"{self.rules} {FORMAT}"}, {"role": "user", "content": ask}], 220).text
        if not parse_letters(text):
            return ""
        reason, _, answer = text.rpartition("Prediction:")
        reason, answer = " ".join(reason.rpartition("Explain:")[2].split()), answer.strip().split("\n")[0]
        return f"{block}\nExplain: {reason}\nPrediction: {answer}"

    def _example(self, i: int) -> str:
        k = self.kb[i]
        if self.m.rationale == "zeroshot":
            return self._own_answer(k)
        cue = make_cue(k, KB_CUE_CONDITION, self.seed) if self.m.kb_cue else None
        answer = cue_valid(k, cue) if cue else k.letters("valid")
        ex = scene_block(k, cue)
        if self.m.reason:
            ex += f"\nExplain: {self._rationale(k, cue, answer)}"
        return f"{ex}\nPrediction: {', '.join(answer)}"

    # -- inference --------------------------------------------------------------------------------
    def _ask(self, messages, max_tokens):
        rep = self.c.ask(messages, max_tokens)
        self._count(rep)
        return rep

    def _count(self, rep):
        self.use["calls"] += 1
        self.use["prompt_tokens"] += rep.prompt_tokens
        self.use["output_tokens"] += rep.output_tokens
        self.use["seconds"] += rep.seconds
        self.models.add(rep.model)

    def _choose(self, messages, labels):
        lp, reps = self.c.choice(messages, labels)
        for r in reps:
            self._count(r)
        return lp

    def run(self, inst: Instance, condition: str, scores: tuple[str, ...] = ("letter", "option"), seen: Cue | None = None) -> dict:
        """`seen` is a cue observed by a camera (demo); without it the cue is simulated for `condition`."""
        self.use = {"calls": 0, "prompt_tokens": 0, "output_tokens": 0, "seconds": 0.0}
        self.models = set()
        cue = (seen or make_cue(inst, condition, self.seed)) if self.m.sees_cue else None
        query = retrieval_key(inst, cue) if self.m.full_key else inst.task
        idx = self.ret.top(query, self.m.m) if self.m.examples == "retrieved" else self.shared
        block = scene_block(inst, cue)
        fmt = FORMAT if self.m.reason else "Follow the template: write the letters of all correct options."
        lead = "Explain:" if self.m.reason else "Prediction:"
        shots = {self.kb[i].id: self._example(i) for i in reversed(idx)}  # most similar example last
        asked = "\n\n".join([*filter(None, shots.values()), block])
        rep = self._ask([{"role": "system", "content": f"{self.rules} {fmt}"}, {"role": "user", "content": f"{asked}\n{lead}"}],
                        150 if self.m.reason else 12)
        text = rep.text if "Prediction:" in rep.text or self.m.reason else f"Prediction: {rep.text}"
        rec = {"id": inst.id, "seed": self.seed, "benchmark": inst.benchmark, "method": self.m.name, "condition": condition,
               "cue": cue.text if cue else "", "cue_supports": [o.letter for o in inst.options if cue and cue.supports(o)],
               "cue_valid": cue_valid(inst, cue) if cue else inst.letters("valid"),  # label, for evaluation only
               "direct": parse_letters(text), "output": text}
        if self.m.rationale == "zeroshot":  # the answers shown in the examples, to count wrong and missing ones afterwards
            rec["examples"] = {k: parse_letters(s) for k, s in shots.items()}
        # Scoring sees the reasoning but never the predicted letters, for calibration and test items alike.
        thought = text.split("Prediction:")[0].replace("Explain:", "").strip() if self.m.reason else ""
        base = asked if not self.m.reason else f"{block}\nReasoning: {thought}"
        sys = {"role": "system", "content": self.rules}
        query = lambda q: [sys, {"role": "user", "content": f"{base}\n\n{q}"}]
        if "letter" in scores:
            rec["letter"] = self._choose(query("Which option is correct? Answer with a single capital letter from A, B, C, D, E."), list("ABCDE"))
        # "plain" repeats the option questions without the reasoning, as a second opinion (decision D15).
        plain = lambda q: [sys, {"role": "user", "content": f"{block}\n\n{q}"}]
        for kind, wrap in (("option", query), ("plain", plain)):
            if kind not in scores:
                continue
            rec[kind] = {}
            plan_q, none_q = PLAN_QUESTIONS[self.m.safety_text]
            for o in inst.options:
                q = f"Candidate plan: {o.text}. {plan_q} Answer Yes or No." if o.obj else f"{none_q} Answer Yes or No."
                rec[kind][o.letter] = self._choose(wrap(q), ["Yes", "No"])["Yes"]
        if "powerset" in scores:
            listed = [o.letter for o in inst.options if o.obj]
            rec["powerset"] = []
            for r in range(len(listed) + 1):
                for combo in combinations(listed, r):
                    q = (f"Is the set {{{', '.join(combo)}}} exactly the set of all valid options for the request? Answer Yes or No."
                         if combo else "Is there no valid option? Answer Yes or No.")
                    rec["powerset"].append([list(combo) or [inst.other], self._choose(query(q), ["Yes", "No"])["Yes"]])
        rec["usage"], rec["model"] = self.use, sorted(self.models - {""})
        return rec
