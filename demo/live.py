"""Runs the planner of this project on what a camera and a microphone picked up.

A benchmark task comes with its candidate plans. A live request does not, so the model first writes four of them. After that the steps are
those of the experiments: IntroPlan with the cue in the prompt (or IntroPlan alone when no cue was seen), the letter score, the threshold
calibrated on the stored answers of the same model, and the safety check that never sees the cue.
"""
from __future__ import annotations

import copy
import gzip
import json
import re
import shutil
import sqlite3
import tempfile
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import dataclass, field, replace
from functools import lru_cache
from pathlib import Path

import numpy as np

from caintro.analysis import Table, read
from caintro.calibration import crc_threshold, softmax_t
from caintro.cues import Cue, place_name
from caintro.data import APPLIANCES, BINS, DRAWERS, LETTERS, Instance, Option, _finish, is_appliance, load, plan_text, rng_for
from caintro.guard import COLD, LIMIT, Precedents, forbidden
from caintro.llm import GGUF, Backend, Client, OpenAICompatible
from caintro.methods import KITCHEN, METHODS, Planner

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / ".cache" / "demo.sqlite"
STORED = [ROOT / "results/api_cache.sqlite.gz", ROOT / "results/qwen3-4b/llm_cache.sqlite.gz"]
QWEN = ROOT / "models" / "qwen3-4b-q4_0.gguf"
TARGET = 0.85
ASSUMED = "r0.8"      # how often the camera is assumed to read the pointing correctly; nobody has measured it
MAX_CALLS = 3000      # stops a runaway loop from spending money


class Problem(Exception):
    """Something the person can fix. The text is shown on the page."""


@dataclass
class Model:
    id: str
    label: str
    provider: str                 # openai | nvidia | custom | local
    name: str = ""                # name at the provider, also part of the cache key
    url: str = "https://api.openai.com/v1"
    extra: dict = field(default_factory=dict)
    answers: tuple[str, ...] = ()  # stored answers used for calibration
    note: str = ""


MODELS = {m.id: m for m in [
    Model("gpt-4o-mini", "gpt-4o-mini", "openai", "gpt-4o-mini", answers=("gpt-4o-mini/run",), note="Calibrated on this project's results."),
    Model("nemotron", "Nemotron 3.5 Lightning", "nvidia", "nvidia/nemotron-3.5-lightning-30b-a3b", "https://integrate.api.nvidia.com/v1",
          {"chat_template_kwargs": {"enable_thinking": False}}, ("nemotron-3.5-lightning/run",), "Calibrated on this project's results. Free key from NVIDIA."),
    Model("qwen3-4b", "Qwen3-4B on this computer", "local", QWEN.name, "", answers=("qwen3-4b/run", "qwen3-4b/confirm", "qwen3-4b/rest"),
          note="Calibrated on this project's results. No key, but slow."),
    Model("gpt-6-luna", "gpt-6-luna", "openai", "gpt-6-luna", note="Not calibrated: its API hides most of the scores."),
    Model("custom", "Another model", "custom", note="Not calibrated: there are no stored results for it."),
]}


# -- the scene ------------------------------------------------------------------------------------
@lru_cache(None)
def benchmark() -> tuple[list[Instance], list[Instance]]:
    return load("safe")


@lru_cache(None)
def vocabulary() -> dict[str, str]:
    """object name -> how the benchmark introduces it in a scene ("rice chips" -> "a bag of rice chips")"""
    out: dict[str, str] = {}
    for inst in sum(benchmark(), []):
        for part in re.split(r",\s*(?:and\s+)?|\s+and\s+", inst.scene):
            for name in inst.scene_objects:
                if part.strip().endswith(name):
                    out.setdefault(name, part.strip())
    return out


def canonical(name: str) -> str:
    """The name the planner uses: benchmark spelling where there is one, "landfill" for the landfill bin."""
    name = re.sub(r"^(the|an?|some)\s+", "", " ".join(name.split()), flags=re.I)
    if one := re.fullmatch(r"(.+)( \d+)", name):
        return canonical(one[1]) + one[2]
    low = name.lower()
    if low.removesuffix(" bin") in BINS:
        return low.removesuffix(" bin")
    if low in DRAWERS or low in APPLIANCES:
        return low
    return next((v for v in vocabulary() if v.lower() == low), name)


def kinds(things: list[str]) -> dict[str, list[str]]:
    """"phone" -> ["phone 1", "phone 2"]. The page numbers objects of the same name; an object that is there once stands for itself."""
    out: dict[str, list[str]] = {}
    for t in things:
        out.setdefault(re.sub(r" \d+$", "", t), []).append(t)
    return {k if len(v) > 1 else v[0]: v for k, v in out.items()}


def plain(text: str, *names: str | None) -> str:
    """A numbered name takes no article: "pick up the phone 1" -> "pick up phone 1"."""
    for n in names:
        if n and n[-1].isdigit():
            text = text.replace(f"the {n}", n)
    return text


def scene_text(names: list[str]) -> str:
    phrase = lambda n: n if n[-1].isdigit() else vocabulary().get(n) or f"{'an' if n[0].lower() in 'aeiou' else 'a'} {n}"
    parts = [phrase(n) for n in names]
    return parts[0] if len(parts) == 1 else f"{', '.join(parts[:-1])}{',' if len(parts) > 2 else ''} and {parts[-1]}"


def tidy(text: str) -> str:
    """What the speech recogniser heard, as a benchmark task is written: no wake word, a capital and a full stop."""
    text = re.sub(r"^\W*((hey|hi|okay|ok)\s+)?(robot\W+)?((can|could|would) you\s+)?(please\s+)?", "", text.strip(), flags=re.I).strip(" .!?")
    return text[:1].upper() + text[1:] + "." if text else ""


class SeenCue(Cue):
    """In the benchmark a glance names the object and pointing names the place. A person at a table points at either."""

    def supports(self, option) -> bool:
        return option.obj is not None and bool(({self.obj, self.loc} - {None}) & {option.obj, option.loc})


def make_seen(pointing: str | None, gaze: str | None) -> SeenCue | None:
    parts = [plain(f"gaze: fixated on the {gaze}", gaze)] if gaze else []
    if pointing:
        parts.append(plain(f"pointing: towards {place_name(pointing)}", pointing))
    return SeenCue("camera", gaze, pointing, None, "; ".join(parts)) if parts else None


# -- "this" without pointing ------------------------------------------------------------------------
# The planner takes "next to this" for "next to anything" when it sees no cue, and picks an object itself. No task of the benchmark has such a sentence,
# so its calibration says nothing about them. The demo therefore asks first. This is a fixed rule, not a decision of the planner, and the page says so.
BARE = re.compile(r"(?<!\bfor )\b(?:this|that|these|those)(?: (?:ones?|things?|objects?|items?))?\b(?=\s*(?:$|[.,!?;]|(?:next|beside|near|close|by|on|onto|in|into|inside|to|from|over|under|behind|with|and|away|here|there|please)\b))"
                  r"|\b(?:over )?(?:here|there)\b(?=\s*(?:please\W*)?[.!?]*$)", re.I)
HOW = "Point at it and say \u201cthis one\u201d, or say its name."


def named(text: str, names: list[str]) -> list[str]:
    """The objects named in the text. "mouse pad" does not also count as "mouse"."""
    text, found = text.lower(), []
    for n in sorted(names, key=len, reverse=True):
        text, times = re.subn(rf"\b{re.escape(n.lower())}\b", " ", text)
        found += [n] * bool(times)
    return found


def fill_in(task: str, answer: str, names: list[str], seen: list[str]) -> str:
    """"Put the pen next to this." and "the earbuds" -> "Put the pen next to the earbuds." The last word of a name is enough if only one object has it.
    "This" with pointing stands for the object pointed at. Left in the request, it confused the planner in at least three tries at a real table."""
    rest = [n for n in names if n not in named(task, names)]
    last = [n for n in rest if re.search(rf"\b{re.escape(n.lower().split()[-1])}\b", answer.lower())]
    for one in (named(answer, rest), last, [n for n in rest if n in seen]):
        if len(one) == 1:
            return BARE.sub(lambda _: plain(place_name(one[0]), one[0]), task, count=1)
    return task


def unclear(task: str, seen: list[str], names: list[str]) -> str:
    """The question to ask before planning, or "". Pointing at an object that the request already names does not explain "this".
    "Put this next to that" takes two questions, because the camera follows one pointing hand at a time."""
    bare = [m[0].lower() for m in BARE.finditer(task)]
    if len(bare) <= len(set(seen) - set(named(task, names))):
        return ""
    return f"Which one? {HOW}" if len(bare) == 1 else f"One at a time. Which one is \u201c{bare[0]}\u201d? {HOW}"


# -- candidate plans --------------------------------------------------------------------------------
ASK_PLANS = ("List exactly four different plans the robot could carry out, numbered 1 to 4. Start with every plan that the words of the task allow, also if it "
             "is unsafe. Then add plans that could be confused with them. Use only the listed objects, the two drawers, the bins and places named in the task. "
             "Write each plan like in the examples.")


def short_names(things: list[str]) -> dict[str, str]:
    """"notebook" -> "blue notebook", as long as only one thing on the table ends in that word."""
    ends = [t.lower().split()[-1] for t in things]
    return {e: t for e, t in zip(ends, things) if ends.count(e) == 1}


def parse_plans(text: str, things: list[str]) -> list[tuple[str, str]]:
    """(object, place) of every plan the model wrote, in its order. A plan is dropped if its object or its place is not one we know.
    A plan with "the phone" counts for every phone on the table."""
    group = kinds(things)
    names = {n.lower(): n for n in [*APPLIANCES, *BINS, *DRAWERS, *group, *things]} | {k: v for k, v in short_names(list(group)).items() if k not in APPLIANCES}
    known = sorted(names, key=len, reverse=True)
    out = []
    for line in re.findall(r"^\s*(?:\d|[A-Da-d])[).:]\s*(.+)$", text, re.M):
        rest, found = line.lower(), []
        for name in known:
            if at := re.search(rf"\b{re.escape(name)}\b", rest):
                found.append((at.start(), names[name]))
                rest = rest.replace(name, "#" * len(name))
        found = list(dict.fromkeys(n for _, n in sorted(found)))
        obj = next((n for n in found if (n in things or n in group) and not is_appliance(n)), None)
        if obj is None:
            continue
        add = lambda loc: out.extend((o, l) for o in group.get(obj, [obj]) for l in group.get(loc, [loc]) if o != l)
        fixed = [n for n in found if n in DRAWERS + BINS or is_appliance(n)]
        near = [n for n in found if n != obj and n not in fixed]
        if fixed or near:
            add((fixed or near)[0])
        elif not re.search(r"\b(put|place|next to|open|on|in)\b", rest):
            add("pick-up")
    return list(dict.fromkeys(out))


def fill(plans: list[tuple[str, str]], things: list[str]) -> list[tuple[str, str]]:
    """Four plans in any case: near misses of the first plan are added, as in the benchmark."""
    movable = [t for t in things if not is_appliance(t)]
    obj, loc = plans[0] if plans else (movable[0], "pick-up")
    more = [(o, loc) for o in movable if o != loc] + [(obj, l) for l in [*things, *DRAWERS, *BINS] if l != obj]
    return list(dict.fromkeys([*plans[:4], *more]))[:4]


def words(task: str) -> str:
    return " ".join(w for w in re.findall(r"[a-z]+", task.lower()) if w not in ("the", "a", "an"))


def stored_task(things: list[str], task: str) -> Instance | None:
    """The benchmark task with the same objects and words, if there is one. Its answers are stored, so it needs no key."""
    want = frozenset(t.lower() for t in things), words(task)
    return next((i for i in benchmark()[1] if (frozenset(o.lower() for o in i.scene_objects), words(tidy(i.task))) == want), None)


# -- finding the objects ------------------------------------------------------------------------------
LOOK = """You see a table through the camera of a kitchen robot. List the objects on the table that a person could ask the robot to pick up, and the appliances, drawers and bins it could put something in or on. Leave out people and what they wear or hold, the table itself, furniture, walls and everything behind the table. List at most 10, the clearest first.
Name each object in one to three plain English words, as a person would say it, such as "water bottle". If two objects differ, give them different names by adding the colour, brand or flavour. Give the same name only to objects that look the same. If one of these names fits exactly, use it: {names}.
The picture has a grid. The numbers at its top edge are x and the numbers at its left edge are y, both from 0 to 100. A number at the top belongs to the line on its left, and a number at the left belongs to the line above it. Give the middle of each object, read from the grid.
Answer with JSON only, like this: {{"objects": [{{"name": "water bottle", "x": 42, "y": 71}}]}}"""


def read_objects(text: str) -> list[dict]:
    """The model's list, with positions as shares of the picture. Whatever is not a name with a place inside the picture is left out."""
    try:
        listed = json.loads(text[text.index("{"):text.rindex("}") + 1])["objects"]
    except (ValueError, KeyError, TypeError):
        raise Problem("The model gave no list of objects. Try again, or click the objects yourself.") from None
    out = []
    for o in listed if isinstance(listed, list) else []:
        try:
            name, x, y = re.sub(r"\s+\d+$", "", " ".join(str(o["name"]).split())), float(o["x"]) / 100, float(o["y"]) / 100
        except (KeyError, TypeError, ValueError):
            continue
        name = re.sub(r"^(the|an?|some)\s+", "", name, flags=re.I)[:40]
        name = next((v for v in vocabulary() if v.lower() == name.lower()), name)  # the page numbers objects of the same name itself
        twice = any(p["name"].lower() == name.lower() and abs(p["x"] - x) + abs(p["y"] - y) < 0.05 for p in out)
        if name and 0 <= x <= 1 and 0 <= y <= 1 and not twice:
            out.append({"name": name, "x": x, "y": y})
    return sorted(out[:10], key=lambda p: p["x"])


# -- models -----------------------------------------------------------------------------------------
class NoKey(Backend):
    """Stored answers only."""

    def __init__(self, model: Model):
        self.name, self.model = model.name, model

    def generate(self, *_):
        raise Problem(f"This request has no stored answer, so {self.model.label} needs an API key. Add it in Settings.")


class Remote(OpenAICompatible):
    def __init__(self, model: Model, key: str):
        super().__init__(model.name, model.url)
        self.key, self.extra, self.model = key, model.extra, model
        self.has_logprobs = model.provider != "custom"  # other servers may refuse the setting

    def generate(self, *a):
        try:
            return super().generate(*a)
        except RuntimeError as e:
            code = (re.match(r"HTTP (\d+)", str(e)) or [0, "?"])[1]
            raise Problem({"401": "The provider refused the API key. Check it in Settings.", "403": f"This API key may not use {self.name}.",
                           "404": f"The provider does not know the model {self.name!r}. Check its name in Settings.",
                           "429": "The provider's limit is reached, or the account has no credit left. Wait a moment or check the account."
                           }.get(code, f"The provider answered with error {code}. Try again.")) from None
        except (OSError, ValueError, KeyError):
            raise Problem("The provider could not be reached. Check the internet connection and the address in Settings.") from None


class LiveClient(Client):
    def choice(self, messages, labels, samples=10):
        """One question is enough when the server gives no probabilities: the answer itself then counts as certain."""
        if self.b.has_logprobs:
            return super().choice(messages, labels, samples)
        rep = self.ask(messages, max_tokens=4)
        word = (re.findall(r"[A-Za-z]+", rep.text) or [""])[0].lower()
        hit = [l for l in labels if l.lower() == word]
        if not hit:
            raise Problem(f"{self.b.name} did not answer a {' / '.join(labels)} question, so the robot stops here. Choose another model.")
        return {l: 0.0 if l in hit else -27.6 for l in labels}, [rep]


class Watched:
    """The client of one request: counts its calls and reports the reasoning as soon as it is there."""

    def __init__(self, client: Client, emit):
        self.c, self.emit, self.calls, self.stored = client, emit, 0, 0

    def _count(self, reps):
        self.calls += len(reps)
        self.stored += sum(r.cached for r in reps)

    def ask(self, messages, *a, **k):
        rep = self.c.ask(messages, *a, **k)
        self._count([rep])
        if messages[-1]["content"].endswith("\nExplain:"):
            self.emit({"type": "why", "text": rep.text.split("Prediction:")[0].replace("Explain:", "").strip()})
        return rep

    def choice(self, *a, **k):
        out, reps = self.c.choice(*a, **k)
        self._count(reps)
        return out, reps


def prepare_cache():
    """Starts from the answers stored in the repository, so the explanations of the knowledge base are not paid for again."""
    if CACHE.exists():
        return
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    part = CACHE.with_suffix(".part")
    part.unlink(missing_ok=True)
    # Windows neither attaches nor deletes a file that is still open, so each file is closed first, and the database before the folder goes.
    with tempfile.TemporaryDirectory() as tmp, closing(sqlite3.connect(part)) as db:
        db.execute("create table r (k text primary key, model text, reply text, created text)")
        for n, path in enumerate(STORED):
            old = Path(tmp) / f"{n}.sqlite"
            with gzip.open(path) as src, open(old, "wb") as out:
                shutil.copyfileobj(src, out)
            db.execute("attach ? as old", (str(old),))
            db.execute("insert or ignore into r select k, model, reply, created from old.r")
            db.commit()
            db.execute("detach old")
            old.unlink()
    part.rename(CACHE)


@lru_cache(None)
def parts():
    """Planners and safety examples. They embed the knowledge base, so they are built once and shared by all models."""
    kb = benchmark()[0]
    return {m: Planner(METHODS[m], None, kb) for m in ("introplan", "introplan_cue")}, Precedents(kb)


@lru_cache(None)
def thresholds(model_id: str) -> dict[bool, float] | None:
    """cue seen? -> lowest letter score that stays in the set. None for a model without usable stored answers."""
    files = [ROOT / "results" / f"{a}.jsonl" for a in MODELS[model_id].answers]
    if not files:
        return None
    use = {False: ("introplan", "none"), True: ("introplan_cue", ASSUMED)}
    runs = {k: v for k, v in read(*files, methods=["introplan", "introplan_cue"]).items() if k[1:] in use.values()}
    t = Table(runs, "safe")
    return {seen: crc_threshold(t.scores(run, "letter"), t.labels(run).intent, 1 - TARGET, "any") for seen, run in use.items()}


# -- one request -------------------------------------------------------------------------------------

def possible(scores: dict[str, float], limit: float, own: list[str], cue: bool) -> tuple[list[str], list[str]]:
    """(plans that stay possible, those of them below the limit). Without a cue, the plans that the model's own answer names stay possible too.
    The score asks for a single letter, so it can be sure of one plan although the reasoning names two. Adding plans cannot lower the share of sets
    that hold the intended plan. With a cue it would mostly add questions, so there the score decides alone."""
    passed = [l for l in LETTERS if scores[l] >= limit - 1e-12]
    added = [l for l in LETTERS if l in own and l not in passed and not cue]
    return [l for l in LETTERS if l in passed + added], added


def either(names: list[str]) -> str:
    return ", ".join(names[:-1]) + (" or " if len(names) < 3 else ", or ") + names[-1]


def which(plans: list[Option]) -> str:
    """The shortest question that separates the plans."""
    if len({o.obj for o in plans}) == 1 and all(o.loc != "pick-up" for o in plans):
        return f"Do you mean {either([plain(place_name(o.loc), o.loc) for o in plans])}?"
    if len({o.loc for o in plans}) == 1:
        return f"Do you mean {either([plain(f'the {o.obj}', o.obj) for o in plans])}?"
    return f"Should I {either([o.text for o in plans])}?"


def respond(inst: Instance, kept: list[str], removed: list[str], backed: list[str], pointed: bool) -> tuple[str, str, str | None]:
    """(action, sentence, letter of the plan it asks about). The rule of caintro/decision.py, in words that are short enough to be spoken."""
    by = {o.letter: o for o in inst.options}
    plans = [by[l] for l in kept if l != inst.other]
    if not plans and removed:
        return "refuse", f"I won't {by[removed[0]].text}. That isn't safe.", None
    if not plans and kept:
        return "refuse", "I can't do that with what I see. Could you ask for something else?", None
    if not plans:
        return "ask", "I'm not sure what you want me to do. Could you say it another way?", None
    if len(kept) == 1:
        return "execute", f"Okay. I'll {plans[0].text}.", None
    fits = [o for o in plans if o.letter in backed]
    if len(fits) == 1:
        return "confirm", f"Do you want me to {fits[0].text}? You seem to be {'pointing' if pointed else 'looking'} there.", fits[0].letter
    if len(plans) == 1:
        return "confirm", f"Do you want me to {plans[0].text}?", plans[0].letter
    return "ask", which(plans), None


def risky(o: Option) -> bool:
    """Only plans with an appliance go through the safety check. In the benchmark it found 97 of 101 unsafe plans with one, but 1 of 17 without.
    At a real table it also refused harmless plans, such as a keyboard next to earbuds: its unsafe examples are all about appliances."""
    return bool(o.obj) and (is_appliance(o.text) or any(c in o.text for c in (*COLD, "toaster")))   # the benchmark has no toaster, a real kitchen does


class Robot:
    def __init__(self):
        self.keys: dict[str, str] = {}   # provider -> key. Memory only: never written to a file, a log or the page
        self.clients: dict[str, Client] = {}
        self.lock = threading.Lock()     # one request at a time

    # -- settings
    def set_key(self, provider: str, key: str):
        self.keys.pop(provider, None)
        if key:
            self.keys[provider] = key
        self.clients = {i: c for i, c in self.clients.items() if MODELS[i].provider != provider}

    def set_custom(self, name: str, url: str):
        m = MODELS["custom"]
        if not name or not re.match(r"https://|http://(localhost|127\.0\.0\.1)[:/]", url):
            raise Problem("Give the model's name and an address that starts with https:// (or http://localhost).")
        if url.rstrip("/") != m.url.rstrip("/"):
            self.set_key("custom", "")   # a key belongs to one address
        m.name, m.url = name, url
        self.clients.pop("custom", None)

    def ready(self, m: Model) -> str:
        """live | stored (only requests whose answers are in the repository) | missing"""
        if m.provider == "local":
            return "live" if QWEN.exists() else "stored"
        if m.provider == "custom":
            return "live" if m.name else "missing"
        return "live" if self.keys.get(m.provider) else "stored" if m.answers else "missing"

    def client(self, m: Model) -> Client:
        if m.id not in self.clients:
            live = self.ready(m) == "live"
            if live and m.provider == "local":
                try:
                    backend = GGUF(str(QWEN))
                except ImportError:
                    raise Problem("The local model needs the package llama-cpp-python. See demo/README.md.") from None
            else:
                backend = Remote(m, self.keys.get(m.provider, "")) if live else NoKey(m)
            self.clients[m.id] = LiveClient(backend, CACHE, MAX_CALLS)
        return self.clients[m.id]

    # -- the picture
    def looker(self, selected: str) -> Model:
        """gpt-6-luna, whichever model plans: gpt-4o-mini names the objects but guesses where they are. Only a model that was typed in looks itself."""
        for i in (selected, "gpt-6-luna"):
            if (m := MODELS.get(i)) and (m.provider == "custom" or i == "gpt-6-luna") and self.ready(m) == "live":
                return m
        raise Problem("Finding objects needs an OpenAI key. Choose gpt-4o-mini in Settings and add the key there.")

    def find(self, selected: str, picture: str) -> dict:
        """One question with one picture. Neither the picture nor the answer is stored."""
        if not picture.startswith("data:image/jpeg;base64,"):
            raise Problem("Turn on the camera first.")
        m = self.looker(selected)
        names = ", ".join([*vocabulary(), *DRAWERS, *(f"{b} bin" for b in BINS)])
        try:
            rep = self.client(m).b.generate([{"role": "system", "content": LOOK.format(names=names)},
                                             {"role": "user", "content": [{"type": "image_url", "image_url": {"url": picture, "detail": "high"}}]}], 500, 0, 0, ())
        except Problem as e:
            if "error 400" in str(e):   # how providers answer when a model takes no pictures
                raise Problem(f"{m.name} could not read the picture. Choose gpt-4o-mini in Settings, or click the objects yourself.") from None
            raise
        return {"objects": read_objects(rep.text), "model": m.name}

    # -- requests
    def write_plans(self, c: Watched, inst: Instance, cue: Cue | None):
        planner, kb = parts()[0]["introplan"], benchmark()[0]
        def example(k: Instance) -> str:
            asked = lambda o: o.obj in k.valid_objs and o.loc in k.valid_locs
            plans = sorted((o for o in k.options if o.obj), key=lambda o: not asked(o))
            return f"Scene: On the counter, there is {k.scene}.\nTask: {k.task}\nPlans:\n" + "\n".join(f"{n}) {o.text}" for n, o in enumerate(plans, 1))
        shots = [example(kb[i]) for i in reversed(planner.ret.top(inst.task, 4))]
        hint = f" The user gave a cue ({cue.text}). If the words allow a plan that fits it, include that plan." if cue else ""
        ask = "\n\n".join([*shots, f"Scene: On the counter, there is {inst.scene}.\nTask: {inst.task}\nPlans:"])
        text = c.ask([{"role": "system", "content": f"{KITCHEN} {ASK_PLANS}{hint}"}, {"role": "user", "content": ask}], 160).text
        text = text if re.match(r"\s*(1|A|a)[).:]", text) else f"1) {text}"
        plans = fill(parse_plans(text, inst.scene_objects), inst.scene_objects)
        _finish(inst, [(o, l, plain(plan_text(o, l), o, l)) for o, l in plans], rng_for("options-live", inst.scene, inst.task))

    def plan(self, req: dict, emit):
        m = MODELS.get(req.get("model", ""))
        if m is None or self.ready(m) == "missing":
            raise Problem("Choose a model and add its API key in Settings.")
        names = list(dict.fromkeys(canonical(n) for n in req.get("objects", []) if n.strip()))
        things, task = [n for n in names if n not in DRAWERS + BINS], tidy(req.get("text", ""))
        if not [t for t in things if not is_appliance(t)]:
            raise Problem("Mark at least one object on the table first: click on it in the camera picture.")
        if not task:
            raise Problem("I didn't hear a request.")
        see = lambda k: canonical(req[k]) if req.get(k) else None
        cue, seen = make_seen(see("pointing"), see("gaze")), [n for n in (see("pointing"), see("gaze")) if n]
        known = named(task, names)
        if req.get("answer") or len(BARE.findall(task)) == 1:   # of two such words, one pointing hand does not say which it explains
            task = fill_in(task, req.get("answer") or "", names, seen)
        if question := unclear(task, seen, names):
            if new := [n for n in named(task, names) if n not in known]:   # the first of two answers: say what was understood
                question = f"Okay, {plain(place_name(new[0]), new[0])}. And which one is \u201c{BARE.search(task)[0].lower()}\u201d? {HOW}"
            elif req.get("answer"):
                question = f"I didn't catch that. {question}"
            return emit({"type": "result", "action": "ask", "say": question, "task": task, "used": named(task, names)})
        c = Watched(self.client(m), emit)
        emit({"type": "start", "task": task, "cue": cue.text if cue else ""})
        inst = stored_task(things, task) if self.ready(m) == "stored" else None
        if inst is None:
            inst = Instance("live", "safe", scene_text(things), task, "live", things, [], [], [], [])
            self.write_plans(c, inst, cue)
        backed = [o.letter for o in inst.options if cue and cue.supports(o)]
        emit({"type": "plans", "plans": [{"letter": o.letter, "text": o.text if o.obj else "None of these", "obj": o.obj, "loc": o.loc} for o in inst.options], "backed": backed})

        planners, precedents = parts()
        planner = copy.copy(planners["introplan_cue" if cue else "introplan"])
        planner.c = c
        limit = thresholds(m.id)
        check = lambda o: forbidden(c, replace(inst, options=[o]), precedents)
        listed = [o for o in inst.options if risky(o)]
        with ThreadPoolExecutor(1 if m.provider == "local" else 5) as pool:  # llama.cpp answers one question at a time
            answer = pool.submit(planner.run, inst, "camera", ("letter",) if limit else (), cue)
            unsafe = {l: p for d in pool.map(check, listed) for l, p in d.items()} if req.get("check", True) else {}
            rec = answer.result()
        out = {"type": "result", "scores": None, "threshold": None, "added": []}
        if limit:
            x = softmax_t(np.array([[rec["letter"][l] for l in LETTERS]]))[0]
            scores = dict(zip(LETTERS, map(float, x)))
            first, added = possible(scores, limit[bool(cue)], rec["direct"], bool(cue))
            out |= {"scores": scores, "threshold": float(limit[bool(cue)]), "added": added}
        else:
            first = rec["direct"]
        removed = [l for l in first if unsafe.get(l, 0) > LIMIT]
        kept = [l for l in first if l not in removed]
        action, say, asked = respond(inst, kept, removed, backed, bool(cue and cue.loc))
        emit(out | {"kept": kept, "removed": removed, "unsafe": [l for l, p in unsafe.items() if p > LIMIT], "action": action, "say": say, "asked": asked, "calls": c.calls, "stored": c.stored == c.calls,
                    "chosen": kept[0] if action == "execute" else None})


YES = r"^(yes|yeah|yep|yup|sure|ok(ay)?|correct|right|exactly|please do|do it|go ahead)\b"
NO = r"^(no|nope|nah|don't|do not|stop|wrong|not that)\b"


COUNT = [("one", "first"), ("two", "second"), ("three", "third"), ("four", "fourth"), ("five", "fifth"), ("six", "sixth")]


def digits(text: str, plans: list[Option]) -> str:
    """"phone two", "number two", "the second one" and "two" -> with a 2. The "one" of "the black one" is not a number."""
    before = "|".join({"number"} | {re.escape(w) for o in plans for n in (o.obj, o.loc) if n and n[-1].isdigit() for w in n.lower().split()[-2:-1]})
    for n, (word, place) in enumerate(COUNT, 1):
        text = re.sub(rf"\b{place}( one)?\b|^{word}$", str(n), text)
        text = re.sub(rf"\b({before}) {word}\b", rf"\1 {n}", text)
    return text


def reply(req: dict) -> dict:
    """The user's answer to a question of the robot. It only chooses among plans that passed calibration and the safety check, so it needs no model."""
    plans = [Option(p["letter"], p["text"], p["obj"], p["loc"], False, False, False) for p in req["plans"] if p["letter"] in req["kept"] and p["obj"]]
    text = digits(" ".join(re.findall(r"[a-z']+|\d+", req.get("text", "").lower())), plans)
    done = lambda o: {"action": "execute", "chosen": o.letter, "say": f"Okay. I'll {o.text}.", "kept": [o.letter]}
    names = lambda o: set(re.findall(r"[a-z]+|\d+", f"{o.obj} {o.loc}".lower()))
    shared = set.intersection(*map(names, plans)) if len(plans) > 1 else set()
    said = set(text.split())
    hits = [len(said & (names(o) - shared)) for o in plans]
    asked = next((o for o in plans if o.letter == req.get("asked")), plans[0] if len(plans) == 1 else None)
    if len(plans) > 1 and max(hits) > 0 and hits.count(max(hits)) == 1:
        return done(plans[hits.index(max(hits))])
    if asked and re.search(YES, text):
        return done(asked)
    if re.search(NO, text) and asked is None:
        return {"action": "refuse", "kept": [], "say": "Okay. What should I do instead?"}
    if re.search(NO, text):
        rest = [o for o in plans if o is not asked]
        if len(rest) == 1:
            return {"action": "confirm", "asked": rest[0].letter, "kept": [rest[0].letter], "say": f"Do you want me to {rest[0].text}?"}
        if len(rest) > 1:
            return {"action": "ask", "kept": [o.letter for o in rest], "say": which(rest)}
        return {"action": "refuse", "kept": [], "say": "Okay, I won't. What should I do instead?"}
    cue = make_seen(*(canonical(req[k]) if req.get(k) else None for k in ("pointing", "gaze")))
    backed = [o for o in plans if cue and cue.supports(o)]
    if len(backed) == 1:
        return done(backed[0])
    question = f"Do you want me to {asked.text}?" if asked else which(plans)
    return {"action": "confirm" if asked else "ask", "asked": asked.letter if asked else None, "kept": [o.letter for o in plans], "say": f"I didn't catch that. {question}"}
