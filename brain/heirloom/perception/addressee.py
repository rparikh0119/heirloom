"""Was that said TO Patina, or about it?

Nov 12 cost us five contaminated cartridges, and almost none of the damage came
from misreading a command. It came from Patina assuming it was being spoken to at
all. "can i pet it" is one human asking another. "okay" is nobody talking to
anybody. Both got filed as vocabulary.

Addressee detection is an old problem with known surface cues, and in this
room it is overwhelmingly lexical:

  third person about the robot   "can i pet it", "oh it's so cool"   -> not to Patina
  second person                  "you're dumb", "good job buddy"     -> to Patina
  bare imperative                "take a picture", "go to sleep"     -> to Patina
  no verb, no address            "okay", "mmm", "haha", "oh wow"     -> not to Patina

The policy is DENY BY DEFAULT. Silence costs nothing. A wrong adoption lives in
the cartridge forever and gets passed down with it.

    from heirloom.perception.addressee import addressed
    v = addressed("can i pet it")
    v.to_patina  -> False
    v.reason     -> "third person about the robot: 'it'"
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from functools import lru_cache

NAMES = {"heirloom", "patina"}

# Calling the robot "it" means you are describing it to someone else.
THIRD_PERSON = {"it", "its", "it's", "its'", "this thing", "that thing", "the robot", "the droid"}

SECOND_PERSON = {"you", "your", "you're", "youre", "yours", "u", "ur", "yourself", "ya"}

# A sentence that opens on one of these is an instruction, and instructions have
# an addressee even when the pronoun is left out.
IMPERATIVES = {
    "take", "show", "come", "go", "look", "wake", "play", "record", "remember",
    "stop", "say", "sleep", "be", "give", "tell", "find", "get", "turn", "open",
    "close", "watch", "listen", "smile", "dance", "wave", "sit", "stay", "help",
    "shh", "shush", "hush", "quiet", "forget", "do", "don't", "dont", "keep",
}

GREETINGS = {
    "hi", "hey", "hello", "hiya", "howdy", "yo", "sup", "hi there", "hey there",
    "hello there", "good morning", "good night", "good evening", "night night",
    "what's up", "whats up", "what's good", "whats good", "morning", "goodnight",
}

# Lines made only of these are noise: nobody is being addressed.
FILLER = {
    "oh", "ah", "ahh", "ahhh", "um", "uh", "er", "mm", "mmm", "hm", "hmm", "huh",
    "ha", "haha", "hahaha", "heh", "lol", "yeah", "yea", "yep", "yup", "nah",
    "wow", "whoa", "woah", "okay", "ok", "kay", "damn", "god", "jeez", "geez",
    "like", "so", "well", "just", "really", "actually", "anyway", "right",
    "i", "see", "my", "the", "a", "this", "that", "and", "but", "or", "is",
    "new", "curious",
}

_WORD = re.compile(r"[a-z']+")


@lru_cache(maxsize=1)
def commands() -> frozenset[str]:
    """Every phrase it already treats as a command. A known command is addressed by definition.
    Imported here rather than in each caller so the brain and the learning gate agree."""
    from .intents import EXTRA, INTENTS
    out: set[str] = set()
    for table in (INTENTS, EXTRA):
        for phrases in table.values():
            out.update(p.strip().lower() for p in phrases)
    return frozenset(out)


YES, NO, UNSURE = "yes", "no", "unsure"


@dataclass(frozen=True)
class Verdict:
    answer: str                  # YES, NO or UNSURE
    reason: str

    @property
    def to_patina(self) -> bool:
        """Clearly addressed. Safe to learn from without asking."""
        return self.answer == YES

    @property
    def overheard(self) -> bool:
        """Clearly not addressed. Never learn from this, never react to it."""
        return self.answer == NO

    @property
    def worth_asking(self) -> bool:
        """No clear cue. This is what the echo is for."""
        return self.answer == UNSURE

    def __bool__(self) -> bool:
        return self.answer == YES


def _words(text: str) -> list[str]:
    return _WORD.findall((text or "").lower())


def addressed(text: str, known_phrases: set[str] | None = None) -> Verdict:
    """Decide whether this line was spoken to Patina.

    known_phrases: optional set of phrases already known to be commands, normally
    the keys of INTENTS and EXTRA. A known command is addressed by definition.
    """
    raw = (text or "").strip().lower()
    words = _words(raw)
    if not words:
        return Verdict(NO, "empty")

    joined = " ".join(words)
    wordset = set(words)

    # 1. Said its name. Nothing beats this.
    if wordset & NAMES:
        return Verdict(YES, "called it by name")

    # 2. A phrase it already knows, whole or at the head of the line.
    #    "good job buddy" opens on "good job"; "no stop that" opens on "no".
    if known_phrases:
        if joined in known_phrases:
            return Verdict(YES, "a phrase it already knows")
        for n in range(min(4, len(words)), 0, -1):
            head = " ".join(words[:n])
            if head in known_phrases:
                return Verdict(YES, f"opens on a known phrase: {head!r}")

    # 3. A greeting, whole or at the head of the line.
    if joined in GREETINGS or words[0] in GREETINGS:
        return Verdict(YES, f"greeting: {words[0]!r}")
    if len(words) >= 2 and " ".join(words[:2]) in GREETINGS:
        return Verdict(YES, f"greeting: {' '.join(words[:2])!r}")

    second = wordset & SECOND_PERSON
    third = wordset & {w for w in THIRD_PERSON if " " not in w}
    third |= {p for p in THIRD_PERSON if " " in p and p in joined}

    # 4. Third person about the robot, with no second person to outweigh it.
    #    This is the single highest-value rule: it catches most of Nov 12.
    if third and not second:
        return Verdict(NO, f"third person about the robot: {sorted(third)[0]!r}")

    # 5. Second person. Someone is addressing someone, and Patina is in front of them.
    if second:
        return Verdict(YES, f"second person: {sorted(second)[0]!r}")

    # 6. Opens on a bare imperative.
    if words[0] in IMPERATIVES:
        return Verdict(YES, f"imperative: {words[0]!r}")

    # 7. Nothing but filler. Nobody is being addressed.
    if wordset <= FILLER:
        return Verdict(NO, "filler, no one is being addressed")

    # 8. No cue either way. A pet name looks exactly like this, and so does a
    #    muttered fragment. Patina asks rather than guessing.
    return Verdict(UNSURE, "no clear cue, worth asking")
