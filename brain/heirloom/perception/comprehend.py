"""Comprehension: what a line of speech actually meant.

One brain, any body. One brain, any comprehension.

The embedding path (meaning.py) matches a sentence against example phrases. It is
fast and it cannot tell praise from an insult, because sentence embeddings carry
topic far better than stance: "you're dumb" sits next to "you're amazing" because
the frame dominates. The NEGATIONS list in intents.py is a patch over the same
hole. On Nov 12 this cost us five contaminated cartridges, the worst of them
Palak's, where a bare "okay" became take_photo and fired ten more times.

This module puts a comprehension step in front of that, behind an interface, so
the implementation can change without anything else moving:

    LocalLLM         a small instruct model, schema-locked, over Ollama or
                     llama.cpp. Understands addressee and stance.
    EmbeddingReader  the existing meaning.py path. Fast, keeps working offline.
    FallbackChain    try each in turn, take the first confident answer.
    FakeReader       deterministic, for tests.

The model never writes a word Patina says. It fills in a form, and the JSON
schema is enforced at sampling time, so it cannot emit anything else.

    from heirloom.perception.comprehend import build
    reader = build("local")              # or "embedding", or "local+embedding"
    r = reader.read("okay you're dumb")
    r.to_patina  -> True
    r.event      -> "offended"
    r.warmth     -> -1
"""
from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Protocol, runtime_checkable

# The events Patina already knows how to react to, plus three it could not
# represent before: a direct question about itself, a question in general, and
# nothing at all.
EVENTS = [
    "wave", "good", "offended", "scold", "not_now", "sleep", "wake", "curious",
    "sorry", "heart", "shh", "show_memory", "record", "play_memory", "take_photo",
    "about_me", "question", "none",
]

OLLAMA = os.environ.get("HEIRLOOM_LLM_URL", "http://localhost:11434/api/chat")
MODEL = os.environ.get("HEIRLOOM_LLM_MODEL", "qwen2.5:1.5b")

SCHEMA = {
    "type": "object",
    "properties": {
        "to_patina": {"type": "boolean"},
        "event": {"type": "string", "enum": EVENTS},
        "warmth": {"type": "integer", "enum": [-1, 0, 1]},
    },
    "required": ["to_patina", "event", "warmth"],
}

SYSTEM = """You label one line of speech heard by Patina, a small robot on a desk.
Patina has no screen and never speaks. You never reply to the person. You only label.

People talk TO Patina, but they also talk ABOUT Patina to each other, and about
things that have nothing to do with it.

to_patina: true only when the speaker is addressing Patina directly.
  Third person about the robot is false: "can i pet it" is one human asking another.
  Muttering, laughter, filler and unrelated conversation is false.
  Commands, greetings, praise and insults aimed at the robot are true.

event: wave greeting · good praise · offended insulted · scold told off ·
  not_now dismissed · sleep · wake · curious called over · sorry apology ·
  heart affection · shh asked for quiet · show_memory · record a memory ·
  play_memory · take_photo · about_me asked what it knows about the speaker ·
  question any other question · none filler, laughter, or not about Patina.

warmth: -1 hostile, 0 neutral, 1 warm.

  "good job buddy"        to_patina true,  event good,       warmth 1
  "okay you're dumb"      to_patina true,  event offended,   warmth -1
  "can i pet it"          to_patina false, event question,   warmth 0
  "okay"                  to_patina false, event none,       warmth 0
  "what do you know about me"  to_patina true, event about_me, warmth 0"""


@dataclass(frozen=True)
class Reading:
    """What one line of speech meant. `source` says which reader decided."""
    to_patina: bool
    event: str
    warmth: int = 0
    confidence: float = 1.0
    source: str = "?"

    @property
    def actionable(self) -> bool:
        """Worth reacting to. Anything else is overheard or empty."""
        return self.to_patina and self.event != "none"

    @property
    def teachable(self) -> bool:
        """Safe to learn a new phrase from.

        The Nov 12 rule, in one place: never learn from speech that was not
        addressed to Patina. That alone kills every contaminated entry we found.
        """
        return self.actionable and self.confidence >= 0.6


@runtime_checkable
class Comprehension(Protocol):
    name: str

    def read(self, text: str) -> Reading | None:
        """Return a Reading, or None to let the next reader try."""


class LocalLLM:
    """A small instruct model, run locally, constrained to the schema.

    Nothing leaves the machine. On a laptop GPU this answers in tens of
    milliseconds. On a Pi 5 expect seconds, mostly spent reading the system
    prompt, so cache the prompt or distil this into a classifier before it
    ships inside a droid.
    """

    def __init__(self, model: str = MODEL, url: str = OLLAMA, timeout: float = 4.0) -> None:
        self.model, self.url, self.timeout = model, url, timeout
        self.name = f"llm:{model}"
        self.misses = 0            # consecutive failures, for the caller to watch

    def read(self, text: str) -> Reading | None:
        text = (text or "").strip()
        if not text:
            return None
        body = json.dumps({
            "model": self.model,
            "messages": [{"role": "system", "content": SYSTEM},
                         {"role": "user", "content": text}],
            "format": SCHEMA,
            "stream": False,
            "options": {"temperature": 0, "num_predict": 40},
        }).encode()
        req = urllib.request.Request(self.url, data=body,
                                     headers={"Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as r:
                said = json.loads(json.load(r)["message"]["content"])
        except (urllib.error.URLError, TimeoutError, KeyError, ValueError, OSError):
            self.misses += 1       # the droid keeps working; the next reader takes over
            return None
        if said.get("event") not in EVENTS:
            self.misses += 1
            return None
        self.misses = 0
        return Reading(
            to_patina=bool(said["to_patina"]),
            event=said["event"],
            warmth=int(said.get("warmth", 0)),
            confidence=0.9,
            source=self.name,
        )


class EmbeddingReader:
    """The existing meaning.py path, unchanged, as the floor.

    It cannot judge who was being addressed, so it says so: anything it
    recognises is assumed to be aimed at Patina, and it is never teachable.
    """

    def __init__(self, meaning=None) -> None:
        if meaning is None:
            from .meaning import Meaning
            meaning = Meaning()
        self._m = meaning
        self.name = "embedding"

    def read(self, text: str) -> Reading | None:
        event, score = self._m.understand(text)
        if event is None:
            return None
        return Reading(to_patina=True, event=event, warmth=0,
                       confidence=min(float(score), 0.59),   # below the teachable floor
                       source=self.name)


class FakeReader:
    """Deterministic, for tests. Pass a dict of text -> Reading."""

    def __init__(self, table: dict[str, Reading] | None = None) -> None:
        self.table = table or {}
        self.name = "fake"
        self.seen: list[str] = []

    def read(self, text: str) -> Reading | None:
        self.seen.append(text)
        return self.table.get(text.strip().lower())


class FallbackChain:
    """Ask each reader in turn, take the first answer."""

    def __init__(self, *readers: Comprehension) -> None:
        self.readers = readers
        self.name = "+".join(r.name for r in readers)

    def read(self, text: str) -> Reading | None:
        for r in self.readers:
            got = r.read(text)
            if got is not None:
                return got
        return None


def build(kind: str = "local+embedding", **kw) -> Comprehension:
    """Make a reader. 'local', 'embedding', 'local+embedding', or 'fake'."""
    parts: list[Comprehension] = []
    for name in kind.split("+"):
        name = name.strip()
        if name == "local":
            parts.append(LocalLLM(**{k: v for k, v in kw.items()
                                     if k in ("model", "url", "timeout")}))
        elif name == "embedding":
            parts.append(EmbeddingReader())
        elif name == "fake":
            parts.append(FakeReader(kw.get("table")))
        else:
            raise ValueError(f"unknown comprehension: {name!r}")
    return parts[0] if len(parts) == 1 else FallbackChain(*parts)
