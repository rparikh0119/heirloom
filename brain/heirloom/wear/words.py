"""Words wear: Heirloom learns your words for things (D73).

Say something it doesn't know ("hey little dude") and it tilts its head. If within a few seconds
you show it what you meant (wave, a heart, "not now", any command), it learns that phrase means
that. Next time it just answers. The phrases live in the cartridge, so the next owner's droid still
answers to the last family's pet names. It keeps only the short phrase as text, never the audio,
and only when you teach it (D43).

Page per layer (layers/L1/words.json):
    {"hey little dude": {"event": "wave", "learned": "2026-10-25", "uses": 3}}

Blend: phrases from layers that still count (weight 0.5 or more) are known. If two owners taught
the same phrase different things, the newer owner's meaning wins.
"""
from __future__ import annotations

from datetime import date

from ..perception.addressee import addressed, commands
from ..perception.intents import normalize
from .base import Wear

LEARN_WINDOW = 6.0       # seconds after "huh?" to show it what you meant
MAX_WORDS = 6            # only short phrases are learned, never whole sentences
LEARNABLE = {"wave", "good", "heart", "not_now", "shh", "sleep", "wake", "curious", "offended",
             "scold", "sorry", "show_memory", "take_photo", "go_home", "play_memory"}
# Nov 18: a reply in words only teaches when it is a real rephrase. "Sorry" or "good job" after
# her "huh?" is you reacting to her confusion, not telling her what you meant. Gestures teach anything.
TAUGHT_BY_VOICE = {"wave", "heart", "not_now", "shh", "sleep", "show_memory", "take_photo",
                   "go_home", "play_memory"}
COUNTS_FROM = 0.5        # a layer must weigh at least this for its words to be known


class WordsWear(Wear):
    name = "words"

    def __init__(self) -> None:
        self._pending: tuple[str, float] | None = None
        self.known: dict[str, str] = {}
        self.just_learned: tuple[str, str] | None = None
        self.overheard: list[tuple[str, str]] = []   # (phrase, why) it refused to learn
        self.unsure: list[str] = []                  # no clear cue: what the echo should ask about
        self._asked: str | None = None               # Nov 18: the last phrase she actually echoed back

    def attach(self, cartridge, brain) -> None:
        super().attach(cartridge, brain)
        self.brain = brain

    def asked(self, said: str) -> None:
        """She echoed this one back. Only a phrase she actually asked about can be taught (Nov 18)."""
        self._asked = normalize(said)

    def record(self, event, mode: str, t: float) -> bool:
        self.just_learned = None
        if event.name == "unknown":
            phrase = normalize(event.data.get("said", ""))
            n = len(phrase.split())
            if not 0 < n <= MAX_WORDS:
                self._pending = None
                return False
            # Nov 12: five cartridges were poisoned by speech that was never aimed
            # at Patina. "can i pet it" is one human asking another. Block only what
            # is clearly overheard, because a pet name ("who's my little bean") has
            # no second person and no imperative either, and that is the whole point
            # of learning words. Anything uncertain is remembered as a question for
            # the echo to ask, not thrown away.
            said_to_it = addressed(phrase, commands())
            if said_to_it.overheard:
                self._pending = None
                self.overheard.append((phrase, said_to_it.reason))
                return False
            if said_to_it.worth_asking:
                self.unsure.append(phrase)
            self._pending = (phrase, t)
            return False
        if self._pending and event.name in LEARNABLE and not event.data.get("understood"):
            phrase, when = self._pending
            self._pending = None
            if phrase != self._asked:
                return False             # she never asked about it, so nothing was being taught
            if event.source == "voice" and event.name not in TAUGHT_BY_VOICE:
                return False
            if t - when <= LEARN_WINDOW:
                page = self.cart.read_page(self.cart.active.id, self.name)
                old = page.get(phrase, {})
                page[phrase] = {"event": event.name, "learned": self._today().isoformat(),
                                "uses": old.get("uses", 0) if old.get("event") == event.name else 0}
                self.cart.write_page(self.cart.active.id, self.name, page)
                self.just_learned = (phrase, event.name)
                return True
        return False

    def used(self, phrase: str) -> None:
        """A learned phrase was understood again. Counted in the layer that has it, if it's the owner's own."""
        page = self.cart.read_page(self.cart.active.id, self.name)
        if phrase in page:
            page[phrase]["uses"] = page[phrase].get("uses", 0) + 1
            self.cart.write_page(self.cart.active.id, self.name, page)

    def _today(self) -> date:
        b = getattr(self, "brain", None)
        return (b.today if b is not None and b.today else None) or date.today()

    def apply(self, brain) -> None:
        known: dict[str, str] = {}
        weights = self.cart.weights(brain.today)
        for layer in self.cart.layers:                      # oldest first, so a newer owner's meaning wins
            if weights.get(layer.id, 0.0) < COUNTS_FROM:
                continue
            for phrase, rec in self.cart.read_page(layer.id, self.name).items():
                known[phrase] = rec["event"]
        self.known = known
        brain.vocabulary = dict(known)

    def validate(self, data: dict, where: str) -> None:
        for phrase, rec in data.items():
            if not isinstance(rec, dict) or not isinstance(rec.get("event"), str):
                raise ValueError(f"{where}: {phrase!r} needs {{\"event\": a command name}}")
