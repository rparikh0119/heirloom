"""Who was that said to?

Scores heirloom.perception.addressee against the 38 labelled cases in
tests/comprehension_cases.json, 26 of them real utterances from the Nov 12
playtest that poisoned a cartridge.

    python tests/test_addressee.py
    python tests/test_addressee.py --verbose

The rule answers three ways, and only two outcomes are actually wrong:

    said TO Patina, answered NO       -> deaf to a real command
    said ABOUT Patina, answered YES   -> junk enters the cartridge forever

UNSURE is never wrong. It is the echo's queue.

CAVEAT, read before quoting a number: these rules were written while looking at
these cases, so the score is optimistic. "who's my little bean" is in here as a
reminder: it is a real pet name, the exact thing word-learning is for, and an
earlier deny-by-default version of this rule threw it away. Keep Thursday's
transcripts as a held-out set.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys
import time

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))

from heirloom.perception.addressee import NO, UNSURE, YES, addressed   # noqa: E402
from heirloom.perception.intents import EXTRA, INTENTS                 # noqa: E402

CASES = pathlib.Path(__file__).resolve().parent / "comprehension_cases.json"

# Pet names: no second person, no imperative, no known phrase. The feature exists
# for these, so none of them may come back NO.
PET_NAMES = ["who's my little bean", "hey little dude", "silly thing",
             "my little guy", "buddy boy"]


def known_phrases() -> set[str]:
    out: set[str] = set()
    for table in (INTENTS, EXTRA):
        for phrases in table.values():
            out.update(p.strip().lower() for p in phrases)
    return out


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--verbose", action="store_true")
    a = p.parse_args()

    cases = json.loads(CASES.read_text(encoding="utf-8"))["cases"]
    known = known_phrases()
    n = len(cases)

    tally = {YES: 0, NO: 0, UNSURE: 0}
    deaf, poisoned = [], []

    for c in cases:
        v = addressed(c["text"], known)
        tally[v.answer] += 1
        if c["to_patina"] and v.answer == NO:
            deaf.append((c["text"], v.reason))
        if not c["to_patina"] and v.answer == YES:
            poisoned.append((c["text"], v.reason))
        if a.verbose:
            print(f'  {v.answer:6} "{c["text"]}"   ({v.reason})')

    t0 = time.perf_counter()
    for _ in range(500):
        for c in cases:
            addressed(c["text"], known)
    per = (time.perf_counter() - t0) / (500 * n) * 1e6

    print(f"\n  {n} cases, {len(known)} known phrases, {per:.1f} us per line")
    print(f"    yes {tally[YES]}   no {tally[NO]}   unsure {tally[UNSURE]}")
    print(f"\n  deaf to a real command   {len(deaf)}")
    for text, why in deaf:
        print(f'      "{text}"   ({why})')
    print(f"  junk that would be learned  {len(poisoned)}")
    for text, why in poisoned:
        print(f'      "{text}"   ({why})')

    print("\n  pet names (must never be NO):")
    lost = 0
    for name in PET_NAMES:
        v = addressed(name, known)
        lost += v.answer == NO
        print(f'      {v.answer:6} "{name}"')

    bad = len(deaf) + len(poisoned) + lost
    print(f"\n  qwen2.5:1.5b got 24/{n} on this, at 2.2 seconds a line")
    print("  OK" if bad == 0 else f"  {bad} real errors")
    return 0 if bad == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
