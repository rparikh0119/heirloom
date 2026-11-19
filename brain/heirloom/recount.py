"""What it knows about you: the thing a blank droid cannot do.

This is the closing beat of the demo and the only one that cannot be faked, because every line of
it is read back out of the cartridge that was sitting on the desk the whole time. A fresh droid
answering the same question has nothing to say, and that silence is the argument: the body is the
same, the file is what made the difference.

It is assembled, never written. Nothing here composes a sentence on Patina's behalf and nothing is
held in reserve for the demo. If the cartridge is empty the recount is empty, which is exactly what
should happen when an observer asks a droid that just came out of the box.

Five things it can honestly claim to know, in the order that builds:

    practised   a move it has done enough times to have worn in
    habit       when you are usually around, from moments.json
    words       your way of saying something, which it only has because you taught it
    photo       something you asked it to keep
    voice       you, actually you, in the room, saved on purpose

Generic to personal, ending on the person's own voice. Then it stops and says nothing, because the
last thing should be allowed to land.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

MOST_WORDS = 3          # it names a few of your phrases, it does not recite the dictionary
SETTLE = 1.4            # seconds of nothing at the end, so the last beat lands


@dataclass(frozen=True)
class Beat:
    """One moment of the recount. The brain decides how to perform it."""
    kind: str                           # practised | habit | words | photo | voice | nothing
    says: str                           # one line, for the console and the MR overlay
    hold: float                         # seconds before the next beat
    sound: str | None = None
    photo: Path | None = None
    voice: Path | None = None
    data: dict = field(default_factory=dict)


def what_it_knows(words: dict, moves: list[dict], habit_line: str,
                  photos: list[Path], voices: list[tuple[Path, dict]]) -> list[Beat]:
    """Assemble the recount from what is actually in the cartridge. Empty in, empty out."""
    beats: list[Beat] = []

    worn = [m for m in moves if m.get("uses", 0) >= 3]
    if worn:
        top = worn[0]
        beats.append(Beat("practised", f"it has done {top['name']} {int(top['uses'])} times",
                          hold=2.0, sound=top["name"] if top["name"] else None,
                          data={"move": top["name"], "uses": int(top["uses"])}))

    if habit_line:
        beats.append(Beat("habit", habit_line, hold=2.6, sound="remember"))

    said = [p for p, v in sorted(words.items(), key=lambda kv: -kv[1].get("uses", 0))][:MOST_WORDS]
    for phrase in said:
        beats.append(Beat("words", f'you say "{phrase}"', hold=2.2, sound="learned",
                          data={"phrase": phrase, "means": words[phrase].get("event", "")}))

    if photos:
        beats.append(Beat("photo", "a picture you asked it to keep", hold=4.5, photo=photos[-1]))

    if voices:
        path, note = voices[-1]
        said_then = (note.get("said") or "").strip()
        beats.append(Beat("voice", f'you, on {note.get("when", "")[:10]}' + (f': "{said_then}"' if said_then else ""),
                          hold=min(7.0, max(2.0, float(note.get("seconds", 3.0))) + 1.0), voice=path))

    if not beats:
        return [Beat("nothing", "it doesn't know anything about you yet", hold=2.4, sound="huh")]

    beats.append(Beat("settle", "", hold=SETTLE))
    return beats


def how_long(beats: list[Beat]) -> float:
    return sum(b.hold for b in beats)
