"""LLM backends behind one interface, with an on-disk response cache.

Spec strings:  gguf:/path/model.gguf          local llama.cpp model, no key
               openai:MODEL@BASE_URL          any OpenAI-compatible server (Ollama, Together, OpenAI ...)
               fake:                          deterministic stand-in, tests only
The key for an HTTP server is read from $CAINTRO_API_KEY; local servers need none. $CAINTRO_EXTRA_BODY adds settings of one server to every
request, as JSON, for example {"chat_template_kwargs": {"enable_thinking": false}}.
"""
from __future__ import annotations

import hashlib
import http.client
import json
import math
import os
import sqlite3
import threading
import time
import urllib.error
import urllib.request
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

Messages = list[dict]


@dataclass
class Reply:
    text: str
    first: dict[str, float]  # log-probabilities of the first generated token
    prompt_tokens: int
    output_tokens: int
    seconds: float
    cached: bool = False
    model: str = ""  # the exact version that the server reports; empty for local models and for answers stored before 2026-12-27


class Backend:
    name = "?"
    has_logprobs = True

    def generate(self, messages: Messages, max_tokens: int, temperature: float, seed: int, watch: list[str]) -> Reply:
        raise NotImplementedError


class GGUF(Backend):
    """llama.cpp in-process. Re-evaluates only the part of the prompt that differs from the last call."""

    def __init__(self, path: str, n_ctx: int = 4096, threads: int | None = None):
        import llama_cpp
        import numpy as np
        self.np, self.cpp = np, llama_cpp
        self.name = Path(path).name
        self.llm = llama_cpp.Llama(path, n_ctx=n_ctx, n_batch=512, n_threads=threads or os.cpu_count(),
                                   n_gpu_layers=int(os.environ.get("CAINTRO_GPU_LAYERS", "0")), flash_attn=True, verbose=False)
        from jinja2.sandbox import ImmutableSandboxedEnvironment
        meta = self.llm.metadata
        self.template = ImmutableSandboxedEnvironment(trim_blocks=True, lstrip_blocks=True).from_string(
            meta["tokenizer.chat_template"])
        tok = lambda i: self.llm._model.token_get_text(i) if i >= 0 else ""
        self.bos, self.eos = tok(self.llm.token_bos()), tok(self.llm.token_eos())
        self.stops = {self.llm.token_eos(), self.cpp.llama_vocab_eot(self.llm._model.vocab)}
        self.past: list[int] = []

    def _logits(self):
        ptr = self.cpp.llama_get_logits_ith(self.llm._ctx.ctx, -1)
        return self.np.ctypeslib.as_array(ptr, shape=(self.llm.n_vocab(),)).astype("f8")

    def _feed(self, tokens: list[int]):
        keep = 0
        for a, b in zip(self.past, tokens[:-1]):
            if a != b:
                break
            keep += 1
        self.llm._ctx.kv_cache_seq_rm(-1, keep, -1)
        self.llm.n_tokens = keep
        self.llm.eval(tokens[keep:])
        self.past = list(tokens)

    def generate(self, messages, max_tokens, temperature, seed, watch):
        t0, np = time.time(), self.np
        prompt = self.template.render(messages=messages, add_generation_prompt=True, enable_thinking=False,
                                      bos_token=self.bos, eos_token=self.eos)
        ids = self.llm.tokenize(prompt.encode(), add_bos=False, special=True)
        limit = self.llm.n_ctx() - max_tokens
        if len(ids) > limit:
            raise ValueError(f"prompt of {len(ids)} tokens does not fit a context of {self.llm.n_ctx()}")
        self._feed(ids)
        rng, out, first = np.random.default_rng(seed), [], {}
        for step in range(max_tokens):
            lg = self._logits()
            lp = lg - lg.max()
            lp -= math.log(np.exp(lp).sum())
            if step == 0:
                for w in watch:  # exact values, also when the token is outside the top 20
                    for form in (w, " " + w):
                        t = self.llm.tokenize(form.encode(), add_bos=False, special=False)
                        if len(t) == 1:
                            first[form] = float(lp[t[0]])
            if temperature > 0:
                p = np.exp((lp - lp.max()) / temperature)
                nxt = int(rng.choice(len(p), p=p / p.sum()))
            else:
                nxt = int(lp.argmax())
            if nxt in self.stops:
                break
            out.append(nxt)
            if step + 1 < max_tokens:
                self._feed(ids + out)
        return Reply(self.llm.detokenize(out).decode(errors="ignore").strip(), first, len(ids), len(out), time.time() - t0)


class OpenAICompatible(Backend):
    def __init__(self, model: str, base_url: str = "https://api.openai.com/v1"):
        self.name, self.url = model, base_url.rstrip("/") + "/chat/completions"
        self.key = os.environ.get("CAINTRO_API_KEY", "")
        self.has_logprobs = os.environ.get("CAINTRO_NO_LOGPROBS") != "1"
        self.extra = json.loads(os.environ.get("CAINTRO_EXTRA_BODY") or "{}")
        self.reasons = model.startswith(("gpt-5", "gpt-6"))  # OpenAI models that think first unless told not to, and that take other settings

    def generate(self, messages, max_tokens, temperature, seed, watch):
        body = {"model": self.name, "messages": messages, "max_tokens": max_tokens, "temperature": temperature, "seed": seed} | self.extra
        if self.reasons:  # they refuse an answer limit of one token, and return at most 5 alternatives
            body |= {"reasoning_effort": "none", "max_completion_tokens": max(body.pop("max_tokens"), 16)}
        if watch and self.has_logprobs:
            body |= {"logprobs": True, "top_logprobs": 5 if self.reasons else 20}
        headers = {"Content-Type": "application/json"} | ({"Authorization": f"Bearer {self.key}"} if self.key else {})
        t0 = time.time()
        for attempt in range(6):
            try:
                req = urllib.request.Request(self.url, json.dumps(body).encode(), headers)
                with urllib.request.urlopen(req, timeout=180) as r:
                    data = json.load(r)
                break
            except urllib.error.HTTPError as e:
                if e.code not in (408, 409, 429, 500, 502, 503) or attempt == 5:
                    raise RuntimeError(f"HTTP {e.code}: {e.read()[:300]!r}") from None
            except (OSError, http.client.HTTPException):  # no connection, a timeout or a dropped connection
                if attempt == 5:
                    raise
            time.sleep(min(2 ** attempt, 30))
        ch, first = data["choices"][0], {}
        content = (ch.get("logprobs") or {}).get("content") or []
        if content:
            for t in content[0]["top_logprobs"]:
                first.setdefault(t["token"], t["logprob"])
        use = data.get("usage", {})
        return Reply((ch["message"].get("content") or "").strip(), first, use.get("prompt_tokens", 0),
                     use.get("completion_tokens", 0), time.time() - t0, model=data.get("model") or "")


class FakeLLM(Backend):
    """Hash-based stand-in for tests. It understands nothing; never report its output."""
    name = "fake"

    def generate(self, messages, max_tokens, temperature, seed, watch):
        h = hashlib.sha256((json.dumps(messages) + (str(seed) if temperature else "")).encode()).digest()
        if watch:
            raw = [1 + h[i] for i in range(len(watch))]
            first = {w: math.log(v / sum(raw)) for w, v in zip(watch, raw)}
            return Reply(max(first, key=first.get), first, 1, 1, 0.0)
        return Reply(f"Explain: fake reasoning {h[0]}.\nPrediction: {', '.join(sorted({'ABCDE'[h[1] % 5], 'ABCDE'[h[2] % 5]}))}", {}, 1, 1, 0.0)


class Client:
    """Backend + SQLite cache + usage log. Threads may share it: a request that is already on its way is waited for, not sent twice."""

    def __init__(self, backend: Backend, cache: str | Path = ".cache/llm.sqlite", max_new_calls: int | None = None):
        self.b, self.max_new = backend, max_new_calls
        self.new_calls = 0
        Path(cache).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(cache, check_same_thread=False)
        self.lock, self.busy = threading.Lock(), defaultdict(threading.Lock)
        self.db.execute("create table if not exists r (k text primary key, model text, reply text, created text)")

    def ask(self, messages: Messages, max_tokens: int = 220, temperature: float = 0.0, seed: int = 0,
            watch: list[str] = ()) -> Reply:
        key = hashlib.sha256(json.dumps([self.b.name, messages, max_tokens, temperature, seed, list(watch)]).encode()).hexdigest()
        with self.lock:
            busy = self.busy[key]
        with busy:
            with self.lock:
                row = self.db.execute("select reply from r where k=?", (key,)).fetchone()
                if row:
                    return Reply(**{**json.loads(row[0]), "cached": True})
                if self.max_new is not None and self.new_calls >= self.max_new:
                    raise RuntimeError(f"call budget of {self.max_new} reached; cached work is kept, rerun to continue")
                self.new_calls += 1
            rep = self.b.generate(messages, max_tokens, temperature, seed, list(watch))
            with self.lock:
                self.db.execute("insert or replace into r values (?,?,?,datetime('now'))", (key, self.b.name, json.dumps(rep.__dict__)))
                self.db.commit()
            return rep

    def choice(self, messages: Messages, labels: list[str], samples: int = 10) -> tuple[dict[str, float], list[Reply]]:
        """Log-probability of each label as the next token, normalised over the labels.

        Without log-probabilities, falls back to add-half-smoothed frequencies over repeated samples.
        """
        if self.b.has_logprobs:
            rep = self.ask(messages, max_tokens=1, watch=labels)
            mass = {l: 0.0 for l in labels}
            for tok, lp in rep.first.items():
                t = tok.strip().lower()
                for l in labels:
                    if t == l.lower():
                        mass[l] += math.exp(lp)
            replies = [rep]
        else:
            replies = [self.ask(messages, max_tokens=4, temperature=1.0, seed=s) for s in range(samples)]
            mass = {l: 0.5 for l in labels}
            for rep in replies:
                word = rep.text.strip().lower().split(" ")[0].strip(".,):*")
                for l in labels:
                    mass[l] += word == l.lower()
        total = sum(mass.values())
        if total <= 0:  # none of the labels among the returned tokens
            return {l: -math.log(len(labels)) for l in labels}, replies
        return {l: math.log(max(m / total, 1e-12)) for l, m in mass.items()}, replies


def make_backend(spec: str) -> Backend:
    kind, _, rest = spec.partition(":")
    if kind == "gguf":
        return GGUF(rest)
    if kind == "openai":
        model, _, url = rest.partition("@")
        return OpenAICompatible(model, *([url] if url else []))
    if kind == "fake":
        return FakeLLM()
    raise ValueError(f"unknown backend {spec!r}")
